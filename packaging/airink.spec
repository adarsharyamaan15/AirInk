# PyInstaller spec. Build from the project folder:
#   .venv/bin/pyinstaller packaging/airink.spec --noconfirm
# Result: dist/AirInk.app (macOS) or dist/AirInk/AirInk.exe (Windows).
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_all

root = Path(SPECPATH).parent
mp_datas, mp_binaries, mp_hidden = collect_all("mediapipe")

a = Analysis(
    [str(root / "packaging" / "launch.py")],
    pathex=[str(root)],
    binaries=mp_binaries,
    datas=mp_datas + [(str(root / "assets" / "models" / "hand_landmarker.task"), "assets/models")],
    hiddenimports=mp_hidden + ["pychromecast", "pychromecast.controllers.dashcast", "zeroconf"] + (["Vision", "Quartz", "Foundation", "objc"] if sys.platform == "darwin" else []),
    excludes=["tkinter", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtQml",
              "PySide6.QtQuick", "PySide6.Qt3DCore", "PySide6.QtPdf", "pytest"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="AirInk", console=False)
coll = COLLECT(exe, a.binaries, a.datas, name="AirInk")

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="AirInk.app",
        bundle_identifier="app.airink.desktop",
        info_plist={
            "CFBundleShortVersionString": "0.1.0",
            "NSCameraUsageDescription":
                "AirInk uses the camera to track your fingertip. Video never leaves your computer.",
            "NSLocalNetworkUsageDescription":
                "AirInk looks for Chromecast devices on your Wi-Fi so you can cast the canvas to them.",
            "NSBonjourServices": ["_googlecast._tcp"],
            "NSHighResolutionCapable": True,
        },
    )
