"""Camera preview with hand landmarks, the active zone and FPS."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import QWidget

from airink.config import Config
from airink.gestures import INDEX_TIP
from airink.mapping import active_zone
from airink.pipeline import TipEvent

BONES = ((0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8), (5, 9), (9, 10),
         (10, 11), (11, 12), (9, 13), (13, 14), (14, 15), (15, 16), (13, 17), (17, 18),
         (18, 19), (19, 20), (0, 17))


class DebugWindow(QWidget):
    def __init__(self, cfg: Config):
        super().__init__()
        self.cfg = cfg
        self.canvas_aspect = 16 / 10
        self._image: QImage | None = None
        self._landmarks = None
        self._fps = 0.0
        self._boosted = False
        self._event: TipEvent | None = None
        self.setWindowTitle("AirInk camera debug")
        self.resize(cfg.debug_preview_width, int(cfg.debug_preview_width * 9 / 16))

    def set_frame(self, image: QImage, landmarks, fps: float, boosted: bool = False) -> None:
        self._image, self._landmarks, self._fps, self._boosted = image, landmarks, fps, boosted
        self.update()

    def set_event(self, ev: TipEvent) -> None:
        self._event = ev

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), Qt.GlobalColor.black)
        if self._image is None:
            painter.setPen(QColor(180, 180, 180))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Waiting for the camera...")
            return
        iw, ih = self._image.width(), self._image.height()
        scale = min(self.width() / iw, self.height() / ih)
        view = QRectF((self.width() - iw * scale) / 2, (self.height() - ih * scale) / 2, iw * scale, ih * scale)
        painter.drawImage(view, self._image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        left, top, w, h = active_zone(self.cfg, iw / ih, self.canvas_aspect)
        painter.setPen(QPen(QColor(255, 255, 255, 170), 1.5, Qt.PenStyle.DashLine))
        painter.drawRect(QRectF(view.x() + left * view.width(), view.y() + top * view.height(),
                                w * view.width(), h * view.height()))

        if self._landmarks:
            flip = self.cfg.mirror  # the preview image is mirrored
            pts = [QPointF(view.x() + ((1 - x) if flip else x) * view.width(), view.y() + y * view.height())
                   for x, y, _ in self._landmarks]
            painter.setPen(QPen(QColor(64, 224, 255, 200), 2))
            for a, b in BONES:
                painter.drawLine(pts[a], pts[b])
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#FF453A"))
            painter.drawEllipse(pts[INDEX_TIP], 6, 6)

        info = f"{self._fps:4.0f} fps"
        if self._event is not None:
            info += f"   pose: {self._event.pose.value}   pen: {self._event.pen.value}"
            if self._event.grip is not None:
                info += f"   learned grip: {self._event.grip * 100:.0f}%"
        if self._boosted:
            info += "   low-light boost ON"
        painter.fillRect(QRectF(0, 0, self.width(), 24), QColor(0, 0, 0, 160))
        painter.setPen(Qt.GlobalColor.white)
        painter.drawText(8, 17, info)
