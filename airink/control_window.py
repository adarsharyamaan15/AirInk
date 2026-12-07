"""Small controls window for the laptop screen while the canvas is on the projector."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QComboBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QPushButton, QSlider,
                               QVBoxLayout, QWidget)

from airink.config import Config


class ControlWindow(QWidget):
    camera_chosen = Signal(int)
    screen_chosen = Signal(int)
    color_chosen = Signal(int)
    width_chosen = Signal(float)
    cast_requested = Signal(str)   # device id
    cast_stop_requested = Signal()
    opened = Signal()

    def __init__(self, cfg: Config, actions: dict):
        super().__init__()
        self.setWindowTitle("AirInk controls")
        self.cameras = QComboBox()
        self.screens = QComboBox()
        self.cameras.activated.connect(self.camera_chosen)
        self.screens.activated.connect(self.screen_chosen)

        colors = QHBoxLayout()
        for i, (name, value) in enumerate(cfg.colors):
            swatch = QPushButton()
            swatch.setToolTip(name)
            swatch.setFixedSize(30, 30)
            swatch.setStyleSheet(f"background:{value}; border:1px solid #555; border-radius:15px;")
            swatch.clicked.connect(lambda _=False, i=i: self.color_chosen.emit(i))
            colors.addWidget(swatch)
        colors.addStretch()

        self.width = QSlider(Qt.Orientation.Horizontal)
        self.width.setRange(int(cfg.pen_width_min), int(cfg.pen_width_max))
        self.width.setValue(int(cfg.pen_width))
        self.width.valueChanged.connect(lambda v: self.width_chosen.emit(float(v)))

        form = QFormLayout()
        form.addRow("Camera", self.cameras)
        form.addRow("Canvas on", self.screens)
        form.addRow("Colour", colors)
        form.addRow("Pen size", self.width)

        buttons = QHBoxLayout()
        for key in ("undo", "clear", "fullscreen", "debug", "help"):
            button = QPushButton(actions[key].text())
            button.clicked.connect(actions[key].trigger)
            buttons.addWidget(button)

        grip = QHBoxLayout()
        for key in ("teach_grip", "forget_grip", "tidy_now"):
            button = QPushButton(actions[key].text())
            button.clicked.connect(actions[key].trigger)
            grip.addWidget(button)

        # Casting to a Chromecast / Google TV
        self._casting = False
        self.cast_devices = QComboBox()
        self.cast_devices.setPlaceholderText("No devices found yet")
        self.cast_button = QPushButton("Cast")
        self.cast_button.setEnabled(False)
        self.cast_button.clicked.connect(self._cast_clicked)
        self.cast_status = QLabel("Your computer and the TV must be on the same Wi-Fi.")
        self.cast_status.setWordWrap(True)
        cast_row = QHBoxLayout()
        cast_row.addWidget(self.cast_devices, 1)
        cast_row.addWidget(self.cast_button)
        cast_box = QGroupBox("Cast to Chromecast / Google TV")
        cast_layout = QVBoxLayout(cast_box)
        cast_layout.addLayout(cast_row)
        cast_layout.addWidget(self.cast_status)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addLayout(buttons)
        layout.addLayout(grip)
        layout.addWidget(cast_box)
        self.setMinimumWidth(460)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.opened.emit()

    def _cast_clicked(self) -> None:
        if self._casting:
            self.cast_stop_requested.emit()
        elif self.cast_devices.currentData():
            self.cast_requested.emit(self.cast_devices.currentData())

    def set_cast_devices(self, devices: list) -> None:
        current = self.cast_devices.currentData()
        self.cast_devices.clear()
        for device_id, name in devices:
            self.cast_devices.addItem(name, device_id)
        index = self.cast_devices.findData(current)
        self.cast_devices.setCurrentIndex(index if index >= 0 else (0 if devices else -1))
        self.cast_button.setEnabled(bool(devices) or self._casting)
        if devices and not self._casting:
            self.cast_status.setText(f"Found {len(devices)} device{'s' if len(devices) != 1 else ''}. "
                                     "Pick one and press Cast.")

    def set_casting(self, casting: bool) -> None:
        self._casting = casting
        self.cast_button.setText("Stop casting" if casting else "Cast")
        self.cast_button.setEnabled(casting or self.cast_devices.count() > 0)

    def set_cast_status(self, text: str) -> None:
        self.cast_status.setText(text)

    def set_cameras(self, names: list[str], current: int) -> None:
        self.cameras.clear()
        self.cameras.addItems(names or [f"Camera {current}"])
        self.cameras.setCurrentIndex(min(current, self.cameras.count() - 1))

    def set_screens(self, names: list[str], current: int) -> None:
        self.screens.clear()
        self.screens.addItems(names)
        self.screens.setCurrentIndex(current)
