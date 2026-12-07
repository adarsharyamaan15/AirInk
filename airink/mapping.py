"""Camera frame -> canvas coordinates (both normalized 0..1)."""

from __future__ import annotations

from airink.config import Config


def active_zone(cfg: Config, frame_aspect: float, canvas_aspect: float) -> tuple[float, float, float, float]:
    """The active zone as (left, top, width, height) in mirrored frame fractions.

    The zone has the canvas's shape in camera pixels, so a circle drawn in the
    air is a circle on the canvas.
    """
    h = cfg.zone_height
    w = h * canvas_aspect / frame_aspect
    if w > cfg.zone_max_width:
        w = cfg.zone_max_width
        h = w * frame_aspect / canvas_aspect
    return cfg.zone_center_x - w / 2, cfg.zone_center_y - h / 2, w, h


def camera_to_canvas(
    x: float, y: float, cfg: Config, frame_aspect: float, canvas_aspect: float
) -> tuple[float, float]:
    if cfg.mirror:
        x = 1.0 - x
    left, top, w, h = active_zone(cfg, frame_aspect, canvas_aspect)
    u = (x - left) / w
    v = (y - top) / h
    return min(1.0, max(0.0, u)), min(1.0, max(0.0, v))
