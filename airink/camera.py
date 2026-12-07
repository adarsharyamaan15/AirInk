"""Webcam access through OpenCV."""

from __future__ import annotations

import sys

import cv2

from airink.config import Config


def list_cameras() -> list[str]:
    """Camera names, in the order OpenCV indexes them (best effort)."""
    try:
        from PySide6.QtMultimedia import QMediaDevices

        return [d.description() for d in QMediaDevices.videoInputs()]
    except Exception:
        return []


def open_camera(cfg: Config, index: int) -> cv2.VideoCapture | None:
    """Open a camera. Call this on the main thread: on macOS the first call
    shows the system camera-permission prompt, which only works from there."""
    backend = cv2.CAP_AVFOUNDATION if sys.platform == "darwin" else cv2.CAP_ANY
    cap = cv2.VideoCapture(index, backend)
    if not cap.isOpened():
        cap.release()
        return None
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, cfg.camera_width)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, cfg.camera_height)
    cap.set(cv2.CAP_PROP_FPS, cfg.camera_fps)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    return cap
