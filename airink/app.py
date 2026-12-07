"""Application setup: windows, tracking thread and how they talk."""

from __future__ import annotations

import argparse
import subprocess
import sys

from pathlib import Path

from PySide6.QtCore import QObject, QStandardPaths, QThreadPool, QTimer
from PySide6.QtWidgets import QApplication, QMenuBar

from airink import __version__, recognizer
from airink.camera import list_cameras, open_camera
from airink.canvas_window import CanvasWindow
from airink.cast import CastController
from airink.config import CFG
from airink.control_window import ControlWindow
from airink.debug_window import DebugWindow
from airink.grip_model import GripModel
from airink.pipeline import TipEvent
from airink.shortcuts import build_actions
from airink.strokes import Stroke, StrokeStore
from airink.tidy import TidyJob, TidySignals, render_for_reading
from airink.tracking_thread import TrackingThread

CAMERA_HELP_MAC = ("\n\nAllow camera access in System Settings > Privacy & Security > Camera, "
                   "then reopen AirInk.\n(Use the menu: AirInk > Camera Privacy Settings)")


CAMERA_RETRIES = 20  # x 1.5 s


class AirInk(QObject):
    def __init__(self, app: QApplication, args: argparse.Namespace):
        super().__init__()
        self.app = app
        self.cfg = CFG
        self.cfg.camera_index = args.camera
        self.store = StrokeStore()
        self.canvas = CanvasWindow(self.cfg, self.store)
        self.debug = DebugWindow(self.cfg)
        self.thread: TrackingThread | None = None
        self.grip_path = Path(QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.AppDataLocation)) / "grip_model.npz"
        self.grip_model = GripModel.load(self.grip_path)
        self._camera_tries = 0
        self._camera_timer = QTimer(self, singleShot=True, interval=1500)
        self._camera_timer.timeout.connect(self._open_camera)

        self.actions = build_actions(self.canvas, [name for name, _ in self.cfg.colors])
        self.canvas.addActions(list(self.actions.values()))
        self.controls = ControlWindow(self.cfg, self.actions)
        self.cast = CastController(self.canvas, self.cfg, self)
        self._connect()
        self._build_menu()

        # With a projector attached, the canvas goes there and the controls stay here.
        screens = app.screens()
        target = screens[args.screen] if args.screen is not None and args.screen < len(screens) else \
            next((s for s in screens if s is not app.primaryScreen()), app.primaryScreen())
        self.canvas.setScreen(target)
        area = target.availableGeometry()
        self.canvas.setGeometry(area.x() + area.width() // 8, area.y() + area.height() // 8,
                                area.width() * 3 // 4, area.height() * 3 // 4)
        if args.windowed:
            self.canvas.show()
        else:
            self.canvas.showFullScreen()
        self._refresh_screens()
        if len(screens) > 1:
            self._show_controls()
        if args.debug:
            self.toggle_debug()
        self.start_camera(self.cfg.camera_index)
        self._warm_up_recognizer()

    def _warm_up_recognizer(self) -> None:
        """The first recognition loads the model, which is slow; do it now, in the background."""
        if not recognizer.available():
            return
        png = render_for_reading([Stroke("#fff", 6, [(0.4, 0.5, 0.0), (0.6, 0.5, 0.1)])], 1.6, self.cfg)
        QThreadPool.globalInstance().start(TidyJob([], png, TidySignals(self)))

    # ---- wiring ------------------------------------------------------------

    def _connect(self) -> None:
        a, canvas = self.actions, self.canvas
        a["fullscreen"].triggered.connect(canvas.toggle_fullscreen)
        a["leave_fullscreen"].triggered.connect(canvas.leave_fullscreen)
        a["next_screen"].triggered.connect(self.next_screen)
        a["clear"].triggered.connect(canvas.clear)
        a["undo"].triggered.connect(canvas.undo)
        a["tidy_auto"].triggered.connect(canvas.toggle_tidy)
        a["tidy_now"].triggered.connect(canvas.tidy_now)
        a["teach_grip"].triggered.connect(self.teach_grip)
        a["forget_grip"].triggered.connect(self.forget_grip)
        canvas.trainer.finished.connect(self._on_grip_trained)
        a["thinner"].triggered.connect(lambda: canvas.change_pen_width(-1))
        a["thicker"].triggered.connect(lambda: canvas.change_pen_width(+1))
        a["debug"].triggered.connect(self.toggle_debug)
        a["controls"].triggered.connect(self._show_controls)
        a["cast"].triggered.connect(self._show_controls)
        self.controls.opened.connect(self.cast.start_discovery)  # first search asks for local-network access
        self.controls.cast_requested.connect(self.cast.start)
        self.controls.cast_stop_requested.connect(self.cast.stop)
        self.cast.devices_changed.connect(self.controls.set_cast_devices)
        self.cast.casting_changed.connect(self.controls.set_casting)
        self.cast.status.connect(self.controls.set_cast_status)
        self.cast.status.connect(self.canvas.toast)
        a["help"].triggered.connect(canvas.toggle_help)
        a["quit"].triggered.connect(self.quit)
        for i in range(len(self.cfg.colors)):
            a[f"color{i}"].triggered.connect(lambda _=False, i=i: canvas.set_color(i))

        canvas.aspect_changed.connect(self._on_aspect)
        canvas.closed.connect(self.quit)
        self.controls.camera_chosen.connect(self.start_camera)
        self.controls.screen_chosen.connect(self.move_to_screen)
        self.controls.color_chosen.connect(canvas.set_color)
        self.controls.width_chosen.connect(canvas.set_pen_width)
        self.app.screenAdded.connect(self._on_screens_changed)
        self.app.screenRemoved.connect(self._on_screens_changed)

    def _build_menu(self) -> None:
        self.menu = QMenuBar(None)  # on macOS this is the system menu bar
        a = self.actions
        app_menu = self.menu.addMenu("AirInk")
        app_menu.addAction(a["quit"])
        if sys.platform == "darwin":
            app_menu.addAction("Camera Privacy Settings").triggered.connect(lambda: subprocess.Popen(
                ["open", "x-apple.systempreferences:com.apple.preference.security?Privacy_Camera"]))
        edit = self.menu.addMenu("Edit")
        edit.addActions([a["undo"], a["clear"]])
        edit.addSeparator()
        edit.addActions([a["tidy_now"], a["tidy_auto"]])
        pen = self.menu.addMenu("Pen")
        pen.addActions([a[f"color{i}"] for i in range(len(self.cfg.colors))])
        pen.addSeparator()
        pen.addActions([a["thinner"], a["thicker"]])
        pen.addSeparator()
        pen.addActions([a["teach_grip"], a["forget_grip"]])
        view = self.menu.addMenu("View")
        view.addActions([a["fullscreen"], a["leave_fullscreen"], a["next_screen"], a["cast"], a["controls"], a["debug"]])
        self.menu.addMenu("Help").addAction(a["help"])

    # ---- camera ------------------------------------------------------------

    def start_camera(self, index: int) -> None:
        self._stop_thread()
        self.cfg.camera_index = index
        self.controls.set_cameras(list_cameras(), index)
        self._camera_tries = 0
        self._open_camera()

    def _open_camera(self) -> None:
        capture = open_camera(self.cfg, self.cfg.camera_index)  # main thread: may show the permission prompt
        if capture is None:
            # The first launch on macOS fails while the permission prompt is
            # still on screen, so keep trying for a while before giving up.
            self._camera_tries += 1
            if self._camera_tries <= CAMERA_RETRIES:
                self.canvas.set_status("Waiting for the camera...\n\nIf your computer asks, allow camera access.")
                self._camera_timer.start()
            else:
                self._on_failed(f"AirInk can't use camera {self.cfg.camera_index}.")
            return
        self.canvas.set_status("")
        self.thread = TrackingThread(self.cfg, capture, self)
        self.thread.debug_enabled = self.debug.isVisible()
        self.thread.set_grip_model(self.grip_model)
        self._on_aspect(self.canvas.width() / max(1, self.canvas.height()))
        self.thread.tip.connect(self._on_tip)
        self.thread.debug.connect(self.debug.set_frame)
        self.thread.failed.connect(self._on_failed)
        self.thread.start()

    def _stop_thread(self) -> None:
        self._camera_timer.stop()
        if self.thread is not None:
            self.thread.stop()
            self.thread = None

    def _on_tip(self, ev: TipEvent) -> None:
        self.canvas.handle_tip(ev)
        if self.debug.isVisible():
            self.debug.set_event(ev)
        elif self.thread is not None and self.thread.debug_enabled:
            self.thread.debug_enabled = False  # debug window was closed

    def _on_failed(self, message: str) -> None:
        self.canvas.set_status(message + (CAMERA_HELP_MAC if sys.platform == "darwin" else ""))

    def _on_aspect(self, aspect: float) -> None:
        self.debug.canvas_aspect = aspect
        if self.thread is not None:
            self.thread.set_canvas_aspect(aspect)

    # ---- learned writing grip ---------------------------------------------

    def teach_grip(self) -> None:
        if self.thread is None:
            self.canvas.toast("The camera isn't running yet")
            return
        self.canvas.start_grip_training()

    def _on_grip_trained(self, model, message: str) -> None:
        if model is not None:
            self.grip_model = model
            try:
                model.save(self.grip_path)
            except OSError:
                message += " (could not save it; it will be forgotten when you quit)"
            if self.thread is not None:
                self.thread.set_grip_model(model)
        self.canvas.toast(message)

    def forget_grip(self) -> None:
        self.grip_model = None
        self.grip_path.unlink(missing_ok=True)
        if self.thread is not None:
            self.thread.set_grip_model(None)
        self.canvas.toast("Grip reset. Using the built-in pencil-grip rule; press G to teach a new one")

    # ---- windows and displays ---------------------------------------------

    def toggle_debug(self) -> None:
        show = not self.debug.isVisible()
        self.debug.setVisible(show)
        if self.thread is not None:
            self.thread.debug_enabled = show

    def _show_controls(self) -> None:
        self.controls.show()
        self.controls.raise_()

    def _refresh_screens(self) -> None:
        screens = self.app.screens()
        names = [f"{s.name()}  ({s.size().width()} x {s.size().height()})" for s in screens]
        current = screens.index(self.canvas.screen()) if self.canvas.screen() in screens else 0
        self.controls.set_screens(names, current)

    def _on_screens_changed(self, _screen=None) -> None:
        self._refresh_screens()
        if len(self.app.screens()) > 1:
            self.canvas.toast("Display connected. Press M to move the canvas there")

    def move_to_screen(self, index: int) -> None:
        screens = self.app.screens()
        if 0 <= index < len(screens) and screens[index] is not self.canvas.screen():
            self.canvas.move_to_screen(screens[index])
            self.controls.set_screens([self.controls.screens.itemText(i) for i in range(len(screens))], index)

    def next_screen(self) -> None:
        screens = self.app.screens()
        if len(screens) < 2:
            self.canvas.toast("No other display connected")
            return
        current = screens.index(self.canvas.screen()) if self.canvas.screen() in screens else 0
        self.move_to_screen((current + 1) % len(screens))

    def quit(self) -> None:
        self.cast.shutdown()
        self._stop_thread()
        self.app.quit()


def selftest() -> int:
    """Used to check a packaged build: load the model and track one blank frame."""
    import numpy as np

    from airink.tracker import HandTracker

    tracker = HandTracker(CFG)
    tracker.detect(np.zeros((480, 640, 3), np.uint8), 0)
    tracker.close()
    print("tracking model ok")
    if recognizer.available():
        from PySide6.QtGui import QGuiApplication

        gui = QGuiApplication(sys.argv[:1])  # noqa: F841 (needed to draw the test picture)
        v = [Stroke("#fff", 6, [(0.30, 0.3, 0.0), (0.36, 0.7, 0.0), (0.42, 0.3, 0.0)])]
        lines = recognizer.recognize(render_for_reading(v, 1.6, CFG))
        print("handwriting recogniser ok, read:", [line.text for line in lines])
    else:
        print("handwriting recogniser not available on this system")
    import pychromecast.controllers.dashcast  # noqa: F401
    import zeroconf  # noqa: F401
    print("casting library ok")
    print("AirInk selftest ok")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="airink", description="Write in the air with your index finger.")
    parser.add_argument("--windowed", action="store_true", help="start in a window instead of full screen")
    parser.add_argument("--camera", type=int, default=CFG.camera_index, help="camera number (default 0)")
    parser.add_argument("--screen", type=int, default=None, help="display number for the canvas")
    parser.add_argument("--debug", action="store_true", help="open the camera debug window")
    parser.add_argument("--selftest", action="store_true", help="check the tracking model loads, then exit")
    parser.add_argument("--version", action="version", version=__version__)
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    if args.selftest:
        return selftest()

    app = QApplication(sys.argv[:1])
    app.setApplicationName("AirInk")
    app.setQuitOnLastWindowClosed(False)
    airink = AirInk(app, args)  # noqa: F841 (keeps everything alive)
    return app.exec()
