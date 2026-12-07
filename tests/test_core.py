"""Logic tests that need no camera and no window. Run: python -m pytest tests"""

import math
import random

from airink.config import Config
from airink.filter import OneEuroFilter
from airink.gestures import GestureDetector, Pen, Pose, PoseClassifier
from airink.mapping import active_zone, camera_to_canvas
from airink.pipeline import FingertipPipeline
from airink.strokes import Stroke, StrokeStore

CFG = Config()


def hand(index=True, middle=False, ring=False, pinky=False):
    """A synthetic 21-point hand. Extended fingers reach away from the wrist,
    curled ones fold back toward it."""
    pts = [(0.0, 0.0, 0.0)] * 21
    for (joint, tip_i), out, x in zip(((6, 8), (10, 12), (14, 16), (18, 20)),
                                      (index, middle, ring, pinky), (-0.03, -0.01, 0.01, 0.03)):
        pts[joint] = (x, -0.11, 0.0)
        pts[tip_i] = (x, -0.17, 0.0) if out else (x, -0.06, 0.02)
    pts[9] = (-0.01, -0.09, 0.0)   # middle knuckle: hand size 0.09
    pts[5] = (-0.03, -0.09, 0.0)   # index knuckle
    pts[4] = (0.06, -0.06, 0.0)    # thumb tip, out to the side
    return pts


def test_pose_classification():
    c = PoseClassifier(CFG)
    assert c.classify(hand(index=True)) is Pose.POINT
    assert c.classify(hand(index=True, middle=True)) is Pose.OTHER
    assert c.classify(hand(True, True, True, True)) is Pose.PALM
    assert c.classify(hand(index=False)) is Pose.OTHER
    assert c.classify(None) is Pose.NONE


def pencil_grip(gap=0.01):
    """Thumb tip and index tip together, other fingers curled, index bent but not folded."""
    pts = hand(index=False)
    pts[8] = (-0.04, -0.14, 0.03)           # index tip, reaching forward
    pts[4] = (-0.04 + gap, -0.14, 0.03)     # thumb tip
    return pts


def test_pencil_grip_writes_and_opening_it_lifts():
    c = PoseClassifier(CFG)
    assert c.classify(pencil_grip(gap=0.01)) is Pose.PINCH
    assert c.classify(pencil_grip(gap=0.03)) is Pose.PINCH   # hysteresis: still closed
    assert c.classify(pencil_grip(gap=0.05)) is Pose.OTHER   # opened: pen lifts
    assert c.classify(pencil_grip(gap=0.03)) is Pose.OTHER   # must close properly again
    fist = hand(index=False)
    fist[4] = fist[8]
    assert PoseClassifier(CFG).classify(fist) is Pose.OTHER  # thumb on a folded finger is not a grip
    g = GestureDetector(CFG)
    g.update(Pose.PINCH, 0.0)
    assert g.update(Pose.PINCH, 0.1).pen is Pen.DOWN


def test_low_light_boost():
    import numpy as np

    from airink.enhance import LowLightEnhancer

    e = LowLightEnhancer(CFG)
    bright = np.full((90, 160, 3), 150, np.uint8)
    assert e(bright) is bright and not e.active       # untouched
    e = LowLightEnhancer(CFG)
    dark = np.full((90, 160, 3), 12, np.uint8)
    out = e(dark)
    assert e.active and 100 < out.mean() < 150


def test_pen_debounce_and_hold():
    g = GestureDetector(CFG)
    assert g.update(Pose.POINT, 0.00).pen is Pen.UP      # not held long enough yet
    assert g.update(Pose.POINT, 0.07).pen is Pen.DOWN
    assert g.update(Pose.OTHER, 0.10).pen is Pen.HOLD    # brief flicker keeps the stroke open
    assert g.update(Pose.POINT, 0.13).pen is Pen.DOWN
    assert g.update(Pose.NONE, 0.16).pen is Pen.HOLD
    assert g.update(Pose.NONE, 0.40).pen is Pen.UP       # gone long enough: stroke ends
    assert g.update(Pose.POINT, 0.43).pen is Pen.UP      # needs to re-qualify


def test_clear_needs_a_held_palm_and_fires_once():
    g = GestureDetector(CFG)
    fired = 0
    t = 0.0
    peak = 0.0
    while t < 3.0:
        s = g.update(Pose.PALM, t)
        fired += s.clear_fired
        peak = max(peak, s.clear_progress)
        t += 1 / 30
    assert fired == 1 and 0.9 < peak < 1.0
    # A quick wave of the palm does nothing.
    g = GestureDetector(CFG)
    assert not any(g.update(Pose.PALM, i / 30).clear_fired for i in range(15))
    assert g.update(Pose.OTHER, 1.0).clear_progress == 0.0


def test_filter_steadies_jitter_but_follows_motion():
    random.seed(1)
    f = OneEuroFilter(CFG.filter_min_cutoff, CFG.filter_beta, CFG.filter_d_cutoff)
    raw, out = [], []
    for i in range(120):
        x = 0.5 + random.gauss(0, 0.002)
        raw.append(x)
        out.append(f(x, i / 30))
    spread = lambda v: max(v[30:]) - min(v[30:])
    assert spread(out) < spread(raw) * 0.5
    f.reset()
    for i in range(60):  # fast sweep across the canvas in 1 s
        y = f(i / 30 * 0.5, i / 30)
    assert abs(y - 59 / 30 * 0.5) < 0.03


def test_mapping_mirrors_and_keeps_shapes():
    assert camera_to_canvas(0.5, 0.5, CFG, 16 / 9, 16 / 10) == (0.5, 0.5)
    u, _ = camera_to_canvas(0.4, 0.5, CFG, 16 / 9, 16 / 10)
    assert u > 0.5  # hand moves to the camera's left = user's right
    assert camera_to_canvas(0.0, 0.0, CFG, 16 / 9, 16 / 10) == (1.0, 0.0)  # clamped
    for fa, ca in ((16 / 9, 16 / 10), (4 / 3, 16 / 9), (16 / 9, 4 / 3)):
        _, _, w, h = active_zone(CFG, fa, ca)
        assert math.isclose((w * fa) / h, ca)  # zone has the canvas's shape in pixels
        assert w <= CFG.zone_max_width + 1e-9 and h <= CFG.zone_height + 1e-9


def test_pipeline_end_to_end():
    p = FingertipPipeline(CFG)
    pens = []
    for i in range(10):
        lm = hand(index=True)
        lm[8] = (0.5 - i * 0.01, 0.5, 0.0)   # frame coords for the fingertip
        ev = p.process(lm, hand(index=True), 16 / 9, i / 30)
        pens.append(ev.pen)
    assert pens[0] is Pen.UP and pens[-1] is Pen.DOWN
    assert ev.visible and ev.x > 0.5 and abs(ev.y - 0.5) < 1e-6
    assert p.process(None, None, 16 / 9, 1.0).pen is Pen.HOLD  # stroke stays open briefly
    gone = p.process(None, None, 16 / 9, 1.3)
    assert not gone.visible and gone.pen is Pen.UP and (gone.x, gone.y) == (ev.x, ev.y)


def test_stroke_store_undo():
    s = StrokeStore()
    s.add(Stroke("#fff", 6))                       # empty strokes are ignored
    a, b = Stroke("#fff", 6, [(0.1, 0.1, 0.0)]), Stroke("#fff", 6, [(0.2, 0.2, 0.0)])
    s.add(a)
    s.add(b)
    assert s.items == [a, b]
    assert s.clear() and s.items == []
    assert s.undo() and s.items == [a, b]          # undo brings the board back
    assert s.undo() and s.items == [a]
    assert s.undo() and not s.undo()


def test_tidy_replaces_only_the_strokes_that_were_read():
    from airink.recognizer import Line
    from airink.strokes import TextItem
    from airink.tidy import match_lines

    word = [Stroke("#0ff", 6, [(0.10 + i * 0.05, 0.20, 0.0), (0.12 + i * 0.05, 0.28, 0.0)]) for i in range(4)]
    doodle = Stroke("#fff", 6, [(0.7, 0.7, 0.0), (0.8, 0.8, 0.0)])
    lines = [Line("Hi!!", 1.0, 0.09, 0.19, 0.20, 0.10),
             Line("zz", 0.3, 0.68, 0.68, 0.14, 0.14)]            # low confidence: ignored
    matches = match_lines(lines, word + [doodle], CFG)
    assert len(matches) == 1
    old, text = matches[0]
    assert old == word and text.text == "Hi!!" and text.color == "#0ff"
    assert abs(text.x - 0.10) < 1e-9 and abs(text.h - 0.08) < 1e-9   # box = what the strokes covered

    s = StrokeStore()
    for stroke in [doodle] + word:
        s.add(stroke)
    assert s.replace(old, [text])
    assert s.items == [doodle, text]               # drawing untouched, word became text
    assert s.undo() and s.items == [doodle] + word # undo gives the handwriting back
    assert not s.replace([Stroke("#fff", 6, [(0, 0, 0)])], [text])


def test_grip_model_learns_two_hand_shapes_and_drives_the_pen(tmp_path):
    import numpy as np

    from airink.grip_model import GripModel, hand_features, train

    rng = np.random.default_rng(0)

    def samples(make, n=150):
        out = []
        for _ in range(n):
            pts = np.array(make()) + rng.normal(0, 0.002, (21, 3))
            image = pts * 2 + 0.5
            out.append(hand_features(pts.tolist(), image.tolist(), 16 / 9))
        return out

    write = samples(lambda: pencil_grip(gap=rng.uniform(0.0, 0.02)))
    lift = samples(lambda: pencil_grip(gap=rng.uniform(0.045, 0.09))) + samples(lambda: hand(index=True, middle=True))
    assert write[0].shape == (73,)
    model = train(write, lift)
    assert model.accuracy > 0.95
    model.save(tmp_path / "grip.npz")
    model = GripModel.load(tmp_path / "grip.npz")
    assert model.probability(write[3]) > 0.9 and model.probability(lift[3]) < 0.1
    assert GripModel.load(tmp_path / "missing.npz") is None

    c = PoseClassifier(CFG)
    c.grip_model = model
    grip, opened = pencil_grip(gap=0.01), pencil_grip(gap=0.07)
    feats = lambda pts: hand_features(pts, (np.array(pts) * 2 + 0.5).tolist(), 16 / 9)
    assert [c.classify(grip, feats(grip)) for _ in range(3)][-1] is Pose.PINCH
    assert [c.classify(opened, feats(opened)) for _ in range(4)][-1] is not Pose.PINCH
    assert c.classify(hand(True, True, True, True), feats(hand(True, True, True, True))) is Pose.PALM
