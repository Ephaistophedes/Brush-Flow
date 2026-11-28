"""Tool window for the flowmap brush (plain maya.cmds, works in Maya 2022 and 2023)."""

import maya.cmds as cmds

from . import brush
from .mesh_cache import SCALAR_KINDS, SET_KINDS, all_color_sets, choose_set, chosen_set

WINDOW = "flowmapBrushWindow"
OPTION_PREFIX = "flowmapBrush_"
FALLOFFS = [("Smooth", "smooth"), ("Linear", "linear"), ("Constant", "constant")]
SYMMETRY = [("Off", "off"), ("X", "x"), ("Y", "y"), ("Z", "z")]
NEW_SUFFIX = " (new)"
NO_MESH = "(no mesh selected)"
WINDOW_HEIGHT = 900

_controls = {}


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
        cmds.checkBox(_controls["flip"], edit=True, value=not value)
        return
    brush.set_flip(shape, value)


def _sync_from_selection(*_):
    if not cmds.window(WINDOW, exists=True):
        return
    shape = brush.selected_mesh()
    label = shape.split("|")[-1] if shape else "(no mesh selected)"
    cmds.text(_controls["mesh"], edit=True, label="Mesh: " + label)
    cmds.checkBox(_controls["flip"], edit=True, value=brush.get_flip(shape) if shape else False,
                  enable=bool(shape))
    _fill_set_menus(shape)


# ---------------------------------------------------------------- color set pickers

def _fill_set_menus(shape):
    """List the color sets on `shape` in the Flow/Density/Packing set menus. A picked set
    the mesh doesn't have yet shows as "name (new)": the brush creates it on first use."""
    if not cmds.window(WINDOW, exists=True):
        return
    existing = all_color_sets(shape)
    for kind in SET_KINDS:
        grp = _controls["set_" + kind]
        menu = grp + "|OptionMenu"
        for item in cmds.optionMenuGrp(grp, query=True, itemListLong=True) or []:
            cmds.deleteUI(item)
        if not shape:
            cmds.menuItem(label=NO_MESH, parent=menu)
            cmds.optionMenuGrp(grp, edit=True, enable=False)
            continue
        current = chosen_set(shape, kind)
        labels = list(existing)
        if current not in labels:
            labels.append(current + NEW_SUFFIX)
        for label in labels:
            cmds.menuItem(label=label, parent=menu)
        selected = labels.index(current) if current in labels else len(labels) - 1
        cmds.optionMenuGrp(grp, edit=True, enable=True, select=selected + 1)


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
    _update_enable()
    brush.show_painted_set(brush.selected_mesh())


def _brush_setting_changed(key):
    """The tool changed a setting itself (B + drag radius): save it, move the slider."""
    value = brush.settings[key]
    _set(key, value)
    control = _controls.get(key)
    if control and cmds.floatSliderGrp(control, exists=True):
        if value > cmds.floatSliderGrp(control, query=True, maxValue=True):
            cmds.floatSliderGrp(control, edit=True, maxValue=value)
        cmds.floatSliderGrp(control, edit=True, value=value)


def _update_enable():
    mode = brush.settings["mode"]
    for prefix in ("length",) + SCALAR_KINDS:
        cmds.frameLayout(_controls[prefix + "_frame"], edit=True, enable=mode == prefix)
        add = brush.settings[prefix + "_op"] in ("add", "subtract")
        cmds.floatSliderGrp(_controls[prefix + "_flow"], edit=True, enable=add)
        cmds.floatSliderGrp(_controls[prefix + "_value"], edit=True, enable=not add)


# ---------------------------------------------------------------- window

def _slider(label, key, minimum, maximum, field_max=None, precision=3):
    def changed(value):
        _set(key, float(value))
    return cmds.floatSliderGrp(label=label, field=True, value=brush.settings[key],
                               minValue=minimum, maxValue=maximum,
                               fieldMinValue=minimum, fieldMaxValue=field_max or maximum,
                               precision=precision, columnWidth3=(110, 60, 160),
                               changeCommand=changed, dragCommand=changed)


def _scalar_frame(prefix, label):
    """Operation + Flow + Value controls for Length, Density or Packing. The Density and
    Packing frames are left open so their reset controls can follow; the caller closes them."""
    _controls[prefix + "_frame"] = cmds.frameLayout(label=label, collapsable=False, marginHeight=4)
    ops = ["add", "subtract", "replace"]
    op = brush.settings[prefix + "_op"]
    key = prefix + "_op"
    cmds.radioButtonGrp(label="Operation", numberOfRadioButtons=3,
                        labelArray3=("Add", "Subtract", "Replace"),
                        select=ops.index(op) + 1 if op in ops else 1, columnWidth4=(110, 60, 80, 80),
                        onCommand1=lambda *_: (_set(key, "add"), _update_enable()),
                        onCommand2=lambda *_: (_set(key, "subtract"), _update_enable()),
                        onCommand3=lambda *_: (_set(key, "replace"), _update_enable()))
    _controls[prefix + "_flow"] = _slider("Flow", prefix + "_flow", 0.0, 1.0)
    _controls[prefix + "_value"] = _slider("Value", prefix + "_value", 0.0, 1.0)
    if prefix == "length":
        cmds.setParent("..")


def show():
    _load_settings()
    _default_radius()
    if cmds.window(WINDOW, exists=True):
        cmds.deleteUI(WINDOW)
    cmds.window(WINDOW, title="Flowmap Brush", widthHeight=(360, WINDOW_HEIGHT))
    cmds.columnLayout(adjustableColumn=True, rowSpacing=6, columnAttach=("both", 8))

    cmds.separator(style="none", height=4)
    _controls["mesh"] = cmds.text(label="Mesh:", align="left")
    cmds.button(label="Activate Brush", height=34, command=lambda *_: brush.activate())
    cmds.button(label="Assign Fur Material", annotation=(
        "Put the furFlowShell GLSL shader on the selected mesh, hook it up to furFlow "
        "(and furDensity / furPacking) and switch the viewport to textured view."), command=_assign_material)
    cmds.text(label="LMB paint  |  Shift smooth  |  Ctrl flip add/subtract", align="left",
              font="smallPlainLabelFont")
    cmds.text(label="B + drag left/right: brush size", align="left", font="smallPlainLabelFont")

    cmds.separator(height=8)
    modes = ["comb", "length", "density", "packing"]
    mode = brush.settings["mode"]
    cmds.radioButtonGrp(label="Mode", numberOfRadioButtons=4,
                        labelArray4=("Comb (R/G)", "Length (B)", "Density", "Packing"),
                        select=modes.index(mode) + 1 if mode in modes else 1,
                        columnWidth5=(40, 82, 78, 64, 64),
                        onCommand1=lambda *_: _mode_changed("comb"),
                        onCommand2=lambda *_: _mode_changed("length"),
                        onCommand3=lambda *_: _mode_changed("density"),
                        onCommand4=lambda *_: _mode_changed("packing"))
    _controls["radius"] = _slider("Radius", "radius", 0.001, max(50.0, brush.settings["radius"]),
                                  field_max=100000.0, precision=4)
    _slider("Strength", "strength", 0.0, 1.0)
    falloff_menu = cmds.optionMenuGrp(label="Falloff", columnWidth2=(110, 120),
                                      changeCommand=lambda label: _set(
                                          "falloff", dict(FALLOFFS)[label]))
    for label, _value in FALLOFFS:
        cmds.menuItem(label=label)
    current = [v for _l, v in FALLOFFS].index(brush.settings["falloff"]) if \
        brush.settings["falloff"] in [v for _l, v in FALLOFFS] else 0
    cmds.optionMenuGrp(falloff_menu, edit=True, select=current + 1)
    symmetry_menu = cmds.optionMenuGrp(label="Symmetry", columnWidth2=(110, 120),
                                       annotation="Mirror every dab across the mesh's own X, Y or Z axis.",
                                       changeCommand=lambda label: _set(
                                           "symmetry", dict(SYMMETRY)[label]))
    for label, _value in SYMMETRY:
        cmds.menuItem(label=label)
    values = [v for _l, v in SYMMETRY]
    cmds.optionMenuGrp(symmetry_menu, edit=True,
                       select=values.index(brush.settings["symmetry"]) + 1
                       if brush.settings["symmetry"] in values else 1)
    cmds.checkBox(label="Front faces only", value=brush.settings["front_only"],
                  changeCommand=lambda v: _set("front_only", bool(v)))

    _scalar_frame("length", "Length (B)")
    _scalar_frame("density", "Density (1 = every strand, 0 = bare)")
    _slider("Default density", "default_density", 0.0, 1.0)
    cmds.button(label="Reset density...", command=lambda *_: _reset_scalar("density"))
    cmds.setParent("..")
    _scalar_frame("packing", "Packing (1 = finer, denser strands, 0 = normal)")
    _slider("Default packing", "default_packing", 0.0, 1.0)
    cmds.button(label="Reset packing...", command=lambda *_: _reset_scalar("packing"))
    cmds.setParent("..")

    cmds.frameLayout(label="Color sets", collapsable=False, marginHeight=4)
    _controls["set_flow"] = cmds.optionMenuGrp(
        label="Flow set", columnWidth2=(110, 200), changeCommand=lambda label: _set_picked("flow", label),
        annotation="The color set Comb and Length paint (R/G direction, B length). "
                   "The fur material's Color0 follows it.")
    _controls["set_density"] = cmds.optionMenuGrp(
        label="Density set", columnWidth2=(110, 200),
        changeCommand=lambda label: _set_picked("density", label),
        annotation="The color set Density paints. The fur material's Color1 follows it.")
    _controls["set_packing"] = cmds.optionMenuGrp(
        label="Packing set", columnWidth2=(110, 200),
        changeCommand=lambda label: _set_picked("packing", label),
        annotation="The color set Packing paints. The fur material's Color2 follows it.")
    _slider("Default length", "default_length", 0.0, 1.0)
    _controls["flip"] = cmds.checkBox(label="Flip green (G = -V)", changeCommand=_flip_changed)
    cmds.checkBox(label="Show direction arrows", value=brush.settings["show_arrows"],
                  changeCommand=lambda v: (_set("show_arrows", bool(v)), brush.set_show_arrows(v)))
    cmds.rowLayout(numberOfColumns=2, adjustableColumn=2, columnWidth2=(170, 170))
    cmds.button(label="Create color set", command=_create)
    cmds.button(label="Reset color set...", command=_reset)
    cmds.setParent("..")
    cmds.setParent("..")

    brush.settings_changed = _brush_setting_changed
    brush.color_sets_changed = _fill_set_menus
    _update_enable()
    _sync_from_selection()
    cmds.scriptJob(event=("SelectionChanged", _sync_from_selection), parent=WINDOW)
    cmds.showWindow(WINDOW)
    # Maya reopens windows at their remembered size, which can be too short for newer controls.
    if cmds.window(WINDOW, query=True, height=True) < WINDOW_HEIGHT:
        cmds.window(WINDOW, edit=True, height=WINDOW_HEIGHT)
