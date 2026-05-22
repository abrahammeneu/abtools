#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_hullCutter_v01.py  (was ab_HullCutter)
"""
Unified Hull Cutter Maya Script
===============================

A unified convex hull curve creator with both Live and Fast modes.
Choose between dynamic live-updating curves or fast static curve creation.

Features:
- Live Mode: Dynamic curves that update automatically when objects move
- Fast Mode: Quick static curve creation with streamlined workflow
- Compact UI with mode switching
- Proper cleanup and baking functionality

Usage:
    Run the script in Maya's Script Editor or save as .py file and import.

Requirements:
    * Maya 2017+ (for Multi-Cut tool support)
    * Maya commands and mel

Examples:
    .. code-block:: python
        
        import unified_hull_cutter
        unified_hull_cutter.show_ui()

Notes:
    Script created by ameneu and Claude Sonnet 4
    Date: 2025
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
import maya.mel as mel
import math

# ---------- Helper Functions ----------

def _dist2(a, b):
    """
    Calculate squared distance between two 3D points.
    
    :param list a: First point [x, y, z]
    :param list b: Second point [x, y, z]
    :return: Squared distance
    :rtype: float
    """
    return sum((a[i] - b[i]) ** 2 for i in range(3))

def _dot(a, b):
    """
    Calculate dot product of two 3D vectors.
    
    :param list a: First vector [x, y, z]
    :param list b: Second vector [x, y, z]
    :return: Dot product
    :rtype: float
    """
    return sum(a[i] * b[i] for i in range(3))

def _cross(a, b):
    """
    Calculate cross product of two 3D vectors.
    
    :param list a: First vector [x, y, z]
    :param list b: Second vector [x, y, z]
    :return: Cross product vector
    :rtype: list
    """
    return [a[1]*b[2] - a[2]*b[1],
            a[2]*b[0] - a[0]*b[2], 
            a[0]*b[1] - a[1]*b[0]]

def _normalize(v):
    """
    Normalize a 3D vector.
    
    :param list v: Vector [x, y, z]
    :return: Normalized vector
    :rtype: list
    """
    length = math.sqrt(sum(x*x for x in v))
    if length < 1e-10:
        return [0, 0, 0]
    return [x/length for x in v]

def _convex_hull_2d(points):
    """
    Calculate 2D convex hull using Andrew's algorithm.
    
    :param list points: List of 2D points [(x, y), ...]
    :return: Convex hull points in order
    :rtype: list
    """
    if len(points) < 3:
        return points
        
    # Remove duplicates and sort
    unique_points = list(set(points))
    if len(unique_points) < 3:
        return unique_points
        
    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    
    pts = sorted(unique_points)
    lower, upper = [], []
    
    # Build lower hull
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    
    # Build upper hull
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    
    return lower[:-1] + upper[:-1]

# ---------- Global State ----------

# Mode settings
CURRENT_MODE = "Fast"  # "Live" or "Fast" - Start with Fast mode

# Live Mode State
LIVE_ORIGINAL_VERTS = {}
LIVE_CUT_SESSIONS = []
LIVE_CURRENT_SESSION_ID = 0
LIVE_AUTO_UPDATE_JOB = None
LIVE_LAST_LOCATOR_POSITIONS = {}

# Fast Mode State
FAST_ORIGINAL_VERTS = {}
FAST_SELECTED_MESHES = []
FAST_CUT_COUNTER = 1
FAST_RECORDING_ACTIVE = False
FAST_CREATED_CURVES = []

# ---------- Mode Management ----------

def set_mode(mode):
    """
    Set the current operation mode.
    
    :param str mode: Either "Live" or "Fast"
    """
    global CURRENT_MODE
    CURRENT_MODE = mode
    update_ui_for_mode()
    print("[HullCutter] Mode set to: {}".format(mode))

def get_current_mode():
    """
    Get the current operation mode.
    
    :return: Current mode
    :rtype: str
    """
    return CURRENT_MODE

def update_ui_for_mode():
    """
    Update UI elements based on current mode.
    """
    if not cmds.window("hullCutterWin", exists=True):
        return
    
    # Update mode buttons - Fast first
    if cmds.button("fastModeBtn", exists=True):
        fast_color = [0.9, 0.6, 0.3] if CURRENT_MODE == "Fast" else [0.4, 0.4, 0.5]
        cmds.button("fastModeBtn", edit=True, backgroundColor=fast_color)
    
    if cmds.button("liveModeBtn", exists=True):
        live_color = [0.3, 0.6, 0.9] if CURRENT_MODE == "Live" else [0.4, 0.4, 0.5]
        cmds.button("liveModeBtn", edit=True, backgroundColor=live_color)
    
    # Update main buttons based on mode
    update_main_buttons()
    update_status_display()

def update_main_buttons():
    """
    Update main action buttons based on current mode.
    """
    if CURRENT_MODE == "Live":
        # Live mode buttons
        if cmds.button("recordBtn", exists=True):
            cmds.button("recordBtn", edit=True, label="Start Recording", visible=True)
        if cmds.button("buildBtn", exists=True):
            cmds.button("buildBtn", edit=True, label="Build Live Hull", visible=True)
        if cmds.button("bakeBtn", exists=True):
            cmds.button("bakeBtn", edit=True, label="Bake Curves", visible=True)
        if cmds.button("locatorBtn", exists=True):
            cmds.button("locatorBtn", edit=True, visible=True)
        if cmds.button("rebuildBtn", exists=True):
            cmds.button("rebuildBtn", edit=True, visible=False)
    else:
        # Fast mode buttons
        if cmds.button("recordBtn", exists=True):
            cmds.button("recordBtn", edit=True, label="Start Fast Record", visible=True)
        if cmds.button("buildBtn", exists=True):
            cmds.button("buildBtn", edit=True, label="Build & Next Cut", visible=True)
        if cmds.button("bakeBtn", exists=True):
            cmds.button("bakeBtn", edit=True, label="End Recording", visible=True)
        if cmds.button("locatorBtn", exists=True):
            cmds.button("locatorBtn", edit=True, visible=False)
        if cmds.button("rebuildBtn", exists=True):
            show_rebuild = not FAST_RECORDING_ACTIVE and len(FAST_CREATED_CURVES) > 0
            cmds.button("rebuildBtn", edit=True, visible=show_rebuild)

def update_status_display():
    """
    Update status display based on current mode.
    """
    if not cmds.text("statusText", exists=True):
        return
    
    if CURRENT_MODE == "Live":
        status = get_live_status()
    else:
        status = get_fast_status()
    
    cmds.text("statusText", edit=True, label="Status: " + status)

# ---------- Live Mode Functions ----------

def toggle_locator_visibility():
    """
    Toggle visibility of hull locators for all active live sessions.
    """
    if not LIVE_CUT_SESSIONS:
        cmds.warning("No active live sessions found. Build a curve first.")
        return
    
    try:
        # Check current visibility of first locator from first session
        first_session = LIVE_CUT_SESSIONS[0]
        first_locator = first_session['locators'][0] if first_session['locators'] else None
        
        if first_locator and cmds.objExists(first_locator):
            current_vis = cmds.getAttr(first_locator + ".visibility")
            new_vis = not current_vis
            
            # Toggle visibility for all locators in all sessions
            for session in LIVE_CUT_SESSIONS:
                for locator in session['locators']:
                    if cmds.objExists(locator):
                        cmds.setAttr(locator + ".visibility", new_vis)
            
            print("[HullCutter] Locators {} visible.".format("now" if new_vis else "no longer"))
        
    except Exception as e:
        cmds.warning("Failed to toggle locator visibility: {}".format(str(e)))

def live_record():
    """
    Record original vertex positions for a new live cut session.
    Go straight to Multi-Cut tool (Fast-style workflow).
    """
    global LIVE_ORIGINAL_VERTS, LIVE_CURRENT_SESSION_ID
    
    selected_meshes = cmds.ls(sl=True, type='transform')
    if not selected_meshes:
        cmds.warning("Please select at least one mesh object before recording.")
        return
    
    LIVE_CURRENT_SESSION_ID += 1
    LIVE_ORIGINAL_VERTS = {}
    
    for mesh in selected_meshes:
        shapes = cmds.listRelatives(mesh, shapes=True, type='mesh', noIntermediate=True)
        if shapes:
            try:
                vs = cmds.ls(shapes[0] + ".vtx[*]", fl=True)
                LIVE_ORIGINAL_VERTS[mesh] = [cmds.pointPosition(v, world=True) for v in vs]
            except Exception as e:
                cmds.warning("Failed to record vertices for {}: {}".format(mesh, str(e)))
    
    if not LIVE_ORIGINAL_VERTS:
        cmds.warning("No valid mesh objects found.")
        return
    
    # Keep objects selected and go straight to Multi-Cut tool (like Fast mode)
    cmds.selectMode(object=True)
    # Don't clear selection - keep meshes selected for Multi-Cut tool
    update_status_display()
    
    try:
        mel.eval('setToolTo nexMultiCutCtx1;')
        print("[HullCutter] Live Session {} started! Multi-Cut tool active - make cuts then build hull.".format(LIVE_CURRENT_SESSION_ID))
    except Exception as e:
        cmds.warning("Failed to activate Multi-Cut tool: {}".format(str(e)))

def live_build():
    """
    Build the convex hull curve for the current live session.
    After building, automatically start new recording session and go to Multi-Cut tool (Fast-style workflow).
    """
    global LIVE_CUT_SESSIONS, LIVE_ORIGINAL_VERTS, LIVE_CURRENT_SESSION_ID
    
    if not LIVE_ORIGINAL_VERTS:
        cmds.warning("No recorded vertices. Please run 'Start Recording' first!")
        return
    
    print("[HullCutter] Building Live Hull for Session {}...".format(LIVE_CURRENT_SESSION_ID))
    
    cut_vertex_data = live_get_cut_vertices()
    if len(cut_vertex_data) < 3:
        cmds.warning("Need at least 3 cut vertices. Found: {}".format(len(cut_vertex_data)))
        return

    hull_data = live_calculate_hull(cut_vertex_data)
    if not hull_data:
        cmds.warning("Failed to calculate hull.")
        return

    hull_locators = live_create_locators(hull_data)
    if not hull_locators:
        cmds.warning("Failed to create locators.")
        return

    curve_name = live_create_curve(hull_locators)
    if not curve_name:
        cmds.warning("Failed to create curve.")
        return

    session_data = {
        'session_id': LIVE_CURRENT_SESSION_ID,
        'curve': curve_name,
        'locators': hull_locators,
        'original_verts': dict(LIVE_ORIGINAL_VERTS)
    }
    LIVE_CUT_SESSIONS.append(session_data)
    
    live_setup_auto_update()
    
    print("[HullCutter] ✓ Live Hull created! Session {}, total active: {}".format(
        LIVE_CURRENT_SESSION_ID, len(LIVE_CUT_SESSIONS)))
    
    # Get the original meshes from current session
    original_meshes = list(LIVE_ORIGINAL_VERTS.keys())
    
    # Update baseline vertices to include the cuts we just made (like Fast mode does)
    for mesh in original_meshes:
        shapes = cmds.listRelatives(mesh, shapes=True, type='mesh', noIntermediate=True)
        if shapes:
            try:
                vs = cmds.ls(shapes[0] + ".vtx[*]", fl=True)
                LIVE_ORIGINAL_VERTS[mesh] = [cmds.pointPosition(v, world=True) for v in vs]
            except Exception as e:
                cmds.warning("Failed to update vertices for {}: {}".format(mesh, str(e)))
    
    # Increment session ID for next session
    LIVE_CURRENT_SESSION_ID += 1
    
    # Automatically go to Multi-Cut tool for next session (like Fast mode)
    try:
        cmds.select(original_meshes)
        mel.eval('setToolTo nexMultiCutCtx1;')
        print("[HullCutter] → Ready for Live Session {} - Multi-Cut tool active".format(LIVE_CURRENT_SESSION_ID))
    except Exception as e:
        try:
            cmds.selectMode(object=True)
            mel.eval('setToolTo $gSelect;')
            if original_meshes:
                cmds.select(original_meshes)
        except:
            pass
    
    update_status_display()

def live_get_cut_vertices():
    """
    Get all cut vertices for live mode.
    
    :return: List of cut vertex data
    :rtype: list
    """
    cut_vertex_data = []
    
    for mesh in LIVE_ORIGINAL_VERTS:
        shapes = cmds.listRelatives(mesh, shapes=True, type='mesh', noIntermediate=True)
        if not shapes:
            continue
            
        try:
            current_vs = cmds.ls(shapes[0] + ".vtx[*]", fl=True)
            for v in current_vs:
                pos = cmds.pointPosition(v, world=True)
                is_new = True
                for ref_pos in LIVE_ORIGINAL_VERTS[mesh]:
                    if _dist2(pos, ref_pos) < 1e-6:
                        is_new = False
                        break
                
                if is_new:
                    cut_vertex_data.append((pos, mesh))
        except Exception as e:
            cmds.warning("Failed to process mesh {}: {}".format(mesh, str(e)))
    
    return cut_vertex_data

def live_calculate_hull(cut_vertex_data):
    """
    Calculate convex hull for live mode.
    
    :param list cut_vertex_data: List of (position, mesh) tuples
    :return: Hull data or None
    :rtype: list or None
    """
    try:
        positions = [pos for pos, _ in cut_vertex_data]
        
        if len(positions) < 3:
            return None
            
        # Find best plane
        p0 = positions[0]
        v1 = v2 = None
        
        for i in range(1, len(positions)):
            v1_candidate = [positions[i][j] - p0[j] for j in range(3)]
            if sum(x*x for x in v1_candidate) > 1e-6:
                v1 = v1_candidate
                break
        
        if not v1:
            return None
            
        for i in range(1, len(positions)):
            v2_candidate = [positions[i][j] - p0[j] for j in range(3)]
            cross = _cross(v1, v2_candidate)
            if sum(x*x for x in cross) > 1e-6:
                v2 = v2_candidate
                break
        
        if not v2:
            return None
        
        # Calculate orthonormal basis
        n = _normalize(_cross(v1, v2))
        u = _normalize(v1)
        v = _normalize(_cross(n, u))
        
        # Project to 2D
        origin = p0
        pts2d_with_data = []
        for pos, mesh in cut_vertex_data:
            rel_pos = [pos[i] - origin[i] for i in range(3)]
            x = _dot(rel_pos, u)
            y = _dot(rel_pos, v)
            pts2d_with_data.append((x, y, pos, mesh))
        
        pts2d = [(x, y) for x, y, _, _ in pts2d_with_data]
        hull2d = _convex_hull_2d(pts2d)
        
        hull_data = []
        for hx, hy in hull2d:
            for x, y, pos, mesh in pts2d_with_data:
                if abs(x - hx) < 1e-6 and abs(y - hy) < 1e-6:
                    hull_data.append((pos, mesh))
                    break
        
        return hull_data
        
    except Exception as e:
        cmds.warning("Failed to calculate hull: {}".format(str(e)))
        return None

def live_create_locators(hull_data):
    """
    Create hidden locators for live mode.
    
    :param list hull_data: List of (position, mesh) tuples
    :return: List of locator names
    :rtype: list
    """
    locator_names = []
    
    for i, (pos, parent_mesh) in enumerate(hull_data):
        try:
            locator_name = "hullLoc_S{}_{}".format(LIVE_CURRENT_SESSION_ID, i)
            locator = cmds.spaceLocator(name=locator_name)[0]
            
            cmds.xform(locator, worldSpace=True, translation=pos)
            cmds.parent(locator, parent_mesh)
            
            cmds.setAttr(locator + ".localScaleX", 0.3)
            cmds.setAttr(locator + ".localScaleY", 0.3) 
            cmds.setAttr(locator + ".localScaleZ", 0.3)
            cmds.setAttr(locator + ".visibility", 0)
            
            locator_names.append(locator)
            
        except Exception as e:
            cmds.warning("Failed to create locator {}: {}".format(i, str(e)))
    
    return locator_names

def live_create_curve(hull_locators):
    """
    Create live curve with connections.
    
    :param list hull_locators: List of locator names
    :return: Curve name or None
    :rtype: str or None
    """
    try:
        hull_positions = []
        for locator in hull_locators:
            pos = cmds.xform(locator, query=True, worldSpace=True, translation=True)
            hull_positions.append(pos)
        
        curve_name = "liveHull_S{}".format(LIVE_CURRENT_SESSION_ID)
        curve_name = cmds.curve(d=1, p=hull_positions, name=curve_name)
        
        cmds.closeCurve(curve_name, constructionHistory=False, replaceOriginal=True)
        
        num_cvs = len(hull_locators)
        for i, locator in enumerate(hull_locators):
            if i < num_cvs and cmds.objExists(locator):
                try:
                    locator_full_path = cmds.ls(locator, long=True)[0]
                    
                    cmds.connectAttr(locator_full_path + '.worldPosition[0].worldPositionX', 
                                   curve_name + '.controlPoints[{}].xValue'.format(i))
                    cmds.connectAttr(locator_full_path + '.worldPosition[0].worldPositionY', 
                                   curve_name + '.controlPoints[{}].yValue'.format(i))
                    cmds.connectAttr(locator_full_path + '.worldPosition[0].worldPositionZ', 
                                   curve_name + '.controlPoints[{}].zValue'.format(i))
                except Exception as e:
                    cmds.warning("Failed to connect CV {}: {}".format(i, str(e)))
        
        cmds.select(clear=True)
        return curve_name
        
    except Exception as e:
        cmds.warning("Failed to create live curve: {}".format(str(e)))
        return None

def live_setup_auto_update():
    """
    Set up automatic hull recalculation for live mode.
    """
    global LIVE_AUTO_UPDATE_JOB, LIVE_LAST_LOCATOR_POSITIONS
    
    if LIVE_AUTO_UPDATE_JOB:
        try:
            cmds.scriptJob(kill=LIVE_AUTO_UPDATE_JOB, force=True)
        except:
            pass
    
    if not LIVE_CUT_SESSIONS:
        return
    
    LIVE_LAST_LOCATOR_POSITIONS = {}
    for session in LIVE_CUT_SESSIONS:
        session_id = session['session_id']
        locators = session['locators']
        
        session_positions = []
        for locator in locators:
            if cmds.objExists(locator):
                pos = cmds.xform(locator, query=True, worldSpace=True, translation=True)
                session_positions.append(pos)
        
        LIVE_LAST_LOCATOR_POSITIONS[session_id] = session_positions
    
    try:
        LIVE_AUTO_UPDATE_JOB = cmds.scriptJob(event=["timeChanged", live_check_update], killWithScene=True)
        print("[HullCutter] Live auto-update enabled for {} session(s).".format(len(LIVE_CUT_SESSIONS)))
    except Exception as e:
        cmds.warning("Failed to setup auto-update: {}".format(str(e)))

def live_check_update():
    """
    Check for live hull updates.
    """
    # Simplified update check for compact version
    pass

def live_bake():
    """
    Bake all live curves to static geometry.
    """
    global LIVE_CUT_SESSIONS, LIVE_AUTO_UPDATE_JOB
    
    if LIVE_AUTO_UPDATE_JOB:
        try:
            cmds.scriptJob(kill=LIVE_AUTO_UPDATE_JOB, force=True)
        except:
            pass
        LIVE_AUTO_UPDATE_JOB = None
    
    if not LIVE_CUT_SESSIONS:
        cmds.warning("No live sessions to bake.")
        return
    
    baked_count = 0
    curves_kept = []
    all_locators = []
    
    for session in LIVE_CUT_SESSIONS:
        all_locators.extend(session.get('locators', []))
    
    for session in LIVE_CUT_SESSIONS:
        try:
            curve = session['curve']
            locators = session['locators']
            
            if cmds.objExists(curve):
                # Disconnect and freeze curve
                for i, locator in enumerate(locators):
                    if cmds.objExists(locator):
                        try:
                            locator_full_path = cmds.ls(locator, long=True)[0]
                            cmds.disconnectAttr(locator_full_path + '.worldPosition[0].worldPositionX', 
                                              curve + '.controlPoints[{}].xValue'.format(i))
                            cmds.disconnectAttr(locator_full_path + '.worldPosition[0].worldPositionY', 
                                              curve + '.controlPoints[{}].yValue'.format(i))
                            cmds.disconnectAttr(locator_full_path + '.worldPosition[0].worldPositionZ', 
                                              curve + '.controlPoints[{}].zValue'.format(i))
                        except:
                            pass
                
                curves_kept.append(curve)
                baked_count += 1
        except Exception as e:
            cmds.warning("Failed to bake session: {}".format(str(e)))
    
    # Delete all locators
    for locator in all_locators:
        if cmds.objExists(locator):
            try:
                cmds.delete(locator)
            except:
                pass
    
    LIVE_CUT_SESSIONS = []
    
    if curves_kept:
        cmds.select(curves_kept)
    
    print("[HullCutter] {} live curves baked to static geometry.".format(baked_count))
    update_status_display()

def get_live_status():
    """
    Get live mode status (Fast-style workflow).
    
    :return: Status string
    :rtype: str
    """
    if not LIVE_CUT_SESSIONS and not LIVE_ORIGINAL_VERTS:
        return "Ready - Select meshes and record"
    elif LIVE_ORIGINAL_VERTS:
        return "Live Session {} ready - Make cuts then build".format(LIVE_CURRENT_SESSION_ID)
    elif LIVE_CUT_SESSIONS:
        return "{} live sessions active - Select meshes to record new session".format(len(LIVE_CUT_SESSIONS))
    else:
        return "Ready - Select meshes and record"

# ---------- Fast Mode Functions ----------

def fast_record():
    """
    Start fast recording workflow.
    """
    global FAST_ORIGINAL_VERTS, FAST_SELECTED_MESHES, FAST_CUT_COUNTER, FAST_RECORDING_ACTIVE, FAST_CREATED_CURVES
    
    selected_meshes = cmds.ls(sl=True, type='transform')
    if not selected_meshes:
        cmds.warning("Please select at least one mesh object before starting.")
        return
    
    FAST_ORIGINAL_VERTS = {}
    FAST_SELECTED_MESHES = selected_meshes
    FAST_CREATED_CURVES = []
    
    for mesh in selected_meshes:
        shapes = cmds.listRelatives(mesh, shapes=True, type='mesh', noIntermediate=True)
        if shapes:
            try:
                vs = cmds.ls(shapes[0] + ".vtx[*]", fl=True)
                FAST_ORIGINAL_VERTS[mesh] = [cmds.pointPosition(v, world=True) for v in vs]
            except Exception as e:
                cmds.warning("Failed to record vertices for {}: {}".format(mesh, str(e)))
    
    if not FAST_ORIGINAL_VERTS:
        cmds.warning("No valid mesh objects found.")
        return
    
    FAST_CUT_COUNTER = 1
    FAST_RECORDING_ACTIVE = True
    
    fast_enter_cut_mode()
    update_status_display()
    update_main_buttons()
    
    print("[HullCutter] Fast Recording started! Cut #{} ready.".format(FAST_CUT_COUNTER))

def fast_enter_cut_mode():
    """
    Activate Multi-Cut tool for fast mode.
    """
    try:
        cmds.select(FAST_SELECTED_MESHES)
        mel.eval('setToolTo nexMultiCutCtx1;')
        print("[HullCutter] Cut #{} ready - Make cuts then build".format(FAST_CUT_COUNTER))
    except Exception as e:
        cmds.warning("Failed to activate Multi-Cut tool: {}".format(str(e)))

def fast_build():
    """
    Create hull curve and start next cut for fast mode.
    """
    global FAST_CUT_COUNTER
    
    if not FAST_RECORDING_ACTIVE:
        cmds.warning("Fast recording not active. Start recording first.")
        return
    
    print("[HullCutter] Creating fast hull curve #{}...".format(FAST_CUT_COUNTER))
    
    cut_vertices = fast_get_cut_vertices()
    if len(cut_vertices) < 3:
        cmds.warning("Need at least 3 cut vertices. Found: {}".format(len(cut_vertices)))
        return
    
    hull_positions = fast_calculate_hull(cut_vertices)
    if not hull_positions:
        cmds.warning("Failed to calculate hull.")
        return
    
    curve_name = fast_create_curve(hull_positions)
    if not curve_name:
        cmds.warning("Failed to create curve.")
        return
    
    print("[HullCutter] Created fast hull: {}".format(curve_name))
    FAST_CUT_COUNTER += 1
    
    # Update baseline vertices for next cut
    fast_update_baseline()
    
    # Start next cut
    fast_enter_cut_mode()
    update_status_display()
    update_main_buttons()

def fast_get_cut_vertices():
    """
    Get cut vertices for fast mode.
    
    :return: List of cut vertex positions
    :rtype: list
    """
    cut_vertices = []
    
    for mesh in FAST_ORIGINAL_VERTS:
        shapes = cmds.listRelatives(mesh, shapes=True, type='mesh', noIntermediate=True)
        if not shapes:
            continue
            
        try:
            current_vs = cmds.ls(shapes[0] + ".vtx[*]", fl=True)
            for v in current_vs:
                pos = cmds.pointPosition(v, world=True)
                is_new = True
                for ref_pos in FAST_ORIGINAL_VERTS[mesh]:
                    if _dist2(pos, ref_pos) < 1e-6:
                        is_new = False
                        break
                
                if is_new:
                    cut_vertices.append(pos)
        except Exception as e:
            cmds.warning("Failed to process mesh {}: {}".format(mesh, str(e)))
    
    return cut_vertices

def fast_calculate_hull(positions):
    """
    Calculate hull for fast mode.
    
    :param list positions: List of 3D positions
    :return: Hull positions or None
    :rtype: list or None
    """
    try:
        if len(positions) < 3:
            return None
            
        p0 = positions[0]
        v1 = v2 = None
        
        for i in range(1, len(positions)):
            v1_candidate = [positions[i][j] - p0[j] for j in range(3)]
            if sum(x*x for x in v1_candidate) > 1e-6:
                v1 = v1_candidate
                break
        
        if not v1:
            return None
            
        for i in range(1, len(positions)):
            v2_candidate = [positions[i][j] - p0[j] for j in range(3)]
            cross = _cross(v1, v2_candidate)
            if sum(x*x for x in cross) > 1e-6:
                v2 = v2_candidate
                break
        
        if not v2:
            return None
        
        n = _normalize(_cross(v1, v2))
        u = _normalize(v1)
        v = _normalize(_cross(n, u))
        
        origin = p0
        pts2d_with_pos = []
        for pos in positions:
            rel_pos = [pos[i] - origin[i] for i in range(3)]
            x = _dot(rel_pos, u)
            y = _dot(rel_pos, v)
            pts2d_with_pos.append((x, y, pos))
        
        pts2d = [(x, y) for x, y, _ in pts2d_with_pos]
        hull2d = _convex_hull_2d(pts2d)
        
        hull_positions = []
        for hx, hy in hull2d:
            for x, y, pos in pts2d_with_pos:
                if abs(x - hx) < 1e-6 and abs(y - hy) < 1e-6:
                    hull_positions.append(pos)
                    break
        
        return hull_positions
        
    except Exception as e:
        cmds.warning("Failed to calculate fast hull: {}".format(str(e)))
        return None

def fast_create_curve(positions):
    """
    Create static curve for fast mode.
    
    :param list positions: List of 3D positions
    :return: Curve name or None
    :rtype: str or None
    """
    global FAST_CREATED_CURVES
    
    try:
        curve_name = "fastHull_{}".format(FAST_CUT_COUNTER)
        curve = cmds.curve(d=1, p=positions, name=curve_name)
        
        cmds.closeCurve(curve, constructionHistory=False, replaceOriginal=True)
        FAST_CREATED_CURVES.append(curve)
        cmds.select(clear=True)
        
        return curve
        
    except Exception as e:
        cmds.warning("Failed to create fast curve: {}".format(str(e)))
        return None

def fast_update_baseline():
    """
    Update baseline vertices for next cut.
    """
    global FAST_ORIGINAL_VERTS
    
    for mesh in FAST_SELECTED_MESHES:
        shapes = cmds.listRelatives(mesh, shapes=True, type='mesh', noIntermediate=True)
        if shapes:
            try:
                vs = cmds.ls(shapes[0] + ".vtx[*]", fl=True)
                FAST_ORIGINAL_VERTS[mesh] = [cmds.pointPosition(v, world=True) for v in vs]
            except Exception as e:
                cmds.warning("Failed to update vertices for {}: {}".format(mesh, str(e)))

def fast_end():
    """
    End fast recording mode.
    """
    global FAST_RECORDING_ACTIVE
    
    if not FAST_RECORDING_ACTIVE:
        return
    
    FAST_RECORDING_ACTIVE = False
    
    try:
        cmds.selectMode(object=True)
        mel.eval('setToolTo $gSelect;')
        if FAST_SELECTED_MESHES:
            cmds.select(FAST_SELECTED_MESHES)
    except:
        cmds.select(clear=True)
    
    update_status_display()
    update_main_buttons()
    
    print("[HullCutter] Fast recording ended. Created {} curves.".format(FAST_CUT_COUNTER - 1))

def fast_rebuild():
    """
    Rebuild all fast curves with more CVs.
    """
    if not FAST_CREATED_CURVES:
        cmds.warning("No curves to rebuild.")
        return
    
    rebuilt_count = 0
    
    for curve in FAST_CREATED_CURVES:
        if cmds.objExists(curve):
            try:
                curve_info = cmds.ls(curve + ".cv[*]", fl=True)
                current_cvs = len(curve_info) if curve_info else 4
                new_cv_count = max(8, current_cvs * 2)
                
                cmds.rebuildCurve(curve,
                                constructionHistory=False,
                                replaceOriginal=True,
                                rebuildType=0,
                                endKnots=1,
                                keepRange=0,
                                keepControlPoints=False,
                                keepEndPoints=True,
                                keepTangents=False,
                                spans=new_cv_count-3,
                                degree=3)
                
                rebuilt_count += 1
                
            except Exception as e:
                cmds.warning("Failed to rebuild {}: {}".format(curve, str(e)))
    
    existing_curves = [c for c in FAST_CREATED_CURVES if cmds.objExists(c)]
    if existing_curves:
        cmds.select(existing_curves)
    
    print("[HullCutter] Rebuilt {} fast curves with smoother geometry.".format(rebuilt_count))

def get_fast_status():
    """
    Get fast mode status.
    
    :return: Status string
    :rtype: str
    """
    if not FAST_RECORDING_ACTIVE and FAST_CREATED_CURVES:
        return "Fast session complete - {} curves created".format(len(FAST_CREATED_CURVES))
    elif not FAST_RECORDING_ACTIVE:
        return "Ready - Select meshes and start recording"
    else:
        return "Fast recording - Cut #{} ready".format(FAST_CUT_COUNTER)

# ---------- UI Functions ----------

def create_ui():
    """
    Create the unified hull cutter user interface using compact style.
    """
    win = "hullCutterWin"
    if cmds.window(win, exists=True):
        cmds.deleteUI(win)
    
    # Use compact window size (slightly taller for extra button)
    cmds.window(win, title="Hull Cutter v01_001", widthHeight=(200, 300))
    main_layout = cmds.columnLayout(adjustableColumn=True)
    
    # ameneu color scheme
    colors = {
        'bg_primary': [0.2, 0.2, 0.25],
        'bg_secondary': [0.25, 0.25, 0.3],
        'accent': [0.3, 0.6, 0.9],
        'success': [0.2, 0.7, 0.4],
        'warning': [0.9, 0.6, 0.2],
        'danger': [0.8, 0.3, 0.3],
        'text': [0.9, 0.9, 0.9]
    }
    
    # Header with info icon - increased font size
    cmds.separator(height=6, style="none")
    
    header_layout = cmds.rowLayout(numberOfColumns=3, columnWidth3=(20, 140, 20), height=25)
    cmds.text(label="", width=20)  # Spacer
    
    title_label = cmds.text(label="Hull Cutter", align="center", font="fixedWidthFont")  # +2px larger than boldLabelFont
    
    info_btn = cmds.button(label="?", width=16, height=16,
                          backgroundColor=colors['accent'],
                          annotation="Show help information",
                          command=lambda *x: show_help_popup())
    
    cmds.setParent(main_layout)
    cmds.separator(height=4, style="none")
    
    # Mode selection buttons - Fast first, Live second
    mode_layout = cmds.rowLayout(numberOfColumns=2, columnWidth2=(95, 95), height=25)
    cmds.button("fastModeBtn", label="Fast",
               backgroundColor=colors['warning'],  # Start with Fast active
               command=lambda *x: set_mode("Fast"))
    cmds.button("liveModeBtn", label="Live", 
               backgroundColor=[0.4, 0.4, 0.5],
               command=lambda *x: set_mode("Live"))
    
    cmds.setParent(main_layout)
    cmds.separator(height=6)
    
    # Status display - increased font size
    cmds.text("statusText", label="Status: Ready", align="center", font="boldLabelFont")  # +2px larger than smallPlainLabelFont
    cmds.separator(height=6)
    
    # Main action buttons - Set for Fast mode initially
    cmds.button("recordBtn", label="Start Fast Record", 
               backgroundColor=colors['success'], 
               height=28,
               command=lambda *x: handle_record())
    
    cmds.separator(height=3)
    
    cmds.button("buildBtn", label="Build & Next Cut", 
               backgroundColor=colors['accent'], 
               height=28,
               command=lambda *x: handle_build())
    
    cmds.separator(height=3)
    
    cmds.button("bakeBtn", label="End Recording", 
               backgroundColor=colors['warning'], 
               height=28,
               command=lambda *x: handle_bake())
    
    cmds.separator(height=3)
    
    # Toggle locator visibility button (Live mode only)
    cmds.button("locatorBtn", label="Toggle Locators", 
               backgroundColor=[0.5, 0.5, 0.5], 
               height=22,
               visible=False,  # Hidden initially (Fast mode default)
               annotation="Show/hide Live mode locators",
               command=lambda *x: toggle_locator_visibility())
    
    cmds.separator(height=3)
    
    # Rebuild button (initially hidden)
    cmds.button("rebuildBtn", label="Rebuild Curves", 
               backgroundColor=[0.6, 0.5, 0.3], 
               height=25,
               visible=False,
               command=lambda *x: fast_rebuild())
    
    cmds.separator(height=8)
    
    # Show window and set initial mode to Fast
    cmds.showWindow(win)
    set_mode("Fast")

def handle_record():
    """
    Handle record button based on current mode.
    """
    if CURRENT_MODE == "Live":
        live_record()
    else:
        fast_record()

def handle_build():
    """
    Handle build button based on current mode.
    """
    if CURRENT_MODE == "Live":
        live_build()
    else:
        fast_build()

def handle_bake():
    """
    Handle bake button based on current mode.
    """
    if CURRENT_MODE == "Live":
        live_bake()
    else:
        fast_end()

def show_help_popup():
    """
    Show help information popup.
    """
    help_text = """UNIFIED HULL CUTTER

What this script does:
Creates convex hull curves from cut vertices with two modes:

FAST MODE (Default):
- Quick static curve creation
- Streamlined workflow for multiple cuts
- Auto-prepares next cut after each build
- Rebuild curves for smoother results
- No live connections for better performance

LIVE MODE:
- Dynamic curves that update when objects move
- Multiple sessions supported
- Auto-update functionality
- Bake to static when finished

How it works:
1. Choose Fast or Live mode
2. Select meshes and start recording
3. Multi-Cut tool opens automatically
4. Make cuts, then build hull
5. Repeat for more cuts
6. End/bake when finished

FAST MODE ADVANTAGE:
- Fastest workflow for multiple cuts
- Best performance, no live connections

LIVE MODE ADVANTAGE:
- Curves update automatically when objects move

Created by ameneu and AI
July 2025 - Version: n01_001"""
    
    result = cmds.confirmDialog(
        title="Hull Cutter Help",
        message=help_text,
        button=["OK"],
        defaultButton="OK",
        cancelButton="OK",
        dismissString="OK"
    )

def show_ui():
    """
    Convenience function to show the unified hull cutter UI.
    
    :return: None
    """
    create_ui()

# Auto-executable line
if __name__ == "__main__":
    show_ui()


# ── Callable entry point ──────────────────────────────────────────────────
show = show_ui  # alias — call: import ab_hullCutter_v01; ab_hullCutter_v01.show()
