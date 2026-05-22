# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_ropeSimple_v01.py  (was ab_RopeSimpleUI)
"""
Rope Centerline — Simple UI (Maya 2024+)
========================================

:What it does:
  1) Select **1–3 objects or curves** (mixed allowed).
     - Meshes: auto-extract a *true centerline per mesh* by detecting end
       border loops (even if >2 due to seams) and marching A→B with
       cross-section centroids.
     - Curves: used directly as strand spines.
     - With 2–3 spines, output is their **arc-length–synchronized average**.

  2) **Create center line** → builds the center curve.
  3) **Auto smooth + Rebuild** → Laplacian smooth + minimal-points rebuild
     with an RMS error target tied to the strand radius.
  4) **Rebuild** (manual) → tolerance + degree.

:Notes:
  - Stores an estimated ``ropeRadius`` on created center curves (for smart defaults).
  - Robust selection (transforms or shapes). Ignores history nodes.
  - Closed meshes are reported and skipped (no open ends).

Internal note:
    Script created by ameneu and ChatGPT
    Date: 2025-10-14
    Version: n03_003
"""
from __future__ import annotations
import math
from functools import partial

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
from maya import OpenMayaUI as omui

# PySide2


# ----------------------------- Tunables -------------------------------------

SLICES_DEFAULT       = 240       # per-mesh centerline samples along length
RAYS_PER_SLICE       = 32        # rays per cross-section
WIDTH_SCALE          = 1.35      # cross-section sampling width factor
PRE_SMOOTH_PASSES    = 2         # Chaikin passes pre-curve-build
CURVE_DEGREE         = 3
CLOSE_TOL            = 1e-3

# Auto-rebuild (analyze & choose)
DENSE_SAMPLES_ERROR  = 800
RDP_SCAN_TOLS        = (0.01, 0.015, 0.02, 0.03, 0.04, 0.05, 0.07, 0.10, 0.15, 0.2, 0.3, 0.5)
RMS_ERR_FRAC_RADIUS  = 0.03

# Manual rebuild
RDP_SAMPLES_FIT      = 1200
RDP_TOL_FRACTION     = 0.05      # default tol = 5% of ropeRadius

# CV smoothing
SMOOTH_ITERS_DEFAULT = 8
SMOOTH_LAMBDA        = 0.45


# ---------------------------- Utility helpers --------------------------------

def _inview(msg, color=0x2d8cff):
    """Tiny disappearing viewport message."""
    try:
        cmds.inViewMessage(amg=msg, pos="topCenter", fade=True, backColor=color, fadeStayTime=1200)
    except Exception:
        pass


def _as_existing(node):
    if not node:
        return None
    m = cmds.ls(node, long=True) or []
    return m[0] if m else None


def _first_non_intermediate_mesh(shape_or_xform):
    """Return a mesh *shape* from a transform/shape; ignore intermediates."""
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
        shapes = cmds.listRelatives(name, s=True, type="mesh") or []
        return _as_existing(shapes[0]) if shapes else None
    return None


def _first_curve_shape(shape_or_xform):
    """Return a nurbsCurve shape from a transform/shape."""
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


def _mesh_parent_transform(mesh_shape):
    p = cmds.listRelatives(mesh_shape, p=True, path=True) or []
    return p[0] if p else None


def _dagPath(obj):
    sel = om.MSelectionList(); sel.add(obj)
    dag = sel.getDagPath(0)
    if dag.node().hasFn(om.MFn.kTransform):
        child_count = dag.childCount()
        chosen = None
        for i in range(child_count):
            c = dag.child(i)
            if c.hasFn(om.MFn.kMesh) or c.hasFn(om.MFn.kNurbsCurve):
                fn = om.MFnDependencyNode(c)
                if fn.hasAttribute("intermediateObject"):
                    if not fn.findPlug("intermediateObject", False).asBool():
                        chosen = c; break
                else:
                    chosen = c; break
        if chosen is None and child_count:
            chosen = dag.child(0)
        if chosen is not None:
            dag.push(chosen)
    return dag


def _curveFn(curve):
    return om.MFnNurbsCurve(_dagPath(curve))


def _meshFn(mesh):
    return om.MFnMesh(_dagPath(mesh))


def _bbox_diag_world_mesh(mesh_fn):
    bb = mesh_fn.boundingBox
    return (bb.max - bb.min).length()


def _estimate_radius_from_mesh(mesh_fn):
    diag = _bbox_diag_world_mesh(mesh_fn)
    return max(1e-3, diag * 0.05)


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


# ---------------------- Intersection helpers --------------------------------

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


def _slice_centroid(mesh_fn, center, tangent, radius_est, rays=RAYS_PER_SLICE, width_scale=WIDTH_SCALE):
    u, v, t = _orthonormal_basis_from_tangent(tangent)
    width = radius_est * width_scale
    span  = width * 2.2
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


# ----------------------- Curve builders & ops --------------------------------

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


def _sample_curve_world(fn_curve, n):
    total = fn_curve.length()
    pts = []
    for i in range(n):
        L = (total * i) / float(max(1, n-1))
        param = fn_curve.findParamFromLength(L)
        pts.append(fn_curve.getPointAtParam(param, om.MSpace.kWorld))
    return pts


def _average_curves_center(curve_shapes):
    """Average N (1..3) curves by arc-length; returns new curve."""
    fns = [_curveFn(s) for s in curve_shapes]
    if len(fns) == 1:
        pts = _sample_curve_world(fns[0], 400)
    else:
        base_len = min(fn.length() for fn in fns)
        pts = []
        for i in range(400):
            L = (base_len * i) / float(399)
            acc = om.MPoint()
            for fn in fns:
                param = fn.findParamFromLength(min(L, fn.length()))
                acc += fn.getPointAtParam(param, om.MSpace.kWorld)
            pts.append(acc * (1.0/len(fns)))
    for _ in range(PRE_SMOOTH_PASSES):
        pts = _chaikin(pts)
    return _build_curve(pts, "RopeCore_center_CRV")


# -------------------- Border loops (robust) ----------------------------------

def _border_loops(mesh_shape):
    """
    Return list of border edge loops (each loop is a list of edge components).

    Robust improvements:
      • Work from the *transform*'s edge components (more reliable).
      • Gather *all* border edges, then carve them into disjoint loops by
        expanding with polySelectSp(loop) and intersecting with the border set.
      • Accept meshes with >2 loops (seams/holes) — we'll choose the two ends.
    """
    loops = []
    try:
        xform = _mesh_parent_transform(mesh_shape) or mesh_shape
        # all edges on this object → border subset
        all_edges = f"{xform}.e[*]"
        borders = cmds.polyListComponentConversion(all_edges, te=True, tb=True)
        border_edges = set(cmds.ls(borders, fl=True) or [])
        if not border_edges:
            return []

        visited = set()
        for e in list(border_edges):
            if e in visited:
                continue
            try:
                cmds.select(e, r=True)
                ring = cmds.polySelectSp(q=True, loop=True) or []
                # Keep only the portion that truly is on the border
                ring = [x for x in ring if x in border_edges]
                if len(ring) >= 6:
                    loops.append(ring)
                    visited.update(ring)
            except Exception:
                continue
    finally:
        cmds.select(cl=True)
    return loops


def _loop_center_and_radius(loop_edges):
    """Centroid and average radius (approx) of an edge loop."""
    verts = cmds.polyListComponentConversion(loop_edges, tv=True)
    verts = list(dict.fromkeys(cmds.ls(verts, fl=True) or []))
    pts = [cmds.pointPosition(v, w=True) for v in verts]
    cx = sum(p[0] for p in pts)/len(pts)
    cy = sum(p[1] for p in pts)/len(pts)
    cz = sum(p[2] for p in pts)/len(pts)
    center = om.MPoint(cx, cy, cz)
    r = sum(om.MVector(p[0]-cx, p[1]-cy, p[2]-cz).length() for p in pts)/len(pts)
    return center, max(r, 1e-4)


def _pick_end_loops(loop_list):
    """
    Given >=2 loops, pick the two with the largest centroid distance (end caps).
    Returns (idxA, idxB).
    """
    if len(loop_list) < 2:
        return None
    centers = []
    for lp in loop_list:
        c, _ = _loop_center_and_radius(lp)
        centers.append(c)
    best = (0, 1)
    best_d = -1.0
    for i in range(len(centers)):
        for j in range(i+1, len(centers)):
            d = (centers[i] - centers[j]).length()
            if d > best_d:
                best_d = d; best = (i, j)
    return best


# -------------------- Mesh → centerline (open tube only) ---------------------

def _single_center_from_open_tube(mesh_shape,
                                  slices=SLICES_DEFAULT,
                                  rays=RAYS_PER_SLICE,
                                  width_scale=WIDTH_SCALE):
    """
    Centerline from one **open** tube mesh:

      1) Find border loops (can be >2 due to seams).
      2) Pick two farthest loops → endA, endB.
      3) March A→B; at each step, ray-cast cross-section → centroid → point.
    """
    loops = _border_loops(mesh_shape)
    if len(loops) < 2:
        _inview(f"<hl>{mesh_shape}</hl>: no open ends detected → skipped.", color=0xcc5544)
        return None, None

    pair = _pick_end_loops(loops)
    if not pair:
        _inview(f"<hl>{mesh_shape}</hl>: could not determine two ends → skipped.", color=0xcc5544)
        return None, None

    endA, radA = _loop_center_and_radius(loops[pair[0]])
    endB, radB = _loop_center_and_radius(loops[pair[1]])
    dirAB = om.MVector(endB - endA)
    if dirAB.length() < 1e-10:
        _inview(f"<hl>{mesh_shape}</hl>: invalid end loop positions → skipped.", color=0xcc5544)
        return None, None
    dirAB.normalize()

    fn_mesh = _meshFn(mesh_shape)
    radius_est = max(radA, radB)
    step_len = (endB - endA).length() / max(2, (slices-1))

    centers = []
    center = om.MPoint(endA + dirAB * min(step_len*0.5, radius_est*0.8))
    tangent = dirAB
    misses = 0

    for i in range(slices):
        cen, ok = _slice_centroid(fn_mesh, center, tangent, radius_est, rays=rays, width_scale=width_scale)
        if ok:
            centers.append(cen); misses = 0
        else:
            misses += 1
            if misses > 6:
                break
        # advance
        if centers:
            if len(centers) >= 2:
                tvec = om.MVector(centers[-1] - centers[-2])
                if tvec.length() > 1e-9:
                    tangent = tvec.normalize() or tangent
            center = centers[-1] + tangent * step_len
            if (centers[-1] - endB).length() < step_len*0.6:
                break
        else:
            center = center + tangent * step_len

    if len(centers) < 4:
        _inview(f"<hl>{mesh_shape}</hl>: not enough valid slices → skipped.", color=0xcc5544)
        return None, None

    for _ in range(PRE_SMOOTH_PASSES):
        centers = _chaikin(centers)

    crv = _build_curve(centers, name=f"{mesh_shape}_center_CRV")
    if crv:
        try:
            if not cmds.attributeQuery("ropeRadius", n=crv, ex=True):
                cmds.addAttr(crv, ln="ropeRadius", at="double", dv=radius_est)
            cmds.setAttr(crv + ".ropeRadius", radius_est)
        except Exception:
            pass
        _inview(f"<hl>Center</hl> from mesh: {len(centers)} samples.")
    return crv, radius_est


# ------------------------ Rebuild & Smoothing --------------------------------

def _point_line_distance(p, a, b):
    pa = om.MVector(p[0]-a[0], p[1]-a[1], p[2]-a[2])
    ba = om.MVector(b[0]-a[0], b[1]-a[1], b[2]-a[2])
    if ba.length() < 1e-12:
        return pa.length()
    t = max(0.0, min(1.0, (pa*ba)/(ba*ba)))
    proj = om.MVector(a[0],a[1],a[2]) + ba*t
    return (om.MVector(p[0],p[1],p[2]) - proj).length()


def _rdp(points, epsilon):
    if len(points) < 3:
        return points[:]
    a, b = points[0], points[-1]
    max_d, idx = 0.0, -1
    for i in range(1, len(points)-1):
        d = _point_line_distance(points[i], a, b)
        if d > max_d:
            max_d, idx = d, i
    if max_d > epsilon:
        left  = _rdp(points[:idx+1], epsilon)
        right = _rdp(points[idx:], epsilon)
        return left[:-1] + right
    else:
        return [a, b]


def _sample_curve_xyz(curve_shape, n):
    fn = _curveFn(curve_shape)
    pts = _sample_curve_world(fn, n)
    return [(p.x, p.y, p.z) for p in pts], fn.length()


def _bbox_diag_curve(curve_shape):
    bb = cmds.exactWorldBoundingBox(curve_shape)
    return math.sqrt((bb[3]-bb[0])**2 + (bb[4]-bb[1])**2 + (bb[5]-bb[2])**2)


def _build_curve_from_xyz(points, periodic=False, degree=3, name="curveRebuilt_CRV"):
    if periodic:
        return cmds.curve(p=points, d=degree, per=True, name=name)
    return cmds.curve(p=points, d=degree, name=name)


def rebuild_min_points(curve=None, tolerance=None, degree=3):
    """Minimal-points rebuild with a given world-space tolerance."""
    if not curve:
        sel = cmds.ls(sl=True, long=True) or []
        if not sel:
            cmds.warning("Select a curve to rebuild.")
            return None
        curve = sel[0]
    shape = _first_curve_shape(curve)
    if not shape:
        cmds.warning("Target is not a curve.")
        return None

    if tolerance is None:
        if cmds.attributeQuery("ropeRadius", n=curve, ex=True):
            r = cmds.getAttr(curve + ".ropeRadius")
            tolerance = max(1e-5, r * RDP_TOL_FRACTION)
        else:
            tolerance = max(1e-4, _bbox_diag_curve(shape) * 0.01)

    pts, _ = _sample_curve_xyz(shape, RDP_SAMPLES_FIT)
    closed = (om.MVector(*pts[0]) - om.MVector(*pts[-1])).length() < CLOSE_TOL
    simp = _rdp(pts[:-1] if closed else pts, float(tolerance))
    if closed:
        simp.append(simp[0])

    if len(simp) < 4:
        cmds.warning("Tolerance too high; not enough points to make a cubic.")
        return None

    out = _build_curve_from_xyz(simp, periodic=closed, degree=int(degree),
                                name=curve.replace('|','_') + "_rebuilt_CRV")

    try:
        if cmds.attributeQuery("ropeRadius", n=curve, ex=True):
            val = cmds.getAttr(curve + ".ropeRadius")
            if not cmds.attributeQuery("ropeRadius", n=out, ex=True):
                cmds.addAttr(out, ln="ropeRadius", at="double", dv=val)
            cmds.setAttr(out + ".ropeRadius", val)
    except Exception:
        pass

    cmds.select(out, r=True)
    _inview(f"<hl>Rebuilt</hl> with {len(simp)} points (tol {tolerance:g}).")
    return out


def smooth_curve_cvs(curve=None, iters=SMOOTH_ITERS_DEFAULT, lam=SMOOTH_LAMBDA, preserve_ends=True):
    """Laplacian smoothing on curve CVs (world space)."""
    if not curve:
        sel = cmds.ls(sl=True, long=True) or []
        if not sel:
            cmds.warning("Select a curve to smooth.")
            return None
        curve = sel[0]

    shape = _first_curve_shape(curve)
    if not shape:
        cmds.warning("Target is not a NURBS curve.")
        return None

    n = cmds.getAttr(shape + ".cp", s=True)
    is_periodic = cmds.getAttr(shape + ".form") == 2

    cvs = [cmds.pointPosition(f"{shape}.cv[{i}]", w=True) for i in range(n)]
    iters = max(1, int(iters))
    lam = max(0.0, min(1.0, float(lam)))

    for _ in range(iters):
        new = cvs[:]
        for i in range(n):
            if not is_periodic and preserve_ends and (i == 0 or i == n-1):
                continue
            im1 = (i-1) % n
            ip1 = (i+1) % n
            avg = ((cvs[im1][0]+cvs[ip1][0])*0.5,
                   (cvs[im1][1]+cvs[ip1][1])*0.5,
                   (cvs[im1][2]+cvs[ip1][2])*0.5)
            new[i] = ((1.0-lam)*cvs[i][0] + lam*avg[0],
                      (1.0-lam)*cvs[i][1] + lam*avg[1],
                      (1.0-lam)*cvs[i][2] + lam*avg[2])
        cvs = new

    for i, p in enumerate(cvs):
        cmds.xform(f"{shape}.cv[{i}]", ws=True, t=p)

    _inview(f"<hl>Smoothed</hl> {iters} iters, λ={lam:.2f}.")
    return curve


def _curve_rms_error(original_shape, test_curve_shape, samples=DENSE_SAMPLES_ERROR):
    """RMS distance between two curves sampled uniformly by arc length."""
    fnA = _curveFn(original_shape)
    fnB = _curveFn(test_curve_shape)
    L = min(fnA.length(), fnB.length())
    se = 0.0
    for i in range(samples):
        s = (L * i) / float(max(1, samples-1))
        a = fnA.getPointAtParam(fnA.findParamFromLength(s), om.MSpace.kWorld)
        b = fnB.getPointAtParam(fnB.findParamFromLength(s), om.MSpace.kWorld)
        d = (om.MVector(a.x-b.x, a.y-b.y, a.z-b.z)).length()
        se += d*d
    return math.sqrt(se / float(samples))


def auto_rebuild(curve=None, degree=3):
    """Analyze curve complexity and choose the simplest rebuild that stays within target RMS error."""
    if not curve:
        sel = cmds.ls(sl=True, long=True) or []
        if not sel:
            cmds.warning("Select a center curve first.")
            return None
        curve = sel[0]
    shape = _first_curve_shape(curve)
    if not shape:
        cmds.warning("Target is not a curve.")
        return None

    if cmds.attributeQuery("ropeRadius", n=curve, ex=True):
        radius = float(cmds.getAttr(curve + ".ropeRadius"))
    else:
        radius = max(1e-3, _bbox_diag_curve(shape) * 0.05)
    err_thresh = max(1e-5, RMS_ERR_FRAC_RADIUS * radius)

    best = None
    orig_shape = shape
    for tol in RDP_SCAN_TOLS:
        cand = rebuild_min_points(curve, tolerance=radius*tol, degree=degree)
        if not cand:
            continue
        cand_shape = _first_curve_shape(cand)
        rms = _curve_rms_error(orig_shape, cand_shape)
        cv_count = cmds.getAttr(cand_shape + ".cp", s=True)
        if rms <= err_thresh:
            if not best or cv_count < best["cv"]:
                best = {"curve": cand, "cv": cv_count, "rms": rms, "tol": tol}
            else:
                try: cmds.delete(cand)
                except Exception: pass
        else:
            try: cmds.delete(cand)
            except Exception: pass

    if best:
        cmds.select(best["curve"], r=True)
        _inview(f"<hl>Auto Rebuild</hl>: {best['cv']} CVs, RMS≈{best['rms']:.4g} (tol {best['tol']:.3g}·radius).")
        return best["curve"]

    _inview("Auto Rebuild could not meet error target; keeping original.", color=0x666666)
    return curve


# ------------------------------ Core pipeline --------------------------------

def create_centerline_from_selection():
    """
    Select 1–3 items (meshes and/or curves). Produces 'RopeCore_center_CRV'.
    Now scans *all* selected items and picks up to three usable spines.
    """
    sel = cmds.ls(sl=True, long=True) or []
    if not sel:
        cmds.warning("Select 1–3 meshes and/or curves.")
        return None

    meshes, curves = [], []
    for s in sel:  # scan all; we'll cap to 3 later
        m = _first_non_intermediate_mesh(s)
        c = _first_curve_shape(s)
        if m and m not in meshes:
            meshes.append(m)
        if c and c not in curves:
            curves.append(c)

    strand_curves, radius_samples = [], []

    # meshes → per-mesh centers (open tubes only)
    for m in meshes:
        c, r = _single_center_from_open_tube(m)
        if c: strand_curves.append(_first_curve_shape(c))
        if r: radius_samples.append(r)
        if len(strand_curves) >= 3:
            break

    # add directly selected curves (as spines), up to 3 total
    for c in curves:
        if len(strand_curves) >= 3: break
        strand_curves.append(c)

    if not strand_curves:
        cmds.warning("Could not get any usable spine curves (need open tubes or curves).")
        return None

    out = _average_curves_center(strand_curves[:3])
    if out and radius_samples:
        try:
            if not cmds.attributeQuery("ropeRadius", n=out, ex=True):
                cmds.addAttr(out, ln="ropeRadius", at="double", dv=sum(radius_samples)/len(radius_samples))
            cmds.setAttr(out + ".ropeRadius", sum(radius_samples)/len(radius_samples))
        except Exception:
            pass
    if out:
        _inview("<hl>Center line</hl> created.", color=0x2aa84a)
    return out


def auto_smooth_and_rebuild_current():
    """Smooth selected center curve and auto-rebuild to minimal points."""
    sel = cmds.ls(sl=True, long=True) or []
    if not sel and cmds.objExists("RopeCore_center_CRV"):
        sel = ["RopeCore_center_CRV"]
    if not sel:
        cmds.warning("Select the center curve first.")
        return None
    target = sel[0]
    smooth_curve_cvs(target, iters=SMOOTH_ITERS_DEFAULT, lam=SMOOTH_LAMBDA, preserve_ends=True)
    out = auto_rebuild(target, degree=3)
    return out


# ----------------------------------- UI --------------------------------------

class RopeCenterSimpleUI(_AbClickAway, QtWidgets.QDialog):
    """
    Minimal UI:
      1) Create center line (auto-detect 1–3 meshes/curves)
      2) Auto smooth + Rebuild
      3) Rebuild (manual) + settings
    """
    OBJECT_NAME = "RopeCenterSimple_UI"

    def __init__(self, parent=None):
        parent = parent or self._maya_main_window()
        old = self._find_existing(parent)
        if old:
            old.close(); old.deleteLater()

        super().__init__(parent)
        self.setObjectName(self.OBJECT_NAME)
        self.setWindowTitle("Rope Centerline — Simple")
        self.setMinimumWidth(360)
        self.setAttribute(QtCore.Qt.WA_DeleteOnClose)
        self._build()
        self._wire()

    @staticmethod
    def _maya_main_window():
        ptr = omui.MQtUtil.mainWindow()
        return wrapInstance(int(ptr), QtWidgets.QWidget)

    def _find_existing(self, parent):
        for w in parent.findChildren(QtWidgets.QDialog):
            if w.objectName() == self.OBJECT_NAME:
                return w
        return None

    def _build(self):
        v = QtWidgets.QVBoxLayout(self)
        v.addWidget(QtWidgets.QLabel("1) Select 1–3 objects or spines (meshes and/or curves)."))

        self.btnCreate = QtWidgets.QPushButton("Create center line")
        self.btnAuto   = QtWidgets.QPushButton("Auto smooth + Rebuild")
        v.addWidget(self.btnCreate); v.addWidget(self.btnAuto)

        # Manual Rebuild group
        grp = QtWidgets.QGroupBox("Rebuild")
        g = QtWidgets.QGridLayout(grp)
        self.tolDSB = QtWidgets.QDoubleSpinBox(); self.tolDSB.setDecimals(4); self.tolDSB.setRange(1e-6, 1e6); self.tolDSB.setValue(0.1)
        self.degSB  = QtWidgets.QSpinBox(); self.degSB.setRange(1, 5); self.degSB.setValue(3)
        self.btnRebuild = QtWidgets.QPushButton("Rebuild")
        g.addWidget(QtWidgets.QLabel("Max Deviation (world)"), 0, 0); g.addWidget(self.tolDSB, 0, 1)
        g.addWidget(QtWidgets.QLabel("Degree"), 1, 0); g.addWidget(self.degSB, 1, 1)
        g.addWidget(self.btnRebuild, 2, 0, 1, 2)
        v.addWidget(grp)

        # Help (collapsible)
        self.helpBox = QtWidgets.QGroupBox("Help")
        self.helpBox.setCheckable(True); self.helpBox.setChecked(False)
        hv = QtWidgets.QVBoxLayout(self.helpBox)
        tb = QtWidgets.QTextBrowser(); tb.setOpenExternalLinks(True)
        tb.setHtml(
            "<b>What the script does</b><br>"
            "• Detects 1–3 selected meshes/curves and creates a center line.<br>"
            "• Meshes (open tubes): finds all end border loops (even with seams), picks the two farthest, and marches using centroid slices.<br>"
            "• Multiple spines are length-averaged to the final core.<br>"
            "• Auto smooth + Rebuild reduces points while preserving shape (RMS target).<br><br>"
            "<b>Created by</b> ameneu and ChatGPT — October 2025 — version n03_003."
        )
        hv.addWidget(tb)
        self.helpBox.toggled.connect(lambda on: self.helpBox.setMaximumHeight(9999 if on else 22))
        v.addWidget(self.helpBox)
        v.addStretch()

        for b in (self.btnCreate, self.btnAuto, self.btnRebuild):
            b.setMinimumHeight(30)

    def _wire(self):
        self.btnCreate.clicked.connect(self._act_create)
        self.btnAuto.clicked.connect(self._act_auto)
        self.btnRebuild.clicked.connect(self._act_rebuild)

    # Actions
    def _act_create(self):
        out = create_centerline_from_selection()
        if out:
            try:
                if cmds.attributeQuery("ropeRadius", n=out, ex=True):
                    r = cmds.getAttr(out + ".ropeRadius")
                    self.tolDSB.setValue(max(1e-5, r * RDP_TOL_FRACTION))
            except Exception:
                pass

    def _act_auto(self):
        out = auto_smooth_and_rebuild_current()
        if out:
            cmds.select(out, r=True)

    def _act_rebuild(self):
        sel = cmds.ls(sl=True, long=True) or []
        if not sel:
            _inview("Select a curve to rebuild.", color=0x666666); return
        out = rebuild_min_points(sel[0], tolerance=self.tolDSB.value(), degree=self.degSB.value())
        if out:
            cmds.select(out, r=True)


# ------------------------------ Auto-execute ---------------------------------

def _launch():
    """Create and show the simple UI."""
    dlg = RopeCenterSimpleUI()
    dlg.show()
    return dlg

if __name__ == "__main__":
    _launch()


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
