"""Background thread: camera -> hand tracker -> fingertip pipeline -> signals.

The UI thread only ever receives small events from here.
"""

from __future__ import annotations

import time

import cv2
from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage

from airink.config import Config
from airink.enhance import LowLightEnhancer
from airink.pipeline import FingertipPipeline
from airink.tracker import HandTracker


class TrackingThread(QThread):
    tip = Signal(object)                 # TipEvent
    debug = Signal(QImage, object, float, bool)  # mirrored preview, landmarks or None, fps, low-light boost on
    failed = Signal(str)

    def __init__(self, cfg: Config, capture: cv2.VideoCapture, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self._capture = capture
        self._pipeline = FingertipPipeline(cfg)
        self._running = True
        self.debug_enabled = False

    def set_canvas_aspect(self, aspect: float) -> None:
        self._pipeline.canvas_aspect = aspect

    def set_grip_model(self, model) -> None:
        self._pipeline.set_grip_model(model)

    def stop(self) -> None:
        self._running = False
        self.wait(3000)

    def run(self) -> None:
        try:
            tracker = HandTracker(self.cfg)
        except Exception as exc:  # missing model file etc.
            self._capture.release()
            self.failed.emit(f"Could not load the hand tracking model.\n{exc}")
            return
        enhance = LowLightEnhancer(self.cfg)
        start = time.monotonic()
        last = start
        fps = 0.0
        misses = 0
        try:
            while self._running:
                ok, frame = self._capture.read()
                if not ok or frame is None:
                    misses += 1
                    if misses > 60:
                        self.failed.emit("The camera stopped sending video.")
                        return
                    time.sleep(0.02)
                    continue
                misses = 0
                now = time.monotonic()
                h, w = frame.shape[:2]
                rgb = enhance(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                landmarks, world = tracker.detect(rgb, int((now - start) * 1000))
                enhance.note_hand(landmarks)
                self.tip.emit(self._pipeline.process(landmarks, world, w / h, now))

                dt = now - last
                last = now
                if dt > 0:
                    fps = 1 / dt if fps == 0 else fps * 0.9 + (1 / dt) * 0.1
                if self.debug_enabled:
                    pw = self.cfg.debug_preview_width
                    small = cv2.flip(cv2.resize(rgb, (pw, int(pw * h / w))), 1)
                    image = QImage(small.data, small.shape[1], small.shape[0],
                                   small.strides[0], QImage.Format.Format_RGB888).copy()
                    self.debug.emit(image, landmarks, fps, enhance.active)
        finally:
            tracker.close()
            self._capture.release()
