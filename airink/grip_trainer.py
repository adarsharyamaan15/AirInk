"""Teach AirInk your writing grip: record two hand shapes, then train the network."""

from __future__ import annotations

import time

from PySide6.QtCore import QObject, QTimer, Signal

from airink.config import Config
from airink.grip_model import train
from airink.pipeline import TipEvent


class GripTrainer(QObject):
    changed = Signal()               # repaint the overlay
    finished = Signal(object, str)   # GripModel or None, message for the user

    def __init__(self, cfg: Config, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.active = False
        self._timer = QTimer(self, interval=50)
        self._timer.timeout.connect(self._tick)
        # (title, instruction, seconds, what to record)
        self._steps = (
            ("Get ready", "Hold your hand the way you want to WRITE\n(for example, a pencil grip)",
             cfg.grip_ready_s, None),
            ("Recording your writing grip", ("Keep the grip. Move your hand around slowly,\nas if you were writing",
                                             "Keep the grip. Now tilt your hand a little,\nleft and right, up and down",
                                             "Keep the grip. Now move a bit closer to the camera,\nthen a bit farther away"),
             cfg.grip_record_s, "write"),
            ("Get ready", "Now LIFT the pen: open the grip the way you would\nto move without writing",
             cfg.grip_ready_s, None),
            ("Recording your lifted hand", ("Keep it lifted. Move your hand around slowly",
                                            "Still lifted. Now relax your hand\na few different ways",
                                            "Still lifted. Tilt your hand, and move it\ncloser and farther away"),
             cfg.grip_record_s, "lift"),
        )
        self._step = 0
        self._started = 0.0
        self._samples: dict[str, list] = {"write": [], "lift": []}
        self.hand_visible = False

    # What the overlay shows
    @property
    def title(self) -> str:
        return self._steps[self._step][0]

    @property
    def instruction(self) -> str:
        text = self._steps[self._step][1]
        if isinstance(text, tuple):  # recording: the prompt changes so the samples vary
            text = text[min(len(text) - 1, int(self.progress * len(text)))]
        return text

    @property
    def recording(self) -> bool:
        return self._steps[self._step][3] is not None

    @property
    def progress(self) -> float:
        return min(1.0, (time.monotonic() - self._started) / self._steps[self._step][2])

    @property
    def step_label(self) -> str:
        return f"Step {self._step // 2 + 1} of 2"

    def start(self) -> None:
        self._samples = {"write": [], "lift": []}
        self._step = 0
        self._started = time.monotonic()
        self.active = True
        self._timer.start()
        self.changed.emit()

    def cancel(self) -> None:
        if self.active:
            self._stop()
            self.finished.emit(None, "Grip teaching cancelled")

    def _stop(self) -> None:
        self.active = False
        self._timer.stop()
        self.changed.emit()

    def feed(self, ev: TipEvent) -> None:
        """Called for every camera frame while teaching."""
        self.hand_visible = ev.visible
        kind = self._steps[self._step][3]
        if kind and ev.visible and ev.features is not None:
            self._samples[kind].append(ev.features)

    def _tick(self) -> None:
        if self.progress >= 1.0:
            if self._step + 1 < len(self._steps):
                self._step += 1
                self._started = time.monotonic()
            else:
                self._finish()
                return
        self.changed.emit()

    def _finish(self) -> None:
        self._stop()
        write, lift = self._samples["write"], self._samples["lift"]
        if min(len(write), len(lift)) < self.cfg.grip_min_samples:
            self.finished.emit(None, "I couldn't see your hand for long enough. Press G to try again, "
                                     "with your hand inside the camera view")
            return
        model = train(write, lift)
        if model.accuracy < 0.8:
            self.finished.emit(None, f"The two hand shapes looked too alike ({model.accuracy:.0%} told apart). "
                                     "Press G and make the lift more different")
            return
        self.finished.emit(model, f"Learned your grip: {model.accuracy:.0%} of check frames correct "
                                  f"({len(write) + len(lift)} frames)")
