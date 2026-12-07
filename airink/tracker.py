"""MediaPipe Hand Landmarker wrapper."""

from __future__ import annotations

import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

from airink.config import Config


class HandTracker:
    def __init__(self, cfg: Config):
        options = vision.HandLandmarkerOptions(
            base_options=mp_python.BaseOptions(model_asset_path=cfg.model_path),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=1,
            min_hand_detection_confidence=cfg.min_detection_confidence,
            min_hand_presence_confidence=cfg.min_presence_confidence,
            min_tracking_confidence=cfg.min_tracking_confidence,
        )
        self._landmarker = vision.HandLandmarker.create_from_options(options)
        self._last_ts = -1

    def detect(self, rgb, timestamp_ms: int):
        """rgb: HxWx3 uint8. Returns (landmarks, world_landmarks) as lists of
        21 (x, y, z) tuples, or (None, None) when no hand is in view."""
        timestamp_ms = max(timestamp_ms, self._last_ts + 1)  # must strictly increase
        self._last_ts = timestamp_ms
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        result = self._landmarker.detect_for_video(image, timestamp_ms)
        if not result.hand_landmarks:
            return None, None
        landmarks = [(p.x, p.y, p.z) for p in result.hand_landmarks[0]]
        world = None
        if result.hand_world_landmarks:
            world = [(p.x, p.y, p.z) for p in result.hand_world_landmarks[0]]
        return landmarks, world

    def close(self) -> None:
        self._landmarker.close()
