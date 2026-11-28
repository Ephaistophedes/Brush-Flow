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

from . import fur_noise, uv_raster
from .mesh_cache import SCALAR_KINDS, UNSET, all_color_sets, chosen_set, dag_path

WINDOW = "flowmapFurBakeWindow"
SHADER_FILE = "furFlowShell.ogsfx"
OPTION_PREFIX = "flowmapFurBake_"
SIZES = ["256", "512", "1024", "2048", "4096"]

_controls = {}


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


def _default_path(node):
    workspace = cmds.workspace(query=True, rootDirectory=True) or os.path.expanduser("~")
    images = cmds.workspace(fileRuleEntry="images") or "images"
    return os.path.join(workspace, images, "%s_noise.png" % node).replace("\\", "/")


def _browse(*_):
    current = cmds.textField(_controls["path"], query=True, text=True)
    picked = cmds.fileDialog2(fileFilter="PNG (*.png)", fileMode=0, caption="Save fur noise as",
                              startingDirectory=os.path.dirname(current) if current else None)
    if picked:
        path = picked[0]
        if not path.lower().endswith(".png"):
            path += ".png"
        cmds.textField(_controls["path"], edit=True, text=path)


def _node_changed(node):
    if node and node != "(none)":
        cmds.textField(_controls["path"], edit=True, text=_default_path(node))
        _fill_meshes(node)


def _fill_meshes(node):
    menu = _controls["mesh"]
    for item in cmds.optionMenu(menu, query=True, itemListLong=True) or []:
        cmds.deleteUI(item)
    meshes = density_meshes(node if node and node != "(none)" else None)
    _controls["mesh_paths"] = meshes
    for m in meshes or ["(no mesh with furDensity / furPacking)"]:
        cmds.menuItem(label=m.split("|")[-1] if m.startswith("|") else m, parent=menu)
    _density_toggled()


def _density_toggled(*_):
    on = cmds.checkBox(_controls["density"], query=True, value=True)
    cmds.optionMenu(_controls["mesh"], edit=True, enable=on and bool(_controls.get("mesh_paths")))


def _bake(*_):
    node = cmds.optionMenu(_controls["node"], query=True, value=True)
    if not node or node == "(none)":
        cmds.warning("Flowmap Brush: no furFlowShell shader in the scene.")
        return
    path = cmds.textField(_controls["path"], query=True, text=True).strip()
    if not path:
        cmds.warning("Flowmap Brush: choose a file to save to.")
        return
    if not path.lower().endswith(".png"):
        path += ".png"
    size = int(cmds.optionMenu(_controls["size"], query=True, value=True))
    bits = 16 if cmds.checkBox(_controls["bits16"], query=True, value=True) else 8
    cmds.optionVar(stringValue=(OPTION_PREFIX + "size", str(size)))
    cmds.optionVar(intValue=(OPTION_PREFIX + "bits16", int(bits == 16)))
    density_mesh = None
    if cmds.checkBox(_controls["density"], query=True, value=True):
        meshes = _controls.get("mesh_paths") or []
        if not meshes:
            cmds.warning("Flowmap Brush: no mesh has a furDensity or furPacking color set "
                         "(paint in Density or Packing mode first).")
            return
        density_mesh = meshes[cmds.optionMenu(_controls["mesh"], query=True, select=True) - 1]
    cmds.optionVar(intValue=(OPTION_PREFIX + "density", int(density_mesh is not None)))
    seconds = bake_node(node, path, size, bits, density_mesh)
    if seconds is None:
        cmds.warning("Flowmap Brush: bake cancelled.")
    else:
        print("Flowmap Brush: baked %s (%dx%d, %d-bit) in %.1fs" % (path, size, size, bits, seconds))
        cmds.inViewMessage(amg="Baked <hl>%s</hl>" % os.path.basename(path), pos="topCenter", fade=True)


def show():
    if cmds.window(WINDOW, exists=True):
        cmds.deleteUI(WINDOW)
    nodes = fur_shaders()
    cmds.window(WINDOW, title="Bake Fur Noise", widthHeight=(420, 240))
    cmds.columnLayout(adjustableColumn=True, rowSpacing=6, columnAttach=("both", 8))
    cmds.text(label="Bakes the shader's noise layers to a tileable grayscale PNG over UV 0..1.",
              align="left")
    _controls["node"] = cmds.optionMenu(label="Shader", changeCommand=_node_changed)
    for node in nodes or ["(none)"]:
        cmds.menuItem(label=node)
    cmds.rowLayout(numberOfColumns=2, adjustableColumn=1)
    _controls["path"] = cmds.textField(text=_default_path(nodes[0]) if nodes else "")
    cmds.button(label="...", width=30, command=_browse)
    cmds.setParent("..")
    cmds.rowLayout(numberOfColumns=2, adjustableColumn=2)
    _controls["size"] = cmds.optionMenu(label="Size")
    for s in SIZES:
        cmds.menuItem(label=s)
    saved = cmds.optionVar(query=OPTION_PREFIX + "size") if cmds.optionVar(exists=OPTION_PREFIX + "size") else "1024"
    cmds.optionMenu(_controls["size"], edit=True, value=saved if saved in SIZES else "1024")
    _controls["bits16"] = cmds.checkBox(label="16-bit",
                                        value=bool(cmds.optionVar(query=OPTION_PREFIX + "bits16"))
                                        if cmds.optionVar(exists=OPTION_PREFIX + "bits16") else False)
    cmds.setParent("..")
    saved_density = bool(cmds.optionVar(query=OPTION_PREFIX + "density")) \
        if cmds.optionVar(exists=OPTION_PREFIX + "density") else False
    _controls["density"] = cmds.checkBox(
        label="Bake painted density / packing from a mesh", value=saved_density,
        changeCommand=_density_toggled)
    _controls["mesh"] = cmds.optionMenu(label="Mesh")
    cmds.text(label="Then the image fits that mesh's UVs only and no longer tiles.",
              align="left", font="smallPlainLabelFont")
    _fill_meshes(nodes[0] if nodes else None)
    cmds.button(label="Bake", height=30, command=_bake)
    cmds.showWindow(WINDOW)
