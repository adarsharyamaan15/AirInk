"""A small neural network that learns what *your* writing grip looks like.

Rules like "thumb tip near index tip" break down when fingers hide each other
from the camera. Instead, the app records a few seconds of your hand holding
the grip and a few seconds of it lifted, and trains this network to tell the
two apart. It trains on the device and is saved to disk; duration depends on the computer.

Input: the 21 hand points turned into numbers that don't depend on where the
hand is, how big it is, or how it is turned (see `hand_features`).
Output: the probability that the hand is in the writing grip.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

TIPS = (4, 8, 12, 16, 20)


def hand_features(world, image, frame_aspect: float) -> np.ndarray | None:
    """world: 21 (x, y, z) in metres. image: 21 (x, y, z) in frame fractions."""
    w = np.asarray(world, dtype=np.float64)
    p = w - w[0]
    size = np.linalg.norm(p[9])
    if size < 1e-6:
        return None
    p /= size
    # A coordinate frame glued to the palm, so turning the hand changes nothing.
    y = p[9] / np.linalg.norm(p[9])
    x = p[5] - p[17]
    x -= y * (x @ y)
    nx = np.linalg.norm(x)
    if nx < 1e-6:
        return None
    x /= nx
    z = np.cross(x, y)
    local = p[1:] @ np.stack([x, y, z]).T                      # 20 points x 3
    thumb = [np.linalg.norm(p[4] - p[i]) for i in (8, 12, 16, 20, 6, 7)]
    reach = [np.linalg.norm(p[i]) for i in TIPS]
    # The same thumb gaps as the camera sees them (2D), which is sometimes
    # more reliable than the estimated 3D shape.
    im = np.asarray(image, dtype=np.float64)[:, :2] * (frame_aspect, 1.0)
    span = max(np.linalg.norm(im[9] - im[0]), np.linalg.norm(im[5] - im[17]), 1e-6)
    flat = [np.linalg.norm(im[4] - im[8]) / span, np.linalg.norm(im[4] - im[6]) / span]
    features = np.concatenate([local.ravel(), thumb, reach, flat])
    return features if np.all(np.isfinite(features)) else None


class GripModel:
    """features -> 24 tanh units -> probability of 'writing grip'."""

    def __init__(self, mean, std, w1, b1, w2, b2, accuracy: float = 0.0):
        self.mean, self.std, self.w1, self.b1, self.w2, self.b2 = mean, std, w1, b1, w2, b2
        self.accuracy = accuracy

    def probability(self, features: np.ndarray) -> float:
        h = np.tanh(((features - self.mean) / self.std) @ self.w1 + self.b1)
        return float(1.0 / (1.0 + np.exp(-(h @ self.w2 + self.b2))))

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez(path, mean=self.mean, std=self.std, w1=self.w1, b1=self.b1, w2=self.w2, b2=self.b2,
                 accuracy=self.accuracy)

    @classmethod
    def load(cls, path: Path) -> "GripModel | None":
        try:
            d = np.load(path)
            return cls(d["mean"], d["std"], d["w1"], d["b1"], d["w2"], float(d["b2"]), float(d["accuracy"]))
        except Exception:
            return None


def train(write: list[np.ndarray], lift: list[np.ndarray], hidden: int = 24, epochs: int = 500,
          seed: int = 0) -> GripModel:
    """Train on recorded samples. The last fifth of each recording is held back
    to measure accuracy on frames the network never saw."""
    rng = np.random.default_rng(seed)
    cut_w, cut_l = int(len(write) * 0.8), int(len(lift) * 0.8)
    xw, xl = np.asarray(write[:cut_w]), np.asarray(lift[:cut_l])
    x = np.concatenate([xw, xl])
    t = np.concatenate([np.ones(len(xw)), np.zeros(len(xl))])
    mean, std = x.mean(0), x.std(0) + 0.05
    # Copies with a little noise, so it tolerates jittery tracking.
    x = np.concatenate([x] + [x + rng.normal(0, 0.03, x.shape) for _ in range(3)])
    t = np.tile(t, 4)
    x = (x - mean) / std
    weight = np.where(t == 1, 0.5 / max(t.mean(), 1e-6), 0.5 / max(1 - t.mean(), 1e-6))

    w1 = rng.normal(0, 1 / np.sqrt(x.shape[1]), (x.shape[1], hidden))
    b1 = np.zeros(hidden)
    w2 = rng.normal(0, 1 / np.sqrt(hidden), hidden)
    b2 = 0.0
    params = [w1, b1, w2, np.array(b2)]
    m = [np.zeros_like(a) for a in params]
    v = [np.zeros_like(a) for a in params]
    lr, decay = 0.01, 1e-3
    for step in range(1, epochs + 1):  # Adam, whole batch
        h = np.tanh(x @ params[0] + params[1])
        y = 1.0 / (1.0 + np.exp(-(h @ params[2] + params[3])))
        dz = (y - t) * weight / len(t)
        dh = np.outer(dz, params[2]) * (1 - h * h)
        grads = [x.T @ dh + decay * params[0], dh.sum(0), h.T @ dz + decay * params[2], dz.sum()]
        for i, g in enumerate(grads):
            m[i] = 0.9 * m[i] + 0.1 * g
            v[i] = 0.999 * v[i] + 0.001 * g * g
            params[i] = params[i] - lr * (m[i] / (1 - 0.9 ** step)) / (np.sqrt(v[i] / (1 - 0.999 ** step)) + 1e-8)

    model = GripModel(mean, std, params[0], params[1], params[2], float(params[3]))
    held = [(f, 1) for f in write[cut_w:]] + [(f, 0) for f in lift[cut_l:]]
    if held:
        model.accuracy = sum((model.probability(f) > 0.5) == bool(label) for f, label in held) / len(held)
    return model
