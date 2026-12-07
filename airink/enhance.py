"""Make dark camera frames usable for hand tracking.

Hand tracking loses the hand in dim rooms (and a projector room is dim). What
hurts most is sensor noise, which gets amplified along with the picture. So
for dark frames we:

1. shrink the frame (averaging 4 pixels into 1 halves the noise; the tracker
   shrinks it further anyway),
2. average with the previous frames wherever nothing moved,
3. smooth what noise is left,
4. only then multiply the brightness up.

All of that is done in floating point, so the faint detail hiding between the
camera's whole-number brightness steps survives until after the gain.

Brightness is judged on the hand itself when we know where it is, so a hand in
shadow in front of a bright projector screen or window still gets boosted.
Bright frames pass through untouched.
"""

from __future__ import annotations

import cv2
import numpy as np

from airink.config import Config


class LowLightEnhancer:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self._level: float | None = None  # smoothed brightness, 0..255
        self._hand_box: tuple[float, float, float, float] | None = None
        self._hand_age = 0                # frames since the hand was last seen
        self._acc: np.ndarray | None = None
        self.active = False
        self.gain = 1.0

    def note_hand(self, landmarks) -> None:
        """Tell the enhancer where the hand is (frame fractions), or None."""
        if not landmarks:
            self._hand_age += 1
            if self._hand_age > self.cfg.lowlight_hand_memory_frames:
                self._hand_box = None
            return
        xs = [p[0] for p in landmarks]
        ys = [p[1] for p in landmarks]
        self._hand_box = (max(0.0, min(xs)), max(0.0, min(ys)), min(1.0, max(xs)), min(1.0, max(ys)))
        self._hand_age = 0

    def _brightness(self, rgb: np.ndarray) -> float:
        if self._hand_box is not None:
            h, w = rgb.shape[:2]
            x0, y0, x1, y1 = self._hand_box
            region = rgb[int(y0 * h):int(y1 * h) + 1:4, int(x0 * w):int(x1 * w) + 1:4]
            if region.size:
                return float(region.mean())
        return float(rgb[::16, ::16].mean())

    def __call__(self, rgb: np.ndarray) -> np.ndarray:
        if not self.cfg.lowlight_boost:
            self.active = False
            return rgb
        level = self._brightness(rgb)
        self._level = level if self._level is None else self._level * 0.85 + level * 0.15
        # Hysteresis so the boost doesn't flicker on and off at the threshold.
        limit = self.cfg.lowlight_threshold + (10 if self.active else 0)
        self.active = self._level < limit
        if not self.active:
            self.gain = 1.0
            self._acc = None
            return rgb
        self.gain = min(self.cfg.lowlight_max_gain, self.cfg.lowlight_target / max(self._level, 0.5))
        strong = self.gain >= self.cfg.lowlight_strong_gain

        if strong and rgb.shape[1] > self.cfg.lowlight_work_width:
            scale = self.cfg.lowlight_work_width / rgb.shape[1]
            frame = cv2.resize(rgb, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA).astype(np.float32)
        else:
            frame = rgb.astype(np.float32)

        if strong:
            if self._acc is None or self._acc.shape != frame.shape:
                self._acc = frame
            else:
                # Blend with the past where the picture is still; follow the
                # new frame where something moved, so the hand doesn't smear.
                moved = cv2.blur(np.abs(frame - self._acc).mean(axis=2), (9, 9))
                alpha = np.clip(self.cfg.lowlight_blend + moved / self.cfg.lowlight_motion_levels, 0.0, 1.0)
                self._acc = self._acc + alpha[:, :, None] * (frame - self._acc)
            frame = self._acc
        else:
            self._acc = None

        kernel = 7 if strong else 5
        frame = cv2.GaussianBlur(frame, (kernel, kernel), 0)
        return np.clip(frame * self.gain, 0, 255).astype(np.uint8)
