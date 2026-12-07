"""Fetch the official, versioned MediaPipe model and verify its SHA-256."""
from hashlib import sha256
from pathlib import Path
import ssl

import certifi
from urllib.request import urlopen

URL = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"
SHA256 = "fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1"
DEST = Path(__file__).resolve().parents[1] / "assets/models/hand_landmarker.task"


def main():
    if DEST.exists():
        if sha256(DEST.read_bytes()).hexdigest() == SHA256:
            print("Verified existing hand_landmarker.task")
            return
        raise SystemExit("Existing model has an unexpected checksum; move it aside before retrying.")
    context = ssl.create_default_context(cafile=certifi.where())
    with urlopen(URL, timeout=60, context=context) as response:
        data = response.read(10_000_001)
    if sha256(data).hexdigest() != SHA256:
        raise SystemExit("Model checksum mismatch; no file was written.")
    DEST.parent.mkdir(parents=True, exist_ok=True)
    DEST.write_bytes(data)
    print("Downloaded and verified hand_landmarker.task")


if __name__ == "__main__":
    main()
