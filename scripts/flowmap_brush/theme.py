"""Qt look shared by the Brush Flow windows: the "Warm fur" stylesheet, recolorable SVG
icons and a few small widgets (cards, slider rows, segmented buttons, key caps)."""

import math
from string import Template

from . import qt
from .icons import PALETTE as P, icon_file, svg_text

QtCore, QtGui, QtSvg, QtWidgets = qt.QtCore, qt.QtGui, qt.QtSvg, qt.QtWidgets

LABEL_WIDTH = 100
FIELD_WIDTH = 76

_pixmaps = {}


# ---------------------------------------------------------------- icons

def _ratio():
    app = QtWidgets.QApplication.instance()
    return max(1.0, float(app.devicePixelRatio())) if app else 1.0


def pixmap(name, color, size=20):
    """The icon drawn in `color`, `size` logical pixels square, sharp on high-DPI screens."""
    ratio = _ratio()
    key = (name, color, size, ratio)
    cached = _pixmaps.get(key)
    if cached is not None:
        return cached
    pixels = int(round(size * ratio))
    image = QtGui.QPixmap(pixels, pixels)
    image.fill(QtCore.Qt.transparent)
    text = svg_text(name, color)
    if text:
        renderer = QtSvg.QSvgRenderer(QtCore.QByteArray(text.encode("utf-8")))
        painter = QtGui.QPainter(image)
        painter.setRenderHint(QtGui.QPainter.Antialiasing)
        renderer.render(painter)
        painter.end()
    image.setDevicePixelRatio(ratio)
    _pixmaps[key] = image
    return image


def icon(name, color, size=20, on_color=None):
    """QIcon in `color`; checked buttons show `on_color`, disabled ones a faint grey."""
    result = QtGui.QIcon()
    result.addPixmap(pixmap(name, color, size), QtGui.QIcon.Normal, QtGui.QIcon.Off)
    if on_color:
        result.addPixmap(pixmap(name, on_color, size), QtGui.QIcon.Normal, QtGui.QIcon.On)
    result.addPixmap(pixmap(name, P["faint"], size), QtGui.QIcon.Disabled, QtGui.QIcon.Off)
    return result


def _mix(color, other, amount):
    """`amount` of `color` over `other` (0..1), as #rrggbb."""
    a, b = QtGui.QColor(color), QtGui.QColor(other)
    mixed = [int(round(getattr(a, c)() * amount + getattr(b, c)() * (1 - amount)))
             for c in ("red", "green", "blue")]
    return "#%02x%02x%02x" % tuple(mixed)


# ---------------------------------------------------------------- stylesheet

_SHEET = Template("""
QWidget { color: $text; font-size: 13px; }
QWidget:disabled { color: $faint; }
#brushFlowWindow, #brushFlowBakeWindow, #bfContent, QScrollArea#bfScroll { background: $bg; border: none; }
QLabel { background: transparent; }
QFrame#card { background: $card; border: 1px solid $border; border-radius: 12px; }
QFrame#modeCard { background: $card; border: 1px solid $border; border-top: 3px solid $accent;
                  border-radius: 12px; }
QFrame#rule { background: $border; border: none; min-height: 1px; max-height: 1px; }
QLabel#title { font-size: 19px; font-weight: 700; }
QLabel#cardTitle { color: $muted; font-size: 11px; font-weight: 700; }
QLabel#modeTitle { color: $accent; font-size: 17px; font-weight: 700; }
QLabel#hint { color: $muted; }
QLabel#hint:disabled { color: $faint; }
QLabel#chip { background: $field; border: 1px solid $border; border-radius: 12px; padding: 3px 10px;
              color: $muted; }
QLabel#keycap { background: $raised; border: 1px solid $border; border-bottom: 3px solid $field;
                border-radius: 6px; padding: 1px 7px; font-family: Consolas, "Courier New", monospace;
                font-size: 12px; font-weight: 700; }

QPushButton { background: $raised; border: 1px solid $border; border-radius: 8px; padding: 7px 12px;
              font-weight: 600; }
QPushButton:hover { border-color: $muted; }
QPushButton:pressed { background: $field; }
QPushButton:disabled { border-color: $border; }
QPushButton#primary { background: $accent; color: $on_accent; border: none; border-radius: 10px;
                      padding: 11px 14px; font-size: 15px; font-weight: 700; }
QPushButton#primary:hover { background: $accent_hover; }
QPushButton#primary:pressed { background: $accent_press; }
QPushButton#secondary { background: transparent; border: 1px solid $border; border-radius: 10px;
                        padding: 10px 12px; }
QPushButton#secondary:hover { border-color: $accent; }
QPushButton#danger { background: transparent; color: $danger; border: 1px solid $danger_dim; }
QPushButton#danger:hover { background: $danger_soft; border-color: $danger; }
QPushButton#seg { background: $field; border: 1px solid $border; border-radius: 0px; padding: 6px 6px; }
QPushButton#seg[pos="first"] { border-top-left-radius: 8px; border-bottom-left-radius: 8px; }
QPushButton#seg[pos="mid"] { border-left: none; }
QPushButton#seg[pos="last"] { border-left: none; border-top-right-radius: 8px;
                              border-bottom-right-radius: 8px; }
QPushButton#seg:hover { background: $raised; }
QPushButton#seg:checked { background: $accent; color: $on_accent; border-color: $accent; }

QToolButton#sectionHeader { background: transparent; border: none; color: $muted; font-size: 11px;
                            font-weight: 700; padding: 4px 2px; }
QToolButton#sectionHeader:hover { color: $text; }

QSlider { background: transparent; min-height: 22px; }
QSlider::groove:horizontal { height: 4px; background: $field; border-radius: 2px; }
QSlider::sub-page:horizontal { background: $accent; border-radius: 2px; }
QSlider::add-page:horizontal { background: $field; border-radius: 2px; }
QSlider::handle:horizontal { background: $text; border: 3px solid $accent; width: 10px; height: 10px;
                             margin: -6px 0px; border-radius: 8px; }
QSlider::handle:horizontal:hover { background: #ffffff; }
QSlider::sub-page:horizontal:disabled { background: $faint; }
QSlider::handle:horizontal:disabled { background: $muted; border-color: $faint; }

QDoubleSpinBox, QLineEdit, QComboBox { background: $field; border: 1px solid $border; border-radius: 6px;
    padding: 4px 7px; selection-background-color: $accent; selection-color: $on_accent; }
QDoubleSpinBox { font-family: Consolas, "Courier New", monospace; }
QDoubleSpinBox:focus, QLineEdit:focus, QComboBox:focus, QComboBox:on { border-color: $accent; }
QComboBox:hover, QLineEdit:hover, QDoubleSpinBox:hover { border-color: $muted; }
QComboBox::drop-down { border: none; width: 24px; }
QComboBox::down-arrow { image: url("$arrow"); width: 14px; height: 14px; }
QComboBox QAbstractItemView { background: $field; color: $text; border: 1px solid $border;
    selection-background-color: $accent; selection-color: $on_accent; outline: none; padding: 4px; }

QCheckBox { background: transparent; spacing: 9px; }
QCheckBox::indicator { width: 16px; height: 16px; border-radius: 5px; border: 2px solid $muted;
                       background: $field; }
QCheckBox::indicator:hover { border-color: $accent; }
QCheckBox::indicator:checked { background: $accent; border-color: $accent; image: url("$check"); }
QCheckBox::indicator:disabled { border-color: $faint; background: $field; }

QToolTip { background: $field; color: $text; border: 1px solid $border; padding: 6px; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: $raised; border-radius: 3px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: $faint; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: none; }
""")


def stylesheet(accent):
    """The window stylesheet with `accent` as the highlight color."""
    values = dict(P)
    values.update(
        accent=accent,
        accent_hover=_mix("#ffffff", accent, 0.15),
        accent_press=_mix("#000000", accent, 0.15),
        danger_dim=_mix(P["danger"], P["card"], 0.55),
        danger_soft=_mix(P["danger"], P["card"], 0.15),
        check=icon_file("check", P["on_accent"]),
        arrow=icon_file("chevron_down", P["muted"]),
    )
    return _SHEET.substitute(values)


def tile_stylesheet(accent):
    """A mode tile in its own mode's color."""
    return Template("""
QToolButton { background: $card; border: 1px solid $border; border-radius: 12px; padding: 8px 2px 6px 2px;
              color: $text; font-size: 13px; font-weight: 700; }
QToolButton:hover { border-color: $accent; }
QToolButton:checked { background: $accent; border-color: $accent; color: $on_accent; }
""").substitute(dict(P, accent=accent))


# ---------------------------------------------------------------- small widgets

def label(text, name=None, wrap=False, tooltip=""):
    widget = QtWidgets.QLabel(text)
    if name:
        widget.setObjectName(name)
    widget.setWordWrap(wrap)
    if tooltip:
        widget.setToolTip(tooltip)
    return widget


def row_label(text, tooltip=""):
    widget = label(text, tooltip=tooltip)
    widget.setFixedWidth(LABEL_WIDTH)
    return widget


def rule():
    line = QtWidgets.QFrame()
    line.setObjectName("rule")
    return line


def keycap(text):
    widget = label(text, "keycap")
    widget.setAlignment(QtCore.Qt.AlignCenter)
    return widget


def spaced(widget, spacing=1.2):
    font = widget.font()
    font.setLetterSpacing(QtGui.QFont.AbsoluteSpacing, spacing)
    widget.setFont(font)
    return widget


def button(text, icon_name=None, color=None, name=None, tooltip="", size=18):
    widget = QtWidgets.QPushButton(("  " + text) if icon_name else text)
    if name:
        widget.setObjectName(name)
    if icon_name:
        widget.setIcon(icon(icon_name, color or P["text"], size))
        widget.setIconSize(QtCore.QSize(size, size))
    widget.setCursor(QtCore.Qt.PointingHandCursor)
    if tooltip:
        widget.setToolTip(tooltip)
    return widget


def checkbox(text, value, tooltip=""):
    widget = QtWidgets.QCheckBox(text)
    widget.setChecked(bool(value))
    widget.setCursor(QtCore.Qt.PointingHandCursor)
    if tooltip:
        widget.setToolTip(tooltip)
    return widget


class Card(QtWidgets.QFrame):
    """Rounded panel with an optional small uppercase title and icon. Add rows to .body.
    Keeps its natural height, so a short window scrolls instead of squeezing it."""

    def __init__(self, title=None, icon_name=None, name="card", parent=None):
        super(Card, self).__init__(parent)
        self.setObjectName(name)
        self.setSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Fixed)
        self.body = QtWidgets.QVBoxLayout(self)
        self.body.setContentsMargins(14, 12, 14, 14)
        self.body.setSpacing(10)
        if title:
            header = QtWidgets.QHBoxLayout()
            header.setSpacing(7)
            if icon_name:
                mark = QtWidgets.QLabel()
                mark.setPixmap(pixmap(icon_name, P["muted"], 15))
                header.addWidget(mark)
            header.addWidget(spaced(label(title.upper(), "cardTitle")))
            header.addStretch(1)
            self.body.addLayout(header)


class SliderRow(QtWidgets.QWidget):
    """Label, slider and a typed number field. `log` spaces the slider logarithmically
    (for sizes that span several orders of magnitude). Typing past the slider's end
    stretches the slider."""

    valueChanged = QtCore.Signal(float)
    STEPS = 1000

    def __init__(self, text, value, minimum, maximum, field_max=None, decimals=3, log=False,
                 tooltip="", parent=None):
        super(SliderRow, self).__init__(parent)
        self.setSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Fixed)
        self._min = float(minimum)
        self._max = max(float(maximum), float(value))
        self._log = log and minimum > 0
        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        self.label = row_label(text)
        self.slider = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self.slider.setRange(0, self.STEPS)
        self.slider.setCursor(QtCore.Qt.PointingHandCursor)
        self.field = QtWidgets.QDoubleSpinBox()
        self.field.setButtonSymbols(QtWidgets.QAbstractSpinBox.NoButtons)
        self.field.setDecimals(decimals)
        self.field.setRange(minimum, field_max if field_max is not None else maximum)
        self.field.setSingleStep(10 ** -min(decimals, 2))
        self.field.setKeyboardTracking(False)
        self.field.setAlignment(QtCore.Qt.AlignRight)
        self.field.setFixedWidth(FIELD_WIDTH)
        for widget in (self.label, self.slider, self.field):
            widget.setToolTip(tooltip)
        layout.addWidget(self.label)
        layout.addWidget(self.slider, 1)
        layout.addWidget(self.field)
        self.set_value(value)
        self.slider.valueChanged.connect(self._slid)
        self.field.valueChanged.connect(self._typed)

    def _to_position(self, value):
        value = min(max(value, self._min), self._max)
        if self._max <= self._min:
            return 0
        if self._log:
            t = math.log(value / self._min) / math.log(self._max / self._min)
        else:
            t = (value - self._min) / (self._max - self._min)
        return int(round(t * self.STEPS))

    def _to_value(self, position):
        t = position / float(self.STEPS)
        if self._log:
            return self._min * (self._max / self._min) ** t
        return self._min + (self._max - self._min) * t

    def value(self):
        return self.field.value()

    def set_value(self, value):
        """Show `value` without emitting valueChanged."""
        self._max = max(self._max, value)
        for widget in (self.slider, self.field):
            widget.blockSignals(True)
        self.field.setValue(value)
        self.slider.setValue(self._to_position(value))
        for widget in (self.slider, self.field):
            widget.blockSignals(False)

    def _slid(self, position):
        value = round(self._to_value(position), self.field.decimals())
        self.field.blockSignals(True)
        self.field.setValue(value)
        self.field.blockSignals(False)
        self.valueChanged.emit(self.field.value())

    def _typed(self, value):
        self._max = max(self._max, value)
        self.slider.blockSignals(True)
        self.slider.setValue(self._to_position(value))
        self.slider.blockSignals(False)
        self.valueChanged.emit(value)


class Segmented(QtWidgets.QWidget):
    """A row of joined buttons, exactly one checked. items = [(value, text, icon, tooltip)]."""

    changed = QtCore.Signal(str)

    def __init__(self, items, value, icon_size=16, parent=None):
        super(Segmented, self).__init__(parent)
        self.setSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Fixed)
        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self._group = QtWidgets.QButtonGroup(self)
        self._buttons = {}
        for index, (key, text, icon_name, tooltip) in enumerate(items):
            widget = QtWidgets.QPushButton(text if not icon_name or not text else " " + text)
            widget.setObjectName("seg")
            widget.setProperty("pos", "first" if index == 0 else
                               "last" if index == len(items) - 1 else "mid")
            widget.setCheckable(True)
            widget.setCursor(QtCore.Qt.PointingHandCursor)
            widget.setToolTip(tooltip)
            if icon_name:
                widget.setIcon(icon(icon_name, P["text"], icon_size, on_color=P["on_accent"]))
                widget.setIconSize(QtCore.QSize(icon_size, icon_size))
            widget.clicked.connect(lambda _checked=False, k=key: self.changed.emit(k))
            self._group.addButton(widget)
            self._buttons[key] = widget
            layout.addWidget(widget, 1)
        self.set_value(value)

    def set_value(self, value):
        widget = self._buttons.get(value) or list(self._buttons.values())[0]
        widget.setChecked(True)

    def value(self):
        for key, widget in self._buttons.items():
            if widget.isChecked():
                return key
        return None


class MeshChip(QtWidgets.QLabel):
    """Pill that names the selected mesh, with a green dot when there is one."""

    MAX_WIDTH = 170

    def __init__(self, parent=None):
        super(MeshChip, self).__init__(parent)
        self.setObjectName("chip")
        self.setTextFormat(QtCore.Qt.RichText)
        self.set_mesh(None)

    def set_mesh(self, name):
        if name:
            shown = self.fontMetrics().elidedText(name, QtCore.Qt.ElideMiddle, self.MAX_WIDTH - 40)
            self.setText('<span style="color:%s">&#9679;</span>&nbsp; <span style="color:%s">%s</span>'
                         % (P["good"], P["text"], shown.replace("&", "&amp;").replace("<", "&lt;")))
            self.setToolTip("Painting on " + name)
        else:
            self.setText('<span style="color:%s">&#9679;</span>&nbsp; Select a mesh' % P["faint"])
            self.setToolTip("Select the mesh you want to paint.")


class Collapsible(QtWidgets.QWidget):
    """A header you click to show or hide a Card under it."""

    toggled = QtCore.Signal(bool)

    def __init__(self, title, opened=False, parent=None):
        super(Collapsible, self).__init__(parent)
        self.setSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Fixed)
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        self.header = QtWidgets.QToolButton()
        self.header.setObjectName("sectionHeader")
        self.header.setText(title.upper())
        spaced(self.header)
        self.header.setCheckable(True)
        self.header.setChecked(opened)
        self.header.setToolButtonStyle(QtCore.Qt.ToolButtonTextBesideIcon)
        self.header.setIconSize(QtCore.QSize(14, 14))
        self.header.setCursor(QtCore.Qt.PointingHandCursor)
        self.card = Card()
        self.body = self.card.body
        layout.addWidget(self.header, 0, QtCore.Qt.AlignLeft)
        layout.addWidget(self.card)
        self.header.toggled.connect(self._toggled)
        self._toggled(opened, emit=False)

    def _toggled(self, opened, emit=True):
        self.header.setIcon(icon("chevron_down" if opened else "chevron_right", P["muted"], 14))
        self.card.setVisible(opened)
        if emit:
            self.toggled.emit(opened)
