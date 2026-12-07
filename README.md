
<div align="center">

<img src="./assets/banner.svg" width="100%" alt="AirInk — Draw beyond the screen"/>

<br/>

<img src="https://img.shields.io/badge/Python-3.12-192e2a?style=for-the-badge&logo=python&logoColor=efb786"/>
<img src="https://img.shields.io/badge/OpenCV-Vision-668c7e?style=for-the-badge&logo=opencv&logoColor=white"/>
<img src="https://img.shields.io/badge/MediaPipe-Tracking-192e2a?style=for-the-badge&logo=google&logoColor=efb786"/>
<img src="https://img.shields.io/badge/License-MIT-efb786?style=for-the-badge&logoColor=black"/>

<br/>

<img src="https://img.shields.io/badge/RELEASE-v0.1.0-668c7e?style=flat-square"/>
<img src="https://img.shields.io/badge/STATUS-EXPERIMENTAL-efb786?style=flat-square"/>
<img src="https://img.shields.io/badge/PROCESSING-LOCAL-192e2a?style=flat-square"/>
<img src="https://img.shields.io/badge/VALIDATED_ENV-macOS_ARM64-668c7e?style=flat-square"/>

### Your hand is the pen. The air is your canvas.

A real-time computer vision application that transforms hand movements into digital ink using an ordinary webcam.

No touchscreen. No stylus. No paid API.

[Overview](#overview) · [Capabilities](#capabilities) · [Quick Start](#quick-start) · [Controls](#controls) · [Architecture](#architecture) · [Roadmap](#roadmap)

</div>

---

## Overview

AirInk is an experimental human-computer interaction project exploring how computer vision can replace conventional drawing input devices.

Using a standard webcam, AirInk detects hand landmarks, interprets writing gestures, and translates fingertip movement into smooth digital strokes on a desktop canvas.

Write in the air, lift your hand to reposition, or hold an open palm to erase the canvas.

The application is designed for laptop displays, external monitors and projectors, with experimental wireless casting support.

```text
 PROJECT ID     : 001
 PROJECT NAME   : AIRINK
 CATEGORY       : Computer Vision / Human-Computer Interaction
 RELEASE        : 0.1.0
 PROCESSING     : Local
 LICENSE        : MIT
 DEVELOPER      : Adarsh Aryamaan
```

---

## Capabilities

| Module | Description | Status |
| :--- | :--- | :---: |
| Hand tracking | MediaPipe-based single-hand landmark detection | Implemented |
| Air writing | Real-time fingertip-to-canvas mapping | Implemented |
| Motion smoothing | One Euro Filter for smoother digital strokes | Implemented |
| Gesture recognition | Writing, lifting and palm-based clearing | Implemented |
| Adaptive grip | Personal writing-grip classifier | Implemented |
| Low-light processing | Camera frame enhancement and denoising | Implemented |
| Handwriting recognition | Apple Vision-powered text cleanup | macOS |
| Multi-display support | Canvas switching between connected displays | Implemented |
| Wireless casting | Chromecast and Google TV via DashCast | Experimental |
| Offline processing | No paid API or cloud inference required | Implemented |

### Gesture-based interaction

AirInk interprets natural hand movements instead of requiring traditional input hardware.

| Write | Reposition | Erase |
| :---: | :---: | :---: |
| Point or pencil grip | Open grip, two fingers or fist | Hold an open palm |
| Draw digital strokes | Move without drawing | Clear after countdown |

### Adaptive writing grip

Rather than relying exclusively on predefined gestures, AirInk allows users to teach the application their preferred writing grip.

```text
Hand landmark recording
          |
          v
   Feature extraction
     (73 features)
          |
          v
     Hidden layer
      (24 units)
          |
          v
   Binary classification
     WRITE / LIFT
```

The teaching process records two hand shapes for approximately 15 seconds each.

The displayed check score is calculated using held-back frames from the recording. It is not an independently validated recognition benchmark.

---

## Technology Stack

<div align="center">

<img src="https://skillicons.dev/icons?i=python,opencv,qt,apple,git,github&theme=dark"/>

</div>

<br/>

| Technology | Purpose |
| :--- | :--- |
| Python 3.12 | Application logic |
| OpenCV | Camera capture and frame processing |
| MediaPipe | Hand landmark detection |
| Qt | Desktop interface and canvas rendering |
| One Euro Filter | Adaptive motion smoothing |
| Apple Vision | Local handwriting recognition on macOS |
| DashCast | Experimental wireless canvas mirroring |
| PyInstaller | Desktop application packaging |

---

## Quick Start

### 01 / Prerequisites

- Python 3.12
- Webcam
- Camera access permissions
- Internet connection for initial dependency and model installation

The recovered development environment uses Python 3.12.8 on macOS arm64.

Windows and Linux compatibility have not been validated. Handwriting cleanup currently requires macOS.

### 02 / Clone the repository

```bash
git clone https://github.com/adarsharyamaan15/AirInk.git
cd AirInk
```

### 03 / Create the environment

```bash
python3.12 -m venv .venv
source .venv/bin/activate
```

### 04 / Install dependencies

```bash
python -m pip install -r requirements.txt
```

### 05 / Download the tracking model

```bash
python scripts/download_model.py
```

The model downloader verifies the upstream file against a fixed SHA-256 checksum and refuses to replace an unexpected existing file.

### 06 / Launch AirInk

```bash
python -m airink --windowed
```

For the full-screen experience:

```bash
python -m airink
```

> No API key, account, environment file or paid cloud service is required.

<details>
<summary><b>Additional launch options</b></summary>

<br/>

Enable the camera debugging interface:

```bash
python -m airink --windowed --debug
```

Select a specific camera and display:

```bash
python -m airink --camera 0 --screen 0
```

Run the tracking-model self-test:

```bash
python -m airink --selftest
```

Camera and display indexes start at zero.

The self-test loads the model and performs a blank-frame check. It does not validate real-hand tracking.

On macOS, camera permissions can be enabled under:

System Settings → Privacy & Security → Camera

Application tuning parameters are available in `airink/config.py`.

</details>

---

## Controls

### Hand gestures

| Input | Action |
| :--- | :--- |
| Point or pencil grip | Draw |
| Open grip, two fingers or fist | Move without ink |
| Hold open palm | Clear canvas after countdown |

### Keyboard shortcuts

| Key | Action |
| :---: | :--- |
| `F` | Toggle full screen |
| `Esc` | Leave full screen |
| `M` | Switch display |
| `C` | Clear canvas |
| `Z` | Undo |
| `1` – `5` | Select ink colour |
| `[` / `]` | Adjust pen thickness |
| `T` | Toggle automatic handwriting cleanup |
| `Enter` | Recognise handwriting now |
| `G` | Teach personal writing grip |
| `Shift + G` | Reset learned grip |
| `D` | Camera debugging |
| `H` | Help |
| `K` | Controls |
| `Shift + C` | Casting |

Use the application menu to quit.

---

## Architecture

AirInk separates camera acquisition, computer vision processing, gesture interpretation and canvas rendering.

```mermaid
flowchart TD
    A["01 / Webcam Input"] --> B["02 / OpenCV Frame Processing"]
    B --> C["03 / Low-Light Enhancement"]
    C --> D["04 / MediaPipe Hand Landmarks"]
    D --> E["05 / Gesture & Grip Classification"]
    E --> F["06 / Coordinate Mapping"]
    F --> G["07 / One Euro Filter"]
    G --> H["08 / Qt Canvas Renderer"]

    H --> I["Desktop / Projector"]
    H --> J["Apple Vision OCR"]
    J --> H
    H --> K["HTTP Canvas Stream"]
    K --> L["Chromecast / Google TV"]

    classDef core fill:#192e2a,stroke:#668c7e,color:#f6dfb9
    classDef process fill:#294c43,stroke:#9ed5c2,color:#ffffff
    classDef output fill:#efb786,stroke:#a87952,color:#192e2a

    class A,D,H core
    class B,C,E,F,G,J,K process
    class I,L output
```

### Processing pipeline

| Stage | Responsibility |
| :--- | :--- |
| Acquisition | Capture webcam frames |
| Preprocessing | Improve visibility in low-light conditions |
| Detection | Extract single-hand landmarks |
| Classification | Determine writing or lifting state |
| Mapping | Convert fingertip coordinates into canvas coordinates |
| Filtering | Reduce motion jitter |
| Rendering | Draw and maintain digital stroke history |
| Recognition | Optionally convert handwriting into text |
| Output | Display or wirelessly mirror the canvas |

Camera acquisition and tracking run in a `QThread`, while the UI receives fingertip events and renders strokes.

Handwriting recognition runs through Qt's thread pool. Personal grip training currently runs synchronously when the teaching sequence finishes.

---

## Project Structure

```text
AirInk/
│
├── airink/                 # Application source
│                           # Tracking, gestures, rendering,
│                           # handwriting and casting
│
├── assets/
│   ├── banner.svg          # Project identity
│   └── models/             # Local model destination
│
├── scripts/
│   └── download_model.py   # Verified model download
│
├── tests/                  # Logic and integration checks
├── packaging/              # PyInstaller build recipe
│
├── requirements.txt
├── requirements-dev.txt
├── README.md
├── LICENSE
├── CONTRIBUTING.md
├── VERIFICATION.md
└── THIRD_PARTY_NOTICES.md
```

Model weights and personal grip recordings are excluded from Git.

---

## Display & Projector Support

AirInk is designed to work beyond a conventional laptop display.

```text
                     ┌─────────────────┐
                     │  Laptop Webcam  │
                     └────────┬────────┘
                              │
                     ┌────────▼────────┐
                     │  AirInk Engine  │
                     └────────┬────────┘
                              │
           ┌──────────────────┼──────────────────┐
           │                  │                  │
    ┌──────▼──────┐    ┌──────▼──────┐    ┌──────▼──────┐
    │   Laptop    │    │  Projector  │    │ Chromecast  │
    │   Display   │    │    HDMI     │    │    Wi-Fi    │
    └─────────────┘    └─────────────┘    └─────────────┘
```

With a cable-connected external display, AirInk selects an external screen for the canvas and opens controls on the laptop.

Use `M` or the display picker to move the canvas.

For wireless casting, open controls, select a discovered Chromecast or Google TV device, and choose Cast.

Devices must be reachable on the same network.

Wireless casting remains experimental and requires physical-device validation. The configured capture timer targets 15 images per second, not a measured throughput guarantee.

---

## Privacy & Security

AirInk is designed around local processing.

- Camera frames are processed on the device.
- Handwriting recognition is performed locally.
- No cloud inference service is required.
- No camera-video recording or cloud-upload feature is included.
- Personal grip models remain in the user's application-data directory.

<details>
<summary><b>Network behaviour and casting security</b></summary>

<br/>

Opening controls starts local Chromecast discovery.

Casting starts an HTTP server bound to all network interfaces. The server shares canvas images, not webcam frames.

The casting URL includes a random access key, but traffic is not encrypted.

Use casting only on trusted private networks. Do not expose the server port to the internet or cast sensitive content.

Stopping casting stops new frames, but the server may continue serving its last frame until AirInk exits.

Quit AirInk to close the server and invalidate the session.

DashCast and Chromecast receiver services may require internet access.

</details>

<details>
<summary><b>Personal grip model storage</b></summary>

<br/>

Teaching a personal writing grip creates `grip_model.npz` in Qt's per-user AirInk application-data directory.

Use `Shift + G` to reset the learned grip.

Personal model files are excluded from Git.

</details>

---

## Development

<details>
<summary><b>Run automated tests and rendering checks</b></summary>

<br/>

```bash
python -m pip install -r requirements-dev.txt
python -m pytest tests
```

Run offscreen rendering checks:

```bash
mkdir -p work/checks

QT_QPA_PLATFORM=offscreen PYTHONPATH=. \
python tests/render_check.py work/checks

QT_QPA_PLATFORM=offscreen PYTHONPATH=. \
python tests/tidy_check.py work/checks
```

The handwriting cleanup check requires macOS.

Additional integration checks:

| Script | Purpose |
| :--- | :--- |
| `tests/smoke_run.py` | Manual camera and application check |
| `tests/cast_check.py` | Local casting server and discovery |
| `tests/grip_check.py` | Grip recognition using separately supplied hand photos |

No personal training recordings or photographs are distributed.

See [VERIFICATION.md](VERIFICATION.md) for completed checks and outstanding validation requirements.

</details>

<details>
<summary><b>Build a desktop application</b></summary>

<br/>

```bash
python -m pip install pyinstaller
pyinstaller packaging/airink.spec --noconfirm
```

This repository is a source release.

No signed, notarized or freshly verified application bundle is provided.

Review [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) before redistributing a binary.

</details>

---

## Roadmap

### Current implementation

- [x] Real-time hand landmark detection
- [x] Gesture-based drawing
- [x] Adaptive motion smoothing
- [x] Multiple ink colours and pen widths
- [x] Undo and canvas clearing
- [x] Personal grip learning
- [x] Low-light frame enhancement
- [x] Local handwriting recognition on macOS
- [x] External display support
- [x] Experimental wireless casting

### Potential future improvements

- [ ] Canvas export to PNG and SVG
- [ ] Persistent drawing sessions
- [ ] Windows and Linux validation
- [ ] Physical Chromecast validation
- [ ] Improved casting session lifecycle
- [ ] Independent tracking accuracy benchmarks
- [ ] Latency and frame-rate benchmarks
- [ ] Distributable desktop application releases

These are proposed directions, not guaranteed release commitments.

---

## Known Limitations

AirInk's tracking quality depends on lighting, camera quality, distance and hand occlusion.

Handwriting recognition can misinterpret drawings that resemble text. Use `T` to disable automatic cleanup and `Z` to restore original strokes.

Canvas export and persistence are not currently implemented.

AirInk does not include body-pose estimation, general object tracking or sign-language translation.

No independent FPS, latency or recognition accuracy benchmark is currently claimed.

---

## Development History

| Date | Recorded milestone |
| :--- | :--- |
| 22 November 2026 | Initial build, grip learning, low-light processing, handwriting recognition and casting additions recorded |
| 7 December 2026 | Open-source release preparation began |

The original recovered project folder did not contain a Git repository.

These dates represent documented milestones rather than a verified complete development duration. No historical commits have been reconstructed or backdated.

---

## Contributing

AirInk is an experimental open-source project exploring computer vision and alternative human-computer interaction.

Contributions, bug reports and technical suggestions are welcome.

Read [CONTRIBUTING.md](CONTRIBUTING.md) before submitting a pull request.

[Report a bug](https://github.com/adarsharyamaan15/AirInk/issues/new) · [View issues](https://github.com/adarsharyamaan15/AirInk/issues)

---

## License

Distributed under the [MIT License](LICENSE).

Third-party components retain their respective licenses. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for details.

---

<div align="center">

### PROJECT ARCHIVE / 001

**AIRINK**

An exploration of computer vision and natural human-computer interaction.

Designed and developed by **Adarsh Aryamaan**

<a href="https://github.com/adarsharyamaan15">
<img src="https://img.shields.io/badge/ADARSH_ARYAMAAN-192e2a?style=for-the-badge&logo=github&logoColor=efb786"/>
</a>

<br/><br/>

<sub>DRAW BEYOND THE SCREEN.</sub>

</div>
