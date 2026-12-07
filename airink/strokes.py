"""What is on the board: hand-drawn strokes and tidied text.

Everything is stored in normalized coordinates (0..1), so it survives resize,
display changes and undo, and can be exported later.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(eq=False)
class Stroke:
    color: str
    width: float
    points: list[tuple[float, float, float]] = field(default_factory=list)  # (x, y, t)

    def bounds(self) -> tuple[float, float, float, float]:
        """(left, top, right, bottom)"""
        xs = [p[0] for p in self.points]
        ys = [p[1] for p in self.points]
        return min(xs), min(ys), max(xs), max(ys)


@dataclass(eq=False)
class TextItem:
    """Recognised handwriting, redrawn neatly in the box the strokes covered."""
    text: str
    color: str
    x: float
    y: float
    w: float
    h: float


class StrokeStore:
    def __init__(self) -> None:
        self.items: list[Stroke | TextItem] = []
        self._history: list[list] = []  # earlier versions of `items`, for undo

    def _change(self, items: list) -> None:
        self._history.append(self.items)
        self.items = items

    def add(self, stroke: Stroke) -> None:
        if stroke.points:
            self._change(self.items + [stroke])

    def clear(self) -> bool:
        if not self.items:
            return False
        self._change([])
        return True

    def replace(self, old: list, new: list) -> bool:
        """Swap some items for others (handwriting -> tidy text), in place."""
        gone = {id(item) for item in old}
        if not any(id(item) in gone for item in self.items):
            return False
        first = next(i for i, item in enumerate(self.items) if id(item) in gone)
        kept = [item for item in self.items if id(item) not in gone]
        before = sum(1 for item in self.items[:first] if id(item) not in gone)
        self._change(kept[:before] + new + kept[before:])
        return True

    def undo(self) -> bool:
        """Step back once: remove a stroke, restore a cleared board, or turn
        tidied text back into the original handwriting."""
        if not self._history:
            return False
        self.items = self._history.pop()
        return True
