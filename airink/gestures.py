"""Hand pose -> pen state and the open-palm clear gesture."""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum

from airink.config import Config

WRIST = 0
THUMB_TIP = 4
INDEX_KNUCKLE = 5
INDEX_TIP = 8
MIDDLE_KNUCKLE = 9
# (middle joint, tip) for index, middle, ring, pinky
FINGERS = ((6, 8), (10, 12), (14, 16), (18, 20))


class Pose(Enum):
    NONE = "none"    # no hand
    POINT = "point"  # index out, middle and ring curled -> write
    PINCH = "pinch"  # pencil grip: thumb and index tips together -> write
    PALM = "palm"    # four fingers out -> hold to clear
    OTHER = "other"  # anything else (two fingers, fist...) -> pen up


class Pen(Enum):
    UP = "up"
    DOWN = "down"
    HOLD = "hold"  # stroke kept open, but no ink added (pose flicker / lost hand)


class PoseClassifier:
    """Classifies a hand from its 21 3D landmarks, with hysteresis per finger."""

    def __init__(self, cfg: Config):
        self.cfg = cfg
        self._extended = [False, False, False, False]
        self._pinched = False
        self.grip_model = None            # a trained GripModel, or None for the rule
        self.grip_probability: float | None = None

    def reset(self) -> None:
        self._extended = [False, False, False, False]
        self._pinched = False
        self.grip_probability = None

    def _learned_grip(self, features) -> bool:
        p = self.grip_model.probability(features)
        k = self.cfg.grip_smooth
        self.grip_probability = p if self.grip_probability is None else self.grip_probability * (1 - k) + p * k
        if self.grip_probability > self.cfg.grip_on:
            self._pinched = True
        elif self.grip_probability < self.cfg.grip_off:
            self._pinched = False
        return self._pinched

    def _thumb_gap(self, landmarks) -> tuple[float, float]:
        """(thumb tip to index tip, index tip to its knuckle), in hand sizes."""
        size = math.dist(landmarks[WRIST], landmarks[MIDDLE_KNUCKLE])
        if size < 1e-9:
            return 9.0, 0.0
        return (math.dist(landmarks[THUMB_TIP], landmarks[INDEX_TIP]) / size,
                math.dist(landmarks[INDEX_TIP], landmarks[INDEX_KNUCKLE]) / size)

    def _pencil_grip(self, gap: float, reach: float) -> bool:
        if reach < self.cfg.pinch_min_reach or gap > self.cfg.pinch_open:
            self._pinched = False
        elif gap < self.cfg.pinch_close:
            self._pinched = True
        return self._pinched

    def classify(self, landmarks, features=None) -> Pose:
        if not landmarks:
            self.reset()
            return Pose.NONE
        wrist = landmarks[WRIST]
        for i, (joint, tip) in enumerate(FINGERS):
            d_joint = math.dist(landmarks[joint], wrist)
            ratio = math.dist(landmarks[tip], wrist) / d_joint if d_joint > 1e-9 else 0.0
            if ratio > self.cfg.finger_extended_ratio:
                self._extended[i] = True
            elif ratio < self.cfg.finger_curled_ratio:
                self._extended[i] = False
        index, middle, ring, pinky = self._extended
        if index and middle and ring and pinky:
            self._pinched = False
            self.grip_probability = None
            return Pose.PALM
        gap, reach = self._thumb_gap(landmarks)
        if self.grip_model is not None and features is not None:
            if self._learned_grip(features):
                return Pose.PINCH
        elif not (middle and ring and pinky) and self._pencil_grip(gap, reach):
            return Pose.PINCH
        if index and not middle and not ring and gap > self.cfg.point_min_thumb_gap:
            return Pose.POINT
        return Pose.OTHER


@dataclass
class GestureState:
    pen: Pen
    clear_progress: float  # 0..1, ring fill
    clear_fired: bool      # True for exactly one update


class GestureDetector:
    """Debounced pen up/down and hold-to-clear. Time based, so FPS independent."""

    def __init__(self, cfg: Config):
        self.cfg = cfg
        self._down = False
        self._point_since: float | None = None
        self._away_since: float | None = None
        self._palm_since: float | None = None
        self._palm_last: float | None = None
        self._clear_latched = False

    def update(self, pose: Pose, t: float) -> GestureState:
        return GestureState(self._pen(pose, t), *self._clear(pose, t))

    def _pen(self, pose: Pose, t: float) -> Pen:
        pointing = pose in (Pose.POINT, Pose.PINCH)
        if not self._down:
            if not pointing:
                self._point_since = None
                return Pen.UP
            if self._point_since is None:
                self._point_since = t
            if t - self._point_since < self.cfg.pen_down_s:
                return Pen.UP
            self._down = True
            self._away_since = None
            return Pen.DOWN
        if pointing:
            self._away_since = None
            return Pen.DOWN
        if self._away_since is None:
            self._away_since = t
        if t - self._away_since < self.cfg.pen_up_s:
            return Pen.HOLD
        self._down = False
        self._point_since = None
        return Pen.UP

    def _clear(self, pose: Pose, t: float) -> tuple[float, bool]:
        if pose is Pose.PALM:
            self._palm_last = t
            if self._palm_since is None:
                self._palm_since = t
        elif self._palm_last is None or t - self._palm_last > self.cfg.clear_flicker_s:
            self._palm_since = None
            self._palm_last = None
            self._clear_latched = False
        if self._palm_since is None or self._clear_latched:
            return 0.0, False
        progress = (t - self._palm_since - self.cfg.clear_delay_s) / self.cfg.clear_hold_s
        if progress >= 1.0:
            self._clear_latched = True
            return 0.0, True
        return max(0.0, progress), False
