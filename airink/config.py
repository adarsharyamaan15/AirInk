"""Every tunable number lives here."""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path


def resource_path(relative: str) -> str:
    """Path to a bundled file, both from source and inside a PyInstaller app."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return str(base / relative)


@dataclass
class Config:
    # Camera
    camera_index: int = 0
    camera_width: int = 1280
    camera_height: int = 720
    camera_fps: int = 30

    # Tracking model
    model_path: str = field(default_factory=lambda: resource_path("assets/models/hand_landmarker.task"))
    min_detection_confidence: float = 0.4
    min_presence_confidence: float = 0.4
    min_tracking_confidence: float = 0.4

    # Low-light boost: frames darker than the threshold (average brightness,
    # 0..255) are brightened toward the target before tracking.
    lowlight_boost: bool = True
    lowlight_threshold: float = 95.0
    lowlight_target: float = 125.0
    lowlight_max_gain: float = 60.0
    lowlight_strong_gain: float = 4.0     # above this gain, use the heavy noise clean-up
    lowlight_work_width: int = 640        # frame is shrunk to this width for the heavy clean-up
    lowlight_blend: float = 0.3           # share of each new frame where nothing moved (lower = cleaner, laggier)
    lowlight_motion_levels: float = 3.0   # brightness change that counts as full motion
    lowlight_hand_memory_frames: int = 30 # keep exposing for the hand this long after losing it

    # Camera -> canvas mapping. The active zone is the part of the camera
    # frame that maps to the whole canvas (fractions of the frame).
    mirror: bool = True
    zone_height: float = 0.60
    zone_max_width: float = 0.85
    zone_center_x: float = 0.5
    zone_center_y: float = 0.5

    # One Euro Filter, in normalized canvas units (0..1).
    # Lower min_cutoff = steadier at rest. Higher beta = less lag when fast.
    filter_min_cutoff: float = 1.2
    filter_beta: float = 8.0
    filter_d_cutoff: float = 1.0
    lost_reset_s: float = 0.4  # forget filter history after the hand is gone this long

    # Finger pose. ratio = dist(tip, wrist) / dist(middle joint, wrist).
    finger_extended_ratio: float = 1.12
    finger_curled_ratio: float = 1.00

    # Pencil grip: thumb tip and index tip held together, like holding a pen.
    # Distances are fractions of the hand size (wrist to middle knuckle).
    pinch_close: float = 0.22       # tips closer than this -> grip closed (write)
    pinch_open: float = 0.38        # tips farther than this -> grip open (lift)
    point_min_thumb_gap: float = 0.60  # pointing only counts with the thumb well away from the
                                       # index tip, so opening a pencil grip lifts the pen
    pinch_min_reach: float = 0.50   # index tip must be this far from its knuckle (rules out a fist)

    # Learned grip (press G in the app to teach it). Used instead of the
    # pencil-grip rule above once a model exists.
    grip_on: float = 0.65           # probability above this -> writing
    grip_off: float = 0.40          # probability below this -> lifted
    grip_smooth: float = 0.5        # 0..1, how much of each new frame's answer to take
    grip_ready_s: float = 3.0       # "get ready" time before each recording
    grip_record_s: float = 15.0     # recording time for each of the two hand shapes
    grip_min_samples: int = 120     # per shape; fewer means the hand was not seen enough

    # Pen state timing (seconds).
    pen_down_s: float = 0.06  # pointing must hold this long before ink starts
    pen_up_s: float = 0.18    # stroke stays open this long through flicker / lost tracking

    # Open-palm clear.
    clear_delay_s: float = 0.25    # before the countdown ring appears
    clear_hold_s: float = 1.0      # ring duration
    clear_flicker_s: float = 0.15  # palm may drop out this long without resetting

    # Drawing
    min_point_distance_px: float = 1.5
    pen_width: float = 6.0
    pen_width_min: float = 2.0
    pen_width_max: float = 40.0
    pen_width_step: float = 2.0
    colors: tuple = (
        ("White", "#FFFFFF"),
        ("Yellow", "#FFD60A"),
        ("Cyan", "#40E0FF"),
        ("Pink", "#FF5CA8"),
        ("Green", "#4ADE80"),
    )
    background: str = "#000000"

    # Handwriting tidy-up
    tidy_auto: bool = True           # tidy by itself after a pause in writing
    tidy_delay_s: float = 1.8        # pause (pen lifted) before tidying
    tidy_min_confidence: float = 0.5 # below this the handwriting is left alone
    tidy_font: str = "Noteworthy"    # neat handwriting-style font; falls back to the system font
    tidy_image_width: int = 1600     # picture size given to the recogniser
    tidy_ink_width: float = 9.0

    # Casting to a Chromecast / Google TV
    cast_fps: int = 15
    cast_width: int = 1280
    cast_quality: int = 85

    # Debug preview
    debug_preview_width: int = 480


CFG = Config()
