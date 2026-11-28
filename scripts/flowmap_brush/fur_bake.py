"""Bake Fur Noise window: renders a furFlowShell node's noise layers to a tileable PNG.

The image is the fur "height" pattern over UV 0..1 (white = full-length strand, black
= no fur), exactly what the shader computes, via fur_noise.py.

With "Bake painted density / packing" on, the furDensity and furPacking colors painted
on a mesh are drawn into UV space (uv_raster.py) and thin or pack the strands like the
shader's Use Density Map / Use Packing Map do. That image belongs to that mesh's UV
layout and no longer tiles.
"""

import os
import time

import maya.cmds as cmds
import maya.api.OpenMaya as om

from . import fur_noise, qt, uv_raster
from .mesh_cache import SCALAR_KINDS, UNSET, all_color_sets, chosen_set, dag_path

WINDOW = "flowmapFurBakeWindow"   # the maya.cmds window of earlier versions
SHADER_FILE = "furFlowShell.ogsfx"
OPTION_PREFIX = "flowmapFurBake_"
SIZES = ["256", "512", "1024", "2048", "4096"]



def fur_shaders():
    """GLSLShader nodes that use furFlowShell.ogsfx."""
    result = []
    for node in cmds.ls(type="GLSLShader") or []:
        path = cmds.getAttr(node + ".shader") or ""
        if os.path.basename(path.replace("\\", "/")).lower() == SHADER_FILE.lower():
            result.append(node)
    return result


def read_params(node):
    """Noise parameters from the node's attributes (defaults for any that are missing)."""
    params = fur_noise.default_params()
    for key, default in list(params.items()):
        attr = node + "." + key
        if not cmds.objExists(attr):
            continue
        value = cmds.getAttr(attr)
        if isinstance(default, bool):
            params[key] = bool(value)
        elif isinstance(default, int):
            params[key] = int(value)
        else:
            params[key] = float(value)
    return params


def painted_sets(shape):
    """[(kind, color set)] of the density / packing sets `shape` has."""
    existing = all_color_sets(shape)
    if not existing:
        return []
    named = [(kind, chosen_set(shape, kind)) for kind in SCALAR_KINDS]
    return [(kind, name) for kind, name in named if name in existing]


def density_meshes(node=None):
    """Mesh shapes with a density or packing set; ones that use `node` come first."""
    meshes = [m for m in cmds.ls(type="mesh", long=True, noIntermediate=True) or [] if painted_sets(m)]
    assigned = set()
    if node:
        for sg in cmds.listConnections(node + ".outColor", type="shadingEngine") or []:
            for member in cmds.sets(sg, query=True) or []:
                for shape in cmds.ls(member, long=True, objectsOnly=True) or []:
                    if cmds.nodeType(shape) != "mesh":
                        shape = (cmds.listRelatives(shape, shapes=True, fullPath=True, noIntermediate=True)
                                 or [shape])[0]
                    assigned.add(shape)
    return sorted(meshes, key=lambda m: (m not in assigned, m))


def scalar_triangles(shape, sets):
    """UV triangles of `shape` (fan-triangulated faces) for uv_raster.rasterize, with one
    channel of grey values per (kind, color set) in `sets`."""
    fn = om.MFnMesh(dag_path(shape))
    uv_set = fn.currentUVSetName()
    if not uv_set:
        return []
    us, vs = fn.getUVs(uv_set)
    uv_counts, uv_ids = fn.getAssignedUVs(uv_set)
    counts, _verts = fn.getVertices()
    # Hold the arrays: indexing a temporary MColorArray reads freed memory.
    color_arrays = [fn.getFaceVertexColors(name, om.MColor(UNSET[kind])) for kind, name in sets]
    triangles = []
    corner = 0
    uv_pos = 0
    for face, n in enumerate(counts):
        if uv_counts[face] == n and n >= 3:
            ids = uv_ids[uv_pos:uv_pos + n]
            uvs = [(us[i], vs[i]) for i in ids]
            values = [[colors[corner + k].r for k in range(n)] for colors in color_arrays]
            for k in range(1, n - 1):
                triangles.append((uvs[0], uvs[k], uvs[k + 1],
                                  [(v[0], v[k], v[k + 1]) for v in values]))
        uv_pos += uv_counts[face]
        corner += n
    return triangles


def bake_node(node, path, size, bits=8, density_mesh=None):
    """Bake `node`'s pattern to `path`, thinned / packed by `density_mesh`'s painted
    density and packing sets if given.
    Returns the seconds taken, or None if cancelled."""
    params = read_params(node)
    start = time.time()
    cmds.progressWindow(title="Bake Fur Noise", status="Baking %dx%d..." % (size, size),
                        progress=0, maxValue=100, isInterruptable=True)
    last = [-1]

    def progress(fraction):
        step = int(fraction * 100)
        if step != last[0]:
            last[0] = step
            cmds.progressWindow(edit=True, progress=step)
            if cmds.progressWindow(query=True, isCancelled=True):
                return False
        return True

    try:
        maps = {}
        sets = painted_sets(density_mesh) if density_mesh else []
        if sets:
            kinds = [kind for kind, _name in sets]
            mesh_name = density_mesh.split("|")[-1]
            cmds.progressWindow(edit=True, status="Drawing %s from %s..." % (" and ".join(kinds), mesh_name))
            result = uv_raster.rasterize(scalar_triangles(density_mesh, sets), size, progress,
                                         empties=[UNSET[kind][0] for kind in kinds])
            if result is None:
                return None
            images, overlapped = result
            maps = dict(zip(kinds, images))
            if overlapped > size * size * 0.01:
                cmds.warning("Flowmap Brush: %s has overlapping UVs; where they overlap the last "
                             "face drawn sets the %s." % (mesh_name, " and ".join(kinds)))
        cmds.progressWindow(edit=True, status="Baking %dx%d..." % (size, size))
        last[0] = -1
        rows = fur_noise.bake(params, size, progress, maps.get("density"), maps.get("packing"))
    finally:
        cmds.progressWindow(endProgress=True)
    if rows is None:
        return None
    folder = os.path.dirname(path)
    if folder and not os.path.isdir(folder):
        os.makedirs(folder)
    fur_noise.write_png(path, rows, bits)
    return time.time() - start


# ------------------------------------------------------------------ window

NO_SHADER = "(no furFlowShell shader in the scene)"
NO_PAINTED = "(no mesh with furDensity / furPacking)"
_window = None


def _default_path(node):
    workspace = cmds.workspace(query=True, rootDirectory=True) or os.path.expanduser("~")
    images = cmds.workspace(fileRuleEntry="images") or "images"
    return os.path.join(workspace, images, "%s_noise.png" % node).replace("\\", "/")


def _saved(name, default):
    var = OPTION_PREFIX + name
    return cmds.optionVar(query=var) if cmds.optionVar(exists=var) else default


def _bake_from_window(window):
    node = window.shader.currentText()
    if not node or node == NO_SHADER:
        cmds.warning("Flowmap Brush: no furFlowShell shader in the scene.")
        return
    path = window.path.text().strip()
    if not path:
        cmds.warning("Flowmap Brush: choose a file to save to.")
        return
    if not path.lower().endswith(".png"):
        path += ".png"
    size = int(window.size.currentText())
    bits = 16 if window.bits16.isChecked() else 8
    cmds.optionVar(stringValue=(OPTION_PREFIX + "size", str(size)))
    cmds.optionVar(intValue=(OPTION_PREFIX + "bits16", int(bits == 16)))
    density_mesh = None
    if window.painted.isChecked():
        if not window.mesh_paths:
            cmds.warning("Flowmap Brush: no mesh has a furDensity or furPacking color set "
                         "(paint in Density or Packing mode first).")
            return
        density_mesh = window.mesh_paths[window.mesh.currentIndex()]
    cmds.optionVar(intValue=(OPTION_PREFIX + "density", int(density_mesh is not None)))
    seconds = bake_node(node, path, size, bits, density_mesh)
    if seconds is None:
        cmds.warning("Flowmap Brush: bake cancelled.")
    else:
        print("Flowmap Brush: baked %s (%dx%d, %d-bit) in %.1fs" % (path, size, size, bits, seconds))
        cmds.inViewMessage(amg="Baked <hl>%s</hl>" % os.path.basename(path), pos="topCenter", fade=True)


if qt.AVAILABLE:
    from . import theme
    from .icons import BAKE_ACCENT, PALETTE as P
    QtCore, QtWidgets = qt.QtCore, qt.QtWidgets

    class BakeWindow(QtWidgets.QWidget):

        def __init__(self, parent=None):
            super(BakeWindow, self).__init__(parent)
            self.setWindowFlags(QtCore.Qt.Window)
            self.setObjectName("brushFlowBakeWindow")
            self.setWindowTitle("Bake Fur Noise")
            self.setWindowIcon(theme.icon("bake", BAKE_ACCENT, 32))
            self.setAttribute(QtCore.Qt.WA_DeleteOnClose)
            self.setStyleSheet(theme.stylesheet(BAKE_ACCENT))
            self.mesh_paths = []
            layout = QtWidgets.QVBoxLayout(self)
            layout.setContentsMargins(14, 14, 14, 14)
            layout.setSpacing(12)

            header = QtWidgets.QHBoxLayout()
            header.setSpacing(8)
            mark = QtWidgets.QLabel()
            mark.setPixmap(theme.pixmap("bake", BAKE_ACCENT, 26))
            header.addWidget(mark)
            header.addWidget(theme.label("Bake Fur Noise", "title"))
            header.addStretch(1)
            layout.addLayout(header)
            layout.addWidget(theme.label(
                "Saves the fur shader's noise as a grayscale PNG over UV 0..1 that tiles: "
                "white is full-length fur, black is none.", "hint", wrap=True))

            card = theme.Card("Image", "bake")
            nodes = fur_shaders()
            self.shader = QtWidgets.QComboBox()
            self.shader.addItems(nodes or [NO_SHADER])
            self.shader.setEnabled(bool(nodes))
            self.shader.setToolTip("The furFlowShell shader whose noise layers are baked.")
            self.shader.currentIndexChanged.connect(
                lambda index: self._shader_changed(self.shader.itemText(index)))
            card.body.addLayout(self._row("Shader", self.shader))

            self.path = QtWidgets.QLineEdit(_default_path(nodes[0]) if nodes else "")
            self.path.setToolTip("Where the PNG is saved.")
            browse = theme.button("", "folder", P["text"], tooltip="Choose where to save the PNG.")
            browse.clicked.connect(self._browse)
            path_row = QtWidgets.QHBoxLayout()
            path_row.setSpacing(6)
            path_row.addWidget(self.path, 1)
            path_row.addWidget(browse)
            card.body.addLayout(self._row("Save to", path_row))

            self.size = QtWidgets.QComboBox()
            self.size.addItems(SIZES)
            saved = str(_saved("size", "1024"))
            self.size.setCurrentIndex(SIZES.index(saved) if saved in SIZES else SIZES.index("1024"))
            self.size.setToolTip("Width and height in pixels. 2048 takes about 25 seconds.")
            self.bits16 = theme.checkbox("16-bit", _saved("bits16", 0),
                                         tooltip="16 bits per pixel: smoother gradients, bigger file.")
            size_row = QtWidgets.QHBoxLayout()
            size_row.setSpacing(12)
            size_row.addWidget(self.size, 1)
            size_row.addWidget(self.bits16)
            card.body.addLayout(self._row("Size", size_row))
            layout.addWidget(card)

            painted = theme.Card("Painted fur", "density")
            self.painted = theme.checkbox("Use painted density / packing", _saved("density", 0), tooltip=(
                "Thin or pack the strands with the density and packing painted on a mesh, "
                "like the shader's Use Density Map / Use Packing Map do."))
            self.painted.toggled.connect(self._painted_toggled)
            painted.body.addWidget(self.painted)
            self.mesh = QtWidgets.QComboBox()
            self.mesh.setToolTip("The mesh whose painted colors are used.")
            painted.body.addLayout(self._row("Mesh", self.mesh))
            self.painted_note = theme.label("The image then fits that mesh's UVs only and no longer tiles.",
                                            "hint", wrap=True)
            painted.body.addWidget(self.painted_note)
            layout.addWidget(painted)

            bake = theme.button("Bake", "bake", P["on_accent"], "primary", size=20,
                                tooltip="Render the PNG now. Esc cancels.")
            bake.clicked.connect(lambda *_: _bake_from_window(self))
            layout.addWidget(bake)
            layout.addStretch(1)
            self._fill_meshes(nodes[0] if nodes else None)

        @staticmethod
        def _row(text, field):
            row = QtWidgets.QHBoxLayout()
            row.setSpacing(10)
            row.addWidget(theme.row_label(text))
            if isinstance(field, QtWidgets.QLayout):
                row.addLayout(field, 1)
            else:
                row.addWidget(field, 1)
            return row

        def _browse(self):
            current = self.path.text()
            picked = cmds.fileDialog2(fileFilter="PNG (*.png)", fileMode=0, caption="Save fur noise as",
                                      startingDirectory=os.path.dirname(current) if current else None)
            if picked:
                path = picked[0]
                if not path.lower().endswith(".png"):
                    path += ".png"
                self.path.setText(path)

        def _shader_changed(self, node):
            if node and node != NO_SHADER:
                self.path.setText(_default_path(node))
                self._fill_meshes(node)

        def _fill_meshes(self, node):
            self.mesh_paths = density_meshes(node if node and node != NO_SHADER else None)
            self.mesh.clear()
            self.mesh.addItems([m.split("|")[-1] if m.startswith("|") else m for m in self.mesh_paths]
                               or [NO_PAINTED])
            self._painted_toggled(self.painted.isChecked())

        def _painted_toggled(self, on):
            self.mesh.setEnabled(bool(on) and bool(self.mesh_paths))
            self.painted_note.setEnabled(bool(on))

        def closeEvent(self, event):
            global _window
            if _window is self:
                _window = None
            super(BakeWindow, self).closeEvent(event)


def is_open():
    return qt.alive(_window) and _window.isVisible()


def close():
    global _window
    if qt.alive(_window):
        _window.close()
    _window = None


def show():
    global _window
    if not qt.AVAILABLE:
        cmds.warning("Flowmap Brush: the bake window needs PySide (Maya's Qt), which isn't available.")
        return None
    if cmds.window(WINDOW, exists=True):
        cmds.deleteUI(WINDOW)
    close()
    _window = BakeWindow(qt.maya_main_window())
    _window.resize(440, _window.sizeHint().height())
    _window.show()
    _window.raise_()
    _window.activateWindow()
    return _window
