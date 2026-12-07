"""Handwriting recognition, on the device.

Uses the text recogniser built into macOS (Apple's Vision framework): a neural
network that reads handwriting, with language correction. Nothing is sent
anywhere. Other systems have no backend yet; `available()` says so.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass


@dataclass
class Line:
    text: str
    confidence: float  # 0..1
    x: float           # box in image fractions, origin top-left
    y: float
    w: float
    h: float


def available() -> bool:
    if sys.platform != "darwin":
        return False
    try:
        import Vision  # noqa: F401
        return True
    except Exception:
        return False


def recognize(png: bytes) -> list[Line]:
    """Read the lines of text in a PNG image."""
    import Vision
    from Foundation import NSData

    request = Vision.VNRecognizeTextRequest.alloc().init()
    request.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelAccurate)
    request.setUsesLanguageCorrection_(True)
    data = NSData.dataWithBytes_length_(png, len(png))
    handler = Vision.VNImageRequestHandler.alloc().initWithData_options_(data, None)
    ok, _error = handler.performRequests_error_([request], None)
    if not ok:
        return []
    lines = []
    for observation in request.results() or []:
        candidates = observation.topCandidates_(1)
        if not candidates:
            continue
        box = observation.boundingBox()  # origin bottom-left
        lines.append(Line(str(candidates[0].string()), float(candidates[0].confidence()),
                          box.origin.x, 1.0 - box.origin.y - box.size.height, box.size.width, box.size.height))
    return lines
