#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_aiReferenceRig_v01.py  (was ab_AIReferenceRig)
"""
ab_AIReferenceRig
=================

Creates a multi-view orthographic camera rig around a selected object,
designed for AI image generation reference sheet workflows.

Spawns up to six named cameras (Front, Back, Left, Right, Top and an
optional 3/4 perspective), each auto-framed to the target object's bounding
box. Cameras are grouped under ``ab_refRig_GRP`` and tracked in the
``ab_refRig_SET`` display layer.

**Frame Sequencing** — optionally assigns each camera a unique renderable
frame so a single Maya batch render produces one image per view, ready
to composite into a reference sheet.

Usage:
    Run the script in Maya's Script Editor or save as .py and import.

Requirements:
    * Maya 2024+ (PySide2 / PySide6 auto-detected)
    * No additional plugins required

Examples:
    .. code-block:: python

        import ab_AIReferenceRig
        ab_AIReferenceRig.show_ui()

Notes:
    Script created by ameneu and ChatGPT
    Date: 2026-03-21
    Version: n01_008
"""

import math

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

# -- Qt compatibility: Maya <= 2024 = PySide2 | Maya 2025+ = PySide6
_maya_ver = int(cmds.about(version=True))

if _maya_ver >= 2025:
    _PYSIDE_VER = 6
else:
    _PYSIDE_VER = 2


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
TOOL_ID    = "ab_AIReferenceRig"
GROUP_NAME = "ab_refRig_GRP"
LAYER_NAME = "ab_refRig_SET"
CAM_PREFIX = "ab_ref_"
WINDOW_W   = 280
WINDOW_H   = 690

# Ordered camera definitions: (key, display_label, is_orthographic, default_on)
CAM_DEFS = [
    ("front",   "Front",    True,  True),
    ("back",    "Back",     True,  True),
    ("left",    "Left",     True,  True),
    ("right",   "Right",    True,  True),
    ("top",     "Top",      True,  True),
    ("quarter", "3/4",      True,  False),
]


# ---------------------------------------------------------------------------
# Maya helpers
# ---------------------------------------------------------------------------
def maya_main_window():
    """
    Return the Maya main window as a QWidget.

    :return: Maya main window widget
    :rtype: QtWidgets.QWidget
    """
    ptr = omui.MQtUtil.mainWindow()
    return wrapInstance(int(ptr), QtWidgets.QWidget)


def _msg(text, duration=3000):
    """
    Display a temporary message in the Maya viewport.

    :param text: HTML-capable message string
    :type text: str
    :param duration: Display duration in milliseconds
    :type duration: int
    """
    try:
        cmds.inViewMessage(
            amg=text,
            pos="botCenter",
            fade=True,
            fst=duration,
            fontSize=16,
        )
    except Exception:
        print("ab_AIReferenceRig: " + text)


# ---------------------------------------------------------------------------
# Core logic
# ---------------------------------------------------------------------------
def _get_bbox(targets):
    """
    Return the exact world bounding box of the given Maya objects.

    :param targets: List of Maya object names
    :type targets: list[str]
    :return: (xmin, ymin, zmin, xmax, ymax, zmax)
    :rtype: tuple[float, ...]
    :raises RuntimeError: When targets are empty or bbox is degenerate
    """
    if not targets:
        raise RuntimeError("No target objects provided.")
    bb = cmds.exactWorldBoundingBox(*targets)
    if max(bb[3] - bb[0], bb[4] - bb[1], bb[5] - bb[2]) < 0.001:
        raise RuntimeError("Bounding box is too small or degenerate.")
    return tuple(bb)


def create_rig(targets, cam_selection, padding,
               cam_mode, do_sequence, seq_start, seq_interval):
    """
    Build the reference camera rig in the current Maya scene.

    All cameras are positioned around the target bounding box. Camera
    projection type is controlled by *cam_mode*:

    - ``"ortho"``  — all cameras orthographic (default)
    - ``"persp"``  — all cameras perspective
    - ``"mixed"``  — orthographic except the 3/4 which is perspective

    The 3/4 camera sits at exactly 45° on the arc between Front (+Z)
    and Left (+X), at the same Y height as the other cameras.

    :param targets: Maya transform names to frame
    :type targets: list[str]
    :param cam_selection: Mapping of camera key to enabled bool
    :type cam_selection: dict[str, bool]
    :param padding: Framing padding multiplier (e.g. 2.0 = 100 % margin)
    :type padding: float
    :param cam_mode: Projection mode — ``"ortho"``, ``"persp"``, ``"mixed"``
    :type cam_mode: str
    :param do_sequence: Assign sequential renderable frame ranges
    :type do_sequence: bool
    :param seq_start: Frame number for the first camera
    :type seq_start: int
    :param seq_interval: Frames between each camera's assigned frame
    :type seq_interval: int
    :return: List of created camera transform names (in creation order)
    :rtype: list[str]
    :raises RuntimeError: On bbox or scene errors
    """
    bb = _get_bbox(targets)
    cx = (bb[0] + bb[3]) * 0.5
    cy = (bb[1] + bb[4]) * 0.5
    cz = (bb[2] + bb[5]) * 0.5
    ex = bb[3] - bb[0]
    ey = bb[4] - bb[1]
    ez = bb[5] - bb[2]
    max_ext = max(ex, ey, ez)
    dist = max_ext * 10.0

    ow = {
        "front":  max(ex, ey) * padding,
        "back":   max(ex, ey) * padding,
        "left":   max(ez, ey) * padding,
        "right":  max(ez, ey) * padding,
        "top":    max(ex, ez) * padding,
    }

    diag = dist * math.sin(math.radians(45.0))

    ortho_cfg = {
        "front":   ((cx,          cy, cz + dist), (0.0,   0.0, 0.0)),
        "back":    ((cx,          cy, cz - dist), (0.0, 180.0, 0.0)),
        "left":    ((cx + dist,   cy, cz       ), (0.0,  90.0, 0.0)),
        "right":   ((cx - dist,   cy, cz       ), (0.0, -90.0, 0.0)),
        "top":     ((cx, cy + dist, cz         ), (-90.0, 0.0, 0.0)),
        "quarter": ((cx + diag,   cy, cz + diag), (0.0,  45.0, 0.0)),
    }

    ow["quarter"] = ow["front"]

    if cmds.objExists(GROUP_NAME):
        grp = GROUP_NAME
        children = cmds.listRelatives(
            GROUP_NAME,
            children=True,
            fullPath=True,
            type="transform",
        ) or []
        rig_cams = [
            c for c in children
            if cmds.objExists(c) and any(
                c.endswith(CAM_PREFIX + k + "_CAM")
                for k, _l, _o, _d in CAM_DEFS
            )
        ]
        if rig_cams:
            cmds.delete(rig_cams)
    else:
        grp = cmds.group(empty=True, name=GROUP_NAME, world=True)

    if not cmds.objExists(LAYER_NAME):
        cmds.createDisplayLayer(name=LAYER_NAME, empty=True)

    created_transforms = []
    created_shapes = []

    for cam_key, _label, _is_ortho, _default in CAM_DEFS:
        if not cam_selection.get(cam_key, False):
            continue

        cam_name = CAM_PREFIX + cam_key + "_CAM"
        pos, rot = ortho_cfg[cam_key]

        if cam_mode == "persp":
            is_this_ortho = False
        elif cam_mode == "mixed":
            is_this_ortho = (cam_key != "quarter")
        else:
            is_this_ortho = True

        if is_this_ortho:
            cam_result = cmds.camera(
                name=cam_name,
                orthographic=True,
                orthographicWidth=ow[cam_key],
                nearClipPlane=0.1,
                farClipPlane=100000.0,
            )
        else:
            focal_len = 35.0
            cam_result = cmds.camera(
                name=cam_name,
                orthographic=False,
                focalLength=focal_len,
                nearClipPlane=0.1,
                farClipPlane=100000.0,
            )

        cam_transform = cam_result[0]
        cam_shape = cam_result[1]

        cmds.move(pos[0], pos[1], pos[2], cam_transform, worldSpace=True)
        cmds.rotate(rot[0], rot[1], rot[2], cam_transform, worldSpace=True)

        cmds.setAttr(cam_shape + ".renderable", 1)

        cmds.parent(cam_transform, grp)
        cmds.editDisplayLayerMembers(LAYER_NAME, cam_transform)

        created_transforms.append(cam_transform)
        created_shapes.append(cam_shape)

    cmds.editDisplayLayerMembers(LAYER_NAME, grp)

    if do_sequence and created_shapes:
        assignments = [
            (seq_start + i * seq_interval, shape)
            for i, shape in enumerate(created_shapes)
        ]
        all_frames = [f for f, _ in assignments]

        for my_frame, my_shape in assignments:
            for frame in all_frames:
                v = 1 if frame == my_frame else 0
                cmds.setKeyframe(my_shape, at="renderable", t=frame, v=v)

            if my_frame > seq_start:
                cmds.setKeyframe(my_shape, at="renderable", t=(my_frame - 1), v=0)

            cmds.setKeyframe(my_shape, at="renderable", t=(my_frame + 1), v=0)

        last_frame = all_frames[-1]
        cmds.playbackOptions(minTime=seq_start, maxTime=last_frame)

        try:
            cmds.setAttr("defaultRenderGlobals.startFrame", seq_start)
            cmds.setAttr("defaultRenderGlobals.endFrame", last_frame)
            cmds.setAttr("defaultRenderGlobals.byFrameStep", seq_interval)
        except Exception:
            pass

    return created_transforms


def remove_rig():
    """
    Remove all reference rig elements from the scene.

    Deletes ``ab_refRig_GRP``, ``ab_refRig_SET`` and any orphaned
    ``ab_ref_*_CAM`` nodes that exist outside the group.

    :return: Count of top-level items removed
    :rtype: int
    """
    removed = 0

    if cmds.objExists(GROUP_NAME):
        cmds.delete(GROUP_NAME)
        removed += 1

    if cmds.objExists(LAYER_NAME):
        cmds.delete(LAYER_NAME)
        removed += 1

    for cam_key, _l, _o, _d in CAM_DEFS:
        orphan = CAM_PREFIX + cam_key + "_CAM"
        if cmds.objExists(orphan):
            cmds.delete(orphan)
            removed += 1

    return removed


# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------
class AIReferenceRigUI(_AbClickAway, QtWidgets.QWidget):
    """
    Frameless PySide window for the ab_AI Reference Rig tool.

    :param parent: Parent widget; defaults to Maya main window
    :type parent: QtWidgets.QWidget, optional
    """

    def __init__(self, parent=None):
        """Initialize the UI."""
        super(AIReferenceRigUI, self).__init__(parent or maya_main_window())

        self.window_title = "ab_AI Ref Rig"
        self.tool_id = TOOL_ID

        self.setWindowTitle(self.window_title)
        self.setObjectName(self.tool_id)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Window | Qt.Tool)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFixedSize(WINDOW_W, WINDOW_H)

        self._drag_pos = None

        self.colors = {
            "bg_primary":   "#393939",
            "bg_secondary": "#4A4A4A",
            "accent":       "#5A9FD4",
            "accent_hover": "#6BB6E8",
            "success":      "#5CB85C",
            "warning":      "#F0AD4E",
            "danger":       "#D9534F",
            "text":         "#CCCCCC",
            "text_muted":   "#888888",
        }
        self.base_font_size = 12

        self._apply_stylesheet()
        self._build_ui()
        self._load_settings()

    def _apply_stylesheet(self):
        """
        Apply the main stylesheet to the tool.

        :return: None
        :rtype: None
        """
        C = self.colors
        F = self.base_font_size

        self.setStyleSheet(f"""
            QWidget {{
                background-color: {C['bg_primary']};
                color: {C['text']};
                font-family: 'Segoe UI', Arial, sans-serif;
                font-size: {F}px;
            }}
            QLabel {{
                background: transparent;
                border: none;
            }}
            QPushButton {{
                background-color: {C['bg_secondary']};
                color: {C['text']};
                border-radius: 4px;
                padding: 3px 8px;
                font-weight: bold;
                border: 1px solid {C['bg_secondary']};
                font-size: {F}px;
            }}
            QPushButton:hover {{
                border: 1px solid {C['accent']};
            }}
            QPushButton:disabled {{
                color: {C['text_muted']};
            }}
            QLineEdit {{
                background-color: {C['bg_secondary']};
                border: 1px solid {C['bg_secondary']};
                border-radius: 3px;
                padding: 2px 5px;
                color: {C['text']};
                font-size: {F}px;
            }}
            QLineEdit:focus {{
                border: 1px solid {C['accent']};
            }}
            QCheckBox {{
                color: {C['text']};
                font-size: {F}px;
                spacing: 5px;
            }}
            QCheckBox::indicator {{
                width: 13px;
                height: 13px;
                border-radius: 3px;
                border: 2px solid {C['accent']};
                background: {C['bg_primary']};
            }}
            QCheckBox::indicator:checked {{
                background: {C['success']};
                border: 2px solid {C['success']};
            }}
            QCheckBox:disabled {{
                color: {C['text_muted']};
            }}
            QSlider::groove:horizontal {{
                height: 4px;
                background: {C['bg_secondary']};
                border-radius: 2px;
            }}
            QSlider::handle:horizontal {{
                width: 12px;
                height: 12px;
                background: {C['accent']};
                border-radius: 6px;
                margin: -4px 0;
            }}
            QSlider::sub-page:horizontal {{
                background: {C['accent']};
                border-radius: 2px;
            }}
            QSpinBox {{
                background: {C['bg_secondary']};
                border: 1px solid {C['bg_secondary']};
                border-radius: 3px;
                padding: 2px 4px;
                color: {C['text']};
                font-size: {F}px;
            }}
            QSpinBox:focus {{
                border: 1px solid {C['accent']};
            }}
            QSpinBox:disabled {{
                color: {C['text_muted']};
            }}
            QToolTip {{
                background: {C['bg_primary']};
                color: {C['text']};
                border: 1px solid {C['accent']};
                border-radius: 4px;
                padding: 4px;
                font-size: {F}px;
            }}
        """)

    def _build_ui(self):
        """
        Build the full user interface.

        :return: None
        :rtype: None
        """
        C = self.colors
        F = self.base_font_size

        main = QtWidgets.QVBoxLayout(self)
        main.setContentsMargins(8, 7, 8, 7)
        main.setSpacing(5)

        hdr = QtWidgets.QHBoxLayout()
        hdr.setSpacing(4)

        title_lbl = QtWidgets.QLabel(self.window_title)
        title_lbl.setStyleSheet(
            f"font-size: {F + 2}px; font-weight: bold; color: {C['text']};"
        )

        help_btn = self._header_btn(
            "?",
            C["accent"],
            C["accent_hover"],
            self._show_help,
        )
        close_btn = self._header_btn(
            "×",
            C["danger"],
            "#E05050",
            self.close,
        )

        hdr.addWidget(title_lbl)
        hdr.addStretch()
        hdr.addWidget(help_btn)
        hdr.addWidget(close_btn)
        main.addLayout(hdr)

        main.addWidget(self._hsep())

        main.addWidget(self._section_lbl("Target Object"))

        tgt_row = QtWidgets.QHBoxLayout()
        tgt_row.setSpacing(4)

        self.target_field = QtWidgets.QLineEdit()
        self.target_field.setPlaceholderText("Select object(s) → Get Sel")
        self.target_field.setFixedHeight(23)
        self.target_field.setToolTip("Comma-separated Maya object names")

        get_btn = QtWidgets.QPushButton("Get Sel")
        get_btn.setFixedSize(56, 23)
        get_btn.setStyleSheet(
            f"background: {C['warning']}; color: white;"
            f"QPushButton:hover {{ background: #F2A659; }}"
        )
        get_btn.setToolTip("Load currently selected objects as target")
        get_btn.clicked.connect(self._get_selection)

        tgt_row.addWidget(self.target_field)
        tgt_row.addWidget(get_btn)
        main.addLayout(tgt_row)

        main.addWidget(self._hsep())

        main.addWidget(self._section_lbl("Camera Views"))

        self.cam_checks = {}
        cam_grid = QtWidgets.QGridLayout()
        cam_grid.setSpacing(3)
        cam_grid.setContentsMargins(0, 0, 0, 0)

        positions = [(0, 0), (0, 1), (1, 0), (1, 1), (2, 0), (2, 1)]
        for (cam_key, label, _ortho, default), (row, col) in zip(CAM_DEFS, positions):
            cb = QtWidgets.QCheckBox(label)
            cb.setChecked(default)
            self.cam_checks[cam_key] = cb
            cam_grid.addWidget(cb, row, col)

        main.addLayout(cam_grid)

        main.addWidget(self._hsep())

        main.addWidget(self._section_lbl("Projection Type"))

        mode_row = QtWidgets.QHBoxLayout()
        mode_row.setSpacing(6)
        mode_row.setContentsMargins(0, 0, 0, 0)

        self._mode_grp = QtWidgets.QButtonGroup(self)
        self._rb_ortho = QtWidgets.QRadioButton("All Ortho")
        self._rb_persp = QtWidgets.QRadioButton("All Persp")
        self._rb_mixed = QtWidgets.QRadioButton("Mixed (3/4 Persp)")

        self._rb_ortho.setChecked(True)
        for rb in (self._rb_ortho, self._rb_persp, self._rb_mixed):
            rb.setStyleSheet(
                f"QRadioButton {{ color: {C['text']}; font-size: {F}px; }}"
                f"QRadioButton::indicator {{ width:12px; height:12px; }}"
            )
            self._mode_grp.addButton(rb)
            mode_row.addWidget(rb)

        mode_row.addStretch()
        main.addLayout(mode_row)

        main.addWidget(self._hsep())
        main.addWidget(self._section_lbl("Framing Padding"))

        pad_row = QtWidgets.QHBoxLayout()
        pad_row.setSpacing(6)

        self.pad_slider = QtWidgets.QSlider(Qt.Horizontal)
        self.pad_slider.setRange(110, 300)
        self.pad_slider.setValue(200)
        self.pad_slider.setFixedHeight(18)
        self.pad_slider.setToolTip("Extra margin around the bounding box")

        self.pad_val_lbl = QtWidgets.QLabel("2.00×")
        self.pad_val_lbl.setFixedWidth(38)
        self.pad_val_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.pad_slider.valueChanged.connect(
            lambda v: self.pad_val_lbl.setText(f"{v / 100.0:.2f}×")
        )

        pad_row.addWidget(self.pad_slider)
        pad_row.addWidget(self.pad_val_lbl)
        main.addLayout(pad_row)

        main.addWidget(self._hsep())

        self.seq_check = QtWidgets.QCheckBox("Batch Render Setup")
        self.seq_check.setChecked(True)
        self.seq_check.stateChanged.connect(self._on_seq_toggle)
        main.addWidget(self.seq_check)

        seq_desc = QtWidgets.QLabel(
            "Each camera becomes the active render camera on its own\n"
            "frame — one batch render job outputs one image per view."
        )
        seq_desc.setStyleSheet(
            f"color: {C['text_muted']}; font-size: {F - 2}px;"
        )
        seq_desc.setWordWrap(True)
        main.addWidget(seq_desc)
        self._seq_desc_lbl = seq_desc

        seq_grid = QtWidgets.QGridLayout()
        seq_grid.setSpacing(4)
        seq_grid.setContentsMargins(0, 0, 0, 0)
        seq_grid.setColumnMinimumWidth(0, 80)

        start_lbl = QtWidgets.QLabel("Start Frame")
        start_lbl.setStyleSheet(f"color: {C['text_muted']};")

        self.seq_start_spin = QtWidgets.QSpinBox()
        self.seq_start_spin.setRange(1, 99999)
        self.seq_start_spin.setValue(10)
        self.seq_start_spin.setFixedHeight(22)
        self.seq_start_spin.setToolTip("Frame assigned to the first camera")

        interval_lbl = QtWidgets.QLabel("Interval")
        interval_lbl.setStyleSheet(f"color: {C['text_muted']};")

        self.seq_interval_spin = QtWidgets.QSpinBox()
        self.seq_interval_spin.setRange(1, 1000)
        self.seq_interval_spin.setValue(10)
        self.seq_interval_spin.setFixedHeight(22)
        self.seq_interval_spin.setToolTip(
            "Frames between each camera's assigned frame"
        )

        seq_grid.addWidget(start_lbl, 0, 0)
        seq_grid.addWidget(self.seq_start_spin, 0, 1)
        seq_grid.addWidget(interval_lbl, 1, 0)
        seq_grid.addWidget(self.seq_interval_spin, 1, 1)
        main.addLayout(seq_grid)

        self._seq_widgets = [
            start_lbl,
            self.seq_start_spin,
            interval_lbl,
            self.seq_interval_spin,
            self._seq_desc_lbl,
        ]
        self._on_seq_toggle()

        main.addWidget(self._hsep())

        picker_hdr = QtWidgets.QHBoxLayout()
        picker_hdr.setSpacing(4)
        picker_hdr.addWidget(self._section_lbl("Scene Cameras"))
        picker_hdr.addStretch()

        refresh_btn = QtWidgets.QPushButton("↺")
        refresh_btn.setFixedSize(20, 20)
        refresh_btn.setToolTip("Refresh camera list")
        refresh_btn.setStyleSheet(f"""
            QPushButton {{
                background: {C['bg_secondary']};
                color: {C['text']};
                border-radius: 10px;
                font-size: 13px;
                padding: 0;
                border: 1px solid {C['bg_secondary']};
            }}
            QPushButton:hover {{
                border: 1px solid {C['accent']};
            }}
        """)
        refresh_btn.clicked.connect(self._refresh_cam_picker)
        picker_hdr.addWidget(refresh_btn)
        main.addLayout(picker_hdr)

        self._cam_picker_scroll = QtWidgets.QScrollArea()
        self._cam_picker_scroll.setWidgetResizable(True)
        self._cam_picker_scroll.setMinimumHeight(230)
        self._cam_picker_scroll.setFixedHeight(230)
        self._cam_picker_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._cam_picker_scroll.setStyleSheet(f"""
            QScrollArea {{
                background: {C['bg_secondary']};
                border: 1px solid {C['bg_secondary']};
                border-radius: 4px;
            }}
            QScrollBar:vertical {{
                background: {C['bg_primary']};
                width: 6px;
                border-radius: 3px;
            }}
            QScrollBar::handle:vertical {{
                background: {C['accent']};
                border-radius: 3px;
                min-height: 20px;
            }}
        """)

        self._cam_picker_inner = QtWidgets.QWidget()
        self._cam_picker_inner.setStyleSheet(
            f"background: {C['bg_secondary']};"
        )

        self._cam_picker_layout = QtWidgets.QVBoxLayout(self._cam_picker_inner)
        self._cam_picker_layout.setSpacing(2)
        self._cam_picker_layout.setContentsMargins(3, 3, 3, 3)

        self._cam_picker_scroll.setWidget(self._cam_picker_inner)
        main.addWidget(self._cam_picker_scroll)

        self._refresh_cam_picker()

        main.addWidget(self._hsep())

        create_btn = QtWidgets.QPushButton("▶   Create Reference Rig")
        create_btn.setFixedHeight(30)
        create_btn.setStyleSheet(f"""
            QPushButton {{
                background: {C['success']};
                color: white;
                font-size: {F + 1}px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background: #3DBD73;
            }}
        """)
        create_btn.clicked.connect(self._on_create)
        main.addWidget(create_btn)

        remove_btn = QtWidgets.QPushButton("🗑   Remove All")
        remove_btn.setFixedHeight(26)
        remove_btn.setStyleSheet(f"""
            QPushButton {{
                background: {C['danger']};
                color: white;
                font-size: {F}px;
            }}
            QPushButton:hover {{
                background: #E05050;
            }}
        """)
        remove_btn.clicked.connect(self._on_remove)
        main.addWidget(remove_btn)

        main.addStretch()

    def _header_btn(self, text, bg, hover_bg, slot):
        """
        Create a small circular header icon button.

        :param text: Button label
        :type text: str
        :param bg: Default background color
        :type bg: str
        :param hover_bg: Hover background color
        :type hover_bg: str
        :param slot: Function to call on click
        :type slot: callable
        :return: Configured button
        :rtype: QtWidgets.QPushButton
        """
        btn = QtWidgets.QPushButton(text)
        btn.setFixedSize(20, 20)
        btn.setStyleSheet(f"""
            QPushButton {{
                background: {bg};
                color: white;
                border-radius: 10px;
                font-size: 11px;
                padding: 0;
                border: none;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background: {hover_bg};
            }}
        """)
        btn.clicked.connect(slot)
        return btn

    def _hsep(self):
        """
        Return a thin horizontal separator.

        :return: Separator widget
        :rtype: QtWidgets.QFrame
        """
        line = QtWidgets.QFrame()
        line.setFrameShape(QtWidgets.QFrame.HLine)
        line.setStyleSheet(
            f"background: {self.colors['bg_secondary']}; max-height: 1px; border: none;"
        )
        return line

    def _section_lbl(self, text):
        """
        Return a muted section label.

        :param text: Label text
        :type text: str
        :return: QLabel
        :rtype: QtWidgets.QLabel
        """
        lbl = QtWidgets.QLabel(text)
        lbl.setStyleSheet(
            f"color: {self.colors['text_muted']}; "
            f"font-size: {self.base_font_size - 1}px;"
        )
        return lbl

    def _get_rig_cameras(self):
        """
        Return existing rig camera transforms in the intended UI order.

        :return: Camera transform names
        :rtype: list[str]
        """
        ordered_names = [CAM_PREFIX + key + "_CAM" for key, _l, _o, _d in CAM_DEFS]
        order_map = {name: i for i, name in enumerate(ordered_names)}

        found = []

        if cmds.objExists(GROUP_NAME):
            children = cmds.listRelatives(
                GROUP_NAME,
                children=True,
                type="transform",
                fullPath=False,
            ) or []

            for child in children:
                shapes = cmds.listRelatives(child, shapes=True, type="camera") or []
                if not shapes:
                    continue
                if child.startswith(CAM_PREFIX):
                    found.append(child)

        if not found:
            for cam_name in ordered_names:
                if cmds.objExists(cam_name):
                    shapes = cmds.listRelatives(cam_name, shapes=True, type="camera") or []
                    if shapes:
                        found.append(cam_name)

        found = list(dict.fromkeys(found))
        found.sort(key=lambda n: order_map.get(n, 999))
        return found

    def _get_best_model_panel(self):
        """
        Return the best available model panel for look-through.

        :return: Model panel name or ``None``
        :rtype: str or None
        """
        focused = cmds.getPanel(withFocus=True) or ""

        try:
            if focused and cmds.getPanel(typeOf=focused) == "modelPanel":
                return focused
        except Exception:
            pass

        for panel in cmds.getPanel(visiblePanels=True) or []:
            try:
                if cmds.getPanel(typeOf=panel) == "modelPanel":
                    return panel
            except Exception:
                pass

        all_model_panels = cmds.getPanel(type="modelPanel") or []
        return all_model_panels[0] if all_model_panels else None

    def _refresh_cam_picker(self):
        """
        Rebuild the camera picker from the actual rig cameras in scene.

        The list is empty until cameras have been created. Each button
        switches the active viewport to that camera on click.

        :return: None
        :rtype: None
        """
        while self._cam_picker_layout.count():
            item = self._cam_picker_layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

        C = self.colors
        F = self.base_font_size
        existing = self._get_rig_cameras()

        if not existing:
            hint = QtWidgets.QLabel("  — Create the rig to populate —")
            hint.setStyleSheet(
                f"color: {C['text_muted']}; font-size: {F - 1}px;"
            )
            hint.setAlignment(Qt.AlignCenter)
            self._cam_picker_layout.addWidget(hint)
            self._cam_picker_layout.addStretch()
            return

        for cam_name in existing:
            btn = QtWidgets.QPushButton(f"  🎥  {cam_name}")
            btn.setFixedHeight(28)
            btn.setToolTip(f"Look through {cam_name}")
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: {C['accent']};
                    color: white;
                    border: none;
                    border-radius: 3px;
                    text-align: left;
                    padding-left: 8px;
                    font-size: {F}px;
                }}
                QPushButton:hover {{
                    background: {C['accent_hover']};
                }}
                QPushButton:pressed {{
                    background: {C['bg_secondary']};
                    color: {C['text']};
                }}
            """)
            btn.clicked.connect(
                lambda _c=False, cam=cam_name: self._switch_to_camera(cam)
            )
            self._cam_picker_layout.addWidget(btn)

        self._cam_picker_layout.addStretch()

    def _switch_to_camera(self, cam_name):
        """
        Switch the active viewport to the given camera and select it.

        :param cam_name: Maya camera transform name
        :type cam_name: str
        :return: None
        :rtype: None
        """
        if not cmds.objExists(cam_name):
            _msg(f"<b>ab_AI Ref Rig</b> — Camera '{cam_name}' not found", 2500)
            return

        panel = self._get_best_model_panel()
        if not panel:
            _msg("<b>ab_AI Ref Rig</b> — No viewport found", 2500)
            return

        try:
            cmds.lookThru(panel, cam_name)
            cmds.select(cam_name, replace=True)
            _msg(f"<b>ab_AI Ref Rig</b> — Looking through <b>{cam_name}</b>")
        except Exception as exc:
            _msg(f"<b>ab_AI Ref Rig</b> — Switch failed: {exc}", 3000)

    def _get_selection(self):
        """
        Populate the target field from the current Maya selection.

        :return: None
        :rtype: None
        """
        sel = cmds.ls(selection=True, long=False)
        if sel:
            self.target_field.setText(", ".join(sel))
            _msg(f"<b>ab_AI Ref Rig</b> — {len(sel)} object(s) loaded")
        else:
            _msg("<b>ab_AI Ref Rig</b> — Nothing selected", 2000)

    def _on_seq_toggle(self):
        """
        Enable or disable sequencing sub-controls.

        :return: None
        :rtype: None
        """
        enabled = self.seq_check.isChecked()
        for w in self._seq_widgets:
            w.setEnabled(enabled)

    def _on_create(self):
        """
        Validate inputs, create the rig, refresh the picker,
        select created cameras, and look through the first one.

        :return: None
        :rtype: None
        """
        raw = self.target_field.text().strip()

        if not raw:
            sel = cmds.ls(selection=True, long=False)
            if sel:
                raw = ", ".join(sel)
                self.target_field.setText(raw)
                _msg(
                    f"<b>ab_AI Ref Rig</b> — Auto-loaded {len(sel)} object(s) from selection"
                )
            else:
                _msg("<b>ab_AI Ref Rig</b> — Nothing selected and no target set.", 3000)
                return

        targets = [t.strip() for t in raw.split(",") if t.strip()]
        valid = [t for t in targets if cmds.objExists(t)]
        if not valid:
            _msg("<b>ab_AI Ref Rig</b> — Target object(s) not found in scene.", 3000)
            return

        cam_sel = {key: cb.isChecked() for key, cb in self.cam_checks.items()}
        if not any(cam_sel.values()):
            _msg("<b>ab_AI Ref Rig</b> — Enable at least one camera view.", 2500)
            return

        padding = self.pad_slider.value() / 100.0
        cam_mode = (
            "persp" if self._rb_persp.isChecked()
            else "mixed" if self._rb_mixed.isChecked()
            else "ortho"
        )
        do_seq = self.seq_check.isChecked()
        seq_start = self.seq_start_spin.value()
        seq_interval = self.seq_interval_spin.value()

        cams = []

        cmds.undoInfo(openChunk=True, chunkName="ab_AIReferenceRig_create")
        try:
            cams = create_rig(
                valid,
                cam_sel,
                padding,
                cam_mode,
                do_seq,
                seq_start,
                seq_interval,
            )
            n = len(cams)
            seq_note = ""
            if do_seq and n > 0:
                last = seq_start + (n - 1) * seq_interval
                seq_note = f" | Frames {seq_start}–{last}"
            _msg(f"<b>ab_AI Ref Rig</b> — {n} camera(s) created [{cam_mode}]{seq_note}")
        except RuntimeError as exc:
            _msg(f"<b>ab_AI Ref Rig</b> — {exc}", 4000)
        except Exception as exc:
            _msg(f"<b>ab_AI Ref Rig</b> — Unexpected error: {exc}", 4000)
        finally:
            cmds.undoInfo(closeChunk=True)

        self._save_settings()
        self._refresh_cam_picker()

        if cams:
            try:
                cmds.select(cams, replace=True)
            except Exception:
                pass

            self._switch_to_camera(cams[0])

    def _on_remove(self):
        """
        Remove the entire rig from the scene.

        :return: None
        :rtype: None
        """
        cmds.undoInfo(openChunk=True, chunkName="ab_AIReferenceRig_remove")
        try:
            n = remove_rig()
            _msg(f"<b>ab_AI Ref Rig</b> — Removed {n} item(s) from scene")
        except Exception as exc:
            _msg(f"<b>ab_AI Ref Rig</b> — Remove failed: {exc}", 3000)
        finally:
            cmds.undoInfo(closeChunk=True)

        self._refresh_cam_picker()

    def _show_help(self):
        """
        Show the help pop-out dialog.

        :return: None
        :rtype: None
        """
        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle("Help — ab_AI Ref Rig")
        dlg.setFixedSize(370, 390)
        dlg.setStyleSheet(
            f"QDialog {{ background: {self.colors['bg_primary']}; color: {self.colors['text']}; }}"
        )

        lay = QtWidgets.QVBoxLayout(dlg)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(10)

        info = QtWidgets.QLabel("""
<b>ab_AI Reference Rig</b><br><br>

<b>What it does:</b><br>
Creates auto-framed cameras around a selected object for AI reference
sheet workflows — Front, Back, Left, Right, Top and 3/4. All cameras
land in <tt>ab_refRig_GRP</tt> / <tt>ab_refRig_SET</tt>.<br><br>

<b>How it works:</b><br>
• <b>Get Sel / Auto</b> — if target field is empty, Create Rig grabs
  the current Maya selection automatically<br>
• <b>Camera Views</b> — toggle which views to create<br>
• <b>Projection Type</b> — All Ortho · All Persp · Mixed (3/4 persp)<br>
• <b>Framing Padding</b> — breathing room around bbox (default 2×)<br>
• <b>Batch Render Setup</b> — makes each camera the active render
  camera on its own frame. Set Start Frame=10, Interval=10 and you
  get frames 10/20/30… each rendering through a different camera view.
  Run a Maya batch render and you get one image per view in one pass.<br>
• <b>Scene Cameras</b> — click any button to switch the viewport
  to that camera instantly<br>
• <b>Remove All</b> — deletes the entire rig in one click<br><br>

<i>Created by ameneu and ChatGPT<br>
2026-03-21 — Version n01_008</i>
        """)
        info.setWordWrap(True)
        info.setStyleSheet(f"font-size: {self.base_font_size}px;")
        lay.addWidget(info)
        lay.addStretch()

        close_btn = QtWidgets.QPushButton("Close")
        close_btn.setFixedHeight(28)
        close_btn.setStyleSheet(
            f"background: {self.colors['accent']}; color: white;"
        )
        close_btn.clicked.connect(dlg.close)
        lay.addWidget(close_btn)

        if _PYSIDE_VER == 2:
            dlg.exec_()
        else:
            dlg.exec()

    def _save_settings(self):
        """
        Persist UI state to Maya optionVars.

        :return: None
        :rtype: None
        """
        mode = (
            "persp" if self._rb_persp.isChecked()
            else "mixed" if self._rb_mixed.isChecked()
            else "ortho"
        )

        cmds.optionVar(sv=(f"{TOOL_ID}_cam_mode", mode))
        cmds.optionVar(iv=(f"{TOOL_ID}_padding", self.pad_slider.value()))
        cmds.optionVar(iv=(f"{TOOL_ID}_seq", int(self.seq_check.isChecked())))
        cmds.optionVar(iv=(f"{TOOL_ID}_seq_start", self.seq_start_spin.value()))
        cmds.optionVar(iv=(f"{TOOL_ID}_seq_interval", self.seq_interval_spin.value()))

        for key, cb in self.cam_checks.items():
            cmds.optionVar(iv=(f"{TOOL_ID}_cam_{key}", int(cb.isChecked())))

    def _load_settings(self):
        """
        Restore UI state from Maya optionVars.

        :return: None
        :rtype: None
        """
        def _iv(k, d):
            return cmds.optionVar(q=k) if cmds.optionVar(ex=k) else d

        def _sv(k, d):
            return cmds.optionVar(q=k) if cmds.optionVar(ex=k) else d

        mode = _sv(f"{TOOL_ID}_cam_mode", "ortho")
        if mode == "persp":
            self._rb_persp.setChecked(True)
        elif mode == "mixed":
            self._rb_mixed.setChecked(True)
        else:
            self._rb_ortho.setChecked(True)

        self.pad_slider.setValue(_iv(f"{TOOL_ID}_padding", 200))
        self.seq_check.setChecked(bool(_iv(f"{TOOL_ID}_seq", 1)))
        self.seq_start_spin.setValue(_iv(f"{TOOL_ID}_seq_start", 10))
        self.seq_interval_spin.setValue(_iv(f"{TOOL_ID}_seq_interval", 10))

        for key, cb in self.cam_checks.items():
            default = 1 if key != "quarter" else 0
            cb.setChecked(bool(_iv(f"{TOOL_ID}_cam_{key}", default)))

        self._on_seq_toggle()

    def closeEvent(self, event):
        """
        Save window position on close.

        :param event: Qt close event
        :type event: QtCore.QEvent
        :return: None
        :rtype: None
        """
        pos = self.pos()
        cmds.optionVar(iv=(f"{TOOL_ID}_winX", pos.x()))
        cmds.optionVar(iv=(f"{TOOL_ID}_winY", pos.y()))
        super(AIReferenceRigUI, self).closeEvent(event)

    def mousePressEvent(self, event):
        """
        Begin window drag.

        :param event: Mouse event
        :type event: QtCore.QEvent
        :return: None
        :rtype: None
        """
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPos() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event):
        """
        Move window while dragging.

        :param event: Mouse event
        :type event: QtCore.QEvent
        :return: None
        :rtype: None
        """
        if self._drag_pos and event.buttons() == Qt.LeftButton:
            self.move(event.globalPos() - self._drag_pos)

    def mouseReleaseEvent(self, event):
        """
        End window drag.

        :param event: Mouse event
        :type event: QtCore.QEvent
        :return: None
        :rtype: None
        """
        self._drag_pos = None


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
_ab_ref_rig_instance = None


def show_ui():
    """
    Create and display the ab_AI Reference Rig window.

    Closes any existing instance by scanning all Qt widgets. This also
    catches older UI instances created from a previously reloaded module,
    which avoids stacked duplicate windows.

    :return: The UI instance
    :rtype: AIReferenceRigUI
    """
    global _ab_ref_rig_instance

    app = QtWidgets.QApplication.instance()
    if app:
        for w in app.topLevelWidgets():
            try:
                same_tool = (
                    w.objectName() == TOOL_ID or
                    w.windowTitle() == "ab_AI Ref Rig"
                )
            except Exception:
                same_tool = False

            if same_tool:
                try:
                    w.close()
                    w.deleteLater()
                except Exception:
                    pass

        try:
            if _PYSIDE_VER == 6:
                QtCore.QCoreApplication.processEvents()
            else:
                QtWidgets.QApplication.processEvents()
        except Exception:
            pass

    _ab_ref_rig_instance = AIReferenceRigUI()

    x = cmds.optionVar(q=f"{TOOL_ID}_winX") if cmds.optionVar(ex=f"{TOOL_ID}_winX") else 520
    y = cmds.optionVar(q=f"{TOOL_ID}_winY") if cmds.optionVar(ex=f"{TOOL_ID}_winY") else 226

    _ab_ref_rig_instance.move(x, y)
    _ab_ref_rig_instance.show()
    _ab_ref_rig_instance.raise_()
    _ab_ref_rig_instance.activateWindow()
    return _ab_ref_rig_instance


# ---------------------------------------------------------------------------
# Auto-executable
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    show_ui()

# ── Callable entry point ──────────────────────────────────────────────────
show = show_ui  # alias — call: import ab_aiReferenceRig_v01; ab_aiReferenceRig_v01.show()
