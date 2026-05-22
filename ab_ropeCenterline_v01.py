# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_ropeCenterline_v01.py  (was ab_RopeCenterline)
"""
Rope Core Curve Extractor (for Maya 2024+)
==========================================

Two practical ways to recover the *centerline* of a braided/rope object:

1) Average of 3 helices (best if you already have/can extract one curve per strand):
   - Select exactly three NURBS curves that run along the three tubes/spirals.
   - Run: average_three_curves_center()

2) Mesh + rough guide curve (works on closed belts/loops):
   - Select one polygon mesh of the rope (transform **or** shape) + one rough guide NURBS curve.
   - The script samples planes perpendicular to the guide’s tangent, ray-casts the mesh in each plane,
     computes the cross-section centroid, and rebuilds a smooth center curve.
   - Run: refine_center_from_guide()

Both create:  "RopeCore_center_CRV"

Usage:
- Just run the file; it dispatches based on your selection.

Internal note:
    Script created by ameneu and ChatGPT
    Date: 2025-10-13
    Version: n01_002
"""

from __future__ import annotations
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

import maya.cmds as cmds
import maya.api.OpenMaya as om


# ----------------------------- Tunables -------------------------------------

SLICES = 220          # number of cross-section samples along the guide
RAYS_PER_SLICE = 32   # number of rays shot across each slice
WIDTH_SCALE = 1.35    # slice width = estimated rope radius * this scale
SMOOTH_PASSES = 2     # light Chaikin smoothing passes
CURVE_DEGREE = 3
CLOSE_TOL = 1e-3


# ---------------------------- Utilities -------------------------------------

def _as_existing(node):
    """Return the long name if node exists, else None."""
    if not node:
        return None
    matches = cmds.ls(node, long=True) or []
    return matches[0] if matches else None


def _first_non_intermediate_mesh(shape_or_xform):
    """
    Return the **mesh shape** under a transform or the shape itself.
    Tries non-intermediate first; falls back to any mesh shape.
    """
    name = _as_existing(shape_or_xform)
    if not name:
        return None
    t = cmds.nodeType(name)
    if t == "mesh":
        return name
    if t == "transform":
        shapes = cmds.listRelatives(name, s=True, ni=True, type="mesh") or []
        if shapes:
            return _as_existing(shapes[0])
        # fallback: include intermediate if no non-intermediate found
        shapes = cmds.listRelatives(name, s=True, type="mesh") or []
        return _as_existing(shapes[0]) if shapes else None
    # If a shape handle or UFE path was passed, try resolving anyway
    if cmds.listRelatives(name, p=True):
        if cmds.nodeType(name) == "mesh":
            return name
    return None


def _first_curve_shape(shape_or_xform):
    """Return the nurbsCurve shape (from transform or shape)."""
    name = _as_existing(shape_or_xform)
    if not name:
        return None
    t = cmds.nodeType(name)
    if t == "nurbsCurve":
        return name
    if t == "transform":
        shapes = cmds.listRelatives(name, s=True, ni=True, type="nurbsCurve") or []
        if shapes:
            return _as_existing(shapes[0])
        shapes = cmds.listRelatives(name, s=True, type="nurbsCurve") or []
        return _as_existing(shapes[0]) if shapes else None
    return None


def _dagPath(obj):
    """Return MDagPath to the given node (transform or shape)."""
    sel = om.MSelectionList()
    sel.add(obj)
    dag = sel.getDagPath(0)
    # If it's a transform, push to shape
    if dag.node().hasFn(om.MFn.kTransform):
        # Prefer non-intermediate shape
        child_count = dag.childCount()
        chosen = None
        for i in range(child_count):
            c = dag.child(i)
            if c.hasFn(om.MFn.kMesh) or c.hasFn(om.MFn.kNurbsCurve):
                fn = om.MFnDependencyNode(c)
                if fn.hasAttribute("intermediateObject"):
                    if not fn.findPlug("intermediateObject", False).asBool():
                        chosen = c
                        break
                else:
                    chosen = c
                    break
        if chosen is None and child_count:
            chosen = dag.child(0)
        if chosen is not None:
            dag.push(chosen)
    return dag


def _curveFn(curve):
    return om.MFnNurbsCurve(_dagPath(curve))


def _meshFn(mesh):
    return om.MFnMesh(_dagPath(mesh))


def _length_samples_uniform(fn_curve, n):
    total = fn_curve.length()
    pts = []
    for i in range(n):
        ulen = (total * i) / float(max(1, n-1))
        param = fn_curve.findParamFromLength(ulen)
        pts.append(fn_curve.getPointAtParam(param, om.MSpace.kWorld))
    return pts


def _tangent_at_length(fn_curve, length_val):
    param = fn_curve.findParamFromLength(length_val)
    tan = fn_curve.tangent(param, om.MSpace.kWorld)
    return om.MVector(tan).normalize()


def _orthonormal_basis_from_tangent(t):
    t = om.MVector(t).normalize()
    ref = om.MVector(0, 1, 0)
    if abs(t * ref) > 0.95:
        ref = om.MVector(1, 0, 0)
    u = (t ^ ref).normalize()
    v = (u ^ t).normalize()
    return u, v, t


def _bbox_diag_world(mesh_fn):
    bb = mesh_fn.boundingBox
    return (bb.max - bb.min).length()


def _estimate_radius(mesh_fn):
    diag = _bbox_diag_world(mesh_fn)
    return max(1e-3, diag * 0.05)


def _ray_hits_midpoints(mesh_fn, origin, direction, span):
    m_orig = om.MFloatPoint(origin)
    m_dir  = om.MFloatVector(direction)
    accel = om.MMeshIsectAccelParams()
    pts, params, _, _, _, _ = mesh_fn.allIntersections(
        m_orig, m_dir, None, None, False,
        om.MSpace.kWorld, span, False, accel, True
    )
    if not params:
        return []
    params = sorted(list(params))
    mids = []
    for i in range(0, len(params)-1, 2):
        mid_t = 0.5 * (params[i] + params[i+1])
        mids.append(om.MPoint(origin + direction * mid_t))
    return mids


def _slice_centroid(mesh_fn, center, tangent, radius_est, rays):
    u, v, t = _orthonormal_basis_from_tangent(tangent)
    width = radius_est * WIDTH_SCALE
    span = width * 2.2
    all_mids = []
    for j in range(rays):
        frac = (j / float(max(1, rays-1))) * 2.0 - 1.0
        row_offset = v * (frac * width)
        start = om.MPoint(center + row_offset - u * width)
        mids = _ray_hits_midpoints(mesh_fn, start, u, span)
        all_mids.extend(mids)
    if not all_mids:
        return om.MPoint(center), False
    sx = sy = sz = 0.0
    for p in all_mids:
        sx += p.x; sy += p.y; sz += p.z
    cnt = float(len(all_mids))
    return om.MPoint(sx/cnt, sy/cnt, sz/cnt), True


def _chaikin(points):
    if len(points) < 3:
        return points[:]
    out = []
    for i in range(len(points)-1):
        p = points[i]; q = points[i+1]
        out.append(om.MPoint(0.75*p.x + 0.25*q.x,
                             0.75*p.y + 0.25*q.y,
                             0.75*p.z + 0.25*q.z))
        out.append(om.MPoint(0.25*p.x + 0.75*q.x,
                             0.25*p.y + 0.75*q.y,
                             0.25*p.z + 0.75*q.z))
    return out


def _build_curve(points, name="RopeCore_center_CRV"):
    if len(points) < 4:
        cmds.warning("Not enough points to build a cubic curve.")
        return None
    periodic = (points[0] - points[-1]).length() < CLOSE_TOL
    cvs = [(p.x, p.y, p.z) for p in points]
    if periodic:
        crv = cmds.curve(p=cvs, d=CURVE_DEGREE, per=True, name=name)
    else:
        crv = cmds.curve(p=cvs, d=CURVE_DEGREE, name=name)
    cmds.select(crv, r=True)
    return crv


# ---------------------- Mode A: Average of 3 curves --------------------------

def average_three_curves_center(curveA=None, curveB=None, curveC=None, samples=400):
    """
    Average three curves (arc-length synchronized) to get the rope core.

    :param str curveA: Name of first NURBS curve (optional; taken from selection).
    :param str curveB: Name of second NURBS curve.
    :param str curveC: Name of third NURBS curve.
    :param int samples: Number of uniform arc-length samples.
    :returns: New curve name or None.

    **How it works**
    - Reparameterizes all three curves by *length*.
    - Samples the same fraction along each, averages the three positions.
    - Smooths points and builds a cubic center curve.
    """
    if not (curveA and curveB and curveC):
        sel = cmds.ls(sl=True, long=True) or []
        if len(sel) != 3:
            cmds.warning("Select exactly three curves, or pass them by name.")
            return None
        curveA, curveB, curveC = sel

    # Resolve to curve shapes
    shapes = [_first_curve_shape(c) for c in (curveA, curveB, curveC)]
    if any(s is None for s in shapes):
        cmds.error("Could not resolve all three selected items to curve shapes.")
        return None

    fns = [_curveFn(s) for s in shapes]
    lengths = [fn.length() for fn in fns]
    base_len = min(lengths)

    pts = []
    for i in range(samples):
        L = (base_len * i) / float(max(1, samples-1))
        acc = om.MPoint()
        for fn in fns:
            param = fn.findParamFromLength(min(L, fn.length()))
            acc += fn.getPointAtParam(param, om.MSpace.kWorld)
        pts.append(acc * (1.0/3.0))

    for _ in range(SMOOTH_PASSES):
        pts = _chaikin(pts)

    crv = _build_curve(pts, "RopeCore_center_CRV")
    cmds.inViewMessage(amg="<hl>Center curve</hl>: averaged from 3 strands.", pos="midCenter", fade=True)
    return crv


# ------------------ Mode B: Refine from mesh + guide curve -------------------

def refine_center_from_guide(mesh=None, guide_curve=None, slices=SLICES, rays=RAYS_PER_SLICE):
    """
    Refine a rough guide curve into the *true* geometric centerline of a rope mesh.

    :param str mesh: Polygon mesh (transform or shape).
    :param str guide_curve: NURBS curve (transform or shape).
    :returns: New curve name or None.
    """
    if not (mesh and guide_curve):
        sel = cmds.ls(sl=True, long=True) or []
        if len(sel) != 2:
            cmds.warning("Select one rope mesh (transform or shape) AND one guide curve.")
            return None
        # resolve
        meshA  = _first_non_intermediate_mesh(sel[0])
        curveA = _first_curve_shape(sel[0])
        meshB  = _first_non_intermediate_mesh(sel[1])
        curveB = _first_curve_shape(sel[1])
        mesh = meshA or meshB
        guide_curve = curveA or curveB

    mesh = _first_non_intermediate_mesh(mesh)
    guide_curve = _first_curve_shape(guide_curve)
    if not mesh or not guide_curve:
        cmds.error("Could not resolve selection to [mesh + curve]. Please select a polygon rope and a guide NURBS curve.")
        return None

    fn_mesh = _meshFn(mesh)
    fn_curve = _curveFn(guide_curve)

    total_len = fn_curve.length()
    radius_est = _estimate_radius(fn_mesh)

    centers = []
    valid_count = 0
    for i in range(slices):
        L = (total_len * i) / float(max(1, slices-1))
        param = fn_curve.findParamFromLength(L)
        cpt = fn_curve.getPointAtParam(param, om.MSpace.kWorld)
        tan = _tangent_at_length(fn_curve, L)
        cen, ok = _slice_centroid(fn_mesh, cpt, tan, radius_est, rays=rays)
        centers.append(cen)
        if ok:
            valid_count += 1

    pts = centers
    for _ in range(SMOOTH_PASSES):
        pts = _chaikin(pts)

    crv = _build_curve(pts, "RopeCore_center_CRV")
    cmds.inViewMessage(amg=f"<hl>Center curve</hl>: {valid_count}/{slices} valid slices.", pos="midCenter", fade=True)
    return crv


# ------------------------------- Dispatcher ----------------------------------

def rope_core_from_selection():
    """
    Inspect selection and run the appropriate mode.

    - 3 curves selected  → Average mode.
    - 1 mesh + 1 curve   → Refine-from-guide mode.
    """
    sel = cmds.ls(sl=True, long=True) or []
    if not sel:
        cmds.warning("Select three curves, or one mesh + one guide curve.")
        return None

    curves = []
    meshes = []
    for s in sel:
        if _first_curve_shape(s):
            curves.append(s)
        if _first_non_intermediate_mesh(s):
            meshes.append(s)

    if len(curves) == 3 and len(meshes) == 0:
        return average_three_curves_center(curves[0], curves[1], curves[2])
    elif len(curves) >= 1 and len(meshes) >= 1:
        # pick first resolvable pair
        return refine_center_from_guide(meshes[0], curves[0])
    else:
        cmds.warning("Usage:\n  - Select exactly 3 curves (one per strand), OR\n  - Select 1 rope mesh (transform or shape) + 1 guide curve.")
        return None


# ------------------------------ Auto-execute ---------------------------------

if __name__ == "__main__":
    rope_core_from_selection()


# ── Callable entry point ──────────────────────────────────────────────────
def show():
    """Launch this tool (called by the ab_launcher or shelf button)."""
    try:
        show_ui()
    except NameError:
        import importlib, sys
        mod = sys.modules[__name__]
        for name in dir(mod):
            if name.startswith("show"):
                getattr(mod, name)()
                return
