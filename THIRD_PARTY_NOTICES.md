# Third-party components

The MIT license applies to the AirInk application source in this repository.
Dependencies, operating-system frameworks, and model weights retain their own licenses.
This repository does not include installed dependencies, app bundles, or model weights.

| Component | License / terms | Reference |
| --- | --- | --- |
| PySide6 / Qt | LGPL-3.0 / GPL alternatives or commercial terms; installed metadata lists LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only | [Qt for Python licenses](https://doc.qt.io/qtforpython-6/licenses.html) |
| MediaPipe | Apache-2.0 | [MediaPipe license](https://github.com/google-ai-edge/mediapipe/blob/master/LICENSE) |
| OpenCV Python | Apache-2.0; bundled components have additional notices | [OpenCV Python licensing](https://github.com/opencv/opencv-python#licensing) |
| NumPy | BSD-3-Clause and bundled third-party notices | [NumPy license](https://github.com/numpy/numpy/blob/main/LICENSE.txt) |
| PyChromecast | MIT | [PyChromecast license](https://github.com/home-assistant-libs/pychromecast/blob/master/LICENSE) |
| certifi | MPL-2.0 (CA certificate bundle) | [certifi](https://github.com/certifi/python-certifi) |
| PyObjC bindings | MIT | [PyObjC license](https://github.com/ronaldoussoren/pyobjc/blob/main/LICENSE.txt) |
| Apple Vision | Part of macOS; not redistributed here | [Apple Vision](https://developer.apple.com/documentation/vision) |
| MediaPipe Hand Landmarker model | Apache-2.0; downloaded separately | [Model card linked by Google’s documentation](https://huggingface.co/litert-community/MediaPipe-HandLandmarker-Full) |

The downloader uses Google’s versioned float16/1 model. Its SHA-256 is
`fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1`.
It matches the model recovered with the original AirInk project.

A copy of the Apache-2.0 license is in `licenses/Apache-2.0.txt` for reference.
The model is not authored or trained by AirInk. AirInk's separate grip classifier
is trained locally from the user's hand landmark samples.

The smoothing implementation follows the One Euro Filter algorithm described
by Géry Casiez, Nicolas Roussel and Daniel Vogel (CHI 2012).

Before distributing a packaged application, collect the exact dependency and
transitive-component notices and satisfy their redistribution requirements,
including Qt's applicable terms. The included PyInstaller recipe alone is not
a complete binary-distribution license bundle.
