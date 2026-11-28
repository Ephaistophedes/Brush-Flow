"""Brush window > Assign Fur Material: put the furFlowShell GLSL shader on the selected mesh.

Does in one click what README section 3 walks through by hand: makes a GLSLShader node that
loads shaders/furFlowShell.ogsfx, assigns it, points its Color0 stream at the mesh's
flow color set (and Color1 / Color2 at its density / packing sets when it has them) and switches the
viewport to textured view so the fur draws. apply_sets() re-points those Surface Data
streams when a different set is picked in the brush window.

GLSLShader only adds the "<stream>_Source" attributes after the effect has drawn
once, so the stream hook-up waits for the viewport and retries on idle.
"""

import os

import maya.cmds as cmds
import maya.api.OpenMaya as om

from . import brush
from .fur_bake import SHADER_FILE, fur_shaders
from .mesh_cache import chosen_set

RETRIES = 30
# Set kind -> (GLSLShader stream attribute, bool attribute that turns that map on).
STREAMS = (("flow", "Color0_Source", None), ("density", "Color1_Source", "UseDensityMap"),
           ("packing", "Color2_Source", "UsePackingMap"))


def _streams(shape):
    """(stream attribute, color set, map toggle) for `shape`'s picked sets."""
    return [(attr, chosen_set(shape, kind), toggle) for kind, attr, toggle in STREAMS]


def shader_path():
    """shaders/furFlowShell.ogsfx next to scripts/ in the install folder."""
    package = os.path.dirname(os.path.abspath(__file__))
    root = os.path.dirname(os.path.dirname(package))
    return os.path.join(root, "shaders", SHADER_FILE).replace("\\", "/")


def _assigned_fur_shader(shape):
    """The furFlowShell GLSLShader already on this mesh, if any."""
    fur = set(fur_shaders())
    for engine in cmds.listConnections(shape, type="shadingEngine") or []:
        for node in cmds.listConnections(engine + ".surfaceShader") or []:
            if node in fur:
                return node
    return None


def _textured_view():
    """What pressing 6 does, in every model panel: GLSL shaders draw grey without it."""
    for panel in cmds.getPanel(type="modelPanel") or []:
        cmds.modelEditor(panel, edit=True, displayAppearance="smoothShaded", displayTextures=True)


def _hook_streams(node, shape, tries=RETRIES):
    if not cmds.objExists(node) or not cmds.objExists(shape):
        return
    streams = _streams(shape)
    if not cmds.attributeQuery(streams[0][0], node=node, exists=True):
        if tries > 0:
            cmds.refresh(force=True)
            cmds.evalDeferred(lambda: _hook_streams(node, shape, tries - 1), lowestPriority=True)
        else:
            om.MGlobal.displayWarning(
                "Flowmap Brush: %s has no Color0 slot yet. Press 6 in the viewport, then click "
                "Assign Fur Material again (or set Surface Data > Color0 to %s by hand)."
                % (node, streams[0][1]))
        return
    hooked = []
    for attr, color_set, toggle in streams:
        if brush.has_color_set(shape, color_set) and cmds.attributeQuery(attr, node=node, exists=True):
            cmds.setAttr(node + "." + attr, "color:" + color_set, type="string")
            hooked.append(color_set)
            # Turn a map on only once its set is hooked up: an unhooked density
            # stream reads as 0, which would erase all fur.
            if toggle and cmds.attributeQuery(toggle, node=node, exists=True):
                cmds.setAttr(node + "." + toggle, True)
    cmds.refresh(force=True)
    om.MGlobal.displayInfo("Flowmap Brush: %s is on %s, reading %s."
                           % (node, shape.split("|")[-1], " and ".join(hooked)))


def assign(shape):
    """Give `shape` the fur material (or re-hook the one it has) and return the shader node."""
    path = shader_path()
    if not os.path.isfile(path):
        cmds.warning("Flowmap Brush: can't find %s." % path)
        return None
    if not cmds.pluginInfo("glslShader", query=True, loaded=True):
        cmds.loadPlugin("glslShader", quiet=True)

    brush.ensure_color_set(shape)
    node = _assigned_fur_shader(shape)
    if node is None:
        selection = cmds.ls(selection=True, long=True) or []
        node = cmds.shadingNode("GLSLShader", asShader=True, name="furFlowShell1")
        engine = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=node + "SG")
        cmds.connectAttr(node + ".outColor", engine + ".surfaceShader", force=True)
        cmds.setAttr(node + ".shader", path, type="string")
        transform = cmds.listRelatives(shape, parent=True, fullPath=True)[0]
        cmds.sets(transform, edit=True, forceElement=engine)
        # shadingNode selects the new shader; keep the mesh selected for the brush window.
        cmds.select(selection or transform, replace=True)
    _textured_view()
    _hook_streams(node, shape)
    return node


def apply_sets(shape):
    """Point the fur shader already on `shape` (if any) at its picked color sets."""
    node = _assigned_fur_shader(shape)
    if node is not None:
        _hook_streams(node, shape)
    return node
