"""Keyboard shortcuts, shared by the canvas, the menu bar and the controls window."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QKeySequence

# key: (label, shortcuts)
SHORTCUTS = {
    "fullscreen": ("Full Screen", ("F",)),
    "leave_fullscreen": ("Leave Full Screen", ("Esc",)),
    "next_screen": ("Move to Next Display", ("M",)),
    "clear": ("Clear", ("C",)),
    "undo": ("Undo", ("Z", "Ctrl+Z")),
    "tidy_auto": ("Auto Tidy Handwriting", ("T",)),
    "tidy_now": ("Tidy Handwriting Now", ("Return", "Enter")),
    "teach_grip": ("Teach My Grip", ("G",)),
    "forget_grip": ("Reset Grip", ("Shift+G",)),
    "thinner": ("Thinner Pen", ("[",)),
    "thicker": ("Thicker Pen", ("]",)),
    "debug": ("Camera Debug", ("D",)),
    "cast": ("Cast to Chromecast...", ("Shift+C",)),
    "controls": ("Controls", ("K",)),
    "help": ("Help", ("H",)),
    "quit": ("Quit", ("Ctrl+Q",)),
}


def build_actions(parent, color_names) -> dict[str, QAction]:
    """Create one QAction per shortcut. Callers connect `triggered`."""
    actions: dict[str, QAction] = {}
    entries = dict(SHORTCUTS)
    for i, name in enumerate(color_names):
        entries[f"color{i}"] = (f"{name} Ink", (str(i + 1),))
    for key, (label, keys) in entries.items():
        action = QAction(label, parent)
        action.setShortcuts([QKeySequence(k) for k in keys])
        action.setShortcutContext(Qt.ShortcutContext.ApplicationShortcut)
        actions[key] = action
    actions["quit"].setMenuRole(QAction.MenuRole.QuitRole)
    return actions
