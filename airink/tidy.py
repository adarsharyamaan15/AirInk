"""Handwriting tidy-up: read what was written and redraw it neatly.

Flow: strokes -> picture (dark ink on white) -> recogniser (background thread)
-> for each line it read, the strokes under that line become one TextItem.
Strokes it could not read (drawings, doodles) are left exactly as they were.
"""

from __future__ import annotations

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QObject, QPointF, QRunnable, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen

from airink import recognizer
from airink.config import Config
from airink.strokes import Stroke, TextItem


def stroke_path(points: list[QPointF]) -> QPainterPath:
    """Quadratic curves through the midpoints: smooth, no visible corners."""
    path = QPainterPath(points[0])
    for a, b in zip(points[1:-1], points[2:]):
        path.quadTo(a, (a + b) / 2)
    path.lineTo(points[-1])
    return path


def render_for_reading(strokes: list[Stroke], aspect: float, cfg: Config) -> bytes:
    """Draw strokes as dark ink on white, the way a recogniser likes it. PNG bytes."""
    w = cfg.tidy_image_width
    h = max(1, round(w / aspect))
    image = QImage(w, h, QImage.Format.Format_RGB32)
    image.fill(QColor("white"))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor("black"), cfg.tidy_ink_width, Qt.PenStyle.SolidLine,
                        Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    for stroke in strokes:
        pts = [QPointF(x * w, y * h) for x, y, _ in stroke.points]
        if len(pts) == 1:
            painter.drawPoint(pts[0])
        elif pts:
            painter.drawPath(stroke_path(pts))
    painter.end()
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    return bytes(data)


def match_lines(lines: list[recognizer.Line], strokes: list[Stroke], cfg: Config) -> list[tuple[list[Stroke], TextItem]]:
    """Pair each confidently read line with the strokes it covers."""
    results = []
    free = list(strokes)
    for line in sorted(lines, key=lambda l: -l.confidence):
        text = line.text.strip()
        if line.confidence < cfg.tidy_min_confidence or not any(c.isalnum() for c in text):
            continue
        pad_x, pad_y = line.w * 0.05 + 0.01, line.h * 0.25 + 0.01
        inside = []
        for stroke in free:
            left, top, right, bottom = stroke.bounds()
            cx, cy = (left + right) / 2, (top + bottom) / 2
            if line.x - pad_x <= cx <= line.x + line.w + pad_x and line.y - pad_y <= cy <= line.y + line.h + pad_y:
                inside.append(stroke)
        if not inside:
            continue
        free = [s for s in free if s not in inside]
        boxes = [s.bounds() for s in inside]
        left, top = min(b[0] for b in boxes), min(b[1] for b in boxes)
        right, bottom = max(b[2] for b in boxes), max(b[3] for b in boxes)
        results.append((inside, TextItem(text, inside[0].color, left, top, right - left, bottom - top)))
    return results


class TidySignals(QObject):
    done = Signal(object, object)  # the strokes that were read, list[recognizer.Line]


class TidyJob(QRunnable):
    """Runs the recogniser off the UI thread."""

    def __init__(self, strokes: list[Stroke], png: bytes, signals: TidySignals):
        super().__init__()
        self._strokes, self._png, self._signals = strokes, png, signals

    def run(self) -> None:
        try:
            lines = recognizer.recognize(self._png)
        except Exception:
            lines = []
        self._signals.done.emit(self._strokes, lines)
