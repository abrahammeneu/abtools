#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_texToVtxColor_v01.py  (was ab_TexToVtxColor)
"""
ab_TexToVtxColor
================

Projects texture map data onto a **target** mesh's vertex colors by sampling
a texture image at UV coordinates.

Supports both single textures and **UDIM tile sets**.  When a UDIM path is
detected the script automatically discovers all tiles on disk, builds a tile
map, and routes each vertex UV to the correct tile using the standard formula::

    udim = 1001 + floor(U) + floor(V) * 10

Image loading strategy (in priority order):

1. **OpenImageIO (oiio)** -- Standard VFX pipeline library.  Handles all EXR
   variants (half-float, ZIP, PIZ, multi-part, deep) plus every other format.
   Available in any DCC pipeline (Maya, Houdini, Nuke, etc).

2. **Maya MImage API** -- Built into Maya.  Handles common formats natively
   but may reject compressed / half-float EXRs.

3. **Pillow (PIL)** -- Fallback for 8-bit formats.  Does NOT read EXR.
   Install with ``pip install Pillow --break-system-packages``.

Two transfer modes are available:

* **Target UVs** -- The target mesh uses its own UV layout to sample the
  texture.  Best when source and target share the same UV space.

* **Closest Point** -- Each target vertex is projected onto the source mesh.
  Barycentric interpolation of the source face UVs preserves UDIM offsets.

Usage:
    Run in Maya's Script Editor or import and call ``show_ui()``.

Requirements:
    * Maya 2024  (PySide2 / OpenMaya API 2.0)
    * OpenImageIO -- available in VFX pipelines  (recommended)
    * Pillow optional -- ``pip install Pillow --break-system-packages``

Examples:
    .. code-block:: python

        import ab_TexToVtxColor
        ab_TexToVtxColor.show_ui()

Notes:
    Script created by ameneu and Claude Sonnet 4.6
    Date: 2026-03-11
    Version: n01_006
"""

# ---------------------------------------------------------------------------
# Imports
# ---------------------------------------------------------------------------
from __future__ import print_function

import fnmatch
import os
import re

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

import maya.OpenMayaUI as omui
import maya.cmds as cmds
import maya.api.OpenMaya as om2

try:
    import OpenImageIO as _oiio
    OIIO_AVAILABLE = True
except ImportError:
    OIIO_AVAILABLE = False

try:
    from PIL import Image as _PILImage
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False


# ---------------------------------------------------------------------------
# Maya helpers
# ---------------------------------------------------------------------------

def _maya_main_window():
    ptr = omui.MQtUtil.mainWindow()
    return wrapInstance(int(ptr), QtWidgets.QWidget)


def _vp_msg(text, duration=3000):
    try:
        cmds.inViewMessage(amg=text, pos='botCenter', fade=True,
                           fst=duration, fontSize=16)
    except Exception:
        print('[ab_TexToVtxColor] %s' % text)


def _resolve_shape(node_name):
    """
    Return the first mesh shape under *node_name*.

    :param node_name: Transform or shape node.
    :type node_name: str
    :rtype: str
    :raises RuntimeError: If no mesh shape found.
    """
    if cmds.nodeType(node_name) == 'mesh':
        return node_name
    shapes = cmds.listRelatives(node_name, shapes=True,
                                 type='mesh', fullPath=True) or []
    if not shapes:
        raise RuntimeError('No mesh shape found under: %s' % node_name)
    return shapes[0]


def _dag_path(shape_name):
    sel = om2.MSelectionList()
    sel.add(shape_name)
    return sel.getDagPath(0)


def _list_uv_sets(mesh_name):
    """
    Return all UV set names on *mesh_name*.

    :param mesh_name: Transform or shape node name.
    :type mesh_name: str
    :rtype: list[str]
    """
    try:
        return cmds.polyUVSet(mesh_name, query=True, allUVSets=True) or []
    except Exception:
        return []


# ---------------------------------------------------------------------------
# Image loading  (OIIO primary → MImage → PIL fallback)
# ---------------------------------------------------------------------------

class _TexImage(object):
    """
    Thin wrapper around a flat RGBA float pixel buffer with UV sampling.

    Pixel data stored as a flat list of floats, RGBA order, row-major,
    **top-left** origin (y=0 is the topmost row).

    :param data: Flat RGBA float list, length ``width * height * 4``.
    :param width: Image width in pixels.
    :param height: Image height in pixels.
    """

    __slots__ = ('data', 'width', 'height')

    def __init__(self, data, width, height):
        self.data   = data
        self.width  = width
        self.height = height

    def sample(self, u, v, tile_mode='clamp'):
        """
        Sample the image at normalised UV coordinates.

        V is flipped: Maya UV origin is bottom-left; pixel buffers are
        top-left.

        :param u: U coordinate (0-1 within the tile).
        :param v: V coordinate (0-1 within the tile).
        :param tile_mode: ``'wrap'`` or ``'clamp'``.
        :returns: ``(r, g, b, a)`` floats in 0-1 range.
        :rtype: tuple[float, float, float, float]
        """
        w, h = self.width, self.height
        if tile_mode == 'wrap':
            u = u % 1.0
            v = v % 1.0
        else:
            u = max(0.0, min(1.0, u))
            v = max(0.0, min(1.0, v))

        px  = int(u * (w - 1))
        py  = int((1.0 - v) * (h - 1))   # flip V
        px  = max(0, min(w - 1, px))
        py  = max(0, min(h - 1, py))
        idx = (py * w + px) * 4
        return (self.data[idx], self.data[idx+1],
                self.data[idx+2], self.data[idx+3])


def _load_via_oiio(path):
    """
    Load an image using **OpenImageIO**.

    Handles all EXR variants (half-float, ZIP, PIZ, multi-part, deep),
    TIFF, PNG, JPEG, TGA and every other format used in VFX pipelines.

    :param path: Absolute path to the image file.
    :rtype: _TexImage
    :raises RuntimeError: If OIIO is unavailable or cannot open the file.
    """
    if not OIIO_AVAILABLE:
        raise RuntimeError('OpenImageIO not available.')

    inp = _oiio.ImageInput.open(path)
    if inp is None:
        raise RuntimeError(
            'OIIO could not open: %s  (%s)'
            % (path, _oiio.geterror())
        )
    try:
        spec   = inp.spec()
        w, h   = spec.width, spec.height
        nch    = spec.nchannels

        # Read as float32 — correct for EXR half, 16-bit, 32-bit
        pixels = inp.read_image(_oiio.FLOAT)
        if pixels is None:
            raise RuntimeError(
                'OIIO read_image returned None: %s' % _oiio.geterror()
            )
    finally:
        inp.close()

    # pixels is a numpy array shaped (h, w, nch) with float32 values
    # Flatten to a plain Python list in RGBA order
    flat = pixels.reshape(-1)   # h*w*nch floats

    if nch == 4:
        data = flat.tolist()
    elif nch == 3:
        # Expand RGB → RGBA
        n    = w * h
        data = []
        for i in range(n):
            base = i * 3
            data += [float(flat[base]),
                     float(flat[base+1]),
                     float(flat[base+2]),
                     1.0]
    elif nch == 1:
        # Greyscale → RGBA
        data = []
        for v in flat:
            fv = float(v)
            data += [fv, fv, fv, 1.0]
    else:
        # Take first 4 channels (e.g. multi-layer EXR)
        n    = w * h
        data = []
        for i in range(n):
            base = i * nch
            r = float(flat[base])     if nch > 0 else 0.0
            g = float(flat[base+1])   if nch > 1 else r
            b = float(flat[base+2])   if nch > 2 else r
            a = float(flat[base+3])   if nch > 3 else 1.0
            data += [r, g, b, a]

    return _TexImage(data, w, h)


def _load_via_mimage(path):
    """
    Load an image using Maya's **MImage** API.

    Used as a fallback when OIIO is unavailable.  Handles PNG, JPEG, TGA,
    and simple EXRs.  May reject compressed / half-float EXRs.

    .. note::
        Python 3 deletes ``except ... as e`` variables after the block ends.
        Error strings are therefore captured explicitly.

    :param path: Absolute path to the image file.
    :rtype: _TexImage
    :raises RuntimeError: If MImage cannot open the file.
    """
    mimg   = om2.MImage()
    err_f  = None   # captured outside except to survive Python 3 scoping
    err_b  = None

    # ── float path (EXR / HDR) ────────────────────────────────────────
    try:
        mimg.readFromFile(path, om2.MImage.kFloat)
        w, h   = mimg.getSize()
        floats = list(mimg.floatPixels())
        exp    = w * h * 4

        if len(floats) == w * h * 3:
            expanded = []
            for i in range(w * h):
                expanded += [floats[i*3], floats[i*3+1], floats[i*3+2], 1.0]
            floats = expanded
        elif len(floats) < exp:
            raise RuntimeError(
                'Unexpected float pixel count %d (expected %d)'
                % (len(floats), exp)
            )
        return _TexImage(floats, w, h)

    except Exception as _e:
        err_f = str(_e)   # save before Python 3 deletes the variable

    # ── byte path (PNG / JPEG / TGA) ──────────────────────────────────
    try:
        mimg.readFromFile(path, om2.MImage.kByte)
        w, h = mimg.getSize()
        raw  = list(mimg.pixels())
        data = [v / 255.0 for v in raw]
        exp  = w * h * 4

        if len(data) == w * h * 3:
            expanded = []
            for i in range(w * h):
                expanded += [data[i*3], data[i*3+1], data[i*3+2], 1.0]
            data = expanded
        elif len(data) < exp:
            raise RuntimeError(
                'Unexpected byte pixel count %d (expected %d)'
                % (len(data), exp)
            )
        return _TexImage(data, w, h)

    except Exception as _e:
        err_b = str(_e)

    raise RuntimeError(
        'MImage could not load "%s".\n'
        '  float: %s\n  byte : %s' % (path, err_f, err_b)
    )


def _load_via_pil(path):
    """
    Load an image using **Pillow** as a last-resort fallback.

    Does NOT support EXR.  Install with
    ``pip install Pillow --break-system-packages``.

    :param path: Absolute path to the image file.
    :rtype: _TexImage
    :raises RuntimeError: If PIL is unavailable or cannot open the file.
    """
    if not PIL_AVAILABLE:
        raise RuntimeError(
            'Pillow not available.  '
            'Install: pip install Pillow --break-system-packages'
        )
    pil  = _PILImage.open(path).convert('RGBA')
    w, h = pil.size
    raw  = list(pil.tobytes())
    data = [v / 255.0 for v in raw]
    return _TexImage(data, w, h)


def load_image(path):
    """
    Load an image trying loaders in order: **OIIO → MImage → PIL**.

    OIIO is the recommended loader in VFX pipelines and handles all EXR
    variants.  MImage and PIL are fallbacks for environments without OIIO.

    :param path: Absolute path to the image file.
    :rtype: _TexImage
    :raises RuntimeError: If no loader can open the file.
    """
    # ── 1. OpenImageIO ────────────────────────────────────────────────
    if OIIO_AVAILABLE:
        try:
            return _load_via_oiio(path)
        except Exception as e:
            print('[ab_TexToVtxColor] OIIO failed (%s), trying MImage …' % e)

    # ── 2. Maya MImage ────────────────────────────────────────────────
    try:
        return _load_via_mimage(path)
    except Exception as e:
        print('[ab_TexToVtxColor] MImage failed (%s), trying PIL …' % e)

    # ── 3. Pillow ─────────────────────────────────────────────────────
    return _load_via_pil(path)


# ---------------------------------------------------------------------------
# Texture / UDIM discovery
# ---------------------------------------------------------------------------

_UDIM_RE = re.compile(r'(\.)(1\d{3})(\.)')


def is_udim_path(path):
    """
    Return ``True`` if *path* contains a 4-digit UDIM token (1001-1099).

    :rtype: bool
    """
    return bool(_UDIM_RE.search(os.path.basename(path)))


def udim_pattern_from_path(path):
    """
    Replace the UDIM token with ``<UDIM>`` and return pattern info.

    :returns: ``(directory, display_pattern, glob_pattern)``
    :rtype: tuple[str, str, str]
    """
    directory = os.path.dirname(path)
    basename  = os.path.basename(path)
    display   = _UDIM_RE.sub(r'\1<UDIM>\3', basename)
    glob_pat  = _UDIM_RE.sub(r'\1*\3',      basename)
    return directory, display, glob_pat


def discover_udim_tiles(path):
    """
    Discover all UDIM tiles on disk matching the pattern of *path*.

    :param path: Path to any single tile.
    :type path: str
    :returns: ``{udim_number: abs_path}``
    :rtype: dict[int, str]
    :raises RuntimeError: If no tiles found.
    """
    directory, _, glob_pat = udim_pattern_from_path(path)
    tiles = {}
    try:
        entries = os.listdir(directory)
    except OSError as e:
        raise RuntimeError('Cannot list directory %s: %s' % (directory, e))
    for entry in entries:
        if fnmatch.fnmatch(entry, glob_pat):
            m = _UDIM_RE.search(entry)
            if m:
                tiles[int(m.group(2))] = os.path.join(directory, entry)
    if not tiles:
        raise RuntimeError('No tiles found in: %s' % directory)
    return tiles


def load_udim_tiles(tile_paths):
    """
    Open every tile as a :class:`_TexImage`.

    Uses :func:`load_image` (MImage primary) so EXR tiles load correctly.

    :param tile_paths: ``{udim: path}`` from :func:`discover_udim_tiles`.
    :type tile_paths: dict[int, str]
    :returns: ``{udim: _TexImage}``
    :rtype: dict[int, _TexImage]
    """
    loaded = {}
    for udim, path in sorted(tile_paths.items()):
        try:
            loaded[udim] = load_image(path)
            print('[ab_TexToVtxColor] Loaded tile %d  (%dx%d)  %s'
                  % (udim, loaded[udim].width, loaded[udim].height,
                     os.path.basename(path)))
        except Exception as e:
            print('[ab_TexToVtxColor] WARNING tile %d (%s): %s'
                  % (udim, os.path.basename(path), e))
    return loaded


def uv_to_udim(u, v):
    """
    Convert a UV coordinate to its UDIM tile number.

    ``udim = 1001 + floor(U) + floor(V) * 10``

    :rtype: int
    """
    tile_u = max(0, int(u) if u >= 0 else 0)
    tile_v = max(0, int(v) if v >= 0 else 0)
    return 1001 + tile_u + tile_v * 10


def _textures_on_mesh(mesh_name):
    """
    Return ``(file_node, path)`` tuples from the mesh shader network.

    :rtype: list[tuple[str, str]]
    """
    results = []
    shape   = _resolve_shape(mesh_name)
    sgs     = cmds.listConnections(shape, type='shadingEngine') or []
    visited = set()
    for sg in sgs:
        for node in (cmds.listHistory(sg, pruneDagObjects=True) or []):
            if cmds.nodeType(node) == 'file' and node not in visited:
                visited.add(node)
                path = cmds.getAttr('%s.fileTextureName' % node) or ''
                results.append((node, path))
    return results


# ---------------------------------------------------------------------------
# UV map builders
# ---------------------------------------------------------------------------

def _build_uv_map_own(shape_name, uv_set=None):
    """
    Build ``vertex_index -> (u, v)`` from the mesh's own UV set.

    Iterates face-vertices so that UDIM UV offsets (values > 1) are preserved.

    :param shape_name: Full-path mesh shape.
    :type shape_name: str
    :param uv_set: UV set name.  ``None`` uses the current set.
    :type uv_set: str or None
    :rtype: dict[int, tuple[float, float]]
    """
    dag    = _dag_path(shape_name)
    vtx_uv = {}
    it     = om2.MItMeshFaceVertex(dag)

    while not it.isDone():
        vid = it.vertexId()
        if vid not in vtx_uv:
            try:
                u, v = it.getUV(uv_set) if uv_set else it.getUV()
                vtx_uv[vid] = (u, v)
            except Exception:
                vtx_uv[vid] = (0.0, 0.0)
        it.next()
    return vtx_uv


def _build_uv_map_closest(source_shape, target_shape, uv_set=None):
    """
    For every target vertex project onto the source mesh and return the UV
    using **barycentric interpolation** of the source face UVs.

    Preserves UDIM offsets (``getUVAtPoint`` normalises to 0-1 and is NOT
    used here).

    :param source_shape: Full-path source mesh shape.
    :param target_shape: Full-path target mesh shape.
    :param uv_set: UV set name on the source mesh.  ``None`` = current set.
    :rtype: dict[int, tuple[float, float]]
    """
    fn_src  = om2.MFnMesh(_dag_path(source_shape))
    tgt_dag = _dag_path(target_shape)
    vtx_uv  = {}
    it      = om2.MItMeshVertex(tgt_dag)

    while not it.isDone():
        vid       = it.index()
        world_pos = it.position(om2.MSpace.kWorld)

        try:
            closest_pt, face_id = fn_src.getClosestPoint(
                world_pos, om2.MSpace.kWorld)

            face_verts = fn_src.getPolygonVertices(face_id)
            nv         = len(face_verts)

            face_uvs = []
            for local_idx in range(nv):
                try:
                    args = (face_id, local_idx, uv_set) if uv_set \
                           else (face_id, local_idx)
                    u_f, v_f = fn_src.getPolygonUV(*args)
                    face_uvs.append((u_f, v_f))
                except Exception:
                    face_uvs.append((0.0, 0.0))

            if not face_uvs:
                vtx_uv[vid] = (0.0, 0.0)
                it.next()
                continue

            positions = [fn_src.getPoint(fv, om2.MSpace.kWorld)
                         for fv in face_verts]
            weights   = [1.0 / (closest_pt.distanceTo(pt) + 1e-8)
                         for pt in positions]
            total = sum(weights)
            u_out = sum(w * uv[0] for w, uv in zip(weights, face_uvs)) / total
            v_out = sum(w * uv[1] for w, uv in zip(weights, face_uvs)) / total
            vtx_uv[vid] = (u_out, v_out)

        except Exception:
            vtx_uv[vid] = (0.0, 0.0)

        it.next()

    return vtx_uv


# ---------------------------------------------------------------------------
# UV diagnostics
# ---------------------------------------------------------------------------

def diagnose_uvs(vtx_uv, tile_images=None):
    """
    Print a UV range and tile-hit summary to the Script Editor.

    :param vtx_uv: ``{vertex_id: (u, v)}``
    :param tile_images: Loaded ``{udim: _TexImage}`` dict (optional).
    """
    if not vtx_uv:
        print('[ab_TexToVtxColor] DIAGNOSTIC: UV map is empty!')
        return

    us = [uv[0] for uv in vtx_uv.values()]
    vs = [uv[1] for uv in vtx_uv.values()]

    print('[ab_TexToVtxColor] ── UV Diagnostic ──────────────────')
    print('  Vertices sampled : %d' % len(vtx_uv))
    print('  U range          : %.4f  →  %.4f' % (min(us), max(us)))
    print('  V range          : %.4f  →  %.4f' % (min(vs), max(vs)))

    if tile_images is not None:
        tile_hits   = {}
        for u, v in vtx_uv.values():
            udim = uv_to_udim(u, v)
            tile_hits[udim] = tile_hits.get(udim, 0) + 1

        loaded = set(tile_images.keys())
        print('  Tile hits        :')
        for udim in sorted(tile_hits.keys()):
            status = 'OK' if udim in loaded else '** TILE NOT LOADED **'
            print('    UDIM %d  →  %d vertices  [%s]'
                  % (udim, tile_hits[udim], status))

        missing = sorted(set(tile_hits.keys()) - loaded)
        if missing:
            print('  !! Tiles missing (will bake black): %s' % missing)
        else:
            print('  All tiles accounted for.')
    print('[ab_TexToVtxColor] ───────────────────────────────────')


# ---------------------------------------------------------------------------
# Image sampling
# ---------------------------------------------------------------------------

def _sample_single(tex_img, u, v, tile_mode='wrap'):
    """
    Sample a :class:`_TexImage` at (u, v).

    :param tex_img: Loaded image.
    :param u: U coordinate.
    :param v: V coordinate.
    :param tile_mode: ``'wrap'`` or ``'clamp'``.
    :rtype: tuple[float, float, float, float]
    """
    return tex_img.sample(u, v, tile_mode=tile_mode)


def _sample_udim(tile_images, u, v):
    """
    Sample a UDIM tile set at (u, v).

    Routes to the correct tile using the integer part of the coordinates
    then samples the fractional part within that tile.

    :param tile_images: ``{udim: _TexImage}``
    :param u: Full UDIM U coordinate.
    :param v: Full UDIM V coordinate.
    :rtype: tuple[float, float, float, float]
    """
    udim = uv_to_udim(u, v)
    img  = tile_images.get(udim)
    if img is None:
        return 0.0, 0.0, 0.0, 1.0   # tile not loaded → black

    local_u = u - int(u)
    local_v = v - int(v)
    return img.sample(local_u, local_v, tile_mode='clamp')


# ---------------------------------------------------------------------------
# Core bake
# ---------------------------------------------------------------------------

def bake_texture_to_vertex_color(source_mesh, target_mesh,
                                  texture_path,
                                  transfer_mode='target_uvs',
                                  color_set_name='texBake',
                                  channel_mode='RGB',
                                  tile_mode='wrap',
                                  target_channel='R',
                                  udim_mode=False,
                                  uv_set=None,
                                  run_diagnostics=False,
                                  progress_cb=None):
    """
    Bake a texture (or UDIM set) onto *target_mesh* vertex colors.

    :param source_mesh: Source mesh transform.
    :param target_mesh: Target mesh transform.
    :param texture_path: Path to texture or any UDIM tile.
    :param transfer_mode: ``'target_uvs'`` or ``'closest_point'``.
    :param color_set_name: Vertex color set name.  Created if absent.
    :param channel_mode: ``'RGB'``, ``'RGBA'``, ``'R_src'``, ``'G_src'``,
        ``'B_src'``, ``'A_src'``, or ``'luma'``.
    :param tile_mode: ``'wrap'`` or ``'clamp'`` (single-texture only).
    :param target_channel: Vertex channel for single-value modes.
    :param udim_mode: ``True`` to load all UDIM tiles.
    :param uv_set: UV set name.  ``None`` = current / default.
    :param run_diagnostics: Print UV diagnostic to Script Editor.
    :param progress_cb: Optional ``callable(current, total)``.
    :returns: Number of vertices processed.
    :rtype: int
    """
    if not os.path.isfile(texture_path):
        raise RuntimeError('Texture not found: %s' % texture_path)

    src_shape = _resolve_shape(source_mesh)
    tgt_shape = _resolve_shape(target_mesh)

    # --- Load image(s) ---
    if udim_mode:
        tile_paths  = discover_udim_tiles(texture_path)
        tile_images = load_udim_tiles(tile_paths)
        single_img  = None
        print('[ab_TexToVtxColor] UDIM tiles loaded: %s'
              % sorted(tile_images.keys()))
        if not tile_images:
            raise RuntimeError(
                'No UDIM tiles could be loaded.  '
                'Check file paths and format support.'
            )
    else:
        single_img  = load_image(texture_path)
        tile_images = None
        print('[ab_TexToVtxColor] Loaded: %s  (%dx%d)'
              % (os.path.basename(texture_path),
                 single_img.width, single_img.height))

    # --- UV map ---
    print('[ab_TexToVtxColor] Building UV map  (mode: %s) …' % transfer_mode)
    if transfer_mode == 'closest_point':
        vtx_uv = _build_uv_map_closest(src_shape, tgt_shape, uv_set=uv_set)
    else:
        vtx_uv = _build_uv_map_own(tgt_shape, uv_set=uv_set)

    if run_diagnostics:
        diagnose_uvs(vtx_uv, tile_images)

    vtx_count = om2.MFnMesh(_dag_path(tgt_shape)).numVertices

    # --- Color set ---
    existing = cmds.polyColorSet(target_mesh, query=True,
                                  allColorSets=True) or []
    if color_set_name not in existing:
        cmds.polyColorSet(target_mesh, create=True,
                          colorSet=color_set_name,
                          representation='RGBA',
                          clamped=True)
    cmds.polyColorSet(target_mesh, currentColorSet=True,
                      colorSet=color_set_name)

    # --- Bake ---
    cmds.undoInfo(openChunk=True, chunkName='ab_TexToVtxColor_bake')
    try:
        for i in range(vtx_count):
            u, v = vtx_uv.get(i, (0.0, 0.0))

            if udim_mode:
                r, g, b, a = _sample_udim(tile_images, u, v)
            else:
                r, g, b, a = _sample_single(single_img, u, v,
                                             tile_mode=tile_mode)

            comp = '%s.vtx[%d]' % (target_mesh, i)

            if channel_mode == 'RGB':
                cmds.polyColorPerVertex(comp,
                                        r=r, g=g, b=b, a=1.0,
                                        colorDisplayOption=True)
            elif channel_mode == 'RGBA':
                cmds.polyColorPerVertex(comp,
                                        r=r, g=g, b=b, a=a,
                                        colorDisplayOption=True)
            else:
                val_map = {
                    'R_src': r, 'G_src': g, 'B_src': b, 'A_src': a,
                    'luma':  0.2126 * r + 0.7152 * g + 0.0722 * b,
                }
                val = val_map.get(channel_mode, r)
                cmds.polyColorPerVertex(
                    comp,
                    **{target_channel.lower(): val,
                       'colorDisplayOption': True}
                )

            if progress_cb and (i % 200 == 0 or i == vtx_count - 1):
                progress_cb(i + 1, vtx_count)

    finally:
        cmds.undoInfo(closeChunk=True)

    cmds.setAttr('%s.displayColors' % tgt_shape, 1)
    return vtx_count


# ---------------------------------------------------------------------------
# Shared palette / stylesheet
# ---------------------------------------------------------------------------

_C = {
    'bg':   '#393939',
    'bg2':  '#4A4A4A',
    'acc':  '#4D99E6',
    'hov':  '#6BB6E8',
    'ok':   '#5CB85C',
    'warn': '#F0AD4E',
    'bad':  '#D9534F',
    'txt':  '#CCCCCC',
    'dim':  '#888888',
}

_SS = """
    QWidget {{
        background-color:{bg}; color:{txt};
        font-family:'Segoe UI',Arial,sans-serif;
        font-size:12px; border-radius:8px;
    }}
    QLabel  {{ background:transparent; border:none; padding:0px; }}
    QPushButton {{
        background-color:{bg2}; color:{txt};
        border-radius:4px; padding:3px 6px;
        font-weight:bold; border:1px solid {bg2};
    }}
    QPushButton:hover  {{ border:1px solid {acc}; }}
    QPushButton:disabled {{ background-color:{bg2}; color:#555; }}
    QLineEdit, QComboBox {{
        background-color:{bg2}; border:1px solid {bg2};
        border-radius:3px; padding:3px 4px; color:{txt};
    }}
    QLineEdit:focus, QComboBox:focus {{ border:1px solid {acc}; }}
    QComboBox::drop-down {{ border:none; width:18px; }}
    QComboBox QAbstractItemView {{
        background-color:{bg2}; color:{txt};
        selection-background-color:{acc};
    }}
    QRadioButton {{ font-size:11px; spacing:5px; }}
    QRadioButton::indicator {{ width:12px; height:12px; }}
    QCheckBox {{ font-size:11px; spacing:5px; }}
    QCheckBox::indicator {{
        width:13px; height:13px; border-radius:3px;
        border:2px solid {acc}; background-color:{bg};
    }}
    QCheckBox::indicator:checked {{
        background-color:{ok}; border:2px solid {ok};
    }}
    QProgressBar {{
        background-color:{bg2}; border:1px solid {bg2};
        border-radius:3px; color:{txt}; text-align:center;
        font-size:10px; max-height:10px;
    }}
    QProgressBar::chunk {{ background-color:{acc}; border-radius:2px; }}
    QToolTip {{
        background-color:{bg}; color:{txt};
        border:1px solid {acc}; border-radius:4px; padding:4px;
    }}
""".format(**_C)


# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------

class AbTexToVtxColorUI(_AbClickAway, QtWidgets.QWidget):
    """
    ab_TexToVtxColor main window.

    Frameless drag-to-move window (AB_UI standard).
    Uses MImage for EXR/TIFF loading; PIL as optional fallback.
    """

    TITLE   = 'ab_TexToVtxColor'
    VERSION = 'n01_006'

    def __init__(self, parent=None):
        super(AbTexToVtxColorUI, self).__init__(
            parent or _maya_main_window()
        )
        self.setWindowTitle(self.TITLE)
        self.setWindowFlags(QtCore.Qt.FramelessWindowHint |
                            QtCore.Qt.Window)
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        self.setFixedSize(326, 570)
        self._drag_pos = None
        self._build()
        self.move(520, 226)

    # ------------------------------------------------------------------
    # Build
    # ------------------------------------------------------------------

    def _build(self):
        self.setStyleSheet(_SS)
        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(5)

        self._header(root)

        # ── Source ────────────────────────────────────────────────────
        self._sec(root, 'Source Mesh  (has UVs / textures)')
        src_row = QtWidgets.QHBoxLayout()
        self.src_le = self._le('source mesh …',
                                'Mesh whose UVs or shader textures '
                                'will be referenced.')
        src_row.addWidget(self.src_le)
        src_row.addWidget(self._ibtn('◈', 'Pick from selection',
                                      self._pick_src))
        root.addLayout(src_row)

        # ── Target ────────────────────────────────────────────────────
        self._sec(root, 'Target Mesh  (receives vertex color)')
        tgt_row = QtWidgets.QHBoxLayout()
        self.tgt_le = self._le('target mesh …',
                                'Mesh that will receive vertex colors.')
        tgt_row.addWidget(self.tgt_le)
        tgt_row.addWidget(self._ibtn('◈', 'Pick from selection',
                                      self._pick_tgt))
        root.addLayout(tgt_row)

        both_btn = QtWidgets.QPushButton(
            'Pick both  (first selected = source  ·  second = target)')
        both_btn.setFixedHeight(20)
        both_btn.setStyleSheet(
            'font-size:10px; color:%s; '
            'background:transparent; border:none;' % _C['dim'])
        both_btn.clicked.connect(self._pick_both)
        root.addWidget(both_btn)

        # ── UV Set ────────────────────────────────────────────────────
        uvset_row = QtWidgets.QHBoxLayout()
        uvset_lbl = QtWidgets.QLabel('UV Set:')
        uvset_lbl.setFixedWidth(48)
        self.uvset_cb = QtWidgets.QComboBox()
        self.uvset_cb.setFixedHeight(24)
        self.uvset_cb.setToolTip(
            'UV set used to sample the texture.\n'
            'For UDIM meshes, make sure this is the UDIM UV set\n'
            '(values should be > 1 in the UV Editor).\n'
            'Press ⟳ to refresh after changing meshes.')
        uvset_row.addWidget(uvset_lbl)
        uvset_row.addWidget(self.uvset_cb, 1)
        uvset_row.addWidget(self._ibtn('⟳', 'Refresh UV set list',
                                        self._refresh_uv_sets))
        root.addLayout(uvset_row)

        # ── Transfer mode ─────────────────────────────────────────────
        self._sec(root, 'Transfer Mode')
        self.rb_own = QtWidgets.QRadioButton(
            'Target UVs  —  use target\'s own UV layout')
        self.rb_cp  = QtWidgets.QRadioButton(
            'Closest Point  —  project each target vertex onto source')
        self.rb_own.setChecked(True)
        self.rb_cp.setToolTip(
            'Uses barycentric face-UV interpolation.\n'
            'Preserves UDIM offsets (getUVAtPoint is NOT used).')
        root.addWidget(self.rb_own)
        root.addWidget(self.rb_cp)

        # ── Texture ───────────────────────────────────────────────────
        self._sec(root, 'Texture')

        udim_row = QtWidgets.QHBoxLayout()
        self.udim_chk = QtWidgets.QCheckBox('UDIM tile set')
        self.udim_chk.setToolTip(
            'Pick any one tile — all matching tiles in the folder\n'
            'are discovered automatically.\n'
            'EXR tiles are loaded via Maya MImage (no Pillow needed).')
        self.udim_chk.stateChanged.connect(self._on_udim_toggled)
        self.udim_info_lbl = QtWidgets.QLabel('')
        self.udim_info_lbl.setStyleSheet(
            'color:%s; font-size:10px;' % _C['acc'])
        udim_row.addWidget(self.udim_chk)
        udim_row.addWidget(self.udim_info_lbl, 1)
        root.addLayout(udim_row)

        tex_row = QtWidgets.QHBoxLayout()
        self.tex_le = self._le(
            'image path  (any one tile for UDIM) …',
            'For UDIM: pick any one tile.\n'
            'EXR files are loaded via Maya MImage automatically.')
        self.tex_le.textChanged.connect(self._on_tex_changed)
        tex_row.addWidget(self.tex_le)
        tex_row.addWidget(self._ibtn('…', 'Browse', self._browse_tex))
        root.addLayout(tex_row)

        disc_row = QtWidgets.QHBoxLayout()
        disc_lbl = QtWidgets.QLabel('  from source:')
        disc_lbl.setStyleSheet('color:%s; font-size:11px;' % _C['dim'])
        self.disc_cb = QtWidgets.QComboBox()
        self.disc_cb.setFixedHeight(24)
        disc_row.addWidget(disc_lbl)
        disc_row.addWidget(self.disc_cb, 1)
        disc_row.addWidget(self._ibtn('⟳', 'Scan source mesh',
                                       self._scan_textures))
        disc_row.addWidget(self._ibtn('↑', 'Use this path',
                                       self._use_disc_tex))
        root.addLayout(disc_row)

        # ── Options ───────────────────────────────────────────────────
        self._sec(root, 'Options')
        g = QtWidgets.QGridLayout()
        g.setHorizontalSpacing(6)
        g.setVerticalSpacing(4)

        g.addWidget(QtWidgets.QLabel('Color Set:'), 0, 0)
        self.cs_le = QtWidgets.QLineEdit('texBake')
        self.cs_le.setFixedHeight(24)
        self.cs_le.setToolTip('Vertex color set name.  Created if absent.')
        g.addWidget(self.cs_le, 0, 1)

        g.addWidget(QtWidgets.QLabel('Channel:'), 1, 0)
        self.chan_cb = QtWidgets.QComboBox()
        self.chan_cb.setFixedHeight(24)
        self.chan_cb.addItems([
            'RGB  (full color)',
            'RGBA (with alpha)',
            'R channel  →  target',
            'G channel  →  target',
            'B channel  →  target',
            'A channel  →  target',
            'Luminance  →  target',
        ])
        self.chan_cb.currentIndexChanged.connect(
            lambda i: self.tch_cb.setEnabled(i >= 2))
        g.addWidget(self.chan_cb, 1, 1)

        g.addWidget(QtWidgets.QLabel('Target Ch:'), 2, 0)
        self.tch_cb = QtWidgets.QComboBox()
        self.tch_cb.setFixedHeight(24)
        self.tch_cb.addItems(['R', 'G', 'B', 'A'])
        self.tch_cb.setEnabled(False)
        g.addWidget(self.tch_cb, 2, 1)

        g.addWidget(QtWidgets.QLabel('UV Tiling:'), 3, 0)
        self.tile_cb = QtWidgets.QComboBox()
        self.tile_cb.setFixedHeight(24)
        self.tile_cb.addItems(['Wrap (tile)', 'Clamp'])
        self.tile_cb.setToolTip(
            'Single-texture mode only.  UDIM always clamps per tile.')
        g.addWidget(self.tile_cb, 3, 1)

        root.addLayout(g)

        # ── Diagnostics ───────────────────────────────────────────────
        self.diag_chk = QtWidgets.QCheckBox(
            'Print UV diagnostic to Script Editor')
        self.diag_chk.setChecked(True)
        self.diag_chk.setToolTip(
            'Shows UV range and tile hit counts.\n'
            'Essential for debugging black UDIM results.')
        root.addWidget(self.diag_chk)

        # ── Progress ──────────────────────────────────────────────────
        self.progress = QtWidgets.QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setVisible(False)
        root.addWidget(self.progress)

        # ── Bake ──────────────────────────────────────────────────────
        root.addSpacing(2)
        self.bake_btn = QtWidgets.QPushButton(
            'Bake Texture  →  Vertex Color')
        self.bake_btn.setFixedHeight(32)
        self.bake_btn.setStyleSheet("""
            QPushButton {{
                background-color:{acc}; color:white;
                font-size:13px; font-weight:bold;
                border-radius:5px; border:none;
            }}
            QPushButton:hover  {{ background-color:{hov}; }}
            QPushButton:disabled {{
                background-color:{bg2}; color:#555; border:none;
            }}
        """.format(acc=_C['acc'], hov=_C['hov'], bg2=_C['bg2']))
        self.bake_btn.clicked.connect(self._bake)
        root.addWidget(self.bake_btn)
        root.addStretch()

    # ------------------------------------------------------------------
    # Layout helpers
    # ------------------------------------------------------------------

    def _header(self, layout):
        row = QtWidgets.QHBoxLayout()
        row.setSpacing(4)
        t = QtWidgets.QLabel(self.TITLE)
        t.setStyleSheet(
            'font-size:14px; font-weight:bold; color:%s;' % _C['txt'])
        row.addWidget(t)
        row.addStretch()
        row.addWidget(self._cbtn('?', _C['acc'], _C['hov'],
                                  'Help', self._help))
        row.addWidget(self._cbtn('✕', _C['bad'], '#E86060',
                                  'Close', self.close))
        layout.addLayout(row)
        sep = QtWidgets.QFrame()
        sep.setFrameShape(QtWidgets.QFrame.HLine)
        sep.setStyleSheet(
            'background:%s; border:none; max-height:1px;' % _C['bg2'])
        layout.addWidget(sep)

    def _sec(self, layout, text):
        l = QtWidgets.QLabel(text)
        l.setStyleSheet(
            'color:%s; font-size:11px; font-weight:bold;' % _C['dim'])
        layout.addWidget(l)

    def _le(self, placeholder, tip=''):
        w = QtWidgets.QLineEdit()
        w.setPlaceholderText(placeholder)
        w.setFixedHeight(24)
        if tip:
            w.setToolTip(tip)
        return w

    def _ibtn(self, text, tip, cb):
        b = QtWidgets.QPushButton(text)
        b.setFixedSize(24, 24)
        b.setToolTip(tip)
        b.clicked.connect(cb)
        return b

    def _cbtn(self, text, color, hover, tip, cb):
        b = QtWidgets.QPushButton(text)
        b.setFixedSize(20, 20)
        b.setToolTip(tip)
        b.setStyleSheet("""
            QPushButton {{
                background-color:{c}; color:white; border-radius:10px;
                font-size:10px; font-weight:bold;
                padding:0px; border:none;
            }}
            QPushButton:hover {{ background-color:{h}; }}
        """.format(c=color, h=hover))
        b.clicked.connect(cb)
        return b

    # ------------------------------------------------------------------
    # Slots – mesh picking
    # ------------------------------------------------------------------

    def _pick_src(self):
        sel = cmds.ls(selection=True, transforms=True)
        if not sel:
            _vp_msg('<hl>Nothing selected.</hl>', 2000); return
        self.src_le.setText(sel[0])
        _vp_msg('Source: <hl>%s</hl>' % sel[0], 2000)
        self._scan_textures()
        self._refresh_uv_sets()

    def _pick_tgt(self):
        sel = cmds.ls(selection=True, transforms=True)
        if not sel:
            _vp_msg('<hl>Nothing selected.</hl>', 2000); return
        self.tgt_le.setText(sel[0])
        _vp_msg('Target: <hl>%s</hl>' % sel[0], 2000)
        self._refresh_uv_sets()

    def _pick_both(self):
        sel = cmds.ls(selection=True, transforms=True)
        if len(sel) < 2:
            _vp_msg(
                '<hl>Select exactly two meshes</hl>  '
                '(first = source  ·  second = target).', 3000); return
        self.src_le.setText(sel[0])
        self.tgt_le.setText(sel[1])
        _vp_msg('Source: <hl>%s</hl>  ·  Target: <hl>%s</hl>'
                % (sel[0], sel[1]), 3500)
        self._scan_textures()
        self._refresh_uv_sets()

    # ------------------------------------------------------------------
    # Slots – UV sets
    # ------------------------------------------------------------------

    def _refresh_uv_sets(self):
        self.uvset_cb.clear()
        self.uvset_cb.addItem('(default / current)', None)
        mesh = (self.src_le.text().strip() if self.rb_cp.isChecked()
                else self.tgt_le.text().strip())
        if not mesh:
            mesh = self.src_le.text().strip() or self.tgt_le.text().strip()
        if not mesh or not cmds.objExists(mesh):
            return
        for s in _list_uv_sets(mesh):
            self.uvset_cb.addItem(s, s)

    # ------------------------------------------------------------------
    # Slots – texture
    # ------------------------------------------------------------------

    def _on_udim_toggled(self, state):
        self.tile_cb.setEnabled(state != QtCore.Qt.Checked)
        self._refresh_udim_label()

    def _on_tex_changed(self, path):
        if is_udim_path(path):
            self.udim_chk.setChecked(True)
        self._refresh_udim_label()

    def _refresh_udim_label(self):
        path = self.tex_le.text().strip()
        if not path or not is_udim_path(path) or not self.udim_chk.isChecked():
            self.udim_info_lbl.setText('')
            return
        try:
            tiles = discover_udim_tiles(path)
            _, disp, _ = udim_pattern_from_path(path)
            self.udim_info_lbl.setText('%d tiles  (%s)' % (len(tiles), disp))
        except Exception as e:
            self.udim_info_lbl.setText('— %s' % e)

    def _scan_textures(self):
        self.disc_cb.clear()
        src = self.src_le.text().strip()
        if not src or not cmds.objExists(src):
            self.disc_cb.addItem('-- set source mesh first --', ''); return
        try:
            found = _textures_on_mesh(src)
        except Exception:
            found = []
        if not found:
            found = [
                (fn, cmds.getAttr('%s.fileTextureName' % fn) or '')
                for fn in (cmds.ls(type='file') or [])
            ]
        for node, path in found:
            tag = '  [UDIM]' if is_udim_path(path) else ''
            self.disc_cb.addItem(
                '%s   [%s]%s' % (node, os.path.basename(path), tag), path)
        if not found:
            self.disc_cb.addItem('-- no file nodes found --', '')

    def _use_disc_tex(self):
        p = self.disc_cb.currentData()
        if p:
            self.tex_le.setText(p)
        else:
            _vp_msg('No path for that entry.', 2000)

    def _browse_tex(self):
        p, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, 'Select Texture  (any tile for UDIM sets)',
            cmds.workspace(query=True, rootDirectory=True),
            'Images (*.exr *.png *.jpg *.jpeg *.tif *.tiff '
            '*.hdr *.bmp *.tga)')
        if p:
            self.tex_le.setText(p)

    # ------------------------------------------------------------------
    # Bake
    # ------------------------------------------------------------------

    def _update_progress(self, current, total):
        self.progress.setValue(int(current / max(total, 1) * 100))
        QtWidgets.QApplication.processEvents()

    def _bake(self):
        src  = self.src_le.text().strip()
        tgt  = self.tgt_le.text().strip()
        tex  = self.tex_le.text().strip()
        udim = self.udim_chk.isChecked()

        if not src:
            _vp_msg('<hl>No source mesh.</hl>', 2000); return
        if not tgt:
            _vp_msg('<hl>No target mesh.</hl>', 2000); return
        if not cmds.objExists(src):
            _vp_msg('<hl>Source not in scene: %s</hl>' % src, 2500); return
        if not cmds.objExists(tgt):
            _vp_msg('<hl>Target not in scene: %s</hl>' % tgt, 2500); return
        if not tex:
            _vp_msg('<hl>No texture path.</hl>', 2000); return
        if not os.path.isfile(tex):
            _vp_msg('<hl>File not found: %s</hl>' % tex, 2500); return

        tm    = 'closest_point' if self.rb_cp.isChecked() else 'target_uvs'
        cs    = self.cs_le.text().strip() or 'texBake'
        tile  = 'clamp' if self.tile_cb.currentIndex() == 1 else 'wrap'
        cmode = {0:'RGB', 1:'RGBA', 2:'R_src', 3:'G_src',
                 4:'B_src', 5:'A_src', 6:'luma'}[self.chan_cb.currentIndex()]
        tch       = self.tch_cb.currentText()
        diag      = self.diag_chk.isChecked()
        uv_set_v  = self.uvset_cb.currentData()

        self.bake_btn.setEnabled(False)
        self.bake_btn.setText('Baking …')
        self.progress.setValue(0)
        self.progress.setVisible(True)
        QtWidgets.QApplication.processEvents()

        try:
            n = bake_texture_to_vertex_color(
                source_mesh=src,   target_mesh=tgt,
                texture_path=tex,  transfer_mode=tm,
                color_set_name=cs, channel_mode=cmode,
                tile_mode=tile,    target_channel=tch,
                udim_mode=udim,    uv_set=uv_set_v,
                run_diagnostics=diag,
                progress_cb=self._update_progress,
            )
            self.progress.setValue(100)
            udim_note = '  <i>(UDIM)</i>' if udim else ''
            _vp_msg(
                'Baked <hl>%d</hl> verts onto "<hl>%s</hl>"%s  '
                '→ color set "<hl>%s</hl>"' % (n, tgt, udim_note, cs),
                4500)
        except Exception as e:
            _vp_msg('<hl>Error:</hl> %s' % e, 7000)
            print('[ab_TexToVtxColor] ERROR:', e)
        finally:
            self.bake_btn.setEnabled(True)
            self.bake_btn.setText('Bake Texture  →  Vertex Color')
            QtCore.QTimer.singleShot(
                1500, lambda: self.progress.setVisible(False))

    # ------------------------------------------------------------------
    # Help
    # ------------------------------------------------------------------

    def _help(self):
        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle('Help  –  ' + self.TITLE)
        dlg.setFixedSize(400, 530)
        dlg.setStyleSheet("""
            QDialog {{
                background-color:{bg}; color:{txt};
                font-family:'Segoe UI',Arial,sans-serif; font-size:12px;
            }}
            QPushButton {{
                background-color:{acc}; color:white; font-weight:bold;
                border-radius:4px; border:none; padding:4px 8px;
            }}
            QPushButton:hover {{ background-color:{hov}; }}
            QScrollArea, QScrollArea > QWidget > QWidget {{
                background-color:{bg}; border:none;
            }}
        """.format(**_C))
        pos = self.mapToGlobal(self.rect().topLeft())
        dlg.move(pos.x() + self.width() + 12, pos.y())

        lay = QtWidgets.QVBoxLayout(dlg)
        lay.setContentsMargins(18, 18, 18, 14)
        lay.setSpacing(10)

        body = QtWidgets.QLabel("""
<b style="font-size:13px;">ab_TexToVtxColor</b><br><br>

<b>What it does:</b><br>
Projects a texture (or UDIM tile set) onto a target mesh's vertex colors.
No renderer required — pure Python bake.<br><br>

<b>Image loading (priority order):</b><br>
&nbsp;1. <b>OpenImageIO</b> — handles all EXR variants (half-float, ZIP,
PIZ, multi-part).  Available in any VFX pipeline.<br>
&nbsp;2. <b>Maya MImage</b> — fallback for simple formats if OIIO is absent.<br>
&nbsp;3. <b>Pillow</b> — 8-bit formats only; does NOT read EXR.<br><br>

<b>UDIM workflow:</b><br>
&nbsp;1. Tick <b>UDIM tile set</b> (auto-detected from filename).<br>
&nbsp;2. Pick any one tile (e.g. <code>clr.1002.exr</code>).<br>
&nbsp;3. All sibling tiles in the same folder are found and loaded.<br>
&nbsp;4. Press <b>⟳</b> next to UV Set, confirm the UDIM UV set is selected
(values must be larger than 1 in the UV Editor).<br>
&nbsp;5. Enable <b>Print UV diagnostic</b> to verify tile hit counts.<br><br>

<b>Transfer modes:</b><br>
&nbsp;• <i>Target UVs</i> — target uses its own UV layout.<br>
&nbsp;• <i>Closest Point</i> — barycentric face-UV interpolation
preserves UDIM offsets.<br><br>

<b>Notes:</b><br>
• Fully undoable (Ctrl+Z).<br>
• Missing tiles bake as black — listed in the diagnostic output.<br><br>

<i>Created by ameneu and AI &nbsp;·&nbsp;
March 2026 &nbsp;·&nbsp; Version {ver}</i>
""".format(ver=self.VERSION))
        body.setWordWrap(True)
        body.setStyleSheet('font-size:12px;')

        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(body)
        scroll.setStyleSheet('border:none;')
        lay.addWidget(scroll)

        close = QtWidgets.QPushButton('Close')
        close.setFixedHeight(30)
        close.clicked.connect(dlg.close)
        lay.addWidget(close)
        dlg.exec_()

    # ------------------------------------------------------------------
    # Drag-to-move
    # ------------------------------------------------------------------

    def mousePressEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton:
            self._drag_pos = (event.globalPos()
                              - self.frameGeometry().topLeft())

    def mouseMoveEvent(self, event):
        if self._drag_pos and event.buttons() == QtCore.Qt.LeftButton:
            self.move(event.globalPos() - self._drag_pos)

    def mouseReleaseEvent(self, event):
        self._drag_pos = None


# ---------------------------------------------------------------------------
# Public launcher
# ---------------------------------------------------------------------------

_ui_instance = None


def show_ui():
    """
    Create and display the ab_TexToVtxColor window.

    :returns: The UI widget instance.
    :rtype: :class:`AbTexToVtxColorUI`
    """
    global _ui_instance
    try:
        if _ui_instance is not None:
            _ui_instance.close()
            _ui_instance.deleteLater()
    except Exception:
        pass
    _ui_instance = AbTexToVtxColorUI()
    _ui_instance.show()
    return _ui_instance


# ---------------------------------------------------------------------------
# Auto-execute
# ---------------------------------------------------------------------------

show_ui()
select -tgl m_skin vertexxxx ;
select -cl  ;
select -r sadasdasdd ;
move -r 5.136349 3.55077 39.471025 ;
select -r m_skin10 ;
select -r vertexxxx ;
select -r m_skin10 ;
// Performing AutoSave at 2026/03/11 21:03:58:
//    master file:    /studio/waho/work/ameneu/OT/centaur/centaur_v02_012_prepare_poseToInstall.ma
//    AutoSave file: /studio/wildrobot/art/01_artists/abraham_meneu/work/char/temp_/AutoBackup_2020_maya/centaur_v02_012_prepare_poseToInstall.0005.ma
select -r ponytail_block nurbsToPoly62 Z2M_0_sweep19 Z2M_0_sweep20 ;
select -d ponytail_block Z2M_0_sweep19 Z2M_0_sweep20 ;
elt;

OutlinerWindow;

autoSave -en true;
inViewMessage -smg "Hey Ab, AutoSave its ON" -pos topCenter -bkc 0x00000000 -fade;

mod_toolBox2;
import studio.maya.model.parts.ui.ui; studio.maya.model.parts.ui.ui.createWindow();
select -r sadasdasdd ;
move -r 10.979867 4.243656 41.690216 ;
select -r ponytail_block Z2M_0_sweep19 Z2M_0_sweep20 ;
// Result: lambert5SG
select -r polySurface50 polySurface41 polySurface34 mask sweep56_SYM polySurface38 polySurface39 polySurface29 polySurface46 nurbsToPoly126 polySurface35 polySurface33 polySurface32 polySurface40 polySurface36 polySurface47 polySurface43 nurbsToPoly122 polySurface45 polySurface42 nurbsToPoly128 polySurface48 polySurface44 sweep56 nurbsToPoly55 polySurface31 nurbsToPoly53 polySurface30 nurbsToPoly130 nurbsToPoly120 nurbsToPoly124 polySurface37 ;
select -d m_skin polySurface50 polySurface41 m_skin10 polySurface34 nurbsToPoly36_SYM mask vertexxxx sweep56_SYM polySurface38 polySurface39 polySurface29 polySurface46 polySurface35 polySurface33 polySurface32 polySurface40 polySurface36 polySurface47 polySurface43 polySurface45 polySurface42 polySurface48 polySurface44 nurbsToPoly38_SYM sweep56 polySurface31 polySurface30 nurbsToPoly34_SYM polySurface37 ;
select -d m_skin l_thumbnail polySurface50 polySurface41 m_skin10 polySurface34 m_belt_cush mask vertexxxx sweep56_SYM polySurface38 polySurface39 polySurface29 polySurface46 polySurface35 polySurface33 polySurface32 polySurface40 m_belt polySurface36 polySurface47 polySurface43 polySurface45 polySurface42 polySurface48 polySurface44 sweep56 polySurface31 polySurface30 nurbsToPoly34_SYM polySurface37 ;
// Result: strapSG
select -r DWA_sphere_lo ;
import studio.maya.model.uv.hub; studio.maya.model.uv.hub.mod_uvHub_callback();
INFO: script job id is 3861
|group28|group29|Fibers43
// Result: initialShadingGroup
// Result: default1
select -r m_skin11 ;
|group28|group29|Fibers43
// Result: lambert3SG
// Result: r_hand_DWPart
// Result: l_hand_DWPart2
// Result: l_hand_DWPart7
// Result: l_hand_DWPart3
// Result: l_hand_DWPart6
// Result: l_hand_DWPart4
// Result: l_hand_DWPart5
select -r ponytail_block ;
# 
# 
select -cl  ;
select -r ponytail_block ;
 polySeparate -ch 1 ponytail_blockShape;
// Result: polySurface75 polySurface76 polySurface77 polySurface78 polySurface79 polySurface80 polySurface81 polySurface82 polySurface83 polySurface84 polySurface85 polySurface86 polySurface87 polySurface88 polySurface89 polySurface90 polySurface91 polySurface92 polySurface93 polySurface94 polySurface95 polySurface96 polySurface97 polySurface98 polySurface99 polySeparate1
select -r m_skin l_thumbnail nurbsToPoly48_SYM nurbsToPoly118_SYM nurbsToPoly17_SYM nurbsToPoly119_SYM nurbsToPoly42_SYM nurbsToPoly24_SYM nurbsToPoly7_SYM nurbsToPoly36_SYM vertexxxx nurbsToPoly9_SYM nurbsToPoly52_SYM nurbsToPoly32_SYM nurbsToPoly3_SYM nurbsToPoly5_SYM nurbsToPoly26_SYM nurbsToPoly30_SYM l_pinkynail nurbsToPoly20_SYM nurbsToPoly40_SYM nurbsToPoly11_SYM nurbsToPoly44_SYM nurbsToPoly28_SYM nurbsToPoly46_SYM nurbsToPoly1_SYM nurbsToPoly38_SYM nurbsToPoly117_SYM nurbsToPoly50_SYM nurbsToPoly34_SYM nurbsToPoly18_SYM nurbsToPoly15_SYM nurbsToPoly22_SYM nurbsToPoly13_SYM ;
select -d m_skin polySurface50 polySurface41 mask vertexxxx polySurface39 polySurface33 polySurface36 ;
select -d m_skin l_thumbnail vertexxxx sadasdasdd ;
select -d m_skin vertexxxx l_pinkynail l_ringnail ;
// Result: strapSG
select -r nurbsToPoly40 m_skin nurbsToPoly20 nurbsToPoly42 nurbsToPoly7 nurbsToPoly50 nurbsToPoly34 vertexxxx nurbsToPoly5 nurbsToPoly15 nurbsToPoly3 nurbsToPoly11 nurbsToPoly1 nurbsToPoly117 nurbsToPoly30 nurbsToPoly9 nurbsToPoly28 nurbsToPoly118 nurbsToPoly48 nurbsToPoly119 nurbsToPoly13 nurbsToPoly17 nurbsToPoly46 nurbsToPoly52 nurbsToPoly36 nurbsToPoly44 nurbsToPoly18 nurbsToPoly26 nurbsToPoly38 nurbsToPoly22 nurbsToPoly24 ;
select -add m_skin nurbsToPoly20 nurbsToPoly42 nurbsToPoly34 vertexxxx nurbsToPoly30 nurbsToPoly119 nurbsToPoly46 nurbsToPoly36 nurbsToPoly44 nurbsToPoly18 nurbsToPoly38 nurbsToPoly32 nurbsToPoly22 ;
select -d m_skin vertexxxx r_ringnail r_pinkynail r_indexnail r_middlenail ;
// Result: strapSG
select -r polySurface90 polySurface76 polySurface95 polySurface85 polySurface78 polySurface92 polySurface80 polySurface77 polySurface93 polySurface91 polySurface88 polySurface94 polySurface86 polySurface89 polySurface79 polySurface87 polySurface83 polySurface84 polySurface81 polySurface82 polySurface75 polySurface97 nurbsToPoly62 polySurface96 polySurface99 polySurface98 ;
#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
ab_TexToVtxColor
================

Projects texture map data onto a **target** mesh's vertex colors by sampling
a texture image (or Maya shading node) at UV coordinates.

**Two source modes:**

* **File Texture** -- Any image file (EXR, PNG, TIFF, …) or UDIM tile set.
  Sampled via OpenImageIO → MImage → PIL in priority order.

* **Node Bake** -- Any Maya shading node with an ``outColor`` attribute:
  ramp, noise, fractal, checker, marble, cloud, and any custom network.
  Evaluated via ``colorAtPoint`` directly in Maya — no file, no renderer.

**UDIM tile sets** are supported for file textures.  The UV is routed to
the correct tile using::

    udim = 1001 + floor(U) + floor(V) * 10

**Transfer modes:**

* **Target UVs** -- Target mesh uses its own UV layout.
* **Closest Point** -- Barycentric projection from source mesh UVs; preserves
  UDIM offsets (``getUVAtPoint`` is NOT used).

Image loading priority (file mode only):

1. **OpenImageIO** -- handles all EXR variants (half-float, ZIP, PIZ, etc.).
2. **Maya MImage** -- fallback for simple formats.
3. **Pillow (PIL)** -- 8-bit fallback.  Does NOT read EXR.

Usage:
    Run in Maya's Script Editor or import and call ``show_ui()``.

Requirements:
    * Maya 2024  (PySide2 / OpenMaya API 2.0)
    * OpenImageIO -- available in VFX pipelines  (recommended for EXR)
    * Pillow optional -- ``pip install Pillow --break-system-packages``

Examples:
    .. code-block:: python

        import ab_TexToVtxColor
        ab_TexToVtxColor.show_ui()

Notes:
    Script created by ameneu and Claude Sonnet 4.6
    Date: 2026-03-11
    Version: n02_001
"""

# ---------------------------------------------------------------------------
# Imports
# ---------------------------------------------------------------------------
from __future__ import print_function

import fnmatch
import os
import re

import maya.OpenMayaUI as omui
import maya.cmds as cmds
import maya.api.OpenMaya as om2

try:
    import OpenImageIO as _oiio
    OIIO_AVAILABLE = True
except ImportError:
    OIIO_AVAILABLE = False

try:
    from PIL import Image as _PILImage
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False


# ---------------------------------------------------------------------------
# Maya helpers
# ---------------------------------------------------------------------------

def _maya_main_window():
    ptr = omui.MQtUtil.mainWindow()
    return wrapInstance(int(ptr), QtWidgets.QWidget)


def _vp_msg(text, duration=3000):
    try:
        cmds.inViewMessage(amg=text, pos='botCenter', fade=True,
                           fst=duration, fontSize=16)
    except Exception:
        print('[ab_TexToVtxColor] %s' % text)


def _resolve_shape(node_name):
    """
    Return the first mesh shape under *node_name*.

    :param node_name: Transform or shape node.
    :type node_name: str
    :rtype: str
    :raises RuntimeError: If no mesh shape found.
    """
    if cmds.nodeType(node_name) == 'mesh':
        return node_name
    shapes = cmds.listRelatives(node_name, shapes=True,
                                 type='mesh', fullPath=True) or []
    if not shapes:
        raise RuntimeError('No mesh shape found under: %s' % node_name)
    return shapes[0]


def _dag_path(shape_name):
    sel = om2.MSelectionList()
    sel.add(shape_name)
    return sel.getDagPath(0)


def _list_uv_sets(mesh_name):
    """
    Return all UV set names on *mesh_name*.

    :param mesh_name: Transform or shape node name.
    :type mesh_name: str
    :rtype: list[str]
    """
    try:
        return cmds.polyUVSet(mesh_name, query=True, allUVSets=True) or []
    except Exception:
        return []


# ---------------------------------------------------------------------------
# Image loading  (OIIO primary → MImage → PIL fallback)
# ---------------------------------------------------------------------------

class _TexImage(object):
    """
    Thin wrapper around a flat RGBA float pixel buffer with UV sampling.

    Pixel data stored as a flat list of floats, RGBA order, row-major,
    **top-left** origin (y=0 is the topmost row).

    :param data: Flat RGBA float list, length ``width * height * 4``.
    :param width: Image width in pixels.
    :param height: Image height in pixels.
    """

    __slots__ = ('data', 'width', 'height')

    def __init__(self, data, width, height):
        self.data   = data
        self.width  = width
        self.height = height

    def sample(self, u, v, tile_mode='clamp'):
        """
        Sample the image at normalised UV coordinates.

        V is flipped: Maya UV origin is bottom-left; pixel buffers are
        top-left.

        :param u: U coordinate (0-1 within the tile).
        :param v: V coordinate (0-1 within the tile).
        :param tile_mode: ``'wrap'`` or ``'clamp'``.
        :returns: ``(r, g, b, a)`` floats in 0-1 range.
        :rtype: tuple[float, float, float, float]
        """
        w, h = self.width, self.height
        if tile_mode == 'wrap':
            u = u % 1.0
            v = v % 1.0
        else:
            u = max(0.0, min(1.0, u))
            v = max(0.0, min(1.0, v))

        px  = int(u * (w - 1))
        py  = int((1.0 - v) * (h - 1))   # flip V
        px  = max(0, min(w - 1, px))
        py  = max(0, min(h - 1, py))
        idx = (py * w + px) * 4
        return (self.data[idx], self.data[idx+1],
                self.data[idx+2], self.data[idx+3])


def _load_via_oiio(path):
    """
    Load an image using **OpenImageIO**.

    Handles all EXR variants (half-float, ZIP, PIZ, multi-part, deep),
    TIFF, PNG, JPEG, TGA and every other format used in VFX pipelines.

    :param path: Absolute path to the image file.
    :rtype: _TexImage
    :raises RuntimeError: If OIIO is unavailable or cannot open the file.
    """
    if not OIIO_AVAILABLE:
        raise RuntimeError('OpenImageIO not available.')

    inp = _oiio.ImageInput.open(path)
    if inp is None:
        raise RuntimeError(
            'OIIO could not open: %s  (%s)'
            % (path, _oiio.geterror())
        )
    try:
        spec   = inp.spec()
        w, h   = spec.width, spec.height
        nch    = spec.nchannels

        # Read as float32 — correct for EXR half, 16-bit, 32-bit
        pixels = inp.read_image(_oiio.FLOAT)
        if pixels is None:
            raise RuntimeError(
                'OIIO read_image returned None: %s' % _oiio.geterror()
            )
    finally:
        inp.close()

    # pixels is a numpy array shaped (h, w, nch) with float32 values
    # Flatten to a plain Python list in RGBA order
    flat = pixels.reshape(-1)   # h*w*nch floats

    if nch == 4:
        data = flat.tolist()
    elif nch == 3:
        # Expand RGB → RGBA
        n    = w * h
        data = []
        for i in range(n):
            base = i * 3
            data += [float(flat[base]),
                     float(flat[base+1]),
                     float(flat[base+2]),
                     1.0]
    elif nch == 1:
        # Greyscale → RGBA
        data = []
        for v in flat:
            fv = float(v)
            data += [fv, fv, fv, 1.0]
    else:
        # Take first 4 channels (e.g. multi-layer EXR)
        n    = w * h
        data = []
        for i in range(n):
            base = i * nch
            r = float(flat[base])     if nch > 0 else 0.0
            g = float(flat[base+1])   if nch > 1 else r
            b = float(flat[base+2])   if nch > 2 else r
            a = float(flat[base+3])   if nch > 3 else 1.0
            data += [r, g, b, a]

    return _TexImage(data, w, h)


def _load_via_mimage(path):
    """
    Load an image using Maya's **MImage** API.

    Used as a fallback when OIIO is unavailable.  Handles PNG, JPEG, TGA,
    and simple EXRs.  May reject compressed / half-float EXRs.

    .. note::
        Python 3 deletes ``except ... as e`` variables after the block ends.
        Error strings are therefore captured explicitly.

    :param path: Absolute path to the image file.
    :rtype: _TexImage
    :raises RuntimeError: If MImage cannot open the file.
    """
    mimg   = om2.MImage()
    err_f  = None   # captured outside except to survive Python 3 scoping
    err_b  = None

    # ── float path (EXR / HDR) ────────────────────────────────────────
    try:
        mimg.readFromFile(path, om2.MImage.kFloat)
        w, h   = mimg.getSize()
        floats = list(mimg.floatPixels())
        exp    = w * h * 4

        if len(floats) == w * h * 3:
            expanded = []
            for i in range(w * h):
                expanded += [floats[i*3], floats[i*3+1], floats[i*3+2], 1.0]
            floats = expanded
        elif len(floats) < exp:
            raise RuntimeError(
                'Unexpected float pixel count %d (expected %d)'
                % (len(floats), exp)
            )
        return _TexImage(floats, w, h)

    except Exception as _e:
        err_f = str(_e)   # save before Python 3 deletes the variable

    # ── byte path (PNG / JPEG / TGA) ──────────────────────────────────
    try:
        mimg.readFromFile(path, om2.MImage.kByte)
        w, h = mimg.getSize()
        raw  = list(mimg.pixels())
        data = [v / 255.0 for v in raw]
        exp  = w * h * 4

        if len(data) == w * h * 3:
            expanded = []
            for i in range(w * h):
                expanded += [data[i*3], data[i*3+1], data[i*3+2], 1.0]
            data = expanded
        elif len(data) < exp:
            raise RuntimeError(
                'Unexpected byte pixel count %d (expected %d)'
                % (len(data), exp)
            )
        return _TexImage(data, w, h)

    except Exception as _e:
        err_b = str(_e)

    raise RuntimeError(
        'MImage could not load "%s".\n'
        '  float: %s\n  byte : %s' % (path, err_f, err_b)
    )


def _load_via_pil(path):
    """
    Load an image using **Pillow** as a last-resort fallback.

    Does NOT support EXR.  Install with
    ``pip install Pillow --break-system-packages``.

    :param path: Absolute path to the image file.
    :rtype: _TexImage
    :raises RuntimeError: If PIL is unavailable or cannot open the file.
    """
    if not PIL_AVAILABLE:
        raise RuntimeError(
            'Pillow not available.  '
            'Install: pip install Pillow --break-system-packages'
        )
    pil  = _PILImage.open(path).convert('RGBA')
    w, h = pil.size
    raw  = list(pil.tobytes())
    data = [v / 255.0 for v in raw]
    return _TexImage(data, w, h)


def load_image(path):
    """
    Load an image trying loaders in order: **OIIO → MImage → PIL**.

    OIIO is the recommended loader in VFX pipelines and handles all EXR
    variants.  MImage and PIL are fallbacks for environments without OIIO.

    :param path: Absolute path to the image file.
    :rtype: _TexImage
    :raises RuntimeError: If no loader can open the file.
    """
    # ── 1. OpenImageIO ────────────────────────────────────────────────
    if OIIO_AVAILABLE:
        try:
            return _load_via_oiio(path)
        except Exception as e:
            print('[ab_TexToVtxColor] OIIO failed (%s), trying MImage …' % e)

    # ── 2. Maya MImage ────────────────────────────────────────────────
    try:
        return _load_via_mimage(path)
    except Exception as e:
        print('[ab_TexToVtxColor] MImage failed (%s), trying PIL …' % e)

    # ── 3. Pillow ─────────────────────────────────────────────────────
    return _load_via_pil(path)


# ---------------------------------------------------------------------------
# Texture / UDIM discovery
# ---------------------------------------------------------------------------

_UDIM_RE = re.compile(r'(\.)(1\d{3})(\.)')


def is_udim_path(path):
    """
    Return ``True`` if *path* contains a 4-digit UDIM token (1001-1099).

    :rtype: bool
    """
    return bool(_UDIM_RE.search(os.path.basename(path)))


def udim_pattern_from_path(path):
    """
    Replace the UDIM token with ``<UDIM>`` and return pattern info.

    :returns: ``(directory, display_pattern, glob_pattern)``
    :rtype: tuple[str, str, str]
    """
    directory = os.path.dirname(path)
    basename  = os.path.basename(path)
    display   = _UDIM_RE.sub(r'\1<UDIM>\3', basename)
    glob_pat  = _UDIM_RE.sub(r'\1*\3',      basename)
    return directory, display, glob_pat


def discover_udim_tiles(path):
    """
    Discover all UDIM tiles on disk matching the pattern of *path*.

    :param path: Path to any single tile.
    :type path: str
    :returns: ``{udim_number: abs_path}``
    :rtype: dict[int, str]
    :raises RuntimeError: If no tiles found.
    """
    directory, _, glob_pat = udim_pattern_from_path(path)
    tiles = {}
    try:
        entries = os.listdir(directory)
    except OSError as e:
        raise RuntimeError('Cannot list directory %s: %s' % (directory, e))
    for entry in entries:
        if fnmatch.fnmatch(entry, glob_pat):
            m = _UDIM_RE.search(entry)
            if m:
                tiles[int(m.group(2))] = os.path.join(directory, entry)
    if not tiles:
        raise RuntimeError('No tiles found in: %s' % directory)
    return tiles


def load_udim_tiles(tile_paths):
    """
    Open every tile as a :class:`_TexImage`.

    Uses :func:`load_image` (MImage primary) so EXR tiles load correctly.

    :param tile_paths: ``{udim: path}`` from :func:`discover_udim_tiles`.
    :type tile_paths: dict[int, str]
    :returns: ``{udim: _TexImage}``
    :rtype: dict[int, _TexImage]
    """
    loaded = {}
    for udim, path in sorted(tile_paths.items()):
        try:
            loaded[udim] = load_image(path)
            print('[ab_TexToVtxColor] Loaded tile %d  (%dx%d)  %s'
                  % (udim, loaded[udim].width, loaded[udim].height,
                     os.path.basename(path)))
        except Exception as e:
            print('[ab_TexToVtxColor] WARNING tile %d (%s): %s'
                  % (udim, os.path.basename(path), e))
    return loaded


def uv_to_udim(u, v):
    """
    Convert a UV coordinate to its UDIM tile number.

    ``udim = 1001 + floor(U) + floor(V) * 10``

    :rtype: int
    """
    tile_u = max(0, int(u) if u >= 0 else 0)
    tile_v = max(0, int(v) if v >= 0 else 0)
    return 1001 + tile_u + tile_v * 10


# ---------------------------------------------------------------------------
# Procedural node catalogue
# ---------------------------------------------------------------------------

# All Maya node types that have outColor and can be evaluated by colorAtPoint.
# This list covers the built-in 2-D and 3-D texture nodes; any node with an
# outColor attribute that is not listed here will still be discovered via the
# fallback attribute check in _all_nodes_on_mesh().
_PROC_NODE_TYPES = frozenset({
    # 2-D
    'ramp', 'noise', 'fractal', 'bulge', 'checker', 'cloth', 'grid',
    'mountain', 'water', 'stucco',
    # 3-D
    'brownian', 'cloud', 'crater', 'granite', 'leather', 'marble',
    'rock', 'snow', 'solidFractal', 'wood', 'volumeNoise', 'fluidTexture2D',
    # Extras (Maya 2022+)
    'mandelbrot', 'mandelbrot3D',
})


def _all_nodes_on_mesh(mesh_name):
    """
    Return all texture-producing nodes on *mesh_name*'s shader network.

    Each entry is a dict with keys:

    * ``'kind'``  -- ``'file'`` or ``'proc'``
    * ``'node'``  -- Maya node name
    * ``'ntype'`` -- Maya node type string
    * ``'path'``  -- file path (file nodes only; empty string for proc)
    * ``'udim'``  -- ``True`` if path contains a UDIM token

    :param mesh_name: Transform or shape node name.
    :rtype: list[dict]
    """
    results = []
    try:
        shape = _resolve_shape(mesh_name)
    except RuntimeError:
        return results

    sgs     = cmds.listConnections(shape, type='shadingEngine') or []
    visited = set()

    for sg in sgs:
        history = cmds.listHistory(sg, pruneDagObjects=True) or []
        for node in history:
            if node in visited:
                continue
            ntype = cmds.nodeType(node)

            # ── file node ──────────────────────────────────────────────
            if ntype == 'file':
                visited.add(node)
                path = cmds.getAttr('%s.fileTextureName' % node) or ''
                results.append({
                    'kind':  'file',
                    'node':  node,
                    'ntype': ntype,
                    'path':  path,
                    'udim':  is_udim_path(path),
                })

            # ── known procedural ───────────────────────────────────────
            elif ntype in _PROC_NODE_TYPES:
                visited.add(node)
                results.append({
                    'kind':  'proc',
                    'node':  node,
                    'ntype': ntype,
                    'path':  '',
                    'udim':  False,
                })

            # ── unknown but has outColor → treat as proc ───────────────
            elif cmds.attributeQuery('outColor', node=node, exists=True):
                visited.add(node)
                results.append({
                    'kind':  'proc',
                    'node':  node,
                    'ntype': ntype,
                    'path':  '',
                    'udim':  False,
                })

    return results


# ---------------------------------------------------------------------------
# UV map builders
# ---------------------------------------------------------------------------

def _build_uv_map_own(shape_name, uv_set=None):
    """
    Build ``vertex_index -> (u, v)`` from the mesh's own UV set.

    Iterates face-vertices so that UDIM UV offsets (values > 1) are preserved.

    :param shape_name: Full-path mesh shape.
    :type shape_name: str
    :param uv_set: UV set name.  ``None`` uses the current set.
    :type uv_set: str or None
    :rtype: dict[int, tuple[float, float]]
    """
    dag    = _dag_path(shape_name)
    vtx_uv = {}
    it     = om2.MItMeshFaceVertex(dag)

    while not it.isDone():
        vid = it.vertexId()
        if vid not in vtx_uv:
            try:
                u, v = it.getUV(uv_set) if uv_set else it.getUV()
                vtx_uv[vid] = (u, v)
            except Exception:
                vtx_uv[vid] = (0.0, 0.0)
        it.next()
    return vtx_uv


def _build_uv_map_closest(source_shape, target_shape, uv_set=None):
    """
    For every target vertex project onto the source mesh and return the UV
    using **barycentric interpolation** of the source face UVs.

    Preserves UDIM offsets (``getUVAtPoint`` normalises to 0-1 and is NOT
    used here).

    :param source_shape: Full-path source mesh shape.
    :param target_shape: Full-path target mesh shape.
    :param uv_set: UV set name on the source mesh.  ``None`` = current set.
    :rtype: dict[int, tuple[float, float]]
    """
    fn_src  = om2.MFnMesh(_dag_path(source_shape))
    tgt_dag = _dag_path(target_shape)
    vtx_uv  = {}
    it      = om2.MItMeshVertex(tgt_dag)

    while not it.isDone():
        vid       = it.index()
        world_pos = it.position(om2.MSpace.kWorld)

        try:
            closest_pt, face_id = fn_src.getClosestPoint(
                world_pos, om2.MSpace.kWorld)

            face_verts = fn_src.getPolygonVertices(face_id)
            nv         = len(face_verts)

            face_uvs = []
            for local_idx in range(nv):
                try:
                    args = (face_id, local_idx, uv_set) if uv_set \
                           else (face_id, local_idx)
                    u_f, v_f = fn_src.getPolygonUV(*args)
                    face_uvs.append((u_f, v_f))
                except Exception:
                    face_uvs.append((0.0, 0.0))

            if not face_uvs:
                vtx_uv[vid] = (0.0, 0.0)
                it.next()
                continue

            positions = [fn_src.getPoint(fv, om2.MSpace.kWorld)
                         for fv in face_verts]
            weights   = [1.0 / (closest_pt.distanceTo(pt) + 1e-8)
                         for pt in positions]
            total = sum(weights)
            u_out = sum(w * uv[0] for w, uv in zip(weights, face_uvs)) / total
            v_out = sum(w * uv[1] for w, uv in zip(weights, face_uvs)) / total
            vtx_uv[vid] = (u_out, v_out)

        except Exception:
            vtx_uv[vid] = (0.0, 0.0)

        it.next()

    return vtx_uv


# ---------------------------------------------------------------------------
# UV diagnostics
# ---------------------------------------------------------------------------

def diagnose_uvs(vtx_uv, tile_images=None):
    """
    Print a UV range and tile-hit summary to the Script Editor.

    :param vtx_uv: ``{vertex_id: (u, v)}``
    :param tile_images: Loaded ``{udim: _TexImage}`` dict (optional).
    """
    if not vtx_uv:
        print('[ab_TexToVtxColor] DIAGNOSTIC: UV map is empty!')
        return

    us = [uv[0] for uv in vtx_uv.values()]
    vs = [uv[1] for uv in vtx_uv.values()]

    print('[ab_TexToVtxColor] ── UV Diagnostic ──────────────────')
    print('  Vertices sampled : %d' % len(vtx_uv))
    print('  U range          : %.4f  →  %.4f' % (min(us), max(us)))
    print('  V range          : %.4f  →  %.4f' % (min(vs), max(vs)))

    if tile_images is not None:
        tile_hits   = {}
        for u, v in vtx_uv.values():
            udim = uv_to_udim(u, v)
            tile_hits[udim] = tile_hits.get(udim, 0) + 1

        loaded = set(tile_images.keys())
        print('  Tile hits        :')
        for udim in sorted(tile_hits.keys()):
            status = 'OK' if udim in loaded else '** TILE NOT LOADED **'
            print('    UDIM %d  →  %d vertices  [%s]'
                  % (udim, tile_hits[udim], status))

        missing = sorted(set(tile_hits.keys()) - loaded)
        if missing:
            print('  !! Tiles missing (will bake black): %s' % missing)
        else:
            print('  All tiles accounted for.')
    print('[ab_TexToVtxColor] ───────────────────────────────────')


# ---------------------------------------------------------------------------
# Image sampling
# ---------------------------------------------------------------------------

def _sample_single(tex_img, u, v, tile_mode='wrap'):
    """
    Sample a :class:`_TexImage` at (u, v).

    :param tex_img: Loaded image.
    :param u: U coordinate.
    :param v: V coordinate.
    :param tile_mode: ``'wrap'`` or ``'clamp'``.
    :rtype: tuple[float, float, float, float]
    """
    return tex_img.sample(u, v, tile_mode=tile_mode)


def _sample_udim(tile_images, u, v):
    """
    Sample a UDIM tile set at (u, v).

    Routes to the correct tile using the integer part of the coordinates
    then samples the fractional part within that tile.

    :param tile_images: ``{udim: _TexImage}``
    :param u: Full UDIM U coordinate.
    :param v: Full UDIM V coordinate.
    :rtype: tuple[float, float, float, float]
    """
    udim = uv_to_udim(u, v)
    img  = tile_images.get(udim)
    if img is None:
        return 0.0, 0.0, 0.0, 1.0   # tile not loaded → black

    local_u = u - int(u)
    local_v = v - int(v)
    return img.sample(local_u, local_v, tile_mode='clamp')


# ---------------------------------------------------------------------------
# Core bake
# ---------------------------------------------------------------------------

def bake_texture_to_vertex_color(source_mesh, target_mesh,
                                  texture_path,
                                  transfer_mode='target_uvs',
                                  color_set_name='texBake',
                                  channel_mode='RGB',
                                  tile_mode='wrap',
                                  target_channel='R',
                                  udim_mode=False,
                                  uv_set=None,
                                  run_diagnostics=False,
                                  progress_cb=None):
    """
    Bake a texture (or UDIM set) onto *target_mesh* vertex colors.

    :param source_mesh: Source mesh transform.
    :param target_mesh: Target mesh transform.
    :param texture_path: Path to texture or any UDIM tile.
    :param transfer_mode: ``'target_uvs'`` or ``'closest_point'``.
    :param color_set_name: Vertex color set name.  Created if absent.
    :param channel_mode: ``'RGB'``, ``'RGBA'``, ``'R_src'``, ``'G_src'``,
        ``'B_src'``, ``'A_src'``, or ``'luma'``.
    :param tile_mode: ``'wrap'`` or ``'clamp'`` (single-texture only).
    :param target_channel: Vertex channel for single-value modes.
    :param udim_mode: ``True`` to load all UDIM tiles.
    :param uv_set: UV set name.  ``None`` = current / default.
    :param run_diagnostics: Print UV diagnostic to Script Editor.
    :param progress_cb: Optional ``callable(current, total)``.
    :returns: Number of vertices processed.
    :rtype: int
    """
    if not os.path.isfile(texture_path):
        raise RuntimeError('Texture not found: %s' % texture_path)

    src_shape = _resolve_shape(source_mesh)
    tgt_shape = _resolve_shape(target_mesh)

    # --- Load image(s) ---
    if udim_mode:
        tile_paths  = discover_udim_tiles(texture_path)
        tile_images = load_udim_tiles(tile_paths)
        single_img  = None
        print('[ab_TexToVtxColor] UDIM tiles loaded: %s'
              % sorted(tile_images.keys()))
        if not tile_images:
            raise RuntimeError(
                'No UDIM tiles could be loaded.  '
                'Check file paths and format support.'
            )
    else:
        single_img  = load_image(texture_path)
        tile_images = None
        print('[ab_TexToVtxColor] Loaded: %s  (%dx%d)'
              % (os.path.basename(texture_path),
                 single_img.width, single_img.height))

    # --- UV map ---
    print('[ab_TexToVtxColor] Building UV map  (mode: %s) …' % transfer_mode)
    if transfer_mode == 'closest_point':
        vtx_uv = _build_uv_map_closest(src_shape, tgt_shape, uv_set=uv_set)
    else:
        vtx_uv = _build_uv_map_own(tgt_shape, uv_set=uv_set)

    if run_diagnostics:
        diagnose_uvs(vtx_uv, tile_images)

    vtx_count = om2.MFnMesh(_dag_path(tgt_shape)).numVertices

    # --- Color set ---
    existing = cmds.polyColorSet(target_mesh, query=True,
                                  allColorSets=True) or []
    if color_set_name not in existing:
        cmds.polyColorSet(target_mesh, create=True,
                          colorSet=color_set_name,
                          representation='RGBA',
                          clamped=True)
    cmds.polyColorSet(target_mesh, currentColorSet=True,
                      colorSet=color_set_name)

    # --- Bake ---
    cmds.undoInfo(openChunk=True, chunkName='ab_TexToVtxColor_bake')
    try:
        for i in range(vtx_count):
            u, v = vtx_uv.get(i, (0.0, 0.0))

            if udim_mode:
                r, g, b, a = _sample_udim(tile_images, u, v)
            else:
                r, g, b, a = _sample_single(single_img, u, v,
                                             tile_mode=tile_mode)

            comp = '%s.vtx[%d]' % (target_mesh, i)

            if channel_mode == 'RGB':
                cmds.polyColorPerVertex(comp,
                                        r=r, g=g, b=b, a=1.0,
                                        colorDisplayOption=True)
            elif channel_mode == 'RGBA':
                cmds.polyColorPerVertex(comp,
                                        r=r, g=g, b=b, a=a,
                                        colorDisplayOption=True)
            else:
                val_map = {
                    'R_src': r, 'G_src': g, 'B_src': b, 'A_src': a,
                    'luma':  0.2126 * r + 0.7152 * g + 0.0722 * b,
                }
                val = val_map.get(channel_mode, r)
                cmds.polyColorPerVertex(
                    comp,
                    **{target_channel.lower(): val,
                       'colorDisplayOption': True}
                )

            if progress_cb and (i % 200 == 0 or i == vtx_count - 1):
                progress_cb(i + 1, vtx_count)

    finally:
        cmds.undoInfo(closeChunk=True)

    cmds.setAttr('%s.displayColors' % tgt_shape, 1)
    return vtx_count


# ---------------------------------------------------------------------------
# Procedural node bake  (colorAtPoint)
# ---------------------------------------------------------------------------

_CAP_CHUNK = 2000   # max UVs per colorAtPoint call (avoids MEL arg overflow)


def _sample_node_batch(node_name, u_list, v_list):
    """
    Evaluate *node_name* at every (u, v) pair via ``colorAtPoint``.

    ``colorAtPoint`` works on any Maya node that has an ``outColor``
    attribute: ramp, noise, fractal, checker, marble, or even a custom
    shader network.

    Batched in chunks of :data:`_CAP_CHUNK` to avoid MEL argument overflow
    on large meshes.

    :param node_name: Maya node with ``outColor``.
    :type node_name: str
    :param u_list: List of U coordinates.
    :type u_list: list[float]
    :param v_list: List of V coordinates.
    :type v_list: list[float]
    :returns: List of ``(r, g, b, a=1.0)`` tuples, one per UV pair.
    :rtype: list[tuple[float, float, float, float]]
    """
    results = []
    n       = len(u_list)

    for start in range(0, n, _CAP_CHUNK):
        end   = min(start + _CAP_CHUNK, n)
        u_seg = u_list[start:end]
        v_seg = v_list[start:end]

        try:
            flat = cmds.colorAtPoint(node_name,
                                     output='RGB',
                                     u=u_seg,
                                     v=v_seg) or []
        except Exception as e:
            print('[ab_TexToVtxColor] colorAtPoint error on %s: %s'
                  % (node_name, e))
            flat = [0.0] * (len(u_seg) * 3)

        seg_n = len(u_seg)
        for i in range(seg_n):
            base = i * 3
            r = flat[base]     if base     < len(flat) else 0.0
            g = flat[base + 1] if base + 1 < len(flat) else 0.0
            b = flat[base + 2] if base + 2 < len(flat) else 0.0
            results.append((r, g, b, 1.0))

    return results


def bake_node_to_vertex_color(source_mesh, target_mesh,
                               texture_node,
                               transfer_mode='target_uvs',
                               color_set_name='texBake',
                               channel_mode='RGB',
                               target_channel='R',
                               uv_set=None,
                               progress_cb=None):
    """
    Bake any Maya shading node onto *target_mesh* vertex colors.

    Uses ``colorAtPoint`` to evaluate *texture_node* at each vertex UV.
    No file on disk required — works for ramps, noise, fractal, checker,
    marble, procedural networks, and also regular file nodes.

    :param source_mesh: Source mesh transform (used for Closest Point UVs).
    :type source_mesh: str
    :param target_mesh: Target mesh transform.
    :type target_mesh: str
    :param texture_node: Maya node name with an ``outColor`` attribute.
    :type texture_node: str
    :param transfer_mode: ``'target_uvs'`` or ``'closest_point'``.
    :type transfer_mode: str
    :param color_set_name: Vertex color set name.  Created if absent.
    :type color_set_name: str
    :param channel_mode: ``'RGB'``, ``'R_src'``, ``'G_src'``, ``'B_src'``,
        or ``'luma'``.
    :type channel_mode: str
    :param target_channel: Vertex channel for single-value modes.
    :type target_channel: str
    :param uv_set: UV set name.  ``None`` = current / default.
    :type uv_set: str or None
    :param progress_cb: Optional ``callable(current, total)``.
    :type progress_cb: callable or None
    :returns: Number of vertices processed.
    :rtype: int
    :raises RuntimeError: If *texture_node* does not exist.
    """
    if not cmds.objExists(texture_node):
        raise RuntimeError('Texture node not in scene: %s' % texture_node)
    if not cmds.attributeQuery('outColor', node=texture_node, exists=True):
        raise RuntimeError(
            'Node "%s" has no outColor attribute.  '
            'Only nodes with outColor can be used for node bake.'
            % texture_node
        )

    src_shape = _resolve_shape(source_mesh)
    tgt_shape = _resolve_shape(target_mesh)

    # --- UV map ---
    print('[ab_TexToVtxColor] Building UV map  (mode: %s) …' % transfer_mode)
    if transfer_mode == 'closest_point':
        vtx_uv = _build_uv_map_closest(src_shape, tgt_shape, uv_set=uv_set)
    else:
        vtx_uv = _build_uv_map_own(tgt_shape, uv_set=uv_set)

    vtx_count = om2.MFnMesh(_dag_path(tgt_shape)).numVertices

    # --- Sample all UVs in one batched call ---
    print('[ab_TexToVtxColor] Sampling node "%s" via colorAtPoint …'
          % texture_node)
    u_list = [vtx_uv.get(i, (0.0, 0.0))[0] for i in range(vtx_count)]
    v_list = [vtx_uv.get(i, (0.0, 0.0))[1] for i in range(vtx_count)]
    samples = _sample_node_batch(texture_node, u_list, v_list)

    # --- Color set ---
    existing = cmds.polyColorSet(target_mesh, query=True,
                                  allColorSets=True) or []
    if color_set_name not in existing:
        cmds.polyColorSet(target_mesh, create=True,
                          colorSet=color_set_name,
                          representation='RGBA',
                          clamped=True)
    cmds.polyColorSet(target_mesh, currentColorSet=True,
                      colorSet=color_set_name)

    # --- Apply ---
    cmds.undoInfo(openChunk=True, chunkName='ab_TexToVtxColor_nodeBake')
    try:
        for i in range(vtx_count):
            r, g, b, a = samples[i]
            comp = '%s.vtx[%d]' % (target_mesh, i)

            if channel_mode == 'RGB':
                cmds.polyColorPerVertex(comp, r=r, g=g, b=b, a=1.0,
                                        colorDisplayOption=True)
            else:
                val_map = {
                    'R_src': r, 'G_src': g, 'B_src': b, 'A_src': a,
                    'luma':  0.2126 * r + 0.7152 * g + 0.0722 * b,
                }
                val = val_map.get(channel_mode, r)
                cmds.polyColorPerVertex(
                    comp,
                    **{target_channel.lower(): val,
                       'colorDisplayOption': True}
                )

            if progress_cb and (i % 200 == 0 or i == vtx_count - 1):
                progress_cb(i + 1, vtx_count)

    finally:
        cmds.undoInfo(closeChunk=True)

    cmds.setAttr('%s.displayColors' % tgt_shape, 1)
    print('[ab_TexToVtxColor] Node bake done — %d verts  node: %s'
          % (vtx_count, texture_node))
    return vtx_count

_C = {
    'bg':   '#393939',
    'bg2':  '#4A4A4A',
    'acc':  '#4D99E6',
    'hov':  '#6BB6E8',
    'ok':   '#5CB85C',
    'warn': '#F0AD4E',
    'bad':  '#D9534F',
    'txt':  '#CCCCCC',
    'dim':  '#888888',
}

_SS = """
    QWidget {{
        background-color:{bg}; color:{txt};
        font-family:'Segoe UI',Arial,sans-serif;
        font-size:12px; border-radius:8px;
    }}
    QLabel  {{ background:transparent; border:none; padding:0px; }}
    QPushButton {{
        background-color:{bg2}; color:{txt};
        border-radius:4px; padding:3px 6px;
        font-weight:bold; border:1px solid {bg2};
    }}
    QPushButton:hover  {{ border:1px solid {acc}; }}
    QPushButton:disabled {{ background-color:{bg2}; color:#555; }}
    QLineEdit, QComboBox {{
        background-color:{bg2}; border:1px solid {bg2};
        border-radius:3px; padding:3px 4px; color:{txt};
    }}
    QLineEdit:focus, QComboBox:focus {{ border:1px solid {acc}; }}
    QComboBox::drop-down {{ border:none; width:18px; }}
    QComboBox QAbstractItemView {{
        background-color:{bg2}; color:{txt};
        selection-background-color:{acc};
    }}
    QRadioButton {{ font-size:11px; spacing:5px; }}
    QRadioButton::indicator {{ width:12px; height:12px; }}
    QCheckBox {{ font-size:11px; spacing:5px; }}
    QCheckBox::indicator {{
        width:13px; height:13px; border-radius:3px;
        border:2px solid {acc}; background-color:{bg};
    }}
    QCheckBox::indicator:checked {{
        background-color:{ok}; border:2px solid {ok};
    }}
    QProgressBar {{
        background-color:{bg2}; border:1px solid {bg2};
        border-radius:3px; color:{txt}; text-align:center;
        font-size:10px; max-height:10px;
    }}
    QProgressBar::chunk {{ background-color:{acc}; border-radius:2px; }}
    QToolTip {{
        background-color:{bg}; color:{txt};
        border:1px solid {acc}; border-radius:4px; padding:4px;
    }}
""".format(**_C)


# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------

class AbTexToVtxColorUI(QtWidgets.QWidget):
    """
    ab_TexToVtxColor main window.

    Frameless drag-to-move window (AB_UI standard).
    Uses MImage for EXR/TIFF loading; PIL as optional fallback.
    """

    TITLE   = 'ab_TexToVtxColor'
    VERSION = 'n02_001'

    def __init__(self, parent=None):
        super(AbTexToVtxColorUI, self).__init__(
            parent or _maya_main_window()
        )
        self.setWindowTitle(self.TITLE)
        self.setWindowFlags(QtCore.Qt.FramelessWindowHint |
                            QtCore.Qt.Window)
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        self.setFixedSize(326, 570)
        self._drag_pos = None
        self._build()
        self.move(520, 226)

    # ------------------------------------------------------------------
    # Build
    # ------------------------------------------------------------------

    def _build(self):
        self.setStyleSheet(_SS)
        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(5)

        self._header(root)

        # ── Source ────────────────────────────────────────────────────
        self._sec(root, 'Source Mesh  (has UVs / textures)')
        src_row = QtWidgets.QHBoxLayout()
        self.src_le = self._le('source mesh …',
                                'Mesh whose UVs or shader textures '
                                'will be referenced.')
        src_row.addWidget(self.src_le)
        src_row.addWidget(self._ibtn('◈', 'Pick from selection',
                                      self._pick_src))
        root.addLayout(src_row)

        # ── Target ────────────────────────────────────────────────────
        self._sec(root, 'Target Mesh  (receives vertex color)')
        tgt_row = QtWidgets.QHBoxLayout()
        self.tgt_le = self._le('target mesh …',
                                'Mesh that will receive vertex colors.')
        tgt_row.addWidget(self.tgt_le)
        tgt_row.addWidget(self._ibtn('◈', 'Pick from selection',
                                      self._pick_tgt))
        root.addLayout(tgt_row)

        both_btn = QtWidgets.QPushButton(
            'Pick both  (first selected = source  ·  second = target)')
        both_btn.setFixedHeight(20)
        both_btn.setStyleSheet(
            'font-size:10px; color:%s; '
            'background:transparent; border:none;' % _C['dim'])
        both_btn.clicked.connect(self._pick_both)
        root.addWidget(both_btn)

        # ── UV Set ────────────────────────────────────────────────────
        uvset_row = QtWidgets.QHBoxLayout()
        uvset_lbl = QtWidgets.QLabel('UV Set:')
        uvset_lbl.setFixedWidth(48)
        self.uvset_cb = QtWidgets.QComboBox()
        self.uvset_cb.setFixedHeight(24)
        self.uvset_cb.setToolTip(
            'UV set used to sample the texture.\n'
            'For UDIM meshes, make sure this is the UDIM UV set\n'
            '(values should be > 1 in the UV Editor).\n'
            'Press ⟳ to refresh after changing meshes.')
        uvset_row.addWidget(uvset_lbl)
        uvset_row.addWidget(self.uvset_cb, 1)
        uvset_row.addWidget(self._ibtn('⟳', 'Refresh UV set list',
                                        self._refresh_uv_sets))
        root.addLayout(uvset_row)

        # ── Transfer mode ─────────────────────────────────────────────
        self._sec(root, 'Transfer Mode')
        self.rb_own = QtWidgets.QRadioButton(
            'Target UVs  —  use target\'s own UV layout')
        self.rb_cp  = QtWidgets.QRadioButton(
            'Closest Point  —  project each target vertex onto source')
        self.rb_own.setChecked(True)
        self.rb_cp.setToolTip(
            'Uses barycentric face-UV interpolation.\n'
            'Preserves UDIM offsets (getUVAtPoint is NOT used).')
        root.addWidget(self.rb_own)
        root.addWidget(self.rb_cp)

        # ── Texture ───────────────────────────────────────────────────
        self._sec(root, 'Texture')

        udim_row = QtWidgets.QHBoxLayout()
        self.udim_chk = QtWidgets.QCheckBox('UDIM tile set')
        self.udim_chk.setToolTip(
            'Pick any one tile — all matching tiles in the folder\n'
            'are discovered automatically.\n'
            'EXR tiles are loaded via Maya MImage (no Pillow needed).')
        self.udim_chk.stateChanged.connect(self._on_udim_toggled)
        self.udim_info_lbl = QtWidgets.QLabel('')
        self.udim_info_lbl.setStyleSheet(
            'color:%s; font-size:10px;' % _C['acc'])
        udim_row.addWidget(self.udim_chk)
        udim_row.addWidget(self.udim_info_lbl, 1)
        root.addLayout(udim_row)

        tex_row = QtWidgets.QHBoxLayout()
        self.tex_le = self._le(
            'image path  (any one tile for UDIM) …',
            'For UDIM: pick any one tile.\n'
            'EXR files are loaded via Maya MImage automatically.')
        self.tex_le.textChanged.connect(self._on_tex_changed)
        tex_row.addWidget(self.tex_le)
        tex_row.addWidget(self._ibtn('…', 'Browse', self._browse_tex))
        root.addLayout(tex_row)

        disc_row = QtWidgets.QHBoxLayout()
        disc_lbl = QtWidgets.QLabel('  from source:')
        disc_lbl.setStyleSheet('color:%s; font-size:11px;' % _C['dim'])
        self.disc_cb = QtWidgets.QComboBox()
        self.disc_cb.setFixedHeight(24)
        self.disc_cb.setToolTip(
            'File nodes are tagged [FILE] or [UDIM].\n'
            'Procedural nodes (ramp, noise, fractal …) are tagged [PROC].\n'
            '↑  copies the file path to the field above.\n'
            '⚙  bakes the selected node directly via colorAtPoint.')
        disc_row.addWidget(disc_lbl)
        disc_row.addWidget(self.disc_cb, 1)
        disc_row.addWidget(self._ibtn('⟳', 'Scan source mesh',
                                       self._scan_textures))
        disc_row.addWidget(self._ibtn('↑', 'Copy file path to texture field',
                                       self._use_disc_tex))

        # orange ⚙ button — bakes selected node directly via colorAtPoint
        self._proc_btn = QtWidgets.QPushButton('⚙')
        self._proc_btn.setFixedSize(24, 24)
        self._proc_btn.setToolTip(
            'Bake selected node directly (ramp / noise / fractal / file …)\n'
            'Uses colorAtPoint — no file path needed.')
        self._proc_btn.setStyleSheet("""
            QPushButton {{
                background-color:{warn}; color:#222;
                border-radius:4px; font-size:12px;
                font-weight:bold; border:none; padding:0px;
            }}
            QPushButton:hover {{ background-color:#F5C26A; }}
            QPushButton:disabled {{ background-color:{bg2}; color:#555; }}
        """.format(warn=_C['warn'], bg2=_C['bg2']))
        self._proc_btn.clicked.connect(self._bake_proc_node)
        disc_row.addWidget(self._proc_btn)
        root.addLayout(disc_row)

        # ── Options ───────────────────────────────────────────────────
        self._sec(root, 'Options')
        g = QtWidgets.QGridLayout()
        g.setHorizontalSpacing(6)
        g.setVerticalSpacing(4)

        g.addWidget(QtWidgets.QLabel('Color Set:'), 0, 0)
        self.cs_le = QtWidgets.QLineEdit('texBake')
        self.cs_le.setFixedHeight(24)
        self.cs_le.setToolTip('Vertex color set name.  Created if absent.')
        g.addWidget(self.cs_le, 0, 1)

        g.addWidget(QtWidgets.QLabel('Channel:'), 1, 0)
        self.chan_cb = QtWidgets.QComboBox()
        self.chan_cb.setFixedHeight(24)
        self.chan_cb.addItems([
            'RGB  (full color)',
            'RGBA (with alpha)',
            'R channel  →  target',
            'G channel  →  target',
            'B channel  →  target',
            'A channel  →  target',
            'Luminance  →  target',
        ])
        self.chan_cb.currentIndexChanged.connect(
            lambda i: self.tch_cb.setEnabled(i >= 2))
        g.addWidget(self.chan_cb, 1, 1)

        g.addWidget(QtWidgets.QLabel('Target Ch:'), 2, 0)
        self.tch_cb = QtWidgets.QComboBox()
        self.tch_cb.setFixedHeight(24)
        self.tch_cb.addItems(['R', 'G', 'B', 'A'])
        self.tch_cb.setEnabled(False)
        g.addWidget(self.tch_cb, 2, 1)

        g.addWidget(QtWidgets.QLabel('UV Tiling:'), 3, 0)
        self.tile_cb = QtWidgets.QComboBox()
        self.tile_cb.setFixedHeight(24)
        self.tile_cb.addItems(['Wrap (tile)', 'Clamp'])
        self.tile_cb.setToolTip(
            'Single-texture mode only.  UDIM always clamps per tile.')
        g.addWidget(self.tile_cb, 3, 1)

        root.addLayout(g)

        # ── Diagnostics ───────────────────────────────────────────────
        self.diag_chk = QtWidgets.QCheckBox(
            'Print UV diagnostic to Script Editor')
        self.diag_chk.setChecked(True)
        self.diag_chk.setToolTip(
            'Shows UV range and tile hit counts.\n'
            'Essential for debugging black UDIM results.')
        root.addWidget(self.diag_chk)

        # ── Progress ──────────────────────────────────────────────────
        self.progress = QtWidgets.QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setVisible(False)
        root.addWidget(self.progress)

        # ── Bake ──────────────────────────────────────────────────────
        root.addSpacing(2)
        self.bake_btn = QtWidgets.QPushButton(
            'Bake Texture  →  Vertex Color')
        self.bake_btn.setFixedHeight(32)
        self.bake_btn.setStyleSheet("""
            QPushButton {{
                background-color:{acc}; color:white;
                font-size:13px; font-weight:bold;
                border-radius:5px; border:none;
            }}
            QPushButton:hover  {{ background-color:{hov}; }}
            QPushButton:disabled {{
                background-color:{bg2}; color:#555; border:none;
            }}
        """.format(acc=_C['acc'], hov=_C['hov'], bg2=_C['bg2']))
        self.bake_btn.clicked.connect(self._bake)
        root.addWidget(self.bake_btn)
        root.addStretch()

    # ------------------------------------------------------------------
    # Layout helpers
    # ------------------------------------------------------------------

    def _header(self, layout):
        row = QtWidgets.QHBoxLayout()
        row.setSpacing(4)
        t = QtWidgets.QLabel(self.TITLE)
        t.setStyleSheet(
            'font-size:14px; font-weight:bold; color:%s;' % _C['txt'])
        row.addWidget(t)
        row.addStretch()
        row.addWidget(self._cbtn('?', _C['acc'], _C['hov'],
                                  'Help', self._help))
        row.addWidget(self._cbtn('✕', _C['bad'], '#E86060',
                                  'Close', self.close))
        layout.addLayout(row)
        sep = QtWidgets.QFrame()
        sep.setFrameShape(QtWidgets.QFrame.HLine)
        sep.setStyleSheet(
            'background:%s; border:none; max-height:1px;' % _C['bg2'])
        layout.addWidget(sep)

    def _sec(self, layout, text):
        l = QtWidgets.QLabel(text)
        l.setStyleSheet(
            'color:%s; font-size:11px; font-weight:bold;' % _C['dim'])
        layout.addWidget(l)

    def _le(self, placeholder, tip=''):
        w = QtWidgets.QLineEdit()
        w.setPlaceholderText(placeholder)
        w.setFixedHeight(24)
        if tip:
            w.setToolTip(tip)
        return w

    def _ibtn(self, text, tip, cb):
        b = QtWidgets.QPushButton(text)
        b.setFixedSize(24, 24)
        b.setToolTip(tip)
        b.clicked.connect(cb)
        return b

    def _cbtn(self, text, color, hover, tip, cb):
        b = QtWidgets.QPushButton(text)
        b.setFixedSize(20, 20)
        b.setToolTip(tip)
        b.setStyleSheet("""
            QPushButton {{
                background-color:{c}; color:white; border-radius:10px;
                font-size:10px; font-weight:bold;
                padding:0px; border:none;
            }}
            QPushButton:hover {{ background-color:{h}; }}
        """.format(c=color, h=hover))
        b.clicked.connect(cb)
        return b

    # ------------------------------------------------------------------
    # Slots – mesh picking
    # ------------------------------------------------------------------

    def _pick_src(self):
        sel = cmds.ls(selection=True, transforms=True)
        if not sel:
            _vp_msg('<hl>Nothing selected.</hl>', 2000); return
        self.src_le.setText(sel[0])
        _vp_msg('Source: <hl>%s</hl>' % sel[0], 2000)
        self._scan_textures()
        self._refresh_uv_sets()

    def _pick_tgt(self):
        sel = cmds.ls(selection=True, transforms=True)
        if not sel:
            _vp_msg('<hl>Nothing selected.</hl>', 2000); return
        self.tgt_le.setText(sel[0])
        _vp_msg('Target: <hl>%s</hl>' % sel[0], 2000)
        self._refresh_uv_sets()

    def _pick_both(self):
        sel = cmds.ls(selection=True, transforms=True)
        if len(sel) < 2:
            _vp_msg(
                '<hl>Select exactly two meshes</hl>  '
                '(first = source  ·  second = target).', 3000); return
        self.src_le.setText(sel[0])
        self.tgt_le.setText(sel[1])
        _vp_msg('Source: <hl>%s</hl>  ·  Target: <hl>%s</hl>'
                % (sel[0], sel[1]), 3500)
        self._scan_textures()
        self._refresh_uv_sets()

    # ------------------------------------------------------------------
    # Slots – UV sets
    # ------------------------------------------------------------------

    def _refresh_uv_sets(self):
        self.uvset_cb.clear()
        self.uvset_cb.addItem('(default / current)', None)
        mesh = (self.src_le.text().strip() if self.rb_cp.isChecked()
                else self.tgt_le.text().strip())
        if not mesh:
            mesh = self.src_le.text().strip() or self.tgt_le.text().strip()
        if not mesh or not cmds.objExists(mesh):
            return
        for s in _list_uv_sets(mesh):
            self.uvset_cb.addItem(s, s)

    # ------------------------------------------------------------------
    # Slots – texture
    # ------------------------------------------------------------------

    def _on_udim_toggled(self, state):
        self.tile_cb.setEnabled(state != QtCore.Qt.Checked)
        self._refresh_udim_label()

    def _on_tex_changed(self, path):
        if is_udim_path(path):
            self.udim_chk.setChecked(True)
        self._refresh_udim_label()

    def _refresh_udim_label(self):
        path = self.tex_le.text().strip()
        if not path or not is_udim_path(path) or not self.udim_chk.isChecked():
            self.udim_info_lbl.setText('')
            return
        try:
            tiles = discover_udim_tiles(path)
            _, disp, _ = udim_pattern_from_path(path)
            self.udim_info_lbl.setText('%d tiles  (%s)' % (len(tiles), disp))
        except Exception as e:
            self.udim_info_lbl.setText('— %s' % e)

    def _scan_textures(self):
        self.disc_cb.clear()
        src = self.src_le.text().strip()
        if not src or not cmds.objExists(src):
            self.disc_cb.addItem('-- set source mesh first --', None)
            return

        nodes = _all_nodes_on_mesh(src)

        # Fall back to scene-wide file nodes if nothing found on shader
        if not nodes:
            for fn in (cmds.ls(type='file') or []):
                path = cmds.getAttr('%s.fileTextureName' % fn) or ''
                nodes.append({
                    'kind': 'file', 'node': fn, 'ntype': 'file',
                    'path': path, 'udim': is_udim_path(path),
                })

        for entry in nodes:
            node  = entry['node']
            ntype = entry['ntype']
            if entry['kind'] == 'file':
                path  = entry['path']
                tag   = '[UDIM]' if entry['udim'] else '[FILE]'
                label = '%s   %s  %s' % (node, tag, os.path.basename(path))
            else:
                label = '%s   [PROC: %s]' % (node, ntype)
            self.disc_cb.addItem(label, entry)

        if not nodes:
            self.disc_cb.addItem('-- no texture nodes found --', None)

    def _use_disc_tex(self):
        """Copy file path to the texture field (file nodes only)."""
        entry = self.disc_cb.currentData()
        if not entry:
            _vp_msg('No node selected.', 2000)
            return
        if entry['kind'] == 'proc':
            _vp_msg(
                'This is a proc node — use <hl>⚙</hl> to bake it directly.',
                3000)
            return
        p = entry.get('path', '')
        if p:
            self.tex_le.setText(p)
        else:
            _vp_msg('File node has no path set.', 2000)

    def _browse_tex(self):
        p, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, 'Select Texture  (any tile for UDIM sets)',
            cmds.workspace(query=True, rootDirectory=True),
            'Images (*.exr *.png *.jpg *.jpeg *.tif *.tiff '
            '*.hdr *.bmp *.tga)')
        if p:
            self.tex_le.setText(p)

    # ------------------------------------------------------------------
    # Bake
    # ------------------------------------------------------------------

    def _update_progress(self, current, total):
        self.progress.setValue(int(current / max(total, 1) * 100))
        QtWidgets.QApplication.processEvents()

    def _bake(self):
        src  = self.src_le.text().strip()
        tgt  = self.tgt_le.text().strip()
        tex  = self.tex_le.text().strip()
        udim = self.udim_chk.isChecked()

        if not src:
            _vp_msg('<hl>No source mesh.</hl>', 2000); return
        if not tgt:
            _vp_msg('<hl>No target mesh.</hl>', 2000); return
        if not cmds.objExists(src):
            _vp_msg('<hl>Source not in scene: %s</hl>' % src, 2500); return
        if not cmds.objExists(tgt):
            _vp_msg('<hl>Target not in scene: %s</hl>' % tgt, 2500); return
        if not tex:
            _vp_msg('<hl>No texture path.</hl>', 2000); return
        if not os.path.isfile(tex):
            _vp_msg('<hl>File not found: %s</hl>' % tex, 2500); return

        tm    = 'closest_point' if self.rb_cp.isChecked() else 'target_uvs'
        cs    = self.cs_le.text().strip() or 'texBake'
        tile  = 'clamp' if self.tile_cb.currentIndex() == 1 else 'wrap'
        cmode = {0:'RGB', 1:'RGBA', 2:'R_src', 3:'G_src',
                 4:'B_src', 5:'A_src', 6:'luma'}[self.chan_cb.currentIndex()]
        tch       = self.tch_cb.currentText()
        diag      = self.diag_chk.isChecked()
        uv_set_v  = self.uvset_cb.currentData()

        self.bake_btn.setEnabled(False)
        self.bake_btn.setText('Baking …')
        self.progress.setValue(0)
        self.progress.setVisible(True)
        QtWidgets.QApplication.processEvents()

        try:
            n = bake_texture_to_vertex_color(
                source_mesh=src,   target_mesh=tgt,
                texture_path=tex,  transfer_mode=tm,
                color_set_name=cs, channel_mode=cmode,
                tile_mode=tile,    target_channel=tch,
                udim_mode=udim,    uv_set=uv_set_v,
                run_diagnostics=diag,
                progress_cb=self._update_progress,
            )
            self.progress.setValue(100)
            udim_note = '  <i>(UDIM)</i>' if udim else ''
            _vp_msg(
                'Baked <hl>%d</hl> verts onto "<hl>%s</hl>"%s  '
                '→ color set "<hl>%s</hl>"' % (n, tgt, udim_note, cs),
                4500)
        except Exception as e:
            _vp_msg('<hl>Error:</hl> %s' % e, 7000)
            print('[ab_TexToVtxColor] ERROR:', e)
        finally:
            self.bake_btn.setEnabled(True)
            self.bake_btn.setText('Bake Texture  →  Vertex Color')
            QtCore.QTimer.singleShot(
                1500, lambda: self.progress.setVisible(False))

    def _bake_proc_node(self):
        """Bake the disc_cb selected node directly via colorAtPoint."""
        src   = self.src_le.text().strip()
        tgt   = self.tgt_le.text().strip()
        entry = self.disc_cb.currentData()

        if not src:
            _vp_msg('<hl>No source mesh.</hl>', 2000); return
        if not tgt:
            _vp_msg('<hl>No target mesh.</hl>', 2000); return
        if not cmds.objExists(src):
            _vp_msg('<hl>Source not in scene: %s</hl>' % src, 2500); return
        if not cmds.objExists(tgt):
            _vp_msg('<hl>Target not in scene: %s</hl>' % tgt, 2500); return
        if not entry:
            _vp_msg('<hl>No node selected in the dropdown.</hl>', 2500); return

        node = entry.get('node', '')
        if not node or not cmds.objExists(node):
            _vp_msg('<hl>Node not in scene: %s</hl>' % node, 2500); return

        tm    = 'closest_point' if self.rb_cp.isChecked() else 'target_uvs'
        cs    = self.cs_le.text().strip() or 'texBake'
        cmode = {0:'RGB',   1:'RGB',
                 2:'R_src', 3:'G_src',
                 4:'B_src', 5:'A_src',
                 6:'luma'}[self.chan_cb.currentIndex()]
        tch      = self.tch_cb.currentText()
        uv_set_v = self.uvset_cb.currentData()

        self._proc_btn.setEnabled(False)
        self.bake_btn.setEnabled(False)
        self.bake_btn.setText('Baking node …')
        self.progress.setValue(0)
        self.progress.setVisible(True)
        QtWidgets.QApplication.processEvents()

        try:
            n = bake_node_to_vertex_color(
                source_mesh=src,  target_mesh=tgt,
                texture_node=node,
                transfer_mode=tm,
                color_set_name=cs,
                channel_mode=cmode,
                target_channel=tch,
                uv_set=uv_set_v,
                progress_cb=self._update_progress,
            )
            self.progress.setValue(100)
            ntype = entry.get('ntype', '')
            _vp_msg(
                'Node bake  <hl>%s</hl> [%s]  →  '
                '<hl>%d</hl> verts on "<hl>%s</hl>"  '
                '→ set "<hl>%s</hl>"'
                % (node, ntype, n, tgt, cs), 5000)
        except Exception as e:
            _vp_msg('<hl>Error:</hl> %s' % e, 7000)
            print('[ab_TexToVtxColor] ERROR (node bake):', e)
        finally:
            self._proc_btn.setEnabled(True)
            self.bake_btn.setEnabled(True)
            self.bake_btn.setText('Bake Texture  →  Vertex Color')
            QtCore.QTimer.singleShot(
                1500, lambda: self.progress.setVisible(False))

    # ------------------------------------------------------------------
    # Help
    # ------------------------------------------------------------------

    def _help(self):
        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle('Help  –  ' + self.TITLE)
        dlg.setFixedSize(400, 530)
        dlg.setStyleSheet("""
            QDialog {{
                background-color:{bg}; color:{txt};
                font-family:'Segoe UI',Arial,sans-serif; font-size:12px;
            }}
            QPushButton {{
                background-color:{acc}; color:white; font-weight:bold;
                border-radius:4px; border:none; padding:4px 8px;
            }}
            QPushButton:hover {{ background-color:{hov}; }}
            QScrollArea, QScrollArea > QWidget > QWidget {{
                background-color:{bg}; border:none;
            }}
        """.format(**_C))
        pos = self.mapToGlobal(self.rect().topLeft())
        dlg.move(pos.x() + self.width() + 12, pos.y())

        lay = QtWidgets.QVBoxLayout(dlg)
        lay.setContentsMargins(18, 18, 18, 14)
        lay.setSpacing(10)

        body = QtWidgets.QLabel("""
<b style="font-size:13px;">ab_TexToVtxColor</b><br><br>

<b>What it does:</b><br>
Projects a texture <i>or Maya shading node</i> onto a target mesh's vertex
colors.  No renderer required.<br><br>

<b>Two bake modes:</b><br>
&nbsp;• <b>Bake Texture →</b>  loads an image file (EXR, PNG, TIFF…) or
UDIM tile set and samples it at vertex UVs.<br>
&nbsp;• <b>⚙ (orange button)</b>  evaluates any node with an
<code>outColor</code> attribute via <code>colorAtPoint</code> — ramp, noise,
fractal, marble, checker, custom networks, or any file node.
No file path needed.<br><br>

<b>Image loading order (file mode):</b><br>
&nbsp;1. OpenImageIO — all EXR variants (ZIP, PIZ, half-float).<br>
&nbsp;2. Maya MImage — common formats fallback.<br>
&nbsp;3. Pillow — 8-bit only, no EXR.<br><br>

<b>UDIM workflow:</b><br>
&nbsp;1. Tick <b>UDIM tile set</b> (auto-detected from filename).<br>
&nbsp;2. Pick any one tile (e.g. <code>clr.1002.exr</code>).<br>
&nbsp;3. All sibling tiles are found and loaded.<br>
&nbsp;4. Press <b>⟳</b> to confirm the correct UDIM UV set.<br>
&nbsp;5. Enable <b>Print UV diagnostic</b> to verify tile hits.<br><br>

<b>Transfer modes:</b><br>
&nbsp;• <i>Target UVs</i> — target uses its own UV layout.<br>
&nbsp;• <i>Closest Point</i> — barycentric projection; preserves UDIM.<br><br>

<b>Proc node tips:</b><br>
• Press <b>⟳ scan</b> after setting the source mesh — the dropdown lists
both file nodes <i>[FILE/UDIM]</i> and procedural nodes <i>[PROC]</i>.<br>
• Select the proc node in the dropdown and hit <b>⚙</b>.<br>
• Any UV set and transfer mode applies to proc nodes too.<br><br>

<b>Notes:</b><br>
• Fully undoable (Ctrl+Z).<br>
• Missing UDIM tiles bake as black — shown in the diagnostic.<br><br>

<i>Created by ameneu and AI &nbsp;·&nbsp;
March 2026 &nbsp;·&nbsp; Version {ver}</i>
""".format(ver=self.VERSION))
        body.setWordWrap(True)
        body.setStyleSheet('font-size:12px;')

        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(body)
        scroll.setStyleSheet('border:none;')
        lay.addWidget(scroll)

        close = QtWidgets.QPushButton('Close')
        close.setFixedHeight(30)
        close.clicked.connect(dlg.close)
        lay.addWidget(close)
        dlg.exec_()

    # ------------------------------------------------------------------
    # Drag-to-move
    # ------------------------------------------------------------------

    def mousePressEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton:
            self._drag_pos = (event.globalPos()
                              - self.frameGeometry().topLeft())

    def mouseMoveEvent(self, event):
        if self._drag_pos and event.buttons() == QtCore.Qt.LeftButton:
            self.move(event.globalPos() - self._drag_pos)

    def mouseReleaseEvent(self, event):
        self._drag_pos = None


# ---------------------------------------------------------------------------
# Public launcher
# ---------------------------------------------------------------------------

_ui_instance = None


def show_ui():
    """
    Create and display the ab_TexToVtxColor window.

    :returns: The UI widget instance.
    :rtype: :class:`AbTexToVtxColorUI`
    """
    global _ui_instance
    try:
        if _ui_instance is not None:
            _ui_instance.close()
            _ui_instance.deleteLater()
    except Exception:
        pass
    _ui_instance = AbTexToVtxColorUI()
    _ui_instance.show()
    return _ui_instance


# ---------------------------------------------------------------------------
# Auto-execute
# ---------------------------------------------------------------------------

show_ui()
select -r vertexxxx ;
select -tgl m_skin vertexxxx ;
[ab_TexToVtxColor] Building UV map  (mode: target_uvs) …
[ab_TexToVtxColor] Sampling node "matPDI2" via colorAtPoint …
[ab_TexToVtxColor] colorAtPoint error on matPDI2: No surface texture selected or specified

[ab_TexToVtxColor] colorAtPoint error on matPDI2: No surface texture selected or specified

[ab_TexToVtxColor] colorAtPoint error on matPDI2: No surface texture selected or specified

[ab_TexToVtxColor] colorAtPoint error on matPDI2: No surface texture selected or specified

[ab_TexToVtxColor] colorAtPoint error on matPDI2: No surface texture selected or specified

[ab_TexToVtxColor] colorAtPoint error on matPDI2: No surface texture selected or specified

[ab_TexToVtxColor] colorAtPoint error on matPDI2: No surface texture selected or specified

[ab_TexToVtxColor] colorAtPoint error on matPDI2: No surface texture selected or specified

[ab_TexToVtxColor] colorAtPoint error on matPDI2: No surface texture selected or specified

[ab_TexToVtxColor] colorAtPoint error on matPDI2: No surface texture selected or specified

[ab_TexToVtxColor] colorAtPoint error on matPDI2: No surface texture selected or specified

[ab_TexToVtxColor] colorAtPoint error on matPDI2: No surface texture selected or specified

[ab_TexToVtxColor] Node bake done — 23317 verts  node: matPDI2
select -r vertexxxx ;
isolateSelect -state 1 modelPanel4;


# ── Callable entry point ──────────────────────────────────────────────────
show = show_ui  # alias — call: import ab_texToVtxColor_v01; ab_texToVtxColor_v01.show()
