"""The flowmap brush tool: a draggerContext that combs R/G and paints B on a mesh.

Comb  (LMB):        corners under the brush turn toward the stroke direction.
Length (LMB):       B goes up (Add), down (Subtract) or toward a value (Replace);
                    Ctrl flips Add and Subtract.
Density (LMB):      like Length, but paints the separate density color set
                    (1 = every strand, 0 = bare skin).
Packing (LMB):      like Density, in the packing set (0 = normal strands,
                    1 = finer, more tightly packed strands).
B + LMB drag:       left/right changes the brush radius.
Shift + LMB:        smooth directions (Comb mode), lengths or densities.
Symmetry X/Y/Z:     every dab is repeated on the other side of the mesh's own axis.

During a drag colors are written straight to the mesh. On release one undoable
`flowmapBrushStroke` command records the before/after values: one Ctrl-Z per stroke.
"""

import math

import maya.cmds as cmds
import maya.api.OpenMaya as om
import maya.api.OpenMayaUI as omui

from . import frames
from .mesh_cache import FLIP_ATTR, SCALAR_KINDS, SET_KINDS, MeshCache, all_color_sets, chosen_set, flow_set

CONTEXT_NAME = "flowmapBrushCtx"
DISPLAY_TYPE = "flowmapBrushDisplay"
STROKE_CMD = "flowmapBrushStroke"
STEP_PIXELS = 4.0
DAB_SPACING = 0.1      # fraction of the radius the brush moves between dabs

settings = {
    "mode": "comb",            # "comb", "length", "density" or "packing"
    "radius": 1.0,             # world units
    "strength": 0.5,
    "falloff": "smooth",       # "smooth", "linear", "constant"
    "length_op": "add",        # "add", "subtract" or "replace"
    "length_value": 1.0,
    "length_flow": 0.1,
    "default_length": 1.0,
    "density_op": "replace",   # "add", "subtract" or "replace"
    "density_value": 0.5,
    "density_flow": 0.1,
    "default_density": 1.0,
    "packing_op": "replace",   # "add", "subtract" or "replace"
    "packing_value": 1.0,
    "packing_flow": 0.1,
    "default_packing": 0.0,
    "front_only": True,
    "show_arrows": True,
    "symmetry": "off",         # "off", "x", "y", "z" (the mesh's own axes)
}
SYMMETRY_AXES = {"x": 0, "y": 1, "z": 2}

# Read by the display node's draw override every viewport refresh.
# "circle" and "stroke" are lists: the brush, plus its mirror when symmetry is on.
draw = {"circle": None, "stroke": None, "arrows": {}}

_cache = None
_stroke = None
_resize = None
_pending = None

# Called as settings_changed(key) when the tool itself changes a setting (B + drag
# radius), so the tool window can update its slider and saved value.
settings_changed = None
# Called as color_sets_changed(shape) after the brush creates a color set, so the tool
# window can list it in its Flow set / Density set menus.
color_sets_changed = None


# ---------------------------------------------------------------- mesh helpers

def selected_mesh():
    """Full path of the first selected non-intermediate mesh shape, or None."""
    for node in cmds.ls(selection=True, long=True, objectsOnly=True) or []:
        if cmds.nodeType(node) == "mesh":
            if not cmds.getAttr(node + ".intermediateObject"):
                return node
            continue
        shapes = cmds.listRelatives(node, shapes=True, noIntermediate=True,
                                    type="mesh", fullPath=True) or []
        if shapes:
            return shapes[0]
    return None


def get_cache(shape):
    global _cache
    if _cache is None or _cache.shape != shape or _cache.is_stale():
        _cache = MeshCache(shape)
        if _cache.missing_uv_faces:
            om.MGlobal.displayWarning(
                "Flowmap Brush: %d face(s) have no usable UVs and will not take a direction."
                % _cache.missing_uv_faces)
        rebuild_arrows()
    elif _cache.update_set_names():
        rebuild_arrows()
    _cache.flip = get_flip(shape)
    return _cache


def get_flip(shape):
    if cmds.attributeQuery(FLIP_ATTR, node=shape, exists=True):
        return bool(cmds.getAttr(shape + "." + FLIP_ATTR))
    return False


def has_color_set(shape, color_set=None):
    """Does `shape` have `color_set` (default: its flow set)?"""
    return (color_set or flow_set(shape)) in all_color_sets(shape)


def painted_set(shape=None):
    """The color set the current mode paints on `shape` (default: the selected mesh)."""
    shape = shape or selected_mesh()
    if settings["mode"] in SCALAR_KINDS:
        return chosen_set(shape, settings["mode"])
    return flow_set(shape)


def _sets_changed(shape):
    """A color set was just created: point the mesh's fur shader at it, update the window."""
    try:
        from . import fur_material
        fur_material.apply_sets(shape)
    except Exception as error:
        om.MGlobal.displayWarning("Flowmap Brush: couldn't update the fur shader's streams: %s" % error)
    if color_sets_changed is not None:
        try:
            color_sets_changed(shape)
        except Exception:
            pass


def _warn_history(shape):
    history = [h for h in (cmds.listHistory(shape, pruneDagObjects=True) or [])
               if h != shape and cmds.nodeType(h) not in ("groupId", "groupParts")
               and "geometryFilter" not in (cmds.nodeType(h, inherited=True) or [])]
    if history:
        om.MGlobal.displayWarning(
            "Flowmap Brush: %s has construction history (%s). If painted colors reset, "
            "delete non-deformer history first." % (shape.split("|")[-1], history[0]))


def _show_colors(shape):
    """Display the set the current mode paints (the flow set if that set is missing)."""
    color_set = painted_set(shape)
    if not has_color_set(shape, color_set):
        color_set = flow_set(shape)
    if has_color_set(shape, color_set):
        cmds.polyColorSet(shape, currentColorSet=True, colorSet=color_set)
    cmds.setAttr(shape + ".displayColors", True)


def show_painted_set(shape):
    """Called when the mode changes, so the viewport shows what is being painted."""
    existing = all_color_sets(shape)
    if any(chosen_set(shape, kind) in existing for kind in SET_KINDS):
        _show_colors(shape)
        refresh_view()


def fill_all(shape, color, color_set=None):
    """Set every corner of `color_set` (default: the flow set) to `color` as one undoable step."""
    cache = get_cache(shape)
    color_set = color_set or cache.flow_set
    colors = cache.colors_for(color_set)
    corners = list(range(cache.num_corners))
    commit(cache, corners, [list(colors[c]) for c in corners], [list(color) for _ in corners], color_set)


def ensure_color_set(shape):
    """Create the flow set (neutral direction, default length) if it is missing."""
    name = flow_set(shape)
    if has_color_set(shape, name):
        _show_colors(shape)
        return
    _warn_history(shape)
    cmds.undoInfo(openChunk=True, chunkName="Create %s color set" % name)
    try:
        cmds.polyColorSet(shape, create=True, colorSet=name, representation="RGBA", clamped=True)
        _show_colors(shape)
        if _cache is not None and _cache.shape == shape:
            _cache.read_colors(("flow",))
        fill_all(shape, (0.5, 0.5, settings["default_length"], 1.0))
    finally:
        cmds.undoInfo(closeChunk=True)
    om.MGlobal.displayInfo("Flowmap Brush: created color set '%s' on %s." % (name, shape))
    _sets_changed(shape)


def reset_color_set(shape):
    ensure_color_set(shape)
    fill_all(shape, (0.5, 0.5, settings["default_length"], 1.0))
    refresh_view()


def _grey(value):
    value = frames.clamp01(value)
    return (value, value, value, 1.0)


def ensure_scalar_set(shape, kind):
    """Create the `kind` ("density"/"packing") set, filled with its default, if missing."""
    name = chosen_set(shape, kind)
    if has_color_set(shape, name):
        _show_colors(shape)
        return
    _warn_history(shape)
    cmds.undoInfo(openChunk=True, chunkName="Create %s color set" % name)
    try:
        cmds.polyColorSet(shape, create=True, colorSet=name, representation="RGBA", clamped=True)
        _show_colors(shape)
        if _cache is not None and _cache.shape == shape:
            _cache.read_colors((kind,))
        fill_all(shape, _grey(settings["default_" + kind]), name)
    finally:
        cmds.undoInfo(closeChunk=True)
    om.MGlobal.displayInfo("Flowmap Brush: created color set '%s' on %s." % (name, shape))
    _sets_changed(shape)


def reset_scalar_set(shape, kind):
    ensure_scalar_set(shape, kind)
    fill_all(shape, _grey(settings["default_" + kind]), chosen_set(shape, kind))
    refresh_view()


def set_flip(shape, value):
    """Turn flip green on/off for `shape`, inverting G of every corner (one undo step)."""
    value = bool(value)
    if get_flip(shape) == value:
        return
    cmds.undoInfo(openChunk=True, chunkName="Flip flowmap green")
    try:
        if not cmds.attributeQuery(FLIP_ATTR, node=shape, exists=True):
            cmds.addAttr(shape, longName=FLIP_ATTR, attributeType="bool", defaultValue=False)
        cmds.setAttr(shape + "." + FLIP_ATTR, value)
        if has_color_set(shape):
            cache = get_cache(shape)
            corners = list(range(cache.num_corners))
            before = [list(cache.colors[c]) for c in corners]
            after = [[c[0], 1.0 - c[1], c[2], c[3]] for c in before]
            commit(cache, corners, before, after)
    finally:
        cmds.undoInfo(closeChunk=True)
    rebuild_arrows()
    refresh_view()


# ---------------------------------------------------------------- undo plumbing

def commit(cache, corners, before, after, color_set=None):
    """Record a change through the undoable command (which also applies `after`)."""
    global _pending
    _pending = {
        "shape": cache.shape,
        "color_set": color_set or cache.flow_set,
        "corners": list(corners),
        "faces": [cache.corner_face[c] for c in corners],
        "verts": [cache.corner_vert[c] for c in corners],
        "before": before,
        "after": after,
    }
    getattr(cmds, STROKE_CMD)()


def take_pending():
    global _pending
    data, _pending = _pending, None
    return data


def apply_record(data, key):
    """Called by the command on do/redo ("after") and undo ("before")."""
    if not data:
        return
    from .mesh_cache import write_face_vertex_colors
    colors = data[key]
    color_set = data.get("color_set") or flow_set(data["shape"])
    if not cmds.objExists(data["shape"]):
        return
    write_face_vertex_colors(data["shape"], data["faces"], data["verts"], colors, color_set)
    # A record from before the flow/density set was switched writes a set the cache doesn't hold.
    if (_cache is not None and _cache.shape == data["shape"]
            and color_set in _cache.set_names()):
        cached = _cache.colors_for(color_set)
        if len(cached) > max(data["corners"] or [0]):
            touched_faces = set()
            for corner, color in zip(data["corners"], colors):
                cached[corner] = list(color)
                touched_faces.add(_cache.corner_face[corner])
            if color_set == _cache.flow_set:
                update_arrows(touched_faces)
    refresh_view()


# ---------------------------------------------------------------- display

def refresh_view():
    try:
        omui.M3dView.active3dView().refresh(False, True)
    except Exception:
        pass


def rebuild_arrows():
    draw["arrows"] = {}
    if _cache is not None and settings["show_arrows"]:
        update_arrows(_cache.arrow_faces)


def update_arrows(faces):
    if _cache is None or not settings["show_arrows"]:
        return
    arrows = draw["arrows"]
    for face in faces:
        if face not in _cache.arrow_faces:
            continue
        arrow = _cache.face_arrow(face)
        if arrow is None:
            arrows.pop(face, None)
        else:
            arrows[face] = arrow


def set_show_arrows(value):
    settings["show_arrows"] = bool(value)
    rebuild_arrows()
    refresh_view()


def _ensure_display_node():
    if cmds.ls(type=DISPLAY_TYPE):
        return
    cmds.undoInfo(stateWithoutFlush=False)
    try:
        shape = cmds.createNode(DISPLAY_TYPE, name="flowmapBrushDisplayShape", skipSelect=True)
        parent = cmds.listRelatives(shape, parent=True, fullPath=True)
        if parent:
            cmds.setAttr(parent[0] + ".hiddenInOutliner", True)
    finally:
        cmds.undoInfo(stateWithoutFlush=True)


def _delete_display_nodes():
    nodes = cmds.ls(type=DISPLAY_TYPE, long=True) or []
    if not nodes:
        return
    cmds.undoInfo(stateWithoutFlush=False)
    try:
        for node in nodes:
            parent = cmds.listRelatives(node, parent=True, fullPath=True)
            cmds.delete(parent or node)
    finally:
        cmds.undoInfo(stateWithoutFlush=True)


# ---------------------------------------------------------------- tool

def activate():
    callbacks = dict(pressCommand=on_press, dragCommand=on_drag, releaseCommand=on_release,
                     initialize=on_init, finalize=on_finalize)
    if cmds.draggerContext(CONTEXT_NAME, exists=True):
        cmds.draggerContext(CONTEXT_NAME, edit=True, **callbacks)
    else:
        cmds.draggerContext(CONTEXT_NAME, space="screen", cursor="crossHair", undoMode="step",
                            name=CONTEXT_NAME, **callbacks)
    update_tool_icon()
    cmds.setToolTo(CONTEXT_NAME)


def update_tool_icon():
    """Brush Flow's paint icon, in the current mode's color, in the toolbox while the
    brush is the active tool."""
    from .icons import MODE_ACCENT, icon_file
    path = icon_file("paint", MODE_ACCENT.get(settings["mode"], MODE_ACCENT["comb"]))
    if path and cmds.draggerContext(CONTEXT_NAME, exists=True):
        try:
            cmds.draggerContext(CONTEXT_NAME, edit=True, image1=path)
        except RuntimeError:
            pass


def on_init(*_):
    _ensure_display_node()
    _install_key_watch()
    shape = selected_mesh()
    if shape:
        get_cache(shape)
    else:
        om.MGlobal.displayWarning("Flowmap Brush: select a mesh to paint.")
    refresh_view()


def on_finalize(*_):
    global _stroke, _resize
    _stroke = None
    _resize = None
    draw["circle"] = None
    draw["stroke"] = None
    _remove_key_watch()
    _delete_display_nodes()


def shutdown():
    on_finalize()
    try:
        if cmds.draggerContext(CONTEXT_NAME, exists=True):
            if cmds.currentCtx() == CONTEXT_NAME:
                cmds.setToolTo("selectSuperContext")
            cmds.deleteUI(CONTEXT_NAME)
    except Exception:
        pass


def on_press(*_):
    global _stroke, _resize
    _stroke = None
    _resize = None
    if cmds.draggerContext(CONTEXT_NAME, query=True, button=True) != 1:
        return
    if _keys["b"]:
        x, y = cmds.draggerContext(CONTEXT_NAME, query=True, anchorPoint=True)[:2]
        _begin_resize(x, y)
        refresh_view()
        return
    shape = selected_mesh()
    if not shape:
        om.MGlobal.displayWarning("Flowmap Brush: select a mesh to paint.")
        return
    ensure_color_set(shape)
    if settings["mode"] in SCALAR_KINDS:
        ensure_scalar_set(shape, settings["mode"])
    cache = get_cache(shape)
    modifier = cmds.draggerContext(CONTEXT_NAME, query=True, modifier=True)
    x, y = cmds.draggerContext(CONTEXT_NAME, query=True, anchorPoint=True)[:2]
    _stroke = {
        "cache": cache,
        "smooth": modifier == "shift",
        "invert": modifier == "ctrl",
        "color_set": painted_set(shape),
        "before": {},
        "screen": (x, y),
        "last_hit": None,
        "last_dab": None,
        "direction": None,
    }
    _sample(x, y)
    refresh_view()


def on_drag(*_):
    if _resize is not None:
        x, _y = cmds.draggerContext(CONTEXT_NAME, query=True, dragPoint=True)[:2]
        _update_resize(x)
        refresh_view()
        return
    if _stroke is None:
        return
    x, y = cmds.draggerContext(CONTEXT_NAME, query=True, dragPoint=True)[:2]
    px, py = _stroke["screen"]
    steps = max(1, int(math.hypot(x - px, y - py) / STEP_PIXELS))
    for i in range(1, steps + 1):
        t = i / float(steps)
        _sample(px + (x - px) * t, py + (y - py) * t)
    _stroke["screen"] = (x, y)
    refresh_view()


def on_release(*_):
    global _stroke, _resize
    if _resize is not None:
        _resize = None
        draw["circle"] = None
        om.MGlobal.displayInfo("Flowmap Brush: radius %.4g" % settings["radius"])
        refresh_view()
        return
    stroke, _stroke = _stroke, None
    draw["circle"] = None
    draw["stroke"] = None
    if stroke and stroke["before"]:
        cache = stroke["cache"]
        color_set = stroke["color_set"]
        colors = cache.colors_for(color_set)
        corners = sorted(stroke["before"])
        commit(cache, corners, [stroke["before"][c] for c in corners],
               [list(colors[c]) for c in corners], color_set)
    refresh_view()


# ---------------------------------------------------------------- B + drag resize

RESIZE_DOUBLE_PIXELS = 150.0   # off the mesh: this many pixels doubles/halves the radius
MIN_RADIUS = 1e-4

_keys = {"b": False}
_key_watch = None


def _qt():
    from . import qt
    return qt.QtCore, qt.QtWidgets


def _install_key_watch():
    """Watch the B key while the tool is active. B presses outside text fields are
    kept from Maya's own B hotkey, which would fight the resize."""
    global _key_watch
    if _key_watch is not None:
        return
    QtCore, QtWidgets = _qt()
    app = QtWidgets.QApplication.instance() if QtWidgets else None
    if app is None:
        return
    text_types = (QtWidgets.QLineEdit, QtWidgets.QTextEdit, QtWidgets.QPlainTextEdit,
                  QtWidgets.QAbstractSpinBox, QtWidgets.QComboBox)
    key_events = (QtCore.QEvent.KeyPress, QtCore.QEvent.KeyRelease, QtCore.QEvent.ShortcutOverride)
    no_modifiers = QtCore.Qt.NoModifier

    class KeyWatch(QtCore.QObject):
        def eventFilter(self, obj, event):
            kind = event.type()
            if kind == QtCore.QEvent.ApplicationDeactivate:
                _keys["b"] = False
                return False
            if kind not in key_events:
                return False
            if event.key() != QtCore.Qt.Key_B:
                return False
            if kind == QtCore.QEvent.KeyRelease:
                if not event.isAutoRepeat():
                    _keys["b"] = False
            elif isinstance(QtWidgets.QApplication.focusWidget(), text_types) or \
                    event.modifiers() != no_modifiers:
                return False
            elif kind == QtCore.QEvent.KeyPress:
                _keys["b"] = True
            else:
                event.accept()   # ShortcutOverride: keep B from triggering a hotkey
            return True

    _key_watch = KeyWatch()
    app.installEventFilter(_key_watch)


def _remove_key_watch():
    global _key_watch
    _keys["b"] = False
    if _key_watch is None:
        return
    _QtCore, QtWidgets = _qt()
    app = QtWidgets.QApplication.instance() if QtWidgets else None
    if app is not None:
        app.removeEventFilter(_key_watch)
    _key_watch = None


def _begin_resize(x, y):
    """B + LMB: dragging right grows the brush, left shrinks it. On the mesh the circle
    edge follows the cursor; off the mesh the radius scales by drag distance."""
    global _resize
    _resize = {"x": x, "radius": max(settings["radius"], MIN_RADIUS), "circle": None, "pixel": None}
    shape = selected_mesh()
    if not shape:
        return
    cache = get_cache(shape)
    source, ray = _view_ray(x, y)
    ray_dir = (ray.x, ray.y, ray.z)
    hit = cache.intersect((source.x, source.y, source.z), ray_dir)
    if hit is None:
        return
    point, face = hit
    _resize["circle"] = (point, face, ray_dir)
    # World size of one pixel at the hit depth: cast the next pixel's ray onto the
    # plane through the hit that faces the camera (works for ortho views too).
    n = frames.normalize(ray_dir)
    source2, ray2 = _view_ray(x + 1, y)
    d2 = (ray2.x, ray2.y, ray2.z)
    s2 = (source2.x, source2.y, source2.z)
    denom = frames.dot(d2, n) if n else 0.0
    if abs(denom) > 1e-9:
        q = frames.add(s2, frames.scale(d2, frames.dot(frames.sub(point, s2), n) / denom))
        pixel = frames.length(frames.sub(q, point))
        if pixel > 0.0:
            _resize["pixel"] = pixel
    _draw_resize(cache)


def _update_resize(x):
    dx = x - _resize["x"]
    if _resize["pixel"]:
        radius = _resize["radius"] + dx * _resize["pixel"]
    else:
        radius = _resize["radius"] * 2.0 ** (dx / RESIZE_DOUBLE_PIXELS)
    settings["radius"] = max(radius, MIN_RADIUS)
    if settings_changed is not None:
        try:
            settings_changed("radius")
        except Exception:
            pass
    if _cache is not None:
        _draw_resize(_cache)


def _draw_resize(cache):
    if _resize["circle"] is None:
        return
    point, face, ray_dir = _resize["circle"]
    draw["circle"] = [_circle(cache, point, face, ray_dir, settings["radius"])]


def _view_ray(x, y):
    """World-space ray (MPoint, MVector) through a viewport pixel."""
    view = omui.M3dView.active3dView()
    source = om.MPoint()
    ray = om.MVector()
    try:
        view.viewToWorld(int(round(x)), int(round(y)), source, ray)
    except TypeError:
        source, ray = view.viewToWorld(int(round(x)), int(round(y)))
    return source, ray


def _mirror_hit(cache, point, ray_dir, radius):
    """(center, face, ray_dir) for the mirror-side dab, or None when symmetry is off
    or the other side of the mesh has no surface near the mirrored point."""
    axis = SYMMETRY_AXES.get(settings.get("symmetry"))
    if axis is None:
        return None
    target = cache.mirror_point(point, axis)
    hit = cache.closest_face(target)
    if hit is None:
        return None
    surface, face = hit
    if frames.length(frames.sub(surface, target)) > radius:
        return None
    return surface, face, cache.mirror_vector(ray_dir, axis)


def _circle(cache, point, face, ray_dir, radius):
    frame = cache.face_frames[face]
    normal = frame[2] if frame else (frames.normalize(frames.scale(ray_dir, -1.0)) or (0.0, 1.0, 0.0))
    return (point, normal, radius)


def _sample(x, y):
    cache = _stroke["cache"]
    source, ray = _view_ray(x, y)
    ray_dir = (ray.x, ray.y, ray.z)
    hit = cache.intersect((source.x, source.y, source.z), ray_dir)
    if hit is None:
        return
    point, face = hit
    radius = max(settings["radius"], 1e-6)
    mirror = _mirror_hit(cache, point, ray_dir, radius)
    draw["circle"] = [_circle(cache, point, face, ray_dir, radius)]
    if mirror:
        draw["circle"].append(_circle(cache, mirror[0], mirror[1], mirror[2], radius))

    combing = settings["mode"] == "comb" and not _stroke["smooth"]
    if combing:
        last = _stroke["last_hit"]
        if last is None:
            _stroke["last_hit"] = point
            return
        delta = frames.sub(point, last)
        if frames.length(delta) < radius * DAB_SPACING:
            return
        step = frames.normalize(delta)
        previous = _stroke["direction"]
        direction = step
        if previous is not None:
            direction = frames.normalize(frames.add(previous, step)) or step
        _stroke["direction"] = direction
        _stroke["last_hit"] = point
        dabs = [(point, face, ray_dir, direction)]
        draw["stroke"] = [(point, frames.add(point, frames.scale(direction, radius)))]
        if mirror:
            axis = SYMMETRY_AXES[settings["symmetry"]]
            mirrored = frames.normalize(cache.mirror_vector(direction, axis))
            if mirrored is not None:
                dabs.append((mirror[0], mirror[1], mirror[2], mirrored))
                draw["stroke"].append((mirror[0], frames.add(mirror[0], frames.scale(mirrored, radius))))
        _dab(cache, dabs)
        return

    last = _stroke["last_dab"]
    if last is not None and frames.length(frames.sub(point, last)) < radius * DAB_SPACING:
        return
    _stroke["last_dab"] = point
    dabs = [(point, face, ray_dir, None)]
    if mirror:
        dabs.append((mirror[0], mirror[1], mirror[2], None))
    _dab(cache, dabs)


def _gather(cache, center, face, ray_dir):
    """(vertex, weight) pairs inside the brush, found by walking the surface from `face`."""
    radius = max(settings["radius"], 1e-6)
    strength = settings["strength"]
    mode = settings["falloff"]
    front_only = settings["front_only"]
    start = cache.face_verts(face)
    seen = set(start)
    queue = list(start)
    result = []
    in_radius = False
    while queue:
        v = queue.pop()
        d = frames.length(frames.sub(cache.points[v], center))
        if d > radius:
            continue
        in_radius = True
        if front_only and frames.dot(cache.vertex_normals[v], ray_dir) > 0.0:
            continue
        result.append((v, strength * frames.falloff(d / radius, mode)))
        for n in cache.neighbors[v]:
            if n not in seen:
                seen.add(n)
                queue.append(n)
    if not result and not in_radius:
        # Brush smaller than the face: paint its nearest corner vertex.
        nearest = min(start, key=lambda v: frames.length(frames.sub(cache.points[v], center)))
        result.append((nearest, strength))
    return result


def _remember(cache, corner):
    before = _stroke["before"]
    if corner not in before:
        before[corner] = list(cache.colors_for(_stroke["color_set"])[corner])


def _dab(cache, dabs):
    """Apply one dab per (center, face, ray_dir, direction) entry. Where the brush and
    its mirror overlap (near the symmetry line) each vertex is painted once, at the
    stronger weight, and combs toward the weighted mix of both directions, so fur on
    the middle line lies along it instead of taking whichever side came last."""
    best = {}
    for center, face, ray_dir, direction in dabs:
        for v, w in _gather(cache, center, face, ray_dir):
            old_w, old_dir = best.get(v, (0.0, None))
            if direction is not None:
                part = frames.scale(direction, w)
                direction_sum = part if old_dir is None else frames.add(old_dir, part)
            else:
                direction_sum = old_dir
            best[v] = (max(old_w, w), direction_sum)
    best = {v: (w, frames.normalize(d) if d is not None else None) for v, (w, d) in best.items()}
    weighted = [(v, wd[0]) for v, wd in best.items()]
    smooth = _stroke["smooth"]
    changed = []

    if settings["mode"] == "comb":
        targets = {}
        if smooth:
            for v, _w in weighted:
                total = (0.0, 0.0, 0.0)
                for u in [v] + cache.neighbors[v]:
                    for c in cache.vert_corners[u]:
                        world = cache.corner_world_dir(c)
                        if world is not None:
                            total = frames.add(total, world)
                targets[v] = frames.normalize(total)
        for v, w in weighted:
            target = targets.get(v) if smooth else best[v][1]
            if target is None or w <= 0.0:
                continue
            # Blend once per vertex in world space, so the UV islands meeting at a
            # seam vertex all end up with the same surface direction.
            old = (0.0, 0.0, 0.0)
            for group in cache.vert_groups[v]:
                frame = cache.group_frames[group]
                uv = cache.group_uv(group)
                if frame is not None and uv is not None:
                    world = frames.uv_to_world(uv, frame)
                    if world is not None:
                        old = frames.add(old, world)
            new_world = frames.blend(frames.normalize(old), target, w)
            for group in cache.vert_groups[v]:
                frame = cache.group_frames[group]
                if frame is None:
                    continue
                new = frames.world_to_uv(new_world, frame)
                if new is None:
                    continue
                # Every corner in the group gets the same color (no edge steps).
                r, g = frames.encode(new, cache.flip)
                for c in cache.group_corners[group]:
                    _remember(cache, c)
                    color = cache.colors[c]
                    color[0], color[1] = r, g
                    changed.append(c)
    elif settings["mode"] in SCALAR_KINDS:
        # Grey: r = g = b = value, so Show Vertex Color reads it directly.
        kind = settings["mode"]
        changed = _paint_scalar(cache, cache.colors_for(_stroke["color_set"]), (0, 1, 2), weighted, smooth,
                                settings[kind + "_op"], settings[kind + "_value"], settings[kind + "_flow"])
    else:
        changed = _paint_scalar(cache, cache.colors, (2,), weighted, smooth,
                                settings["length_op"], settings["length_value"], settings["length_flow"])

    if changed:
        cache.write_corners(changed, _stroke["color_set"])
        if _stroke["color_set"] == cache.flow_set:
            update_arrows(set(cache.corner_face[c] for c in changed))


def _paint_scalar(cache, colors, channels, weighted, smooth, op, value, flow):
    """Length/Density/Packing painting: move channels[0] of each UV group toward a value
    (Replace), up/down by `flow` (Add/Subtract, Ctrl flips) or toward the neighbor
    average (Shift smooth), then write the result to every channel in `channels`."""
    ch = channels[0]
    changed = []
    averages = {}
    if smooth:
        for v, _w in weighted:
            values = [colors[c][ch] for u in [v] + cache.neighbors[v] for c in cache.vert_corners[u]]
            averages[v] = sum(values) / len(values) if values else None
    for v, w in weighted:
        if w <= 0.0:
            continue
        for group in cache.vert_groups[v]:
            corners = cache.group_corners[group]
            b = sum(colors[c][ch] for c in corners) / len(corners)
            if smooth:
                target = averages.get(v)
                if target is None:
                    continue
                b = b + (target - b) * w
            elif op == "replace":
                b = b + (value - b) * w
            else:
                sign = -1.0 if op == "subtract" else 1.0
                if _stroke["invert"]:
                    sign = -sign
                b = b + sign * flow * w
            b = frames.clamp01(b)
            for c in corners:
                _remember(cache, c)
                for k in channels:
                    colors[c][k] = b
                changed.append(c)
    return changed
