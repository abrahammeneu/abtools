#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_flow_v05.py  (was ab_Flow_v05)
"""
ab_Flow - Interactive Edge Loop Flow Tool
==========================================

Advanced edge loop smoothing with live curve editing capabilities.
Based on David Belais' dbOCD (2006) with extensive enhancements.

This script provides multiple ways to create smooth, flowing edge loops:
- Classic smoothing with multiple curve and distribution types
- Live Silhouette Adjuster for interactive surface reshaping

Usage:
    Run the script in Maya's Script Editor or save as .py file and import.

Requirements:
    * Maya 2017+ (for PySide2 support)
    * PySide2 (included with Maya)

Examples:
    .. code-block:: python
        
        import ab_Flow
        ab_Flow.show_ui()

Notes:
    Script created by ameneu and Claude Sonnet 4.5
    Original MEL script by David Belais (2006)
    Date: 2025-02-05
    Version: n03_015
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

import maya.OpenMayaUI as omui
import maya.cmds as cmds
import maya.mel as mel


def maya_main_window():
    """Returns Maya main window as QWidget."""
    ptr = omui.MQtUtil.mainWindow()
    return wrapInstance(int(ptr), QtWidgets.QWidget)


def find_param_from_length(curve, target_length):
    """
    Find parameter on curve at a specific length.
    Replacement for non-existent MEL 'findParamFromLength' command.
    
    Args:
        curve (str): Curve name
        target_length (float): Target length along curve
        
    Returns:
        float: Parameter value at target length
    """
    # Get total curve length
    curve_shape = cmds.listRelatives(curve, shapes=True)[0] if cmds.listRelatives(curve, shapes=True) else curve
    total_length = cmds.arclen(curve_shape)
    
    # If target length is 0, return 0
    if target_length <= 0:
        return 0.0
    
    # If target length >= total length, return max parameter
    if target_length >= total_length:
        # Get max parameter value
        min_param = cmds.getAttr(f"{curve_shape}.minValue")
        max_param = cmds.getAttr(f"{curve_shape}.maxValue")
        return max_param
    
    # Binary search to find parameter at target length
    min_param = cmds.getAttr(f"{curve_shape}.minValue")
    max_param = cmds.getAttr(f"{curve_shape}.maxValue")
    
    tolerance = 0.0001
    max_iterations = 50
    
    for _ in range(max_iterations):
        mid_param = (min_param + max_param) / 2.0
        
        # Get length from start to mid_param
        # Create temporary curve from 0 to mid_param
        temp_curve = cmds.duplicateCurve(f"{curve_shape}.u[0:{mid_param}]", ch=False)[0]
        current_length = cmds.arclen(temp_curve)
        cmds.delete(temp_curve)
        
        # Check if we're close enough
        if abs(current_length - target_length) < tolerance:
            return mid_param
        
        # Adjust search range
        if current_length < target_length:
            min_param = mid_param
        else:
            max_param = mid_param
    
    # Return best approximation
    return (min_param + max_param) / 2.0


def show_viewport_message(message, duration=3000):
    """Show temporary message in Maya viewport."""
    try:
        cmds.inViewMessage(amg=message, pos='botCenter', fade=True, fst=duration, fontSize=16)
    except:
        print(f"dbOCD: {message}")


# ============================================================================
# HELPER FUNCTIONS - Direct MEL translation
# ============================================================================

def db_comp_id(comp_name):
    """
    Extract component ID from component name.
    Direct translation of MEL dbCompID.
    
    Args:
        comp_name (str): Component name (e.g., "pCube1.vtx[5]")
        
    Returns:
        int: Component ID number
    """
    # MEL: string $cut1[]=`stringToStringArray $compName "["`;
    cut1 = comp_name.split('[')
    # MEL: string $cut2=`substring $cut1[1] 1 (size($cut1[1])-1)`;
    cut2 = cut1[1][0:-1]  # Remove the ']'
    return int(cut2)


def db_placement_in_string_array(item, array):
    """
    Find item's index in array, or -1 if not found.
    Direct translation of MEL dbPlacementInStringArray.
    
    Args:
        item (str): Item to find
        array (list): Array to search in
        
    Returns:
        int: Index of item, or -1 if not found
    """
    # MEL: $array=`ls -fl $array`;
    array = cmds.ls(array, flatten=True) if array else []
    
    return_val = -1
    for i in range(len(array)):
        if array[i] == item:
            return_val = i
            break
    return return_val


def db_edge_distance(verts):
    """
    Calculate edge distance between two vertices.
    Direct translation of MEL dbEdgeDistance.
    
    Args:
        verts (list): List of exactly 2 vertices
        
    Returns:
        int: Number of edges between vertices
    """
    if not verts or len(verts) != 2:
        raise ValueError(f"db_edge_distance requires exactly 2 vertices, got {len(verts) if verts else 0}")
    
    # MEL: string $vertices[]={$verts[0]};
    vertices = [verts[0]]
    found = 0
    
    i = 0
    max_iterations = 10000  # Prevent infinite loops
    while found == 0 and i < max_iterations:
        # MEL: $vertEdges=`polyListComponentConversion -te $vertices`;
        vert_edges = cmds.polyListComponentConversion(vertices, toEdge=True)
        # MEL: $nextVertices=`polyListComponentConversion -tv $vertEdges`;
        next_vertices = cmds.polyListComponentConversion(vert_edges, toVertex=True)
        next_vertices = cmds.ls(next_vertices, flatten=True)
        
        # MEL: if(`dbPlacementInStringArray $verts[1] $nextVertices`!=-1)
        if db_placement_in_string_array(verts[1], next_vertices) != -1:
            return i + 1
        
        if len(next_vertices) == len(vertices):
            # Not expanding - vertices must not be connected
            raise RuntimeError(f"Vertices must be on the same mesh: {verts[0]} and {verts[1]}")
        
        vertices = next_vertices
        i += 1
    
    if i >= max_iterations:
        raise RuntimeError(f"Edge distance search exceeded maximum iterations - vertices may not be connected")
    
    return -1


def db_sort_by_distance(vert, verts):
    """
    Sort vertices by distance from given vertex.
    Direct translation of MEL dbSortByDistance.
    
    Args:
        vert (str): Reference vertex
        verts (list): Vertices to sort
        
    Returns:
        list: Sorted vertex list
    """
    # MEL: $verts=`stringArrayRemove {$vert} $verts`;
    verts_copy = [v for v in verts if v != vert]
    
    # MEL: string $ordered[];
    # In MEL, arrays auto-expand. Use dict to handle arbitrary distances
    ordered_dict = {}
    
    # MEL: $ordered[0]=$vert;
    ordered_dict[0] = vert
    
    # MEL: for($i=0;$i<(size($verts));$i++){
    for i in range(len(verts_copy)):
        # MEL: $edgeDistance=`dbEdgeDistance {$verts[$i],$vert}`;
        edge_distance = db_edge_distance([verts_copy[i], vert])
        # MEL: $ordered[$edgeDistance]=$verts[$i];
        ordered_dict[edge_distance] = verts_copy[i]
    
    # Convert dict to list with proper size
    if ordered_dict:
        max_dist = max(ordered_dict.keys())
        ordered = [""] * (max_dist + 1)
        for dist, v in ordered_dict.items():
            ordered[dist] = v
    else:
        ordered = []
    
    # MEL: $ordered=`stringArrayRemove {""} $ordered`;
    ordered = [v for v in ordered if v != ""]
    
    return ordered


def db_find_end_verts(verts):
    """
    Find two furthest vertices in list.
    Direct translation of MEL dbFindEndVerts.
    
    Args:
        verts (list): List of vertices
        
    Returns:
        list: [vert1, vert2] - two furthest vertices
    """
    # MEL: $verts=`ls -fl $verts`;
    verts = cmds.ls(verts, flatten=True)
    
    if not verts or len(verts) < 2:
        return []
    
    # MEL: int $currentDistance=0;
    current_distance = 0
    # MEL: string $endVerts[];
    end_verts = []
    
    # MEL: for($i=0;$i<size($verts);$i++){
    for i in range(len(verts)):
        # MEL: for($ii=$i+1;$ii<size($verts);$ii++){
        for ii in range(i + 1, len(verts)):
            try:
                # MEL: $edgeDistance=`dbEdgeDistance {$verts[$i],$verts[$ii]}`;
                edge_distance = db_edge_distance([verts[i], verts[ii]])
                # MEL: if($edgeDistance>$currentDistance){
                if edge_distance > current_distance:
                    current_distance = edge_distance
                    # MEL: $endVerts={$verts[$i],$verts[$ii]};
                    end_verts = [verts[i], verts[ii]]
            except (RuntimeError, ValueError) as e:
                # Some vertex pairs may not be connected - skip them
                continue
    
    return end_verts


def db_edge_loop_between_verts(verts):
    """
    Get edge loop between two vertices, sorted by distance.
    Direct translation of MEL dbEdgeLoopBetweenVerts.
    
    Args:
        verts (list): Exactly 2 vertices
        
    Returns:
        list: Ordered list of vertices in edge loop
    """
    # MEL: $verts=`ls -fl $verts`;
    verts = cmds.ls(verts, flatten=True)
    
    # MEL: string $obj[]=`ls -o $verts`;
    obj = cmds.ls(verts, objectsOnly=True)
    
    # MEL: int $edgeDistance=`dbEdgeDistance $verts`;
    edge_distance = db_edge_distance(verts)
    
    # MEL: string $edgesA[]=`polyListComponentConversion -te $verts[0]`;
    # MEL: $edgesA=`ls -fl $edgesA`;
    edges_a = cmds.polyListComponentConversion(verts[0], toEdge=True)
    edges_a = cmds.ls(edges_a, flatten=True)
    
    # MEL: string $edgesB[]=`polyListComponentConversion -te $verts[1]`;
    # MEL: $edgesB=`ls -fl $edgesB`;
    edges_b = cmds.polyListComponentConversion(verts[1], toEdge=True)
    edges_b = cmds.ls(edges_b, flatten=True)
    
    edge_loop = []
    
    # MEL: for($i=0;$i<size($edgesA);$i++){
    for i in range(len(edges_a)):
        cmds.select(clear=True)
        # MEL: $indexA=`dbCompID $edgesA[$i]`;
        index_a = db_comp_id(edges_a[i])
        
        # MEL: for($ii=0;$ii<size($edgesB);$ii++){
        for ii in range(len(edges_b)):
            # MEL: $indexB=`dbCompID $edgesB[$ii]`;
            index_b = db_comp_id(edges_b[ii])
            
            # MEL: polySelect -elp $indexA $indexB $obj[0];
            cmds.polySelect(obj[0], edgeLoopPath=(index_a, index_b))
            # MEL: polySelect -add -ebp $indexA $indexB $obj[0];
            cmds.polySelect(obj[0], edgeBorderPath=(index_a, index_b), add=True)
            
            # MEL: $sel=`ls -sl -fl`;
            sel = cmds.ls(selection=True, flatten=True)
            
            # MEL: if(size($sel)==$edgeDistance){
            if len(sel) == edge_distance:
                edge_loop = sel
                break
        
        if len(edge_loop) > 0:
            break
    
    # MEL: $edgeLoopVerts=`polyListComponentConversion -tv $edgeLoop`;
    # MEL: $edgeLoopVerts=`ls -fl $edgeLoopVerts`;
    edge_loop_verts = cmds.polyListComponentConversion(edge_loop, toVertex=True)
    edge_loop_verts = cmds.ls(edge_loop_verts, flatten=True)
    
    # MEL: return `dbSortByDistance $verts[0] $edgeLoopVerts`;
    return db_sort_by_distance(verts[0], edge_loop_verts)


def db_distribute_evenly_along_curve(vertices, curve):
    """
    Distribute vertices evenly along curve.
    Direct translation of MEL dbDistributeEvenlyAlongCurve.
    Modified to preserve first and last vertex positions.
    
    Args:
        vertices (list): Vertices to distribute
        curve (str): Curve name
    """
    # MEL: $vertices=`ls -fl $vertices`;
    vertices = cmds.ls(vertices, flatten=True)
    
    # Store original positions of endpoints
    first_vert_pos = cmds.xform(vertices[0], query=True, worldSpace=True, translation=True)
    last_vert_pos = cmds.xform(vertices[-1], query=True, worldSpace=True, translation=True)
    
    # MEL: float $vertNum=(size($vertices));
    vert_num = float(len(vertices))
    # MEL: float $fraction=1/($vertNum-1);
    fraction = 1.0 / (vert_num - 1.0)
    
    # MEL: for($i=0;$i<size($vertices);$i++){
    # Modified to skip first and last vertices
    for i in range(1, len(vertices) - 1):  # Skip first (0) and last
        # MEL: $curvePoint=`pointPosition ($curve+".u["+string($i*$fraction)+"]")`;
        param = i * fraction
        curve_point = cmds.pointPosition(f"{curve}.u[{param}]")
        # MEL: xform -ws -t $curvePoint[0] $curvePoint[1] $curvePoint[2] $vertices[$i];
        cmds.xform(vertices[i], worldSpace=True, translation=curve_point)
    
    # Restore original endpoint positions
    cmds.xform(vertices[0], worldSpace=True, translation=first_vert_pos)
    cmds.xform(vertices[-1], worldSpace=True, translation=last_vert_pos)


def db_distribute_by_chord_length_along_curve(vertices, curve):
    """
    Distribute vertices by chord length along curve.
    Direct translation of MEL dbDistributeByChordLengthAlongCurve.
    Modified to preserve first and last vertex positions.
    
    Args:
        vertices (list): Vertices to distribute
        curve (str): Curve name
    """
    # Store original positions of endpoints
    first_vert_pos = cmds.xform(vertices[0], query=True, worldSpace=True, translation=True)
    last_vert_pos = cmds.xform(vertices[-1], query=True, worldSpace=True, translation=True)
    
    # MEL: float $totalLength=0;
    total_length = 0.0
    # MEL: float $length[];
    length = []
    
    # MEL: for($i=1;$i<size($vertices);$i++){
    for i in range(1, len(vertices)):
        # MEL: $length[size($length)]=`dbEdgeDistanceBetweenVerts $vertices[$i-1] $vertices[$i]`;
        dist = db_edge_distance_between_verts(vertices[i-1], vertices[i])
        length.append(dist)
        # MEL: $totalLength=$totalLength+$length[$i-1];
        total_length += length[i-1]
    
    # Skip first vertex - keep it in original position
    # MEL: $curvePoint=`pointPosition ($curve+".u[0]")`;
    # MEL: xform -ws -t $curvePoint[0] $curvePoint[1] $curvePoint[2] $vertices[0];
    # SKIPPED - preserve original position
    
    # MEL: for($i=1;$i<size($vertices);$i++){
    # Modified to skip last vertex (vertices[-1])
    cumulative_length = 0.0
    for i in range(1, len(vertices) - 1):  # Stop before last vertex
        cumulative_length += length[i-1]
        # MEL: $parameterAtLength=`findParamFromLength -l ($totalLength*($length[$i-1]/$totalLength)) $curve`;
        # Note: findParamFromLength doesn't exist in Maya, using custom Python implementation
        param_at_length = find_param_from_length(curve, cumulative_length)
        
        # MEL: $curvePoint=`pointPosition ($curve+".u["+string($parameterAtLength)+"]")`;
        curve_point = cmds.pointPosition(f"{curve}.u[{param_at_length}]")
        # MEL: xform -ws -t $curvePoint[0] $curvePoint[1] $curvePoint[2] $vertices[$i];
        cmds.xform(vertices[i], worldSpace=True, translation=curve_point)
    
    # Restore original endpoint positions (in case curve doesn't match exactly)
    cmds.xform(vertices[0], worldSpace=True, translation=first_vert_pos)
    cmds.xform(vertices[-1], worldSpace=True, translation=last_vert_pos)


def db_edge_distance_between_verts(vert1, vert2):
    """
    Calculate distance between two vertices.
    Helper for chord length distribution.
    
    Args:
        vert1 (str): First vertex
        vert2 (str): Second vertex
        
    Returns:
        float: Distance between vertices
    """
    pos1 = cmds.xform(vert1, query=True, worldSpace=True, translation=True)
    pos2 = cmds.xform(vert2, query=True, worldSpace=True, translation=True)
    
    dx = pos2[0] - pos1[0]
    dy = pos2[1] - pos1[1]
    dz = pos2[2] - pos1[2]
    
    return (dx*dx + dy*dy + dz*dz) ** 0.5


def db_snap_to_curve(curve, verts):
    """
    Snap vertices to curve using closest point.
    Direct translation of MEL dbSnapToCurve with auto-load and fallback.
    Modified to preserve first and last vertex positions.
    
    Args:
        curve (str): Curve name
        verts (list): Vertices to snap
    """
    # MEL: $verts=`polyListComponentConversion -tv $verts`;
    # MEL: $verts=`ls -fl $verts`;
    verts = cmds.polyListComponentConversion(verts, toVertex=True)
    verts = cmds.ls(verts, flatten=True)
    
    # Store original positions of endpoints
    first_vert_pos = cmds.xform(verts[0], query=True, worldSpace=True, translation=True)
    last_vert_pos = cmds.xform(verts[-1], query=True, worldSpace=True, translation=True)
    
    # Try to load closestPointOnCurve plugin if it exists
    try:
        if not cmds.pluginInfo("closestPointOnCurve", query=True, loaded=True):
            cmds.loadPlugin("closestPointOnCurve", quiet=True)
    except:
        pass  # Plugin doesn't exist or can't be loaded, will try direct node creation
    
    # Try method 1: Use closestPointOnCurve node (may be built-in or from plugin)
    try:
        cp_node = cmds.createNode("closestPointOnCurve")
        curve_shape = cmds.listRelatives(curve, shapes=True)[0] if cmds.listRelatives(curve, shapes=True) else curve
        cmds.connectAttr(f"{curve_shape}.worldSpace[0]", f"{cp_node}.inputCurve")
        
        # Skip first and last vertices
        for vert in verts[1:-1]:
            in_pos = cmds.xform(vert, query=True, worldSpace=True, translation=True)
            cmds.setAttr(f"{cp_node}.inPosition", in_pos[0], in_pos[1], in_pos[2])
            pos = cmds.getAttr(f"{cp_node}.position")[0]
            cmds.xform(vert, worldSpace=True, translation=pos)
        
        cmds.delete(cp_node)
        
        # Restore original endpoint positions
        cmds.xform(verts[0], worldSpace=True, translation=first_vert_pos)
        cmds.xform(verts[-1], worldSpace=True, translation=last_vert_pos)
        return
        
    except Exception as e:
        print(f"closestPointOnCurve node not available: {e}")
        print("Using fallback method with nearestPointOnCurve...")
    
    # Method 2: Fallback using nearestPointOnCurve (built-in to Maya)
    try:
        curve_shape = cmds.listRelatives(curve, shapes=True)[0] if cmds.listRelatives(curve, shapes=True) else curve
        
        # Skip first and last vertices
        for vert in verts[1:-1]:
            in_pos = cmds.xform(vert, query=True, worldSpace=True, translation=True)
            
            # Find closest point using nearestPointOnCurve
            nearest_node = cmds.createNode("nearestPointOnCurve")
            cmds.connectAttr(f"{curve_shape}.worldSpace[0]", f"{nearest_node}.inputCurve")
            cmds.setAttr(f"{nearest_node}.inPosition", in_pos[0], in_pos[1], in_pos[2])
            
            # Get the parameter at closest point
            param = cmds.getAttr(f"{nearest_node}.parameter")
            
            # Get position at that parameter
            pos = cmds.pointPosition(f"{curve_shape}.u[{param}]")
            
            # Move vertex to closest point
            cmds.xform(vert, worldSpace=True, translation=pos)
            
            cmds.delete(nearest_node)
        
        # Restore original endpoint positions
        cmds.xform(verts[0], worldSpace=True, translation=first_vert_pos)
        cmds.xform(verts[-1], worldSpace=True, translation=last_vert_pos)
        
        show_viewport_message("Using nearestPointOnCurve (fallback method)")
        return
        
    except Exception as e:
        raise RuntimeError(f"Could not snap to curve using any available method: {e}")


def db_curve_from_edge_loop_verts(verts, curve_type):
    """
    Create curve from edge loop vertices.
    Direct translation of MEL dbCurveFromEdgeLoopVerts.
    
    Args:
        verts (list): Vertices defining the curve
        curve_type (int): 1=Arc, 2=Edit Point, 3=CV
        
    Returns:
        str: Created curve name
    """
    # MEL: int $curveDegree=size($verts)-1;
    curve_degree = len(verts) - 1
    # MEL: if($curveDegree>3) $curveDegree=3;
    if curve_degree > 3:
        curve_degree = 3
    
    # MEL: string $endVerts[]=`dbFindEndVerts $verts`;
    end_verts = db_find_end_verts(verts)
    # MEL: string $verts[]=`dbSortByDistance $endVerts[0] $verts`;
    verts = db_sort_by_distance(end_verts[0], verts)
    
    # MEL: if(size($verts)!=3 && $curveType==1){
    if len(verts) != 3 and curve_type == 1:
        cmds.warning("You must select 3 verts for the arc curve option. Using edit point curve.")
        curve_type = 2
    
    return_curve = None
    
    # MEL: switch($curveType){
    if curve_type == 1:  # Arc curve
        try:
            # MEL: $arc=`createNode makeThreePointCircularArc`;
            arc = cmds.createNode("makeThreePointCircularArc")
            # MEL: $returnCurve=`createNode nurbsCurve`;
            return_curve_shape = cmds.createNode("nurbsCurve")
            return_curve = cmds.listRelatives(return_curve_shape, parent=True)[0]
            
            # MEL: $pointPos=`xform -q -ws -t $verts[0]`;
            # MEL: setAttr ($arc+".point1") $pointPos[0] $pointPos[1] $pointPos[2];
            point_pos = cmds.xform(verts[0], query=True, worldSpace=True, translation=True)
            cmds.setAttr(f"{arc}.point1", point_pos[0], point_pos[1], point_pos[2])
            
            point_pos = cmds.xform(verts[1], query=True, worldSpace=True, translation=True)
            cmds.setAttr(f"{arc}.point2", point_pos[0], point_pos[1], point_pos[2])
            
            point_pos = cmds.xform(verts[2], query=True, worldSpace=True, translation=True)
            cmds.setAttr(f"{arc}.point3", point_pos[0], point_pos[1], point_pos[2])
            
            # MEL: connectAttr ($arc+".oc") ($returnCurve+".cr");
            cmds.connectAttr(f"{arc}.outputCurve", f"{return_curve_shape}.create")
            
            # Check if arc was created successfully (not collinear points)
            # Try to query a CV - if it fails, points are collinear
            try:
                cmds.xform(f"{return_curve}.cv[0]", query=True, worldSpace=True, translation=True)
                # Arc is valid, delete construction history
                cmds.delete(return_curve, constructionHistory=True)
            except:
                # Arc failed (collinear points), delete and fall back to Edit Point
                cmds.delete(return_curve)
                cmds.delete(arc)
                raise ValueError("Collinear points")
                
        except:
            # Fall back to Edit Point curve if arc fails
            cmds.warning("Points are collinear, cannot create arc. Using edit point curve.")
            curve_type = 2
            # Continue to Edit Point curve creation below
        
    if curve_type == 2:  # Edit Point curve
        # MEL: string $curveCreationCommand="curve -ws -d 1 ";
        # MEL: for($i=0;$i<size($verts);$i++){
        #     $pointPos=`xform -q -ws -t $verts[$i]`;
        #     $curveCreationCommand=$curveCreationCommand+"-p "+string($pointPos[0])+" "+string($pointPos[1])+" "+string($pointPos[2])+" ";
        # }
        # MEL: $returnCurve=`eval $curveCreationCommand`;
        points = []
        for vert in verts:
            point_pos = cmds.xform(vert, query=True, worldSpace=True, translation=True)
            points.append(point_pos)
        return_curve = cmds.curve(degree=1, point=points, worldSpace=True)
        
        # MEL: rebuildCurve -s (size($verts)-1) -d $curveDegree $returnCurve;
        cmds.rebuildCurve(return_curve, spans=len(verts)-1, degree=curve_degree, replaceOriginal=True)
        
        # MEL: for($i=0;$i<size($verts);$i++){
        #     $pointPos=`xform -q -ws -t $verts[$i]`;
        #     move -a -ws $pointPos[0] $pointPos[1] $pointPos[2] ($returnCurve+".ep["+string($i)+"]");
        # }
        for i in range(len(verts)):
            point_pos = cmds.xform(verts[i], query=True, worldSpace=True, translation=True)
            cmds.move(point_pos[0], point_pos[1], point_pos[2], 
                     f"{return_curve}.ep[{i}]", absolute=True, worldSpace=True)
        
    elif curve_type == 3:  # CV curve
        # Same as Edit Point but using .cv instead of .ep
        points = []
        for vert in verts:
            point_pos = cmds.xform(vert, query=True, worldSpace=True, translation=True)
            points.append(point_pos)
        return_curve = cmds.curve(degree=1, point=points, worldSpace=True)
        
        cmds.rebuildCurve(return_curve, spans=len(verts)-1, degree=curve_degree, replaceOriginal=True)
        
        for i in range(len(verts)):
            point_pos = cmds.xform(verts[i], query=True, worldSpace=True, translation=True)
            cmds.move(point_pos[0], point_pos[1], point_pos[2], 
                     f"{return_curve}.cv[{i}]", absolute=True, worldSpace=True)
    
    # MEL: rebuildCurve -rpo 1 -rt 0 -end 1 -kr 0 -kcp 0 -kep 1 -kt 0 -d 3 $returnCurve;
    # Only rebuild if we have a valid curve
    if return_curve and cmds.objExists(return_curve):
        cmds.rebuildCurve(return_curve, replaceOriginal=True, rebuildType=0, endKnots=1, 
                         keepRange=0, keepControlPoints=0, keepEndPoints=1, 
                         keepTangents=0, degree=3)
        
        # Rename curve with ab_flow prefix
        return_curve = cmds.rename(return_curve, 'ab_flow_curve#')
    else:
        raise RuntimeError("Failed to create curve")
    
    return return_curve


def create_live_curve_connection(curve, vertices, distribution_type):
    """
    Create live wire deformer connection between curve and vertices.
    Uses Maya's built-in wire deformer for automatic updates.
    
    Args:
        curve (str): Curve name
        vertices (list): Vertices to connect to curve
        distribution_type (int): 1=Chord Length, 2=Uniform, 3=Closest Point
    """
    # Get mesh name
    mesh_name = vertices[0].split('.')[0]
    
    # Create wire deformer with default falloff of 100
    wire_deformer = cmds.wire(
        vertices,
        wire=curve,
        name=f'{mesh_name}_wireCurve',
        dropoffDistance=[0, 100]
    )
    
    # wire returns: [deformerNode, curveBaseShape]
    wire_node = wire_deformer[0]
    
    # Color the curve green for live mode
    cmds.setAttr(f'{curve}.overrideEnabled', 1)
    cmds.setAttr(f'{curve}.overrideColor', 14)  # Green
    
    # Print info
    print("\n" + "="*60)
    print("ab_Flow LIVE CURVE MODE")
    print("="*60)
    print(f"Curve: {curve}")
    print(f"Wire deformer: {wire_node}")
    print(f"Vertices linked: {len(vertices)}")
    print("\nUSAGE:")
    print("• Edit curve to update edge loop in real-time")
    print(f"• Delete '{wire_node}' to remove live connection")
    print("• Curve is green (live mode)")
    print(f"• Adjust falloff in Channel Box: {wire_node}.dropoffDistance[1]")
    print("• Uses Maya's wire deformer - automatic updates!")
    print("="*60 + "\n")


def db_create_smooth_edge_loop(curve_type, keep_mode, distribution_type):
    """
    Main function to create smooth edge loop.
    Direct translation of MEL dbCreateSmoothEdgeLoop with enhanced keep modes.
    
    Args:
        curve_type (int): 1=Arc, 2=Edit Point, 3=CV
        keep_mode (int): 0=Delete curve, 1=Keep curve (static), 2=Keep Live (wire deformer)
        distribution_type (int): 1=Chord Length, 2=Uniform, 3=Closest Point
    """
    try:
        # Check if symmetry is enabled
        symmetry_on = cmds.symmetricModelling(query=True, symmetry=True)
        if symmetry_on:
            show_viewport_message("⚠ Please turn OFF Symmetry mode before using ab_Flow")
            cmds.warning("ab_Flow: Symmetry mode is ON. Please disable it in Modeling Toolkit or by unchecking Mesh > Symmetry")
            return
        
        # MEL: string $inVerts[]=`ls -sl -fl`;
        in_verts = cmds.ls(selection=True, flatten=True)
        
        if not in_verts:
            show_viewport_message("Please select at least 2 vertices on an edge loop")
            return
        
        # Convert to vertices if edges or faces are selected
        if '.e[' in str(in_verts) or '.f[' in str(in_verts):
            in_verts = cmds.polyListComponentConversion(in_verts, toVertex=True)
            in_verts = cmds.ls(in_verts, flatten=True)
            if not in_verts:
                show_viewport_message("Please select vertices (not edges or faces)")
                return
        
        # Verify we have vertices
        if not all('.vtx[' in str(v) for v in in_verts):
            show_viewport_message("Please select vertices on an edge loop")
            return
        
        if len(in_verts) < 2:
            show_viewport_message("Please select at least 2 vertices")
            return
        
        # MEL: string $endVerts[]=`dbFindEndVerts $inVerts`;
        end_verts = db_find_end_verts(in_verts)
        
        if not end_verts or len(end_verts) < 2:
            show_viewport_message("Could not find edge loop endpoints - vertices may not be on same edge loop")
            return
        
        # MEL: string $verts[]=`dbEdgeLoopBetweenVerts {$endVerts[0],$endVerts[1]}`;
        verts = db_edge_loop_between_verts([end_verts[0], end_verts[1]])
        
        if not verts:
            show_viewport_message("Could not find edge loop. Make sure vertices are on same edge loop.")
            return
        
        # MEL: string $guideCurve=`dbCurveFromEdgeLoopVerts $inVerts $type`;
        guide_curve = db_curve_from_edge_loop_verts(in_verts, curve_type)
        
        # MEL: if($distributionType==1) dbDistributeByChordLengthAlongCurve $verts $guideCurve;
        if distribution_type == 1:
            db_distribute_by_chord_length_along_curve(verts, guide_curve)
        # MEL: if($distributionType==2) dbDistributeEvenlyAlongCurve $verts $guideCurve;
        elif distribution_type == 2:
            db_distribute_evenly_along_curve(verts, guide_curve)
        # MEL: if($distributionType==3) dbSnapToCurve $guideCurve $verts;
        elif distribution_type == 3:
            db_snap_to_curve(guide_curve, verts)
        
        # Handle keep mode: 0=Delete, 1=Keep Static, 2=Keep Live
        if keep_mode == 0:
            # Delete curve after applying
            cmds.delete(guide_curve)
            show_viewport_message("Edge loop smoothed successfully!")
        elif keep_mode == 1:
            # Keep curve static (no wire deformer)
            cmds.select(guide_curve, replace=True)
            show_viewport_message("✓ Curve kept (static, no live connection)")
            return
        elif keep_mode == 2:
            # Keep curve with live wire deformer
            create_live_curve_connection(guide_curve, verts, distribution_type)
            cmds.select(guide_curve, replace=True)
            show_viewport_message("✓ Live curve created! Edit curve to update geometry")
            return
        
    except Exception as e:
        import traceback
        error_msg = str(e)
        show_viewport_message(f"ab_Flow Error: {error_msg}")
        print(f"ab_Flow Full Error:\n{traceback.format_exc()}")


# ============================================================================
# UI CLASS
# ============================================================================

class AbFlowUI(_AbClickAway, QtWidgets.QWidget):
    """
    ab_Flow UI window using PySide2.
    """
    
    def __init__(self, parent=None):
        """Initialize the ab_Flow UI."""
        super(AbFlowUI, self).__init__(parent or maya_main_window())
        
        # Window properties
        self.window_title = "ab_Flow"
        self.setWindowTitle(self.window_title)
        self.setWindowFlags(QtCore.Qt.FramelessWindowHint | QtCore.Qt.Window)
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        
        # Drag functionality
        self._drag_pos = None
        self.setFixedSize(240, 260)  # Ultra compact 240x260 v03_014
        
        # Maya-style gray color scheme
        self.colors = {
            'bg_primary': '#2E2E2E',     # Darker background
            'bg_secondary': '#353535',   # Slightly lighter than primary
            'accent': '#5A9FD4',
            'accent_hover': '#6BB6E8',
            'success': '#5CB85C',
            'warning': '#F0AD4E',
            'danger': '#D9534F',
            'text': '#CCCCCC',
            'text_muted': '#888888'
        }
        
        self.base_font_size = 13
        
        # Store/restore selection feature
        self.stored_selection = []
        
        self.build_ui()
    
    def build_ui(self):
        """Create the main user interface."""
        self._update_styles()
        
        main_layout = QtWidgets.QVBoxLayout(self)
        main_layout.setContentsMargins(6, 6, 6, 6)
        main_layout.setSpacing(4)
        
        # Create header
        self._create_header(main_layout)
        
        # Create main content
        self._create_main_content(main_layout)
    
    def _update_styles(self):
        """Update styles with current theme."""
        self.setStyleSheet(f"""
            QWidget {{
                background-color: {self.colors['bg_primary']};
                border-radius: 8px;
                color: {self.colors['text']};
                font-family: 'Segoe UI', Arial, sans-serif;
                font-size: {self.base_font_size}px;
            }}
            
            QPushButton {{
                background-color: {self.colors['bg_secondary']};
                color: {self.colors['text']};
                border-radius: 4px;
                padding: 6px 8px;
                font-weight: bold;
                border: 1px solid {self.colors['bg_secondary']};
                font-size: {self.base_font_size - 2}px;
            }}
            
            QPushButton:hover {{
                border: 1px solid {self.colors['accent']};
            }}
            
            QRadioButton {{
                color: {self.colors['text']};
                font-size: {self.base_font_size - 2}px;
                spacing: 6px;
            }}
            
            QRadioButton::indicator {{
                width: 14px;
                height: 14px;
                border-radius: 7px;
                border: 2px solid {self.colors['accent']};
                background-color: {self.colors['bg_primary']};
            }}
            
            QRadioButton::indicator:checked {{
                background-color: {self.colors['accent']};
            }}
            
            QCheckBox {{
                color: {self.colors['text']};
                font-size: {self.base_font_size - 2}px;
                spacing: 6px;
            }}
            
            QCheckBox::indicator {{
                width: 14px;
                height: 14px;
                border-radius: 2px;
                border: 2px solid {self.colors['accent']};
                background-color: {self.colors['bg_primary']};
            }}
            
            QCheckBox::indicator:checked {{
                background-color: {self.colors['success']};
                border: 2px solid {self.colors['success']};
            }}
        """)
    
    def _create_pill_button(self, text, group, button_id, color='#5A9FD4'):
        """Create a pill-shaped toggle button.
        
        Args:
            text (str): Button text
            group (QButtonGroup): Button group for exclusive selection
            button_id (int): ID for this button in the group
            color (str): Highlight color when selected
        
        Returns:
            QPushButton: Configured pill button
        """
        btn = QtWidgets.QPushButton(text)
        btn.setCheckable(True)
        btn.setMinimumHeight(24)
        btn.setMaximumHeight(24)
        btn.setStyleSheet(f"""
            QPushButton {{
                background-color: #4A4A4A;
                color: #AAAAAA;
                border-radius: 12px;
                padding: 2px 8px;
                font-size: {self.base_font_size}px;
                font-weight: normal;
                border: none;
            }}
            QPushButton:checked {{
                background-color: {color};
                color: white;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: #555555;
            }}
            QPushButton:checked:hover {{
                background-color: {color};
            }}
        """)
        group.addButton(btn, button_id)
        return btn
    
    def _create_header(self, parent_layout):
        """Create header with title and help button."""
        header_layout = QtWidgets.QHBoxLayout()
        header_layout.setSpacing(3)
        
        # Title
        title_label = QtWidgets.QLabel(self.window_title)
        title_label.setStyleSheet(f"""
            font-size: {self.base_font_size}px; 
            font-weight: bold;
            color: {self.colors['text']};
        """)
        
        # Help button
        help_btn = QtWidgets.QPushButton("?")
        help_btn.setFixedSize(20, 20)
        help_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['accent']};
                color: white;
                border-radius: 10px;
                font-size: {self.base_font_size - 2}px;
                padding: 0px;
                border: none;
            }}
            QPushButton:hover {{
                background-color: {self.colors['accent_hover']};
            }}
        """)
        help_btn.clicked.connect(self._show_help)
        help_btn.setToolTip("Help")
        
        # Close button
        close_btn = QtWidgets.QPushButton("×")
        close_btn.setFixedSize(20, 20)
        close_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['danger']};
                color: white;
                border-radius: 10px;
                font-size: {self.base_font_size}px;
                padding: 0px;
                border: none;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: #E65959;
            }}
        """)
        close_btn.clicked.connect(self.close)
        close_btn.setToolTip("Close")
        
        header_layout.addWidget(title_label)
        header_layout.addStretch()
        header_layout.addWidget(help_btn)
        header_layout.addWidget(close_btn)
        
        parent_layout.addLayout(header_layout)
    
    def _create_main_content(self, parent_layout):
        """Create main content area - ultra compact 240x260."""
        content_frame = QtWidgets.QFrame()
        content_frame.setStyleSheet(f"""
            QFrame {{
                background-color: {self.colors['bg_primary']};
                border-radius: 0px;
            }}
        """)
        
        content_layout = QtWidgets.QVBoxLayout(content_frame)
        content_layout.setContentsMargins(6, 3, 6, 4)
        content_layout.setSpacing(2)
        
        # Curve Type
        curve_label = QtWidgets.QLabel("Curve Type")
        curve_label.setStyleSheet(f"font-size: {self.base_font_size - 3}px; color: {self.colors['text']};")
        content_layout.addWidget(curve_label)
        
        curve_row = QtWidgets.QHBoxLayout()
        curve_row.setSpacing(3)
        
        self.curve_type_group = QtWidgets.QButtonGroup()
        self.curve_type_group.setExclusive(True)
        
        arc_btn = self._create_pill_button("Arc", self.curve_type_group, 1)
        edit_btn = self._create_pill_button("Edit Pt", self.curve_type_group, 2)
        cv_btn = self._create_pill_button("CV", self.curve_type_group, 3)
        arc_btn.setChecked(True)
        
        curve_row.addWidget(arc_btn, 1)
        curve_row.addWidget(edit_btn, 1)
        curve_row.addWidget(cv_btn, 1)
        
        content_layout.addLayout(curve_row)
        content_layout.addSpacing(1)
        
        # Distribution
        dist_label = QtWidgets.QLabel("Distribution")
        dist_label.setStyleSheet(f"font-size: {self.base_font_size - 3}px; color: {self.colors['text']};")
        content_layout.addWidget(dist_label)
        
        dist_row = QtWidgets.QHBoxLayout()
        dist_row.setSpacing(3)
        
        self.dist_type_group = QtWidgets.QButtonGroup()
        self.dist_type_group.setExclusive(True)
        
        chord_btn = self._create_pill_button("Chord", self.dist_type_group, 1)
        uniform_btn = self._create_pill_button("Uniform", self.dist_type_group, 2)
        closest_btn = self._create_pill_button("Closest", self.dist_type_group, 3)
        chord_btn.setChecked(True)
        
        dist_row.addWidget(chord_btn, 1)
        dist_row.addWidget(uniform_btn, 1)
        dist_row.addWidget(closest_btn, 1)
        
        content_layout.addLayout(dist_row)
        content_layout.addSpacing(1)
        
        # APPLY button
        apply_btn = QtWidgets.QPushButton("APPLY")
        apply_btn.setFixedHeight(30)
        apply_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: #5CB85C;
                color: white;
                font-size: {self.base_font_size - 1}px;
                font-weight: bold;
                border-radius: 15px;
                border: none;
            }}
            QPushButton:hover {{
                background-color: #4CAF50;
            }}
        """)
        apply_btn.clicked.connect(self._on_apply)
        content_layout.addWidget(apply_btn)
        content_layout.addSpacing(1)
        
        # Keep Curve
        keep_label = QtWidgets.QLabel("Keep Curve")
        keep_label.setStyleSheet(f"font-size: {self.base_font_size - 3}px; color: {self.colors['text']};")
        content_layout.addWidget(keep_label)
        
        keep_row = QtWidgets.QHBoxLayout()
        keep_row.setSpacing(3)
        
        self.keep_mode_group = QtWidgets.QButtonGroup()
        self.keep_mode_group.setExclusive(True)
        
        none_btn = self._create_pill_button("None", self.keep_mode_group, 0, color='#D4A740')
        keep_btn = self._create_pill_button("Keep", self.keep_mode_group, 1)
        live_btn = self._create_pill_button("Live", self.keep_mode_group, 2)
        
        none_btn.setChecked(True)
        none_btn.setToolTip("Delete curve after applying")
        keep_btn.setToolTip("Keep curve (no live connection)")
        live_btn.setToolTip("Keep curve with live wire deformer")
        
        keep_row.addWidget(none_btn, 1)
        keep_row.addWidget(keep_btn, 1)
        keep_row.addWidget(live_btn, 1)
        
        content_layout.addLayout(keep_row)
        content_layout.addSpacing(1)
        
        # Store/Restore
        selection_row = QtWidgets.QHBoxLayout()
        selection_row.setSpacing(3)
        
        store_btn = QtWidgets.QPushButton("Store")
        store_btn.setFixedHeight(24)
        store_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['bg_secondary']};
                color: {self.colors['text']};
                font-size: {self.base_font_size - 3}px;
                border-radius: 12px;
                border: 1px solid #555555;
            }}
            QPushButton:hover {{
                background-color: #454545;
            }}
        """)
        store_btn.clicked.connect(self._store_selection)
        
        restore_btn = QtWidgets.QPushButton("Restore")
        restore_btn.setFixedHeight(24)
        restore_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['bg_secondary']};
                color: {self.colors['text']};
                font-size: {self.base_font_size - 3}px;
                border-radius: 12px;
                border: 1px solid #555555;
            }}
            QPushButton:hover {{
                background-color: #454545;
            }}
        """)
        restore_btn.clicked.connect(self._restore_selection)
        
        selection_row.addWidget(store_btn, 1)
        selection_row.addWidget(restore_btn, 1)
        
        content_layout.addLayout(selection_row)
        
        # Bake and Clean
        self.bake_clean_btn = QtWidgets.QPushButton("Bake & Clean")
        self.bake_clean_btn.setFixedHeight(24)
        self.bake_clean_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['warning']};
                color: white;
                font-size: {self.base_font_size - 3}px;
                font-weight: bold;
                border-radius: 12px;
                border: none;
            }}
            QPushButton:hover {{
                background-color: #F2B860;
            }}
        """)
        self.bake_clean_btn.clicked.connect(self._bake_and_clean)
        self.bake_clean_btn.setToolTip("Delete history and remove all ab_flow curves")
        self.bake_clean_btn.setVisible(False)
        content_layout.addWidget(self.bake_clean_btn)
        
        parent_layout.addWidget(content_frame)
        
        self._update_bake_button_visibility()

    def _on_apply(self):
        """Execute the smooth edge loop operation."""
        # Store original selection before operation
        original_selection = cmds.ls(selection=True, flatten=True)
        
        curve_type = self.curve_type_group.checkedId()
        keep_mode = self.keep_mode_group.checkedId()  # 0=None, 1=Keep Curve (static), 2=Keep Live (wire)
        distribution_type = self.dist_type_group.checkedId()
        
        # Run with undo
        cmds.undoInfo(openChunk=True, chunkName='ab_Flow Smooth Edge Loop')
        try:
            db_create_smooth_edge_loop(curve_type, keep_mode, distribution_type)
            
            # Update bake button visibility
            self._update_bake_button_visibility()
            
            # Restore selection and ensure vertex mode
            cmds.selectMode(component=True)
            cmds.selectType(vertex=True)
            if original_selection:
                cmds.select(original_selection, replace=True)
                
        except Exception as e:
            cmds.warning(f"ab_Flow Error: {str(e)}")
            show_viewport_message(f"Error: {str(e)}")
        finally:
            cmds.undoInfo(closeChunk=True)
    
    def _update_bake_button_visibility(self):
        """Check if ab_flow curves exist and show/hide Bake button."""
        try:
            ab_flow_curves = cmds.ls('ab_flow_curve*', type='transform')
            self.bake_clean_btn.setVisible(bool(ab_flow_curves))
        except:
            self.bake_clean_btn.setVisible(False)
    
    def _bake_and_clean(self):
        """Bake geometry changes and remove all ab_flow curves."""
        try:
            # Find all ab_flow curves
            ab_flow_curves = cmds.ls('ab_flow_curve*', type='transform')
            
            if not ab_flow_curves:
                show_viewport_message("No ab_flow curves found")
                return
            
            cmds.undoInfo(openChunk=True, chunkName='ab_Flow Bake and Clean')
            
            # Get all meshes affected by wire deformers
            meshes_to_bake = []
            
            for curve in ab_flow_curves:
                # Find connected wire deformers
                connections = cmds.listConnections(curve, type='wire')
                if connections:
                    for wire_def in connections:
                        # Find affected geometry (returns shape nodes)
                        geo_shapes = cmds.wire(wire_def, query=True, geometry=True)
                        if geo_shapes:
                            # Convert shape nodes to transform nodes
                            for shape in geo_shapes:
                                parents = cmds.listRelatives(shape, parent=True, type='transform')
                                if parents:
                                    if parents[0] not in meshes_to_bake:
                                        meshes_to_bake.append(parents[0])
            
            # BAKE: Select meshes and delete history on selected
            baked_count = 0
            if meshes_to_bake:
                print("\n" + "="*60)
                print("ab_Flow BAKING GEOMETRY")
                print("="*60)
                
                # Select all meshes to bake
                cmds.select(meshes_to_bake, replace=True)
                
                for mesh in meshes_to_bake:
                    try:
                        # Get vertex count for display
                        vtx_count = cmds.polyEvaluate(mesh, vertex=True)
                        print(f"Baking {mesh} ({vtx_count} vertices)...")
                    except:
                        print(f"Baking {mesh}...")
                
                # Delete history on SELECTED meshes - this is the key!
                cmds.delete(constructionHistory=True)
                
                baked_count = len(meshes_to_bake)
                
                for mesh in meshes_to_bake:
                    print(f"✓ Baked deformation on: {mesh}")
            
            # CLEAN: Delete all ab_flow curves
            deleted_count = 0
            for curve in ab_flow_curves:
                try:
                    cmds.delete(curve)
                    deleted_count += 1
                except:
                    pass
            
            # Final summary
            print("="*60)
            if baked_count > 0:
                print(f"Meshes baked: {baked_count}")
            else:
                print("Meshes baked: 0 (no live wire deformers found)")
                print("Note: Only 'Keep Live' curves have deformers to bake")
            print(f"Curves removed: {deleted_count}")
            print("="*60 + "\n")
            
            # Success message
            if baked_count > 0:
                show_viewport_message(f"✓ Baked {baked_count} mesh(es), removed {deleted_count} curves")
            else:
                show_viewport_message(f"✓ Cleaned! Removed {deleted_count} curves (no deformers to bake)")
            
            # Clear selection
            cmds.select(clear=True)
            
            # Update button visibility
            self._update_bake_button_visibility()
            
            cmds.undoInfo(closeChunk=True)
            
        except Exception as e:
            show_viewport_message(f"Error during bake and clean: {str(e)}")
            print(f"Bake and Clean Error: {e}")
            import traceback
            traceback.print_exc()
            cmds.undoInfo(closeChunk=True)
    
    
    def _store_selection(self):
        """Store current vertex selection."""
        selection = cmds.ls(selection=True, flatten=True)
        
        # Filter to only vertices
        vertices = [v for v in selection if '.vtx[' in v]
        
        if vertices:
            self.stored_selection = vertices
            show_viewport_message(f"Stored {len(vertices)} vertices")
        else:
            show_viewport_message("No vertices selected to store")
    
    def _restore_selection(self):
        """Restore previously stored vertex selection."""
        if self.stored_selection:
            try:
                # Switch to vertex mode
                cmds.selectMode(component=True)
                cmds.selectType(vertex=True)
                # Restore selection
                cmds.select(self.stored_selection, replace=True)
                show_viewport_message(f"Restored {len(self.stored_selection)} vertices")
            except Exception as e:
                show_viewport_message(f"Could not restore selection: {str(e)}")
        else:
            show_viewport_message("No stored selection to restore")
    
    
    def _show_help(self):
        """Show help dialog."""
        help_dialog = QtWidgets.QDialog()
        help_dialog.setWindowTitle("ab_Flow - Help")
        help_dialog.setFixedSize(380, 300)
        help_dialog.setStyleSheet(f"""
            QDialog {{ 
                background-color: {self.colors['bg_primary']}; 
                color: {self.colors['text']}; 
            }}
        """)
        
        # Position dialog next to main window
        main_rect = self.geometry()
        main_global_pos = self.mapToGlobal(self.rect().topLeft())
        
        x = main_global_pos.x() + main_rect.width() + 15
        y = main_global_pos.y()
        
        desktop = QtWidgets.QApplication.desktop()
        screen_rect = desktop.availableGeometry()
        if x + 380 > screen_rect.right():
            x = main_global_pos.x() - 395
        
        help_dialog.move(x, y)
        
        layout = QtWidgets.QVBoxLayout(help_dialog)
        layout.setSpacing(0)
        layout.setContentsMargins(0, 0, 0, 0)
        
        # Scrollable area
        scroll_area = QtWidgets.QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setStyleSheet(f"""
            QScrollArea {{
                border: none;
                background-color: {self.colors['bg_primary']};
            }}
        """)
        
        # Content widget
        content_widget = QtWidgets.QWidget()
        content_layout = QtWidgets.QVBoxLayout(content_widget)
        content_layout.setContentsMargins(15, 15, 15, 15)
        content_layout.setSpacing(10)
        
        # Help text with curve type and distribution details
        help_text = QtWidgets.QLabel("""
<b>ab_Flow - Edge Loop Flow Tool</b><br><br>

<b>What it does:</b><br>
Smooths edge loops by aligning vertices to a curve.<br><br>

<b>How to use:</b><br>
1. Select 2+ vertices on an edge loop<br>
2. Choose curve type and distribution<br>
3. Optionally enable "Keep Live" for interactive editing<br>
4. Click APPLY<br><br>

<b>Curve Types:</b><br>
• <b>Arc:</b> Circular arc through 3 vertices (requires exactly 3)<br>
• <b>Edit Point:</b> Curve passes through selected vertices<br>
• <b>CV:</b> Selected vertices become control points (smoother)<br><br>

<b>Distribution:</b><br>
• <b>Chord:</b> Spacing based on original edge distances<br>
• <b>Uniform:</b> Even spacing along curve<br>
• <b>Closest:</b> Snap to nearest point on curve<br><br>

<b>Keep Curve modes:</b><br>
• <b>None:</b> Delete curve after applying<br>
• <b>Keep Curve:</b> Keep static curve for reference<br>
• <b>Keep Live:</b> Edit curve to update geometry in real-time<br><br>

<b>Bake and Clean:</b><br>
Bakes deformations into geometry, deletes history, and removes all ab_flow curves.<br><br>

<b>Important:</b><br>
Turn OFF Symmetry mode before using!<br><br>

<i>Created by ameneu and Claude Sonnet 4.5<br>
Based on dbOCD by David Belais (2006)<br>
February 2025 - Version: n03_015</i>
        """)
        help_text.setWordWrap(True)
        help_text.setStyleSheet(f"font-size: {self.base_font_size}px; line-height: 1.4;")
        help_text.setTextFormat(QtCore.Qt.RichText)
        
        content_layout.addWidget(help_text)
        content_layout.addStretch()
        
        scroll_area.setWidget(content_widget)
        layout.addWidget(scroll_area)
        
        # Close button
        close_btn = QtWidgets.QPushButton("Close")
        close_btn.setFixedHeight(28)
        close_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['accent']};
                color: white;
                font-size: {self.base_font_size - 1}px;
                border: none;
                margin: 5px;
            }}
            QPushButton:hover {{
                background-color: {self.colors['accent_hover']};
            }}
        """)
        close_btn.clicked.connect(help_dialog.close)
        layout.addWidget(close_btn)
        
        help_dialog.exec_()
    
    def mousePressEvent(self, event):
        """Handle mouse press for dragging."""
        if event.button() == QtCore.Qt.LeftButton:
            self._drag_pos = event.globalPos() - self.frameGeometry().topLeft()
    
    def mouseMoveEvent(self, event):
        """Handle mouse move for dragging."""
        if self._drag_pos and event.buttons() == QtCore.Qt.LeftButton:
            self.move(event.globalPos() - self._drag_pos)
    
    def mouseReleaseEvent(self, event):
        """Handle mouse release for dragging."""
        self._drag_pos = None


def show_ui():
    """
    Show the ab_Flow UI window.
    
    Returns:
        AbFlowUI: The UI instance
    """
    global abflow_ui
    try:
        abflow_ui.close()
    except:
        pass
    
    abflow_ui = AbFlowUI()
    abflow_ui.move(520, 226)  # Standard position
    abflow_ui.show()
    return abflow_ui


# Auto-executable line
if __name__ == "__main__":
    show_ui()

# ── Callable entry point ──────────────────────────────────────────────────
show = show_ui  # alias — call: import ab_flow_v05; ab_flow_v05.show()
