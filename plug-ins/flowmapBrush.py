"""Flowmap Brush plugin for Maya 2022/2023 (Python API 2.0).

Registers:
  * flowmapBrushDisplay - a helper locator whose Viewport 2.0 draw override shows the
    brush circle, the stroke direction and the direction arrows while the tool is active.
  * flowmapBrushStroke  - the undoable command that records each stroke's colors.
  * a "Flowmap" main-menu entry that opens the tool window.
"""

import os
import sys

import maya.api.OpenMaya as om
import maya.api.OpenMayaRender as omr
import maya.api.OpenMayaUI as omui
import maya.cmds as cmds
import maya.mel as mel

def _add_scripts_path():
    """Fallback for loading the plugin without the module file.

    Maya executes plugin files without defining __file__, so find this file's folder
    via the plugin search path instead.
    """
    try:
        import flowmap_brush  # noqa: F401  (already on PYTHONPATH via the module)
        return
    except ImportError:
        pass
    for folder in os.environ.get("MAYA_PLUG_IN_PATH", "").split(os.pathsep):
        if os.path.isfile(os.path.join(folder, "flowmapBrush.py")):
            scripts = os.path.join(os.path.dirname(os.path.normpath(folder)), "scripts")
            if os.path.isdir(scripts) and scripts not in sys.path:
                sys.path.append(scripts)
            return


_add_scripts_path()

from flowmap_brush import brush  # noqa: E402

MENU_NAME = "flowmapBrushMenu"


def maya_useNewAPI():
    pass


# ------------------------------------------------------------------ display node

class FlowmapBrushDisplay(omui.MPxLocatorNode):
    type_name = brush.DISPLAY_TYPE
    type_id = om.MTypeId(0x0007F3A1)
    classification = "drawdb/geometry/flowmapBrushDisplay"
    registrant = "FlowmapBrushDisplayOverride"

    def __init__(self):
        omui.MPxLocatorNode.__init__(self)

    @staticmethod
    def creator():
        return FlowmapBrushDisplay()

    @staticmethod
    def initialize():
        pass

    def isBounded(self):
        return False


class _DrawData(om.MUserData):
    def __init__(self):
        try:
            om.MUserData.__init__(self, False)
        except TypeError:
            om.MUserData.__init__(self)


def _no_draw(context, data):
    return


class FlowmapBrushDrawOverride(omr.MPxDrawOverride):
    def __init__(self, obj):
        omr.MPxDrawOverride.__init__(self, obj, _no_draw, True)

    @staticmethod
    def creator(obj):
        return FlowmapBrushDrawOverride(obj)

    def supportedDrawAPIs(self):
        return omr.MRenderer.kAllDevices

    def isBounded(self, objPath, cameraPath):
        return False

    def boundingBox(self, objPath, cameraPath):
        return om.MBoundingBox()

    def hasUIDrawables(self):
        return True

    def prepareForDraw(self, objPath, cameraPath, frameContext, oldData):
        return oldData if isinstance(oldData, _DrawData) else _DrawData()

    def addUIDrawables(self, objPath, drawManager, frameContext, data):
        state = brush.draw
        drawManager.beginDrawable()
        drawManager.setDepthPriority(omr.MRenderItem.sActivePointDepthPriority)

        arrows = state.get("arrows")
        if arrows:
            points = om.MPointArray()
            for segments in arrows.values():
                for p in segments:
                    points.append(om.MPoint(p[0], p[1], p[2]))
            drawManager.setColor(om.MColor((0.25, 0.85, 1.0, 1.0)))
            drawManager.setLineWidth(1.0)
            drawManager.mesh(omr.MUIDrawManager.kLines, points)

        drawManager.setLineWidth(2.0)
        drawManager.setColor(om.MColor((1.0, 0.85, 0.2, 1.0)))
        for center, normal, radius in state.get("circle") or []:
            drawManager.circle(om.MPoint(center[0], center[1], center[2]),
                               om.MVector(normal[0], normal[1], normal[2]), radius, False)

        drawManager.setColor(om.MColor((1.0, 0.45, 0.1, 1.0)))
        for a, b in state.get("stroke") or []:
            drawManager.line(om.MPoint(a[0], a[1], a[2]), om.MPoint(b[0], b[1], b[2]))

        drawManager.endDrawable()


# ------------------------------------------------------------------ undo command

class FlowmapBrushStroke(om.MPxCommand):
    name = brush.STROKE_CMD

    def __init__(self):
        om.MPxCommand.__init__(self)
        self.data = None

    @staticmethod
    def creator():
        return FlowmapBrushStroke()

    def doIt(self, args):
        self.data = brush.take_pending()
        if not self.data:
            om.MGlobal.displayWarning("flowmapBrushStroke: nothing to record (it is run by the brush).")
            return
        self.redoIt()

    def redoIt(self):
        brush.apply_record(self.data, "after")

    def undoIt(self):
        brush.apply_record(self.data, "before")

    def isUndoable(self):
        return self.data is not None


# ------------------------------------------------------------------ menu

def _add_menu():
    if cmds.about(batch=True):
        return
    _remove_menu()
    main = mel.eval("$flowmapTmp = $gMainWindow")
    from flowmap_brush.icons import BAKE_ACCENT, BRAND, PALETTE, icon_file
    cmds.menu(MENU_NAME, label="Flowmap", parent=main, tearOff=True)
    cmds.menuItem(label="Flowmap Brush...", parent=MENU_NAME, image=icon_file("logo", BRAND),
                  annotation="Comb fur direction and paint fur length, density and packing as vertex colors",
                  command="from flowmap_brush import ui; ui.show()", sourceType="python")
    cmds.menuItem(label="Bake Fur Noise...", parent=MENU_NAME, image=icon_file("bake", BAKE_ACCENT),
                  annotation="Bake a furFlowShell shader's noise layers to a tileable PNG",
                  command="from flowmap_brush import fur_bake; fur_bake.show()", sourceType="python")
    cmds.menuItem(divider=True, parent=MENU_NAME)
    cmds.menuItem(label="Check for Updates...", parent=MENU_NAME, image=icon_file("update", PALETTE["text"]),
                  annotation="Get the latest Brush Flow from GitHub and reload it",
                  command="from flowmap_brush import updater; updater.check()", sourceType="python")


def _remove_menu():
    if cmds.menu(MENU_NAME, exists=True):
        cmds.deleteUI(MENU_NAME)


# ------------------------------------------------------------------ registration

def initializePlugin(obj):
    plugin = om.MFnPlugin(obj, "Ephaistophedes", "1.0.0", "Any")
    plugin.registerNode(FlowmapBrushDisplay.type_name, FlowmapBrushDisplay.type_id,
                        FlowmapBrushDisplay.creator, FlowmapBrushDisplay.initialize,
                        om.MPxNode.kLocatorNode, FlowmapBrushDisplay.classification)
    omr.MDrawRegistry.registerDrawOverrideCreator(FlowmapBrushDisplay.classification,
                                                  FlowmapBrushDisplay.registrant,
                                                  FlowmapBrushDrawOverride.creator)
    plugin.registerCommand(FlowmapBrushStroke.name, FlowmapBrushStroke.creator)
    _add_menu()


def uninitializePlugin(obj):
    plugin = om.MFnPlugin(obj)
    _remove_menu()
    brush.shutdown()
    plugin.deregisterCommand(FlowmapBrushStroke.name)
    omr.MDrawRegistry.deregisterDrawOverrideCreator(FlowmapBrushDisplay.classification,
                                                    FlowmapBrushDisplay.registrant)
    plugin.deregisterNode(FlowmapBrushDisplay.type_id)
