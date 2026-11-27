"""Bake Fur Noise window: renders a furFlowShell node's noise layers to a tileable PNG.

The image is the fur "height" pattern over UV 0..1 (white = full-length strand, black
= no fur), exactly what the shader computes, via fur_noise.py.
"""

import os
import time

import maya.cmds as cmds

from . import fur_noise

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


def bake_node(node, path, size, bits=8):
    """Bake `node`'s pattern to `path`. Returns the seconds taken, or None if cancelled."""
    params = read_params(node)
    start = time.time()
    cmds.progressWindow(title="Bake Fur Noise", status="Baking %dx%d..." % (size, size),
                        progress=0, maxValue=100, isInterruptable=True)
    last = [0]

    def progress(fraction):
        step = int(fraction * 100)
        if step != last[0]:
            last[0] = step
            cmds.progressWindow(edit=True, progress=step)
            if cmds.progressWindow(query=True, isCancelled=True):
                return False
        return True

    try:
        rows = fur_noise.bake(params, size, progress)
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
    seconds = bake_node(node, path, size, bits)
    if seconds is None:
        cmds.warning("Flowmap Brush: bake cancelled.")
    else:
        print("Flowmap Brush: baked %s (%dx%d, %d-bit) in %.1fs" % (path, size, size, bits, seconds))
        cmds.inViewMessage(amg="Baked <hl>%s</hl>" % os.path.basename(path), pos="topCenter", fade=True)


def show():
    if cmds.window(WINDOW, exists=True):
        cmds.deleteUI(WINDOW)
    nodes = fur_shaders()
    cmds.window(WINDOW, title="Bake Fur Noise", widthHeight=(420, 170))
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
    cmds.button(label="Bake", height=30, command=_bake)
    cmds.showWindow(WINDOW)
