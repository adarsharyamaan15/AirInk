"""Offscreen check of the canvas: feed synthetic fingertip events, save PNGs.

Run: QT_QPA_PLATFORM=offscreen python tests/render_check.py <out_dir>
"""

import math
import sys

from PySide6.QtWidgets import QApplication

from airink.canvas_window import CanvasWindow
from airink.config import CFG
from airink.gestures import Pen, Pose
from airink.pipeline import TipEvent
from airink.strokes import StrokeStore

out = sys.argv[1]
app = QApplication([])
store = StrokeStore()
canvas = CanvasWindow(CFG, store)
canvas.resize(1280, 800)
canvas.show()
app.processEvents()
canvas.grab().save(f"{out}/1_idle.png")

t = 0.0


def feed(x, y, pen, pose=Pose.POINT, progress=0.0, fired=False, visible=True):
    global t
    t += 1 / 30
    canvas.handle_tip(TipEvent(visible, x, y, pen, pose, progress, fired, t))


# A spiral in white, then a wave in cyan with a thicker pen.
for i in range(140):
    a = i / 10
    feed(0.3 + 0.012 * a * math.cos(a), 0.45 + 0.02 * a * math.sin(a), Pen.DOWN)
feed(0.5, 0.5, Pen.UP, Pose.OTHER)
canvas.set_color(2)
canvas.set_pen_width(12)
for i in range(80):
    feed(0.55 + i * 0.005, 0.5 + 0.2 * math.sin(i / 8), Pen.DOWN)
assert len(store.items) == 1 and canvas._current is not None
canvas.grab().save(f"{out}/2_drawing.png")

feed(0.95, 0.5, Pen.UP, Pose.OTHER)
assert len(store.items) == 2
feed(0.75, 0.25, Pen.UP, Pose.PALM, progress=0.6)
canvas.grab().save(f"{out}/3_clear_ring.png")

canvas.resize(900, 700)          # ink must survive a resize
app.processEvents()
canvas.grab().save(f"{out}/4_resized.png")

feed(0.75, 0.25, Pen.UP, Pose.PALM, fired=True)
assert store.items == []
canvas.undo()
assert len(store.items) == 2
canvas.undo()
assert len(store.items) == 1
canvas.toggle_help()
canvas.grab().save(f"{out}/5_help.png")
print("render check ok")
