"""Cast the canvas to a Chromecast / Google TV.

A Chromecast can't receive a window directly, but it can open a web page. So:

1. `MirrorServer` serves a tiny page on this computer (local network only)
   that shows the canvas as a stream of pictures.
2. `CastController` finds Chromecast devices and tells the chosen one to open
   that page (through the "DashCast" receiver app).

The page address contains a random access key. Canvas images use unencrypted
HTTP on the local network. Chromecast receiver services may need internet access.
"""

from __future__ import annotations

import secrets
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QObject, Qt, QTimer, Signal

PAGE = b"""<!doctype html><html><head><meta charset="utf-8"><title>AirInk</title>
<style>html,body{margin:0;height:100%;background:#000;overflow:hidden}
canvas{position:fixed;inset:0;width:100vw;height:100vh;object-fit:contain;background:#000}</style></head>
<body><canvas id="c"></canvas><script>
const c=document.getElementById('c'),x=c.getContext('2d');
function next(){const i=new Image();
i.onload=()=>{if(c.width!==i.width||c.height!==i.height){c.width=i.width;c.height=i.height}
x.drawImage(i,0,0);setTimeout(next,0)};
i.onerror=()=>setTimeout(next,500);i.src='frame.jpg?'+Date.now()}
next();
</script></body></html>"""


def lan_address() -> str:
    """This computer's address on the local network."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.0.2.1", 9))  # no data is sent; this only picks the outgoing interface
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


class MirrorServer:
    def __init__(self) -> None:
        self.key = secrets.token_urlsafe(9)
        self._frame = b""
        self._seq = 0
        self._cond = threading.Condition()
        self.last_request = 0.0
        server = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *args) -> None:
                pass

            def _send(self, code: int, kind: str, body: bytes) -> None:
                self.send_response(code)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self) -> None:
                path = self.path.split("?")[0]
                if path == f"/{server.key}/":
                    self._send(200, "text/html", PAGE)
                elif path == f"/{server.key}/frame.jpg":
                    frame = server.next_frame()
                    if frame:
                        self._send(200, "image/jpeg", frame)
                    else:
                        self._send(503, "text/plain", b"no picture yet")
                else:
                    self._send(404, "text/plain", b"not found")

        self._httpd = ThreadingHTTPServer(("0.0.0.0", 0), Handler)
        self._httpd.daemon_threads = True
        self.port = self._httpd.server_address[1]
        threading.Thread(target=self._httpd.serve_forever, daemon=True).start()

    @property
    def url(self) -> str:
        return f"http://{lan_address()}:{self.port}/{self.key}/"

    def publish(self, jpeg: bytes) -> None:
        with self._cond:
            self._frame = jpeg
            self._seq += 1
            self._cond.notify_all()

    def next_frame(self) -> bytes:
        """Wait (briefly) for a picture newer than the current one."""
        import time
        self.last_request = time.monotonic()
        with self._cond:
            seen = self._seq
            self._cond.wait_for(lambda: self._seq != seen, timeout=1.0)
            return self._frame

    def close(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()


class CastController(QObject):
    devices_changed = Signal(list)  # [(id, name)]
    status = Signal(str)
    casting_changed = Signal(bool)

    def __init__(self, canvas, cfg, parent=None):
        super().__init__(parent)
        self.canvas, self.cfg = canvas, cfg
        self._server: MirrorServer | None = None
        self._zeroconf = None
        self._browser = None
        self._cast = None
        self._busy = False
        self.casting = False
        self._timer = QTimer(self, interval=int(1000 / cfg.cast_fps))
        self._timer.timeout.connect(self._publish_frame)

    # ---- finding devices ---------------------------------------------------

    def start_discovery(self) -> None:
        if self._browser is not None:
            self._emit_devices()
            return
        try:
            import zeroconf
            from pychromecast.discovery import CastBrowser, SimpleCastListener

            self._zeroconf = zeroconf.Zeroconf()
            listener = SimpleCastListener(lambda *_: self._emit_devices(), lambda *_: self._emit_devices(),
                                          lambda *_: self._emit_devices())
            self._browser = CastBrowser(listener, self._zeroconf)
            self._browser.start_discovery()
            self.status.emit("Looking for Chromecast devices on your Wi-Fi...")
        except Exception as exc:
            self._browser = None
            self.status.emit(f"Can't search for devices: {exc}")

    def _emit_devices(self) -> None:  # may run on the discovery thread; signals cross safely
        if self._browser is None:
            return
        devices = sorted(((str(uuid), info.friendly_name) for uuid, info in self._browser.devices.items()),
                         key=lambda d: d[1].lower())
        self.devices_changed.emit(devices)

    # ---- casting -----------------------------------------------------------

    def start(self, device_id: str) -> None:
        if self._busy or self._browser is None:
            return
        info = next((i for uuid, i in self._browser.devices.items() if str(uuid) == device_id), None)
        if info is None:
            self.status.emit("That device is no longer on the network")
            return
        if self._server is None:
            self._server = MirrorServer()
        self._publish_frame()
        self._timer.start()
        self._busy = True
        self.status.emit(f"Connecting to {info.friendly_name}...")
        threading.Thread(target=self._connect, args=(info, self._server.url), daemon=True).start()

    def _connect(self, info, url: str) -> None:
        try:
            import pychromecast
            from pychromecast.controllers.dashcast import DashCastController

            self._drop_cast()
            cast = pychromecast.get_chromecast_from_cast_info(info, self._zeroconf)
            cast.wait(timeout=15)
            dash = DashCastController()
            cast.register_handler(dash)
            dash.load_url(url, force=True)
            self._cast = cast
            self.casting = True
            self.casting_changed.emit(True)
            self.status.emit(f"Casting to {info.friendly_name}")
        except Exception as exc:
            self.casting = False
            self.casting_changed.emit(False)
            self.status.emit(f"Couldn't cast to {info.friendly_name}: {exc or type(exc).__name__}")
        finally:
            self._busy = False

    def _drop_cast(self) -> None:
        cast, self._cast = self._cast, None
        if cast is not None:
            try:
                cast.quit_app()
                cast.disconnect(timeout=3)
            except Exception:
                pass

    def stop(self) -> None:
        self._timer.stop()
        was_casting = self.casting
        self.casting = False
        threading.Thread(target=self._drop_cast, daemon=True).start()
        self.casting_changed.emit(False)
        if was_casting:
            self.status.emit("Stopped casting")

    def shutdown(self) -> None:
        self._timer.stop()
        self._drop_cast()
        if self._browser is not None:
            try:
                self._browser.stop_discovery()
            except Exception:
                pass
        if self._server is not None:
            self._server.close()

    def _publish_frame(self) -> None:
        """Grab the canvas as a JPEG for the page to show."""
        if self._server is None:
            return
        image = self.canvas.grab().toImage()
        if image.width() > self.cfg.cast_width:
            image = image.scaledToWidth(self.cfg.cast_width, Qt.TransformationMode.SmoothTransformation)
        data = QByteArray()
        buffer = QBuffer(data)
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        image.save(buffer, "JPEG", self.cfg.cast_quality)
        self._server.publish(bytes(data))
