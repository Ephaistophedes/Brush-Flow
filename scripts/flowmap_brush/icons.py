"""Brush Flow's colors and icons, without Qt (the plugin's menu uses this too).

The icons are line drawings in <install>/icons/brushFlow_<name>.svg drawn with
stroke="currentColor". icon_file() writes a copy in a given color to a temp folder, for
places that take a file path (menu items, the tool icon, Qt stylesheet images).
"""

import os
import tempfile

ICON_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                        "icons")
_CACHE_DIR = os.path.join(tempfile.gettempdir(), "brushflow_icons")

# "Warm fur" theme.
PALETTE = {
    "bg": "#26282c",
    "card": "#2f3237",
    "raised": "#383b41",
    "field": "#212326",
    "border": "#3d4148",
    "text": "#efe8dc",
    "muted": "#a39d93",
    "faint": "#6f6a63",
    "on_accent": "#1d1f22",
    "danger": "#e46a5e",
    "good": "#7fc46a",
}

# Each paint mode has its own accent so it's always clear what is being painted.
MODE_ACCENT = {
    "comb": "#3cc7b4",
    "length": "#f0a640",
    "density": "#7fc46a",
    "packing": "#a98bf0",
}
BRAND = MODE_ACCENT["comb"]
BAKE_ACCENT = MODE_ACCENT["length"]


def svg_path(name):
    return os.path.join(ICON_DIR, "brushFlow_%s.svg" % name)


def svg_text(name, color):
    """The icon's SVG source with its strokes/fills in `color`; "" if the file is missing."""
    try:
        with open(svg_path(name), "r") as handle:
            return handle.read().replace("currentColor", color)
    except (IOError, OSError):
        return ""


def icon_file(name, color):
    """Path to a copy of the icon drawn in `color` (forward slashes, for Maya and Qt)."""
    text = svg_text(name, color)
    if not text:
        return ""
    path = os.path.join(_CACHE_DIR, "brushFlow_%s_%s.svg" % (name, color.lstrip("#")))
    try:
        with open(path, "r") as handle:
            if handle.read() == text:
                return path.replace("\\", "/")
    except (IOError, OSError):
        pass
    try:
        if not os.path.isdir(_CACHE_DIR):
            os.makedirs(_CACHE_DIR)
        with open(path, "w") as handle:
            handle.write(text)
    except (IOError, OSError):
        return ""
    return path.replace("\\", "/")
