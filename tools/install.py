"""Brush Flow installer, run by install.mel when it is dropped into Maya.

Writes Documents/maya/modules/flowmapBrush.mod pointing at this folder, makes the
plugin loadable in the current session, loads it and turns on Auto load.
"""

import os
import sys

import maya.cmds as cmds

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))).replace("\\", "/")
PLUGIN = "flowmapBrush"


def install():
    modules = os.path.join(cmds.internalVar(userAppDir=True), "modules")
    if not os.path.isdir(modules):
        os.makedirs(modules)
    mod_path = os.path.join(modules, PLUGIN + ".mod")
    with open(mod_path, "w") as handle:
        handle.write("+ FlowmapBrush 1.0.0 %s\n" % ROOT)

    # The module file is read at startup; set up this session by hand.
    scripts = ROOT + "/scripts"
    if scripts not in sys.path:
        sys.path.append(scripts)
    plugins = ROOT + "/plug-ins"
    paths = os.environ.get("MAYA_PLUG_IN_PATH", "").split(os.pathsep)
    if plugins not in paths:
        os.environ["MAYA_PLUG_IN_PATH"] = os.pathsep.join([plugins] + [p for p in paths if p])

    if not cmds.pluginInfo(PLUGIN, query=True, loaded=True):
        cmds.loadPlugin(PLUGIN)
    cmds.pluginInfo(PLUGIN, edit=True, autoload=True)
    cmds.loadPlugin("glslShader", quiet=True)

    cmds.confirmDialog(
        title="Brush Flow",
        message="Brush Flow is installed.\n\nOpen it from the Flowmap menu at the top of Maya.",
        button=["OK"])
    print("Brush Flow: installed from %s (module file %s)" % (ROOT, mod_path))


if __name__ == "__main__":
    install()
