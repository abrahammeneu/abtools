#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_ikeaBrowser_v01.py  (was ab_IkeaBrowser_n01_001)
"""
ab_IkeaBrowser
==============

Browse IKEA's furniture catalog and import 3D models directly into Maya.

:description:
    Searches IKEA's public catalog API, displays a scrollable thumbnail
    grid of results, and imports GLB/glTF 3D models into the current
    Maya scene with one click. Uses the same undocumented REST endpoints
    that IKEA's own website uses — no API key or login required.

:warning:
    IKEA retains full copyright on all product models.
    Use for personal layout / previz purposes only.
    Not for commercial production use.

:note: Script created by ameneu and Claude Sonnet 4.6
:note: Date: 2026-05-17
:note: Version: n01_015
"""

import os
import re
import json
import ssl
import struct
import platform
import tempfile
import webbrowser
import urllib.parse
import urllib.request
import urllib.error

# ── Qt / PySide compatibility  (Maya 2024 = PySide2 | Maya 2025+ = PySide6) ──
try:
    import maya.cmds as _ab_mc_
    _AB_MAYA_VER = int(_ab_mc_.about(version=True))
except Exception:
    _AB_MAYA_VER = 2024

if _AB_MAYA_VER >= 2025:
    from PySide6 import QtWidgets, QtCore, QtGui
    from PySide6.QtCore import (Qt, Signal, Slot, QTimer, QThread, QObject,
        QPropertyAnimation, QParallelAnimationGroup, QAbstractAnimation,
        QAbstractItemModel, QModelIndex, QSize, QPoint, QRect, QRectF,
        QPointF, QSizeF, QUrl, QByteArray, QMimeData, QSortFilterProxyModel)
    from PySide6.QtGui import (QAction, QColor, QFont, QFontMetrics, QIcon,
        QImage, QPixmap, QPainter, QPen, QBrush, QKeySequence, QCursor,
        QStandardItem, QStandardItemModel)
    from PySide6.QtWidgets import (
        QWidget, QDialog, QMainWindow, QApplication,
        QVBoxLayout, QHBoxLayout, QGridLayout, QFormLayout, QSplitter,
        QLabel, QPushButton, QLineEdit, QTextEdit, QPlainTextEdit,
        QComboBox, QSpinBox, QDoubleSpinBox, QCheckBox, QRadioButton,
        QSlider, QScrollArea, QScrollBar, QTabWidget, QTabBar,
        QListWidget, QListWidgetItem, QTreeWidget, QTreeWidgetItem,
        QTableWidget, QTableWidgetItem, QHeaderView,
        QGroupBox, QFrame, QSizePolicy, QToolButton, QToolBar,
        QMenu, QMenuBar, QStatusBar, QProgressBar,
        QMessageBox, QFileDialog, QColorDialog, QInputDialog,
        QDialogButtonBox, QAbstractItemView, QCompleter,
        QStyledItemDelegate, QItemDelegate)
    from shiboken6 import wrapInstance
    _AB_PYSIDE_VER = 6
else:
    from PySide2 import QtWidgets, QtCore, QtGui
    from PySide2.QtCore import (Qt, Signal, Slot, QTimer, QThread, QObject,
        QPropertyAnimation, QParallelAnimationGroup, QAbstractAnimation,
        QAbstractItemModel, QModelIndex, QSize, QPoint, QRect, QRectF,
        QPointF, QSizeF, QUrl, QByteArray, QMimeData, QSortFilterProxyModel)
    from PySide2.QtGui import (QColor, QFont, QFontMetrics, QIcon,
        QImage, QPixmap, QPainter, QPen, QBrush, QKeySequence, QCursor,
        QStandardItem, QStandardItemModel)
    from PySide2.QtWidgets import (
        QAction, QWidget, QDialog, QMainWindow, QApplication,
        QVBoxLayout, QHBoxLayout, QGridLayout, QFormLayout, QSplitter,
        QLabel, QPushButton, QLineEdit, QTextEdit, QPlainTextEdit,
        QComboBox, QSpinBox, QDoubleSpinBox, QCheckBox, QRadioButton,
        QSlider, QScrollArea, QScrollBar, QTabWidget, QTabBar,
        QListWidget, QListWidgetItem, QTreeWidget, QTreeWidgetItem,
        QTableWidget, QTableWidgetItem, QHeaderView,
        QGroupBox, QFrame, QSizePolicy, QToolButton, QToolBar,
        QMenu, QMenuBar, QStatusBar, QProgressBar,
        QMessageBox, QFileDialog, QColorDialog, QInputDialog,
        QDialogButtonBox, QAbstractItemView, QCompleter,
        QStyledItemDelegate, QItemDelegate)
    from shiboken2 import wrapInstance
    _AB_PYSIDE_VER = 2

# PySide6: QApplication.desktop() was removed — add back-compat shim
if _AB_PYSIDE_VER >= 6:
    class _AB_DesktopShim:
        """Drop-in replacement for the removed QDesktopWidget."""
        def availableGeometry(self, *a):
            return QApplication.primaryScreen().availableGeometry()
        def screenGeometry(self, *a):
            return QApplication.primaryScreen().geometry()
        def width(self):
            return self.availableGeometry().width()
        def height(self):
            return self.availableGeometry().height()
        def numScreens(self):
            return len(QApplication.screens())
    _ab_desktop_shim = _AB_DesktopShim()
    try:
        QApplication.desktop = staticmethod(lambda: _ab_desktop_shim)
    except (AttributeError, TypeError):
        pass


# ── Click-away-to-close mixin for all floating Maya tool windows ─────────────
class _AbClickAway:
    """
    Mixin: floating window closes when the user clicks away.
    Compatible with Maya 2024 (PySide2/Qt5) and Maya 2025/2026 (PySide6/Qt6).
    Add as the first base class:  class MyTool(_AbClickAway, QWidget):
    """
    def changeEvent(self, event):
        # QEvent.WindowDeactivate fires when the window loses focus / user clicks elsewhere
        _wd = getattr(getattr(QtCore.QEvent, 'Type', QtCore.QEvent),
                      'WindowDeactivate',
                      QtCore.QEvent.WindowDeactivate)
        if event.type() == _wd:
            self.close()
        super().changeEvent(event)
# ─────────────────────────────────────────────────────────────────────────────

import maya.cmds as cmds
import maya.mel as mel
import maya.OpenMayaUI as omui

# ── Qt compatibility: Maya ≤ 2024 = PySide2 | Maya 2025+ = PySide6 ──────────
_maya_ver = int(cmds.about(version=True))

if _maya_ver >= 2025:
    _PYSIDE_VER = 6
else:
    _PYSIDE_VER = 2

# ─────────────────────────────────────────────────────────────────────────────
# Constants
# ─────────────────────────────────────────────────────────────────────────────
TOOL_NAME       = "ab_IkeaBrowser"
TOOL_VERSION    = "n01_015"
WIN_W           = 740
WIN_H           = 560

# IKEA API constants (from the open-source Blender IKEA Browser add-on)
IKEA_CLIENT_ID  = "4863e7d2-1428-4324-890b-ae5dede24fc6"
UA              = "Mozilla/5.0 (X11; Linux x86_64) ab_IkeaBrowser/n01_001"

DEFAULT_COUNTRY  = "us"
DEFAULT_LANGUAGE = "en"
THUMB_PX         = 128   # thumbnail display size in px
COLS             = 4     # grid columns

C = {
    "bg":      "#393939",
    "bg2":     "#444444",
    "bg3":     "#4A4A4A",
    "bg4":     "#3C3C3C",
    "accent":  "#5A9FD4",
    "accentH": "#6BB6E8",
    "ok":      "#5CB85C",
    "warn":    "#F0AD4E",
    "err":     "#D9534F",
    "text":    "#CCCCCC",
    "muted":   "#888888",
    "sel":     "#2D5A8A",
    "card":    "#404040",
}


# ─────────────────────────────────────────────────────────────────────────────
# Maya helpers
# ─────────────────────────────────────────────────────────────────────────────
def _main_win():
    """Return Maya's main window as a QWidget."""
    return wrapInstance(int(omui.MQtUtil.mainWindow()), QtWidgets.QWidget)


def _msg(text, ms=3000):
    """Show a transient viewport message."""
    try:
        cmds.inViewMessage(amg=text, pos="botCenter", fade=True, fst=ms, fontSize=13)
    except Exception:
        print(f"[{TOOL_NAME}] {text}")


# ─────────────────────────────────────────────────────────────────────────────
# IKEA network layer  (pure Python, no Maya, no Qt — safe in any thread)
# ─────────────────────────────────────────────────────────────────────────────
def _get(url, params=None, extra_headers=None, timeout=12):
    """
    Perform an HTTPS GET.

    :param url: Request URL.
    :param params: Optional dict of query parameters.
    :param extra_headers: Optional dict of additional HTTP headers.
    :param timeout: Socket timeout in seconds.
    :returns: Response bytes.
    :raises RuntimeError: On HTTP or network error.
    """
    if params:
        url = url + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url)
    req.add_header("User-Agent", UA)
    if extra_headers:
        for k, v in extra_headers.items():
            req.add_header(k, v)
    # Build SSL context cross-platform:
    #   Windows  — default context uses the Windows cert store (always works).
    #   Linux    — try system CA bundle paths first (corporate / Rez envs may
    #              use a custom CA that isn't in Python's bundled certs).
    _sys_os = platform.system()
    ctx = None

    if _sys_os != "Windows":
        for _ca in (
            "/etc/pki/tls/certs/ca-bundle.crt",       # RHEL / Rocky 9
            "/etc/ssl/certs/ca-certificates.crt",      # Debian / Ubuntu
            "/etc/ssl/certs/ca-bundle.crt",            # generic fallback
        ):
            if os.path.isfile(_ca):
                try:
                    ctx = ssl.create_default_context(cafile=_ca)
                    break
                except Exception:
                    continue

    if ctx is None:
        ctx = ssl.create_default_context()   # Windows cert store or Python bundle

    try:
        with urllib.request.urlopen(req, context=ctx, timeout=timeout) as r:
            return r.read()
    except ssl.SSLError:
        # Corporate CA not trusted — fall back to unverified (last resort)
        ctx_nv = ssl.create_default_context()
        ctx_nv.check_hostname = False
        ctx_nv.verify_mode    = ssl.CERT_NONE
        print(f"[{TOOL_NAME}] WARNING: SSL verification disabled for this request")
        with urllib.request.urlopen(req, context=ctx_nv, timeout=timeout) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code} {e.reason}")
    except Exception as e:
        raise RuntimeError(str(e))


def api_search(country, language, query, limit=24):
    """
    Search IKEA's product catalog.

    :param country: ISO country code, e.g. ``'us'``.
    :param language: ISO language code, e.g. ``'en'``.
    :param query: Free-text search string.
    :param limit: Maximum number of results (default 24).
    :returns: List of product dicts with keys:
              ``itemNo``, ``name``, ``typeName``, ``mainImageUrl``, ``pipUrl``.
    :raises RuntimeError: On network or parsing error.
    """
    url = (f"https://sik.search.blue.cdtapps.com"
           f"/{country}/{language}/search-result-page")
    params = {
        "types":       "PRODUCT",
        "q":           query,
        "size":        str(limit),
        "c":           "sr",
        "v":           "20210322",
        "autocorrect": "true",
    }
    raw  = _get(url, params=params)
    data = json.loads(raw)

    out = []
    try:
        items = data["searchResultPage"]["products"]["main"]["items"]
    except (KeyError, TypeError):
        return out

    for item in items:
        p = item.get("product", {})
        if not all(k in p for k in ("itemNo", "name", "mainImageUrl")):
            continue
        out.append({
            "itemNo":       p["itemNo"],
            "name":         p["name"],
            "typeName":     p.get("typeName", ""),
            "mainImageUrl": p["mainImageUrl"],
            "pipUrl":       p.get("pipUrl", ""),
        })
    return out


def api_model_exists(country, language, item_no):
    """
    Check whether a GLB 3-D model is available for *item_no*.

    :param country: ISO country code.
    :param language: ISO language code.
    :param item_no: 8-digit IKEA item number string.
    :returns: ``True`` if a model exists, ``False`` otherwise.
    """
    url  = (f"https://web-api.ikea.com"
            f"/{country}/{language}/rotera/data/exists/{item_no}/")
    hdrs = {"X-Client-Id": IKEA_CLIENT_ID}
    try:
        data = json.loads(_get(url, extra_headers=hdrs))
        return bool(data.get("exists", False))
    except Exception:
        return False


def api_model_url(country, language, item_no):
    """
    Retrieve the direct CDN URL of the GLB model file.

    :param country: ISO country code.
    :param language: ISO language code.
    :param item_no: 8-digit IKEA item number string.
    :returns: URL string of the ``.glb`` file.
    :raises RuntimeError: If no model is available or the API fails.
    """
    url  = (f"https://web-api.ikea.com"
            f"/{country}/{language}/rotera/data/model/{item_no}/")
    hdrs = {"X-Client-Id": IKEA_CLIENT_ID}
    data = json.loads(_get(url, extra_headers=hdrs))
    mu   = data.get("modelUrl")
    if not mu:
        raise RuntimeError(f"No modelUrl in response for item {item_no}")
    return mu


def download_bytes(url, timeout=30):
    """
    Download raw bytes from *url*.

    :param url: Source URL.
    :param timeout: Socket timeout in seconds.
    :returns: Bytes object.
    :raises RuntimeError: On failure.
    """
    return _get(url, timeout=timeout)


# ─────────────────────────────────────────────────────────────────────────────
# Pure-Python GLB 2.0 → Maya mesh importer
# No plugin required.  Must be called from Maya's main thread.
# ─────────────────────────────────────────────────────────────────────────────

# glTF component-type constants
_GLTF_FMT  = {5120: 'b', 5121: 'B', 5122: 'h', 5123: 'H', 5125: 'I', 5126: 'f'}
_GLTF_SZ   = {5120:  1,  5121:  1,  5122:  2,  5123:  2,  5125:  4,  5126:  4}
_GLTF_COMP = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4,
              'MAT2': 4,   'MAT3': 9, 'MAT4': 16}


def _glb_uses_draco(gltf):
    """
    Return True if the glTF JSON requires KHR_draco_mesh_compression.

    :param gltf: Parsed glTF dict.
    :returns: bool
    """
    exts = set(gltf.get('extensionsRequired', []) +
               gltf.get('extensionsUsed',     []))
    return 'KHR_draco_mesh_compression' in exts


def _find_gltf_plugin():
    """
    Locate and load Maya's ``gltfPlugin`` (.mll on Windows, .so on Linux/Mac).

    Search order:

    1. Simple ``cmds.loadPlugin`` (works on standard installs where the
       plug-ins folder is already on ``MAYA_PLUG_IN_PATH``).
    2. ``$MAYA_LOCATION/plug-ins/`` — set by Rez and standard installers.
    3. Directory derived from ``sys.executable`` (``mayapy`` lives in ``bin/``).
    4. Common fixed paths for each OS.

    :returns: ``True`` if the plugin is loaded after this call, else ``False``.
    """
    import glob
    import sys as _sys

    _win  = platform.system() == "Windows"
    _ext  = ".mll" if _win else ".so"
    _plug = f"gltfPlugin{_ext}"

    def _loaded():
        try:
            return cmds.pluginInfo("gltfPlugin", query=True, loaded=True)
        except Exception:
            return False

    def _try_load(path_or_name):
        try:
            if not _loaded():
                cmds.loadPlugin(path_or_name)
            if _loaded():
                print(f"[{TOOL_NAME}] gltfPlugin loaded: '{path_or_name}'")
                return True
        except Exception as _e:
            print(f"[{TOOL_NAME}] loadPlugin('{path_or_name}') failed: {_e}")
        return False

    # ── 1. Simple name ───────────────────────────────────────────────────
    for name in ("gltfPlugin", _plug):
        if _try_load(name):
            return True

    # ── Build candidate roots ────────────────────────────────────────────
    roots = []

    ml = os.environ.get("MAYA_LOCATION", "").strip()
    if ml and os.path.isdir(ml):
        roots.append(ml)
        print(f"[{TOOL_NAME}] MAYA_LOCATION = {ml}")

    try:
        exe_dir   = os.path.dirname(os.path.realpath(_sys.executable))
        maya_root = os.path.dirname(exe_dir)
        if os.path.isdir(maya_root):
            roots.append(maya_root)
            print(f"[{TOOL_NAME}] sys.executable root = {maya_root}")
    except Exception:
        pass

    maya_ver = cmds.about(version=True).split()[0]
    if _win:
        for prefix in (
            r"C:\Program Files\Autodesk",
            r"C:\Program Files (x86)\Autodesk",
        ):
            d = os.path.join(prefix, f"Maya{maya_ver}")
            if os.path.isdir(d):
                roots.append(d)
    else:
        for prefix in ("/usr/autodesk", "/opt/autodesk"):
            d = os.path.join(prefix, f"maya{maya_ver}")
            if os.path.isdir(d):
                roots.append(d)

    # ── 2-4. Search each root ────────────────────────────────────────────
    for root in roots:
        direct = os.path.join(root, "plug-ins", _plug)
        if os.path.isfile(direct) and _try_load(direct):
            return True
        for hit in glob.glob(
            os.path.join(root, "**", _plug), recursive=True
        ):
            if _try_load(hit):
                return True

    print(f"[{TOOL_NAME}] {_plug} not found in any search path")
    return False


def diagnose_gltf_plugin():
    """
    Print Maya environment info to help locate the glTF plugin.

    Run in Maya's Script Editor::

        import ab_IkeaBrowser_n01_001 as ab
        ab.diagnose_gltf_plugin()
    """
    import glob, sys
    _win  = platform.system() == "Windows"
    _plug = "gltfPlugin.mll" if _win else "gltfPlugin.so"
    print("─" * 60)
    print(f"OS                  : {platform.system()} {platform.release()}")
    print(f"sys.executable      : {sys.executable}")
    print(f"MAYA_LOCATION       : {os.environ.get('MAYA_LOCATION', 'NOT SET')}")
    print(f"MAYA_PLUG_IN_PATH   : {os.environ.get('MAYA_PLUG_IN_PATH', 'NOT SET')}")
    maya_root = os.path.dirname(os.path.dirname(os.path.realpath(sys.executable)))
    print(f"Derived Maya root   : {maya_root}")
    hits = glob.glob(os.path.join(maya_root, "**", _plug), recursive=True)
    if hits:
        print(f"Found {_plug}:")
        for h in hits:
            print(f"  {h}")
    else:
        print(f"{_plug}  : NOT FOUND under Maya root")
    print("─" * 60)


def _draco_decode_prim(prim, gltf, binbuf):
    """
    Attempt to decode a Draco-compressed glTF primitive using DracoPy.

    DracoPy must be installed in Maya's Python environment::

        import pip; pip.main(['install', 'DracoPy'])

    :param prim:   glTF primitive dict (must have KHR_draco_mesh_compression).
    :param gltf:   Full glTF JSON dict.
    :param binbuf: Binary buffer bytes.
    :returns: ``(positions, indices, normals, uvs)`` or ``None`` if unavailable.
              Each is a list of tuples or a flat list of ints for indices.
    """
    try:
        # Auto-add the temp install target if it exists
        import sys as _sys
        _target = _DracoInstallWorker._INSTALL_TARGET
        if os.path.isdir(_target) and _target not in _sys.path:
            _sys.path.insert(0, _target)

        # Flush any cached failed import — Python caches ImportError in
        # sys.modules as None and never retries without this.
        for _k in [k for k in _sys.modules if 'draco' in k.lower()]:
            del _sys.modules[_k]

        # Diagnostic: show what's in the install target
        if os.path.isdir(_target):
            _contents = [f for f in os.listdir(_target)
                         if not f.startswith('_') or f.startswith('_Draco')]
            print(f"[{TOOL_NAME}] /tmp/ab_ikea_deps: {_contents}")

        import DracoPy  # noqa: F401 — optional dependency
    except ImportError:
        return None

    draco_ext = prim.get('extensions', {}).get('KHR_draco_mesh_compression', {})
    bv_idx    = draco_ext.get('bufferView')
    if bv_idx is None:
        return None

    bv    = gltf['bufferViews'][bv_idx]
    start = bv.get('byteOffset', 0)
    chunk = binbuf[start: start + bv['byteLength']]

    try:
        mesh = DracoPy.decode(chunk)
    except Exception as e:
        print(f"[{TOOL_NAME}] DracoPy decode error: {e}")
        return None

    n = len(mesh.points) // 3
    positions = [(mesh.points[i*3], mesh.points[i*3+1], mesh.points[i*3+2])
                 for i in range(n)]
    indices   = [int(v) for v in mesh.faces]  # flat list

    normals = None
    if getattr(mesh, 'normals', None):
        normals = [(mesh.normals[i*3], mesh.normals[i*3+1], mesh.normals[i*3+2])
                   for i in range(len(mesh.normals) // 3)]

    uvs = None
    if getattr(mesh, 'tex_coord', None):
        uvs = [(mesh.tex_coord[i*2], mesh.tex_coord[i*2+1])
               for i in range(len(mesh.tex_coord) // 2)]

    return positions, indices, normals, uvs


def _glb_parse(path):
    """
    Read a self-contained GLB 2.0 binary container.

    :param path: Absolute path to a ``.glb`` file.
    :returns: ``(gltf_dict, bin_bytes)`` — bin_bytes may be ``None``
              if the file has no binary chunk.
    :raises ValueError: On magic-number or version mismatch.
    """
    with open(path, 'rb') as fh:
        raw = fh.read()

    magic, version, _ = struct.unpack_from('<III', raw, 0)
    if magic != 0x46546C67:
        raise ValueError(f"Not a GLB file (magic {magic:#010x})")
    if version != 2:
        raise ValueError(f"GLB version {version} not supported (need v2)")

    gltf   = None
    binbuf = None
    offset = 12
    while offset + 8 <= len(raw):
        clen, ctype = struct.unpack_from('<II', raw, offset)
        offset += 8
        chunk   = raw[offset:offset + clen]
        offset += clen
        if ctype == 0x4E4F534A:          # JSON chunk
            gltf   = json.loads(chunk.rstrip(b'\x00').decode('utf-8'))
        elif ctype == 0x004E4942:        # BIN\0 chunk
            binbuf = bytes(chunk)

    if gltf is None:
        raise ValueError("GLB contains no JSON chunk")
    return gltf, binbuf


def _glb_read_accessor(gltf, binbuf, idx):
    """
    Materialise glTF accessor *idx* into a Python list.

    :returns: List of ``float`` (SCALAR) or ``tuple`` (VEC*).
              Returns an empty list if the accessor has no ``bufferView``
              (valid for sparse or zero-initialised accessors).
    """
    acc    = gltf['accessors'][idx]

    # Sparse / uninitialised accessors legally omit bufferView
    if 'bufferView' not in acc:
        return []

    if binbuf is None:
        raise RuntimeError("Accessor needs a binary buffer but GLB has none")

    bv     = gltf['bufferViews'][acc['bufferView']]
    ctype  = acc['componentType']
    atype  = acc['type']
    count  = acc['count']
    n_comp = _GLTF_COMP[atype]
    fmt    = _GLTF_FMT[ctype]
    isz    = _GLTF_SZ[ctype] * n_comp
    stride = bv.get('byteStride', isz)
    base   = bv.get('byteOffset', 0) + acc.get('byteOffset', 0)

    out = []
    for i in range(count):
        vals = struct.unpack_from(f'<{n_comp}{fmt}', binbuf, base + i * stride)
        out.append(vals[0] if n_comp == 1 else vals)
    return out


def glb_import_to_maya(glb_path, name_prefix="ikea"):
    """
    Parse *glb_path* and create Maya polygon meshes via the OpenMaya API.

    Handles geometry (positions + triangle indices), per-vertex normals,
    and a single UV set (``TEXCOORD_0``).  glTF V-coordinates are flipped
    (``V → 1 − V``) to match Maya's bottom-left UV origin.

    Supported primitive modes: TRIANGLES (4), TRIANGLE_STRIP (5),
    TRIANGLE_FAN (6).

    :param glb_path: Absolute path to a ``.glb`` file.
    :param name_prefix: Prefix for created Maya node names.
    :returns: List of created transform node name strings.
    :raises RuntimeError: If no usable mesh primitives are found.

    .. warning:: Must be called from Maya's main thread — uses ``om2``.
    """
    import maya.api.OpenMaya as om2

    gltf, binbuf = _glb_parse(glb_path)

    if binbuf is None and gltf.get('buffers'):
        raise RuntimeError(
            "GLB references an external buffer — only embedded GLBs are supported"
        )

    # ── Debug: print structure to Script Editor ──────────────────────────
    n_meshes = len(gltf.get('meshes', []))
    n_acc    = len(gltf.get('accessors', []))
    n_bv     = len(gltf.get('bufferViews', []))
    print(f"[{TOOL_NAME}] GLB: {n_meshes} mesh(es), "
          f"{n_acc} accessor(s), {n_bv} bufferView(s), "
          f"binbuf={'yes' if binbuf else 'no'} "
          f"({len(binbuf) if binbuf else 0} bytes)")
    for mi, md in enumerate(gltf.get('meshes', [])):
        for pi, pr in enumerate(md.get('primitives', [])):
            akeys = list(pr.get('attributes', {}).keys())
            mode  = pr.get('mode', 4)
            has_i = 'indices' in pr
            print(f"  mesh[{mi}] prim[{pi}]: mode={mode} "
                  f"indexed={has_i} attrs={akeys}")

    # ── Triangle-mode converters ─────────────────────────────────────────
    def _to_triangles(raw, mode):
        """Convert any triangle primitive mode to a flat triangle index list."""
        if mode == 4:   # TRIANGLES
            return [int(v) for v in raw]
        elif mode == 5:  # TRIANGLE_STRIP
            out = []
            for i in range(len(raw) - 2):
                if i % 2 == 0:
                    out += [int(raw[i]), int(raw[i+1]), int(raw[i+2])]
                else:
                    out += [int(raw[i+1]), int(raw[i]), int(raw[i+2])]
            return out
        elif mode == 6:  # TRIANGLE_FAN
            out = []
            for i in range(1, len(raw) - 1):
                out += [int(raw[0]), int(raw[i]), int(raw[i+1])]
            return out
        else:
            return []   # POINTS / LINES — skip

    created = []

    for m_idx, mesh_def in enumerate(gltf.get('meshes', [])):
        raw_name  = mesh_def.get('name', f'mesh_{m_idx}')
        safe_name = re.sub(r'[^a-zA-Z0-9]', '_', raw_name)
        base      = f"{name_prefix}_{safe_name}"

        for p_idx, prim in enumerate(mesh_def.get('primitives', [])):
            mode  = prim.get('mode', 4)
            attrs = prim.get('attributes', {})

            # Skip non-surface primitives (POINTS=0, LINES=1,2,3)
            if mode not in (4, 5, 6):
                print(f"[{TOOL_NAME}]  skipping prim mode {mode}")
                continue

            if 'POSITION' not in attrs:
                print(f"[{TOOL_NAME}]  skipping prim — no POSITION attribute")
                continue

            positions = _glb_read_accessor(gltf, binbuf, attrs['POSITION'])
            n_verts   = len(positions)
            if n_verts == 0:
                # ── Try Draco path ───────────────────────────────────────
                # Flush cached failed import first (Python caches ImportError)
                import sys as _sys
                for _k in [k for k in _sys.modules if 'draco' in k.lower()]:
                    del _sys.modules[_k]
                draco_result = _draco_decode_prim(prim, gltf, binbuf)
                if draco_result:
                    positions, indices, normals, uvs = draco_result
                    n_verts = len(positions)
                    print(f"[{TOOL_NAME}]  Draco decoded: {n_verts} verts")
                else:
                    if _glb_uses_draco(gltf):
                        print(f"[{TOOL_NAME}]  DRACO COMPRESSION DETECTED — "
                              "DracoPy not available (see help for install)")
                    else:
                        print(f"[{TOOL_NAME}]  skipping prim — POSITION accessor empty")
                    continue

            # Build index list
            if 'indices' in prim:
                raw_idx = _glb_read_accessor(gltf, binbuf, prim['indices'])
                if raw_idx:
                    indices = _to_triangles(raw_idx, mode)
                else:
                    # Accessor had no bufferView — treat as sequential
                    print(f"[{TOOL_NAME}]  indices accessor empty, using sequential")
                    indices = _to_triangles(list(range(n_verts)), mode)
            else:
                indices = _to_triangles(list(range(n_verts)), mode)

            # Trim to complete triangles
            remainder = len(indices) % 3
            if remainder:
                indices = indices[:-remainder]

            n_tris = len(indices) // 3
            print(f"[{TOOL_NAME}]  mesh[{m_idx}] prim[{p_idx}]: "
                  f"{n_verts} verts, {n_tris} tris")
            if n_tris < 1:
                print(f"[{TOOL_NAME}]  skipping prim — zero triangles")
                continue

            # Optional attributes
            normals = (_glb_read_accessor(gltf, binbuf, attrs['NORMAL'])
                       if 'NORMAL' in attrs else None)
            uvs     = (_glb_read_accessor(gltf, binbuf, attrs['TEXCOORD_0'])
                       if 'TEXCOORD_0' in attrs else None)

            # ── Create mesh ──────────────────────────────────────────────
            mesh_fn = om2.MFnMesh()

            pts = om2.MFloatPointArray()
            for px, py, pz in positions:
                pts.append(om2.MFloatPoint(float(px), float(py), float(pz)))

            poly_counts   = om2.MIntArray([3] * n_tris)
            poly_connects = om2.MIntArray(indices)

            mesh_obj = mesh_fn.create(pts, poly_counts, poly_connects)

            # Per-vertex normals
            if normals and len(normals) == n_verts:
                try:
                    nvec     = om2.MVectorArray()
                    vert_ids = om2.MIntArray(list(range(n_verts)))
                    for nx, ny, nz in normals:
                        nvec.append(om2.MVector(float(nx), float(ny), float(nz)))
                    mesh_fn.setVertexNormals(nvec, vert_ids)
                except Exception as _ne:
                    print(f"[{TOOL_NAME}]  normal assignment skipped: {_ne}")

            # UV set  (flip V: glTF origin = top-left, Maya = bottom-left)
            if uvs and len(uvs) == n_verts:
                try:
                    u_arr  = om2.MFloatArray([float(uv[0])       for uv in uvs])
                    v_arr  = om2.MFloatArray([1.0 - float(uv[1]) for uv in uvs])
                    mesh_fn.setUVs(u_arr, v_arr)
                    uv_ids = om2.MIntArray(indices)
                    mesh_fn.assignUVs(poly_counts, uv_ids)
                except Exception as _ue:
                    print(f"[{TOOL_NAME}]  UV assignment skipped: {_ue}")

            # Rename the transform node
            node_name = base if p_idx == 0 else f"{base}_p{p_idx}"
            try:
                dag = om2.MDagPath()
                om2.MDagPath.getAPathTo(mesh_obj, dag)
                om2.MFnTransform(dag.transform()).setName(node_name)
            except Exception:
                pass

            created.append(node_name)
            print(f"[{TOOL_NAME}]  created '{node_name}'")

    if not created:
        # Print accessor details to help diagnose
        print(f"[{TOOL_NAME}] Accessor dump:")
        for i, acc in enumerate(gltf.get('accessors', [])[:10]):
            print(f"  [{i}] type={acc.get('type')} "
                  f"componentType={acc.get('componentType')} "
                  f"count={acc.get('count')} "
                  f"bufferView={'yes' if 'bufferView' in acc else 'MISSING'}")
        raise RuntimeError("No mesh primitives found in GLB")

    try:
        cmds.select(created, replace=True)
    except Exception:
        pass

    return created


# ─────────────────────────────────────────────────────────────────────────────
# Worker threads  (network I/O only — never call Maya API here)
# ─────────────────────────────────────────────────────────────────────────────
class _DracoInstallWorker(QtCore.QThread):
    """
    Background thread: pip-install DracoPy to a writable temp target.

    Installs into ``/tmp/ab_ikea_deps`` with ``--target`` so no root
    permissions are required, even on managed / Rez environments.

    :signal progress: ``str`` status line.
    :signal done:     ``bool`` — ``True`` = success, ``False`` = failure.
    :signal log_line: ``str`` each stdout/stderr line from pip.
    """

    _INSTALL_TARGET = os.path.join(tempfile.gettempdir(), "ab_ikea_deps")

    progress = Signal(str)
    done     = Signal(bool)
    log_line = Signal(str)

    def run(self):
        import subprocess, sys
        self.progress.emit(
            f"Installing DracoPy to {self._INSTALL_TARGET} …"
        )
        cmd = [
            sys.executable, "-m", "pip", "install",
            "DracoPy",
            "--target", self._INSTALL_TARGET,
            "--no-deps",
            "--quiet",
        ]
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=120,
            )
            for line in (result.stdout + result.stderr).splitlines():
                if line.strip():
                    self.log_line.emit(line)
            if result.returncode == 0:
                self.progress.emit("DracoPy installed to /tmp/ab_ikea_deps ✓")
                self.done.emit(True)
            else:
                self.progress.emit(f"pip failed (exit {result.returncode})")
                self.done.emit(False)
        except Exception as e:
            self.progress.emit(f"Install error: {e}")
            self.done.emit(False)


class _SearchWorker(QtCore.QThread):
    """
    Background thread: search IKEA catalog and emit results.

    :signal results_ready: ``list`` of product dicts.
    :signal error: ``str`` error message.
    """

    results_ready = Signal(list)
    error         = Signal(str)

    def __init__(self, country, language, query):
        super().__init__()
        self.country  = country
        self.language = language
        self.query    = query

    def run(self):
        try:
            res = api_search(self.country, self.language, self.query)
            self.results_ready.emit(res)
        except Exception as e:
            self.error.emit(str(e))


class _ThumbWorker(QtCore.QThread):
    """
    Background thread: sequentially download product thumbnails.

    :signal thumb_ready: ``(itemNo: str, data: bytes)`` for each downloaded image.
    :signal done: Emitted when all thumbnails are processed.
    """

    thumb_ready = Signal(str, bytes)
    done        = Signal()

    def __init__(self, products):
        super().__init__()
        self.products = products

    def run(self):
        for p in self.products:
            url = p["mainImageUrl"]
            # Request a small variant from the IKEA CDN
            try:
                data = download_bytes(url + "?f=s", timeout=8)
            except Exception:
                try:
                    data = download_bytes(url, timeout=8)
                except Exception:
                    continue
            self.thumb_ready.emit(p["itemNo"], data)
        self.done.emit()


class _ModelWorker(QtCore.QThread):
    """
    Background thread: check existence, resolve URL, and download GLB.

    :signal progress: ``str`` status update.
    :signal ready: ``str`` local file path of the downloaded ``.glb``.
    :signal error: ``str`` error message.
    """

    progress = Signal(str)
    ready    = Signal(str)
    error    = Signal(str)

    def __init__(self, country, language, item_no, name):
        super().__init__()
        self.country  = country
        self.language = language
        self.item_no  = item_no
        self.name     = name

    def run(self):
        try:
            self.progress.emit("Checking model availability…")
            if not api_model_exists(self.country, self.language, self.item_no):
                self.error.emit(f"No 3D model available for '{self.name}'")
                return

            self.progress.emit("Fetching model URL…")
            mu = api_model_url(self.country, self.language, self.item_no)

            self.progress.emit("Downloading GLB…")
            data      = download_bytes(mu, timeout=60)
            safe_name = re.sub(r"[^a-zA-Z0-9_]", "_", self.name)[:36]
            dest      = os.path.join(
                tempfile.gettempdir(),
                f"ikea_{self.item_no}_{safe_name}.glb"
            )
            with open(dest, "wb") as f:
                f.write(data)

            self.ready.emit(dest)
        except Exception as e:
            self.error.emit(str(e))


# ─────────────────────────────────────────────────────────────────────────────
# Product Card widget
# ─────────────────────────────────────────────────────────────────────────────
class _ProductCard(QtWidgets.QFrame):
    """
    A single clickable product card showing a thumbnail and product name.

    :signal clicked: Emits the product dict when the card is left-clicked.
    """

    clicked = Signal(dict)

    _CARD_W = THUMB_PX + 24
    _CARD_H = THUMB_PX + 46

    def __init__(self, product, parent=None):
        super().__init__(parent)
        self.product  = product
        self._selected = False
        self._pix      = None

        self.setFixedSize(self._CARD_W, self._CARD_H)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._set_style(False)

        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        lay.setSpacing(3)

        # Thumbnail label
        self._img = QtWidgets.QLabel()
        self._img.setFixedSize(THUMB_PX, THUMB_PX)
        self._img.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._img.setStyleSheet("background:#333; border-radius:3px;")
        self._draw_placeholder()
        lay.addWidget(self._img)

        # Name label (two lines max)
        self._lbl = QtWidgets.QLabel(product["name"])
        self._lbl.setWordWrap(True)
        self._lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lbl.setFixedHeight(36)
        self._lbl.setStyleSheet(
            f"color:{C['text']};font-size:10px;background:transparent;"
        )
        lay.addWidget(self._lbl)

    # ── public ──────────────────────────────────────────────────────────────
    def load_thumb(self, img_bytes):
        """
        Display thumbnail from raw image bytes.

        :param img_bytes: JPEG or PNG bytes.
        """
        pix = QtGui.QPixmap()
        pix.loadFromData(img_bytes)
        if not pix.isNull():
            pix = pix.scaled(
                THUMB_PX, THUMB_PX,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            self._img.setPixmap(pix)
            self._pix = pix

    def set_selected(self, state):
        """
        Toggle card selection highlight.

        :param state: ``True`` to highlight, ``False`` to clear.
        """
        self._selected = state
        self._set_style(state)

    # ── internal ────────────────────────────────────────────────────────────
    def _draw_placeholder(self):
        pix = QtGui.QPixmap(THUMB_PX, THUMB_PX)
        pix.fill(QtGui.QColor("#333333"))
        p = QtGui.QPainter(pix)
        p.setPen(QtGui.QColor(C["muted"]))
        p.setFont(QtGui.QFont("Arial", 8))
        p.drawText(pix.rect(), Qt.AlignmentFlag.AlignCenter, "loading…")
        p.end()
        self._img.setPixmap(pix)

    def _set_style(self, sel):
        bdr = C["accent"] if sel else C["bg3"]
        bg  = C["sel"]    if sel else C["card"]
        self.setStyleSheet(
            f"QFrame{{background:{bg};border:1px solid {bdr};border-radius:5px;}}"
        )

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.product)
        super().mousePressEvent(event)


# ─────────────────────────────────────────────────────────────────────────────
# Main UI
# ─────────────────────────────────────────────────────────────────────────────
class ab_IkeaBrowserUI(_AbClickAway, QtWidgets.QWidget):
    """
    IKEA Browser main window.

    Frameless, draggable AB_UI-standard window.
    Remembers last position via ``optionVar``.
    """

    def __init__(self, parent=None):
        super().__init__(parent or _main_win())
        self.setWindowTitle(TOOL_NAME)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window
        )
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedSize(WIN_W, WIN_H)

        self._drag_pos    = None
        self._cards       = {}     # itemNo → _ProductCard
        self._selected    = None   # currently selected product dict
        self._s_worker    = None   # SearchWorker
        self._t_worker    = None   # ThumbWorker
        self._m_worker    = None   # ModelWorker

        self._build()
        self._style()
        self._restore_pos()

    # ══════════════════════════════════════════════════════════════════════
    #  UI construction
    # ══════════════════════════════════════════════════════════════════════
    def _build(self):
        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(self._w_header())
        root.addWidget(self._w_search_bar())
        root.addWidget(self._w_divider())
        root.addWidget(self._w_results(), stretch=1)
        root.addWidget(self._w_divider())
        root.addWidget(self._w_bottom())
        root.addWidget(self._w_status())

    # ── Header ─────────────────────────────────────────────────────────────
    def _w_header(self):
        w = QtWidgets.QWidget()
        w.setFixedHeight(30)
        w.setObjectName("hdr")
        h = QtWidgets.QHBoxLayout(w)
        h.setContentsMargins(10, 0, 6, 0)
        h.setSpacing(4)

        ico = QtWidgets.QLabel("🛋")
        ico.setStyleSheet("font-size:15px;background:transparent;")

        title = QtWidgets.QLabel(TOOL_NAME)
        title.setObjectName("ttl")

        h.addWidget(ico)
        h.addWidget(title)
        h.addStretch()

        # ? help button
        self._help_btn = QtWidgets.QPushButton("?")
        self._help_btn.setFixedSize(20, 20)
        self._help_btn.setObjectName("btn_help")
        self._help_btn.setToolTip("Help")
        self._help_btn.clicked.connect(self._show_help)

        # ✕ close button
        x_btn = QtWidgets.QPushButton("✕")
        x_btn.setFixedSize(20, 20)
        x_btn.setObjectName("btn_close")
        x_btn.clicked.connect(self.close)

        h.addWidget(self._help_btn)
        h.addWidget(x_btn)
        return w

    # ── Search bar ─────────────────────────────────────────────────────────
    def _w_search_bar(self):
        w = QtWidgets.QWidget()
        w.setFixedHeight(38)
        h = QtWidgets.QHBoxLayout(w)
        h.setContentsMargins(8, 4, 8, 4)
        h.setSpacing(6)

        lbl = lambda t: QtWidgets.QLabel(t)  # noqa: E731

        h.addWidget(lbl("Country:"))
        self._inp_country = QtWidgets.QLineEdit(DEFAULT_COUNTRY)
        self._inp_country.setFixedWidth(38)
        self._inp_country.setToolTip("ISO country code  (e.g. us, gb, de, fr, au)")
        h.addWidget(self._inp_country)

        h.addWidget(lbl("Lang:"))
        self._inp_lang = QtWidgets.QLineEdit(DEFAULT_LANGUAGE)
        self._inp_lang.setFixedWidth(32)
        self._inp_lang.setToolTip("ISO language code  (e.g. en, fr, de, es)")
        h.addWidget(self._inp_lang)

        self._inp_search = QtWidgets.QLineEdit()
        self._inp_search.setPlaceholderText(
            "Search IKEA  (e.g. Billy, Kallax, POÄNG, sofa)…"
        )
        self._inp_search.setFixedHeight(24)
        self._inp_search.returnPressed.connect(self._do_search)
        h.addWidget(self._inp_search, stretch=1)

        self._btn_search = QtWidgets.QPushButton("Search")
        self._btn_search.setFixedSize(62, 24)
        self._btn_search.setObjectName("btn_accent")
        self._btn_search.clicked.connect(self._do_search)
        h.addWidget(self._btn_search)

        return w

    # ── Results area ───────────────────────────────────────────────────────
    def _w_results(self):
        """
        A container that shows either an empty-state label
        or a scrollable product grid.
        """
        self._results_container = QtWidgets.QWidget()
        vlay = QtWidgets.QVBoxLayout(self._results_container)
        vlay.setContentsMargins(0, 0, 0, 0)
        vlay.setSpacing(0)

        # ── Empty / status label ──
        self._empty_lbl = QtWidgets.QLabel("Search for IKEA furniture above")
        self._empty_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_lbl.setStyleSheet(
            f"color:{C['muted']};font-size:13px;background:transparent;"
        )
        vlay.addWidget(self._empty_lbl, stretch=1)

        # ── Scroll + grid ──
        self._scroll = QtWidgets.QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self._scroll.setStyleSheet("QScrollArea{border:none;background:transparent;}")
        self._scroll.hide()

        self._grid_w = QtWidgets.QWidget()
        self._grid_w.setStyleSheet(f"background:{C['bg']};")
        self._grid   = QtWidgets.QGridLayout(self._grid_w)
        self._grid.setContentsMargins(10, 10, 10, 10)
        self._grid.setSpacing(8)
        self._grid.setAlignment(
            Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft
        )
        self._scroll.setWidget(self._grid_w)

        vlay.addWidget(self._scroll, stretch=1)
        return self._results_container

    # ── Bottom detail panel ────────────────────────────────────────────────
    def _w_bottom(self):
        self._bottom = QtWidgets.QWidget()
        self._bottom.setFixedHeight(96)
        self._bottom.setObjectName("btm")
        h = QtWidgets.QHBoxLayout(self._bottom)
        h.setContentsMargins(10, 8, 10, 8)
        h.setSpacing(10)

        # Thumbnail preview
        self._dtl_thumb = QtWidgets.QLabel()
        self._dtl_thumb.setFixedSize(76, 76)
        self._dtl_thumb.setStyleSheet("background:#333;border-radius:4px;")
        self._dtl_thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        h.addWidget(self._dtl_thumb)

        # Text block
        info = QtWidgets.QVBoxLayout()
        info.setSpacing(1)
        self._dtl_name = QtWidgets.QLabel("Select a product")
        self._dtl_name.setStyleSheet(
            f"color:{C['text']};font-size:12px;font-weight:bold;background:transparent;"
        )
        self._dtl_type = QtWidgets.QLabel("")
        self._dtl_type.setStyleSheet(
            f"color:{C['muted']};font-size:11px;background:transparent;"
        )
        self._dtl_item = QtWidgets.QLabel("")
        self._dtl_item.setStyleSheet(
            f"color:{C['muted']};font-size:10px;background:transparent;"
        )
        info.addWidget(self._dtl_name)
        info.addWidget(self._dtl_type)
        info.addWidget(self._dtl_item)
        info.addStretch()
        h.addLayout(info, stretch=1)

        # Action buttons
        btns = QtWidgets.QVBoxLayout()
        btns.setSpacing(5)

        self._btn_import = QtWidgets.QPushButton("⬇  Import 3D Model")
        self._btn_import.setFixedHeight(30)
        self._btn_import.setObjectName("btn_import")
        self._btn_import.setEnabled(False)
        self._btn_import.setToolTip(
            "Download and import GLB model into the current Maya scene"
        )
        self._btn_import.clicked.connect(self._do_import)

        self._btn_web = QtWidgets.QPushButton("🌐  Open on IKEA.com")
        self._btn_web.setFixedHeight(22)
        self._btn_web.setObjectName("btn_web")
        self._btn_web.setEnabled(False)
        self._btn_web.clicked.connect(self._open_web)

        btns.addWidget(self._btn_import)
        btns.addWidget(self._btn_web)
        btns.addStretch()
        h.addLayout(btns)

        return self._bottom

    # ── Status bar ─────────────────────────────────────────────────────────
    def _w_status(self):
        self._status = QtWidgets.QLabel("Ready")
        self._status.setFixedHeight(18)
        self._status.setStyleSheet(
            f"color:{C['muted']};font-size:10px;padding:0 10px;"
            f"background:{C['bg2']};"
        )
        return self._status

    @staticmethod
    def _w_divider():
        ln = QtWidgets.QFrame()
        ln.setFrameShape(QtWidgets.QFrame.Shape.HLine)
        ln.setFixedHeight(1)
        ln.setStyleSheet(f"background:{C['bg2']};border:none;")
        return ln

    # ══════════════════════════════════════════════════════════════════════
    #  Stylesheet
    # ══════════════════════════════════════════════════════════════════════
    def _style(self):
        self.setStyleSheet(f"""
        QWidget {{
            background:{C['bg']}; color:{C['text']};
            font-family:'Segoe UI',Arial,sans-serif; font-size:12px;
        }}
        QWidget#hdr {{ background:{C['bg2']}; }}
        QWidget#btm {{ background:{C['bg2']}; }}
        QLabel#ttl  {{
            font-size:13px; font-weight:bold;
            color:{C['text']}; background:transparent;
        }}
        QPushButton#btn_help {{
            background:{C['accent']}; color:white;
            border-radius:10px; font-size:11px; font-weight:bold;
            border:none; padding:0;
        }}
        QPushButton#btn_help:hover {{ background:{C['accentH']}; }}
        QPushButton#btn_close {{
            background:{C['err']}; color:white;
            border-radius:10px; font-size:10px; border:none; padding:0;
        }}
        QPushButton#btn_close:hover {{ background:#E05A56; }}
        QLineEdit {{
            background:{C['bg3']}; border:1px solid {C['bg3']};
            border-radius:3px; padding:2px 5px;
            color:{C['text']}; font-size:11px;
        }}
        QLineEdit:focus {{ border:1px solid {C['accent']}; }}
        QPushButton#btn_accent {{
            background:{C['accent']}; color:white;
            border-radius:3px; font-size:11px; font-weight:bold; border:none;
        }}
        QPushButton#btn_accent:hover  {{ background:{C['accentH']}; }}
        QPushButton#btn_accent:disabled {{
            background:{C['bg3']}; color:{C['muted']};
        }}
        QPushButton#btn_import {{
            background:{C['ok']}; color:white;
            border-radius:4px; font-size:11px; font-weight:bold; border:none;
        }}
        QPushButton#btn_import:hover    {{ background:#4CAE4C; }}
        QPushButton#btn_import:disabled {{
            background:{C['bg3']}; color:{C['muted']};
        }}
        QPushButton#btn_web {{
            background:{C['bg3']}; color:{C['text']};
            border-radius:3px; font-size:10px; border:none;
        }}
        QPushButton#btn_web:hover    {{ background:{C['accent']}; color:white; }}
        QPushButton#btn_web:disabled {{ color:{C['muted']}; }}
        QScrollBar:vertical {{
            background:{C['bg2']}; width:8px; margin:0;
        }}
        QScrollBar::handle:vertical {{
            background:{C['bg3']}; border-radius:4px; min-height:20px;
        }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height:0; }}
        QToolTip {{
            background:{C['bg']}; color:{C['text']};
            border:1px solid {C['accent']}; border-radius:3px; padding:4px;
        }}
        """)

    # ══════════════════════════════════════════════════════════════════════
    #  Search
    # ══════════════════════════════════════════════════════════════════════
    def _do_search(self):
        query = self._inp_search.text().strip()
        if not query:
            return

        ctry = self._inp_country.text().strip().lower() or DEFAULT_COUNTRY
        lang = self._inp_lang.text().strip().lower()    or DEFAULT_LANGUAGE

        self._btn_search.setEnabled(False)
        self._btn_search.setText("…")
        self._clear_results()
        self._show_empty("Searching…")
        self._set_status(f"Searching for '{query}'…")

        self._s_worker = _SearchWorker(ctry, lang, query)
        self._s_worker.results_ready.connect(self._on_results)
        self._s_worker.error.connect(self._on_search_err)
        self._s_worker.start()

    def _on_results(self, products):
        self._btn_search.setEnabled(True)
        self._btn_search.setText("Search")

        if not products:
            self._set_status("No products found.")
            self._show_empty("No results — try a different search term")
            return

        self._set_status(f"{len(products)} products found  —  loading thumbnails…")
        self._populate_grid(products)

        # Kick off thumbnail downloads
        self._t_worker = _ThumbWorker(products)
        self._t_worker.thumb_ready.connect(self._on_thumb)
        self._t_worker.done.connect(
            lambda: self._set_status(f"{len(products)} products loaded.")
        )
        self._t_worker.start()

    def _on_search_err(self, msg):
        self._btn_search.setEnabled(True)
        self._btn_search.setText("Search")
        self._show_empty(f"Search error:\n{msg}")
        self._set_status(f"Error: {msg}")

    # ══════════════════════════════════════════════════════════════════════
    #  Grid management
    # ══════════════════════════════════════════════════════════════════════
    def _clear_results(self):
        """Remove all cards; deselect everything."""
        self._cards.clear()
        self._selected = None
        self._btn_import.setEnabled(False)
        self._btn_web.setEnabled(False)
        self._dtl_name.setText("Select a product")
        self._dtl_type.setText("")
        self._dtl_item.setText("")
        self._dtl_thumb.clear()

        # Remove widgets from grid
        while self._grid.count():
            item = self._grid.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

    def _show_empty(self, msg):
        """Show the empty-state label, hide the scroll area."""
        self._empty_lbl.setText(msg)
        self._scroll.hide()
        self._empty_lbl.show()

    def _populate_grid(self, products):
        """Build the card grid and show the scroll area."""
        self._empty_lbl.hide()
        self._scroll.show()

        card_w = _ProductCard._CARD_W + self._grid.spacing()
        avail  = WIN_W - 22
        n_cols = max(1, avail // card_w)

        for idx, prod in enumerate(products):
            card = _ProductCard(prod)
            card.clicked.connect(self._on_card_click)
            self._cards[prod["itemNo"]] = card
            self._grid.addWidget(card, idx // n_cols, idx % n_cols)

    def _on_thumb(self, item_no, data):
        card = self._cards.get(item_no)
        if card:
            card.load_thumb(data)

    # ══════════════════════════════════════════════════════════════════════
    #  Selection
    # ══════════════════════════════════════════════════════════════════════
    def _on_card_click(self, product):
        # Deselect old
        if self._selected:
            old = self._cards.get(self._selected["itemNo"])
            if old:
                old.set_selected(False)

        self._selected = product
        card = self._cards.get(product["itemNo"])
        if card:
            card.set_selected(True)

        # Update detail panel
        self._dtl_name.setText(product["name"])
        self._dtl_type.setText(product.get("typeName", ""))
        ino = product["itemNo"]
        fmt = (f"{ino[:3]}.{ino[3:6]}.{ino[6:8]}"
               if len(ino) == 8 else ino)
        self._dtl_item.setText(f"Item no: {fmt}")

        if card and card._pix:
            pix = card._pix.scaled(
                76, 76,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            self._dtl_thumb.setPixmap(pix)
        else:
            self._dtl_thumb.clear()

        self._btn_import.setEnabled(True)
        self._btn_web.setEnabled(bool(product.get("pipUrl")))

    # ══════════════════════════════════════════════════════════════════════
    #  Import
    # ══════════════════════════════════════════════════════════════════════
    def _do_import(self):
        if not self._selected:
            return
        ctry = self._inp_country.text().strip().lower() or DEFAULT_COUNTRY
        lang = self._inp_lang.text().strip().lower()    or DEFAULT_LANGUAGE

        self._btn_import.setEnabled(False)
        self._btn_import.setText("Downloading…")

        self._m_worker = _ModelWorker(
            ctry, lang,
            self._selected["itemNo"],
            self._selected["name"],
        )
        self._m_worker.progress.connect(self._set_status)
        self._m_worker.ready.connect(self._on_model_ready)
        self._m_worker.error.connect(self._on_model_err)
        self._m_worker.start()

    def _on_model_ready(self, glb_path):
        self._btn_import.setEnabled(True)
        self._btn_import.setText("⬇  Import 3D Model")
        self._set_status(f"Importing: {os.path.basename(glb_path)}")
        # Maya API must be called on the main thread — use QTimer.singleShot
        QtCore.QTimer.singleShot(0, lambda: self._maya_import(glb_path))

    def _maya_import(self, glb_path):
        """
        Import *glb_path* into the current Maya scene.

        Attempt order:

        1. **glTF plugin** — located via :func:`_find_gltf_plugin` which
           searches Maya's installation tree (handles non-default plugin paths).
        2. **Pure-Python GLB 2.0 parser** with optional DracoPy decoding for
           Draco-compressed models (IKEA ships KHR_draco_mesh_compression).
        3. **Clipboard + status** — copies the ``.glb`` path with a clear
           message explaining what to do.

        :param glb_path: Absolute path to the downloaded ``.glb`` file.
        """
        glb_path   = glb_path.replace("\\", "/")
        name_label = (self._selected.get("name", "product")
                      if self._selected else "product")

        # ── Attempt 1: official glTF plugin (searches install tree) ─────
        if _find_gltf_plugin():
            try:
                cmds.file(glb_path, i=True, type="glTF",
                          ignoreVersion=True,
                          mergeNamespacesOnClash=False)
                self._set_status("Imported via glTF plugin ✓")
                _msg(f"<hl>IKEA import OK</hl>  —  {name_label}")
                return
            except Exception as e1:
                print(f"[{TOOL_NAME}] glTF plugin failed: {e1}")

        # ── Attempt 2: pure-Python GLB 2.0 parser (+ DracoPy if present) ─
        try:
            prefix  = re.sub(r'[^a-zA-Z0-9]', '_', name_label)[:22]
            created = glb_import_to_maya(glb_path, name_prefix=prefix)
            n       = len(created)
            self._set_status(f"Imported {n} mesh(es) via Python parser ✓")
            _msg(f"<hl>IKEA import OK</hl>  —  {name_label}  ({n} mesh(es))")
            return
        except Exception as e2:
            print(f"[{TOOL_NAME}] Python GLB parser failed: {e2}")
            # Diagnose Draco and show install dialog
            try:
                _gj, _ = _glb_parse(glb_path)
                if _glb_uses_draco(_gj):
                    self._show_draco_dialog(glb_path, name_label)
                    return
            except Exception:
                pass

        # ── Fallback: copy path to clipboard ────────────────────────────
        QtWidgets.QApplication.clipboard().setText(glb_path)
        self._set_status("Import unavailable — GLB path copied to clipboard")
        _msg(
            "<hl>GLB path copied</hl>  —  use File \u203a Import to load manually",
            6000,
        )

    def _show_draco_dialog(self, glb_path, name_label):
        """
        Show a dialog explaining Draco compression and offering auto-install.

        Presents an **Install DracoPy** button that pip-installs in the
        background, then retries the mesh import automatically on success.

        :param glb_path: Path to the already-downloaded ``.glb`` file.
        :param name_label: Product name for display.
        """
        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle("Draco Compression Detected")
        dlg.setModal(True)
        dlg.setFixedSize(430, 310)
        dlg.setStyleSheet(f"""
            QDialog  {{ background:{C['bg']};  color:{C['text']}; }}
            QLabel   {{ background:transparent; }}
            QTextEdit {{
                background:{C['bg2']}; color:{C['text']};
                border:1px solid {C['bg3']}; border-radius:3px;
                font-size:10px; font-family:monospace;
            }}
            QPushButton {{
                border-radius:4px; font-size:11px; font-weight:bold; border:none;
                padding: 4px 10px;
            }}
        """)

        pos = self.mapToGlobal(self.rect().center())
        dlg.move(pos.x() - dlg.width() // 2, pos.y() - dlg.height() // 2)

        lay = QtWidgets.QVBoxLayout(dlg)
        lay.setContentsMargins(16, 14, 16, 12)
        lay.setSpacing(8)

        # Info text
        info = QtWidgets.QLabel(
            f"<b>IKEA models use Draco mesh compression</b> "
            f"(KHR_draco_mesh_compression).<br>"
            f"Maya's standard FBX/GLB path can't decode this.<br><br>"
            f"<b>Auto-fix:</b> install <tt>DracoPy</tt> — a one-time pip "
            f"install inside Maya's Python environment.<br>"
            f"After installing, the import retries automatically."
        )
        info.setWordWrap(True)
        info.setStyleSheet("font-size:11px;")
        lay.addWidget(info)

        # Log output area
        self._draco_log = QtWidgets.QTextEdit()
        self._draco_log.setReadOnly(True)
        self._draco_log.setFixedHeight(80)
        self._draco_log.setPlaceholderText("pip output will appear here…")
        lay.addWidget(self._draco_log)

        # Status label
        self._draco_status_lbl = QtWidgets.QLabel("Ready.")
        self._draco_status_lbl.setStyleSheet(
            f"color:{C['muted']}; font-size:10px;"
        )
        lay.addWidget(self._draco_status_lbl)

        # Buttons row
        btn_row = QtWidgets.QHBoxLayout()
        btn_row.setSpacing(8)

        _STYLE_BTN_OK  = (f"background:{C['ok']};     color:white; border-radius:4px;"
                         f"font-size:11px; font-weight:bold; border:none; padding:4px 10px;")
        _STYLE_BTN_ACC = (f"background:{C['accent']}; color:white; border-radius:4px;"
                         f"font-size:11px; font-weight:bold; border:none; padding:4px 10px;")
        _STYLE_BTN_DIM = (f"background:{C['bg3']};    color:{C['muted']}; border-radius:4px;"
                         f"font-size:11px; font-weight:bold; border:none; padding:4px 10px;")
        _STYLE_BTN_NEU = (f"background:{C['bg3']};    color:{C['text']};  border-radius:4px;"
                         f"font-size:11px; font-weight:bold; border:none; padding:4px 10px;")

        install_btn = QtWidgets.QPushButton("⬇  Install DracoPy")
        install_btn.setStyleSheet(_STYLE_BTN_OK)
        install_btn.setFixedHeight(30)

        retry_btn = QtWidgets.QPushButton("↺  Retry Import")
        retry_btn.setStyleSheet(_STYLE_BTN_DIM)   # greyed out until install done
        retry_btn.setFixedHeight(30)
        retry_btn.setEnabled(False)

        close_btn = QtWidgets.QPushButton("Close")
        close_btn.setStyleSheet(_STYLE_BTN_NEU)
        close_btn.setFixedHeight(30)
        close_btn.clicked.connect(dlg.close)

        btn_row.addWidget(install_btn)
        btn_row.addWidget(retry_btn)
        btn_row.addStretch()
        btn_row.addWidget(close_btn)
        lay.addLayout(btn_row)

        # ── Wire up workers ─────────────────────────────────────────────
        self._draco_worker = None

        def _do_install():
            install_btn.setEnabled(False)
            retry_btn.setEnabled(False)
            self._draco_log.clear()
            self._draco_worker = _DracoInstallWorker()
            self._draco_worker.progress.connect(
                lambda m: self._draco_status_lbl.setText(m)
            )
            self._draco_worker.log_line.connect(
                lambda l: self._draco_log.append(l)
            )
            self._draco_worker.done.connect(
                lambda ok: _on_install_done(ok)
            )
            self._draco_worker.start()

        def _on_install_done(ok):
            if ok:
                # Add the install target to sys.path so DracoPy is importable
                import sys as _sys
                target = _DracoInstallWorker._INSTALL_TARGET
                if target not in _sys.path:
                    _sys.path.insert(0, target)
                    print(f"[{TOOL_NAME}] Added '{target}' to sys.path")
                self._draco_status_lbl.setText(
                    "DracoPy installed ✓  — click Retry Import"
                )
                retry_btn.setEnabled(True)
                retry_btn.setStyleSheet(_STYLE_BTN_ACC)
            else:
                self._draco_status_lbl.setText(
                    "Install failed — see log above"
                )
                install_btn.setEnabled(True)
                install_btn.setStyleSheet(_STYLE_BTN_OK)

        def _do_retry():
            dlg.close()
            # Re-run the import — DracoPy should now be importable
            QtCore.QTimer.singleShot(100, lambda: self._maya_import(glb_path))

        install_btn.clicked.connect(_do_install)
        retry_btn.clicked.connect(_do_retry)

        self._set_status("Draco GLB — use the install dialog")
        dlg.exec_()

    def _on_model_err(self, msg):
        self._btn_import.setEnabled(True)
        self._btn_import.setText("⬇  Import 3D Model")
        self._set_status(f"Error: {msg}")
        _msg(f"<hl>No 3D model:</hl> {msg}", 4000)

    # ══════════════════════════════════════════════════════════════════════
    #  Web browser
    # ══════════════════════════════════════════════════════════════════════
    def _open_web(self):
        if not (self._selected and self._selected.get("pipUrl")):
            return
        url = self._selected["pipUrl"]
        if not url.startswith("http"):
            ctry = self._inp_country.text().strip().lower() or DEFAULT_COUNTRY
            lang = self._inp_lang.text().strip().lower()    or DEFAULT_LANGUAGE
            url  = f"https://www.ikea.com/{ctry}/{lang}{url}"
        webbrowser.open(url)

    # ══════════════════════════════════════════════════════════════════════
    #  Help dialog
    # ══════════════════════════════════════════════════════════════════════
    def _show_help(self):
        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle(f"{TOOL_NAME}  —  Help")
        dlg.setModal(True)
        dlg.setFixedSize(420, 420)
        dlg.setStyleSheet(f"""
            QDialog  {{ background:{C['bg']}; color:{C['text']}; }}
            QLabel   {{ background:transparent; }}
            QPushButton {{
                background:{C['accent']}; color:white;
                border-radius:4px; font-size:12px; border:none;
            }}
            QPushButton:hover {{ background:{C['accentH']}; }}
        """)

        # Position to the right of the main window
        gp = self.mapToGlobal(self.rect().topRight())
        dlg.move(gp.x() + 8, gp.y())

        lay = QtWidgets.QVBoxLayout(dlg)
        lay.setContentsMargins(18, 16, 18, 12)
        lay.setSpacing(8)

        txt = QtWidgets.QLabel(f"""
<b style="font-size:14px;">🛋 {TOOL_NAME}</b><br><br>

<b>What it does:</b><br>
Searches IKEA's online product catalog, shows product thumbnails
in a scrollable grid, and imports the furniture 3D model (GLB format)
directly into the current Maya scene with one click.<br><br>

<b>How to use:</b><br>
1. Set <b>Country</b> (e.g. <tt>us</tt>, <tt>gb</tt>, <tt>de</tt>) and
   <b>Lang</b> (e.g. <tt>en</tt>, <tt>fr</tt>)<br>
2. Type a product name and press <b>Search</b> or Enter<br>
3. Click a product card to select it<br>
4. Click <b>Import 3D Model</b> to download and place in the scene<br>
5. Use <b>Open on IKEA.com</b> to view the product page in your browser<br><br>

<b>Notes:</b><br>
• Not all products have a 3D model — import will report if none exists<br>
• Requires outbound internet access from Maya's Python environment<br>
• Downloaded GLB files are cached in the system <tt>/tmp</tt> folder<br>
• IKEA retains full copyright — for personal / previz use only<br><br>

<b>Draco compression (IKEA uses this):</b><br>
IKEA GLBs use KHR_draco_mesh_compression. Two ways to enable import:<br>
<b>Option A — DracoPy</b> (run once in Maya Script Editor):<br>
<tt>import pip; pip.main(['install','DracoPy'])</tt><br>
<b>Option B — gltfPlugin</b>: add Maya's plug-ins folder to
<tt>MAYA_PLUG_IN_PATH</tt> in <tt>Maya.env</tt>, then reload.<br><br>

<i>Created by ameneu and AI&nbsp;&nbsp;·&nbsp;&nbsp;May 2026&nbsp;&nbsp;·&nbsp;&nbsp;{TOOL_VERSION}</i>
        """)
        txt.setWordWrap(True)
        txt.setStyleSheet("font-size:11px;line-height:150%;")
        lay.addWidget(txt, stretch=1)

        close = QtWidgets.QPushButton("Close")
        close.setFixedHeight(28)
        close.clicked.connect(dlg.close)
        lay.addWidget(close)

        dlg.exec_()

    # ══════════════════════════════════════════════════════════════════════
    #  Utilities
    # ══════════════════════════════════════════════════════════════════════
    def _set_status(self, msg):
        self._status.setText(msg)

    # ── Position persistence ──────────────────────────────────────────────
    def _restore_pos(self):
        x = (cmds.optionVar(q="ab_IkeaBrowser_x")
             if cmds.optionVar(ex="ab_IkeaBrowser_x") else 520)
        y = (cmds.optionVar(q="ab_IkeaBrowser_y")
             if cmds.optionVar(ex="ab_IkeaBrowser_y") else 226)
        self.move(x, y)

    def closeEvent(self, event):
        pos = self.pos()
        cmds.optionVar(iv=("ab_IkeaBrowser_x", pos.x()))
        cmds.optionVar(iv=("ab_IkeaBrowser_y", pos.y()))
        event.accept()

    # ── Window drag ───────────────────────────────────────────────────────
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = (
                event.globalPos() - self.frameGeometry().topLeft()
            )

    def mouseMoveEvent(self, event):
        if self._drag_pos and event.buttons() == Qt.MouseButton.LeftButton:
            self.move(event.globalPos() - self._drag_pos)

    def mouseReleaseEvent(self, event):
        self._drag_pos = None


# ─────────────────────────────────────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────────────────────────────────────
def show_ui():
    """
    Launch or raise the ab_IkeaBrowser window.

    Uses a singleton guard so only one instance exists at a time.

    :returns: :class:`ab_IkeaBrowserUI` instance.
    """
    for w in QtWidgets.QApplication.topLevelWidgets():
        if isinstance(w, ab_IkeaBrowserUI):
            w.raise_()
            w.activateWindow()
            return w

    win = ab_IkeaBrowserUI()
    win.show()
    return win


# Auto-executable
if __name__ == "__main__":
    show_ui()


# ── Callable entry point ──────────────────────────────────────────────────
show = show_ui  # alias — call: import ab_ikeaBrowser_v01; ab_ikeaBrowser_v01.show()
