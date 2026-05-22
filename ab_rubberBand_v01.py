#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_rubberBand_v01.py  (was ab_RubberBand)
"""
RubberBand Maya Script
======================

A unified convex hull curve creator with automatic workflow and non-destructive editing.
Creates working copies of selected meshes while keeping originals intact.

Features:
- Live Mode: Dynamic curves that update automatically when objects move
- Fast Mode: Quick static curve creation with streamlined workflow
- Non-destructive: Works on copies, keeps originals untouched
- Automatic curve building after cuts are detected
- Compact UI with automatic workflow
- Smart session management and conflict prevention
- Intelligent curve rebuilding based on size analysis

Usage:
    Run the script in Maya's Script Editor or save as .py file and import.

Requirements:
    * Maya 2017+ (for Multi-Cut tool support)
    * Maya commands and mel

Examples:
    .. code-block:: python
        
        import rubberband
        rubberband.show_ui()

Notes:
    Script created by ameneu and Claude Sonnet 4
    Date: 2025-08-21
    Version: v04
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

# Working Copy Management
WORKING_COPIES = []  # List of working copy mesh names
ORIGINAL_MESHES = []  # List of original mesh names
MESH_CHANGE_JOBS = []  # List of scriptJob IDs monitoring mesh changes
AUTO_BUILD_ENABLED = False
WORKING_LAYER = None  # Layer for working copies

# ---------- Working Copy Management ----------

def create_working_copies(original_meshes):
    """
    Create working copies of selected meshes and hide originals.
    
    :param list original_meshes: List of original mesh names
    :return: List of working copy names
    :rtype: list
    """
    global WORKING_COPIES, ORIGINAL_MESHES, WORKING_LAYER
    
    # Check if working copies already exist
    existing_working_copies = []
    for mesh in original_meshes:
        potential_working_copy = mesh + "_RubberBand_Work"
        if cmds.objExists(potential_working_copy):
            existing_working_copies.append(potential_working_copy)
    
    if existing_working_copies:
        result = cmds.confirmDialog(
            title="Working Copies Already Exist",
            message="RubberBand working copies already exist for some selected objects:\n\n{}\n\nWhat would you like to do?".format(
                "\n".join(existing_working_copies)
            ),
            button=["Use Existing", "Delete and Recreate", "Cancel"],
            defaultButton="Use Existing",
            cancelButton="Cancel",
            dismissString="Cancel"
        )
        
        if result == "Cancel":
            return []
        elif result == "Delete and Recreate":
            # Clean up existing working copies first
            cleanup_working_copies()
        elif result == "Use Existing":
            # Use existing working copies
            WORKING_COPIES = existing_working_copies
            ORIGINAL_MESHES = list(original_meshes)
            
            # Make sure originals are hidden and constraints exist
            for i, mesh in enumerate(original_meshes):
                working_copy = existing_working_copies[i] if i < len(existing_working_copies) else None
                if working_copy and cmds.objExists(working_copy):
                    try:
                        # Hide original
                        cmds.setAttr(mesh + ".visibility", 0)
                        
                        # Check/create constraint
                        create_transform_constraint(working_copy, mesh)
                        
                        print("[RubberBand] Using existing working copy: {}".format(working_copy))
                    except Exception as e:
                        cmds.warning("Failed to setup existing working copy {}: {}".format(working_copy, str(e)))
            
            return WORKING_COPIES
    
    WORKING_COPIES = []
    ORIGINAL_MESHES = list(original_meshes)
    
    # Create or get working layer
    layer_name = "RubberBand_Working_Layer"
    if not cmds.objExists(layer_name):
        WORKING_LAYER = cmds.createDisplayLayer(name=layer_name, empty=True)
    else:
        WORKING_LAYER = layer_name
    
    for mesh in original_meshes:
        try:
            # Create duplicate with proper naming
            working_copy = cmds.duplicate(mesh, name=mesh + "_RubberBand_Work")[0]
            WORKING_COPIES.append(working_copy)
            
            # Add to working layer
            cmds.editDisplayLayerMembers(WORKING_LAYER, working_copy)
            
            # Hide original mesh
            cmds.setAttr(mesh + ".visibility", 0)
            
            # Create constraint so original follows working copy transforms
            create_transform_constraint(working_copy, mesh)
            
            print("[RubberBand] Created working copy: {} (original hidden and constrained)".format(working_copy))
            
        except Exception as e:
            cmds.warning("Failed to create working copy for {}: {}".format(mesh, str(e)))
    
    return WORKING_COPIES

def create_transform_constraint(driver, driven):
    """
    Create a constraint so the driven object follows the driver object's transforms.
    
    :param str driver: The object that drives the constraint (working copy)
    :param str driven: The object that is driven by the constraint (original)
    """
    try:
        # Check if constraint already exists
        existing_constraints = cmds.listConnections(driven, type='parentConstraint')
        if existing_constraints:
            for constraint in existing_constraints:
                # Check if this constraint is already from our driver
                targets = cmds.parentConstraint(constraint, query=True, targetList=True)
                if targets and driver in targets:
                    print("[RubberBand] Transform constraint already exists: {} -> {}".format(driver, driven))
                    return constraint
        
        # Create parent constraint to make original follow working copy transforms
        constraint = cmds.parentConstraint(driver, driven, maintainOffset=False)[0]
        print("[RubberBand] Created transform constraint: {} -> {}".format(driver, driven))
        return constraint
        
    except Exception as e:
        cmds.warning("Failed to create transform constraint for {}: {}".format(driven, str(e)))
        return None

def hide_working_copies():
    """
    Hide working copies in layer instead of deleting them (for Live mode).
    """
    global WORKING_LAYER
    
    if WORKING_LAYER and cmds.objExists(WORKING_LAYER):
        try:
            cmds.setAttr(WORKING_LAYER + ".visibility", 0)
            print("[RubberBand] Working copies hidden in layer (live connections preserved)")
        except Exception as e:
            cmds.warning("Failed to hide working layer: {}".format(str(e)))

def cleanup_working_copies():
    """
    Remove working copies and unhide original meshes.
    """
    global WORKING_COPIES, ORIGINAL_MESHES, MESH_CHANGE_JOBS, WORKING_LAYER
    
    # Kill all mesh monitoring jobs
    for job_id in MESH_CHANGE_JOBS:
        try:
            cmds.scriptJob(kill=job_id, force=True)
        except:
            pass
    MESH_CHANGE_JOBS = []
    
    # Remove constraints and delete working copies
    for i, working_copy in enumerate(WORKING_COPIES):
        if cmds.objExists(working_copy):
            try:
                # Remove constraints from corresponding original mesh
                if i < len(ORIGINAL_MESHES):
                    original_mesh = ORIGINAL_MESHES[i]
                    remove_transform_constraints(original_mesh)
                
                cmds.delete(working_copy)
                print("[RubberBand] Removed working copy: {}".format(working_copy))
            except Exception as e:
                cmds.warning("Failed to delete working copy {}: {}".format(working_copy, str(e)))
    
    # Delete working layer if it exists
    if WORKING_LAYER and cmds.objExists(WORKING_LAYER):
        try:
            cmds.delete(WORKING_LAYER)
            print("[RubberBand] Removed working layer")
        except:
            pass
    
    # Unhide original meshes
    for original_mesh in ORIGINAL_MESHES:
        if cmds.objExists(original_mesh):
            try:
                cmds.setAttr(original_mesh + ".visibility", 1)
                print("[RubberBand] Restored original: {}".format(original_mesh))
            except Exception as e:
                cmds.warning("Failed to unhide original {}: {}".format(original_mesh, str(e)))
    
    WORKING_COPIES = []
    ORIGINAL_MESHES = []
    WORKING_LAYER = None
    
    print("[RubberBand] Cleanup complete - originals restored")

def remove_transform_constraints(target_object):
    """
    Remove transform constraints from the target object.
    
    :param str target_object: The object to remove constraints from
    """
    try:
        # Find and delete parent constraints
        constraints = cmds.listConnections(target_object, type='parentConstraint')
        if constraints:
            for constraint in constraints:
                if cmds.objExists(constraint):
                    cmds.delete(constraint)
                    print("[RubberBand] Removed constraint: {}".format(constraint))
    except Exception as e:
        cmds.warning("Failed to remove constraints from {}: {}".format(target_object, str(e)))

def setup_auto_build_monitoring():
    """
    Set up automatic curve building when cuts are detected.
    """
    global MESH_CHANGE_JOBS, AUTO_BUILD_ENABLED
    
    # Kill existing jobs
    for job_id in MESH_CHANGE_JOBS:
        try:
            cmds.scriptJob(kill=job_id, force=True)
        except:
            pass
    MESH_CHANGE_JOBS = []
    
    if not WORKING_COPIES:
        return
    
    AUTO_BUILD_ENABLED = True
    
    # Set up mesh change monitoring for each working copy
    for working_copy in WORKING_COPIES:
        shapes = cmds.listRelatives(working_copy, shapes=True, type='mesh', noIntermediate=True)
        if shapes:
            try:
                # Monitor outMesh attribute changes
                job_id = cmds.scriptJob(
                    attributeChange=[shapes[0] + ".outMesh", auto_build_on_change],
                    killWithScene=True
                )
                MESH_CHANGE_JOBS.append(job_id)
                print("[RubberBand] Monitoring changes on: {}".format(working_copy))
            except Exception as e:
                cmds.warning("Failed to setup monitoring for {}: {}".format(working_copy, str(e)))

def auto_build_on_change():
    """
    Automatically build curve when mesh changes are detected.
    """
    global AUTO_BUILD_ENABLED
    
    if not AUTO_BUILD_ENABLED:
        return
    
    # Use a simple approach without evalDeferred to avoid import issues
    delayed_auto_build()

def delayed_auto_build():
    """
    Delayed auto-build function to ensure cuts are complete.
    """
    global AUTO_BUILD_ENABLED
    
    if not AUTO_BUILD_ENABLED:
        return
    
    # Temporarily disable monitoring to prevent recursion
    AUTO_BUILD_ENABLED = False
    
    try:
        # Build curve based on current mode
        if CURRENT_MODE == "Live":
            live_auto_build()
        else:
            fast_auto_build()
    except Exception as e:
        cmds.warning("Auto-build failed: {}".format(str(e)))
    finally:
        # Re-enable monitoring immediately since we removed the delay
        AUTO_BUILD_ENABLED = True

def enable_auto_build():
    """
    Re-enable auto-build monitoring.
    """
    global AUTO_BUILD_ENABLED
    AUTO_BUILD_ENABLED = True

# ---------- Mode Management ----------

def set_mode(mode):
    """
    Set the current operation mode.
    
    :param str mode: Either "Live" or "Fast"
    """
    global CURRENT_MODE
    CURRENT_MODE = mode
    update_ui_for_mode()
    print("[RubberBand] Mode set to: {}".format(mode))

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
    if not cmds.window("rubberBandWin", exists=True):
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
        if cmds.button("startBtn", exists=True):
            cmds.button("startBtn", edit=True, label="Start Cutting (Live)")
        if cmds.button("finishBtn", exists=True):
            cmds.button("finishBtn", edit=True, label="Finish (Keep Live)")
        if cmds.button("bakeBtn", exists=True):
            # Show bake button only if live sessions exist and not currently recording
            show_bake = len(LIVE_CUT_SESSIONS) > 0 and not LIVE_ORIGINAL_VERTS
            cmds.button("bakeBtn", edit=True, visible=show_bake)
        if cmds.button("rebuildBtn", exists=True):
            cmds.button("rebuildBtn", edit=True, visible=False)
    else:
        # Fast mode buttons
        if cmds.button("startBtn", exists=True):
            cmds.button("startBtn", edit=True, label="Start Cutting (Fast)")
        if cmds.button("finishBtn", exists=True):
            cmds.button("finishBtn", edit=True, label="Finish (Clean)")
        if cmds.button("bakeBtn", exists=True):
            cmds.button("bakeBtn", edit=True, visible=False)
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

def live_start_cutting():
    """
    Start live cutting mode with working copies.
    """
    global LIVE_ORIGINAL_VERTS, LIVE_CURRENT_SESSION_ID
    
    # Check if working copies already exist from previous session
    if WORKING_COPIES or LIVE_CUT_SESSIONS:
        cmds.confirmDialog(
            title="Active Session Detected",
            message="RubberBand is already active with working copies or live curves.\n\nPlease 'Finish' and 'Bake and Clean' the current session before starting a new one.",
            button=["OK"],
            defaultButton="OK"
        )
        cmds.warning("[RubberBand] Cannot start new session - please finish and bake current work first.")
        return
    
    selected_meshes = cmds.ls(sl=True, type='transform')
    if not selected_meshes:
        cmds.warning("Please select at least one mesh object before starting.")
        return
    
    # Create working copies and hide originals
    working_copies = create_working_copies(selected_meshes)
    if not working_copies:
        cmds.warning("Failed to create working copies.")
        return
    
    LIVE_CURRENT_SESSION_ID += 1
    LIVE_ORIGINAL_VERTS = {}
    
    # Record vertex positions from working copies
    for mesh in working_copies:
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
    
    # Setup automatic monitoring
    setup_auto_build_monitoring()
    
    # Go to Multi-Cut tool
    cmds.select(working_copies)
    update_status_display()
    
    try:
        mel.eval('setToolTo nexMultiCutCtx1;')
        print("[RubberBand] Live Session {} started! Make cuts - curves will build automatically.".format(LIVE_CURRENT_SESSION_ID))
    except Exception as e:
        cmds.warning("Failed to activate Multi-Cut tool: {}".format(str(e)))

def live_auto_build():
    """
    Automatically build live curve when cuts are detected.
    """
    global LIVE_CUT_SESSIONS, LIVE_ORIGINAL_VERTS, LIVE_CURRENT_SESSION_ID
    
    if not LIVE_ORIGINAL_VERTS:
        return
    
    print("[RubberBand] Auto-building Live Hull for Session {}...".format(LIVE_CURRENT_SESSION_ID))
    
    cut_vertex_data = live_get_cut_vertices()
    if len(cut_vertex_data) < 3:
        print("[RubberBand] Not enough cut vertices yet: {}".format(len(cut_vertex_data)))
        return

    hull_data = live_calculate_hull(cut_vertex_data)
    if not hull_data:
        print("[RubberBand] Hull calculation incomplete")
        return

    hull_locators = live_create_locators(hull_data)
    if not hull_locators:
        print("[RubberBand] Locator creation failed")
        return

    curve_name = live_create_curve(hull_locators)
    if not curve_name:
        print("[RubberBand] Curve creation failed")
        return

    session_data = {
        'session_id': LIVE_CURRENT_SESSION_ID,
        'curve': curve_name,
        'locators': hull_locators,
        'original_verts': dict(LIVE_ORIGINAL_VERTS)
    }
    LIVE_CUT_SESSIONS.append(session_data)
    
    live_setup_auto_update()
    
    print("[RubberBand] ✓ Live Hull created! Session {}, total active: {}".format(
        LIVE_CURRENT_SESSION_ID, len(LIVE_CUT_SESSIONS)))
    
    # Update baseline vertices for next cut
    for mesh in WORKING_COPIES:
        shapes = cmds.listRelatives(mesh, shapes=True, type='mesh', noIntermediate=True)
        if shapes:
            try:
                vs = cmds.ls(shapes[0] + ".vtx[*]", fl=True)
                LIVE_ORIGINAL_VERTS[mesh] = [cmds.pointPosition(v, world=True) for v in vs]
            except Exception as e:
                cmds.warning("Failed to update vertices for {}: {}".format(mesh, str(e)))
    
    # Increment session ID for next session
    LIVE_CURRENT_SESSION_ID += 1
    
    # Continue with Multi-Cut tool for next cut
    try:
        cmds.select(WORKING_COPIES)
        mel.eval('setToolTo nexMultiCutCtx1;')
        print("[RubberBand] → Ready for Live Session {} - Continue cutting".format(LIVE_CURRENT_SESSION_ID))
    except Exception as e:
        try:
            cmds.selectMode(object=True)
            mel.eval('setToolTo $gSelect;')
            if WORKING_COPIES:
                cmds.select(WORKING_COPIES)
        except:
            pass
    
    update_status_display()

def live_get_cut_vertices():
    """
    Get all cut vertices for live mode from working copies.
    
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
            locator_name = "rubberLoc_S{}_{}".format(LIVE_CURRENT_SESSION_ID, i)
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
        
        curve_name = "rubberBand_Live_S{}".format(LIVE_CURRENT_SESSION_ID)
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
        print("[RubberBand] Live auto-update enabled for {} session(s).".format(len(LIVE_CUT_SESSIONS)))
    except Exception as e:
        cmds.warning("Failed to setup auto-update: {}".format(str(e)))

def live_check_update():
    """
    Check for live hull updates.
    """
    # Simplified update check for compact version
    pass

def live_finish():
    """
    Finish live mode - just exit multi-cut tool and go to object mode.
    Keep everything else intact (working copies, live connections, etc.)
    """
    global AUTO_BUILD_ENABLED, MESH_CHANGE_JOBS, LIVE_ORIGINAL_VERTS
    
    # Stop auto-building to prevent new curves during tool switch
    AUTO_BUILD_ENABLED = False
    
    # Kill mesh change monitoring jobs to stop automatic curve creation
    for job_id in MESH_CHANGE_JOBS:
        try:
            cmds.scriptJob(kill=job_id, force=True)
        except:
            pass
    MESH_CHANGE_JOBS = []
    
    # Exit cutting tool and go to object mode - this is the main goal
    try:
        cmds.selectMode(object=True)
        mel.eval('setToolTo $gSelect;')
        cmds.select(clear=True)
        print("[RubberBand] Exited cutting mode - live curves remain active")
    except Exception as e:
        cmds.warning("Failed to exit cutting tool: {}".format(str(e)))
    
    # Reset cutting session state (but keep live sessions and working copies)
    LIVE_ORIGINAL_VERTS = {}
    
    # Update UI
    update_status_display()
    update_main_buttons()

def live_bake_and_clean():
    """
    Bake all live curves and fully clean up:
    - Remove connections between locators and curves
    - Delete working copies and any layers created
    - Restore original meshes to visible state
    - Keep the baked static curves
    """
    global LIVE_CUT_SESSIONS, LIVE_AUTO_UPDATE_JOB, WORKING_COPIES, ORIGINAL_MESHES, WORKING_LAYER
    
    # Kill auto-update job if running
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
    
    # Collect all locators from all sessions
    for session in LIVE_CUT_SESSIONS:
        all_locators.extend(session.get('locators', []))
    
    # Process each session: disconnect curves and keep track of baked curves
    for session in LIVE_CUT_SESSIONS:
        try:
            curve = session['curve']
            locators = session['locators']
            
            if cmds.objExists(curve):
                # Disconnect all live connections from locators to curve
                for i, locator in enumerate(locators):
                    if cmds.objExists(locator):
                        try:
                            locator_full_path = cmds.ls(locator, long=True)[0]
                            # Remove the live connections
                            cmds.disconnectAttr(locator_full_path + '.worldPosition[0].worldPositionX', 
                                              curve + '.controlPoints[{}].xValue'.format(i))
                            cmds.disconnectAttr(locator_full_path + '.worldPosition[0].worldPositionY', 
                                              curve + '.controlPoints[{}].yValue'.format(i))
                            cmds.disconnectAttr(locator_full_path + '.worldPosition[0].worldPositionZ', 
                                              curve + '.controlPoints[{}].zValue'.format(i))
                        except:
                            pass  # Connection might not exist
                
                curves_kept.append(curve)
                baked_count += 1
        except Exception as e:
            cmds.warning("Failed to bake session: {}".format(str(e)))
    
    # Delete all locators (they're no longer needed)
    for locator in all_locators:
        if cmds.objExists(locator):
            try:
                cmds.delete(locator)
            except:
                pass
    
    # Delete working copies and remove constraints
    for i, working_copy in enumerate(WORKING_COPIES):
        if cmds.objExists(working_copy):
            try:
                # Remove constraints from corresponding original mesh
                if i < len(ORIGINAL_MESHES):
                    original_mesh = ORIGINAL_MESHES[i]
                    remove_transform_constraints(original_mesh)
                
                cmds.delete(working_copy)
                print("[RubberBand] Deleted working copy: {}".format(working_copy))
            except Exception as e:
                cmds.warning("Failed to delete working copy {}: {}".format(working_copy, str(e)))
    
    # Delete the working layer if it exists
    if WORKING_LAYER and cmds.objExists(WORKING_LAYER):
        try:
            cmds.delete(WORKING_LAYER)
            print("[RubberBand] Deleted working layer")
        except Exception as e:
            cmds.warning("Failed to delete working layer: {}".format(str(e)))
    
    # Restore original meshes to visible state
    for original_mesh in ORIGINAL_MESHES:
        if cmds.objExists(original_mesh):
            try:
                cmds.setAttr(original_mesh + ".visibility", 1)
                print("[RubberBand] Restored original mesh: {}".format(original_mesh))
            except Exception as e:
                cmds.warning("Failed to restore original {}: {}".format(original_mesh, str(e)))
    
    # Clear all state
    LIVE_CUT_SESSIONS = []
    WORKING_COPIES = []
    ORIGINAL_MESHES = []
    WORKING_LAYER = None
    
    # Reset Live mode state completely
    global LIVE_ORIGINAL_VERTS, LIVE_CURRENT_SESSION_ID, LIVE_LAST_LOCATOR_POSITIONS
    LIVE_ORIGINAL_VERTS = {}
    LIVE_CURRENT_SESSION_ID = 0
    LIVE_LAST_LOCATOR_POSITIONS = {}
    
    # Select the baked curves for user convenience
    if curves_kept:
        cmds.select(curves_kept)
    
    print("[RubberBand] Successfully baked {} curves and cleaned up all working data.".format(baked_count))
    print("[RubberBand] Original meshes restored, live connections removed.")
    
    # Update UI
    update_status_display()
    update_main_buttons()

def get_live_status():
    """
    Get live mode status.
    
    :return: Status string
    :rtype: str
    """
    if LIVE_CUT_SESSIONS and not LIVE_ORIGINAL_VERTS:
        return "{} live curves active - Use 'Bake and Clean' to finalize".format(len(LIVE_CUT_SESSIONS))
    elif not LIVE_CUT_SESSIONS and not LIVE_ORIGINAL_VERTS:
        return "Ready - Select meshes and start cutting"
    elif LIVE_ORIGINAL_VERTS:
        return "Live Session {} active - Cuts auto-build curves".format(LIVE_CURRENT_SESSION_ID)
    else:
        return "Ready - Select meshes and start cutting"

# ---------- Fast Mode Functions ----------

def fast_start_cutting():
    """
    Start fast cutting mode with working copies.
    """
    global FAST_ORIGINAL_VERTS, FAST_SELECTED_MESHES, FAST_CUT_COUNTER, FAST_RECORDING_ACTIVE, FAST_CREATED_CURVES
    
    # Check if working copies already exist from previous session
    if WORKING_COPIES or FAST_RECORDING_ACTIVE or FAST_CREATED_CURVES:
        cmds.confirmDialog(
            title="Active Session Detected", 
            message="RubberBand is already active with working copies or created curves.\n\nPlease 'Finish' the current session before starting a new one.",
            button=["OK"],
            defaultButton="OK"
        )
        cmds.warning("[RubberBand] Cannot start new session - please finish current work first.")
        return
    
    selected_meshes = cmds.ls(sl=True, type='transform')
    if not selected_meshes:
        cmds.warning("Please select at least one mesh object before starting.")
        return
    
    # Create working copies and hide originals
    working_copies = create_working_copies(selected_meshes)
    if not working_copies:
        cmds.warning("Failed to create working copies.")
        return
    
    FAST_ORIGINAL_VERTS = {}
    FAST_SELECTED_MESHES = working_copies  # Use working copies instead of originals
    FAST_CREATED_CURVES = []
    
    # Record vertex positions from working copies
    for mesh in working_copies:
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
    
    # Setup automatic monitoring
    setup_auto_build_monitoring()
    
    # Go to Multi-Cut tool
    cmds.select(working_copies)
    update_status_display()
    update_main_buttons()
    
    try:
        mel.eval('setToolTo nexMultiCutCtx1;')
        print("[RubberBand] Fast cutting started! Cut #{} ready - curves will build automatically.".format(FAST_CUT_COUNTER))
    except Exception as e:
        cmds.warning("Failed to activate Multi-Cut tool: {}".format(str(e)))

def fast_auto_build():
    """
    Automatically create hull curve and prepare for next cut.
    """
    global FAST_CUT_COUNTER
    
    if not FAST_RECORDING_ACTIVE:
        return
    
    print("[RubberBand] Auto-building fast hull curve #{}...".format(FAST_CUT_COUNTER))
    
    cut_vertices = fast_get_cut_vertices()
    if len(cut_vertices) < 3:
        print("[RubberBand] Not enough cut vertices yet: {}".format(len(cut_vertices)))
        return
    
    hull_positions = fast_calculate_hull(cut_vertices)
    if not hull_positions:
        print("[RubberBand] Hull calculation incomplete")
        return
    
    curve_name = fast_create_curve(hull_positions)
    if not curve_name:
        print("[RubberBand] Curve creation failed")
        return
    
    print("[RubberBand] Created fast hull: {}".format(curve_name))
    FAST_CUT_COUNTER += 1
    
    # Update baseline vertices for next cut
    fast_update_baseline()
    
    # Continue with Multi-Cut tool for next cut
    try:
        cmds.select(FAST_SELECTED_MESHES)
        mel.eval('setToolTo nexMultiCutCtx1;')
        print("[RubberBand] → Ready for Cut #{} - Continue cutting".format(FAST_CUT_COUNTER))
    except Exception as e:
        try:
            cmds.selectMode(object=True)
            mel.eval('setToolTo $gSelect;')
            if FAST_SELECTED_MESHES:
                cmds.select(FAST_SELECTED_MESHES)
        except:
            pass
    
    update_status_display()
    update_main_buttons()

def fast_get_cut_vertices():
    """
    Get cut vertices for fast mode from working copies.
    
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
        curve_name = "rubberBand_Fast_{}".format(FAST_CUT_COUNTER)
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

def fast_finish():
    """
    Finish fast mode - clean up everything.
    """
    global FAST_RECORDING_ACTIVE, AUTO_BUILD_ENABLED, FAST_ORIGINAL_VERTS, FAST_SELECTED_MESHES, FAST_CUT_COUNTER
    
    if not FAST_RECORDING_ACTIVE:
        return
    
    FAST_RECORDING_ACTIVE = False
    AUTO_BUILD_ENABLED = False
    
    try:
        cmds.selectMode(object=True)
        mel.eval('setToolTo $gSelect;')
    except:
        cmds.select(clear=True)
    
    # Clean up working copies and restore originals
    cleanup_working_copies()
    
    # Reset Fast mode state for clean restart
    FAST_ORIGINAL_VERTS = {}
    FAST_SELECTED_MESHES = []
    FAST_CUT_COUNTER = 1
    
    update_status_display()
    update_main_buttons()
    
    print("[RubberBand] Fast cutting finished. Created {} curves.".format(len(FAST_CREATED_CURVES)))
    print("[RubberBand] Use 'Rebuild Curves' or clear curves manually before starting a new session.")

def fast_rebuild():
    """
    Rebuild all fast curves with intelligently calculated CV count based on curve size.
    """
    if not FAST_CREATED_CURVES:
        cmds.warning("No curves to rebuild.")
        return
    
    rebuilt_count = 0
    
    for curve in FAST_CREATED_CURVES:
        if cmds.objExists(curve):
            try:
                # Calculate optimal CV count based on curve characteristics
                optimal_cvs = calculate_optimal_cv_count(curve)
                
                cmds.rebuildCurve(curve,
                                constructionHistory=False,
                                replaceOriginal=True,
                                rebuildType=0,
                                endKnots=1,
                                keepRange=0,
                                keepControlPoints=False,
                                keepEndPoints=True,
                                keepTangents=False,
                                spans=optimal_cvs-3,  # spans = cvs - degree
                                degree=3)
                
                print("[RubberBand] Rebuilt {} with {} CVs (was linear)".format(curve, optimal_cvs))
                rebuilt_count += 1
                
            except Exception as e:
                cmds.warning("Failed to rebuild {}: {}".format(curve, str(e)))
    
    existing_curves = [c for c in FAST_CREATED_CURVES if cmds.objExists(c)]
    if existing_curves:
        cmds.select(existing_curves)
    
    print("[RubberBand] Rebuilt {} curves with intelligent CV distribution.".format(rebuilt_count))

def calculate_optimal_cv_count(curve):
    """
    Calculate optimal CV count based on curve length and complexity.
    
    :param str curve: Curve name
    :return: Optimal number of CVs
    :rtype: int
    """
    try:
        # Get curve length
        curve_info = cmds.arclen(curve, constructionHistory=False)
        curve_length = curve_info if isinstance(curve_info, (int, float)) else 10.0
        
        # Get current CV count
        current_cvs = len(cmds.ls(curve + ".cv[*]", fl=True))
        
        # Calculate optimal CVs based on curve length
        # Rule: 1 CV per unit length, with sensible min/max bounds
        length_based_cvs = max(6, min(16, int(curve_length * 0.8)))
        
        # Don't go crazy - reasonable increase from current
        if current_cvs > 3:
            # If already has some CVs, moderate increase
            max_increase = current_cvs + 4
            optimal_cvs = min(length_based_cvs, max_increase)
        else:
            # If very few CVs, use length-based calculation
            optimal_cvs = length_based_cvs
        
        # Ensure minimum for smooth curves but cap maximum
        optimal_cvs = max(6, min(optimal_cvs, 16))
        
        print("[RubberBand] Curve {} - Length: {:.1f}, Current CVs: {}, Optimal CVs: {}".format(
            curve, curve_length, current_cvs, optimal_cvs))
        
        return optimal_cvs
        
    except Exception as e:
        cmds.warning("Failed to calculate optimal CVs for {}: {}".format(curve, str(e)))
        # Fallback to conservative default
        return 8

def get_fast_status():
    """
    Get fast mode status.
    
    :return: Status string
    :rtype: str
    """
    if not FAST_RECORDING_ACTIVE and FAST_CREATED_CURVES:
        return "Fast session complete - {} curves created".format(len(FAST_CREATED_CURVES))
    elif not FAST_RECORDING_ACTIVE:
        return "Ready - Select meshes and start cutting"
    else:
        return "Fast cutting - Cut #{} ready".format(FAST_CUT_COUNTER)

# ---------- UI Functions ----------

def create_ui():
    """
    Create the RubberBand user interface using compact style.
    """
    win = "rubberBandWin"
    if cmds.window(win, exists=True):
        cmds.deleteUI(win)
    
    # Use compact window size - slightly taller for new button
    cmds.window(win, title="RubberBand v04", widthHeight=(200, 260))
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
    
    # Header with info icon
    cmds.separator(height=6, style="none")
    
    header_layout = cmds.rowLayout(numberOfColumns=3, columnWidth3=(20, 140, 20), height=25)
    cmds.text(label="", width=20)  # Spacer
    
    title_label = cmds.text(label="RubberBand", align="center", font="fixedWidthFont")
    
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
    
    # Status display
    cmds.text("statusText", label="Status: Ready", align="center", font="boldLabelFont")
    cmds.separator(height=6)
    
    # Main action buttons
    cmds.button("startBtn", label="Start Cutting (Fast)", 
               backgroundColor=colors['success'], 
               height=28,
               command=lambda *x: handle_start_cutting())
    
    cmds.separator(height=3)
    
    cmds.button("finishBtn", label="Finish (Clean)", 
               backgroundColor=colors['warning'], 
               height=28,
               command=lambda *x: handle_finish())
    
    cmds.separator(height=3)
    
    # Bake and Clean button (Live mode only, after finishing)
    cmds.button("bakeBtn", label="Bake and Clean", 
               backgroundColor=colors['danger'], 
               height=25,
               visible=False,  # Hidden initially
               annotation="Disconnect live curves and clean up working copies",
               command=lambda *x: live_bake_and_clean())
    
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

def handle_start_cutting():
    """
    Handle start cutting button based on current mode.
    """
    if CURRENT_MODE == "Live":
        live_start_cutting()
    else:
        fast_start_cutting()

def handle_finish():
    """
    Handle finish button based on current mode.
    """
    if CURRENT_MODE == "Live":
        live_finish()
    else:
        fast_finish()

def show_help_popup():
    """
    Show help information popup.
    """
    help_text = """RUBBERBAND - NON-DESTRUCTIVE HULL CUTTER

What this script does:
Creates convex hull curves from cut vertices while keeping original meshes intact. Works on duplicated copies and automatically restores originals when finished.

FAST MODE (Default):
- Quick static curve creation
- Automatic curve building after cuts
- No live connections for best performance  
- Full cleanup when finished
- Smart curve rebuilding based on size analysis

LIVE MODE:
- Dynamic curves that update when objects move
- Automatic curve building after cuts
- Working copies hidden but kept for live connections
- "Bake and Clean" button for final cleanup

How it works:
1. Select original meshes
2. Choose Fast or Live mode
3. Click "Start Cutting" - creates working copies, hides originals
4. Multi-Cut tool opens automatically
5. Make cuts - curves build automatically after each cut
6. Repeat cutting as needed
7. Click "Finish" - exits cutting mode
8. LIVE ONLY: Click "Bake and Clean" to disconnect and clean up

KEY FEATURES:
✓ Non-destructive workflow
✓ Automatic curve building
✓ Original meshes never modified
✓ Originals follow working copy transforms
✓ Session conflict prevention
✓ Smart CV count calculation
✓ Automatic tool switching

Created by ameneu and AI
August 2025 - Version: v04"""
    
    result = cmds.confirmDialog(
        title="RubberBand Help",
        message=help_text,
        button=["OK"],
        defaultButton="OK",
        cancelButton="OK",
        dismissString="OK"
    )

def show_ui():
    """
    Convenience function to show the RubberBand UI.
    
    :return: None
    """
    create_ui()

# Auto-executable line
if __name__ == "__main__":
    show_ui()

# ── Callable entry point ──────────────────────────────────────────────────
show = show_ui  # alias — call: import ab_rubberBand_v01; ab_rubberBand_v01.show()
