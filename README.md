<div align="center">

<img src="./assets/banner.svg" width="100%" alt="AirInk"/>

<br/>

![Computer Vision](https://img.shields.io/badge/COMPUTER_VISION-192e2a?style=for-the-badge)
![Open Source](https://img.shields.io/badge/OPEN_SOURCE-efb786?style=for-the-badge&logoColor=black)
![Gesture Tracking](https://img.shields.io/badge/GESTURE_TRACKING-668c7e?style=for-the-badge)

**Turn the air around you into an interactive canvas.**

[Overview](#overview) · [Features](#features) · [Installation](#installation) · [Architecture](#architecture)

</div>

---

# AirInk

**Turn a webcam and a display into an air-writing canvas.**

AirInk follows your index fingertip and draws smooth strokes on a black desktop
canvas. Point or use a pencil grip to write, lift your hand to move, and hold an
open palm to clear. It is designed for drawing on a laptop or a connected projector.

This repository is named `realtime-vision-engine`; the application and Python
package retain the original **AirInk** name. Status: experimental **0.1.0**.

## What it does

- Tracks one hand with MediaPipe and maps the index fingertip to the canvas.
- Smooths motion with a One Euro Filter and debounces writing gestures.
- Provides five ink colours, adjustable width, undo, and display switching.
- Learns a personal writing grip from two short recordings of hand landmarks.
- Brightens and denoises dark camera frames before tracking.
- Uses Apple Vision on macOS to replace recognised handwriting with text; undo
  restores the original strokes.
- Offers optional Chromecast / Google TV canvas mirroring through DashCast.

There is no body-pose estimation, object tracking, or sign-language translator
in this source. No FPS or accuracy benchmark is claimed.

## Requirements

The recovered environment uses **Python 3.12.8 on macOS arm64**. Direct dependency
versions are pinned in `requirements.txt`. Windows and Linux have not been
validated; handwriting cleanup currently requires macOS. You need a webcam and
camera permission. A projector is optional.

## Install and run

From the repository folder:

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/download_model.py
python -m airink --windowed
```

The first installation and model download require internet access. The model
script verifies the file against a fixed SHA-256 checksum and refuses to replace
an unexpected existing file. Model details and licenses are in
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

For full screen, run `python -m airink`. Other options:

```sh
python -m airink --windowed --debug
python -m airink --camera 0 --screen 0
python -m airink --selftest
```

Camera and display indexes start at zero. Camera availability depends on your
system permissions. On macOS, allow access under **System Settings → Privacy &
Security → Camera**, then reopen the app. `--selftest` loads the tracking model
and runs a blank-frame check; it does not validate real-hand tracking.

No API key, account, `.env` file, or paid cloud service is required. Tuning values
are in `airink/config.py`.

## Controls

| Gesture / key | Action |
| --- | --- |
| Point, or hold a pencil grip | Write |
| Open the grip, raise two fingers, or make a fist | Move without ink |
| Hold an open palm | Clear after the countdown |
| `F` / `Esc` | Toggle / leave full screen |
| `M` | Move canvas to the next display |
| `C` / `Z` | Clear / undo |
| `1`–`5` / `[` `]` | Colour / pen thickness |
| `T` / `Enter` | Toggle automatic handwriting cleanup / clean up now |
| `G` / `Shift+G` | Teach / reset your grip |
| `D` / `H` | Camera debug / help |
| `K` / `Shift+C` | Controls and casting |
| App menu → Quit | Quit |

Grip teaching records about 15 seconds for each of two shapes, with preparation
prompts. The classifier uses 73 features, a 24-unit hidden layer, and a binary
writing/lift output. Its displayed check score comes from held-back frames of
your recording, not an independent recognition benchmark.

## Projectors and casting

With a cable-connected second display, AirInk selects an external display for
the canvas and opens controls on the laptop. Use `M` or the display picker to move it.

For Chromecast / Google TV, open controls, choose a discovered device, and select
**Cast**. Devices must be reachable on the same network. Casting is experimental;
a physical Chromecast/projector validation is still required. The configured
capture timer targets 15 images per second, which is not a measured throughput guarantee.

## Privacy and network behaviour

Camera frames and handwriting recognition are processed locally. The application
has no camera-video recording or cloud-upload feature. Teaching a grip saves
`grip_model.npz` in Qt's per-user AirInk application-data directory; reset it with
`Shift+G`. These personal model files are excluded from Git.

Opening controls starts local Chromecast discovery. Casting starts an HTTP
server bound to all network interfaces and shares **canvas images**, not webcam
frames. The URL contains a random access key, but traffic is not encrypted;
use a trusted private network and do not expose the port to the internet.
DashCast/Chromecast may need internet access for receiver services.

**Current limitation:** Stop casting stops new frames, but the server can still
serve its last frame until AirInk quits. Quit the app to close the server and
invalidate the session. Do not cast sensitive content.

## Architecture

```mermaid
flowchart LR
    Camera[OpenCV camera] --> Light[Low-light processing]
    Light --> Hand[MediaPipe: one hand]
    Hand --> Pipeline[Grip / gestures / mapping / smoothing]
    Pipeline -->|Qt signals| Canvas[Qt canvas and stroke history]
    Canvas --> Display[Laptop or cabled projector]
    Canvas -->|Optional| OCR[Apple Vision on macOS]
    OCR --> Canvas
    Canvas -->|Optional HTTP canvas images| Cast[Chromecast / Google TV]
```

Camera reads and tracking run in a `QThread`. The UI paints strokes and receives
fingertip events. OCR runs through Qt's thread pool. Grip training currently runs
synchronously when the teaching sequence finishes.

```text
airink/                 Application, tracking, drawing, OCR and casting
assets/models/          Local model destination (weights ignored by Git)
scripts/download_model.py  Verified upstream model download
tests/                  Logic tests and manual integration checks
packaging/              Original PyInstaller build recipe
requirements.txt        Pinned direct runtime dependencies
```

## Development and checks

```sh
python -m pip install -r requirements-dev.txt
python -m pytest tests
mkdir -p work/checks
QT_QPA_PLATFORM=offscreen PYTHONPATH=. python tests/render_check.py work/checks
QT_QPA_PLATFORM=offscreen PYTHONPATH=. python tests/tidy_check.py work/checks
```

`tidy_check.py` requires macOS. `tests/smoke_run.py` opens the camera and app for a
short manual check; `tests/cast_check.py` starts a local server and device discovery.
`tests/grip_check.py` requires separately supplied hand photos. No personal photos
or training recordings are included.

The packaging recipe can be run after installing PyInstaller:

```sh
python -m pip install pyinstaller
pyinstaller packaging/airink.spec --noconfirm
```

This is a source release. No signed, notarized, or freshly verified app bundle is
provided. See third-party notices before redistributing a binary.

## Limitations and development history

Real-hand usability depends on lighting, distance, occlusion, and camera quality.
Handwriting recognition can misread or replace drawings that resemble text; use
`T` to disable it and `Z` to undo. Canvas export and persistence are not implemented.

The original project notes record the initial build and subsequent grip, low-light,
OCR, and casting additions on **22 November 2026**. The recovered folder has no
Git repository. These notes establish a recorded milestone, not the complete
start date or elapsed development effort. Release preparation began on
**7 December 2026**. No historical commits have been reconstructed or backdated.

See [VERIFICATION.md](VERIFICATION.md) for what was actually checked and what
still needs hands-on validation. Contributions are welcome; read
[CONTRIBUTING.md](CONTRIBUTING.md).

## License and credits

AirInk source is offered under the [MIT license](LICENSE), copyright
Adarsh Aryamaan. Third-party components retain their own licenses; see
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
