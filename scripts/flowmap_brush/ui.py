"""Brush Flow tool window (Qt, styled by theme.py). Works in Maya 2022 and later.

Only the active mode's settings are shown; the mode's color runs through the window
(tiles, Start painting button, sliders) so it's always clear what is being painted.
"""

import maya.cmds as cmds

from . import brush, qt
from .icons import BRAND, MODE_ACCENT, PALETTE as P
from .mesh_cache import SCALAR_KINDS, SET_KINDS, all_color_sets, choose_set, chosen_set

OBJECT_NAME = "brushFlowWindow"
OLD_WINDOW = "flowmapBrushWindow"   # the maya.cmds window of earlier versions
OPTION_PREFIX = "flowmapBrush_"
UI_PREFIX = OPTION_PREFIX + "ui_"   # window-only state (not brush.settings)
NEW_SUFFIX = " (new)"
NO_MESH = "(no mesh selected)"
WINDOW_WIDTH = 400

MODES = [
    ("comb", "Comb", "Drag across the fur to point it the way you drag.",
     "Comb: paints fur direction into the flow set's red/green channels (UV tangent space)."),
    ("length", "Length", "Make the fur longer or shorter.",
     "Length: paints fur length into the flow set's blue channel."),
    ("density", "Density", "Thin the fur out. 0 = bare skin, 1 = every strand.",
     "Density: paints the density set (grey). The fur material reads it as Color1."),
    ("packing", "Packing", "Swap in finer, denser strands. 1 = finest.",
     "Packing: paints the packing set (grey). The fur material reads it as Color2."),
]
OPERATIONS = [
    ("add", "Add", "add", "Each dab adds a little (Amount per dab)."),
    ("subtract", "Subtract", "subtract",
     "Each dab takes a little away. Hold Ctrl while painting to swap Add and Subtract."),
    ("replace", "Replace", "replace", "Paint straight to the Target value."),
]
FALLOFFS = [
    ("smooth", "Soft", "falloff_smooth", "Smooth falloff: strong in the middle, fading softly to the edge."),
    ("linear", "Linear", "falloff_linear", "Linear falloff: fades evenly from the middle to the edge."),
    ("constant", "Hard", "falloff_constant", "Constant falloff: full strength right up to the edge."),
]
SYMMETRY = [
    ("off", "Off", None, "No mirroring."),
    ("x", "X", None, "Mirror every dab across the mesh's own X axis."),
    ("y", "Y", None, "Mirror every dab across the mesh's own Y axis."),
    ("z", "Z", None, "Mirror every dab across the mesh's own Z axis."),
]
SHORTCUTS = [
    ("LMB", "Paint"),
    ("Shift", "Smooth"),
    ("Ctrl", "Swap + / −"),
    ("B", "Brush size"),
]
SET_LABELS = {"flow": "Comb & length", "density": "Density", "packing": "Packing"}
SET_TIPS = {
    "flow": "The color set Comb and Length paint (R/G direction, B length). "
            "The fur material's Color0 follows it.",
    "density": "The color set Density paints. The fur material's Color1 follows it.",
    "packing": "The color set Packing paints. The fur material's Color2 follows it.",
}

_window = None


# ---------------------------------------------------------------- settings

def _load_settings():
    for key, default in brush.settings.items():
        var = OPTION_PREFIX + key
        if not cmds.optionVar(exists=var):
            continue
        value = cmds.optionVar(query=var)
        if isinstance(default, bool):
            brush.settings[key] = bool(value)
        elif isinstance(default, float):
            brush.settings[key] = float(value)
        else:
            brush.settings[key] = str(value)


def _set(key, value):
    brush.settings[key] = value
    var = OPTION_PREFIX + key
    if isinstance(value, bool):
        cmds.optionVar(intValue=(var, int(value)))
    elif isinstance(value, float):
        cmds.optionVar(floatValue=(var, value))
    else:
        cmds.optionVar(stringValue=(var, value))


def _default_radius():
    """First time only: 5% of the selected mesh's size."""
    if cmds.optionVar(exists=OPTION_PREFIX + "radius"):
        return
    shape = brush.selected_mesh()
    if not shape:
        return
    box = cmds.exactWorldBoundingBox(shape)
    size = max(box[3] - box[0], box[4] - box[1], box[5] - box[2])
    if size > 0:
        _set("radius", round(size * 0.05, 4))


def _ui_option(name, default):
    var = UI_PREFIX + name
    return cmds.optionVar(query=var) if cmds.optionVar(exists=var) else default


# ---------------------------------------------------------------- actions

def _with_mesh(action):
    shape = brush.selected_mesh()
    if not shape:
        cmds.warning("Flowmap Brush: select a mesh first.")
        return None
    return action(shape)


def _create(*_):
    _with_mesh(brush.ensure_color_set)


def _assign_material(*_):
    from . import fur_material
    _with_mesh(fur_material.assign)


def _reset(*_):
    def run(shape):
        answer = cmds.confirmDialog(
            title="Reset " + chosen_set(shape, "flow"),
            message="Reset every direction to neutral and every length to %.2f on %s?\n(Ctrl-Z undoes it.)"
                    % (brush.settings["default_length"], shape.split("|")[-1]),
            button=["Reset", "Cancel"], defaultButton="Cancel", cancelButton="Cancel", dismissString="Cancel")
        if answer == "Reset":
            brush.reset_color_set(shape)
    _with_mesh(run)


def _reset_scalar(kind):
    def run(shape):
        answer = cmds.confirmDialog(
            title="Reset " + chosen_set(shape, kind),
            message="Set the %s of every vertex to %.2f on %s?\n(Ctrl-Z undoes it.)"
                    % (kind, brush.settings["default_" + kind], shape.split("|")[-1]),
            button=["Reset", "Cancel"], defaultButton="Cancel", cancelButton="Cancel", dismissString="Cancel")
        if answer == "Reset":
            brush.reset_scalar_set(shape, kind)
    _with_mesh(run)


def _flip_changed(value):
    shape = brush.selected_mesh()
    if not shape:
        cmds.warning("Flowmap Brush: select a mesh first.")
        if qt.alive(_window):
            _window.flip.setChecked(not value)
        return
    brush.set_flip(shape, value)


def _sync_from_selection(*_):
    if qt.alive(_window):
        _window.sync()


def _fill_set_menus(shape):
    if qt.alive(_window):
        _window.fill_set_menus(shape)


def _set_picked(kind, label):
    shape = brush.selected_mesh()
    if not shape or label == NO_MESH:
        return
    name = label[:-len(NEW_SUFFIX)] if label.endswith(NEW_SUFFIX) else label
    for other in SET_KINDS:
        if other != kind and name == chosen_set(shape, other):
            cmds.warning("Flowmap Brush: '%s' already holds the %s; pick a different set." % (name, other))
            _fill_set_menus(shape)
            return
    if name == chosen_set(shape, kind):
        return
    choose_set(shape, kind, name)
    brush.get_cache(shape)          # re-reads colors from the new set, redraws arrows
    brush.show_painted_set(shape)
    from . import fur_material
    node = fur_material.apply_sets(shape)
    _fill_set_menus(shape)
    cmds.inViewMessage(assistMessage="%s: %s now uses <hl>%s</hl>%s"
                       % (shape.split("|")[-1], kind, name,
                          " (and %s reads it)" % node if node else ""),
                       position="topCenter", fade=True)


def _mode_changed(mode):
    _set("mode", mode)
    if qt.alive(_window):
        _window.apply_mode()
    brush.update_tool_icon()
    brush.show_painted_set(brush.selected_mesh())


def _operation_changed(prefix, op):
    _set(prefix + "_op", op)
    if qt.alive(_window):
        _window.show_operation_rows(prefix)


def _brush_setting_changed(key):
    """The tool changed a setting itself (B + drag radius): save it, move the slider."""
    _set(key, brush.settings[key])
    if qt.alive(_window) and key in _window.sliders:
        _window.sliders[key].set_value(brush.settings[key])


# ---------------------------------------------------------------- window

if qt.AVAILABLE:
    from . import theme
    QtCore, QtWidgets = qt.QtCore, qt.QtWidgets

    class BrushFlowWindow(QtWidgets.QWidget):

        def __init__(self, parent=None):
            super(BrushFlowWindow, self).__init__(parent)
            self.setWindowFlags(QtCore.Qt.Window)
            self.setObjectName(OBJECT_NAME)
            self.setWindowTitle("Brush Flow")
            self.setWindowIcon(theme.icon("logo", BRAND, 32))
            self.setAttribute(QtCore.Qt.WA_DeleteOnClose)
            self.sliders = {}
            self.panels = {}
            self.flow_rows = {}
            self.value_rows = {}
            self.set_menus = {}
            self._job = None

            outer = QtWidgets.QVBoxLayout(self)
            outer.setContentsMargins(0, 0, 0, 0)
            scroll = QtWidgets.QScrollArea()
            scroll.setObjectName("bfScroll")
            scroll.setWidgetResizable(True)
            scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
            content = QtWidgets.QWidget()
            content.setObjectName("bfContent")
            self.layout_ = QtWidgets.QVBoxLayout(content)
            self.layout_.setContentsMargins(14, 14, 14, 14)
            self.layout_.setSpacing(12)
            scroll.setWidget(content)
            outer.addWidget(scroll)
            self.content = content

            self._build_header()
            self._build_actions()
            self._build_mode_tiles()
            self._build_mode_card()
            self._build_brush_card()
            self._build_shortcuts()
            self._build_setup()
            self.layout_.addStretch(1)

            self.apply_mode()
            self.sync()
            self._job = cmds.scriptJob(event=("SelectionChanged", _sync_from_selection))

        # -------------------------------------------------- sections

        def _build_header(self):
            row = QtWidgets.QHBoxLayout()
            row.setSpacing(8)
            logo = QtWidgets.QLabel()
            logo.setPixmap(theme.pixmap("logo", BRAND, 26))
            row.addWidget(logo)
            row.addWidget(theme.label("Brush Flow", "title"))
            row.addStretch(1)
            self.chip = theme.MeshChip()
            row.addWidget(self.chip)
            self.layout_.addLayout(row)

        def _build_actions(self):
            row = QtWidgets.QHBoxLayout()
            row.setSpacing(8)
            self.start = theme.button("Start painting", "paint", P["on_accent"], "primary", size=20, tooltip=(
                "Turn on the brush for the selected mesh. Paint with the left mouse button."))
            self.start.clicked.connect(lambda *_: brush.activate())
            material = theme.button("Fur material", "material", P["text"], "secondary", tooltip=(
                "Put the furFlowShell fur shader on the selected mesh, hook it up to the color sets "
                "(Color0/1/2) and switch the viewport to textured view."))
            material.clicked.connect(_assign_material)
            row.addWidget(self.start, 3)
            row.addWidget(material, 2)
            self.layout_.addLayout(row)

        def _build_mode_tiles(self):
            row = QtWidgets.QHBoxLayout()
            row.setSpacing(8)
            group = QtWidgets.QButtonGroup(self)
            self.tiles = {}
            for mode, text, _description, tooltip in MODES:
                tile = QtWidgets.QToolButton()
                tile.setText(text)
                tile.setCheckable(True)
                tile.setToolButtonStyle(QtCore.Qt.ToolButtonTextUnderIcon)
                tile.setIcon(theme.icon(mode, MODE_ACCENT[mode], 28, on_color=P["on_accent"]))
                tile.setIconSize(QtCore.QSize(28, 28))
                tile.setMinimumHeight(72)
                tile.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
                tile.setCursor(QtCore.Qt.PointingHandCursor)
                tile.setStyleSheet(theme.tile_stylesheet(MODE_ACCENT[mode]))
                tile.setToolTip(tooltip)
                tile.clicked.connect(lambda _checked=False, m=mode: _mode_changed(m))
                group.addButton(tile)
                row.addWidget(tile)
                self.tiles[mode] = tile
            self.layout_.addLayout(row)

        def _build_mode_card(self):
            card = theme.Card(name="modeCard")
            header = QtWidgets.QHBoxLayout()
            header.setSpacing(8)
            self.mode_icon = QtWidgets.QLabel()
            self.mode_title = theme.label("", "modeTitle")
            header.addWidget(self.mode_icon)
            header.addWidget(self.mode_title)
            header.addStretch(1)
            card.body.addLayout(header)
            self.mode_text = theme.label("", "hint", wrap=True)
            card.body.addWidget(self.mode_text)

            comb = QtWidgets.QWidget()
            comb_layout = QtWidgets.QVBoxLayout(comb)
            comb_layout.setContentsMargins(0, 2, 0, 0)
            arrows = theme.checkbox("Show direction arrows", brush.settings["show_arrows"], tooltip=(
                "Draw small arrows on the mesh showing the painted direction while the brush is on."))
            arrows.toggled.connect(lambda v: (_set("show_arrows", bool(v)), brush.set_show_arrows(v)))
            comb_layout.addWidget(arrows)
            self.panels["comb"] = comb
            card.body.addWidget(comb)

            for prefix in ("length",) + SCALAR_KINDS:
                self.panels[prefix] = self._scalar_panel(prefix)
                card.body.addWidget(self.panels[prefix])
            self.mode_card = card
            self.layout_.addWidget(card)

        def _slider(self, text, key, minimum, maximum, tooltip, **kwargs):
            row = theme.SliderRow(text, brush.settings[key], minimum, maximum, tooltip=tooltip, **kwargs)
            row.valueChanged.connect(lambda value, k=key: _set(k, float(value)))
            self.sliders[key] = row
            return row

        def _scalar_panel(self, prefix):
            panel = QtWidgets.QWidget()
            layout = QtWidgets.QVBoxLayout(panel)
            layout.setContentsMargins(0, 2, 0, 0)
            layout.setSpacing(10)
            ops = theme.Segmented(OPERATIONS, brush.settings[prefix + "_op"])
            ops.changed.connect(lambda op, p=prefix: _operation_changed(p, op))
            layout.addWidget(ops)
            self.flow_rows[prefix] = self._slider(
                "Amount per dab", prefix + "_flow", 0.0, 1.0,
                "How much each dab adds or takes away (Flow).")
            self.value_rows[prefix] = self._slider(
                "Target", prefix + "_value", 0.0, 1.0,
                "The %s that Replace paints (Value)." % prefix)
            layout.addWidget(self.flow_rows[prefix])
            layout.addWidget(self.value_rows[prefix])
            if prefix in SCALAR_KINDS:
                layout.addSpacing(2)
                layout.addWidget(theme.rule())
                layout.addWidget(self._slider(
                    "Reset to", "default_" + prefix, 0.0, 1.0,
                    "The %s a new %s set starts with, and what Reset sets every vertex to."
                    % (prefix, prefix)))
                reset = theme.button("Reset whole mesh…", "reset", P["danger"], "danger", size=16,
                                     tooltip="Set the %s of every vertex to the Reset to value. "
                                             "Ctrl-Z undoes it." % prefix)
                reset.clicked.connect(lambda *_, k=prefix: _reset_scalar(k))
                layout.addWidget(reset)
            return panel

        def _build_brush_card(self):
            card = theme.Card("Brush", "brush")
            card.body.addWidget(self._slider(
                "Size", "radius", 0.001, max(50.0, brush.settings["radius"]),
                "Brush radius in scene units. In the viewport, hold B and drag left or right to change it.",
                field_max=100000.0, decimals=4, log=True))
            card.body.addWidget(self._slider(
                "Strength", "strength", 0.0, 1.0, "How strongly each dab combs or paints."))

            for text, tip, items, key in (
                    ("Falloff", "How the brush fades from its middle to its edge.", FALLOFFS, "falloff"),
                    ("Mirror", "Symmetry: also paint the mirrored side, across the mesh's own axis.",
                     SYMMETRY, "symmetry")):
                row = QtWidgets.QHBoxLayout()
                row.setSpacing(10)
                row.addWidget(theme.row_label(text, tip))
                seg = theme.Segmented(items, brush.settings[key])
                seg.changed.connect(lambda value, k=key: _set(k, value))
                row.addWidget(seg, 1)
                card.body.addLayout(row)

            front = theme.checkbox("Front faces only", brush.settings["front_only"], tooltip=(
                "Only paint faces turned toward you, so the brush never reaches through to the "
                "back of the mesh."))
            front.toggled.connect(lambda v: _set("front_only", bool(v)))
            card.body.addWidget(front)
            self.layout_.addWidget(card)

        def _build_shortcuts(self):
            card = theme.Card("While painting", "keyboard")
            grid = QtWidgets.QGridLayout()
            grid.setHorizontalSpacing(8)
            grid.setVerticalSpacing(8)
            for index, (key, text) in enumerate(SHORTCUTS):
                row, column = divmod(index, 2)
                cell = QtWidgets.QHBoxLayout()
                cell.setSpacing(7)
                cell.addWidget(theme.keycap(key))
                cell.addWidget(theme.label("+ drag", "hint"))
                cell.addWidget(theme.label(text))
                cell.addStretch(1)
                grid.addLayout(cell, row, column)
            card.body.addLayout(grid)
            card.setToolTip("Hold Shift to smooth the fur, Ctrl to swap Add and Subtract, "
                            "B and drag left/right to resize the brush.")
            self.layout_.addWidget(card)

        def _build_setup(self):
            section = theme.Collapsible("Mesh setup", opened=bool(_ui_option("setup_open", 0)))
            section.toggled.connect(lambda v: cmds.optionVar(intValue=(UI_PREFIX + "setup_open", int(v))))
            body = section.body
            body.addWidget(theme.label("Which color sets the brush paints. The fur material follows "
                                       "your pick.", "hint", wrap=True))
            for kind in SET_KINDS:
                row = QtWidgets.QHBoxLayout()
                row.setSpacing(10)
                row.addWidget(theme.row_label(SET_LABELS[kind], SET_TIPS[kind]))
                combo = QtWidgets.QComboBox()
                combo.setToolTip(SET_TIPS[kind])
                combo.setCursor(QtCore.Qt.PointingHandCursor)
                combo.activated.connect(lambda index, k=kind, c=combo: _set_picked(k, c.itemText(index)))
                row.addWidget(combo, 1)
                body.addLayout(row)
                self.set_menus[kind] = combo
            body.addWidget(theme.rule())
            body.addWidget(self._slider(
                "Default length", "default_length", 0.0, 1.0,
                "The length a new flow set starts with, and what Reset sets every vertex to."))
            self.flip = theme.checkbox("Flip green channel", False, tooltip=(
                "Store green as -V (G = 1 - G) for shaders whose V runs downward. "
                "Rewrites the whole flow set on this mesh."))
            self.flip.clicked.connect(_flip_changed)
            body.addWidget(self.flip)
            row = QtWidgets.QHBoxLayout()
            row.setSpacing(8)
            create = theme.button("Create flow set", "add", P["text"], size=16, tooltip=(
                "Add the flow color set to the selected mesh (the brush also does this on the "
                "first stroke)."))
            create.clicked.connect(_create)
            reset = theme.button("Reset comb && length…", "reset", P["danger"], "danger", size=16,
                                 tooltip="Point every direction straight along the surface again and set "
                                         "every length to Default length. Ctrl-Z undoes it.")
            reset.clicked.connect(_reset)
            row.addWidget(create, 1)
            row.addWidget(reset, 1)
            body.addLayout(row)
            self.layout_.addWidget(section)

        # -------------------------------------------------- state

        def apply_mode(self):
            mode = brush.settings["mode"]
            if mode not in MODE_ACCENT:
                mode = "comb"
            accent = MODE_ACCENT[mode]
            self.setStyleSheet(theme.stylesheet(accent))
            self.tiles[mode].setChecked(True)
            _key, text, description, tooltip = [m for m in MODES if m[0] == mode][0]
            self.mode_icon.setPixmap(theme.pixmap(mode, accent, 22))
            self.mode_title.setText(text)
            self.mode_text.setText(description)
            self.mode_card.setToolTip(tooltip)
            for key, panel in self.panels.items():
                panel.setVisible(key == mode)
            if mode in self.flow_rows:
                self.show_operation_rows(mode)

        def show_operation_rows(self, prefix):
            add = brush.settings[prefix + "_op"] in ("add", "subtract")
            self.flow_rows[prefix].setVisible(add)
            self.value_rows[prefix].setVisible(not add)

        def sync(self):
            shape = brush.selected_mesh()
            self.chip.set_mesh(shape.split("|")[-1] if shape else None)
            self.flip.setEnabled(bool(shape))
            self.flip.setChecked(brush.get_flip(shape) if shape else False)
            self.fill_set_menus(shape)

        def fill_set_menus(self, shape):
            """List the color sets on `shape` in the set pickers. A picked set the mesh
            doesn't have yet shows as "name (new)": the brush creates it on first use."""
            existing = all_color_sets(shape) if shape else []
            for kind, combo in self.set_menus.items():
                combo.blockSignals(True)
                combo.clear()
                if not shape:
                    combo.addItem(NO_MESH)
                    combo.setEnabled(False)
                else:
                    current = chosen_set(shape, kind)
                    labels = list(existing)
                    if current not in labels:
                        labels.append(current + NEW_SUFFIX)
                    combo.addItems(labels)
                    combo.setCurrentIndex(labels.index(current) if current in labels else len(labels) - 1)
                    combo.setEnabled(True)
                combo.blockSignals(False)

        # -------------------------------------------------- geometry + cleanup

        def restore_geometry(self):
            saved = str(_ui_option("geometry", "")).split()
            if len(saved) == 4:
                try:
                    x, y, w, h = [int(v) for v in saved]
                except ValueError:
                    x = None
                if x is not None and qt.QtGui.QGuiApplication.screenAt(QtCore.QPoint(x + 40, y + 20)):
                    self.setGeometry(x, y, max(w, 320), max(h, 300))
                    return
            screen = (self.parent().screen() if self.parent() is not None and hasattr(self.parent(), "screen")
                      else qt.QtGui.QGuiApplication.primaryScreen())
            available = screen.availableGeometry()
            height = min(self._tallest_content() + 8, available.height() - 80)
            self.resize(WINDOW_WIDTH, height)
            self.move(available.x() + available.width() - WINDOW_WIDTH - 80,
                      available.y() + max(40, (available.height() - height) // 2))

        def _tallest_content(self):
            """Content height of the mode with the most settings, so switching modes
            doesn't need scrolling in a fresh window."""
            heights = []
            for mode in self.panels:
                for key, panel in self.panels.items():
                    panel.setVisible(key == mode)
                self.layout_.activate()
                heights.append(self.content.sizeHint().height())
            self.apply_mode()
            return max(heights)

        def closeEvent(self, event):
            global _window
            geometry = self.geometry()
            cmds.optionVar(stringValue=(UI_PREFIX + "geometry", "%d %d %d %d" % (
                geometry.x(), geometry.y(), geometry.width(), geometry.height())))
            if self._job is not None and cmds.scriptJob(exists=self._job):
                cmds.scriptJob(kill=self._job, force=True)
            self._job = None
            if brush.settings_changed is _brush_setting_changed:
                brush.settings_changed = None
            if brush.color_sets_changed is _fill_set_menus:
                brush.color_sets_changed = None
            if _window is self:
                _window = None
            super(BrushFlowWindow, self).closeEvent(event)


def is_open():
    return qt.alive(_window) and _window.isVisible()


def close():
    global _window
    if qt.alive(_window):
        _window.close()
    _window = None


def show():
    global _window
    _load_settings()
    _default_radius()
    if not qt.AVAILABLE:
        cmds.warning("Flowmap Brush: the tool window needs PySide (Maya's Qt), which isn't available.")
        return None
    if cmds.window(OLD_WINDOW, exists=True):
        cmds.deleteUI(OLD_WINDOW)
    close()
    _window = BrushFlowWindow(qt.maya_main_window())
    brush.settings_changed = _brush_setting_changed
    brush.color_sets_changed = _fill_set_menus
    _window.restore_geometry()
    _window.show()
    _window.raise_()
    _window.activateWindow()
    return _window
