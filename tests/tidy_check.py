"""End-to-end check of handwriting tidy-up (macOS): wobbly fake handwriting
goes onto the canvas, the recogniser reads it, neat text replaces it.

Run: QT_QPA_PLATFORM=offscreen python tests/tidy_check.py <out_dir>
"""

import sys
import time

import cv2
import numpy as np
from PySide6.QtWidgets import QApplication

from airink.canvas_window import CanvasWindow
from airink.config import CFG
from airink.strokes import Stroke, StrokeStore, TextItem

out = sys.argv[1]
rng = np.random.default_rng(3)


def fake_handwriting(text, x, y, height, font, color="#FFFFFF"):
    """Strokes traced from OpenCV's single-line fonts, with hand wobble added."""
    scale = 4.0
    (tw, th), base = cv2.getTextSize(text, font, scale, 2)
    img = np.zeros((th + base + 40, tw + 40), np.uint8)
    cv2.putText(img, text, (20, th + 20), font, scale, 255, 2, cv2.LINE_AA)
    contours, _ = cv2.findContours((img > 100).astype(np.uint8), cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
    k = height / th
    strokes = []
    for c in contours:
        pts = c[:, 0, :].astype(float)[::5]
        if len(pts) < 3:
            continue
        wobble = np.cumsum(rng.normal(0, 0.25, pts.shape), axis=0) * 0.12 + rng.normal(0, 0.5, pts.shape)
        pts = (pts + wobble) * k
        strokes.append(Stroke(color, 5, [(x + px / 1280, y + py / 800, 0.0) for px, py in pts]))
    return strokes


app = QApplication([])
store = StrokeStore()
canvas = CanvasWindow(CFG, store)
canvas.resize(1280, 800)
canvas.show()
app.processEvents()

written = (fake_handwriting("Hello world", 0.08, 0.10, 0.9 * 70, cv2.FONT_HERSHEY_SCRIPT_SIMPLEX)
           + fake_handwriting("AIR INK 2026", 0.12, 0.42, 0.9 * 60, cv2.FONT_HERSHEY_SIMPLEX, "#40E0FF"))
doodle = Stroke("#FFD60A", 6, [(0.75 + 0.08 * np.cos(a), 0.78 + 0.12 * np.sin(a), 0.0) for a in np.linspace(0, 6.3, 60)])
for stroke in written + [doodle]:
    canvas._current = stroke
    canvas._commit()
canvas._tidy_timer.stop()
app.processEvents()
canvas.grab().save(f"{out}/tidy_1_handwriting.png")

start = time.time()
canvas.tidy_now()
while not any(isinstance(i, TextItem) for i in store.items) and time.time() - start < 120:
    app.processEvents()
    time.sleep(0.02)
print(f"recognition took {time.time() - start:.1f} s")
texts = [i.text for i in store.items if isinstance(i, TextItem)]
print("read:", texts)
print("strokes left as drawings:", sum(isinstance(i, Stroke) for i in store.items))
app.processEvents()
canvas.grab().save(f"{out}/tidy_2_tidied.png")

assert texts, "Handwriting recognition produced no text within 120 seconds"

t2 = time.time()
more = fake_handwriting("second try", 0.1, 0.72, 0.9 * 60, cv2.FONT_HERSHEY_SCRIPT_SIMPLEX)
for stroke in more:
    canvas._current = stroke
    canvas._commit()
canvas._tidy_timer.stop()
canvas._tidy_pending()
while sum(isinstance(i, TextItem) for i in store.items) < len(texts) + 1 and time.time() - t2 < 60:
    app.processEvents()
    time.sleep(0.02)
print(f"second recognition took {time.time() - t2:.2f} s:", [i.text for i in store.items if isinstance(i, TextItem)][len(texts):])

assert sum(isinstance(i, TextItem) for i in store.items) > len(texts), "Second recognition produced no new text"
before_undo = list(store.items)
canvas.undo()
assert store.items != before_undo, "Undo did not change the canvas"
canvas.undo()
print("after undo x2, text items:", sum(isinstance(i, TextItem) for i in store.items))
