"""PySide import shim: PySide2 in Maya 2022-2024, PySide6 in Maya 2025+.

AVAILABLE is False when neither can be imported (Maya without a GUI build); the names
are None then.
"""

try:
    from PySide2 import QtCore, QtGui, QtSvg, QtWidgets
    from shiboken2 import isValid, wrapInstance
except ImportError:
    try:
        from PySide6 import QtCore, QtGui, QtSvg, QtWidgets
        from shiboken6 import isValid, wrapInstance
    except ImportError:
        QtCore = QtGui = QtSvg = QtWidgets = isValid = wrapInstance = None

AVAILABLE = QtWidgets is not None


def maya_main_window():
    from maya import OpenMayaUI as omui
    pointer = omui.MQtUtil.mainWindow()
    return wrapInstance(int(pointer), QtWidgets.QWidget) if pointer else None


def alive(widget):
    """True if `widget` is set and its C++ object still exists."""
    return widget is not None and isValid(widget)
