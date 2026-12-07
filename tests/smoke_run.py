"""Real run for a few seconds: opens the camera, counts tracking events, quits.

Run: python tests/smoke_run.py [seconds]
"""

import argparse
import sys
import time

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from airink.app import AirInk

seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 6
app = QApplication([])
app.setQuitOnLastWindowClosed(False)
airink = AirInk(app, argparse.Namespace(windowed=True, camera=0, screen=None, debug=True))
stats = {"events": 0, "hands": 0, "first": None, "last": None}


def count(ev):
    stats["events"] += 1
    stats["hands"] += ev.visible
    stats["first"] = stats["first"] or time.monotonic()
    stats["last"] = time.monotonic()


def hook():
    if airink.thread is not None:
        airink.thread.tip.connect(count)


QTimer.singleShot(int(seconds * 500), hook)


def finish():
    span = (stats["last"] - stats["first"]) if stats["events"] > 1 else 0
    print(f"screens={len(app.screens())} status={airink.canvas._status!r}")
    print(f"events={stats['events']} with_hand={stats['hands']} fps={(stats['events'] - 1) / span if span else 0:.1f}",
          flush=True)
    airink.quit()


QTimer.singleShot(int(seconds * 1000), finish)
app.exec()
