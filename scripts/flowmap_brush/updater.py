"""Flowmap > Check for Updates...: fetch the latest Brush Flow from GitHub and reload it.

Two cases:
  * The install folder is a git clone: fetch, then fast-forward if nothing local would
    be lost (refuses when tracked files have uncommitted changes).
  * A downloaded copy: compare the newest commit on GitHub with the one recorded in
    .brushflow_commit; if they differ, download the branch zip, copy over the files
    whose content changed, and record the new commit.

Afterwards the plugin is unloaded, the flowmap_brush modules are dropped and the plugin
is loaded again, so the new code runs without restarting Maya. Uses only the standard
library (Maya 2022's Python 3.7 has no requests).
"""

import io
import json
import os
import subprocess
import sys
import tempfile
import zipfile

try:
    from urllib.request import Request, urlopen
except ImportError:  # pragma: no cover (Python 2 Maya is not supported anyway)
    from urllib2 import Request, urlopen

import maya.cmds as cmds

REPO = "Ephaistophedes/Brush-Flow"
BRANCH = "main"
PLUGIN = "flowmapBrush"
MARKER = ".brushflow_commit"
TITLE = "Brush Flow Update"
API_URL = "https://api.github.com/repos/%s/commits/%s" % (REPO, BRANCH)
ZIP_URL = "https://codeload.github.com/%s/zip/refs/heads/%s" % (REPO, BRANCH)
HEADERS = {"User-Agent": "BrushFlow-Updater"}
SKIP_PARTS = {".git", "__pycache__"}


def install_root():
    """The folder that holds scripts/, plug-ins/ and shaders/."""
    package = os.path.dirname(os.path.abspath(__file__))
    return os.path.dirname(os.path.dirname(package))


# ---------------------------------------------------------------- dialogs

def _message(text):
    cmds.confirmDialog(title=TITLE, message=text, button=["OK"])


def _ask(text, yes="Update"):
    answer = cmds.confirmDialog(title=TITLE, message=text, button=[yes, "Cancel"],
                                defaultButton=yes, cancelButton="Cancel", dismissString="Cancel")
    return answer == yes


# ---------------------------------------------------------------- entry point

def check(*_):
    root = install_root()
    if os.path.isdir(os.path.join(root, ".git")):
        updated = _update_git(root)
    else:
        updated = _update_download(root)
    if updated:
        cmds.evalDeferred(_reload)


# ---------------------------------------------------------------- git clone

def _git(root, *args):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    flags = 0x08000000 if sys.platform == "win32" else 0  # CREATE_NO_WINDOW
    proc = subprocess.Popen(["git", "-C", root] + list(args), stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, env=env, creationflags=flags)
    out, err = proc.communicate()
    if proc.returncode != 0:
        raise RuntimeError((err or out).decode("utf-8", "replace").strip())
    return out.decode("utf-8", "replace").strip()


def _update_git(root):
    try:
        _git(root, "fetch", "--quiet", "origin", BRANCH)
        head = _git(root, "rev-parse", "HEAD")
        latest = _git(root, "rev-parse", "FETCH_HEAD")
        if head == latest:
            _message("Brush Flow is up to date.")
            return False
        behind = int(_git(root, "rev-list", "--count", "HEAD..FETCH_HEAD"))
        if behind == 0:
            _message("Brush Flow is up to date (this copy has newer changes than GitHub).")
            return False
        if _git(root, "status", "--porcelain", "--untracked-files=no"):
            _message("An update is available, but this folder has changes that aren't "
                     "committed:\n%s\n\nCommit or undo them, then check again." % root)
            return False
        log = _git(root, "log", "--format=- %s", "-n", "10", "HEAD..FETCH_HEAD")
        if not _ask("%d new change%s on GitHub:\n\n%s\n\nUpdate now? This clears Maya's undo history."
                    % (behind, "" if behind == 1 else "s", log)):
            return False
        _git(root, "merge", "--ff-only", "--quiet", "FETCH_HEAD")
    except OSError:
        _message("This copy of Brush Flow is a git folder, but git couldn't be started.\n"
                 "Update it with git yourself:\n%s" % root)
        return False
    except RuntimeError as error:
        _message("The update didn't work:\n\n%s" % error)
        return False
    return True


# ---------------------------------------------------------------- downloaded copy

def _get(url):
    response = urlopen(Request(url, headers=HEADERS), timeout=60)
    try:
        return response.read()
    finally:
        response.close()


def _read_marker(root):
    try:
        with open(os.path.join(root, MARKER)) as handle:
            return handle.read().strip()
    except (IOError, OSError):
        return ""


def _write_marker(root, sha):
    with open(os.path.join(root, MARKER), "w") as handle:
        handle.write(sha + "\n")


def _same_file(path, data):
    if not os.path.isfile(path) or os.path.getsize(path) != len(data):
        return False
    with open(path, "rb") as handle:
        return handle.read() == data


def changed_files(archive, root):
    """[(relative path, bytes)] for zip members that are missing or different in root."""
    changes = []
    for info in archive.infolist():
        if info.filename.endswith("/"):
            continue
        parts = info.filename.split("/")[1:]  # drop the "Brush-Flow-main/" folder
        if not parts or SKIP_PARTS.intersection(parts) or ".." in parts:
            continue
        relative = "/".join(parts)
        data = archive.read(info)
        if not _same_file(os.path.join(root, *parts), data):
            changes.append((relative, data))
    return changes


def apply_changes(changes, root):
    for relative, data in changes:
        target = os.path.join(root, *relative.split("/"))
        folder = os.path.dirname(target)
        if not os.path.isdir(folder):
            os.makedirs(folder)
        handle, temp = tempfile.mkstemp(dir=folder, prefix=".brushflow-")
        with os.fdopen(handle, "wb") as out:
            out.write(data)
        os.replace(temp, target)


def _update_download(root):
    cmds.waitCursor(state=True)
    try:
        try:
            info = json.loads(_get(API_URL).decode("utf-8"))
            sha = info["sha"]
            summary = info["commit"]["message"].splitlines()[0]
        except Exception as error:
            _message("Couldn't reach GitHub to check for updates:\n\n%s" % error)
            return False
        if sha == _read_marker(root):
            _message("Brush Flow is up to date.")
            return False
        try:
            archive = zipfile.ZipFile(io.BytesIO(_get(ZIP_URL)))
            changes = changed_files(archive, root)
        except Exception as error:
            _message("Couldn't download the update:\n\n%s" % error)
            return False
    finally:
        cmds.waitCursor(state=False)

    if not changes:
        _write_marker(root, sha)
        _message("Brush Flow is up to date.")
        return False
    count = len(changes)
    if not _ask("An update is available (%d file%s changed).\n\nLatest change: %s\n\nUpdate now? This clears Maya's undo history."
                % (count, "" if count == 1 else "s", summary)):
        return False
    try:
        apply_changes(changes, root)
        _write_marker(root, sha)
    except (IOError, OSError) as error:
        _message("Couldn't write the new files into\n%s\n\n%s\n\n"
                 "Close anything using that folder, or download Brush Flow again from GitHub."
                 % (root, error))
        return False
    return True


# ---------------------------------------------------------------- reload

def _brush_window_open():
    try:
        from flowmap_brush import ui
        return ui.is_open()
    except Exception:
        return False


def _close_windows():
    for name in ("ui", "fur_bake"):
        try:
            module = __import__("flowmap_brush." + name, fromlist=[name])
            module.close()
        except Exception:
            pass
    for window in ("flowmapBrushWindow", "flowmapFurBakeWindow"):   # maya.cmds windows of old versions
        if cmds.window(window, exists=True):
            cmds.deleteUI(window)


def _reload_shaders():
    for node in cmds.ls(type="GLSLShader") or []:
        try:
            path = cmds.getAttr(node + ".shader") or ""
        except Exception:
            continue
        if path.replace("\\", "/").endswith("furFlowShell.ogsfx"):
            try:
                cmds.GLSLShader(node, reload=True)
            except Exception:
                pass


def _reload():
    reopen = _brush_window_open()
    _close_windows()
    try:
        if cmds.pluginInfo(PLUGIN, query=True, loaded=True):
            from flowmap_brush import brush
            brush.shutdown()
            # Strokes in the undo queue keep the plugin "in use", so it can't unload.
            cmds.flushUndo()
            cmds.unloadPlugin(PLUGIN)
    except Exception:
        _message("Brush Flow is updated. Restart Maya to start using the new version.")
        return
    for name in list(sys.modules):
        if name == "flowmap_brush" or name.startswith("flowmap_brush."):
            del sys.modules[name]
    try:
        cmds.loadPlugin(PLUGIN)
    except Exception:
        _message("Brush Flow is updated, but it couldn't be loaded again.\n"
                 "Restart Maya to start using the new version.")
        return
    _reload_shaders()
    if reopen:
        from flowmap_brush import ui
        ui.show()
    _message("Brush Flow is updated and reloaded.")
