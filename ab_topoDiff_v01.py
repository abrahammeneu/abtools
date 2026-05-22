#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_topoDiff_v01.py  (was ab_TopoDiff)
"""
ab_TopoDiff
===========

Locates topology discrepancies between two meshes by comparing their
**connectivity graphs**, not vertex positions.

Works for meshes with completely different shapes but the same (or almost
the same) topology — the classic "same rig, different retopo" scenario.

Algorithm — Synchronized Dual-Graph BFS
----------------------------------------
The mesh dual-graph has one node per face and one edge between adjacent faces.
Starting from a user-selected matching seed-face on each mesh, the tool walks
both dual-graphs simultaneously in BFS order:

1.  Pop face pair ``(fo, ft)`` from queue.
2.  Read the **ordered** edge-neighbor list of both faces (om2 guarantees
    edges are returned in consistent CCW winding order per face).
3.  Align the two lists by the edge we *arrived through* (rotation offset).
4.  For each slot ``i``:

    - Both boundary  → OK, skip.
    - One boundary, one not  → **divergence**, mark both faces.
    - Both interior, already consistently mapped  → skip.
    - Both interior, not yet mapped  → map ``neighbor_o → neighbor_t``,
      push pair to queue.
    - Mapping conflict  → **divergence**, mark both faces.
    - Different polygon degree (e.g. tri vs quad)  → **divergence**.

5.  Faces never reached by BFS are **unmapped** — also part of the diff.

Result: divergent + unmapped faces are selected and/or painted on both meshes,
showing exactly which region the discrepancy is in.

:note:
    Script created by ameneu and Claude Sonnet 4.6
    Date: 2026-02-25
    Version: n01_005
"""

# ---------------------------------------------------------------------------
# Imports
# ---------------------------------------------------------------------------
from __future__ import annotations

import re
from collections import deque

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


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
WINDOW_OBJ   = "ab_TopoDiff_Win"
WINDOW_TITLE = "Topo Diff"
VERSION      = "n01_005"
DATE         = "2026-02-25"
WIN_X, WIN_Y = 520, 226
WIN_W        = 310

C = {
    "bg":    "#393939",
    "bg2":   "#4A4A4A",
    "acc":   "#5A9FD4",
    "acc2":  "#6BB6E8",
    "ok":    "#5CB85C",
    "warn":  "#F0AD4E",
    "bad":   "#D9534F",
    "purp":  "#8A5FD4",
    "txt":   "#CCCCCC",
    "muted": "#888888",
}
FS = 12  # base font size


# ---------------------------------------------------------------------------
# Utility helpers
# ---------------------------------------------------------------------------

def _main_win() -> QtWidgets.QWidget:
    """Return Maya's main window as a Qt widget."""
    return wrapInstance(int(omui.MQtUtil.mainWindow()), QtWidgets.QWidget)


def _vmsg(text: str, colour: str = "white") -> None:
    """Show an in-viewport message and echo plain text to Script Editor."""
    plain = re.sub(r"<[^>]+>", "", text)
    print(f"[TopoDiff] {plain}")
    try:
        cmds.inViewMessage(
            amg=f'<span style="color:{colour};">{text}</span>',
            pos="botCenter", fade=True, fst=3500,
        )
    except Exception:
        pass


def _get_shape(node: str) -> str | None:
    """
    Return the full-DAG-path mesh shape for *node*.

    Always returns a full path so duplicate short-names never cause ambiguity.

    :param node: Short or full-path transform or shape name.
    :returns: Full-path shape, or ``None``.
    """
    longs = cmds.ls(node, long=True) or []
    if not longs:
        return None
    lng = longs[0]
    if cmds.nodeType(lng) == "mesh":
        return lng
    shapes = cmds.listRelatives(lng, shapes=True, noIntermediate=True,
                                type="mesh", fullPath=True) or []
    return shapes[0] if shapes else None


# ---------------------------------------------------------------------------
# Core algorithm — build adjacency & BFS
# ---------------------------------------------------------------------------

def build_face_adj(shape: str) -> list[list[tuple[int, int]]]:
    """
    Build a per-face ordered edge-neighbor table for *shape*.

    For each face ``f`` the result is an ordered list ``[(edge_id, nbr_face_id), …]``
    where the ordering matches Maya's CCW winding order for that face.
    ``nbr_face_id`` is ``-1`` on a boundary edge.

    Uses the OpenMaya 2 C++ iterators directly — far faster than polyInfo loops.

    :param shape: Full-path mesh shape node.
    :returns: ``face_adj[face_id] = [(edge_id, neighbor_face_id), …]``
    :rtype: list[list[tuple[int, int]]]
    """
    sel = om2.MSelectionList()
    sel.add(shape)
    dag = sel.getDagPath(0)

    # Pass 1 — edge → connected faces
    edge_faces: dict[int, list[int]] = {}
    edge_it = om2.MItMeshEdge(dag)
    while not edge_it.isDone():
        ei = edge_it.index()
        edge_faces[ei] = list(edge_it.getConnectedFaces())
        edge_it.next()

    # Pass 2 — per face, ordered edge list → neighbor face per slot
    n_faces = om2.MFnMesh(dag).numPolygons
    face_adj: list[list[tuple[int, int]]] = [[] for _ in range(n_faces)]

    poly_it = om2.MItMeshPolygon(dag)
    while not poly_it.isDone():
        fi = poly_it.index()
        edges = list(poly_it.getEdges())
        adj = []
        for e in edges:
            others = [f for f in edge_faces.get(e, []) if f != fi]
            adj.append((e, others[0] if others else -1))
        face_adj[fi] = adj
        poly_it.next()

    return face_adj


def trace_topology(
    orig_shape:  str,
    target_shape: str,
    seed_o:      int,
    seed_t:      int,
) -> dict:
    """
    Run synchronized dual-graph BFS from the seed face pair.

    Compares the *connectivity structure* of both meshes, not positions.
    Works for meshes with completely different geometry/shape.

    :param orig_shape:   Full-path shape of the original mesh.
    :param target_shape: Full-path shape of the target mesh.
    :param seed_o:       Face index on the original to start from.
    :param seed_t:       Face index on the target to start from.
    :returns: Result dict with keys:

        - ``n_faces_o``       – total face count of original
        - ``n_faces_t``       – total face count of target
        - ``n_matched``       – face pairs successfully mapped
        - ``diverge_o``       – face indices on original at divergence boundary
        - ``diverge_t``       – face indices on target at divergence boundary
        - ``unmapped_o``      – face indices on original never reached by BFS
        - ``unmapped_t``      – face indices on target never reached by BFS
        - ``all_bad_o``       – union of diverge + unmapped on original
        - ``all_bad_t``       – union of diverge + unmapped on target

    :rtype: dict
    """
    adj_o = build_face_adj(orig_shape)
    adj_t = build_face_adj(target_shape)

    n_o = len(adj_o)
    n_t = len(adj_t)

    # Validate seed faces
    if seed_o >= n_o:
        raise RuntimeError(f"Seed face {seed_o} out of range for original ({n_o} faces).")
    if seed_t >= n_t:
        raise RuntimeError(f"Seed face {seed_t} out of range for target ({n_t} faces).")

    mapped:    dict[int, int] = {}   # orig_face → target_face
    visited_o: set[int]       = set()
    visited_t: set[int]       = set()
    diverge_o: set[int]       = set()
    diverge_t: set[int]       = set()

    # Queue items: (fo, ft, entry_edge_o, entry_edge_t)
    # entry edges are None for the very first seed pair
    queue: deque = deque()
    queue.append((seed_o, seed_t, None, None))
    mapped[seed_o] = seed_t
    visited_o.add(seed_o)
    visited_t.add(seed_t)

    while queue:
        fo, ft, eo_in, et_in = queue.popleft()

        nbrs_o = adj_o[fo]   # [(edge_id, nbr_face_id), …]
        nbrs_t = adj_t[ft]

        # Different polygon degree → can't align, divergence
        if len(nbrs_o) != len(nbrs_t):
            diverge_o.add(fo)
            diverge_t.add(ft)
            continue

        # ── Rotation alignment ────────────────────────────────────────
        # When we arrived here via edge pair (eo_in, et_in), we know
        # those two edges correspond to each other.  We rotate nbrs_t
        # so that et_in sits at the same slot as eo_in in nbrs_o.
        if eo_in is not None:
            pos_o = next((i for i, (e, _) in enumerate(nbrs_o) if e == eo_in), 0)
            pos_t = next((i for i, (e, _) in enumerate(nbrs_t) if e == et_in), 0)
            shift = (pos_o - pos_t) % len(nbrs_t)
            nbrs_t = nbrs_t[shift:] + nbrs_t[:shift]

        # ── Walk neighbor slots ───────────────────────────────────────
        for (eo, no), (et, nt) in zip(nbrs_o, nbrs_t):
            if no == -1 and nt == -1:
                continue                    # both boundary — OK

            if no == -1 or nt == -1:
                # One side is boundary, the other isn't
                diverge_o.add(fo)
                diverge_t.add(ft)
                continue

            if no in visited_o or nt in visited_t:
                # Already visited — check consistency
                if mapped.get(no) != nt:
                    diverge_o.add(no)
                    diverge_t.add(nt)
                continue

            # New, unvisited pair — map and enqueue
            mapped[no] = nt
            visited_o.add(no)
            visited_t.add(nt)
            queue.append((no, nt, eo, et))

    unmapped_o = list(set(range(n_o)) - visited_o)
    unmapped_t = list(set(range(n_t)) - visited_t)

    all_bad_o = list(diverge_o | set(unmapped_o))
    all_bad_t = list(diverge_t | set(unmapped_t))

    return {
        "n_faces_o":  n_o,
        "n_faces_t":  n_t,
        "n_matched":  len(mapped),
        "diverge_o":  list(diverge_o),
        "diverge_t":  list(diverge_t),
        "unmapped_o": unmapped_o,
        "unmapped_t": unmapped_t,
        "all_bad_o":  all_bad_o,
        "all_bad_t":  all_bad_t,
    }


# ---------------------------------------------------------------------------
# Selection / painting helpers
# ---------------------------------------------------------------------------

def select_faces(shape: str, face_indices: list[int]) -> None:
    """
    Select *face_indices* on *shape* in component mode.

    :param shape: Full-path mesh shape.
    :param face_indices: Face indices to select.
    """
    if not face_indices:
        cmds.select(clear=True)
        return
    cmds.select([f"{shape}.f[{fi}]" for fi in face_indices], replace=True)


def paint_faces(
    shape:        str,
    face_indices: list[int],
    colour:       tuple = (1.0, 0.15, 0.15),
) -> None:
    """
    Paint *face_indices* with *colour* and all other verts neutral grey.

    Uses ``polyListComponentConversion`` for a batch-efficient face→vert
    conversion rather than iterating every vertex individually.

    :param shape: Full-path mesh shape.
    :param face_indices: Faces to highlight.
    :param colour: RGB tuple for highlighted faces.
    """
    cmds.setAttr(f"{shape}.displayColors", 1)

    # Paint all vertices neutral first (batch — single cmds call)
    cmds.select(f"{shape}.vtx[*]", replace=True)
    cmds.polyColorPerVertex(rgb=(0.22, 0.22, 0.22), a=1.0)

    if face_indices:
        cmds.select([f"{shape}.f[{fi}]" for fi in face_indices], replace=True)
        # Convert face selection to vertex selection, then paint
        vtx_sel = cmds.polyListComponentConversion(toVertex=True)
        vtx_sel = cmds.ls(vtx_sel, flatten=True)
        if vtx_sel:
            cmds.select(vtx_sel, replace=True)
            cmds.polyColorPerVertex(rgb=colour, a=1.0)

    cmds.select(clear=True)


def clear_paint(shape: str) -> None:
    """
    Remove all per-vertex colour from *shape*.

    :param shape: Full-path mesh shape.
    """
    cmds.setAttr(f"{shape}.displayColors", 0)
    for cs in cmds.polyColorSet(shape, q=True, allColorSets=True) or []:
        try:
            cmds.polyColorSet(shape, delete=True, colorSet=cs)
        except Exception:
            pass


# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------

class TopoDiffUI(_AbClickAway, QtWidgets.QWidget):
    """
    Compact frameless UI for Topology Diff — Synchronized BFS mode.

    The user loads two meshes, picks a matching face on each as a seed,
    then runs the trace. Results are shown as face counts and can be
    selected / painted for inspection.
    """

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent or _main_win())
        self.setObjectName(WINDOW_OBJ)
        self.setWindowTitle(WINDOW_TITLE)
        self.setWindowFlags(QtCore.Qt.Tool | QtCore.Qt.FramelessWindowHint)
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        self.setAttribute(QtCore.Qt.WA_DeleteOnClose,    True)

        self._drag_pos: QtCore.QPoint | None = None

        # State
        self._orig_name:  str       = ""
        self._tgt_name:   str       = ""
        self._seed_o:     int | None = None
        self._seed_t:     int | None = None
        self._result:     dict | None = None

        self._apply_stylesheet()
        self._build_ui()
        self.move(WIN_X, WIN_Y)

    # ------------------------------------------------------------------
    # Stylesheet
    # ------------------------------------------------------------------

    def _apply_stylesheet(self) -> None:
        self.setStyleSheet(f"""
            QWidget  {{ background:{C['bg']}; color:{C['txt']};
                        font-family:'Segoe UI',Arial,sans-serif; font-size:{FS}px; }}
            QLabel   {{ background:transparent; border:none; }}
            QPushButton {{
                background:{C['bg2']}; color:{C['txt']};
                border:1px solid {C['bg2']}; border-radius:4px;
                padding:3px 6px; font-size:{FS-1}px; font-weight:bold;
            }}
            QPushButton:hover  {{ border:1px solid {C['acc']}; }}
            QPushButton:disabled {{ color:{C['muted']}; background:{C['bg2']}; }}
            QLineEdit {{
                background:{C['bg2']}; border:1px solid {C['bg2']};
                border-radius:3px; padding:2px 5px;
                font-size:{FS-1}px; color:{C['txt']};
            }}
            QLineEdit:focus {{ border:1px solid {C['acc']}; }}
            QFrame#sep {{ background:{C['bg2']}; min-height:1px; max-height:1px; }}
            QToolTip {{ background:{C['bg']}; color:{C['txt']};
                        border:1px solid {C['acc']}; border-radius:3px; padding:4px; }}
        """)

    # ------------------------------------------------------------------
    # UI assembly
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(5)

        self._build_header(root)
        self._sep(root)
        self._build_mesh_loaders(root)
        self._sep(root)
        self._build_seed_loaders(root)
        self._sep(root)
        self._build_results(root)
        self._sep(root)
        self._build_actions(root)

        self.setFixedWidth(WIN_W)
        self.adjustSize()

    # ── Header ─────────────────────────────────────────────────────────

    def _build_header(self, lay: QtWidgets.QVBoxLayout) -> None:
        row = QtWidgets.QHBoxLayout()
        row.setSpacing(5)

        icon = QtWidgets.QLabel("⬡")
        icon.setStyleSheet(f"color:{C['acc']}; font-size:{FS+4}px;")
        title = QtWidgets.QLabel(WINDOW_TITLE)
        title.setStyleSheet(f"font-size:{FS+2}px; font-weight:bold;")

        help_btn  = self._circle_btn("?", C["acc"],  C["acc2"], "Help")
        close_btn = self._circle_btn("✕", C["bad"],  "#E06060", "Close")
        help_btn.clicked.connect(self._show_help)
        close_btn.clicked.connect(self.close)

        row.addWidget(icon)
        row.addWidget(title)
        row.addStretch()
        row.addWidget(help_btn)
        row.addWidget(close_btn)
        lay.addLayout(row)

    # ── Mesh loaders ───────────────────────────────────────────────────

    def _build_mesh_loaders(self, lay: QtWidgets.QVBoxLayout) -> None:
        grid = QtWidgets.QGridLayout()
        grid.setSpacing(4)
        grid.setColumnStretch(1, 1)

        self._orig_field = self._name_field("select mesh → ◀ Sel")
        self._tgt_field  = self._name_field("select mesh → ◀ Sel")
        self._orig_field.returnPressed.connect(self._confirm_orig_field)
        self._tgt_field.returnPressed.connect(self._confirm_tgt_field)

        lo = self._sel_btn_blue("◀ Mesh")
        lt = self._sel_btn_blue("◀ Mesh")
        lo.setToolTip("Select a mesh in the viewport, then click")
        lt.setToolTip("Select a mesh in the viewport, then click")
        lo.clicked.connect(self._load_orig)
        lt.clicked.connect(self._load_tgt)

        grid.addWidget(self._muted("Original"), 0, 0)
        grid.addWidget(self._orig_field,        0, 1)
        grid.addWidget(lo,                      0, 2)
        grid.addWidget(self._muted("Target  "), 1, 0)
        grid.addWidget(self._tgt_field,         1, 1)
        grid.addWidget(lt,                      1, 2)

        lay.addLayout(grid)

    # ── Seed face loaders ──────────────────────────────────────────────

    def _build_seed_loaders(self, lay: QtWidgets.QVBoxLayout) -> None:
        # Section label
        hdr = QtWidgets.QLabel("Seed faces  (select 1 matching face on each mesh)")
        hdr.setStyleSheet(f"color:{C['muted']}; font-size:{FS-2}px;")
        hdr.setWordWrap(True)
        lay.addWidget(hdr)

        grid = QtWidgets.QGridLayout()
        grid.setSpacing(4)
        grid.setColumnStretch(1, 1)

        self._seed_o_field = self._name_field("—")
        self._seed_o_field.setReadOnly(True)
        self._seed_t_field = self._name_field("—")
        self._seed_t_field.setReadOnly(True)

        so_btn = self._sel_btn_green("◀ Face")
        st_btn = self._sel_btn_green("◀ Face")
        so_btn.setToolTip(
            "Go into face component mode, select one face on the ORIGINAL\n"
            "that you know matches a face on the target, then click here."
        )
        st_btn.setToolTip(
            "Go into face component mode, select the corresponding face\n"
            "on the TARGET, then click here."
        )
        so_btn.clicked.connect(self._load_seed_orig)
        st_btn.clicked.connect(self._load_seed_tgt)

        grid.addWidget(self._muted("Orig seed"), 0, 0)
        grid.addWidget(self._seed_o_field,       0, 1)
        grid.addWidget(so_btn,                   0, 2)
        grid.addWidget(self._muted("Tgt  seed"), 1, 0)
        grid.addWidget(self._seed_t_field,       1, 1)
        grid.addWidget(st_btn,                   1, 2)

        lay.addLayout(grid)

    # ── Results panel ──────────────────────────────────────────────────

    def _build_results(self, lay: QtWidgets.QVBoxLayout) -> None:
        frame = QtWidgets.QFrame()
        frame.setStyleSheet(f"QFrame{{background:{C['bg2']};border-radius:5px;}}")
        fl = QtWidgets.QVBoxLayout(frame)
        fl.setContentsMargins(8, 6, 8, 6)
        fl.setSpacing(3)

        def stat_row(label: str, colour: str = C["txt"]) -> QtWidgets.QLabel:
            h = QtWidgets.QHBoxLayout()
            h.setSpacing(4)
            l = QtWidgets.QLabel(label)
            l.setStyleSheet(f"color:{C['muted']}; font-size:{FS-1}px;")
            v = QtWidgets.QLabel("—")
            v.setStyleSheet(f"color:{colour}; font-weight:bold;")
            v.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            h.addWidget(l)
            h.addStretch()
            h.addWidget(v)
            fl.addLayout(h)
            return v

        self._r_faces_o  = stat_row("Orig faces:")
        self._r_faces_t  = stat_row("Target faces:")
        self._r_delta    = stat_row("Δ faces:")

        div = QtWidgets.QFrame()
        div.setFrameShape(QtWidgets.QFrame.HLine)
        div.setStyleSheet(f"background:{C['bg']}; min-height:1px; max-height:1px;")
        fl.addWidget(div)

        self._r_matched  = stat_row("Matched pairs:",  C["ok"])
        self._r_div_o    = stat_row("Diverge (orig):", C["bad"])
        self._r_div_t    = stat_row("Diverge (tgt):",  C["bad"])
        self._r_unmap_o  = stat_row("Unmapped (orig):", C["warn"])
        self._r_unmap_t  = stat_row("Unmapped (tgt):",  C["warn"])

        lay.addWidget(frame)

    # ── Action buttons ─────────────────────────────────────────────────

    def _build_actions(self, lay: QtWidgets.QVBoxLayout) -> None:
        # Trace button
        self._trace_btn = QtWidgets.QPushButton("▶  Trace Topology")
        self._trace_btn.setFixedHeight(28)
        self._trace_btn.setFocusPolicy(QtCore.Qt.NoFocus)
        self._trace_btn.setStyleSheet(f"""
            QPushButton {{
                background:{C['acc']}; color:white; border:none;
                border-radius:4px; font-size:{FS}px; font-weight:bold;
            }}
            QPushButton:hover {{ background:{C['acc2']}; }}
        """)
        self._trace_btn.clicked.connect(self._run_trace)
        lay.addWidget(self._trace_btn)

        # On TARGET row
        tgt_lbl = QtWidgets.QLabel("On Target:")
        tgt_lbl.setStyleSheet(f"color:{C['muted']}; font-size:{FS-2}px; margin-top:2px;")
        lay.addWidget(tgt_lbl)

        rt = QtWidgets.QHBoxLayout()
        rt.setSpacing(4)
        self._sel_tgt = self._col_btn("Select Diff", C["warn"],  "#222",    "#F2BD60")
        self._pnt_tgt = self._col_btn("Paint Red",   C["bad"],   "white",   "#E06060")
        self._clr_tgt = self._col_btn("Clear",       C["bg2"],   C["txt"],  C["acc"])
        self._sel_tgt.setEnabled(False)
        self._pnt_tgt.setEnabled(False)
        self._clr_tgt.setEnabled(False)
        self._sel_tgt.setToolTip("Select divergent + unmapped faces on TARGET")
        self._pnt_tgt.setToolTip("Paint divergent + unmapped faces red on TARGET")
        self._clr_tgt.setToolTip("Remove vertex colour from TARGET")
        self._sel_tgt.clicked.connect(self._select_tgt)
        self._pnt_tgt.clicked.connect(self._paint_tgt)
        self._clr_tgt.clicked.connect(self._clear_tgt)
        rt.addWidget(self._sel_tgt)
        rt.addWidget(self._pnt_tgt)
        rt.addWidget(self._clr_tgt)
        lay.addLayout(rt)

        # On ORIGINAL row
        orig_lbl = QtWidgets.QLabel("On Original:")
        orig_lbl.setStyleSheet(f"color:{C['muted']}; font-size:{FS-2}px; margin-top:2px;")
        lay.addWidget(orig_lbl)

        ro = QtWidgets.QHBoxLayout()
        ro.setSpacing(4)
        self._sel_orig = self._col_btn("Select Diff", C["purp"],  "white",  "#A07FF4")
        self._pnt_orig = self._col_btn("Paint Purp",  C["purp"],  "white",  "#A07FF4")
        self._clr_orig = self._col_btn("Clear",       C["bg2"],   C["txt"], C["acc"])
        self._sel_orig.setEnabled(False)
        self._pnt_orig.setEnabled(False)
        self._clr_orig.setEnabled(False)
        self._sel_orig.setToolTip("Select divergent + unmapped faces on ORIGINAL")
        self._pnt_orig.setToolTip("Paint divergent + unmapped faces purple on ORIGINAL")
        self._clr_orig.setToolTip("Remove vertex colour from ORIGINAL")
        self._sel_orig.clicked.connect(self._select_orig)
        self._pnt_orig.clicked.connect(self._paint_orig)
        self._clr_orig.clicked.connect(self._clear_orig)
        ro.addWidget(self._sel_orig)
        ro.addWidget(self._pnt_orig)
        ro.addWidget(self._clr_orig)
        lay.addLayout(ro)

    # ------------------------------------------------------------------
    # Widget factories
    # ------------------------------------------------------------------

    def _circle_btn(self, sym: str, bg: str, hover: str, tip: str) -> QtWidgets.QPushButton:
        btn = QtWidgets.QPushButton(sym)
        btn.setFixedSize(20, 20)
        btn.setToolTip(tip)
        btn.setFocusPolicy(QtCore.Qt.NoFocus)
        btn.setStyleSheet(f"""
            QPushButton {{
                background:{bg}; color:white; border-radius:10px;
                font-size:{FS-1}px; border:none; padding:0px;
            }}
            QPushButton:hover {{ background:{hover}; }}
        """)
        return btn

    def _col_btn(self, label: str, bg: str, fg: str, hover: str) -> QtWidgets.QPushButton:
        btn = QtWidgets.QPushButton(label)
        btn.setFixedHeight(24)
        btn.setFocusPolicy(QtCore.Qt.NoFocus)
        btn.setStyleSheet(f"""
            QPushButton {{
                background:{bg}; color:{fg}; border:none;
                border-radius:4px; font-size:{FS-1}px; font-weight:bold;
            }}
            QPushButton:hover {{ background:{hover}; }}
            QPushButton:disabled {{ background:{C['bg2']}; color:{C['muted']}; }}
        """)
        return btn

    def _sel_btn_blue(self, label: str) -> QtWidgets.QPushButton:
        btn = QtWidgets.QPushButton(label)
        btn.setFixedSize(62, 22)
        btn.setFocusPolicy(QtCore.Qt.NoFocus)
        btn.setStyleSheet(f"""
            QPushButton {{
                background:{C['acc']}; color:white; border:none;
                border-radius:3px; font-size:{FS-1}px; font-weight:bold;
            }}
            QPushButton:hover {{ background:{C['acc2']}; }}
        """)
        return btn

    def _sel_btn_green(self, label: str) -> QtWidgets.QPushButton:
        btn = QtWidgets.QPushButton(label)
        btn.setFixedSize(62, 22)
        btn.setFocusPolicy(QtCore.Qt.NoFocus)
        btn.setStyleSheet(f"""
            QPushButton {{
                background:{C['ok']}; color:white; border:none;
                border-radius:3px; font-size:{FS-1}px; font-weight:bold;
            }}
            QPushButton:hover {{ background:#6DC86D; }}
        """)
        return btn

    def _name_field(self, placeholder: str) -> QtWidgets.QLineEdit:
        f = QtWidgets.QLineEdit()
        f.setPlaceholderText(placeholder)
        f.setFixedHeight(22)
        return f

    def _muted(self, text: str) -> QtWidgets.QLabel:
        l = QtWidgets.QLabel(text)
        l.setStyleSheet(f"color:{C['muted']}; font-size:{FS-1}px;")
        return l

    def _sep(self, lay: QtWidgets.QVBoxLayout) -> None:
        line = QtWidgets.QFrame()
        line.setObjectName("sep")
        line.setFrameShape(QtWidgets.QFrame.HLine)
        lay.addWidget(line)

    # ------------------------------------------------------------------
    # Mesh load slots
    # ------------------------------------------------------------------

    def _read_mesh_sel(self) -> str | None:
        """Read currently selected mesh as full-path transform. Preserves Maya selection."""
        sel = cmds.ls(selection=True, long=True) or []
        if not sel:
            _vmsg("⚠ Nothing selected — select a mesh first.", "orange")
            return None
        shape = _get_shape(sel[0])
        if not shape:
            _vmsg(f"⚠ '{sel[0]}' is not a polygon mesh.", "orange")
            return None
        return sel[0]

    def _load_orig(self) -> None:
        name = self._read_mesh_sel()
        if name:
            self._orig_name = name
            self._orig_field.setText(name.rsplit("|", 1)[-1])
            self._orig_field.setToolTip(name)
            _vmsg(f"Original → <b>{name.rsplit('|',1)[-1]}</b>", "lightblue")

    def _load_tgt(self) -> None:
        name = self._read_mesh_sel()
        if name:
            self._tgt_name = name
            self._tgt_field.setText(name.rsplit("|", 1)[-1])
            self._tgt_field.setToolTip(name)
            _vmsg(f"Target → <b>{name.rsplit('|',1)[-1]}</b>", "lightblue")

    def _confirm_orig_field(self) -> None:
        txt = self._orig_field.text().strip()
        if not txt:
            return
        shape = _get_shape(txt)
        if not shape:
            _vmsg(f"⚠ '{txt}' not found or not a mesh.", "orange")
            self._orig_field.setStyleSheet(f"color:{C['bad']};")
            return
        self._orig_name = (cmds.ls(txt, long=True) or [txt])[0]
        self._orig_field.setStyleSheet("")
        _vmsg(f"Original → <b>{txt}</b>", "lightblue")

    def _confirm_tgt_field(self) -> None:
        txt = self._tgt_field.text().strip()
        if not txt:
            return
        shape = _get_shape(txt)
        if not shape:
            _vmsg(f"⚠ '{txt}' not found or not a mesh.", "orange")
            self._tgt_field.setStyleSheet(f"color:{C['bad']};")
            return
        self._tgt_name = (cmds.ls(txt, long=True) or [txt])[0]
        self._tgt_field.setStyleSheet("")
        _vmsg(f"Target → <b>{txt}</b>", "lightblue")

    # ------------------------------------------------------------------
    # Seed face load slots
    # ------------------------------------------------------------------

    def _read_seed_face(self) -> tuple[int | None, str | None]:
        """
        Read the currently selected face component.

        :returns: ``(face_index, mesh_transform_long)`` or ``(None, None)``.
        """
        sel = cmds.ls(selection=True, flatten=True, long=True) or []
        for item in sel:
            m = re.search(r"\.f\[(\d+)\]$", item)
            if m:
                mesh_long = item.split(".f[")[0]
                return int(m.group(1)), mesh_long
        return None, None

    def _load_seed_orig(self) -> None:
        """Load selected face as the Original seed."""
        fi, mesh = self._read_seed_face()
        if fi is None:
            _vmsg(
                "⚠ No face selected.  Right-click mesh → Face, "
                "select one face, then click ◀ Face.",
                "orange",
            )
            return
        # Auto-fill the mesh loader if it's empty
        if not self._orig_name:
            self._orig_name = mesh
            self._orig_field.setText(mesh.rsplit("|", 1)[-1])
            self._orig_field.setToolTip(mesh)
        self._seed_o = fi
        self._seed_o_field.setText(f"f[{fi}]")
        _vmsg(f"Orig seed → face <b>{fi}</b>  ({mesh.rsplit('|',1)[-1]})", "lightblue")

    def _load_seed_tgt(self) -> None:
        """Load selected face as the Target seed."""
        fi, mesh = self._read_seed_face()
        if fi is None:
            _vmsg(
                "⚠ No face selected.  Right-click mesh → Face, "
                "select one face, then click ◀ Face.",
                "orange",
            )
            return
        if not self._tgt_name:
            self._tgt_name = mesh
            self._tgt_field.setText(mesh.rsplit("|", 1)[-1])
            self._tgt_field.setToolTip(mesh)
        self._seed_t = fi
        self._seed_t_field.setText(f"f[{fi}]")
        _vmsg(f"Target seed → face <b>{fi}</b>  ({mesh.rsplit('|',1)[-1]})", "lightblue")

    # ------------------------------------------------------------------
    # Trace
    # ------------------------------------------------------------------

    def _run_trace(self) -> None:
        """Execute the synchronized BFS topology trace."""
        if not self._orig_name:
            self._confirm_orig_field()
        if not self._tgt_name:
            self._confirm_tgt_field()

        if not self._orig_name or not self._tgt_name:
            _vmsg("⚠ Load both Original and Target meshes first.", "orange")
            return
        if self._orig_name == self._tgt_name:
            _vmsg("⚠ Original and Target are the same mesh!", "orange")
            return
        if self._seed_o is None:
            _vmsg("⚠ Load a seed face for the Original (◀ Face, top green button).", "orange")
            return
        if self._seed_t is None:
            _vmsg("⚠ Load a seed face for the Target (◀ Face, bottom green button).", "orange")
            return

        orig_shape = _get_shape(self._orig_name)
        tgt_shape  = _get_shape(self._tgt_name)

        if not orig_shape:
            _vmsg(f"⚠ Original '{self._orig_name}' no longer exists.", "orange")
            return
        if not tgt_shape:
            _vmsg(f"⚠ Target '{self._tgt_name}' no longer exists.", "orange")
            return

        _vmsg("⏳ Building adjacency graphs…", "lightblue")
        QtWidgets.QApplication.processEvents()

        try:
            self._result = trace_topology(orig_shape, tgt_shape,
                                          self._seed_o, self._seed_t)
        except RuntimeError as e:
            _vmsg(f"⚠ {e}", "orange")
            return
        except Exception as e:
            _vmsg(f"⚠ Unexpected error: {e}", "red")
            import traceback; traceback.print_exc()
            return

        r = self._result
        delta = r["n_faces_t"] - r["n_faces_o"]

        self._r_faces_o.setText(str(r["n_faces_o"]))
        self._r_faces_t.setText(str(r["n_faces_t"]))
        self._r_delta.setText(f"+{delta}" if delta > 0 else str(delta))
        self._r_delta.setStyleSheet(
            f"font-weight:bold; color:{C['bad'] if delta != 0 else C['ok']};"
        )
        self._r_matched.setText(str(r["n_matched"]))

        n_do  = len(r["diverge_o"])
        n_dt  = len(r["diverge_t"])
        n_uo  = len(r["unmapped_o"])
        n_ut  = len(r["unmapped_t"])
        n_bo  = len(r["all_bad_o"])
        n_bt  = len(r["all_bad_t"])

        self._r_div_o.setText(str(n_do))
        self._r_div_t.setText(str(n_dt))
        self._r_div_o.setStyleSheet(
            f"font-weight:bold; color:{C['bad'] if n_do else C['ok']};"
        )
        self._r_div_t.setStyleSheet(
            f"font-weight:bold; color:{C['bad'] if n_dt else C['ok']};"
        )
        self._r_unmap_o.setText(str(n_uo))
        self._r_unmap_t.setText(str(n_ut))
        self._r_unmap_o.setStyleSheet(
            f"font-weight:bold; color:{C['warn'] if n_uo else C['ok']};"
        )
        self._r_unmap_t.setStyleSheet(
            f"font-weight:bold; color:{C['warn'] if n_ut else C['ok']};"
        )

        has_t = n_bt > 0
        has_o = n_bo > 0
        self._sel_tgt.setEnabled(has_t)
        self._pnt_tgt.setEnabled(has_t)
        self._clr_tgt.setEnabled(True)
        self._sel_orig.setEnabled(has_o)
        self._pnt_orig.setEnabled(has_o)
        self._clr_orig.setEnabled(True)

        self.adjustSize()

        if n_bo == 0 and n_bt == 0:
            _vmsg("✔ Topologies match perfectly from this seed!", "lime")
        else:
            _vmsg(
                f"Diff found — orig: <b>{n_bo}</b> bad faces  ·  "
                f"target: <b>{n_bt}</b> bad faces",
                "orange",
            )

        # Script Editor summary
        print(f"\n[TopoDiff BFS]  seed_o=f[{self._seed_o}]  seed_t=f[{self._seed_t}]")
        print(f"  Orig faces   : {r['n_faces_o']}  ({self._orig_name.rsplit('|',1)[-1]})")
        print(f"  Target faces : {r['n_faces_t']}  ({self._tgt_name.rsplit('|',1)[-1]})")
        print(f"  Δ faces      : {delta}")
        print(f"  Matched      : {r['n_matched']}")
        print(f"  Diverge orig : {n_do}  → {sorted(r['diverge_o'])[:20]}")
        print(f"  Diverge tgt  : {n_dt}  → {sorted(r['diverge_t'])[:20]}")
        print(f"  Unmapped orig: {n_uo}  → {sorted(r['unmapped_o'])[:20]}")
        print(f"  Unmapped tgt : {n_ut}  → {sorted(r['unmapped_t'])[:20]}")

    # ------------------------------------------------------------------
    # Post-trace actions
    # ------------------------------------------------------------------

    def _select_tgt(self) -> None:
        if not self._result:
            return
        faces = self._result["all_bad_t"]
        select_faces(_get_shape(self._tgt_name), faces)
        _vmsg(f"Selected <b>{len(faces)}</b> diff faces on TARGET", "orange")

    def _paint_tgt(self) -> None:
        if not self._result:
            return
        faces = self._result["all_bad_t"]
        paint_faces(_get_shape(self._tgt_name), faces, (1.0, 0.15, 0.15))
        _vmsg(f"Painted <b>{len(faces)}</b> diff faces red on TARGET", "orange")

    def _clear_tgt(self) -> None:
        if not self._result:
            return
        clear_paint(_get_shape(self._tgt_name))
        _vmsg("Paint cleared on TARGET", "lightblue")

    def _select_orig(self) -> None:
        if not self._result:
            return
        faces = self._result["all_bad_o"]
        select_faces(_get_shape(self._orig_name), faces)
        _vmsg(f"Selected <b>{len(faces)}</b> diff faces on ORIGINAL", "violet")

    def _paint_orig(self) -> None:
        if not self._result:
            return
        faces = self._result["all_bad_o"]
        paint_faces(_get_shape(self._orig_name), faces, (0.55, 0.2, 1.0))
        _vmsg(f"Painted <b>{len(faces)}</b> diff faces purple on ORIGINAL", "violet")

    def _clear_orig(self) -> None:
        if not self._result:
            return
        clear_paint(_get_shape(self._orig_name))
        _vmsg("Paint cleared on ORIGINAL", "lightblue")

    # ------------------------------------------------------------------
    # Help
    # ------------------------------------------------------------------

    def _show_help(self) -> None:
        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle("Topo Diff — Help")
        dlg.setFixedWidth(370)
        dlg.setStyleSheet(f"""
            QDialog {{ background:{C['bg']}; color:{C['txt']};
                       font-family:'Segoe UI',Arial,sans-serif; font-size:{FS}px; }}
            QLabel  {{ background:transparent; border:none; }}
            QPushButton {{
                background:{C['acc']}; color:white; border-radius:4px;
                padding:6px 14px; font-weight:bold; border:none;
            }}
            QPushButton:hover {{ background:{C['acc2']}; }}
        """)
        gp = self.mapToGlobal(self.rect().topRight())
        dlg.move(gp.x() + 8, gp.y())

        lay = QtWidgets.QVBoxLayout(dlg)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(10)

        txt = QtWidgets.QLabel(f"""
<b style="font-size:{FS+2}px;">⬡ Topology Diff — BFS Trace</b><br><br>

<b>What it does</b><br>
Finds where two meshes diverge in their edge/face connectivity.
Works for meshes with <i>completely different shapes</i> — no position
comparison is used at all.<br><br>

<b>How to use</b><br>
① Load your <b>original</b> mesh (◀ Mesh, top row).<br>
② Load your <b>target</b> mesh (◀ Mesh, bottom row).<br>
③ RMB → Face on the ORIGINAL, select 1 face you know is correct,
   click <b>◀ Face</b> (Orig seed row).<br>
④ Do the same on the TARGET — pick the <i>same region</i> face,
   click <b>◀ Face</b> (Tgt seed row).<br>
⑤ Click <b>▶ Trace Topology</b>.<br>
⑥ Use <b>Select Diff / Paint</b> on each mesh to see the problem area.<br><br>

<b>How the algorithm works</b><br>
It walks both mesh dual-graphs in lockstep (BFS). At every step it
compares the ordered edge-neighbors of both current faces. If the
neighbor structure differs — different polygon count, one side is a
boundary and the other isn't, or the maps conflict — those faces are
flagged as <b>divergent</b>. Faces never reached by the traversal
are <b>unmapped</b>. Both types are shown as bad.<br><br>

<b>Tip on seed face selection</b><br>
Pick a face far from the suspected discrepancy — anywhere on the
matching bulk of the mesh. The BFS will correctly navigate outward
and stop exactly at the broken boundary.<br><br>

<i>Created by ameneu and AI  ·  Feb 2026  ·  v.{VERSION}</i>
        """)
        txt.setWordWrap(True)
        txt.setStyleSheet(f"font-size:{FS-1}px;")
        lay.addWidget(txt)

        cb = QtWidgets.QPushButton("Close")
        cb.setFocusPolicy(QtCore.Qt.NoFocus)
        cb.clicked.connect(dlg.close)
        lay.addWidget(cb)

        dlg.adjustSize()
        dlg.exec_()

    # ------------------------------------------------------------------
    # Drag
    # ------------------------------------------------------------------

    def mousePressEvent(self, ev: QtGui.QMouseEvent) -> None:
        if ev.button() == QtCore.Qt.LeftButton:
            self._drag_pos = ev.globalPos() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, ev: QtGui.QMouseEvent) -> None:
        if self._drag_pos and ev.buttons() == QtCore.Qt.LeftButton:
            self.move(ev.globalPos() - self._drag_pos)

    def mouseReleaseEvent(self, _: QtGui.QMouseEvent) -> None:
        self._drag_pos = None


# ---------------------------------------------------------------------------
# Launcher
# ---------------------------------------------------------------------------

_INST: TopoDiffUI | None = None


def show_ui() -> TopoDiffUI:
    """
    Show the Topology Diff window, closing any existing instance first.

    :returns: The new window.
    :rtype: :class:`TopoDiffUI`
    """
    global _INST
    for w in QtWidgets.QApplication.allWidgets():
        if w.objectName() == WINDOW_OBJ:
            w.close()
            w.deleteLater()
    _INST = TopoDiffUI()
    _INST.show()
    _INST.raise_()
    _INST.activateWindow()
    return _INST


# ---------------------------------------------------------------------------
# Auto-execute
# ---------------------------------------------------------------------------
show_ui()

# ── Callable entry point ──────────────────────────────────────────────────
show = show_ui  # alias — call: import ab_topoDiff_v01; ab_topoDiff_v01.show()
