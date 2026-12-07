"""Offscreen check of the 'teach my grip' flow, using a real hand photo for one
shape and another photo for the other (stand-ins for a live hand).

Run: QT_QPA_PLATFORM=offscreen python tests/grip_check.py <photo_dir> <out_dir>
"""

import sys
import time

import cv2
import numpy as np
from PySide6.QtWidgets import QApplication

from airink.canvas_window import CanvasWindow
from airink.config import CFG
from airink.pipeline import FingertipPipeline
from airink.strokes import StrokeStore
from airink.tracker import HandTracker

photos, out = sys.argv[1], sys.argv[2]
CFG.grip_ready_s, CFG.grip_record_s, CFG.grip_min_samples = 0.4, 2.5, 40  # short, for the test
app = QApplication([])
canvas = CanvasWindow(CFG, StrokeStore())
canvas.resize(1280, 800)
canvas.show()
result = {}
canvas.trainer.finished.connect(lambda model, msg: result.update(model=model, msg=msg))

rng = np.random.default_rng(0)
images = {n: cv2.cvtColor(cv2.imread(f"{photos}/{n}.jpg"), cv2.COLOR_BGR2RGB) for n in ("pointing_up", "victory")}
tracker = HandTracker(CFG)
pipe = FingertipPipeline(CFG)
canvas.start_grip_training()
shot = False
i = 0
while canvas.trainer.active:
    # "write" phase sees the pointing photo, "lift" phase the victory photo
    name = "pointing_up" if canvas.trainer._step < 2 else "victory"
    img = np.clip(images[name] + rng.normal(0, 6, images[name].shape), 0, 255).astype(np.uint8)
    lm, world = tracker.detect(img, i * 33)
    i += 1
    canvas.handle_tip(pipe.process(lm, world, 1.0, time.monotonic()))
    app.processEvents()
    if canvas.trainer.recording and not shot and canvas.trainer.progress > 0.5:
        canvas.grab().save(f"{out}/grip_training.png")
        shot = True
print(result["msg"])
model = result["model"]
assert model is not None
pipe.set_grip_model(model)
for name in ("pointing_up", "victory"):
    for _ in range(6):
        lm, world = tracker.detect(images[name], i * 33)
        i += 1
        ev = pipe.process(lm, world, 1.0, time.monotonic())
    print(f"{name:12s} -> pose {ev.pose.value:6s} learned grip {ev.grip:.0%}")
