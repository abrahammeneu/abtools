#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_3pointLight_v01.py  (was ab_3PointLight)
"""
ab_3PointLight
==============

Creates a professional 3-point Arnold lighting rig for a human-sized
character (~175 cm) positioned at the scene origin.

Generates a Key, Fill, and Rim Arnold area light, each aimed at the
subject's center of interest, with an optional render camera — all
organised under a clean outliner group.

Usage:
    Run directly in Maya's Script Editor, or save as .py and source it.

Requirements:
    * Maya 2020+ with Arnold (MtoA) loaded
    * PySide2 (Maya 2024) or PySide6 (Maya 2025+)

Examples:
    .. code-block:: python

        import ab_3PointLight
        ab_3PointLight.show_ui()

Notes:
    Script created by ameneu and Claude Sonnet 4.6
    Date: 2026-03-16
    Version: n01_001
"""

# ---------------------------------------------------------------------------
# Imports
# ---------------------------------------------------------------------------
import math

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

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

WINDOW_OBJ   = "ab_3PointLight_Win"
WINDOW_TITLE = "3 Point Light"
VERSION      = "n01_001"
SCRIPT_DATE  = "March 2026"

#: Outliner names
GROUP_NAME = "lgt_3PointRig_GRP"
KEY_NAME   = "lgt_Key_LGT"
FILL_NAME  = "lgt_Fill_LGT"
RIM_NAME   = "lgt_Rim_LGT"
CAM_NAME   = "cam_3Point_CAM"

#: Default window position (upper-left corner)
WIN_X, WIN_Y = 520, 226

# ---------------------------------------------------------------------------
# Light positions — calibrated for a 175 cm character at the scene origin.
# Maya default unit = 1 cm.  Character faces +Z.
# ---------------------------------------------------------------------------

#: Center of Interest: chest/face level
_COI = (0.0, 90.0, 0.0)

# Light transforms derived from a verified working aiAreaLight setup.
# Key values are taken directly from the user's scene inspector.
# Fill and Rim are mirrored / repositioned proportionally from the Key.

#: Key — front-right, 45°, elevated  (exact scene-inspector values)
_KEY_POS   = ( 33.0,  49.0,  57.0)
_KEY_ROT   = (-33.0,  49.0,   0.0)   # applied directly, no aimConstraint
_KEY_SIZE  = 10.0
_KEY_RATIO = 1.00

#: Fill — mirrored to front-left, eye level, larger/softer
_FILL_POS   = (-40.0,  35.0,  60.0)
_FILL_ROT   = (-20.0, -45.0,   0.0)
_FILL_SIZE  = 15.0    # larger = softer shadow fill
_FILL_RATIO = 0.50

#: Rim — back-left, high, tight
_RIM_POS   = (-17.0,  12.0, -40.0)
_RIM_ROT   = ( 35.0, -150.0,  0.0)
_RIM_SIZE  =  8.0     # tighter = crisper rim edge
_RIM_RATIO = 0.70

#: Camera — front, eye level, 4.5 m away
_CAM_POS   = (0.0, 140.0, 450.0)
_CAM_FOCAL = 50.0                       # mm — standard portrait

# ---------------------------------------------------------------------------
# Color temperature presets  (r, g, b) per light
# ---------------------------------------------------------------------------

_COLOR_PRESETS = {
    'Warm': {
        'key':  (1.00, 0.93, 0.80),   # warm sunlight key
        'fill': (0.80, 0.88, 1.00),   # cool blue-sky fill
        'rim':  (1.00, 0.98, 0.95),   # near-neutral rim
    },
    'Neutral': {
        'key':  (1.00, 1.00, 1.00),
        'fill': (1.00, 1.00, 1.00),
        'rim':  (1.00, 1.00, 1.00),
    },
    'Cool': {
        'key':  (0.82, 0.91, 1.00),   # cold blue key
        'fill': (1.00, 0.97, 0.88),   # warm amber fill
        'rim':  (0.88, 0.94, 1.00),   # cool-blue rim
    },
}


# ===========================================================================
# Utilities
# ===========================================================================

def _maya_main_window():
    """
    Return Maya's main window as a QWidget.

    :returns: The Maya main window widget.
    :rtype: QtWidgets.QWidget
    """
    ptr = omui.MQtUtil.mainWindow()
    return wrapInstance(int(ptr), QtWidgets.QWidget)


def _msg(text, duration=3000):
    """
    Display a message in the Maya viewport.

    :param text: HTML-formatted message string.
    :type text: str
    :param duration: Fade duration in milliseconds.
    :type duration: int
    """
    try:
        cmds.inViewMessage(amg=text, pos='botCenter', fade=True, fst=duration)
    except Exception:
        print("[ab_3PointLight] " + text)


def _ensure_arnold():
    """
    Confirm that the MtoA (Arnold) plugin is loaded, loading it if needed.

    :raises RuntimeError: If MtoA cannot be loaded.
    """
    try:
        loaded = cmds.pluginInfo('mtoa', query=True, loaded=True)
    except Exception:
        loaded = False

    if not loaded:
        try:
            cmds.loadPlugin('mtoa')
        except Exception as exc:
            raise RuntimeError(
                "MtoA (Arnold) could not be loaded: {}".format(exc)
            )


def _aim_at(transform, target_pos):
    """
    Rotate *transform* so its local -Z axis points toward *target_pos*.

    Uses a temporary locator and :func:`cmds.aimConstraint`, then bakes
    and cleans up so no constraints remain in the scene.

    :param transform: Name of the Maya transform node to rotate.
    :type transform: str
    :param target_pos: World-space (x, y, z) position to aim toward.
    :type target_pos: tuple[float, float, float]
    """
    loc = cmds.spaceLocator(name='_ab3pl_tmpAim_')[0]
    cmds.xform(loc, translation=list(target_pos), worldSpace=True)
    constraint = cmds.aimConstraint(
        loc,
        transform,
        aimVector=(0.0, 0.0, -1.0),
        upVector=(0.0, 1.0, 0.0),
        worldUpType='vector',
        worldUpVector=(0.0, 1.0, 0.0),
        maintainOffset=False,
    )[0]
    cmds.delete(constraint)
    cmds.delete(loc)


def _create_area_light(name, position, rotation, size, intensity, color_rgb,
                       specular=1.0, diffuse=1.0):
    """
    Create a named Arnold area light (``aiAreaLight``) in the scene.

    Creates the transform and shape explicitly with ``createNode``, then
    registers the light into ``defaultLightSet`` via ``cmds.sets`` so
    Arnold picks it up.  This is the most reliable approach across all
    MtoA versions.

    :param name: Desired transform node name.
    :type name: str
    :param position: World-space (x, y, z) translation.
    :type position: tuple[float, float, float]
    :param rotation: World-space (rx, ry, rz) Euler rotation in degrees.
    :type rotation: tuple[float, float, float]
    :param size: Uniform scale value — controls light size and softness.
    :type size: float
    :param intensity: Light intensity value.
    :type intensity: float
    :param color_rgb: (r, g, b) colour, range 0–1.
    :type color_rgb: tuple[float, float, float]
    :param specular: Specular contribution weight (0–1).
    :type specular: float
    :param diffuse: Diffuse contribution weight (0–1).
    :type diffuse: float
    :returns: ``(transform_name, shape_name)``
    :rtype: tuple[str, str]
    """
    # Step 1 — create transform and shape explicitly.
    transform = cmds.createNode('transform', name=name, skipSelect=True)
    shape     = cmds.createNode(
        'aiAreaLight',
        name=name + 'Shape',
        parent=transform,
        skipSelect=True,
    )

    # Step 2 — set position, rotation, scale on the transform.
    cmds.setAttr(transform + '.translateX', position[0])
    cmds.setAttr(transform + '.translateY', position[1])
    cmds.setAttr(transform + '.translateZ', position[2])
    cmds.setAttr(transform + '.rotateX',    rotation[0])
    cmds.setAttr(transform + '.rotateY',    rotation[1])
    cmds.setAttr(transform + '.rotateZ',    rotation[2])
    cmds.setAttr(transform + '.scaleX',     size)
    cmds.setAttr(transform + '.scaleY',     size)
    cmds.setAttr(transform + '.scaleZ',     size)

    # Step 3 — register in defaultLightSet so Arnold renders it.
    cmds.sets(transform, edit=True, addElement='defaultLightSet')

    # Step 4 — set light attributes on the shape.
    cmds.setAttr(shape + '.intensity', intensity)
    cmds.setAttr(shape + '.color',
                 color_rgb[0], color_rgb[1], color_rgb[2],
                 type='double3')
    cmds.setAttr(shape + '.normalize', 1)

    # Specular / diffuse contribution weights — attribute name varies by MtoA.
    for _attr, _val in (('.specular', specular), ('.diffuse', diffuse)):
        try:
            cmds.setAttr(shape + _attr, _val)
        except Exception:
            pass

    return transform, shape


# ===========================================================================
# Core functions
# ===========================================================================

def _resolve_target(target_name):
    """
    Compute the bounding-box center, half-diagonal, and per-light positions
    for the given target object, or fall back to the default character values.

    When a valid target is supplied the lights are placed by:

    1. Normalising each light's reference direction vector from the origin.
    2. Scaling that vector to ``BB_half_diagonal * clearance``.
    3. Translating by the BB centre so the rig wraps the target.

    The camera uses the same centre and is placed at
    ``BB_half_diagonal * cam_clearance`` along the +Z axis.

    :param target_name: Maya node name to inspect, or empty string.
    :type target_name: str
    :returns: dict with keys ``coi``, ``key_pos``, ``fill_pos``,
              ``rim_pos``, ``cam_pos``, ``light_scale``.
    :rtype: dict
    """
    # ── Reference direction unit vectors (from the default positions) ──────
    def _norm(v):
        mag = math.sqrt(sum(x * x for x in v))
        return tuple(x / mag for x in v) if mag > 1e-6 else v

    key_dir  = _norm(_KEY_POS)
    fill_dir = _norm(_FILL_POS)
    rim_dir  = _norm(_RIM_POS)

    # Reference distance of the Key in the default (no-target) setup
    _ref_dist = math.sqrt(sum(x * x for x in _KEY_POS))   # ~82 units

    if target_name and cmds.objExists(target_name):
        bb = cmds.xform(target_name, query=True,
                        boundingBox=True, worldSpace=True)
        # BB corners: (xmin, ymin, zmin,  xmax, ymax, zmax)
        cx = (bb[0] + bb[3]) * 0.5
        cy = (bb[1] + bb[4]) * 0.5
        cz = (bb[2] + bb[5]) * 0.5
        coi = (cx, cy, cz)

        # Half-diagonal = radius of the bounding sphere
        hd = math.sqrt(
            ((bb[3] - bb[0]) * 0.5) ** 2 +
            ((bb[4] - bb[1]) * 0.5) ** 2 +
            ((bb[5] - bb[2]) * 0.5) ** 2
        )

        # Keep a sensible minimum so tiny objects still get a decent rig
        hd = max(hd, 5.0)

        # Clearance multipliers — how many half-diagonals away each light sits
        # 2.8 keeps lights well outside even elongated meshes
        light_clearance = 2.8
        cam_clearance   = 3.5

        dist = hd * light_clearance

        key_pos  = (cx + key_dir[0]  * dist,
                    cy + key_dir[1]  * dist,
                    cz + key_dir[2]  * dist)
        fill_pos = (cx + fill_dir[0] * dist,
                    cy + fill_dir[1] * dist,
                    cz + fill_dir[2] * dist)
        rim_pos  = (cx + rim_dir[0]  * dist,
                    cy + rim_dir[1]  * dist,
                    cz + rim_dir[2]  * dist)

        cam_dist = hd * cam_clearance
        cam_pos  = (cx, cy, cz + cam_dist)

        # Scale lights proportionally; keep _KEY_SIZE as reference baseline
        light_scale = _KEY_SIZE * (hd * light_clearance / _ref_dist)
        light_scale = max(light_scale, 1.0)

    else:
        # No target — use the verified default values
        coi         = _COI
        key_pos     = _KEY_POS
        fill_pos    = _FILL_POS
        rim_pos     = _RIM_POS
        cam_pos     = _CAM_POS
        light_scale = None   # signals: use per-light _XXX_SIZE constants

    return {
        'coi':         coi,
        'key_pos':     key_pos,
        'fill_pos':    fill_pos,
        'rim_pos':     rim_pos,
        'cam_pos':     cam_pos,
        'light_scale': light_scale,
    }


def build_rig(intensity=5050.0, color_preset='Neutral',
              create_camera=True, create_group=True, target_name=''):
    """
    Build the 3-point Arnold lighting rig in the current Maya scene.

    When *target_name* is supplied the lights are automatically placed
    outside the target's bounding sphere with a clearance multiplier of
    **2.8 × half-diagonal**, ensuring no light penetrates the mesh.
    The camera sits at **3.5 × half-diagonal** along +Z from BB centre.

    All nodes are wrapped in a single undo chunk.

    :param intensity: Base intensity for the Key light.
                      Fill = 50 %, Rim = 70 % of this value.
    :type intensity: float
    :param color_preset: Colour temperature preset name.
                         One of ``'Warm'``, ``'Neutral'``, ``'Cool'``.
    :type color_preset: str
    :param create_camera: If ``True``, create a 50 mm render camera.
    :type create_camera: bool
    :param create_group: If ``True``, parent all nodes under
                         ``lgt_3PointRig_GRP``.
    :type create_group: bool
    :param target_name: Maya node/group to wrap the rig around.
                        Leave empty to use the default character position.
    :type target_name: str
    :raises RuntimeError: If MtoA is unavailable or nodes already exist.
    """
    _ensure_arnold()

    # Guard against duplicate rigs
    existing = [n for n in (GROUP_NAME, KEY_NAME, FILL_NAME, RIM_NAME)
                if cmds.objExists(n)]
    if existing:
        _msg("<span style='color:#F0AD4E;'>Rig already exists — "
             "remove it first.</span>", 4000)
        return

    # ── Resolve positions from target BB (or use defaults) ─────────────────
    t       = _resolve_target(target_name)
    coi     = t['coi']
    key_pos = t['key_pos']
    fil_pos = t['fill_pos']
    rim_pos = t['rim_pos']
    cam_pos = t['cam_pos']
    lscale  = t['light_scale']   # None when no target

    key_size  = lscale if lscale is not None else _KEY_SIZE
    fill_size = (lscale * (_FILL_SIZE / _KEY_SIZE)
                 if lscale is not None else _FILL_SIZE)
    rim_size  = (lscale * (_RIM_SIZE  / _KEY_SIZE)
                 if lscale is not None else _RIM_SIZE)

    colors   = _COLOR_PRESETS.get(color_preset, _COLOR_PRESETS['Neutral'])
    key_int  = intensity * _KEY_RATIO
    fill_int = intensity * _FILL_RATIO
    rim_int  = intensity * _RIM_RATIO

    created = []

    cmds.undoInfo(openChunk=True, chunkName='ab_3PointLight_build')
    try:
        # -- Key light -------------------------------------------------------
        key_t, _ = _create_area_light(
            KEY_NAME,
            key_pos, _KEY_ROT, key_size,
            key_int, colors['key'],
            specular=1.0,
            diffuse=1.0,
        )
        # When a target is used, aim the light at BB centre
        if target_name and cmds.objExists(target_name):
            _aim_at(key_t, coi)
        created.append(key_t)

        # -- Fill light -------------------------------------------------------
        fill_t, _ = _create_area_light(
            FILL_NAME,
            fil_pos, _FILL_ROT, fill_size,
            fill_int, colors['fill'],
            specular=0.0,
            diffuse=1.0,
        )
        if target_name and cmds.objExists(target_name):
            _aim_at(fill_t, coi)
        created.append(fill_t)

        # -- Rim light --------------------------------------------------------
        rim_t, _ = _create_area_light(
            RIM_NAME,
            rim_pos, _RIM_ROT, rim_size,
            rim_int, colors['rim'],
            specular=1.0,
            diffuse=1.0,
        )
        if target_name and cmds.objExists(target_name):
            _aim_at(rim_t, coi)
        created.append(rim_t)

        # -- Render camera ---------------------------------------------------
        if create_camera:
            dist = math.sqrt(
                sum((cam_pos[i] - coi[i]) ** 2 for i in range(3))
            )
            cam_result    = cmds.camera(
                name=CAM_NAME,
                focalLength=_CAM_FOCAL,
                centerOfInterest=dist,
            )
            cam_transform = cam_result[0]
            cmds.xform(cam_transform,
                       translation=list(cam_pos), worldSpace=True)
            _aim_at(cam_transform, coi)
            created.append(cam_transform)

        # -- Group -----------------------------------------------------------
        if create_group:
            cmds.group(created, name=GROUP_NAME)

    except Exception:
        cmds.undoInfo(closeChunk=True)
        raise

    cmds.undoInfo(closeChunk=True)

    mode = "target: {}".format(target_name) if (
        target_name and cmds.objExists(target_name)) else "default position"
    _msg("<hl>3 Point Rig</hl> — built  ({})".format(mode), 3000)


def remove_rig():
    """
    Delete the 3-point lighting rig from the current scene.

    Removes the top-level group when it exists; otherwise removes
    individual named light transforms and the camera.
    Wrapped in a single undo chunk.
    """
    targets = []

    if cmds.objExists(GROUP_NAME):
        targets.append(GROUP_NAME)
    else:
        for node in (KEY_NAME, FILL_NAME, RIM_NAME, CAM_NAME):
            if cmds.objExists(node):
                targets.append(node)

    if not targets:
        _msg("<span style='color:#F0AD4E;'>No 3-point rig found "
             "in scene.</span>", 3000)
        return

    cmds.undoInfo(openChunk=True, chunkName='ab_3PointLight_remove')
    try:
        cmds.delete(targets)
    finally:
        cmds.undoInfo(closeChunk=True)

    _msg("<hl>3 Point Rig</hl> — removed.", 3000)


# ===========================================================================
# UI
# ===========================================================================

class ThreePointLightUI(_AbClickAway, QtWidgets.QWidget):
    """
    Compact AB_UI-style panel for the 3-point Arnold lighting rig.

    Presents all rig parameters in a small frameless window:
    target selection, intensity, colour temperature, camera/group
    options, and Build / Remove actions.

    Settings are persisted across Maya sessions via ``optionVar``.

    :ivar colors: AB_UI colour palette dictionary.
    :ivar base_font_size: Base font size used throughout the UI.
    """

    def __init__(self, parent=None):
        """
        Initialise the UI widget.

        :param parent: Optional Qt parent widget.
        :type parent: QtWidgets.QWidget or None
        """
        super(ThreePointLightUI, self).__init__(
            parent or _maya_main_window()
        )

        self.setWindowTitle(WINDOW_TITLE)
        self.setObjectName(WINDOW_OBJ)
        self.setWindowFlags(QtCore.Qt.FramelessWindowHint | QtCore.Qt.Window)
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        self.setFixedSize(304, 388)

        self._drag_pos = None

        self.colors = {
            'bg_primary':   '#393939',
            'bg_secondary': '#4A4A4A',
            'accent':       '#5A9FD4',
            'accent_hover': '#6BB6E8',
            'success':      '#5CB85C',
            'warning':      '#F0AD4E',
            'danger':       '#D9534F',
            'text':         '#CCCCCC',
            'text_muted':   '#888888',
        }
        self.base_font_size = 13

        self._load_prefs()
        self._build_ui()
        self.move(WIN_X, WIN_Y)

    # ------------------------------------------------------------------
    # Preferences
    # ------------------------------------------------------------------

    def _load_prefs(self):
        """Load persisted optionVar settings into instance variables."""
        def _ov_int(key, default):
            return cmds.optionVar(query=key) \
                if cmds.optionVar(exists=key) else default

        self._pref_intensity  = _ov_int('ab3pl_intensity',   5050)
        self._pref_color_idx  = _ov_int('ab3pl_color_idx',   1)
        self._pref_create_cam = bool(_ov_int('ab3pl_create_cam', 1))
        self._pref_create_grp = bool(_ov_int('ab3pl_create_grp', 1))

    def _save_prefs(self):
        """Persist current UI state to optionVars."""
        cmds.optionVar(intValue=('ab3pl_intensity',
                                 self.intensity_spin.value()))
        cmds.optionVar(intValue=('ab3pl_color_idx',
                                 self._active_color_idx()))
        cmds.optionVar(intValue=('ab3pl_create_cam',
                                 int(self.cam_check.isChecked())))
        cmds.optionVar(intValue=('ab3pl_create_grp',
                                 int(self.grp_check.isChecked())))

    def _active_color_idx(self):
        """
        Return index of the currently selected colour-temperature radio.

        :returns: 0 = Warm, 1 = Neutral, 2 = Cool.
        :rtype: int
        """
        for i, rb in enumerate(self._color_radios):
            if rb.isChecked():
                return i
        return 1

    def _active_color_name(self):
        """
        Return the name of the active colour-temperature preset.

        :returns: ``'Warm'``, ``'Neutral'``, or ``'Cool'``.
        :rtype: str
        """
        return ['Warm', 'Neutral', 'Cool'][self._active_color_idx()]

    # ------------------------------------------------------------------
    # Build UI
    # ------------------------------------------------------------------

    def _build_ui(self):
        """Construct all layout sections and child widgets."""
        self._apply_styles()

        main = QtWidgets.QVBoxLayout(self)
        main.setContentsMargins(7, 7, 7, 7)
        main.setSpacing(4)

        self._build_header(main)
        self._build_target_row(main)
        self._build_intensity_row(main)
        self._build_color_row(main)
        self._build_options_row(main)
        self._build_actions(main)
        main.addStretch()

    # ------------------------------------------------------------------

    def _apply_styles(self):
        """Apply the AB_UI global stylesheet."""
        fs = self.base_font_size
        c  = self.colors
        self.setStyleSheet(f"""
            QWidget {{
                background-color: {c['bg_primary']};
                color: {c['text']};
                font-family: 'Segoe UI', Arial, sans-serif;
                font-size: {fs}px;
                border-radius: 8px;
            }}
            QLabel {{
                background: transparent;
                border: none;
                padding: 1px;
            }}
            QPushButton {{
                background-color: {c['bg_secondary']};
                color: {c['text']};
                border-radius: 4px;
                padding: 4px 6px;
                font-weight: bold;
                border: 1px solid {c['bg_secondary']};
                font-size: {fs - 1}px;
            }}
            QPushButton:hover {{
                border: 1px solid {c['accent']};
            }}
            QLineEdit {{
                background-color: {c['bg_secondary']};
                border: 1px solid {c['bg_secondary']};
                border-radius: 3px;
                padding: 3px 4px;
                font-size: {fs - 1}px;
                color: {c['text']};
            }}
            QLineEdit:focus {{
                border: 1px solid {c['accent']};
            }}
            QSpinBox {{
                background-color: {c['bg_secondary']};
                border: 1px solid {c['bg_secondary']};
                border-radius: 3px;
                padding: 2px 4px;
                font-size: {fs - 1}px;
                color: {c['text']};
            }}
            QCheckBox {{
                color: {c['text']};
                font-size: {fs - 1}px;
                spacing: 6px;
            }}
            QCheckBox::indicator {{
                width: 14px; height: 14px;
                border-radius: 3px;
                border: 2px solid {c['accent']};
                background-color: {c['bg_primary']};
            }}
            QCheckBox::indicator:checked {{
                background-color: {c['success']};
                border: 2px solid {c['success']};
            }}
            QRadioButton {{
                color: {c['text']};
                font-size: {fs - 1}px;
                spacing: 4px;
            }}
            QRadioButton::indicator {{
                width: 12px; height: 12px;
                border-radius: 6px;
                border: 2px solid {c['accent']};
                background-color: {c['bg_primary']};
            }}
            QRadioButton::indicator:checked {{
                background-color: {c['accent']};
                border: 2px solid {c['accent']};
            }}
            QSlider::groove:horizontal {{
                height: 4px;
                background: {c['bg_secondary']};
                border-radius: 2px;
            }}
            QSlider::handle:horizontal {{
                background: {c['accent']};
                width: 12px;
                height: 12px;
                border-radius: 6px;
                margin: -4px 0;
            }}
            QSlider::sub-page:horizontal {{
                background: {c['accent']};
                border-radius: 2px;
            }}
            QToolTip {{
                background-color: {c['bg_primary']};
                color: {c['text']};
                border: 1px solid {c['accent']};
                border-radius: 4px;
                padding: 4px;
                font-size: {fs}px;
            }}
        """)

    def _sep(self):
        """
        Create a 1-pixel horizontal separator line.

        :returns: A styled QFrame separator widget.
        :rtype: QtWidgets.QFrame
        """
        line = QtWidgets.QFrame()
        line.setFrameShape(QtWidgets.QFrame.HLine)
        line.setFixedHeight(1)
        line.setStyleSheet(
            "background-color: #505050; border: none; border-radius: 0px;"
        )
        return line

    def _section_lbl(self, text):
        """
        Create a muted uppercase section heading label.

        :param text: Label text.
        :type text: str
        :returns: Styled QLabel.
        :rtype: QtWidgets.QLabel
        """
        lbl = QtWidgets.QLabel(text.upper())
        lbl.setStyleSheet(
            f"color: {self.colors['text_muted']};"
            f"font-size: {self.base_font_size - 2}px;"
            "font-weight: bold; letter-spacing: 1px; padding: 0px;"
        )
        return lbl

    def _circle_btn(self, text, bg, hover):
        """
        Create a 20×20 circular icon button.

        :param text: Button label (single char or emoji).
        :type text: str
        :param bg: Background colour hex.
        :type bg: str
        :param hover: Hover background colour hex.
        :type hover: str
        :returns: Styled QPushButton.
        :rtype: QtWidgets.QPushButton
        """
        btn = QtWidgets.QPushButton(text)
        btn.setFixedSize(20, 20)
        btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {bg};
                color: white;
                border-radius: 10px;
                font-size: {self.base_font_size}px;
                padding: 0px;
                border: none;
                font-weight: bold;
            }}
            QPushButton:hover {{ background-color: {hover}; }}
        """)
        return btn

    # ------------------------------------------------------------------

    def _build_header(self, layout):
        """
        Build the draggable title bar with Help (?) and Close (×) buttons.

        :param layout: Parent layout to append the header row to.
        :type layout: QtWidgets.QVBoxLayout
        """
        row = QtWidgets.QHBoxLayout()
        row.setSpacing(4)

        title = QtWidgets.QLabel(WINDOW_TITLE)
        title.setStyleSheet(
            f"font-size: {self.base_font_size + 1}px; font-weight: bold;"
            f"color: {self.colors['text']};"
        )

        help_btn  = self._circle_btn("?", self.colors['accent'],
                                     self.colors['accent_hover'])
        close_btn = self._circle_btn("×", self.colors['danger'], '#E06060')

        help_btn.setToolTip("Help")
        close_btn.setToolTip("Close")
        help_btn.clicked.connect(self._show_help)
        close_btn.clicked.connect(self.close)

        row.addWidget(title)
        row.addStretch()
        row.addWidget(help_btn)
        row.addWidget(close_btn)

        layout.addLayout(row)
        layout.addWidget(self._sep())

    def _build_target_row(self, layout):
        """
        Build the target-object text field and Get-Selection button.

        :param layout: Parent layout.
        :type layout: QtWidgets.QVBoxLayout
        """
        layout.addWidget(self._section_lbl("Target"))

        row = QtWidgets.QHBoxLayout()
        row.setSpacing(4)

        self.target_field = QtWidgets.QLineEdit()
        self.target_field.setPlaceholderText("Object name  (blank = origin)")
        self.target_field.setFixedHeight(24)
        self.target_field.setToolTip(
            "Enter the name of a scene object to aim the lights at.\n"
            "Leave blank to use the default character position (0, 90, 0)."
        )

        sel_btn = QtWidgets.QPushButton("↑ Sel")
        sel_btn.setFixedSize(52, 24)
        sel_btn.setToolTip("Set target from current selection")
        sel_btn.clicked.connect(self._use_selection)

        row.addWidget(self.target_field)
        row.addWidget(sel_btn)
        layout.addLayout(row)
        layout.addWidget(self._sep())

    def _build_intensity_row(self, layout):
        """
        Build the master intensity slider + spin-box row.

        :param layout: Parent layout.
        :type layout: QtWidgets.QVBoxLayout
        """
        layout.addWidget(self._section_lbl("Intensity  (Key base)"))

        row = QtWidgets.QHBoxLayout()
        row.setSpacing(6)

        self.intensity_slider = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self.intensity_slider.setRange(100, 10000)
        self.intensity_slider.setValue(self._pref_intensity)

        self.intensity_spin = QtWidgets.QSpinBox()
        self.intensity_spin.setRange(100, 10000)
        self.intensity_spin.setValue(self._pref_intensity)
        self.intensity_spin.setFixedWidth(62)
        self.intensity_spin.setFixedHeight(24)
        self.intensity_spin.setToolTip(
            "Key light intensity.  Fill = 50 %,  Rim = 70 % of this value."
        )

        self.intensity_slider.valueChanged.connect(self.intensity_spin.setValue)
        self.intensity_spin.valueChanged.connect(self.intensity_slider.setValue)

        row.addWidget(self.intensity_slider)
        row.addWidget(self.intensity_spin)
        layout.addLayout(row)

        ratio_lbl = QtWidgets.QLabel("Key 100%  ·  Fill 50%  ·  Rim 70%")
        ratio_lbl.setStyleSheet(
            f"font-size: {self.base_font_size - 2}px;"
            f"color: {self.colors['text_muted']};"
        )
        layout.addWidget(ratio_lbl)
        layout.addWidget(self._sep())

    def _build_color_row(self, layout):
        """
        Build the colour-temperature radio-button row.

        :param layout: Parent layout.
        :type layout: QtWidgets.QVBoxLayout
        """
        layout.addWidget(self._section_lbl("Color Temperature"))

        row = QtWidgets.QHBoxLayout()
        row.setSpacing(10)
        self._color_radios = []

        for i, lbl in enumerate(['Warm', 'Neutral', 'Cool']):
            rb = QtWidgets.QRadioButton(lbl)
            rb.setChecked(i == self._pref_color_idx)
            self._color_radios.append(rb)
            row.addWidget(rb)

        row.addStretch()
        layout.addLayout(row)
        layout.addWidget(self._sep())

    def _build_options_row(self, layout):
        """
        Build the Create Camera / Group Lights checkboxes.

        :param layout: Parent layout.
        :type layout: QtWidgets.QVBoxLayout
        """
        layout.addWidget(self._section_lbl("Options"))

        row = QtWidgets.QHBoxLayout()
        row.setSpacing(18)

        self.cam_check = QtWidgets.QCheckBox("Create Camera")
        self.cam_check.setChecked(self._pref_create_cam)
        self.cam_check.setToolTip(
            "Add a 50 mm render camera (cam_3Point_CAM) aimed at the target."
        )

        self.grp_check = QtWidgets.QCheckBox("Group Lights")
        self.grp_check.setChecked(self._pref_create_grp)
        self.grp_check.setToolTip(
            "Parent all lights (and camera) under lgt_3PointRig_GRP."
        )

        row.addWidget(self.cam_check)
        row.addWidget(self.grp_check)
        row.addStretch()
        layout.addLayout(row)
        layout.addWidget(self._sep())

    def _build_actions(self, layout):
        """
        Build the Build Rig and Remove Rig action buttons.

        :param layout: Parent layout.
        :type layout: QtWidgets.QVBoxLayout
        """
        fs = self.base_font_size

        build_btn = QtWidgets.QPushButton("▶  BUILD RIG")
        build_btn.setFixedHeight(32)
        build_btn.setToolTip("Create the 3-point Arnold lighting rig")
        build_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['success']};
                color: white;
                font-size: {fs}px;
                font-weight: bold;
                border-radius: 4px;
                border: none;
            }}
            QPushButton:hover {{ background-color: #4DBD4D; }}
        """)
        build_btn.clicked.connect(self._on_build)

        remove_btn = QtWidgets.QPushButton("✕  REMOVE RIG")
        remove_btn.setFixedHeight(26)
        remove_btn.setToolTip("Delete the 3-point rig from the scene")
        remove_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['danger']};
                color: white;
                font-size: {fs - 1}px;
                border-radius: 4px;
                border: none;
            }}
            QPushButton:hover {{ background-color: #E05050; }}
        """)
        remove_btn.clicked.connect(self._on_remove)

        layout.addWidget(build_btn)
        layout.addWidget(remove_btn)

    # ------------------------------------------------------------------
    # Slots
    # ------------------------------------------------------------------

    def _use_selection(self):
        """Fill the target field with the first selected Maya object."""
        sel = cmds.ls(selection=True)
        if sel:
            self.target_field.setText(sel[0])
        else:
            _msg("<span style='color:#F0AD4E;'>Nothing selected.</span>")

    def _on_build(self):
        """Gather UI values, save prefs, and call :func:`build_rig`."""
        self._save_prefs()
        try:
            build_rig(
                intensity=float(self.intensity_spin.value()),
                color_preset=self._active_color_name(),
                create_camera=self.cam_check.isChecked(),
                create_group=self.grp_check.isChecked(),
                target_name=self.target_field.text().strip(),
            )
        except Exception as exc:
            _msg(f"<span style='color:#D9534F;'>Error: {exc}</span>", 5000)
            raise

    def _on_remove(self):
        """Call :func:`remove_rig`."""
        remove_rig()

    # ------------------------------------------------------------------
    # Help dialog
    # ------------------------------------------------------------------

    def _show_help(self):
        """Display the help popup window next to the main panel."""
        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle("Help  —  " + WINDOW_TITLE)
        dlg.setFixedSize(370, 360)
        dlg.setStyleSheet(f"""
            QDialog {{
                background-color: {self.colors['bg_primary']};
                color: {self.colors['text']};
            }}
        """)

        # Position to the right of the main window
        gp = self.mapToGlobal(self.rect().topRight())
        dlg.move(gp.x() + 10, gp.y())

        lyt = QtWidgets.QVBoxLayout(dlg)
        lyt.setContentsMargins(16, 14, 16, 14)
        lyt.setSpacing(10)

        body = QtWidgets.QLabel(f"""
<b style='font-size:14px;'>ab_3PointLight</b><br><br>

<b>What it does:</b><br>
Builds a professional Arnold 3-point lighting rig calibrated for a
175 cm character at the scene origin (Maya units = 1 cm).<br><br>

<b>Lights created:</b><br>
&nbsp;• <b>lgt_Key_LGT</b> — Main light · front-right 45° · elevated ·
80×80 cm area<br>
&nbsp;• <b>lgt_Fill_LGT</b> — Shadow fill · front-left · eye-level ·
120×120 cm area · diffuse only<br>
&nbsp;• <b>lgt_Rim_LGT</b> — Rim/back · back-left · high ·
60×60 cm area<br>
&nbsp;• <b>cam_3Point_CAM</b> — Optional 50 mm render camera<br><br>

<b>How to use:</b><br>
1. (Optional) Select your character and click <i>↑ Sel</i> to aim at
it automatically.<br>
2. Adjust intensity and colour temperature.<br>
3. Click <b>BUILD RIG</b>.  Undo with <i>Ctrl+Z</i> to remove all at
once.<br>
4. Use <b>REMOVE RIG</b> to delete the group cleanly.<br><br>

<i>Created by ameneu and AI &nbsp;·&nbsp;
{SCRIPT_DATE} &nbsp;·&nbsp; v.{VERSION}</i>
        """)
        body.setWordWrap(True)
        body.setStyleSheet(
            f"font-size: {self.base_font_size - 1}px; padding: 2px;"
        )
        lyt.addWidget(body)

        close_btn = QtWidgets.QPushButton("Close")
        close_btn.setFixedHeight(28)
        close_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['accent']};
                color: white;
                font-size: {self.base_font_size}px;
                border-radius: 4px;
                border: none;
            }}
            QPushButton:hover {{
                background-color: {self.colors['accent_hover']};
            }}
        """)
        close_btn.clicked.connect(dlg.close)
        lyt.addWidget(close_btn)

        dlg.exec_()

    # ------------------------------------------------------------------
    # Drag / move
    # ------------------------------------------------------------------

    def mousePressEvent(self, event):
        """Start window drag on left-click."""
        if event.button() == QtCore.Qt.LeftButton:
            self._drag_pos = (
                event.globalPos() - self.frameGeometry().topLeft()
            )

    def mouseMoveEvent(self, event):
        """Move the window while dragging."""
        if self._drag_pos and event.buttons() == QtCore.Qt.LeftButton:
            self.move(event.globalPos() - self._drag_pos)

    def mouseReleaseEvent(self, event):
        """End drag."""
        self._drag_pos = None


# ===========================================================================
# Launcher
# ===========================================================================

_ab3pl_window = None  #: Global UI instance reference


def show_ui():
    """
    Create and display the :class:`ThreePointLightUI` window.

    Closes any existing instance first to avoid duplicates.

    :returns: The new UI instance.
    :rtype: ThreePointLightUI
    """
    global _ab3pl_window
    try:
        _ab3pl_window.close()
        _ab3pl_window.deleteLater()
    except Exception:
        pass

    _ab3pl_window = ThreePointLightUI()
    _ab3pl_window.show()
    return _ab3pl_window


# ---------------------------------------------------------------------------
# Auto-execute
# ---------------------------------------------------------------------------
show_ui()

# ── Callable entry point ──────────────────────────────────────────────────
show = show_ui  # alias — call: import ab_3pointLight_v01; ab_3pointLight_v01.show()
