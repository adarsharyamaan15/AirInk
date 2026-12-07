"""Check casting without a Chromecast: the mirror page and pictures are served,
the address is protected by its key, and device search starts and stops.

Run: QT_QPA_PLATFORM=offscreen python tests/cast_check.py
"""

import time
import urllib.error
import urllib.request

from PySide6.QtCore import QTimer
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from airink.canvas_window import CanvasWindow
from airink.cast import CastController
from airink.config import CFG
from airink.control_window import ControlWindow
from airink.shortcuts import build_actions
from airink.strokes import Stroke, StrokeStore

app = QApplication([])
canvas = CanvasWindow(CFG, StrokeStore())
canvas.resize(1600, 1000)
canvas.show()
canvas._current = Stroke("#40E0FF", 10, [(0.2, 0.2, 0), (0.5, 0.8, 0), (0.8, 0.2, 0)])
canvas._commit()
cast = CastController(canvas, CFG)
controls = ControlWindow(CFG, build_actions(canvas, [n for n, _ in CFG.colors]))
found = []
cast.devices_changed.connect(lambda d: (found.clear(), found.extend(d), controls.set_cast_devices(d)))
cast.status.connect(lambda s: print("status:", s))

from airink.cast import MirrorServer
cast._server = MirrorServer()
cast._publish_frame()
cast._timer.start()
base = cast._server.url
local = f"http://127.0.0.1:{cast._server.port}/{cast._server.key}/"
print("page address looks like:", base.replace(cast._server.key, "<key>"))

import threading
results = {}


def fetch():
    results["page"] = urllib.request.urlopen(local, timeout=5).read()
    t = time.time()
    frames = [urllib.request.urlopen(local + "frame.jpg", timeout=5).read() for _ in range(20)]
    results["fps"] = 20 / (time.time() - t)
    results["frame"] = frames[-1]
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{cast._server.port}/wrong-key/", timeout=5)
        results["guard"] = False
    except urllib.error.HTTPError as e:
        results["guard"] = e.code == 404


thread = threading.Thread(target=fetch)
thread.start()
cast.start_discovery()
deadline = time.time() + 12
while (thread.is_alive() or time.time() < deadline - 6) and time.time() < deadline:
    app.processEvents()
    time.sleep(0.005)
thread.join(1)
image = QImage.fromData(results["frame"], "JPEG")
print(f"page served: {b'frame.jpg' in results['page']}, picture {image.width()}x{image.height()}, "
      f"{len(results['frame']) // 1024} KB, {results['fps']:.0f} pictures/s, wrong key refused: {results['guard']}")
bright = sum(image.pixelColor(x, y).lightness() > 100 for x in range(0, image.width(), 8) for y in range(0, image.height(), 8))
assert image.width() == 1280 and bright > 20 and results["guard"]
print(f"Chromecast devices found on this network in 6 s: {len(found)}")
cast.shutdown()
print("cast check ok")
