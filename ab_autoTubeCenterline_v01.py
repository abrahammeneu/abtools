#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_autoTubeCenterline_v01.py  (was ab_AutoTubeCenterline)
"""
Auto Tube Centerline Extractor
===============================

Automatically extract a centerline curve from tubular geometry with one click.

This tool automatically detects ALL edge rings along a tube and creates a 
centerline curve through their centers. Edge rings containing border/open 
edges are automatically excluded so the curve stays inside the tube body.

Usage:
    1. Select your tube/cylinder geometry
    2. Click "Extract Centerline" 
    3. Done! Curve with degree 3 through valid edge ring centers

Requirements:
    * Maya 2017+
    * Tube-like geometry (cylinder, pipe, hose, etc.)

Examples:
    .. code-block:: python
        
        import auto_tube_centerline
        auto_tube_centerline.show_ui()

Notes:
    Script created by ameneu and Claude Sonnet 4.5
    Date: 2025-10-14
    Version: n01_004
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


class AutoTubeCenterline(object):
    """
    Automatically extract centerline curves from tubular geometry.
    
    This tool finds ALL edge rings along a tube and creates a curve
    through their geometric centers. Automatically excludes edge rings
    that contain border/open edges (tube ends) for clean results.
    """
    
    def __init__(self):
        """Initialize the auto tube centerline extractor."""
        self.window_name = "autoTubeCenterline"
        self.window_title = "Auto Tube Centerline"
        self.window_width = 380
        self.window_height = 340
        
        # Standard ameneu color scheme
        self.colors = {
            'bg_primary': [0.2, 0.2, 0.25],
            'bg_secondary': [0.25, 0.25, 0.3],
            'accent': [0.3, 0.6, 0.9],
            'accent_hover': [0.35, 0.65, 0.95],
            'success': [0.2, 0.7, 0.4],
            'warning': [0.9, 0.6, 0.2],
            'danger': [0.8, 0.3, 0.3],
            'text': [0.9, 0.9, 0.9],
            'text_muted': [0.6, 0.6, 0.6]
        }
    
    def create_ui(self):
        """Create the main user interface."""
        # Delete existing window if it exists
        if cmds.window(self.window_name, exists=True):
            cmds.deleteUI(self.window_name)
        
        # Create window
        window = cmds.window(
            self.window_name,
            title=self.window_title,
            widthHeight=(self.window_width, self.window_height),
            resizeToFitChildren=False,
            sizeable=True,
            menuBar=False,
            minimizeButton=True,
            maximizeButton=False
        )
        
        # Main layout
        main_layout = cmds.columnLayout(
            adjustableColumn=True,
            rowSpacing=8,
            backgroundColor=self.colors['bg_primary']
        )
        
        # Header section
        self._create_header_section()
        
        # Action buttons
        self._create_action_section()
        
        # Help section
        self._create_help_section()
        
        cmds.showWindow(window)
    
    def _create_header_section(self):
        """Create the header section with title and subtitle."""
        header_frame = cmds.frameLayout(
            label="",
            backgroundColor=self.colors['bg_secondary'],
            marginWidth=10,
            marginHeight=8,
            collapsable=False,
            borderVisible=False
        )
        
        cmds.columnLayout(adjustableColumn=True, rowSpacing=4)
        
        # Title
        cmds.text(
            label=self.window_title,
            font="boldLabelFont",
            align="center",
            height=25
        )
        
        # Subtitle
        cmds.text(
            label="Excludes border edges - clean open curves!",
            font="smallPlainLabelFont",
            align="center",
            height=20
        )
        
        # Instructions
        cmds.separator(height=8, style="none")
        cmds.text(
            label="1. Select your tube geometry",
            align="center",
            font="smallPlainLabelFont"
        )
        cmds.text(
            label="2. Click 'Extract Centerline'",
            align="center",
            font="smallPlainLabelFont"
        )
        cmds.text(
            label="3. Done! Clean open curve inside tube",
            align="center",
            font="smallPlainLabelFont"
        )
        
        cmds.separator(height=8, style="none")
        
        cmds.setParent('..')
        cmds.setParent('..')
    
    def _create_action_section(self):
        """Create the action buttons section."""
        action_frame = cmds.frameLayout(
            label="Actions",
            backgroundColor=self.colors['bg_secondary'],
            marginWidth=10,
            marginHeight=8,
            collapsable=False,
            borderVisible=False
        )
        
        cmds.columnLayout(adjustableColumn=True, rowSpacing=8)
        
        # Main action button
        cmds.rowLayout(numberOfColumns=1, height=40)
        
        cmds.button(
            label="Extract Centerline",
            height=40,
            backgroundColor=self.colors['accent'],
            command=lambda x: self.extract_centerline_auto()
        )
        
        cmds.setParent('..')
        
        cmds.setParent('..')
        cmds.setParent('..')
    
    def _create_help_section(self):
        """Create the collapsible help section."""
        help_frame = cmds.frameLayout(
            label="Help & Information",
            backgroundColor=self.colors['bg_secondary'],
            marginWidth=10,
            marginHeight=8,
            collapsable=True,
            collapse=True,
            font="boldLabelFont"
        )
        
        cmds.columnLayout(adjustableColumn=True, rowSpacing=6)
        
        # What the script does
        cmds.text(
            label="What this script does:",
            align="left",
            font="boldLabelFont"
        )
        
        cmds.text(
            label="Automatically extracts a centerline curve from tubular geometry",
            align="left",
            font="smallPlainLabelFont"
        )
        cmds.text(
            label="with exactly one CV point per edge ring. Automatically excludes",
            align="left",
            font="smallPlainLabelFont"
        )
        cmds.text(
            label="border/open edge rings so the curve stays inside the tube!",
            align="left",
            font="smallPlainLabelFont"
        )
        
        cmds.separator(height=8, style="none")
        
        # How it works
        cmds.text(
            label="How it works:",
            align="left",
            font="boldLabelFont"
        )
        
        cmds.text(
            label="1. Finds ALL unique edge rings in the tube",
            align="left",
            font="smallPlainLabelFont"
        )
        cmds.text(
            label="2. Excludes rings containing border/open edges",
            align="left",
            font="smallPlainLabelFont"
        )
        cmds.text(
            label="3. Calculates the geometric center of each valid ring",
            align="left",
            font="smallPlainLabelFont"
        )
        cmds.text(
            label="4. Creates a curve with one CV per ring (degree 3)",
            align="left",
            font="smallPlainLabelFont"
        )
        
        cmds.separator(height=12, style="in")
        
        # Credits
        cmds.text(
            label="Created by ameneu and AI - October 2025 - Version: n01_004",
            align="center",
            font="obliqueLabelFont"
        )
        
        cmds.setParent('..')
        cmds.setParent('..')
    
    def extract_centerline_auto(self):
        """
        Automatically extract centerline from ALL edge rings.
        
        This function:
        1. Gets the selected mesh
        2. Finds ALL unique edge rings
        3. Excludes rings containing border/open edges (tube ends)
        4. Calculates center points for each valid ring
        5. Creates a curve with exactly one CV per ring
        
        Returns:
            str: Name of the created curve, or None if failed
        """
        # Use curve degree 3 (standard smooth curve)
        curve_degree = 3
        
        # Get selection
        selection = cmds.ls(selection=True, type='transform')
        
        if not selection:
            cmds.confirmDialog(
                title="No Selection",
                message="Please select a tube/cylinder mesh first.",
                button=["OK"],
                defaultButton="OK"
            )
            return None
        
        obj = selection[0]
        
        # Get shape node
        shapes = cmds.listRelatives(obj, shapes=True, type='mesh')
        if not shapes:
            cmds.confirmDialog(
                title="Invalid Selection",
                message="Selected object is not a mesh.",
                button=["OK"],
                defaultButton="OK"
            )
            return None
        
        # Get total number of edges
        edge_count = cmds.polyEvaluate(obj, edge=True)
        
        if edge_count < 3:
            cmds.confirmDialog(
                title="Invalid Geometry",
                message="Mesh doesn't have enough edges.",
                button=["OK"],
                defaultButton="OK"
            )
            return None
        
        # Find all unique edge rings (excluding border/open edges)
        processed_edges = set()
        edge_rings = []
        
        for edge_id in range(edge_count):
            # Skip if this edge was already processed as part of a ring
            if edge_id in processed_edges:
                continue
            
            # Skip border/open edges (edges that belong to only one face)
            edge_info = cmds.polyInfo(f"{obj}.e[{edge_id}]", edgeToFace=True)
            if edge_info:
                # Parse the edge info - border edges have only one face
                face_count = len(edge_info[0].split()) - 2  # Subtract "EDGE" and edge_id
                if face_count < 2:
                    # This is a border edge, skip it
                    processed_edges.add(edge_id)
                    continue
            
            try:
                # Get edge ring for this edge
                ring_edges = cmds.polySelect(obj, edgeRing=edge_id, noSelection=True)
                
                if not ring_edges:
                    continue
                
                # Check if this ring contains any border edges
                has_border_edge = False
                for e in ring_edges:
                    edge_info = cmds.polyInfo(f"{obj}.e[{e}]", edgeToFace=True)
                    if edge_info:
                        face_count = len(edge_info[0].split()) - 2
                        if face_count < 2:
                            has_border_edge = True
                            break
                
                # Skip rings that contain border edges
                if has_border_edge:
                    for e in ring_edges:
                        processed_edges.add(e)
                    continue
                
                # Mark all edges in this ring as processed
                for e in ring_edges:
                    processed_edges.add(e)
                
                # Store this ring
                edge_rings.append(ring_edges)
                
            except Exception as e:
                # Skip problematic edges
                continue
        
        # Check if we found any rings
        if not edge_rings:
            cmds.confirmDialog(
                title="Failed",
                message="Could not find any edge rings in this mesh.",
                button=["OK"],
                defaultButton="OK"
            )
            return None
        
        # Get center point for each ring
        center_points = []
        
        for ring_edges in edge_rings:
            # Select the edge ring
            cmds.select(clear=True)
            for e in ring_edges:
                cmds.select(f"{obj}.e[{e}]", add=True)
            
            # Create temporary cluster to find center
            cluster = cmds.cluster(name='tempCluster#')
            
            # Get cluster position (geometric center of the ring)
            position = cmds.getAttr(f"{cluster[0]}HandleShape.origin")[0]
            center_points.append(position)
            
            # Delete temporary cluster
            cmds.delete(cluster[0])
        
        # Check if we got enough points
        if len(center_points) < 2:
            cmds.confirmDialog(
                title="Failed",
                message="Could not find enough edge rings.",
                button=["OK"],
                defaultButton="OK"
            )
            return None
        
        # Create curve through center points
        curve_points = []
        for point in center_points:
            curve_points.extend(['-p', point[0], point[1], point[2]])
        
        # Build and execute curve command
        curve_cmd = f'curve -d {curve_degree} ' + ' '.join(map(str, curve_points))
        curve = mel.eval(curve_cmd)
        
        # Select the created curve
        cmds.select(curve)
        
        # Success message
        cmds.confirmDialog(
            title="Success!",
            message=f"Centerline curve created!\n\nValid Edge Rings: {len(edge_rings)}\nCurve CVs: {len(center_points)}\n(Border edge rings excluded)\n\nCurve name: {curve}",
            button=["OK"],
            defaultButton="OK"
        )
        
        return curve
    
    def show(self):
        """Display the tool interface."""
        self.create_ui()


def show_ui():
    """
    Convenience function to show the auto tube centerline extractor UI.
    
    Returns:
        AutoTubeCenterline: The tool instance
    """
    tool = AutoTubeCenterline()
    tool.show()
    return tool


# Auto-executable line
if __name__ == "__main__":
    show_ui()

# ── Callable entry point ──────────────────────────────────────────────────
show = show_ui  # alias — call: import ab_autoTubeCenterline_v01; ab_autoTubeCenterline_v01.show()
