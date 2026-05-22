# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_ropeEdgeRing_v01.py  (was ab_RopeEdgeRing)
"""
Rope Centerline — Edge Ring Method (Maya 2024+)
================================================

Combines edge ring extraction with curve averaging for perfect centerlines.

Workflow:
1. Select 1-3 tube meshes (or curves)
2. Extracts centerline from each mesh using edge rings (excludes border edges)
3. Averages all centerlines using arc-length synchronization
4. Creates final smooth center curve
5. Auto-rebuild reduces points intelligently (keeps detail where needed)

Internal note:
    Script created by ameneu and Claude Sonnet 4.5
    Date: 2025-10-14
    Version: n04_003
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
import maya.mel as mel
import maya.api.OpenMaya as om
from maya import OpenMayaUI as omui

# PySide2


# ----------------------------- Tunables -------------------------------------

PRE_SMOOTH_PASSES    = 2
CURVE_DEGREE         = 3
CLOSE_TOL            = 1e-3

SMOOTH_ITERS_DEFAULT = 2  # Reduced so you can click multiple times
SMOOTH_LAMBDA        = 0.45

# Rebuild settings
RDP_SAMPLES_FIT      = 1200
TARGET_REDUCTION     = 0.5  # Aim for ~50% of original points


# ---------------------------- Utility helpers --------------------------------

def _inview(msg, color=0x2d8cff):
    """Viewport message."""
    try:
        cmds.inViewMessage(amg=msg, pos="topCenter", fade=True, backColor=color, fadeStayTime=1500)
    except Exception:
        pass


def _as_existing(node):
    if not node:
        return None
    m = cmds.ls(node, long=True) or []
    return m[0] if m else None


def _first_non_intermediate_mesh(shape_or_xform):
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


def _get_short_name(long_name):
    if not long_name:
        return "unknown"
    parts = long_name.split("|")
    short = parts[-1]
    if ":" in short:
        short = short.split(":")[-1]
    short = short.replace("Shape", "").replace("|", "_").replace(":", "_")
    return short or "curve"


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


def _bbox_diag_curve(curve_shape):
    bb = cmds.exactWorldBoundingBox(curve_shape)
    return math.sqrt((bb[3]-bb[0])**2 + (bb[4]-bb[1])**2 + (bb[5]-bb[2])**2)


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
    """Average N (1..3) curves by arc-length."""
    if not curve_shapes:
        return None
    
    curve_shapes = [c for c in curve_shapes if c is not None]
    if not curve_shapes:
        return None
    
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


# -------------------- Edge Ring Centerline Extraction ------------------------

def extract_centerline_from_mesh(obj):
    """
    Extract centerline from a mesh using edge rings (excludes border edges).
    
    Args:
        obj (str): Transform or mesh shape name
        
    Returns:
        tuple: (curve_name, success_bool)
    """
    # Disable undo during extraction
    undo_state = cmds.undoInfo(q=True, state=True)
    original_selection = cmds.ls(sl=True, long=True) or []
    
    try:
        cmds.undoInfo(stateWithoutFlush=False)
        
        # Get transform
        if cmds.nodeType(obj) == "mesh":
            transforms = cmds.listRelatives(obj, parent=True, type='transform')
            if transforms:
                obj = transforms[0]
        
        # Get shape node
        shapes = cmds.listRelatives(obj, shapes=True, type='mesh')
        if not shapes:
            return None, False
        
        # Get total number of edges
        edge_count = cmds.polyEvaluate(obj, edge=True)
        
        if edge_count < 3:
            return None, False
        
        # Find all unique edge rings (excluding border/open edges)
        processed_edges = set()
        edge_rings = []
        
        for edge_id in range(edge_count):
            # Skip if already processed
            if edge_id in processed_edges:
                continue
            
            # Skip border/open edges
            edge_info = cmds.polyInfo(f"{obj}.e[{edge_id}]", edgeToFace=True)
            if edge_info:
                face_count = len(edge_info[0].split()) - 2
                if face_count < 2:
                    processed_edges.add(edge_id)
                    continue
            
            try:
                # Get edge ring
                ring_edges = cmds.polySelect(obj, edgeRing=edge_id, noSelection=True)
                
                if not ring_edges:
                    continue
                
                # Check if ring contains border edges
                has_border_edge = False
                for e in ring_edges:
                    edge_info = cmds.polyInfo(f"{obj}.e[{e}]", edgeToFace=True)
                    if edge_info:
                        face_count = len(edge_info[0].split()) - 2
                        if face_count < 2:
                            has_border_edge = True
                            break
                
                # Skip rings with border edges
                if has_border_edge:
                    for e in ring_edges:
                        processed_edges.add(e)
                    continue
                
                # Mark processed
                for e in ring_edges:
                    processed_edges.add(e)
                
                # Store ring
                edge_rings.append(ring_edges)
                
            except Exception:
                continue
        
        if not edge_rings:
            return None, False
        
        # Get center point for each ring
        center_points = []
        
        for ring_edges in edge_rings:
            # Select the edge ring
            cmds.select(clear=True)
            for e in ring_edges:
                cmds.select(f"{obj}.e[{e}]", add=True)
            
            # Create temporary cluster to find center
            cluster = cmds.cluster(name='tempCluster#')
            
            # Get cluster position
            position = cmds.getAttr(f"{cluster[0]}HandleShape.origin")[0]
            center_points.append(position)
            
            # Delete cluster
            cmds.delete(cluster[0])
        
        if len(center_points) < 2:
            return None, False
        
        # Create curve through center points
        curve_points = []
        for point in center_points:
            curve_points.extend(['-p', point[0], point[1], point[2]])
        
        curve_cmd = f'curve -d {CURVE_DEGREE} ' + ' '.join(map(str, curve_points))
        curve = mel.eval(curve_cmd)
        
        # Rename
        short_name = _get_short_name(obj)
        curve = cmds.rename(curve, f"{short_name}_centerline")
        
        return curve, True
        
    finally:
        # Restore undo state
        cmds.undoInfo(stateWithoutFlush=undo_state)
        # Restore selection
        cmds.select(clear=True)
        if original_selection:
            try:
                cmds.select(original_selection, r=True)
            except:
                pass


# ------------------------ Rebuild & Simplification ---------------------------

def _point_line_distance(p, a, b):
    """Calculate perpendicular distance from point p to line segment ab."""
    pa = om.MVector(p[0]-a[0], p[1]-a[1], p[2]-a[2])
    ba = om.MVector(b[0]-a[0], b[1]-a[1], b[2]-a[2])
    if ba.length() < 1e-12:
        return pa.length()
    t = max(0.0, min(1.0, (pa*ba)/(ba*ba)))
    proj = om.MVector(a[0],a[1],a[2]) + ba*t
    return (om.MVector(p[0],p[1],p[2]) - proj).length()


def _rdp(points, epsilon):
    """Ramer-Douglas-Peucker algorithm for curve simplification."""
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
    """Sample curve as xyz tuples."""
    fn = _curveFn(curve_shape)
    pts = _sample_curve_world(fn, n)
    return [(p.x, p.y, p.z) for p in pts], fn.length()


def _build_curve_from_xyz(points, periodic=False, degree=3, name="curve_rebuilt"):
    """Build curve from xyz point list."""
    if periodic:
        return cmds.curve(p=points, d=degree, per=True, name=name)
    return cmds.curve(p=points, d=degree, name=name)


def auto_rebuild_curve(curve=None):
    """
    Intelligently rebuild curve to ~50% of original points.
    Keeps more points where curve bends, fewer in straight sections.
    DELETES the original curve and keeps only the rebuilt one.
    
    Args:
        curve (str): Curve to rebuild (uses selection if None)
        
    Returns:
        str: Name of rebuilt curve
    """
    if not curve:
        sel = cmds.ls(sl=True, long=True) or []
        if not sel:
            cmds.warning("Select a curve to rebuild.")
            _inview("Select a curve first!", color=0xcc5544)
            return None
        curve = sel[0]
    
    shape = _first_curve_shape(curve)
    if not shape:
        cmds.warning("Target is not a curve.")
        _inview("Not a curve!", color=0xcc5544)
        return None
    
    # Get original CV count
    original_cv_count = cmds.getAttr(shape + ".cp", s=True)
    
    # Sample densely for analysis
    pts, curve_length = _sample_curve_xyz(shape, RDP_SAMPLES_FIT)
    closed = (om.MVector(*pts[0]) - om.MVector(*pts[-1])).length() < CLOSE_TOL
    
    # Calculate adaptive tolerance to achieve ~50% reduction
    bbox_diag = _bbox_diag_curve(shape)
    
    # Binary search for tolerance that gives us ~target point count
    target_points = max(int(original_cv_count * TARGET_REDUCTION), 8)
    
    min_tol = bbox_diag * 0.0001
    max_tol = bbox_diag * 0.1
    best_result = None
    best_diff = float('inf')
    
    # Try different tolerances
    for _ in range(10):
        mid_tol = (min_tol + max_tol) / 2.0
        
        test_pts = _rdp(pts[:-1] if closed else pts, mid_tol)
        if closed:
            test_pts.append(test_pts[0])
        
        point_count = len(test_pts)
        diff = abs(point_count - target_points)
        
        if diff < best_diff:
            best_diff = diff
            best_result = (test_pts, mid_tol, point_count)
        
        if point_count > target_points:
            min_tol = mid_tol
        else:
            max_tol = mid_tol
        
        # Good enough
        if diff <= 2:
            break
    
    if not best_result:
        cmds.warning("Could not find good rebuild parameters.")
        return None
    
    simp_pts, final_tol, final_count = best_result
    
    if len(simp_pts) < 4:
        cmds.warning("Tolerance too high; not enough points.")
        _inview("Tolerance too high!", color=0xcc5544)
        return None
    
    # Build new curve with same base name
    safe_name = _get_short_name(curve)
    out = _build_curve_from_xyz(
        simp_pts, 
        periodic=closed, 
        degree=CURVE_DEGREE,
        name=safe_name  # Use same name so Maya auto-numbers it
    )
    
    # DELETE the original curve (so we only keep the rebuilt one)
    try:
        cmds.delete(curve)
    except:
        pass
    
    # Select the new curve
    cmds.select(out, r=True)
    
    reduction_pct = 100.0 * (1.0 - float(final_count) / float(original_cv_count))
    _inview(
        f"<hl>Rebuilt!</hl> {original_cv_count} → {final_count} CVs (-{reduction_pct:.0f}%)",
        color=0x2aa84a
    )
    
    return out


# ------------------------------ Core pipeline --------------------------------

def create_centerline_from_selection():
    """
    Extract centerlines from 1-3 meshes using edge rings, then average them.
    Also accepts curves directly.
    """
    sel = cmds.ls(sl=True, long=True) or []
    
    if not sel:
        cmds.warning("Select 1–3 meshes and/or curves.")
        _inview("Select 1-3 objects first!", color=0xcc5544)
        return None
    
    if len(sel) > 3:
        _inview(f"Using first 3 of {len(sel)} objects", color=0xe6994d)
        sel = sel[:3]

    meshes, curves = [], []
    for s in sel:
        m = _first_non_intermediate_mesh(s)
        c = _first_curve_shape(s)
        if m:
            meshes.append(m)
        elif c:
            curves.append(c)

    strand_curves = []
    temp_curves = []

    # Process meshes using edge ring method
    for m in meshes[:3]:
        short_name = _get_short_name(m)
        _inview(f"Extracting from {short_name}...", color=0x4a9eff)
        
        curve, success = extract_centerline_from_mesh(m)
        if curve and success:
            shape = _first_curve_shape(curve)
            if shape:
                strand_curves.append(shape)
                temp_curves.append(curve)
                _inview(f"✓ {short_name} centerline extracted", color=0x2aa84a)
        else:
            _inview(f"✗ {short_name} failed", color=0xcc5544)

    # Add direct curves
    remaining_slots = 3 - len(strand_curves)
    if curves and remaining_slots > 0:
        for c in curves[:remaining_slots]:
            strand_curves.append(c)

    if not strand_curves:
        cmds.warning("Could not get any usable spine curves.")
        _inview("No usable spines found!", color=0xcc5544)
        return None

    # Create final averaged curve
    _inview("Averaging centerlines...", color=0x4a9eff)
    out = _average_curves_center(strand_curves[:3])
    
    # Clean up temps
    for temp in temp_curves:
        try:
            if cmds.objExists(temp):
                cmds.delete(temp)
        except Exception:
            pass
    
    if out:
        cmds.select(out, r=True)
        _inview(f"<hl>✓ Final center curve created!</hl> ({len(strand_curves)} spines)", color=0x2aa84a)
    
    return out


def smooth_curve_cvs(curve=None, iters=SMOOTH_ITERS_DEFAULT, lam=SMOOTH_LAMBDA, preserve_ends=True):
    """
    Laplacian smoothing on curve CVs.
    Now wrapped in single undo chunk for easy undo.
    
    Args:
        curve (str): Curve to smooth (uses selection if None)
        iters (int): Number of smoothing iterations (default: 2)
        lam (float): Smoothing factor 0-1 (default: 0.45)
        preserve_ends (bool): Keep endpoints fixed (default: True)
    """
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

    # WRAP IN UNDO CHUNK - makes entire smooth operation one undo step
    cmds.undoInfo(openChunk=True, chunkName="Smooth Curve")
    
    try:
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

        _inview(f"<hl>Smoothed</hl> {iters} iters, λ={lam:.2f}.", color=0x33B366)
        
    finally:
        # Close undo chunk
        cmds.undoInfo(closeChunk=True)
    
    return curve


# ----------------------------------- UI --------------------------------------

class RopeCenterlineUI(_AbClickAway, QtWidgets.QDialog):
    """UI for rope centerline extraction using edge ring method."""
    OBJECT_NAME = "RopeCenterline_UI"

    def __init__(self, parent=None):
        parent = parent or self._maya_main_window()
        old = self._find_existing(parent)
        if old:
            old.close()
            old.deleteLater()

        super().__init__(parent)
        self.setObjectName(self.OBJECT_NAME)
        self.setWindowTitle("Rope Centerline - Edge Ring Method")
        self.setMinimumWidth(380)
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
        
        # Header
        header = QtWidgets.QLabel(
            "<b style='font-size: 14px;'>Rope Centerline Extractor</b><br>"
            "<span style='color: gray; font-size: 11px;'>Edge Ring Method</span>"
        )
        header.setAlignment(QtCore.Qt.AlignCenter)
        v.addWidget(header)
        
        v.addSpacing(8)
        
        # Instructions
        instructions = QtWidgets.QLabel(
            "1. <b>Select 1–3 tube meshes</b> (or curves)<br>"
            "2. Click <b>'Create Center Curve'</b><br>"
            "3. Use <b>'Auto Rebuild'</b> for cleaner curve<br>"
            "4. Use <b>'Smooth'</b> multiple times for polish"
        )
        instructions.setWordWrap(True)
        instructions.setStyleSheet("padding: 8px; background-color: #333; border-radius: 4px;")
        v.addWidget(instructions)
        
        v.addSpacing(8)

        # Main button
        self.btnCreate = QtWidgets.QPushButton("Create Center Curve")
        self.btnCreate.setMinimumHeight(36)
        self.btnCreate.setStyleSheet("""
            QPushButton {
                background-color: #4D99E6;
                color: white;
                font-weight: bold;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #59A6F2;
            }
        """)
        v.addWidget(self.btnCreate)
        
        # Secondary buttons row
        btn_row = QtWidgets.QHBoxLayout()
        btn_row.setSpacing(6)
        
        self.btnRebuild = QtWidgets.QPushButton("Auto Rebuild")
        self.btnRebuild.setMinimumHeight(32)
        self.btnRebuild.setStyleSheet("""
            QPushButton {
                background-color: #E6994D;
                color: white;
                font-weight: bold;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #F2A659;
            }
        """)
        self.btnRebuild.setToolTip("Reduce to ~50% points (deletes old)")
        
        self.btnSmooth = QtWidgets.QPushButton("Smooth")
        self.btnSmooth.setMinimumHeight(32)
        self.btnSmooth.setStyleSheet("""
            QPushButton {
                background-color: #33B366;
                color: white;
                font-weight: bold;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #3DBD73;
            }
        """)
        self.btnSmooth.setToolTip("2 iterations - click multiple times! (1 undo step)")
        
        btn_row.addWidget(self.btnRebuild)
        btn_row.addWidget(self.btnSmooth)
        v.addLayout(btn_row)
        
        v.addSpacing(8)
        
        # Info
        info = QtWidgets.QLabel(
            "<i style='color: gray; font-size: 10px;'>"
            "• Works with tube/cylinder geometry<br>"
            "• Automatically excludes border edges<br>"
            "• One CV per valid edge ring<br>"
            "• Arc-length synchronized averaging<br>"
            "• <b>Auto Rebuild:</b> ~50% points, replaces old<br>"
            "• <b>Smooth:</b> 2 iters per click, single undo"
            "</i>"
        )
        info.setWordWrap(True)
        v.addWidget(info)
        
        v.addStretch()
        
        # Credits
        credits = QtWidgets.QLabel(
            "<i style='color: gray; font-size: 9px;'>"
            "Created by ameneu and AI - October 2025 - v.n04_003"
            "</i>"
        )
        credits.setAlignment(QtCore.Qt.AlignCenter)
        v.addWidget(credits)

    def _wire(self):
        self.btnCreate.clicked.connect(self._act_create)
        self.btnRebuild.clicked.connect(self._act_rebuild)
        self.btnSmooth.clicked.connect(self._act_smooth)

    def _act_create(self):
        create_centerline_from_selection()

    def _act_rebuild(self):
        auto_rebuild_curve()

    def _act_smooth(self):
        smooth_curve_cvs()


# ------------------------------ Auto-execute ---------------------------------

def _launch():
    """Create and show the UI."""
    dlg = RopeCenterlineUI()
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
