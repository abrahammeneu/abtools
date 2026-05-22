#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_meshDiff_v01.py  (was ab_MeshDiff)
"""
ab_MeshDiff
===========

Compares two nearly-identical polygon meshes and selects the vertices
whose positions differ beyond a user-defined tolerance.

Usage:
    Run the script in Maya's Script Editor or add to a shelf button.

Requirements:
    * Maya 2024+ (PySide2 / PySide6)
    * maya.api.OpenMaya (om2)

Examples:
    .. code-block:: python

        import ab_MeshDiff
        ab_MeshDiff.show_ui()

Notes:
    Script created by ameneu and Claude Sonnet 4.6
    Date: 2026-04-29
    Version: n01_001
"""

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
import maya.api.OpenMaya as om2
import maya.OpenMayaUI as omui

try:
except ImportError:


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
WIN_TITLE   = "ab_ MeshDiff"
WIN_X       = 520
WIN_Y       = 226
OPT_POS_X   = "ab_MeshDiff_posX"
OPT_POS_Y   = "ab_MeshDiff_posY"

COLORS = {
    "bg_primary"   : "#393939",
    "bg_secondary" : "#4A4A4A",
    "bg_header"    : "#2D2D2D",
    "accent"       : "#5A9FD4",
    "accent_hover" : "#6BB6E8",
    "success"      : "#5CB85C",
    "warning"      : "#F0AD4E",
    "danger"       : "#D9534F",
    "vtx_color"    : "#D4C84A",   # vertex yellow from color-coding system
    "text"         : "#CCCCCC",
    "text_muted"   : "#888888",
    "text_dim"     : "#555555",
}


# ---------------------------------------------------------------------------
# Maya helpers
# ---------------------------------------------------------------------------

def _maya_main_window():
    """
    Return the Maya main window wrapped as a QWidget.

    :rtype: QtWidgets.QWidget
    """
    ptr = omui.MQtUtil.mainWindow()
    return shiboken.wrapInstance(int(ptr), QtWidgets.QWidget)


def _get_mesh_shape(node_name):
    """
    Return the mesh shape node for a given transform or shape name.

    :param node_name: Transform or shape node name.
    :type node_name: str
    :returns: Shape node name, or None if not a mesh.
    :rtype: str or None
    """
    if not cmds.objExists(node_name):
        return None
    shapes = cmds.listRelatives(node_name, shapes=True, noIntermediate=True, fullPath=True) or []
    for s in shapes:
        if cmds.nodeType(s) == "mesh":
            return s
    if cmds.nodeType(node_name) == "mesh":
        return node_name
    return None


def _get_mfn_mesh(node_name):
    """
    Build and return an ``om2.MFnMesh`` for the given node.

    :param node_name: Transform or mesh shape name.
    :type node_name: str
    :returns: Tuple of (MFnMesh, short_name) or (None, None) on failure.
    :rtype: tuple
    """
    shape = _get_mesh_shape(node_name)
    if shape is None:
        return None, None
    sel = om2.MSelectionList()
    sel.add(shape)
    dag = sel.getDagPath(0)
    return om2.MFnMesh(dag), node_name


def _vp_message(msg, duration=3500):
    """
    Display a fade message in the Maya viewport.

    :param msg: HTML-capable message string.
    :type msg: str
    :param duration: Display duration in ms.
    :type duration: int
    """
    try:
        cmds.inViewMessage(amg=msg, pos="botCenter", fade=True, fst=duration, fontSize=14)
    except Exception:
        print("[ab_MeshDiff] " + msg)


# ---------------------------------------------------------------------------
# Core comparison logic
# ---------------------------------------------------------------------------

def compare_meshes(mesh_a, mesh_b, tolerance=0.0001, space="object"):
    """
    Compare vertex positions between two meshes and return the indices that differ.

    Both meshes must share the same vertex count.  Positions are read via the
    OpenMaya2 API for performance on dense meshes.

    :param mesh_a: Name of the first mesh (transform or shape).
    :type mesh_a: str
    :param mesh_b: Name of the second mesh (transform or shape).
    :type mesh_b: str
    :param tolerance: Maximum positional distance to still be considered equal.
    :type tolerance: float
    :param space: ``"object"`` for object-space or ``"world"`` for world-space.
    :type space: str
    :returns: Sorted list of vertex indices that differ.
    :rtype: list[int]
    :raises ValueError: If meshes cannot be found or vertex counts differ.
    """
    fn_a, _ = _get_mfn_mesh(mesh_a)
    fn_b, _ = _get_mfn_mesh(mesh_b)

    if fn_a is None:
        raise ValueError("Cannot find mesh: {}".format(mesh_a))
    if fn_b is None:
        raise ValueError("Cannot find mesh: {}".format(mesh_b))

    mspace = om2.MSpace.kObject if space == "object" else om2.MSpace.kWorld

    pts_a = fn_a.getPoints(mspace)
    pts_b = fn_b.getPoints(mspace)

    if len(pts_a) != len(pts_b):
        raise ValueError(
            "Vertex count mismatch: {} has {}, {} has {}.".format(
                mesh_a, len(pts_a), mesh_b, len(pts_b)
            )
        )

    diff_indices = []
    for i, (pa, pb) in enumerate(zip(pts_a, pts_b)):
        delta = om2.MPoint(pa.x - pb.x, pa.y - pb.y, pa.z - pb.z)
        dist  = (delta.x**2 + delta.y**2 + delta.z**2) ** 0.5
        if dist > tolerance:
            diff_indices.append(i)

    return diff_indices


def select_diff_vertices(mesh_a, mesh_b, diff_indices, target="a"):
    """
    Select the differing vertices on one or both meshes.

    :param mesh_a: Name of Mesh A.
    :type mesh_a: str
    :param mesh_b: Name of Mesh B.
    :type mesh_b: str
    :param diff_indices: List of vertex indices to select.
    :type diff_indices: list[int]
    :param target: Which mesh(es) to select on — ``"a"``, ``"b"``, or ``"both"``.
    :type target: str
    """
    if not diff_indices:
        cmds.select(clear=True)
        return

    components = []
    if target in ("a", "both"):
        components += ["{}.vtx[{}]".format(mesh_a, i) for i in diff_indices]
    if target in ("b", "both"):
        components += ["{}.vtx[{}]".format(mesh_b, i) for i in diff_indices]

    cmds.select(components, replace=True)


# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------

class ABMeshDiffUI(_AbClickAway, QtWidgets.QWidget):
    """
    Main window for the ab_MeshDiff tool.

    Lets the user pick two meshes, set a tolerance, choose comparison space,
    run the diff, and select the resulting differing vertices.
    """

    def __init__(self, parent=None):
        """
        Initialise the UI.

        :param parent: Optional Qt parent widget.
        """
        super(ABMeshDiffUI, self).__init__(parent or _maya_main_window())

        self.setWindowTitle(WIN_TITLE)
        self.setWindowFlags(
            QtCore.Qt.FramelessWindowHint |
            QtCore.Qt.Window              |
            QtCore.Qt.Tool
        )
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        self.setFixedWidth(310)

        self._drag_pos = None
        self._last_diff = []
        self._mesh_a    = ""
        self._mesh_b    = ""

        self._build_ui()
        self._apply_styles()
        self._restore_position()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self):
        """Construct all widgets and layouts."""
        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(self._make_header())
        root.addWidget(self._make_body())

    def _make_header(self):
        """
        Build the frameless title-bar header.

        :rtype: QtWidgets.QWidget
        """
        header = QtWidgets.QWidget()
        header.setFixedHeight(32)
        header.setObjectName("header")

        hl = QtWidgets.QHBoxLayout(header)
        hl.setContentsMargins(10, 0, 6, 0)
        hl.setSpacing(4)

        dot = QtWidgets.QLabel("●")
        dot.setObjectName("dot")

        title = QtWidgets.QLabel(WIN_TITLE)
        title.setObjectName("title")

        hl.addWidget(dot)
        hl.addWidget(title)
        hl.addStretch()

        # help button
        help_btn = QtWidgets.QPushButton("?")
        help_btn.setFixedSize(20, 20)
        help_btn.setObjectName("helpBtn")
        help_btn.setToolTip("Help")
        help_btn.clicked.connect(self._show_help)

        # close button
        close_btn = QtWidgets.QPushButton("✕")
        close_btn.setFixedSize(20, 20)
        close_btn.setObjectName("closeBtn")
        close_btn.setToolTip("Close")
        close_btn.clicked.connect(self.close)

        hl.addWidget(help_btn)
        hl.addWidget(close_btn)

        return header

    def _make_body(self):
        """
        Build the body panel containing all controls.

        :rtype: QtWidgets.QWidget
        """
        body = QtWidgets.QWidget()
        body.setObjectName("body")

        vl = QtWidgets.QVBoxLayout(body)
        vl.setContentsMargins(10, 10, 10, 12)
        vl.setSpacing(8)

        # ── Mesh A picker ─────────────────────────────────────────────
        vl.addWidget(self._section_label("Mesh A"))
        row_a = QtWidgets.QHBoxLayout()
        row_a.setSpacing(4)
        self._field_a = QtWidgets.QLineEdit()
        self._field_a.setPlaceholderText("Pick or type mesh name…")
        self._field_a.setReadOnly(False)
        row_a.addWidget(self._field_a)
        btn_pick_a = QtWidgets.QPushButton("◈ Pick")
        btn_pick_a.setFixedWidth(60)
        btn_pick_a.setObjectName("pickBtn")
        btn_pick_a.clicked.connect(lambda *_: self._pick_mesh("a"))
        row_a.addWidget(btn_pick_a)
        vl.addLayout(row_a)

        # ── Mesh B picker ─────────────────────────────────────────────
        vl.addWidget(self._section_label("Mesh B"))
        row_b = QtWidgets.QHBoxLayout()
        row_b.setSpacing(4)
        self._field_b = QtWidgets.QLineEdit()
        self._field_b.setPlaceholderText("Pick or type mesh name…")
        self._field_b.setReadOnly(False)
        row_b.addWidget(self._field_b)
        btn_pick_b = QtWidgets.QPushButton("◈ Pick")
        btn_pick_b.setFixedWidth(60)
        btn_pick_b.setObjectName("pickBtn")
        btn_pick_b.clicked.connect(lambda *_: self._pick_mesh("b"))
        row_b.addWidget(btn_pick_b)
        vl.addLayout(row_b)

        # ── Separator ─────────────────────────────────────────────────
        vl.addWidget(self._separator())

        # ── Tolerance ─────────────────────────────────────────────────
        tol_row = QtWidgets.QHBoxLayout()
        tol_row.setSpacing(6)
        tol_row.addWidget(self._section_label("Tolerance"))
        self._tol_spin = QtWidgets.QDoubleSpinBox()
        self._tol_spin.setDecimals(6)
        self._tol_spin.setMinimum(0.000001)
        self._tol_spin.setMaximum(100.0)
        self._tol_spin.setSingleStep(0.0001)
        self._tol_spin.setValue(0.0001)
        self._tol_spin.setFixedWidth(100)
        self._tol_spin.setToolTip(
            "Vertices further apart than this distance are considered different.\n"
            "Increase for loose meshes; decrease for precision checks."
        )
        tol_row.addStretch()
        tol_row.addWidget(self._tol_spin)
        vl.addLayout(tol_row)

        # ── Space ─────────────────────────────────────────────────────
        space_row = QtWidgets.QHBoxLayout()
        space_row.setSpacing(6)
        space_row.addWidget(self._section_label("Space"))
        self._space_combo = QtWidgets.QComboBox()
        self._space_combo.addItems(["Object Space", "World Space"])
        self._space_combo.setToolTip(
            "Object Space: ignores transforms (good for identical pivots).\n"
            "World Space: includes all transforms (good for meshes in the scene)."
        )
        space_row.addStretch()
        space_row.addWidget(self._space_combo)
        vl.addLayout(space_row)

        # ── Select target ─────────────────────────────────────────────
        sel_row = QtWidgets.QHBoxLayout()
        sel_row.setSpacing(6)
        sel_row.addWidget(self._section_label("Select On"))
        self._target_combo = QtWidgets.QComboBox()
        self._target_combo.addItems(["Mesh A", "Mesh B", "Both"])
        self._target_combo.setToolTip("Which mesh to place the vertex selection on.")
        sel_row.addStretch()
        sel_row.addWidget(self._target_combo)
        vl.addLayout(sel_row)

        # ── Separator ─────────────────────────────────────────────────
        vl.addWidget(self._separator())

        # ── Compare button ────────────────────────────────────────────
        self._compare_btn = QtWidgets.QPushButton("▶  Compare Meshes")
        self._compare_btn.setFixedHeight(34)
        self._compare_btn.setObjectName("compareBtn")
        self._compare_btn.clicked.connect(self._on_compare)
        vl.addWidget(self._compare_btn)

        # ── Reselect button (disabled until a compare is done) ────────
        self._reselect_btn = QtWidgets.QPushButton("⟳  Re-Select Diff Verts")
        self._reselect_btn.setFixedHeight(26)
        self._reselect_btn.setObjectName("reselectBtn")
        self._reselect_btn.setEnabled(False)
        self._reselect_btn.clicked.connect(self._on_reselect)
        vl.addWidget(self._reselect_btn)

        # ── Result label ──────────────────────────────────────────────
        self._result_label = QtWidgets.QLabel("No comparison run yet.")
        self._result_label.setAlignment(QtCore.Qt.AlignCenter)
        self._result_label.setObjectName("resultLabel")
        self._result_label.setWordWrap(True)
        vl.addWidget(self._result_label)

        return body

    # ------------------------------------------------------------------
    # Widget helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _section_label(text):
        """
        Create a small muted section label.

        :param text: Label text.
        :type text: str
        :rtype: QtWidgets.QLabel
        """
        lbl = QtWidgets.QLabel(text)
        lbl.setObjectName("sectionLabel")
        return lbl

    @staticmethod
    def _separator():
        """
        Create a horizontal divider line.

        :rtype: QtWidgets.QFrame
        """
        sep = QtWidgets.QFrame()
        sep.setFrameShape(QtWidgets.QFrame.HLine)
        sep.setFixedHeight(1)
        sep.setObjectName("separator")
        return sep

    # ------------------------------------------------------------------
    # Stylesheet
    # ------------------------------------------------------------------

    def _apply_styles(self):
        """Apply the AB_UI colour palette via Qt stylesheets."""
        self.setStyleSheet("""
            QWidget {{
                background-color: {bg_primary};
                color: {text};
                font-family: 'Segoe UI', Arial, sans-serif;
                font-size: 12px;
            }}
            QWidget#header {{
                background-color: {bg_header};
                border-radius: 0px;
            }}
            QLabel#dot {{
                color: {accent};
                font-size: 10px;
                background: transparent;
            }}
            QLabel#title {{
                color: {text};
                font-size: 13px;
                font-weight: bold;
                background: transparent;
            }}
            QLabel#sectionLabel {{
                color: {text_muted};
                font-size: 11px;
                background: transparent;
            }}
            QLabel#resultLabel {{
                color: {vtx_color};
                font-size: 11px;
                background-color: {bg_header};
                border-radius: 4px;
                padding: 5px;
            }}
            QFrame#separator {{
                background-color: {bg_header};
                border: none;
            }}
            QLineEdit {{
                background-color: {bg_secondary};
                border: 1px solid {bg_secondary};
                border-radius: 4px;
                padding: 4px 6px;
                color: {text};
            }}
            QLineEdit:focus {{
                border: 1px solid {accent};
            }}
            QPushButton {{
                background-color: {bg_secondary};
                color: {text};
                border-radius: 4px;
                padding: 4px 8px;
                border: 1px solid transparent;
            }}
            QPushButton:hover {{
                border: 1px solid {accent};
            }}
            QPushButton#helpBtn {{
                background-color: {accent};
                color: white;
                border-radius: 10px;
                font-weight: bold;
                font-size: 11px;
                padding: 0px;
            }}
            QPushButton#helpBtn:hover {{
                background-color: {accent_hover};
            }}
            QPushButton#closeBtn {{
                background-color: {danger};
                color: white;
                border-radius: 10px;
                font-size: 10px;
                padding: 0px;
            }}
            QPushButton#closeBtn:hover {{
                background-color: #E86060;
            }}
            QPushButton#pickBtn {{
                background-color: {bg_secondary};
                color: {accent};
                font-size: 11px;
                font-weight: bold;
            }}
            QPushButton#compareBtn {{
                background-color: {accent};
                color: white;
                font-size: 12px;
                font-weight: bold;
            }}
            QPushButton#compareBtn:hover {{
                background-color: {accent_hover};
            }}
            QPushButton#compareBtn:disabled {{
                background-color: {text_dim};
                color: {text_muted};
            }}
            QPushButton#reselectBtn {{
                background-color: {bg_secondary};
                color: {vtx_color};
                font-size: 11px;
            }}
            QPushButton#reselectBtn:disabled {{
                color: {text_dim};
            }}
            QComboBox {{
                background-color: {bg_secondary};
                border: 1px solid {bg_secondary};
                border-radius: 4px;
                padding: 3px 6px;
                color: {text};
                min-width: 110px;
            }}
            QComboBox:hover {{
                border: 1px solid {accent};
            }}
            QComboBox QAbstractItemView {{
                background-color: {bg_secondary};
                selection-background-color: {accent};
                color: {text};
                border: 1px solid {accent};
            }}
            QDoubleSpinBox {{
                background-color: {bg_secondary};
                border: 1px solid {bg_secondary};
                border-radius: 4px;
                padding: 3px 5px;
                color: {text};
            }}
            QDoubleSpinBox:hover {{
                border: 1px solid {accent};
            }}
            QToolTip {{
                background-color: {bg_secondary};
                color: {text};
                border: 1px solid {accent};
                border-radius: 4px;
                padding: 5px;
            }}
        """.format(**COLORS))

    # ------------------------------------------------------------------
    # Slot handlers
    # ------------------------------------------------------------------

    def _pick_mesh(self, slot):
        """
        Populate a mesh field from the current Maya selection.

        :param slot: ``"a"`` or ``"b"``.
        :type slot: str
        """
        sel = cmds.ls(selection=True, transforms=True) or []
        if not sel:
            self._result_label.setText("⚠  Nothing selected in scene.")
            return

        node = sel[0]
        if _get_mesh_shape(node) is None:
            self._result_label.setText("⚠  '{}' is not a mesh.".format(node))
            return

        if slot == "a":
            self._field_a.setText(node)
        else:
            self._field_b.setText(node)
        self._result_label.setText("Picked: {}".format(node))

    def _on_compare(self):
        """
        Run the mesh comparison and select differing vertices.
        """
        mesh_a = self._field_a.text().strip()
        mesh_b = self._field_b.text().strip()

        if not mesh_a or not mesh_b:
            self._result_label.setText("⚠  Please set both Mesh A and Mesh B.")
            return
        if mesh_a == mesh_b:
            self._result_label.setText("⚠  Mesh A and B are the same object.")
            return

        tolerance = self._tol_spin.value()
        space = "object" if self._space_combo.currentIndex() == 0 else "world"
        target_map = {0: "a", 1: "b", 2: "both"}
        target = target_map[self._target_combo.currentIndex()]

        try:
            diff = compare_meshes(mesh_a, mesh_b, tolerance=tolerance, space=space)
        except ValueError as e:
            self._result_label.setText("✖  {}".format(str(e)))
            _vp_message("<span style='color:#D9534F;'>ab_MeshDiff: {}</span>".format(str(e)))
            return

        self._last_diff = diff
        self._mesh_a    = mesh_a
        self._mesh_b    = mesh_b

        if not diff:
            self._result_label.setText("✔  Meshes are identical within tolerance.")
            cmds.select(clear=True)
            _vp_message("<span style='color:#5CB85C;'>ab_MeshDiff: Meshes are identical.</span>")
            self._reselect_btn.setEnabled(False)
        else:
            total_verts = _get_mfn_mesh(mesh_a)[0].numVertices
            pct = 100.0 * len(diff) / total_verts
            self._result_label.setText(
                "◈  {} different vert{} found  ({:.1f}% of {})".format(
                    len(diff),
                    "s" if len(diff) != 1 else "",
                    pct,
                    total_verts
                )
            )
            select_diff_vertices(mesh_a, mesh_b, diff, target=target)
            _vp_message(
                "<span style='color:#D4C84A;'>ab_MeshDiff: {} diff vert{} selected.</span>".format(
                    len(diff), "s" if len(diff) != 1 else ""
                )
            )
            self._reselect_btn.setEnabled(True)

    def _on_reselect(self):
        """
        Re-apply the selection from the last comparison without re-running it.
        """
        if not self._last_diff:
            return
        target_map = {0: "a", 1: "b", 2: "both"}
        target = target_map[self._target_combo.currentIndex()]
        select_diff_vertices(self._mesh_a, self._mesh_b, self._last_diff, target=target)
        _vp_message(
            "<span style='color:#D4C84A;'>ab_MeshDiff: Re-selected {} vert{}.</span>".format(
                len(self._last_diff),
                "s" if len(self._last_diff) != 1 else ""
            )
        )

    # ------------------------------------------------------------------
    # Help dialog
    # ------------------------------------------------------------------

    def _show_help(self):
        """Display the help / about pop-out window."""
        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle("ab_MeshDiff — Help")
        dlg.setFixedSize(370, 370)
        dlg.setStyleSheet("""
            QDialog  {{ background-color: {bg_primary}; color: {text}; }}
            QLabel   {{ background: transparent; font-size: 12px; }}
            QPushButton {{
                background-color: {accent};
                color: white;
                border-radius: 4px;
                padding: 5px 10px;
                font-weight: bold;
            }}
            QPushButton:hover {{ background-color: {accent_hover}; }}
        """.format(**COLORS))

        # position to the right of the main window
        gp = self.mapToGlobal(self.rect().topRight())
        dlg.move(gp.x() + 10, gp.y())

        layout = QtWidgets.QVBoxLayout(dlg)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(10)

        text = QtWidgets.QLabel("""
<b style="font-size:13px;">ab_MeshDiff</b><br><br>
<b>What it does:</b><br>
Compares the vertex positions of two nearly-identical meshes
and selects the vertices that have moved or diverged beyond a
set tolerance.<br><br>
<b>How it works:</b><br>
1. Set <b>Mesh A</b> and <b>Mesh B</b> using the Pick buttons
   (select the mesh in the viewport first).<br>
2. Adjust <b>Tolerance</b> — the minimum positional distance
   for a vertex to be considered different.<br>
3. Choose <b>Space</b>: Object Space ignores transforms;
   World Space accounts for them.<br>
4. Choose <b>Select On</b>: which mesh the selection lands on.<br>
5. Press <b>Compare Meshes</b>.<br>
6. Use <b>Re-Select</b> to restore the selection after
   clicking elsewhere.<br><br>
<i style="color:{text_muted};">Both meshes must have the same
vertex count.</i><br><br>
<hr>
<i>Created by ameneu and AI<br>
April 2026 — v.n01_001</i>
""".format(**COLORS))
        text.setWordWrap(True)
        layout.addWidget(text)
        layout.addStretch()

        close_btn = QtWidgets.QPushButton("Close")
        close_btn.setFixedHeight(30)
        close_btn.clicked.connect(dlg.close)
        layout.addWidget(close_btn)

        dlg.exec_()

    # ------------------------------------------------------------------
    # Drag / position persistence
    # ------------------------------------------------------------------

    def mousePressEvent(self, event):
        """
        Begin window drag on left-click in the header area.

        :param event: Qt mouse press event.
        """
        if event.button() == QtCore.Qt.LeftButton:
            self._drag_pos = event.globalPos() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event):
        """
        Move window while dragging.

        :param event: Qt mouse move event.
        """
        if self._drag_pos and event.buttons() == QtCore.Qt.LeftButton:
            self.move(event.globalPos() - self._drag_pos)

    def mouseReleaseEvent(self, event):
        """
        End drag and reset drag position.

        :param event: Qt mouse release event.
        """
        self._drag_pos = None

    def closeEvent(self, event):
        """
        Persist window position to Maya optionVars on close.

        :param event: Qt close event.
        """
        pos = self.pos()
        cmds.optionVar(iv=(OPT_POS_X, pos.x()))
        cmds.optionVar(iv=(OPT_POS_Y, pos.y()))
        super(ABMeshDiffUI, self).closeEvent(event)

    def _restore_position(self):
        """Restore last window position, falling back to default."""
        x = cmds.optionVar(q=OPT_POS_X) if cmds.optionVar(ex=OPT_POS_X) else WIN_X
        y = cmds.optionVar(q=OPT_POS_Y) if cmds.optionVar(ex=OPT_POS_Y) else WIN_Y
        self.move(int(x), int(y))


# ---------------------------------------------------------------------------
# Public launcher
# ---------------------------------------------------------------------------

_window_instance = None


def show_ui():
    """
    Create and display the ab_MeshDiff tool window.

    Re-uses a single global instance, closing any existing one first.

    :returns: The UI window instance.
    :rtype: ABMeshDiffUI
    """
    global _window_instance
    try:
        if _window_instance is not None:
            _window_instance.close()
            _window_instance.deleteLater()
    except Exception:
        pass

    _window_instance = ABMeshDiffUI()
    _window_instance.show()
    _window_instance.raise_()
    _window_instance.activateWindow()
    return _window_instance


# ---------------------------------------------------------------------------
# Auto-execute
# ---------------------------------------------------------------------------

show_ui()

# ── Callable entry point ──────────────────────────────────────────────────
show = show_ui  # alias — call: import ab_meshDiff_v01; ab_meshDiff_v01.show()
