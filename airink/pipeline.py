"""Landmarks -> one smoothed fingertip event per frame. No Qt, no camera."""

from __future__ import annotations

from dataclasses import dataclass

from airink.config import Config
from airink.filter import PointFilter
from airink.grip_model import hand_features
from airink.gestures import INDEX_TIP, GestureDetector, Pen, Pose, PoseClassifier
from airink.mapping import camera_to_canvas


@dataclass
class TipEvent:
    visible: bool          # is a hand in view
    x: float               # fingertip on the canvas, 0..1
    y: float
    pen: Pen
    pose: Pose
    clear_progress: float  # 0..1
    clear_fired: bool
    t: float               # seconds
    features: object = None       # hand-shape numbers for the grip model (None when no hand)
    grip: float | None = None     # learned-grip probability, when a model is in use


class FingertipPipeline:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.canvas_aspect = 16 / 10
        self._classifier = PoseClassifier(cfg)
        self._gestures = GestureDetector(cfg)
        self._filter = PointFilter(cfg.filter_min_cutoff, cfg.filter_beta, cfg.filter_d_cutoff)
        self._last = (0.5, 0.5)
        self._last_seen: float | None = None

    def process(self, landmarks, world_landmarks, frame_aspect: float, t: float) -> TipEvent:
        """landmarks: 21 (x, y, z) in frame fractions, or None when no hand.
        world_landmarks: the same points in metres (used for the pose)."""
        if not landmarks:
            if self._last_seen is not None and t - self._last_seen > self.cfg.lost_reset_s:
                self._filter.reset()
                self._last_seen = None
            g = self._gestures.update(self._classifier.classify(None), t)
            return TipEvent(False, *self._last, g.pen, Pose.NONE, g.clear_progress, g.clear_fired, t)

        features = hand_features(world_landmarks or landmarks, landmarks, frame_aspect)
        pose = self._classifier.classify(world_landmarks or landmarks, features)
        g = self._gestures.update(pose, t)
        tip = landmarks[INDEX_TIP]
        u, v = camera_to_canvas(tip[0], tip[1], self.cfg, frame_aspect, self.canvas_aspect)
        self._last = self._filter(u, v, t)
        self._last_seen = t
        return TipEvent(True, *self._last, g.pen, pose, g.clear_progress, g.clear_fired, t,
                        features, self._classifier.grip_probability)

    def set_grip_model(self, model) -> None:
        self._classifier.grip_model = model
        self._classifier.grip_probability = None
