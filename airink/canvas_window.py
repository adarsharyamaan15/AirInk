"""The matte-black canvas: persistent ink, the live stroke and the fingertip cursor."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, QThreadPool, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QWidget

from airink.config import Config
from airink.gestures import Pen
from airink.grip_trainer import GripTrainer
from airink.pipeline import TipEvent
from airink import recognizer
from airink.strokes import Stroke, StrokeStore, TextItem
from airink.tidy import TidyJob, TidySignals, match_lines, render_for_reading, stroke_path

HELP_TEXT = (
    ("Gestures", (
        ("Point with your index finger", "Write"),
        ("Pencil grip: thumb and index tips together", "Write"),
        ("Open the grip, raise two fingers, or make a fist", "Move without ink"),
        ("Pause after writing", "Handwriting is tidied into text"),
        ("Hold an open palm", "Clear the board"),
    )),
    ("Keys", (
        ("F", "Full screen on / off"),
        ("M", "Move canvas to the next display"),
        ("C", "Clear"),
        ("Z", "Undo (also turns tidied text back into handwriting)"),
        ("T", "Auto tidy-up on / off"),
        ("Enter", "Tidy handwriting now"),
        ("G", "Teach AirInk your own writing grip (about 40 seconds)"),
        ("Shift+G", "Reset the taught grip"),
        ("1 - 5", "Ink colour"),
        ("[  ]", "Thinner / thicker pen"),
        ("D", "Camera debug window"),
        ("K", "Controls window (camera, colours, grip, casting)"),
        ("Shift+C", "Cast to a Chromecast / Google TV"),
        ("H", "This help"),
        ("Esc", "Leave full screen"),
    )),
)


class CanvasWindow(QWidget):
    aspect_changed = Signal(float)
    closed = Signal()

    def __init__(self, cfg: Config, store: StrokeStore):
        super().__init__()
        self.cfg = cfg
        self.store = store
        self.color = cfg.colors[0][1]
        self.pen_width = cfg.pen_width
        self._ink: QPixmap | None = None
        self._current: Stroke | None = None
        self._tip: TipEvent | None = None
        self._status = ""
        self._toast = ""
        self._help = False
        self._toast_timer = QTimer(self, singleShot=True, interval=1400)  # longer for long messages, see toast()
        self._toast_timer.timeout.connect(self._clear_toast)

        # Teaching the writing grip
        self.trainer = GripTrainer(cfg, self)
        self.trainer.changed.connect(self.update)

        # Handwriting tidy-up
        self.tidy_auto = cfg.tidy_auto and recognizer.available()
        self._untidied: list[Stroke] = []  # strokes written since the last tidy-up
        self._tidy_timer = QTimer(self, singleShot=True, interval=int(cfg.tidy_delay_s * 1000))
        self._tidy_timer.timeout.connect(self._tidy_pending)
        self._tidy_signals = TidySignals(self)
        self._tidy_signals.done.connect(self._on_tidied)

        self.setWindowTitle("AirInk")
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.setCursor(Qt.CursorShape.BlankCursor)
        self.setMinimumSize(480, 300)

    # ---- input from the tracker -------------------------------------------

    def handle_tip(self, ev: TipEvent) -> None:
        self._tip = ev
        if self.trainer.active:  # teaching the grip: record, don't draw
            self.trainer.feed(ev)
            self.update()
            return
        if ev.clear_fired:
            self.clear()
        if ev.pen is Pen.DOWN and ev.visible:
            if self._current is None:
                self._current = Stroke(self.color, self.pen_width)
                self._tidy_timer.stop()
            self._add_point(ev)
        elif ev.pen is Pen.UP:
            self._commit()
        self.update()

    def _add_point(self, ev: TipEvent) -> None:
        pts = self._current.points
        if pts:
            dx = (ev.x - pts[-1][0]) * self.width()
            dy = (ev.y - pts[-1][1]) * self.height()
            if dx * dx + dy * dy < self.cfg.min_point_distance_px ** 2:
                return
        pts.append((ev.x, ev.y, ev.t))

    def _commit(self) -> None:
        if self._current is None:
            return
        stroke, self._current = self._current, None
        self.store.add(stroke)
        if self._ink is not None and stroke.points:
            painter = QPainter(self._ink)
            self._paint_stroke(painter, stroke)
            painter.end()
        if stroke.points:
            self._untidied.append(stroke)
            if self.tidy_auto:
                self._tidy_timer.start()

    # ---- handwriting tidy-up -----------------------------------------------

    def toggle_tidy(self) -> None:
        if not recognizer.available():
            self.toast("Handwriting tidy-up needs macOS for now")
            return
        self.tidy_auto = not self.tidy_auto
        self.toast("Auto tidy-up on" if self.tidy_auto else "Auto tidy-up off")
        if self.tidy_auto and self._untidied:
            self._tidy_timer.start()
        elif not self.tidy_auto:
            self._tidy_timer.stop()

    def tidy_now(self) -> None:
        """Tidy what was just written; if nothing is waiting, try all handwriting on the board."""
        if not recognizer.available():
            self.toast("Handwriting tidy-up needs macOS for now")
            return
        self._commit()
        if not self._untidied:
            self._untidied = [item for item in self.store.items if isinstance(item, Stroke)]
        if not self._untidied:
            self.toast("Nothing to tidy")
            return
        self.toast("Reading...")
        self._tidy_pending()

    def _tidy_pending(self) -> None:
        self._tidy_timer.stop()
        if self._current is not None:  # still writing; the next pen lift restarts the timer
            return
        on_board = {id(item) for item in self.store.items}
        strokes = [s for s in self._untidied if id(s) in on_board]
        self._untidied = []
        if not strokes or self.height() == 0:
            return
        png = render_for_reading(strokes, self.width() / self.height(), self.cfg)
        QThreadPool.globalInstance().start(TidyJob(strokes, png, self._tidy_signals))

    def _on_tidied(self, strokes: list, lines: list) -> None:
        matches = match_lines(lines, strokes, self.cfg)
        words = []
        for old, text_item in matches:
            if self.store.replace(old, [text_item]):
                words.append(text_item.text)
        if words:
            self._rebuild_ink()
            self.toast("Tidied: " + "  /  ".join(words) + "   (Z for your handwriting)")

    # ---- actions -----------------------------------------------------------

    def clear(self) -> None:
        self._commit()
        self._untidied = []
        self._tidy_timer.stop()
        if self.store.clear():
            self._rebuild_ink()
            self.toast("Cleared  (Z to undo)")

    def undo(self) -> None:
        self._tidy_timer.stop()
        self._untidied = []
        if self._current is not None:
            self._current = None
        elif not self.store.undo():
            return
        self._rebuild_ink()
        self.toast("Undo")

    def set_color(self, index: int) -> None:
        name, self.color = self.cfg.colors[index]
        self.toast(name)

    def set_pen_width(self, width: float) -> None:
        self.pen_width = min(self.cfg.pen_width_max, max(self.cfg.pen_width_min, width))
        self.toast(f"Pen {self.pen_width:g} px")

    def change_pen_width(self, direction: int) -> None:
        self.set_pen_width(self.pen_width + direction * self.cfg.pen_width_step)

    def toggle_help(self) -> None:
        self._help = not self._help
        self.update()

    def toggle_fullscreen(self) -> None:
        self.showNormal() if self.isFullScreen() else self.showFullScreen()

    def start_grip_training(self) -> None:
        self._commit()
        self._tidy_timer.stop()
        self._help = False
        self.trainer.start()

    def leave_fullscreen(self) -> None:
        if self.trainer.active:
            self.trainer.cancel()
        elif self._help:
            self.toggle_help()
        elif self.isFullScreen():
            self.showNormal()

    def move_to_screen(self, screen) -> None:
        """Move to another display, keeping full screen if it was on."""
        was_full = self.isFullScreen()
        if was_full:
            self.showNormal()

        def place() -> None:
            self.setScreen(screen)
            area = screen.availableGeometry()
            w, h = int(area.width() * 0.7), int(area.height() * 0.7)
            self.setGeometry(area.x() + (area.width() - w) // 2, area.y() + (area.height() - h) // 2, w, h)
            if was_full:
                self.showFullScreen()

        # macOS animates out of full screen; moving mid-animation is ignored.
        QTimer.singleShot(900 if was_full else 0, place)

    def set_status(self, text: str) -> None:
        self._status = text
        self.update()

    def toast(self, text: str) -> None:
        self._toast = text
        self._toast_timer.start(1400 + 45 * len(text))
        self.update()

    def _clear_toast(self) -> None:
        self._toast = ""
        self.update()

    # ---- painting ----------------------------------------------------------

    def _rebuild_ink(self) -> None:
        dpr = self.devicePixelRatioF()
        self._ink = QPixmap(int(self.width() * dpr), int(self.height() * dpr))
        self._ink.setDevicePixelRatio(dpr)
        self._ink.fill(QColor(self.cfg.background))
        painter = QPainter(self._ink)
        for item in self.store.items:
            if isinstance(item, TextItem):
                self._paint_text_item(painter, item)
            else:
                self._paint_stroke(painter, item)
        painter.end()
        self.update()

    def _paint_text_item(self, painter: QPainter, item: TextItem) -> None:
        """Draw tidied text in the box the handwriting covered: same place, same size."""
        box = QRectF(item.x * self.width(), item.y * self.height(),
                     max(1.0, item.w * self.width()), max(1.0, item.h * self.height()))
        font = QFont(self.cfg.tidy_font)
        font.setPixelSize(100)
        ink = QFontMetricsF(font).tightBoundingRect(item.text)
        if ink.width() <= 0 or ink.height() <= 0:
            return
        # As tall as the handwriting, but never wider than it was (by much).
        scale = min(box.height() / ink.height(), box.width() * 1.1 / ink.width())
        scale = max(scale, 14 / 100)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        painter.setFont(font)
        painter.setPen(QColor(item.color))
        painter.translate(box.left(), box.center().y())
        painter.scale(scale, scale)
        painter.drawText(QPointF(-ink.left(), -ink.center().y()), item.text)
        painter.restore()

    def _paint_stroke(self, painter: QPainter, stroke: Stroke) -> None:
        w, h = self.width(), self.height()
        pts = [QPointF(x * w, y * h) for x, y, _ in stroke.points]
        if not pts:
            return
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        color = QColor(stroke.color)
        if len(pts) == 1:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(color)
            painter.drawEllipse(pts[0], stroke.width / 2, stroke.width / 2)
            return
        path = stroke_path(pts)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(color, stroke.width, Qt.PenStyle.SolidLine,
                            Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.drawPath(path)

    def resizeEvent(self, event) -> None:
        self._rebuild_ink()
        if self.height() > 0:
            self.aspect_changed.emit(self.width() / self.height())

    def closeEvent(self, event) -> None:
        self.closed.emit()
        super().closeEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        if self._ink is None:
            painter.fillRect(self.rect(), QColor(self.cfg.background))
        else:
            painter.drawPixmap(0, 0, self._ink)
        if self._current is not None:
            self._paint_stroke(painter, self._current)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._paint_cursor(painter)
        self._paint_text(painter)
        if self._help:
            self._paint_help(painter)
        if self.trainer.active:
            self._paint_trainer(painter)
        painter.end()

    def _paint_cursor(self, painter: QPainter) -> None:
        ev = self._tip
        if ev is None or not ev.visible:
            return
        pos = QPointF(ev.x * self.width(), ev.y * self.height())
        color = QColor(self.color)
        if ev.clear_progress > 0:
            ring = QRectF(pos.x() - 30, pos.y() - 30, 60, 60)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(255, 255, 255, 50), 5))
            painter.drawEllipse(ring)
            painter.setPen(QPen(QColor("#FF453A"), 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawArc(ring, 90 * 16, int(-360 * 16 * ev.clear_progress))
        if ev.pen is Pen.UP:  # hollow ring: pen is lifted
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(color, 2))
            painter.drawEllipse(pos, 9, 9)
        else:  # filled dot: writing
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(color)
            radius = max(4.0, self.pen_width / 2 + 2)
            painter.drawEllipse(pos, radius, radius)

    def _paint_text(self, painter: QPainter) -> None:
        font = QFont(self.font())
        font.setPixelSize(max(15, self.height() // 45))
        painter.setFont(font)
        if self._status:
            painter.setPen(QColor(200, 200, 200))
            painter.drawText(self.rect().adjusted(60, 60, -60, -60),
                             Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, self._status)
        elif not self._help and not self.store.items and self._current is None \
                and (self._tip is None or not self._tip.visible):
            painter.setPen(QColor(90, 90, 90))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter,
                             "Point your index finger at the camera to write\n\nH for help")
        if self._toast:
            painter.setPen(QColor(150, 150, 150))
            painter.drawText(self.rect().adjusted(0, 0, 0, -30),
                             Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom, self._toast)

    def _paint_trainer(self, painter: QPainter) -> None:
        t = self.trainer
        painter.fillRect(self.rect(), QColor(0, 0, 0, 215))
        size = max(16, self.height() // 36)
        font = QFont(self.font())
        cx = self.width() / 2
        y = self.height() * 0.26

        font.setPixelSize(int(size * 0.8))
        painter.setFont(font)
        painter.setPen(QColor(150, 150, 150))
        painter.drawText(QRectF(0, y, self.width(), size * 1.4), Qt.AlignmentFlag.AlignHCenter,
                         f"Teaching your grip   ·   {t.step_label}   ·   Esc to cancel")
        y += size * 2.2
        font.setPixelSize(int(size * 1.7))
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor("#FF453A") if t.recording else QColor(255, 255, 255))
        painter.drawText(QRectF(0, y, self.width(), size * 2.4), Qt.AlignmentFlag.AlignHCenter,
                         ("●  " if t.recording else "") + t.title)
        y += size * 3.2
        font.setPixelSize(size)
        font.setBold(False)
        painter.setFont(font)
        painter.setPen(QColor(230, 230, 230))
        painter.drawText(QRectF(0, y, self.width(), size * 3.2), Qt.AlignmentFlag.AlignHCenter, t.instruction)
        y += size * 4.4
        bar = QRectF(cx - self.width() * 0.2, y, self.width() * 0.4, 8)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(60, 60, 60))
        painter.drawRoundedRect(bar, 4, 4)
        painter.setBrush(QColor("#FF453A") if t.recording else QColor(200, 200, 200))
        painter.drawRoundedRect(QRectF(bar.x(), bar.y(), bar.width() * t.progress, 8), 4, 4)
        if not t.hand_visible:
            y += size * 1.6
            painter.setPen(QColor("#FFD60A"))
            painter.drawText(QRectF(0, y, self.width(), size * 1.6), Qt.AlignmentFlag.AlignHCenter,
                             "I can't see your hand. Move it into the camera view")

    def _paint_help(self, painter: QPainter) -> None:
        painter.fillRect(self.rect(), QColor(0, 0, 0, 225))
        size = max(14, self.height() // 48)
        font = QFont(self.font())
        font.setPixelSize(size)
        bold = QFont(font)
        bold.setBold(True)
        line = int(size * 1.9)
        rows = sum(len(items) + 2 for _, items in HELP_TEXT) - 1
        col = min(self.width() - 80, size * 34)
        x = (self.width() - col) // 2
        y = (self.height() - rows * line) // 2 + size
        for title, items in HELP_TEXT:
            painter.setFont(bold)
            painter.setPen(QColor(self.color))
            painter.drawText(x, y, title)
            y += line
            painter.setFont(font)
            for left, right in items:
                painter.setPen(QColor(235, 235, 235))
                painter.drawText(x, y, left)
                painter.setPen(QColor(150, 150, 150))
                painter.drawText(x + int(col * 0.58), y, right)
                y += line
            y += line
