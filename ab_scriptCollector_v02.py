#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_scriptCollector_v02.py  (was ab_ScriptCollector)
"""
ab_ScriptCollector
==================

A Maya-native script catalog browser that mirrors the ab_ web catalog
inside Maya.  Reads the same ``ab_catalog.json`` file used by the website
and lets you browse, search, filter, run, shelf-add, or import every
script in the library without leaving Maya.

Usage:
    Run in Maya's Script Editor or drag to shelf:

    .. code-block:: python

        import ab_ScriptCollector
        ab_ScriptCollector.show_ui()

Requirements:
    * Maya 2024 / 2025 / 2026  (PySide2 or PySide6)
    * A valid ``ab_catalog.json`` file
      (path configured in Settings)

Notes:
    Script created by ameneu and Claude Sonnet 4.5
    Date: 2026-05-01
    Version: n01_002
"""

import os
import sys
import json
import shutil
import importlib
import importlib.util

try:
except ImportError:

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
import maya.mel as mel

# ─────────────────────────────────────────────────────────────────────────────
# COLOUR SYSTEM
# ─────────────────────────────────────────────────────────────────────────────
CATEGORY_COLORS = {
    'Modeling':  '#4D7FA6',
    'Topology':  '#3D9E8C',
    'Rigging':   '#8B66CC',
    'Look-Dev':  '#CC8833',
    'Pipeline':  '#5A6A7A',
    'Utilities': '#6B7A3A',
    'Animation': '#CC5544',
    'Lighting':  '#FFE033',
    'Render':    '#FF8C42',
    'FX':        '#CC44AA',
}

TAG_COLORS = {
    'build': '#4D88BB', 'create': '#4D88BB', 'generate': '#4D88BB',
    'clean': '#44AA66', 'fix': '#44AA66', 'repair': '#44AA66', 'optimize': '#44AA66',
    'convert': '#66AACC', 'transfer': '#66AACC', 'export': '#66AACC',
    'analyze': '#AAAAAA', 'check': '#AAAAAA', 'debug': '#AAAAAA', 'info': '#AAAAAA',
    'select': '#88AA33', 'filter': '#88AA33', 'isolate': '#88AA33', 'find': '#88AA33',
    'symmetry': '#33AACC', 'mirror': '#33AACC', 'flip': '#33AACC',
    'deform': '#AA66CC', 'wire': '#AA66CC', 'blend': '#AA66CC',
    'uv': '#CC7733', 'unfold': '#CC7733', 'layout': '#CC7733',
    'batch': '#44AAAA', 'auto': '#44AAAA',
    'delete': '#CC4D4D', 'merge': '#CC4D4D', 'weld': '#CC4D4D', 'collapse': '#CC4D4D',
    'rename': '#5A9FD4', 'pipeline': '#5A6A7A', 'tools': '#6B7A3A',
}

# ─────────────────────────────────────────────────────────────────────────────
# CONSTANTS
# ─────────────────────────────────────────────────────────────────────────────
TOOL_ID      = 'ab_ScriptCollector'
TOOL_VERSION = 'n01_002'
DEFAULT_CATALOG_PATH = '/studio/shrek5/work/ameneu/ai_scripts/ab_scripts_catalog/catalog.json'
GRID_COLS  = 3
IMAGE_EXTS = ('.png', '.jpg', '.jpeg', '.gif')


# ─────────────────────────────────────────────────────────────────────────────
# UTILITIES
# ─────────────────────────────────────────────────────────────────────────────
def maya_main_window():
    """
    Return the Maya main window cast to a QWidget.

    :return: Maya main window widget
    :rtype: QtWidgets.QWidget
    """
    ptr = omui.MQtUtil.mainWindow()
    return shiboken.wrapInstance(int(ptr), QtWidgets.QWidget)


def show_vp_message(msg, duration=3000):
    """
    Display a temporary message in the Maya viewport.

    :param msg: Message text
    :type msg: str
    :param duration: Fade duration in milliseconds
    :type duration: int
    """
    try:
        cmds.inViewMessage(amg=msg, pos='botCenter', fade=True, fst=duration, fontSize=14)
    except Exception:
        print(f'[ScriptCollector] {msg}')


def cat_color(category):
    """
    Return the hex colour for *category*.

    :param category: Category name
    :type category: str
    :rtype: str
    """
    return CATEGORY_COLORS.get(category, '#666666')


def tag_color(tag):
    """
    Return the hex colour for *tag*.

    :param tag: Tag string
    :type tag: str
    :rtype: str
    """
    return TAG_COLORS.get(tag.lower(), '#555555')


def load_pixmap(path, max_w, max_h):
    """
    Load an image file and return a scaled QPixmap, or None on failure.

    :param path: Absolute path to an image file
    :type path: str
    :param max_w: Maximum width
    :type max_w: int
    :param max_h: Maximum height
    :type max_h: int
    :return: Scaled pixmap or ``None``
    :rtype: QtGui.QPixmap or None
    """
    pix = QtGui.QPixmap(path)
    if pix.isNull():
        return None
    return pix.scaled(max_w, max_h,
                      QtCore.Qt.KeepAspectRatio,
                      QtCore.Qt.SmoothTransformation)


def gif_scaled_size(path, max_w, max_h):
    """
    Return an aspect-ratio-correct QSize for a GIF that fits within *max_w* x *max_h*.

    Uses QImageReader to read the native frame size without fully loading the
    animation, so no frame is stretched.

    :param path: Absolute path to a GIF file
    :type path: str
    :param max_w: Maximum available width in pixels
    :type max_w: int
    :param max_h: Maximum available height in pixels
    :type max_h: int
    :return: Target size preserving aspect ratio
    :rtype: QtCore.QSize
    """
    try:
        reader = QtGui.QImageReader(path)
        orig = reader.size()
        if orig.isValid() and orig.width() > 0 and orig.height() > 0:
            scale = min(max_w / orig.width(), max_h / orig.height())
            return QtCore.QSize(int(orig.width() * scale), int(orig.height() * scale))
    except Exception:
        pass
    return QtCore.QSize(max_w, max_h)


# ─────────────────────────────────────────────────────────────────────────────
# DATA MODEL
# ─────────────────────────────────────────────────────────────────────────────
class ScriptCatalog:
    """
    Loads and queries the ab_ JSON catalog.

    After :py:meth:`load` every script entry gains an ``'images'`` key —
    a sorted list of absolute paths to all matching image / GIF files found
    in the sibling ``images/`` folder.

    Matching rule: filename must start with ``{script_id}_``
    (case-insensitive) and end with a supported extension.
    """

    def __init__(self):
        """Initialise an empty catalog."""
        self.scripts         = []
        self.catalog_version = ''
        self.last_updated    = ''
        self.load_error      = ''

    def load(self, path):
        """
        Load the catalog from a JSON file on disk.

        :param path: Absolute path to the catalog JSON
        :type path: str
        :return: ``True`` if successful
        :rtype: bool
        """
        self.scripts    = []
        self.load_error = ''
        if not path or not os.path.isfile(path):
            self.load_error = f'Catalog not found:\n{path}'
            return False
        try:
            with open(path, 'r', encoding='utf-8') as fh:
                data = json.load(fh)
            self.catalog_version = data.get('catalog_version', '')
            self.last_updated    = data.get('last_updated', '')
            self.scripts         = data.get('scripts', [])
            images_dir = os.path.join(os.path.dirname(path), 'images')
            self._scan_images(images_dir)
            return True
        except Exception as exc:
            self.load_error = str(exc)
            return False

    def _scan_images(self, images_dir):
        """
        Populate the ``'images'`` list on every script entry.

        Reads the images folder once and builds a lowercase-id to sorted-paths
        map, then attaches the result to each script dict.

        :param images_dir: Absolute path to the images folder
        :type images_dir: str
        """
        if not os.path.isdir(images_dir):
            for s in self.scripts:
                s['images'] = []
            return

        img_map = {}
        for fname in sorted(os.listdir(images_dir)):
            low = fname.lower()
            if not any(low.endswith(ext) for ext in IMAGE_EXTS):
                continue
            full = os.path.join(images_dir, fname)
            for s in self.scripts:
                sid_low = s.get('id', '').lower()
                if sid_low and low.startswith(sid_low + '_'):
                    img_map.setdefault(sid_low, []).append(full)
                    break

        for s in self.scripts:
            s['images'] = img_map.get(s.get('id', '').lower(), [])

    def filter(self, query='', category='All', sort_key='name_asc'):
        """
        Return a filtered, sorted subset of the catalog.

        :param query: Free-text search (name / id / description / tags)
        :type query: str
        :param category: Category name or ``'All'``
        :type category: str
        :param sort_key: ``'name_asc'``, ``'name_desc'``, ``'category'``,
            ``'date_desc'``
        :type sort_key: str
        :rtype: list[dict]
        """
        q = query.lower().strip()
        result = []
        for s in self.scripts:
            if category != 'All' and s.get('category', '') != category:
                continue
            if q:
                blob = ' '.join([
                    s.get('name', ''), s.get('id', ''),
                    s.get('description', ''), s.get('category', ''),
                    ' '.join(s.get('tags', [])),
                ]).lower()
                if q not in blob:
                    continue
            result.append(s)

        sort_fns = {
            'name_asc':  lambda x: x.get('name', '').lower(),
            'name_desc': lambda x: x.get('name', '').lower(),
            'category':  lambda x: (x.get('category', ''), x.get('name', '').lower()),
            'date_desc': lambda x: x.get('last_modified', x.get('date', '')),
        }
        fn = sort_fns.get(sort_key, sort_fns['name_asc'])
        result.sort(key=fn, reverse=(sort_key in ('name_desc', 'date_desc')))
        return result


# ─────────────────────────────────────────────────────────────────────────────
# LIGHTBOX DIALOG
# ─────────────────────────────────────────────────────────────────────────────
class LightboxDialog(_AbClickAway, QtWidgets.QDialog):
    """
    Full-size image / GIF viewer with prev / next navigation.

    Keyboard: left / right arrows to navigate, Escape to close.

    :param images: Sorted list of absolute image paths
    :type images: list[str]
    :param start_index: Image to show first
    :type start_index: int
    """

    def __init__(self, images, start_index=0, parent=None):
        super(LightboxDialog, self).__init__(parent)
        self.images  = images
        self.current = max(0, min(start_index, len(images) - 1))
        self._movie  = None

        self.setWindowTitle('Image Viewer')
        self.setWindowFlags(QtCore.Qt.Dialog | QtCore.Qt.FramelessWindowHint)
        self.setModal(True)
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        self.setFixedSize(920, 660)
        self.setStyleSheet(
            'QDialog { background-color: #141414; border: 1px solid #2A2A2A; }'
        )
        self._build()
        if images:
            self._load(self.current)

    def _build(self):
        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # header bar
        hdr = QtWidgets.QFrame()
        hdr.setFixedHeight(36)
        hdr.setStyleSheet('QFrame { background-color: #0E0E0E; border: none; }')
        hdr_lay = QtWidgets.QHBoxLayout(hdr)
        hdr_lay.setContentsMargins(14, 0, 8, 0)
        hdr_lay.setSpacing(8)

        self._counter_lbl = QtWidgets.QLabel('')
        self._counter_lbl.setStyleSheet(
            'QLabel { color: #777777; font-size: 11px; background: transparent; }'
        )
        self._fname_lbl = QtWidgets.QLabel('')
        self._fname_lbl.setStyleSheet(
            'QLabel { color: #444444; font-size: 10px; background: transparent; }'
        )
        hdr_lay.addWidget(self._counter_lbl)
        hdr_lay.addWidget(self._fname_lbl)
        hdr_lay.addStretch()

        close_btn = QtWidgets.QPushButton('×')
        close_btn.setFixedSize(24, 24)
        close_btn.setToolTip('Close  (Esc)')
        close_btn.setStyleSheet("""
            QPushButton {
                background: #2A2A2A; color: #888888;
                border-radius: 12px; font-size: 14px; border: none;
            }
            QPushButton:hover { background: #D9534F; color: white; }
        """)
        close_btn.clicked.connect(self.close)
        hdr_lay.addWidget(close_btn)
        outer.addWidget(hdr)

        # prev | image | next
        mid = QtWidgets.QHBoxLayout()
        mid.setContentsMargins(0, 0, 0, 0)
        mid.setSpacing(0)

        nav_ss = """
            QPushButton {
                background-color: #1A1A1A; color: #555555;
                border: none; font-size: 28px; min-width: 46px;
            }
            QPushButton:hover    { background-color: #2A2A2A; color: #CCCCCC; }
            QPushButton:disabled { color: #282828; }
        """
        self._prev_btn = QtWidgets.QPushButton('‹')
        self._prev_btn.setFixedWidth(46)
        self._prev_btn.setStyleSheet(nav_ss)
        self._prev_btn.clicked.connect(self._go_prev)

        self._next_btn = QtWidgets.QPushButton('›')
        self._next_btn.setFixedWidth(46)
        self._next_btn.setStyleSheet(nav_ss)
        self._next_btn.clicked.connect(self._go_next)

        self._img_lbl = QtWidgets.QLabel()
        self._img_lbl.setAlignment(QtCore.Qt.AlignCenter)
        self._img_lbl.setStyleSheet('QLabel { background: transparent; }')

        mid.addWidget(self._prev_btn)
        mid.addWidget(self._img_lbl, stretch=1)
        mid.addWidget(self._next_btn)
        outer.addLayout(mid, stretch=1)

        # thumbnail strip
        strip_frame = QtWidgets.QFrame()
        strip_frame.setFixedHeight(76)
        strip_frame.setStyleSheet(
            'QFrame { background-color: #0E0E0E; border: none; '
            'border-top: 1px solid #1E1E1E; }'
        )
        strip_outer = QtWidgets.QVBoxLayout(strip_frame)
        strip_outer.setContentsMargins(0, 0, 0, 0)

        self._strip_scroll = QtWidgets.QScrollArea()
        self._strip_scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAsNeeded)
        self._strip_scroll.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        self._strip_scroll.setWidgetResizable(True)
        self._strip_scroll.setStyleSheet("""
            QScrollArea { border: none; background: transparent; }
            QScrollBar:horizontal {
                background: #0E0E0E; height: 4px;
            }
            QScrollBar::handle:horizontal {
                background: #5A9FD4; border-radius: 2px; min-width: 20px;
            }
            QScrollBar::add-line:horizontal,
            QScrollBar::sub-line:horizontal { width: 0px; }
        """)

        strip_inner = QtWidgets.QWidget()
        strip_inner.setStyleSheet('QWidget { background: transparent; }')
        strip_lay = QtWidgets.QHBoxLayout(strip_inner)
        strip_lay.setContentsMargins(10, 8, 10, 8)
        strip_lay.setSpacing(5)

        self._thumb_widgets = []
        for i, img_path in enumerate(self.images):
            t = QtWidgets.QLabel()
            t.setFixedSize(56, 56)
            t.setAlignment(QtCore.Qt.AlignCenter)
            t.setCursor(QtCore.Qt.PointingHandCursor)
            t.setToolTip(os.path.basename(img_path))
            pix = load_pixmap(img_path, 54, 54)
            if pix:
                t.setPixmap(pix)
            idx = i
            t.mousePressEvent = lambda e, n=idx: self._load(n)
            strip_lay.addWidget(t)
            self._thumb_widgets.append(t)

        strip_lay.addStretch()
        self._strip_scroll.setWidget(strip_inner)
        strip_outer.addWidget(self._strip_scroll)
        outer.addWidget(strip_frame)

    def _load(self, index):
        """
        Display the image at *index*.

        :param index: Position in ``self.images``
        :type index: int
        """
        if not self.images:
            return
        index = max(0, min(index, len(self.images) - 1))
        self.current = index
        path = self.images[index]

        self._counter_lbl.setText(f'{index + 1} / {len(self.images)}')
        self._fname_lbl.setText(f'   {os.path.basename(path)}')
        self._prev_btn.setEnabled(index > 0)
        self._next_btn.setEnabled(index < len(self.images) - 1)

        for i, tw in enumerate(self._thumb_widgets):
            if i == index:
                tw.setStyleSheet(
                    'QLabel { border: 2px solid #5A9FD4; border-radius: 3px; '
                    'background: #1A2A3A; }'
                )
            else:
                tw.setStyleSheet(
                    'QLabel { border: 1px solid #2A2A2A; border-radius: 3px; '
                    'background: transparent; }'
                )

        if index < len(self._thumb_widgets):
            QtCore.QTimer.singleShot(
                0, lambda: self._strip_scroll.ensureWidgetVisible(
                    self._thumb_widgets[index]
                )
            )

        if self._movie:
            self._movie.stop()
            self._movie = None
            self._img_lbl.clear()

        if path.lower().endswith('.gif'):
            self._movie = QtGui.QMovie(path)
            avail_w = self.width() - 100
            avail_h = self.height() - 122
            self._movie.setScaledSize(gif_scaled_size(path, avail_w, avail_h))
            self._img_lbl.setMovie(self._movie)
            self._movie.start()
        else:
            pix = load_pixmap(path, self.width() - 100, self.height() - 122)
            if pix:
                self._img_lbl.setPixmap(pix)

    def _go_prev(self):
        self._load(self.current - 1)

    def _go_next(self):
        self._load(self.current + 1)

    def keyPressEvent(self, event):
        key = event.key()
        if key == QtCore.Qt.Key_Escape:
            self.close()
        elif key in (QtCore.Qt.Key_Right, QtCore.Qt.Key_Down):
            self._go_next()
        elif key in (QtCore.Qt.Key_Left, QtCore.Qt.Key_Up):
            self._go_prev()


# ─────────────────────────────────────────────────────────────────────────────
# _FIT LABEL  —  scales pixmap / GIF to fit its allocated space, no cropping
# ─────────────────────────────────────────────────────────────────────────────
class _ImageCanvas(QtWidgets.QWidget):
    """
    Self-contained image / GIF display widget for the gallery panel.

    * **Static images** are drawn directly in ``paintEvent`` — Qt's painter
      is hardware-clipped to the widget rectangle, so the image *cannot*
      overflow the widget bounds regardless of source resolution.
    * **GIFs** use a child ``QLabel`` whose size is constrained by the
      widget's own layout, avoiding the ``sizeHint`` / pixmap-size coupling
      that causes ``QLabel.setPixmap`` to force layout expansion.

    The widget starts at 460 px tall and can be resized by the user via the
    drag-handle below it (see :py:class:`_GalleryResizeHandle`).

    :param color: Category hex colour used for border and fallback text
    :type color: str
    :param initial: Single character shown when no image is available
    :type initial: str
    """

    DEFAULT_H = 460
    MIN_H     = 160
    MAX_H     = 900

    def __init__(self, color='#5A9FD4', initial='?', parent=None):
        super(_ImageCanvas, self).__init__(parent)
        self._color     = color
        self._initial   = initial
        self._raw_pix   = None      # full-resolution QPixmap for static images
        self._gif_path  = None      # path string while a GIF is active
        self._movie     = None      # QMovie instance
        self._mov_label = None      # QLabel hosting the QMovie

        self.setFixedHeight(self.DEFAULT_H)
        self.setSizePolicy(
            QtWidgets.QSizePolicy.Expanding,
            QtWidgets.QSizePolicy.Fixed
        )
        self.setCursor(QtCore.Qt.PointingHandCursor)
        self.setToolTip('Click to open full-size viewer')

        # layout only used by the GIF label — has no effect for static images
        self._gif_lay = QtWidgets.QVBoxLayout(self)
        self._gif_lay.setContentsMargins(8, 8, 8, 8)
        self._gif_lay.setAlignment(QtCore.Qt.AlignCenter)

    # ── public API ────────────────────────────────────────────────────────
    def load_image(self, path):
        """
        Display a static image file.  Drawn in ``paintEvent``.

        :param path: Absolute path to a PNG / JPG file
        :type path: str
        """
        self._clear_gif()
        pix = QtGui.QPixmap(path)
        self._raw_pix  = pix if not pix.isNull() else None
        self._gif_path = None
        self.update()

    def load_gif(self, path):
        """
        Play an animated GIF.  Uses a child QLabel constrained by the layout.

        :param path: Absolute path to a GIF file
        :type path: str
        """
        self._clear_gif()
        self._raw_pix  = None
        self._gif_path = path

        lbl = QtWidgets.QLabel()
        lbl.setAlignment(QtCore.Qt.AlignCenter)
        lbl.setSizePolicy(
            QtWidgets.QSizePolicy.Expanding,
            QtWidgets.QSizePolicy.Expanding
        )
        lbl.setStyleSheet('QLabel { background: transparent; }')

        self._movie = QtGui.QMovie(path)
        lbl.setMovie(self._movie)
        self._gif_lay.addWidget(lbl)
        self._mov_label = lbl
        self._rescale_gif()
        self._movie.start()
        self.update()

    def show_fallback(self, initial, color):
        """
        Show the initial-letter placeholder (no image available).

        :param initial: Single character
        :type initial: str
        :param color: Hex colour for the letter
        :type color: str
        """
        self._clear_gif()
        self._raw_pix  = None
        self._gif_path = None
        self._initial  = initial
        self._color    = color
        self.update()

    def clear_content(self):
        """Stop any running GIF and clear the display."""
        self._clear_gif()
        self._raw_pix  = None
        self._gif_path = None
        self.update()

    # ── internals ─────────────────────────────────────────────────────────
    def _clear_gif(self):
        if self._movie:
            self._movie.stop()
            self._movie = None
        if self._mov_label:
            self._gif_lay.removeWidget(self._mov_label)
            self._mov_label.deleteLater()
            self._mov_label = None

    def _rescale_gif(self):
        if self._movie and self._gif_path and self.width() > 0:
            avail_w = max(self.width() - 16, 100)
            avail_h = max(self.height() - 16, 100)
            self._movie.setScaledSize(gif_scaled_size(self._gif_path, avail_w, avail_h))

    def sizeHint(self):
        """Minimal hint — never forces parent layout to expand horizontally."""
        return QtCore.QSize(10, self.height())

    def minimumSizeHint(self):
        return QtCore.QSize(10, self.height())

    # ── Qt events ────────────────────────────────────────────────────────
    def resizeEvent(self, event):
        super(_ImageCanvas, self).resizeEvent(event)
        if self._raw_pix:
            self.update()          # repaint will rescale to new size
        elif self._gif_path:
            self._rescale_gif()    # update movie's ScaledSize

    def paintEvent(self, event):
        """
        Draw background, rounded border, and image within widget bounds.

        The Qt painter is clipped to ``self.rect()`` automatically — the
        image is guaranteed never to overflow into adjacent widgets.
        """
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.Antialiasing)
        painter.setRenderHint(QtGui.QPainter.SmoothPixmapTransform)

        r = self.rect().adjusted(0, 0, -1, -1)

        # background + border
        bg = QtGui.QColor(self._color)
        bg.setAlpha(13)
        border = QtGui.QColor(self._color)
        border.setAlpha(50)
        painter.setPen(QtGui.QPen(border, 1))
        painter.setBrush(bg)
        painter.drawRoundedRect(r, 6, 6)

        if self._raw_pix and not self._raw_pix.isNull():
            # scale to fit within the padded inner rect — aspect ratio preserved
            inner = r.adjusted(7, 7, -7, -7)
            scaled = self._raw_pix.scaled(
                inner.width(), inner.height(),
                QtCore.Qt.KeepAspectRatio,
                QtCore.Qt.SmoothTransformation
            )
            x = inner.x() + (inner.width()  - scaled.width())  // 2
            y = inner.y() + (inner.height() - scaled.height()) // 2
            painter.drawPixmap(x, y, scaled)

        elif not self._gif_path:
            # fallback: category initial letter
            font = QtGui.QFont()
            font.setPointSize(36)
            font.setBold(True)
            painter.setFont(font)
            painter.setPen(QtGui.QColor(self._color))
            painter.drawText(r, QtCore.Qt.AlignCenter, self._initial)

        painter.end()


class _GalleryResizeHandle(QtWidgets.QWidget):
    """
    A small draggable strip placed directly below the gallery image canvas.

    Displays five faint dots as a visual cue.  Dragging it vertically
    sets ``target.setFixedHeight()`` to grow or shrink the image canvas.

    :param target: The ``_ImageCanvas`` whose height to control
    :type target: _ImageCanvas
    """

    MIN_H = 160
    MAX_H = 900

    def __init__(self, target, parent=None):
        super(_GalleryResizeHandle, self).__init__(parent)
        self._frame      = target
        self._drag_y     = None
        self._drag_start = None
        self.setFixedHeight(14)
        self.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
        self.setCursor(QtCore.Qt.SizeVerCursor)
        self.setToolTip('Drag to resize image panel')

    def paintEvent(self, event):
        """Draw five faint dots centred horizontally."""
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.Antialiasing)
        color = QtGui.QColor('#555555')
        painter.setBrush(color)
        painter.setPen(QtCore.Qt.NoPen)
        dot_r  = 2
        gap    = 7
        n_dots = 5
        total  = n_dots * (dot_r * 2) + (n_dots - 1) * gap
        x0     = (self.width() - total) // 2
        y0     = (self.height() - dot_r * 2) // 2
        for i in range(n_dots):
            x = x0 + i * (dot_r * 2 + gap)
            painter.drawEllipse(x, y0, dot_r * 2, dot_r * 2)
        painter.end()

    def mousePressEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton:
            self._drag_y     = event.globalY()
            self._drag_start = self._frame.height()

    def mouseMoveEvent(self, event):
        if self._drag_y is not None:
            delta    = event.globalY() - self._drag_y
            new_h    = max(self.MIN_H, min(self.MAX_H, self._drag_start + delta))
            self._frame.setFixedHeight(new_h)

    def mouseReleaseEvent(self, event):
        self._drag_y     = None
        self._drag_start = None


# ─────────────────────────────────────────────────────────────────────────────
# GALLERY WIDGET  (in-panel image viewer for DetailPanel)
# ─────────────────────────────────────────────────────────────────────────────
class GalleryWidget(QtWidgets.QWidget):
    """
    Compact gallery used inside :py:class:`DetailPanel`.

    Shows the active image large — click it to open :py:class:`LightboxDialog`.
    A horizontal thumbnail strip appears below when there is more than one image.
    GIF files animate in both the main view and the lightbox.

    Falls back to a coloured initial-letter placeholder when no images exist.

    :param images: Sorted list of absolute image paths
    :type images: list[str]
    :param fallback_color: Hex colour for the placeholder
    :type fallback_color: str
    :param fallback_initial: Character for the placeholder
    :type fallback_initial: str
    :param parent_window: Top-level window passed to LightboxDialog
    :type parent_window: QtWidgets.QWidget or None
    """

    def __init__(self, images, fallback_color='#5A9FD4',
                 fallback_initial='?', parent_window=None, parent=None):
        super(GalleryWidget, self).__init__(parent)
        self.images         = images
        self.current        = 0
        self._parent_win    = parent_window
        self._fb_color      = fallback_color
        self._fb_init       = fallback_initial
        self.setStyleSheet('QWidget { background: transparent; }')
        self._build()
        if images:
            self._load(0)

    def _build(self):
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)

        # ── main image canvas ─────────────────────────────────────────────
        self._canvas = _ImageCanvas(
            color   = self._fb_color,
            initial = self._fb_init,
            parent  = self
        )
        if self.images:
            self._canvas.mousePressEvent = self._canvas_clicked
        lay.addWidget(self._canvas)

        # ── drag handle (dots below) ──────────────────────────────────────
        lay.addWidget(_GalleryResizeHandle(self._canvas))

        # ── thumbnail strip (only when more than one image) ───────────────
        self._thumb_widgets = []
        if len(self.images) > 1:
            scroll = QtWidgets.QScrollArea()
            scroll.setFixedHeight(62)
            scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAsNeeded)
            scroll.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
            scroll.setWidgetResizable(True)
            scroll.setStyleSheet("""
                QScrollArea { background: transparent; border: none; }
                QScrollBar:horizontal {
                    background: #2A2A2A; height: 4px;
                }
                QScrollBar::handle:horizontal {
                    background: #5A9FD4; border-radius: 2px; min-width: 16px;
                }
                QScrollBar::add-line:horizontal,
                QScrollBar::sub-line:horizontal { width: 0px; }
            """)

            strip = QtWidgets.QWidget()
            strip.setStyleSheet('QWidget { background: transparent; }')
            strip_lay = QtWidgets.QHBoxLayout(strip)
            strip_lay.setContentsMargins(0, 4, 0, 4)
            strip_lay.setSpacing(4)

            for i, img_path in enumerate(self.images):
                t = QtWidgets.QLabel()
                t.setFixedSize(50, 50)
                t.setAlignment(QtCore.Qt.AlignCenter)
                t.setCursor(QtCore.Qt.PointingHandCursor)
                t.setToolTip(os.path.basename(img_path))
                pix = load_pixmap(img_path, 48, 48)
                if pix:
                    t.setPixmap(pix)
                idx = i
                t.mousePressEvent = lambda e, n=idx: self._load(n)
                strip_lay.addWidget(t)
                self._thumb_widgets.append(t)

            strip_lay.addStretch()
            scroll.setWidget(strip)
            lay.addWidget(scroll)

    def _canvas_clicked(self, event):
        """Open the lightbox when the canvas is left-clicked."""
        if event.button() == QtCore.Qt.LeftButton and self.images:
            dlg = LightboxDialog(self.images, self.current, parent=self._parent_win)
            dlg.exec_()

    def _load(self, index):
        """
        Switch the main display to image at *index*.

        :param index: Position in ``self.images``
        :type index: int
        """
        if not self.images:
            return
        index = max(0, min(index, len(self.images) - 1))
        self.current = index
        path = self.images[index]

        for i, tw in enumerate(self._thumb_widgets):
            tw.setStyleSheet(
                'QLabel { border: 2px solid #5A9FD4; border-radius: 3px; }'
                if i == index else
                'QLabel { border: 1px solid #333333; border-radius: 3px; }'
            )

        self._canvas.clear_content()
        if path.lower().endswith('.gif'):
            self._canvas.load_gif(path)
        else:
            self._canvas.load_image(path)

    def mousePressEvent(self, event):
        """Pass through — canvas handles its own click via _canvas_clicked."""
        pass


# ─────────────────────────────────────────────────────────────────────────────
# SCRIPT CARD  (grid mode)
# ─────────────────────────────────────────────────────────────────────────────
class ScriptCard(QtWidgets.QFrame):
    """
    Clickable thumbnail card for the grid view.

    Shows the first available image as the card thumbnail, falling back
    to a coloured initial letter when no images are present.

    :signal selected: Emitted with the script dict when clicked.
    """

    selected        = QtCore.Signal(dict)
    context_action  = QtCore.Signal(str, dict)   # (action, script_data)
    CARD_W = 152
    CARD_H = 144

    def __init__(self, script_data, parent=None):
        """
        :param script_data: Script metadata dict from the catalog
        :type script_data: dict
        """
        super(ScriptCard, self).__init__(parent)
        self.script_data  = script_data
        self._is_selected = False
        self.setFixedSize(self.CARD_W, self.CARD_H)
        self.setCursor(QtCore.Qt.PointingHandCursor)
        self.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)
        self._build()
        self._apply_style(False)

    def _build(self):
        cat     = self.script_data.get('category', 'Utilities')
        color   = cat_color(cat)
        name    = self.script_data.get('name', self.script_data.get('id', '?'))
        initial = name[0].upper() if name else '?'
        images  = self.script_data.get('images', [])

        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # image / initial area — plain dark bg, full width
        top = QtWidgets.QFrame()
        top.setFixedHeight(90)
        top.setStyleSheet('QFrame { background-color: #2A2A2A; border: none; '
                          'border-radius: 6px 6px 0 0; }')
        top_lay = QtWidgets.QVBoxLayout(top)
        top_lay.setContentsMargins(2, 2, 2, 2)
        top_lay.setAlignment(QtCore.Qt.AlignCenter)

        if images:
            pix = load_pixmap(images[0], self.CARD_W - 4, 86)
            if pix:
                img_lbl = QtWidgets.QLabel()
                img_lbl.setAlignment(QtCore.Qt.AlignCenter)
                img_lbl.setStyleSheet('QLabel { background: transparent; }')
                img_lbl.setPixmap(pix)
                top_lay.addWidget(img_lbl)
            else:
                top_lay.addWidget(self._initial_label(initial, color))
        else:
            top_lay.addWidget(self._initial_label(initial, color))

        outer.addWidget(top)

        # name + category dot row
        bottom = QtWidgets.QWidget()
        bottom.setFixedHeight(54)
        b_lay = QtWidgets.QVBoxLayout(bottom)
        b_lay.setContentsMargins(8, 5, 8, 5)
        b_lay.setSpacing(2)

        name_lbl = QtWidgets.QLabel(name)
        name_lbl.setStyleSheet(
            'QLabel { background: transparent; color: #CCCCCC; '
            'font-size: 11px; font-weight: bold; }'
        )
        name_lbl.setAlignment(QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter)

        cat_row = QtWidgets.QHBoxLayout()
        cat_row.setSpacing(4)
        cat_row.setContentsMargins(0, 0, 0, 0)
        dot = QtWidgets.QLabel('●')
        dot.setStyleSheet(
            f'QLabel {{ background: transparent; color: {color}; font-size: 7px; }}'
        )
        cat_lbl = QtWidgets.QLabel(cat)
        cat_lbl.setStyleSheet(
            'QLabel { background: transparent; color: #777777; font-size: 9px; }'
        )
        cat_row.addWidget(dot)
        cat_row.addWidget(cat_lbl)
        cat_row.addStretch()

        b_lay.addWidget(name_lbl)
        b_lay.addLayout(cat_row)
        outer.addWidget(bottom)

    @staticmethod
    def _initial_label(letter, color):
        """Return a centred big initial-letter QLabel."""
        lbl = QtWidgets.QLabel(letter)
        lbl.setAlignment(QtCore.Qt.AlignCenter)
        lbl.setStyleSheet(
            f'QLabel {{ background: transparent; color: {color}; '
            f'font-size: 34px; font-weight: bold; }}'
        )
        return lbl

    def _apply_style(self, sel):
        border = '#5A9FD4' if sel else '#4A4A4A'
        bg     = '#2E3C4A' if sel else '#3C3C3C'
        self.setStyleSheet(f"""
            ScriptCard {{
                background-color: {bg};
                border: 1px solid {border};
                border-radius: 6px;
            }}
        """)

    def _show_context_menu(self, pos):
        """Show right-click context menu."""
        menu = QtWidgets.QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background-color: #3C3C3C; color: #CCCCCC;
                border: 1px solid #555555;
            }
            QMenu::item { padding: 5px 20px 5px 12px; }
            QMenu::item:selected { background-color: #4A5A6A; }
            QMenu::separator { height: 1px; background: #484848; margin: 2px 0; }
        """)
        name = self.script_data.get('name', self.script_data.get('id', ''))
        header = menu.addAction(f'  {name}')
        header.setEnabled(False)
        menu.addSeparator()
        run_act    = menu.addAction('▶  Run')
        shelf_act  = menu.addAction('☆  Add to Shelf')
        import_act = menu.addAction('⬆  Import to Maya')
        menu.addSeparator()
        copyid_act   = menu.addAction('Copy Script ID')
        copypath_act = menu.addAction('Copy File Path')

        action = menu.exec_(self.mapToGlobal(pos))
        if   action == run_act:      self.context_action.emit('run',       self.script_data)
        elif action == shelf_act:    self.context_action.emit('shelf',     self.script_data)
        elif action == import_act:   self.context_action.emit('import',    self.script_data)
        elif action == copyid_act:   self.context_action.emit('copy_id',   self.script_data)
        elif action == copypath_act: self.context_action.emit('copy_path', self.script_data)

    def set_selected(self, value):
        """Toggle the visual selected state."""
        self._is_selected = value
        self._apply_style(value)

    def mousePressEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton:
            self.selected.emit(self.script_data)

    def mouseDoubleClickEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton:
            self.selected.emit(self.script_data)


# ─────────────────────────────────────────────────────────────────────────────
# SCRIPT LIST ITEM  (list mode)
# ─────────────────────────────────────────────────────────────────────────────
class ScriptListItem(QtWidgets.QFrame):
    """
    Clickable row for the list view.

    Shows a small thumbnail beside the script name when images exist.

    :signal selected: Emitted with the script dict when clicked.
    """

    selected       = QtCore.Signal(dict)
    context_action = QtCore.Signal(str, dict)

    def __init__(self, script_data, parent=None):
        """
        :param script_data: Script metadata dict
        :type script_data: dict
        """
        super(ScriptListItem, self).__init__(parent)
        self.script_data  = script_data
        self._is_selected = False
        self.setFixedHeight(46)
        self.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
        self.setCursor(QtCore.Qt.PointingHandCursor)
        self.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)
        self._build()
        self._apply_style(False)

    def _build(self):
        cat    = self.script_data.get('category', 'Utilities')
        color  = cat_color(cat)
        name   = self.script_data.get('name', self.script_data.get('id', '?'))
        images = self.script_data.get('images', [])

        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(10, 4, 10, 4)
        layout.setSpacing(10)

        stripe = QtWidgets.QFrame()
        stripe.setFixedWidth(4)
        stripe.setStyleSheet(
            f'QFrame {{ background-color: {color}; border: none; border-radius: 2px; }}'
        )
        layout.addWidget(stripe)

        if images:
            pix = load_pixmap(images[0], 34, 34)
            if pix:
                thumb = QtWidgets.QLabel()
                thumb.setFixedSize(34, 34)
                thumb.setAlignment(QtCore.Qt.AlignCenter)
                thumb.setPixmap(pix)
                thumb.setStyleSheet(
                    'QLabel { background: transparent; border-radius: 3px; }'
                )
                layout.addWidget(thumb)

        name_lbl = QtWidgets.QLabel(name)
        name_lbl.setStyleSheet(
            'QLabel { background: transparent; color: #CCCCCC; '
            'font-size: 12px; font-weight: bold; }'
        )
        layout.addWidget(name_lbl, stretch=1)

        badge = QtWidgets.QLabel(f' {cat} ')
        badge.setStyleSheet(f"""
            QLabel {{
                background-color: {color}22;
                color: {color};
                border: 1px solid {color}55;
                border-radius: 3px;
                padding: 1px 4px;
                font-size: 9px;
            }}
        """)
        layout.addWidget(badge)

    def _apply_style(self, sel):
        bg     = '#2E3C4A' if sel else '#3C3C3C'
        border = '#5A9FD4' if sel else 'transparent'
        self.setStyleSheet(f"""
            ScriptListItem {{
                background-color: {bg};
                border: 1px solid {border};
                border-radius: 4px;
            }}
            ScriptListItem:hover {{ background-color: #424242; }}
        """)

    def _show_context_menu(self, pos):
        """Show right-click context menu."""
        menu = QtWidgets.QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background-color: #3C3C3C; color: #CCCCCC;
                border: 1px solid #555555;
            }
            QMenu::item { padding: 5px 20px 5px 12px; }
            QMenu::item:selected { background-color: #4A5A6A; }
            QMenu::separator { height: 1px; background: #484848; margin: 2px 0; }
        """)
        name = self.script_data.get('name', self.script_data.get('id', ''))
        header = menu.addAction(f'  {name}')
        header.setEnabled(False)
        menu.addSeparator()
        run_act    = menu.addAction('▶  Run')
        shelf_act  = menu.addAction('☆  Add to Shelf')
        import_act = menu.addAction('⬆  Import to Maya')
        menu.addSeparator()
        copyid_act   = menu.addAction('Copy Script ID')
        copypath_act = menu.addAction('Copy File Path')

        action = menu.exec_(self.mapToGlobal(pos))
        if   action == run_act:      self.context_action.emit('run',       self.script_data)
        elif action == shelf_act:    self.context_action.emit('shelf',     self.script_data)
        elif action == import_act:   self.context_action.emit('import',    self.script_data)
        elif action == copyid_act:   self.context_action.emit('copy_id',   self.script_data)
        elif action == copypath_act: self.context_action.emit('copy_path', self.script_data)

    def set_selected(self, value):
        """Toggle the visual selected state."""
        self._is_selected = value
        self._apply_style(value)

    def mousePressEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton:
            self.selected.emit(self.script_data)


# ─────────────────────────────────────────────────────────────────────────────
# TAG BADGE PILL
# ─────────────────────────────────────────────────────────────────────────────
class TagBadge(QtWidgets.QLabel):
    """A small coloured pill label for a single tag."""

    def __init__(self, tag_text, parent=None):
        """
        :param tag_text: Tag string e.g. ``'batch'``
        :type tag_text: str
        """
        super(TagBadge, self).__init__(f' {tag_text} ', parent)
        color = tag_color(tag_text)
        self.setStyleSheet(f"""
            QLabel {{
                background-color: {color}22;
                color: {color};
                border: 1px solid {color}55;
                border-radius: 3px;
                padding: 1px 4px;
                font-size: 9px;
            }}
        """)


# ─────────────────────────────────────────────────────────────────────────────
# BROWSE PANEL  (left pane)
# ─────────────────────────────────────────────────────────────────────────────
class BrowsePanel(QtWidgets.QScrollArea):
    """
    Scrollable left panel hosting grid cards or list rows.

    :signal script_selected: Emitted with script dict when an item is clicked.
    """

    script_selected = QtCore.Signal(dict)
    context_action  = QtCore.Signal(str, dict)   # bubbled up from cards/rows

    def __init__(self, parent=None):
        super(BrowsePanel, self).__init__(parent)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        self.setStyleSheet("""
            QScrollArea { border: none; background: transparent; }
            QScrollBar:vertical {
                background: #2E2E2E; width: 6px; border-radius: 3px;
            }
            QScrollBar::handle:vertical {
                background: #5A9FD4; border-radius: 3px; min-height: 20px;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
        """)
        self._items     = []
        self._selected  = None
        self._scripts   = []
        self._grid_mode = True
        self._last_cols = 0     # track last column count to avoid redundant rebuilds

    def _calc_cols(self):
        """
        Calculate how many card columns fit in the current viewport width.

        Cards are 152px wide with 8px spacing and 20px margin on each side.

        :return: Number of columns, minimum 1
        :rtype: int
        """
        vw = self.viewport().width()
        col_w = ScriptCard.CARD_W + 8   # card + gap
        margin = 20
        n = max(1, (vw - margin) // col_w)
        return n

    def resizeEvent(self, event):
        """Repopulate grid when column count changes."""
        super(BrowsePanel, self).resizeEvent(event)
        if self._grid_mode and self._scripts:
            cols = self._calc_cols()
            if cols != self._last_cols:
                self._last_cols = cols
                self._rebuild_grid(cols)

    def _rebuild_grid(self, cols):
        """
        Rebuild only the QGridLayout with the new column count.

        Re-uses existing ``ScriptCard`` objects where possible by creating
        fresh ones (cheap) rather than moving widgets between layouts.

        :param cols: Number of columns for the grid
        :type cols: int
        """
        prev_id = self._selected.script_data.get('id') if self._selected else None
        self._items   = []
        self._selected = None

        inner = QtWidgets.QWidget()
        inner.setStyleSheet('QWidget { background: transparent; }')
        lay = QtWidgets.QGridLayout(inner)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(8)

        for idx, s in enumerate(self._scripts):
            card = ScriptCard(s)
            card.selected.connect(self._on_item_selected)
            card.context_action.connect(self.context_action)
            r, c = divmod(idx, cols)
            lay.addWidget(card, r, c)
            self._items.append(card)
            if s.get('id') == prev_id:
                card.set_selected(True)
                self._selected = card

        # fill remainder of last row with spacers
        remainder = len(self._scripts) % cols
        if remainder:
            last_row = len(self._scripts) // cols
            for c in range(remainder, cols):
                sp = QtWidgets.QWidget()
                sp.setFixedSize(ScriptCard.CARD_W, ScriptCard.CARD_H)
                lay.addWidget(sp, last_row, c)

        lay.setRowStretch(lay.rowCount(), 1)
        self.setWidget(inner)

    def populate(self, scripts, grid_mode=True):
        """
        Rebuild the panel from a filtered script list.

        :param scripts: Filtered list from :py:meth:`ScriptCatalog.filter`
        :type scripts: list[dict]
        :param grid_mode: ``True`` for grid cards, ``False`` for list rows
        :type grid_mode: bool
        """
        self._items    = []
        self._selected = None
        self._scripts  = scripts
        self._grid_mode = grid_mode

        inner = QtWidgets.QWidget()
        inner.setStyleSheet('QWidget { background: transparent; }')

        if not scripts:
            lay = QtWidgets.QVBoxLayout(inner)
            lay.setAlignment(QtCore.Qt.AlignCenter)
            lbl = QtWidgets.QLabel('No scripts match.')
            lbl.setStyleSheet('QLabel { color: #444444; font-size: 13px; }')
            lay.addWidget(lbl)
            self._last_cols = 0
        elif grid_mode:
            cols = self._calc_cols()
            self._last_cols = cols
            lay = QtWidgets.QGridLayout(inner)
            lay.setContentsMargins(10, 10, 10, 10)
            lay.setSpacing(8)
            for idx, s in enumerate(scripts):
                card = ScriptCard(s)
                card.selected.connect(self._on_item_selected)
                card.context_action.connect(self.context_action)
                row, col = divmod(idx, cols)
                lay.addWidget(card, row, col)
                self._items.append(card)
            remainder = len(scripts) % cols
            if remainder:
                last_row = len(scripts) // cols
                for col in range(remainder, cols):
                    sp = QtWidgets.QWidget()
                    sp.setFixedSize(ScriptCard.CARD_W, ScriptCard.CARD_H)
                    lay.addWidget(sp, last_row, col)
            lay.setRowStretch(lay.rowCount(), 1)
        else:
            lay = QtWidgets.QVBoxLayout(inner)
            lay.setContentsMargins(8, 8, 8, 8)
            lay.setSpacing(4)
            for s in scripts:
                row = ScriptListItem(s)
                row.selected.connect(self._on_item_selected)
                row.context_action.connect(self.context_action)
                lay.addWidget(row)
                self._items.append(row)
            lay.addStretch()

        self.setWidget(inner)

    def _on_item_selected(self, script_data):
        if self._selected:
            self._selected.set_selected(False)
        for item in self._items:
            if item.script_data.get('id') == script_data.get('id'):
                item.set_selected(True)
                self._selected = item
                break
        self.script_selected.emit(script_data)

    def reselect(self, script_id):
        """
        Re-highlight a previously selected script after a refresh.

        :param script_id: The ``id`` field of the script to reselect
        :type script_id: str
        """
        for item in self._items:
            if item.script_data.get('id') == script_id:
                self._on_item_selected(item.script_data)
                break


# ─────────────────────────────────────────────────────────────────────────────
# DETAIL PANEL  (right pane)
# ─────────────────────────────────────────────────────────────────────────────
class DetailPanel(QtWidgets.QScrollArea):
    """
    Right-hand panel showing full metadata for the selected script.

    Includes an image gallery with thumbnail strip and lightbox access.
    """

    def __init__(self, parent=None):
        super(DetailPanel, self).__init__(parent)
        self._parent_window = parent
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        self.setStyleSheet("""
            QScrollArea { border: none; background: transparent; }
            QScrollBar:vertical {
                background: #2E2E2E; width: 6px; border-radius: 3px;
            }
            QScrollBar::handle:vertical {
                background: #5A9FD4; border-radius: 3px; min-height: 20px;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
        """)
        self._show_placeholder()

    def set_parent_window(self, win):
        """Store the top-level window reference for LightboxDialog."""
        self._parent_window = win

    def resizeEvent(self, event):
        """Clamp content widget width to viewport so nothing bleeds over."""
        super(DetailPanel, self).resizeEvent(event)
        w = self.widget()
        if w:
            w.setMaximumWidth(self.viewport().width())

    def _show_placeholder(self):
        w = QtWidgets.QWidget()
        w.setStyleSheet('QWidget { background: transparent; }')
        lay = QtWidgets.QVBoxLayout(w)
        lbl = QtWidgets.QLabel('Select a script\nto view details')
        lbl.setAlignment(QtCore.Qt.AlignCenter)
        lbl.setStyleSheet('QLabel { color: #444444; font-size: 13px; }')
        lay.addStretch()
        lay.addWidget(lbl)
        lay.addStretch()
        self.setWidget(w)

    def display(self, data):
        """
        Populate the panel with *data*.

        :param data: Script metadata dict (with ``'images'`` list attached)
        :type data: dict
        """
        cat      = data.get('category', 'Utilities')
        color    = cat_color(cat)
        name     = data.get('name', data.get('id', '?'))
        version  = data.get('version', '—')
        author   = data.get('author', '—')
        created  = data.get('created', data.get('date', '—'))
        last_mod = data.get('last_modified', '—')
        desc     = data.get('what_it_does', data.get('description', ''))
        tags     = data.get('tags', [])
        notes    = data.get('notes', '')
        images   = data.get('images', [])
        initial  = name[0].upper() if name else '?'

        w = QtWidgets.QWidget()
        w.setStyleSheet('QWidget { background: transparent; }')
        lay = QtWidgets.QVBoxLayout(w)
        lay.setContentsMargins(14, 14, 14, 14)
        lay.setSpacing(10)

        # name
        name_lbl = QtWidgets.QLabel(name)
        name_lbl.setStyleSheet(
            'QLabel { color: #EEEEEE; font-size: 18px; font-weight: bold; '
            'background: transparent; }'
        )
        name_lbl.setWordWrap(True)
        lay.addWidget(name_lbl)

        # category
        cat_lbl = QtWidgets.QLabel(f'● {cat}')
        cat_lbl.setStyleSheet(
            f'QLabel {{ color: {color}; font-size: 11px; background: transparent; }}'
        )
        lay.addWidget(cat_lbl)

        # gallery (image or fallback initial)
        gallery = GalleryWidget(
            images,
            fallback_color=color,
            fallback_initial=initial,
            parent_window=self._parent_window,
            parent=w
        )
        lay.addWidget(gallery)

        # what it does
        if desc:
            lay.addWidget(self._section_hdr('What it does'))
            dl = QtWidgets.QLabel(desc)
            dl.setWordWrap(True)
            dl.setStyleSheet(
                'QLabel { color: #AAAAAA; font-size: 11px; background: transparent; }'
            )
            lay.addWidget(dl)

        # details table
        lay.addWidget(self._section_hdr('Details'))
        tbl = QtWidgets.QFrame()
        tbl.setStyleSheet(
            'QFrame { background-color: #424242; border-radius: 4px; border: none; }'
        )
        grid = QtWidgets.QGridLayout(tbl)
        grid.setContentsMargins(10, 8, 10, 8)
        grid.setVerticalSpacing(6)
        grid.setHorizontalSpacing(14)
        n_img = len(images)
        for r, (lbl_txt, val_txt) in enumerate([
            ('Category',      cat),
            ('Version',       version),
            ('Author',        author),
            ('Date',          created),
            ('Last Modified', last_mod),
            ('Images',        f'{n_img} file{"s" if n_img != 1 else ""}'),
        ]):
            lw = QtWidgets.QLabel(lbl_txt)
            lw.setStyleSheet(
                'QLabel { color: #666666; font-size: 10px; background: transparent; }'
            )
            vw = QtWidgets.QLabel(val_txt)
            vw.setStyleSheet(
                'QLabel { color: #BBBBBB; font-size: 10px; background: transparent; }'
            )
            grid.addWidget(lw, r, 0)
            grid.addWidget(vw, r, 1)
        grid.setColumnStretch(1, 1)
        lay.addWidget(tbl)

        # tags
        if tags:
            lay.addWidget(self._section_hdr('Tags'))
            tag_row = QtWidgets.QHBoxLayout()
            tag_row.setSpacing(4)
            tag_row.setContentsMargins(0, 0, 0, 0)
            for t in tags:
                tag_row.addWidget(TagBadge(t))
            tag_row.addStretch()
            lay.addLayout(tag_row)

        # notes
        lay.addWidget(self._section_hdr('Notes'))
        notes_box = QtWidgets.QTextEdit()
        notes_box.setPlainText(notes or '')
        notes_box.setPlaceholderText('No notes.')
        notes_box.setReadOnly(True)
        notes_box.setFixedHeight(64)
        notes_box.setStyleSheet("""
            QTextEdit {
                background-color: #303030;
                border: 1px solid #444444;
                border-radius: 4px;
                color: #888888;
                font-size: 10px;
                padding: 4px;
            }
        """)
        lay.addWidget(notes_box)
        lay.addStretch()
        self.setWidget(w)

    @staticmethod
    def _section_hdr(text):
        """
        Build a bold section header with separator.

        :param text: Header text
        :type text: str
        :rtype: QtWidgets.QWidget
        """
        container = QtWidgets.QWidget()
        container.setStyleSheet('QWidget { background: transparent; }')
        vlay = QtWidgets.QVBoxLayout(container)
        vlay.setContentsMargins(0, 4, 0, 0)
        vlay.setSpacing(2)
        lbl = QtWidgets.QLabel(text)
        lbl.setStyleSheet(
            'QLabel { color: #CCCCCC; font-size: 12px; font-weight: bold; '
            'background: transparent; }'
        )
        sep = QtWidgets.QFrame()
        sep.setFrameShape(QtWidgets.QFrame.HLine)
        sep.setStyleSheet(
            'QFrame { color: #3A3A3A; background: #3A3A3A; '
            'max-height: 1px; border: none; }'
        )
        vlay.addWidget(lbl)
        vlay.addWidget(sep)
        return container


# ─────────────────────────────────────────────────────────────────────────────
# SETTINGS DIALOG
# ─────────────────────────────────────────────────────────────────────────────
class SettingsDialog(QtWidgets.QDialog):
    """Settings dialog — configure the catalog JSON file path."""

    def __init__(self, current_path, parent=None):
        """
        :param current_path: Currently configured catalog path
        :type current_path: str
        """
        super(SettingsDialog, self).__init__(parent)
        self.setWindowTitle('Script Collector — Settings')
        self.setFixedSize(500, 170)
        self.setModal(True)
        self.result_path = current_path
        self.setStyleSheet("""
            QDialog   { background-color: #393939; color: #CCCCCC; }
            QLabel    { color: #CCCCCC; font-size: 11px; background: transparent; }
            QLineEdit {
                background-color: #4A4A4A; border: 1px solid #555555;
                border-radius: 3px; padding: 4px 8px;
                color: #CCCCCC; font-size: 11px;
            }
            QLineEdit:focus { border: 1px solid #5A9FD4; }
            QPushButton {
                background-color: #4A4A4A; color: #CCCCCC;
                border-radius: 4px; padding: 4px 10px;
                border: 1px solid #555555;
            }
            QPushButton:hover { border: 1px solid #5A9FD4; }
        """)
        self._build(current_path)

    def _build(self, current_path):
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(10)
        lay.addWidget(QtWidgets.QLabel('Catalog JSON file path:'))

        row = QtWidgets.QHBoxLayout()
        self._path_edit = QtWidgets.QLineEdit(current_path)
        self._path_edit.setFixedHeight(30)
        browse = QtWidgets.QPushButton('Browse…')
        browse.setFixedHeight(30)
        browse.clicked.connect(self._browse)
        row.addWidget(self._path_edit, stretch=1)
        row.addWidget(browse)
        lay.addLayout(row)
        lay.addStretch()

        btns = QtWidgets.QHBoxLayout()
        cancel = QtWidgets.QPushButton('Cancel')
        cancel.setFixedHeight(30)
        cancel.clicked.connect(self.reject)
        save = QtWidgets.QPushButton('Save')
        save.setFixedHeight(30)
        save.setStyleSheet(
            'QPushButton { background-color: #3D7A3D; color: #AAFFAA; '
            'font-weight: bold; border-color: #5CB85C; }'
            'QPushButton:hover { background-color: #4A8A4A; }'
        )
        save.clicked.connect(self._save)
        btns.addStretch()
        btns.addWidget(cancel)
        btns.addWidget(save)
        lay.addLayout(btns)

    def _browse(self):
        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, 'Select catalog JSON',
            os.path.dirname(self._path_edit.text()),
            'JSON Files (*.json)'
        )
        if path:
            self._path_edit.setText(path)

    def _save(self):
        self.result_path = self._path_edit.text().strip()
        self.accept()


# ─────────────────────────────────────────────────────────────────────────────
# HELP DIALOG
# ─────────────────────────────────────────────────────────────────────────────
class HelpDialog(QtWidgets.QDialog):
    """Help popup for ab_ScriptCollector."""

    def __init__(self, parent=None):
        super(HelpDialog, self).__init__(parent)
        self.setWindowTitle('Script Collector — Help')
        self.setFixedSize(430, 430)
        self.setModal(False)
        self.setStyleSheet("""
            QDialog  { background-color: #393939; }
            QLabel   { color: #BBBBBB; background: transparent; }
            QPushButton {
                background-color: #5A9FD4; color: white;
                border-radius: 4px; padding: 5px 16px; border: none;
            }
            QPushButton:hover { background-color: #6BB6E8; }
        """)
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 20)
        lay.setSpacing(10)

        title_lbl = QtWidgets.QLabel('ab_ScriptCollector')
        title_lbl.setStyleSheet(
            'QLabel { color: #EEEEEE; font-size: 15px; font-weight: bold; }'
        )
        lay.addWidget(title_lbl)

        sep = QtWidgets.QFrame()
        sep.setFrameShape(QtWidgets.QFrame.HLine)
        sep.setStyleSheet(
            'QFrame { color: #3A3A3A; background: #3A3A3A; max-height: 1px; border: none; }'
        )
        lay.addWidget(sep)

        text = QtWidgets.QLabel("""
<b>What it does:</b><br>
A Maya-native catalog browser for all ab_ scripts.
Browse, search, filter, and launch scripts without leaving Maya.<br><br>

<b>How it works:</b><br>
Reads <code>ab_catalog.json</code> (same file the website uses).<br>
Set the path via <b>Settings</b> if needed.<br><br>

<b>Image gallery:</b><br>
Card thumbnails automatically use the <code>_01</code> image for each script.<br>
In the detail panel, click any thumbnail in the strip to switch image.<br>
Click the main image to open the full-size lightbox viewer.<br>
Arrow keys navigate between images in the lightbox.<br>
GIF files animate in both the detail panel and the lightbox.<br><br>

<b>Actions:</b><br>
Run — imports and calls show_ui() on the selected script.<br>
Add to Shelf — creates a shelf button on the active tab.<br>
Refresh — reloads the JSON without reopening the window.<br>
Import — copies the script to your Maya scripts folder.<br><br>

<i>Created by ameneu and AI  |  May 2026  |  Version n01_002</i>
        """)
        text.setWordWrap(True)
        text.setStyleSheet('QLabel { color: #AAAAAA; font-size: 11px; }')
        lay.addWidget(text)
        lay.addStretch()

        close_btn = QtWidgets.QPushButton('Close')
        close_btn.setFixedHeight(30)
        close_btn.clicked.connect(self.close)
        lay.addWidget(close_btn, alignment=QtCore.Qt.AlignRight)


# ─────────────────────────────────────────────────────────────────────────────
# MAIN WINDOW
# ─────────────────────────────────────────────────────────────────────────────
class ab_ScriptCollectorUI(QtWidgets.QWidget):
    """
    The ab_ScriptCollector main window.

    Two-panel layout — scrollable script browser (left) and detail panel
    with image gallery (right).
    """

    def __init__(self, parent=None):
        super(ab_ScriptCollectorUI, self).__init__(parent or maya_main_window())
        self.tool_id = TOOL_ID
        self.setWindowTitle('Script Collector')
        self.setWindowFlags(
            QtCore.Qt.FramelessWindowHint | QtCore.Qt.Window | QtCore.Qt.Tool
        )
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        self.resize(960, 650)

        self._drag_pos  = None
        self._catalog   = ScriptCatalog()
        self._current   = None
        self._grid_mode = True
        self._sort_map  = {
            'Date (newest)': 'date_desc',
            'Name A-Z':      'name_asc',
            'Name Z-A':      'name_desc',
            'Category':      'category',
        }

        self._load_catalog_path()
        self._build_ui()
        self._apply_stylesheet()
        self._do_refresh()

    # ── catalog path ──────────────────────────────────────────────────────
    def _load_catalog_path(self):
        key = f'{TOOL_ID}_catalogPath'
        self._catalog_path = (
            cmds.optionVar(query=key) if cmds.optionVar(exists=key)
            else DEFAULT_CATALOG_PATH
        )

    def _save_catalog_path(self, path):
        self._catalog_path = path
        cmds.optionVar(stringValue=(f'{TOOL_ID}_catalogPath', path))

    # ── UI construction ───────────────────────────────────────────────────
    def _build_ui(self):
        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self._build_titlebar(root)
        self._build_toolbar(root)

        splitter = QtWidgets.QSplitter(QtCore.Qt.Horizontal)
        splitter.setHandleWidth(4)
        splitter.setStyleSheet("""
            QSplitter::handle       { background: #2A2A2A; }
            QSplitter::handle:hover { background: #5A9FD4; }
        """)

        left = QtWidgets.QWidget()
        left.setObjectName('left_panel')
        ll = QtWidgets.QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(0)
        self._build_filterbar(ll)
        self._browse = BrowsePanel()
        self._browse.script_selected.connect(self._on_script_selected)
        self._browse.context_action.connect(self._on_context_action)
        ll.addWidget(self._browse)

        right = QtWidgets.QWidget()
        right.setObjectName('right_panel')
        rl = QtWidgets.QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(0)
        sel_hdr = QtWidgets.QLabel('  Selected Script')
        sel_hdr.setFixedHeight(28)
        sel_hdr.setStyleSheet("""
            QLabel {
                color: #555555; font-size: 9px; font-weight: bold;
                background-color: #2A2A2A; letter-spacing: 1px;
            }
        """)
        rl.addWidget(sel_hdr)
        self._detail = DetailPanel()
        self._detail.set_parent_window(self)
        rl.addWidget(self._detail)

        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setSizes([570, 390])
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 0)
        root.addWidget(splitter, stretch=1)

        self._status = QtWidgets.QLabel('  Ready')
        self._status.setFixedHeight(18)
        self._status.setStyleSheet("""
            QLabel {
                background-color: #252525; color: #444444;
                font-size: 9px; padding-left: 8px;
            }
        """)
        root.addWidget(self._status)

    def _build_titlebar(self, parent_layout):
        bar = QtWidgets.QFrame()
        bar.setObjectName('titlebar')
        bar.setFixedHeight(38)
        bar.setStyleSheet(
            'QFrame#titlebar { background-color: #272727; '
            'border-bottom: 1px solid #1E1E1E; }'
        )
        lay = QtWidgets.QHBoxLayout(bar)
        lay.setContentsMargins(12, 0, 8, 0)
        lay.setSpacing(6)

        logo = QtWidgets.QLabel('ab_')
        logo.setStyleSheet(
            'QLabel { color: #5A9FD4; font-size: 13px; font-weight: bold; '
            'background: transparent; }'
        )
        lay.addWidget(logo)

        title = QtWidgets.QLabel('Script Collector')
        title.setStyleSheet(
            'QLabel { color: #DDDDDD; font-size: 14px; '
            'font-weight: bold; background: transparent; }'
        )
        lay.addWidget(title)
        lay.addStretch()

        for icon, tip, fn, hover_color in [
            ('?', 'Help',     self._show_help,     '#5A9FD4'),
            (u'\u2699', 'Settings', self._show_settings, '#F0AD4E'),
            (u'\u00d7', 'Close',    self.close,           '#D9534F'),
        ]:
            btn = QtWidgets.QPushButton(icon)
            btn.setFixedSize(24, 24)
            btn.setToolTip(tip)
            btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: #3A3A3A; color: #888888;
                    border-radius: 12px; font-size: 12px; border: none;
                }}
                QPushButton:hover {{
                    background-color: {hover_color}; color: white;
                }}
            """)
            btn.clicked.connect(fn)
            lay.addWidget(btn)

        parent_layout.addWidget(bar)
        self._titlebar = bar

    def _build_toolbar(self, parent_layout):
        bar = QtWidgets.QFrame()
        bar.setObjectName('toolbar')
        bar.setFixedHeight(46)
        bar.setStyleSheet(
            'QFrame#toolbar { background-color: #2E2E2E; '
            'border-bottom: 1px solid #222222; }'
        )
        lay = QtWidgets.QHBoxLayout(bar)
        lay.setContentsMargins(10, 6, 10, 6)
        lay.setSpacing(6)

        BTN_W = 112
        BTN_H = 32

        def tb_btn(label, accent, tip):
            b = QtWidgets.QPushButton(label)
            b.setFixedSize(BTN_W, BTN_H)
            b.setToolTip(tip)
            b.setStyleSheet(f"""
                QPushButton {{
                    background-color: #3C3C3C; color: #FFFFFF;
                    border-radius: 4px;
                    border: 1px solid #555555; font-size: 11px;
                }}
                QPushButton:hover  {{
                    background-color: #484848;
                    border: 1px solid {accent}; color: {accent};
                }}
                QPushButton:disabled {{ color: #555555; border-color: #333333;
                                        background-color: #2E2E2E; }}
            """)
            return b

        self._run_btn = QtWidgets.QPushButton('Run')
        self._run_btn.setFixedSize(BTN_W, BTN_H)
        self._run_btn.setToolTip('Execute the selected script')
        self._run_btn.setStyleSheet("""
            QPushButton {
                background-color: #2C5A2C; color: #FFFFFF;
                border-radius: 4px;
                border: 1px solid #3D8A3D; font-size: 11px; font-weight: bold;
            }
            QPushButton:hover    { background-color: #3A6A3A; border-color: #5CB85C; }
            QPushButton:disabled { background-color: #2A2A2A; color: #555555;
                                   border-color: #333333; font-weight: normal; }
        """)
        self._run_btn.setEnabled(False)
        self._run_btn.clicked.connect(self._run_script)

        self._shelf_btn = tb_btn('Add to Shelf', '#5A9FD4', 'Create a shelf button')
        self._shelf_btn.setEnabled(False)
        self._shelf_btn.clicked.connect(self._add_to_shelf)

        self._refresh_btn = tb_btn('Refresh', '#F0AD4E', 'Reload the catalog JSON')
        self._refresh_btn.clicked.connect(self._do_refresh)

        self._import_btn = tb_btn('Import', '#E6994D', 'Copy script to Maya scripts folder')
        self._import_btn.setEnabled(False)
        self._import_btn.clicked.connect(self._import_script)

        for b in [self._run_btn, self._shelf_btn,
                  self._refresh_btn, self._import_btn]:
            lay.addWidget(b)

        lay.addStretch()

        more = QtWidgets.QPushButton('...')
        more.setFixedSize(32, BTN_H)
        more.setToolTip('More options')
        more.setStyleSheet("""
            QPushButton {
                background-color: #3C3C3C; color: #AAAAAA;
                border-radius: 4px; border: 1px solid #555555; font-size: 14px;
            }
            QPushButton:hover { border-color: #5A9FD4; color: #5A9FD4;
                                 background-color: #484848; }
        """)
        more.clicked.connect(self._show_more_menu)
        lay.addWidget(more)

        parent_layout.addWidget(bar)

    def _build_filterbar(self, parent_layout):
        bar = QtWidgets.QFrame()
        bar.setFixedHeight(50)
        bar.setStyleSheet(
            'QFrame { background-color: #2E2E2E; border-bottom: 1px solid #222222; }'
        )
        lay = QtWidgets.QHBoxLayout(bar)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(6)

        self._search = QtWidgets.QLineEdit()
        self._search.setPlaceholderText('Search scripts...')
        self._search.setFixedHeight(30)
        self._search.setStyleSheet("""
            QLineEdit {
                background-color: #252525; border: 1px solid #3A3A3A;
                border-radius: 4px; padding: 2px 8px;
                color: #CCCCCC; font-size: 11px;
            }
            QLineEdit:focus { border: 1px solid #5A9FD4; }
        """)
        self._search.textChanged.connect(self._on_filter_changed)
        lay.addWidget(self._search, stretch=1)

        toggle_ss = """
            QPushButton {
                background-color: #383838; color: #666666;
                border: 1px solid #3A3A3A; border-radius: 4px; font-size: 14px;
            }
            QPushButton:checked { color: #5A9FD4; border-color: #5A9FD4;
                                   background-color: #2E3C4A; }
            QPushButton:hover   { border-color: #5A9FD4; }
        """
        self._grid_btn = QtWidgets.QPushButton('#')
        self._grid_btn.setFixedSize(30, 30)
        self._grid_btn.setCheckable(True)
        self._grid_btn.setChecked(True)
        self._grid_btn.setToolTip('Grid view')
        self._grid_btn.setStyleSheet(toggle_ss)
        self._grid_btn.clicked.connect(self._set_grid_mode)

        self._list_btn = QtWidgets.QPushButton('=')
        self._list_btn.setFixedSize(30, 30)
        self._list_btn.setCheckable(True)
        self._list_btn.setToolTip('List view')
        self._list_btn.setStyleSheet(toggle_ss)
        self._list_btn.clicked.connect(self._set_list_mode)

        lay.addWidget(self._grid_btn)
        lay.addWidget(self._list_btn)

        combo_ss = """
            QComboBox {
                background-color: #383838; border: 1px solid #3A3A3A;
                border-radius: 4px; color: #AAAAAA; font-size: 10px;
                padding: 2px 6px;
            }
            QComboBox::drop-down { border: none; width: 16px; }
            QComboBox QAbstractItemView {
                background-color: #383838; color: #CCCCCC;
                selection-background-color: #4A4A4A; border: 1px solid #3A3A3A;
            }
        """

        sort_lbl = QtWidgets.QLabel('Sort:')
        sort_lbl.setStyleSheet('QLabel { color: #555555; font-size: 9px; background: transparent; }')
        self._sort_combo = QtWidgets.QComboBox()
        self._sort_combo.addItems(list(self._sort_map.keys()))
        self._sort_combo.setFixedHeight(30)
        self._sort_combo.setFixedWidth(118)
        self._sort_combo.setStyleSheet(combo_ss)
        self._sort_combo.currentTextChanged.connect(self._on_filter_changed)

        cat_lbl = QtWidgets.QLabel('Cat:')
        cat_lbl.setStyleSheet('QLabel { color: #555555; font-size: 9px; background: transparent; }')
        self._cat_combo = QtWidgets.QComboBox()
        self._cat_combo.addItem('All')
        for c in sorted(CATEGORY_COLORS.keys()):
            self._cat_combo.addItem(c)
        self._cat_combo.setFixedHeight(30)
        self._cat_combo.setFixedWidth(104)
        self._cat_combo.setStyleSheet(combo_ss)
        self._cat_combo.currentTextChanged.connect(self._on_filter_changed)

        for wgt in [sort_lbl, self._sort_combo, cat_lbl, self._cat_combo]:
            lay.addWidget(wgt)

        parent_layout.addWidget(bar)

    def _apply_stylesheet(self):
        self.setStyleSheet("""
            QWidget {
                background-color: #393939; color: #CCCCCC;
                font-family: 'Segoe UI', Arial, sans-serif;
            }
            QWidget#left_panel  { background-color: #393939; }
            QWidget#right_panel { background-color: #363636; }
            QToolTip {
                background-color: #2A2A2A; color: #CCCCCC;
                border: 1px solid #5A9FD4; border-radius: 4px;
                padding: 4px; font-size: 10px;
            }
        """)

    # ── data / refresh ────────────────────────────────────────────────────
    def _do_refresh(self):
        """Reload the catalog JSON and rebuild the browse panel."""
        ok = self._catalog.load(self._catalog_path)
        if ok:
            n = len(self._catalog.scripts)
            self._set_status(
                f'  {n} scripts  |  {os.path.basename(self._catalog_path)}'
            )
        else:
            self._set_status(f'  WARNING  {self._catalog.load_error}')
        self._rebuild_browse()

    def _rebuild_browse(self):
        q        = self._search.text()
        category = self._cat_combo.currentText()
        sort_key = self._sort_map.get(self._sort_combo.currentText(), 'name_asc')
        scripts  = self._catalog.filter(query=q, category=category, sort_key=sort_key)
        self._browse.populate(scripts, grid_mode=self._grid_mode)
        self._set_status(
            f'  {len(scripts)} of {len(self._catalog.scripts)} scripts'
        )
        if self._current:
            self._browse.reselect(self._current.get('id', ''))

    def _set_status(self, msg):
        self._status.setText(msg)

    # ── filter / view ─────────────────────────────────────────────────────
    def _on_filter_changed(self, _=None):
        self._rebuild_browse()

    def _set_grid_mode(self):
        self._grid_mode = True
        self._grid_btn.setChecked(True)
        self._list_btn.setChecked(False)
        self._rebuild_browse()

    def _set_list_mode(self):
        self._grid_mode = False
        self._list_btn.setChecked(True)
        self._grid_btn.setChecked(False)
        self._rebuild_browse()

    # ── selection ─────────────────────────────────────────────────────────
    def _on_script_selected(self, data):
        self._current = data
        self._detail.display(data)
        has_path = bool(data.get('path'))
        self._run_btn.setEnabled(True)
        self._shelf_btn.setEnabled(True)
        self._import_btn.setEnabled(has_path)

    # ── toolbar actions ───────────────────────────────────────────────────
    def _on_context_action(self, action, script_data):
        """
        Dispatch a context-menu action from a card or list row.

        Selects the script in the detail panel first so all action methods
        operate on ``self._current``, then calls the appropriate handler.

        :param action: One of ``'run'``, ``'shelf'``, ``'import'``,
            ``'copy_id'``, ``'copy_path'``
        :type action: str
        :param script_data: Script metadata dict
        :type script_data: dict
        """
        # ensure detail panel shows the right script
        self._on_script_selected(script_data)

        if action == 'run':
            self._run_script()
        elif action == 'shelf':
            self._add_to_shelf()
        elif action == 'import':
            self._import_script()
        elif action == 'copy_id':
            QtWidgets.QApplication.clipboard().setText(script_data.get('id', ''))
            show_vp_message('Copied script ID')
        elif action == 'copy_path':
            resolved = self._resolve_script_path(script_data)
            QtWidgets.QApplication.clipboard().setText(resolved or script_data.get('path', ''))
            show_vp_message('Copied file path')

    def _resolve_script_path(self, s):
        """
        Find the actual file on disk for script entry *s*.

        Searches (in order):
        1. The ``path`` field from the JSON
        2. The ``scripts/`` folder next to ``catalog.json``
        3. The catalog folder itself
        4. Every directory already on ``sys.path``

        The ``file`` key (e.g. ``ab_titleMaker_n01_001.py``) is tried first,
        then ``{id}.py`` as a plain fallback.

        :param s: Script metadata dict
        :type s: dict
        :return: Resolved absolute path, or empty string if not found
        :rtype: str
        """
        json_path   = s.get('path', '')
        script_id   = s.get('id', '')
        fname       = s.get('file', '')            # e.g. ab_titleMaker_n01_001.py
        catalog_dir = os.path.dirname(self._catalog_path)

        candidates = []
        if fname:
            candidates.append(fname)
        candidates.append(f'{script_id}.py')

        search_dirs = [
            os.path.dirname(json_path) if json_path else '',
            os.path.join(catalog_dir, 'scripts'),
            catalog_dir,
        ] + list(sys.path)

        # try exact json_path first
        if json_path and os.path.isfile(json_path):
            return json_path

        for d in search_dirs:
            if not d:
                continue
            for c in candidates:
                full = os.path.join(d, c)
                if os.path.isfile(full):
                    return full
        return ''

    def _load_module(self, resolved_path, script_id):
        """
        Load a Python file by absolute path and register it under *script_id*.

        Uses ``importlib.util.spec_from_file_location`` so version-suffixed
        filenames (e.g. ``ab_foo_n01_001.py``) are imported cleanly as
        ``ab_foo``.  Reloads if already cached.

        :param resolved_path: Absolute path to the .py file
        :type resolved_path: str
        :param script_id: Module name to register in sys.modules
        :type script_id: str
        :return: Loaded module
        """
        script_dir = os.path.dirname(os.path.abspath(resolved_path))
        if script_dir not in sys.path:
            sys.path.insert(0, script_dir)

        if script_id in sys.modules:
            mod = sys.modules[script_id]
            # refresh the spec so reloading picks up the correct file
            spec = importlib.util.spec_from_file_location(script_id, resolved_path)
            spec.loader.exec_module(mod)
        else:
            spec = importlib.util.spec_from_file_location(script_id, resolved_path)
            mod  = importlib.util.module_from_spec(spec)
            sys.modules[script_id] = mod
            spec.loader.exec_module(mod)
        return mod

    def _run_script(self):
        """Execute the selected script's ``show_ui()`` inside Maya."""
        s = self._current
        if not s:
            return
        script_id = s.get('id', '')
        name      = s.get('name', script_id)

        try:
            resolved = self._resolve_script_path(s)

            if resolved:
                mod = self._load_module(resolved, script_id)
                if hasattr(mod, 'show_ui'):
                    mod.show_ui()
                else:
                    # exec in its own namespace as fallback
                    ns = {'__file__': resolved, '__name__': script_id}
                    with open(resolved, 'r', encoding='utf-8') as fh:
                        exec(compile(fh.read(), resolved, 'exec'), ns)
                    if 'show_ui' in ns:
                        ns['show_ui']()
            else:
                # File not found anywhere — try plain import (script may already
                # be on sys.path via Maya's userScriptDir or a .pth file)
                if script_id in sys.modules:
                    mod = importlib.reload(sys.modules[script_id])
                else:
                    mod = importlib.import_module(script_id)
                if hasattr(mod, 'show_ui'):
                    mod.show_ui()
                else:
                    raise FileNotFoundError(
                        f'Could not find "{name}" on disk or in sys.path. '
                        f'Check the catalog path in Settings.'
                    )

            show_vp_message(f'<span style="color:#88DD88">{name} launched</span>')
        except Exception as exc:
            cmds.warning(f'[ScriptCollector] Run failed: {exc}')
            show_vp_message(
                f'<span style="color:#FF6666">Run failed: {exc}</span>', 5000
            )

    def _add_to_shelf(self):
        """Create a shelf button for the selected script."""
        s = self._current
        if not s:
            return
        script_id = s.get('id', '')
        name      = s.get('name', script_id)

        try:
            # Resolve actual file path (same logic as Run)
            resolved = self._resolve_script_path(s)

            shelf_top  = mel.eval('$t=$gShelfTopLevel')
            active_tab = cmds.tabLayout(shelf_top, query=True, selectTab=True)

            if resolved:
                safe_path  = resolved.replace('\\', '/')
                script_dir = os.path.dirname(os.path.abspath(resolved)).replace('\\', '/')
                cmd = (
                    f'import sys, importlib, importlib.util\n'
                    f'_d = r"{script_dir}"\n'
                    f'if _d not in sys.path:\n'
                    f'    sys.path.insert(0, _d)\n'
                    f'_spec = importlib.util.spec_from_file_location("{script_id}", r"{safe_path}")\n'
                    f'_mod  = importlib.util.module_from_spec(_spec)\n'
                    f'import sys as _sys; _sys.modules["{script_id}"] = _mod\n'
                    f'_spec.loader.exec_module(_mod)\n'
                    f'_mod.show_ui()'
                )
            else:
                cmd = (
                    f'import importlib\n'
                    f'import {script_id}\n'
                    f'importlib.reload({script_id})\n'
                    f'{script_id}.show_ui()'
                )

            cmds.shelfButton(
                command=cmd,
                sourceType='python',
                image='commandButton.png',
                label=name,
                annotation=f'{name} - {s.get("category", "")}',
                parent=active_tab,
            )
            show_vp_message(f'<span style="color:#88CCFF">"{name}" added to shelf</span>')
        except Exception as exc:
            cmds.warning(f'[ScriptCollector] Add to shelf failed: {exc}')
            show_vp_message(
                f'<span style="color:#FF6666">Shelf error: {exc}</span>', 5000
            )

    def _import_script(self):
        """Copy the selected script to the user Maya scripts directory."""
        s = self._current
        if not s:
            return
        src = s.get('path', '')
        if not src or not os.path.isfile(src):
            show_vp_message('<span style="color:#FF6666">Source file not found.</span>', 4000)
            return
        dest_dir = cmds.internalVar(userScriptDir=True)
        dest     = os.path.join(dest_dir, os.path.basename(src))
        try:
            shutil.copy2(src, dest)
            show_vp_message(
                f'<span style="color:#FFCC66">Imported {os.path.basename(dest)}</span>'
            )
        except Exception as exc:
            cmds.warning(f'[ScriptCollector] Import failed: {exc}')
            show_vp_message(
                f'<span style="color:#FF6666">Import failed: {exc}</span>', 5000
            )

    def _show_more_menu(self):
        menu = QtWidgets.QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background-color: #3C3C3C; color: #CCCCCC;
                border: 1px solid #484848;
            }
            QMenu::item:selected { background-color: #4A4A4A; }
            QMenu::separator     { height: 1px; background: #484848; }
        """)
        open_cat   = menu.addAction('Open catalog file in editor...')
        reveal_cat = menu.addAction('Reveal catalog folder...')
        menu.addSeparator()
        copy_id   = menu.addAction('Copy script ID')
        copy_path = menu.addAction('Copy file path')
        menu.addSeparator()
        about = menu.addAction(f'Version {TOOL_VERSION}')
        about.setEnabled(False)

        action = menu.exec_(QtGui.QCursor.pos())

        if action == open_cat:
            if os.path.isfile(self._catalog_path):
                os.system(f'xdg-open "{self._catalog_path}" &')
        elif action == reveal_cat:
            folder = os.path.dirname(self._catalog_path)
            if os.path.isdir(folder):
                os.system(f'xdg-open "{folder}" &')
        elif action == copy_id and self._current:
            QtWidgets.QApplication.clipboard().setText(self._current.get('id', ''))
            show_vp_message('Copied script ID')
        elif action == copy_path and self._current:
            QtWidgets.QApplication.clipboard().setText(self._current.get('path', ''))
            show_vp_message('Copied file path')

    def _show_settings(self):
        dlg = SettingsDialog(self._catalog_path, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            self._save_catalog_path(dlg.result_path)
            self._do_refresh()

    def _show_help(self):
        dlg = HelpDialog(parent=self)
        pos = self.mapToGlobal(QtCore.QPoint(self.width() + 8, 40))
        dlg.move(pos)
        dlg.show()

    # ── drag ─────────────────────────────────────────────────────────────
    def mousePressEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton:
            if self._titlebar.geometry().contains(event.pos()):
                self._drag_pos = event.globalPos() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event):
        if self._drag_pos and event.buttons() == QtCore.Qt.LeftButton:
            self.move(event.globalPos() - self._drag_pos)

    def mouseReleaseEvent(self, event):
        self._drag_pos = None

    # ── window position persistence ───────────────────────────────────────
    def closeEvent(self, event):
        """Save window position on close."""
        pos = self.pos()
        cmds.optionVar(iv=(f'{TOOL_ID}_winX', pos.x()))
        cmds.optionVar(iv=(f'{TOOL_ID}_winY', pos.y()))
        super(ab_ScriptCollectorUI, self).closeEvent(event)


# ─────────────────────────────────────────────────────────────────────────────
# PUBLIC ENTRY POINT
# ─────────────────────────────────────────────────────────────────────────────
_instance = None


def show_ui():
    """
    Open (or reopen) the Script Collector window.

    :return: The collector window instance
    :rtype: ab_ScriptCollectorUI
    """
    global _instance
    try:
        _instance.close()
        _instance.deleteLater()
    except Exception:
        pass

    _instance = ab_ScriptCollectorUI()

    x = cmds.optionVar(query=f'{TOOL_ID}_winX') if cmds.optionVar(exists=f'{TOOL_ID}_winX') else 520
    y = cmds.optionVar(query=f'{TOOL_ID}_winY') if cmds.optionVar(exists=f'{TOOL_ID}_winY') else 226
    _instance.move(x, y)
    _instance.show()
    return _instance


# Auto-executable line
if __name__ == '__main__':
    show_ui()


# ── Callable entry point ──────────────────────────────────────────────────
show = show_ui  # alias — call: import ab_scriptCollector_v02; ab_scriptCollector_v02.show()
