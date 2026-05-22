#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_edgeLoopToCorner_v01.py  (was ab_EdgeLoopToCorner)
"""
Edge Loop to Corner (3ds Max Style)
====================================

Selects edge loops but stops at corners, just like 3ds Max behavior.

This tool automatically selects an entire edge loop from your selection,
but intelligently stops when it encounters corners or direction changes.

Usage:
    Select one or more edges, click the button, and the entire loop
    will be selected until corners are reached.

Requirements:
    * Maya 2017+ (for PySide2 support)
    * PySide2 (included with Maya)

Examples:
    .. code-block:: python
        
        import edge_loop_to_corner_simple
        edge_loop_to_corner_simple.show_ui()

Notes:
    Script created by ameneu and Claude Sonnet 4.5
    Date: 2025-11-14
    Version: n03_001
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
import math


def maya_main_window():
    """
    Returns the Maya main window as a QtWidgets.QWidget.
    
    Returns:
        QtWidgets.QWidget: Maya main window widget
    """
    ptr = omui.MQtUtil.mainWindow()
    return wrapInstance(int(ptr), QtWidgets.QWidget)


def show_viewport_message(message, duration=3000):
    """
    Show temporary message in Maya viewport at bottom.
    
    Args:
        message (str): Message to display
        duration (int): Duration in milliseconds (default: 3000)
    """
    try:
        cmds.inViewMessage(amg=message, pos='botCenter', fade=True, fst=duration, fontSize=16)
    except:
        print(f">> {message}")


class EdgeLoopToCornerSimple:
    """
    Simple edge loop selection that stops at corners.
    
    Mimics 3ds Max behavior for edge loop selection with corner detection.
    """
    
    def __init__(self):
        """Initialize with default angle tolerance."""
        self.angle_tolerance = 20.0  # degrees
        self.check_face_normals = True
    
    def get_edge_direction(self, edge):
        """
        Get the direction vector of an edge.
        
        Args:
            edge (str): Edge component name
            
        Returns:
            tuple: (x, y, z) direction vector or None
        """
        try:
            # Get vertices of the edge
            vertices = cmds.polyListComponentConversion(edge, toVertex=True)
            vertices = cmds.ls(vertices, flatten=True)
            
            if len(vertices) != 2:
                return None
            
            # Get positions
            pos1 = cmds.pointPosition(vertices[0], world=True)
            pos2 = cmds.pointPosition(vertices[1], world=True)
            
            # Calculate direction
            dx = pos2[0] - pos1[0]
            dy = pos2[1] - pos1[1]
            dz = pos2[2] - pos1[2]
            
            # Normalize
            length = math.sqrt(dx*dx + dy*dy + dz*dz)
            if length > 0.0001:
                return (dx/length, dy/length, dz/length)
            
            return None
            
        except:
            return None
    
    def vectors_similar(self, vec1, vec2):
        """
        Check if two direction vectors are similar.
        
        Args:
            vec1 (tuple): First direction vector
            vec2 (tuple): Second direction vector
            
        Returns:
            bool: True if vectors point in similar direction
        """
        if vec1 is None or vec2 is None:
            return False
        
        try:
            # Calculate dot product
            dot = abs(vec1[0]*vec2[0] + vec1[1]*vec2[1] + vec1[2]*vec2[2])
            
            # Convert to angle
            angle = math.degrees(math.acos(min(1.0, max(-1.0, dot))))
            
            return angle <= self.angle_tolerance
            
        except:
            return False
    
    def get_edge_face_normals(self, edge):
        """
        Get the normals of faces connected to this edge.
        
        Args:
            edge (str): Edge component name
            
        Returns:
            list: List of face normal vectors
        """
        try:
            # Convert edge to faces
            faces = cmds.polyListComponentConversion(edge, toFace=True)
            faces = cmds.ls(faces, flatten=True)
            
            normals = []
            for face in faces:
                # Get face normal
                face_info = cmds.polyInfo(face, faceNormals=True)
                if face_info:
                    # Parse normal from info string
                    parts = face_info[0].split()
                    if len(parts) >= 5:
                        nx = float(parts[2])
                        ny = float(parts[3])
                        nz = float(parts[4])
                        
                        # Normalize
                        length = math.sqrt(nx*nx + ny*ny + nz*nz)
                        if length > 0.0001:
                            normals.append((nx/length, ny/length, nz/length))
            
            return normals
            
        except:
            return []
    
    def is_corner_edge(self, current_edge, next_edge):
        """
        Check if moving from current_edge to next_edge crosses a corner.
        
        Args:
            current_edge (str): Current edge
            next_edge (str): Next potential edge
            
        Returns:
            bool: True if this is a corner
        """
        try:
            # Check edge directions
            current_dir = self.get_edge_direction(current_edge)
            next_dir = self.get_edge_direction(next_edge)
            
            if not self.vectors_similar(current_dir, next_dir):
                return True
            
            # Also check face normals if enabled
            if self.check_face_normals:
                current_normals = self.get_edge_face_normals(current_edge)
                next_normals = self.get_edge_face_normals(next_edge)
                
                # If faces have significantly different normals, it's a corner
                if current_normals and next_normals:
                    for n1 in current_normals:
                        for n2 in next_normals:
                            # Check angle between normals
                            dot = abs(n1[0]*n2[0] + n1[1]*n2[1] + n1[2]*n2[2])
                            angle = math.degrees(math.acos(min(1.0, max(-1.0, dot))))
                            
                            # If normals differ by more than tolerance, it's a corner
                            if angle > self.angle_tolerance:
                                return True
            
            return False
            
        except:
            return False
    
    def get_next_edge_in_loop(self, current_edge, previous_edge=None):
        """
        Get the next edge in the loop following the same direction.
        
        Args:
            current_edge (str): Current edge
            previous_edge (str): Previous edge to avoid going back
            
        Returns:
            str: Next edge name or None
        """
        try:
            # Get current edge direction
            current_dir = self.get_edge_direction(current_edge)
            if current_dir is None:
                return None
            
            # Get connected edges through vertices
            vertices = cmds.polyListComponentConversion(current_edge, toVertex=True)
            vertices = cmds.ls(vertices, flatten=True)
            
            # Get all edges connected to these vertices
            all_edges = []
            for vtx in vertices:
                connected = cmds.polyListComponentConversion(vtx, toEdge=True)
                connected = cmds.ls(connected, flatten=True)
                all_edges.extend(connected)
            
            # Remove duplicates and current edge
            unique_edges = list(set(all_edges))
            if current_edge in unique_edges:
                unique_edges.remove(current_edge)
            if previous_edge and previous_edge in unique_edges:
                unique_edges.remove(previous_edge)
            
            # Find edge with most similar direction that isn't a corner
            best_edge = None
            best_score = -1
            
            for edge in unique_edges:
                # Check if this would be a corner
                if self.is_corner_edge(current_edge, edge):
                    continue
                
                edge_dir = self.get_edge_direction(edge)
                if edge_dir is None:
                    continue
                
                # Calculate alignment score
                dot = abs(current_dir[0]*edge_dir[0] + 
                         current_dir[1]*edge_dir[1] + 
                         current_dir[2]*edge_dir[2])
                
                if dot > best_score:
                    best_score = dot
                    best_edge = edge
            
            return best_edge
            
        except:
            return None
    
    def select_loop_to_corner(self):
        """
        Select edge loop from current selection until corners.
        
        Returns:
            bool: True if successful
        """
        try:
            # Get selected edges
            selection = cmds.ls(selection=True, flatten=True)
            
            if not selection:
                show_viewport_message("No edges selected")
                return False
            
            # Filter to edges only
            edges = cmds.filterExpand(selection, selectionMask=32)
            
            if not edges:
                show_viewport_message("Please select edges")
                return False
            
            # Process each selected edge
            all_loop_edges = set()
            
            for start_edge in edges:
                loop_edges = [start_edge]
                visited = {start_edge}
                
                # Extend forward
                current = start_edge
                previous = None
                
                while True:
                    next_edge = self.get_next_edge_in_loop(current, previous)
                    
                    if next_edge is None or next_edge in visited:
                        break
                    
                    loop_edges.append(next_edge)
                    visited.add(next_edge)
                    previous = current
                    current = next_edge
                
                # Extend backward
                current = start_edge
                previous = None
                
                while True:
                    next_edge = self.get_next_edge_in_loop(current, previous)
                    
                    # Try to find the "other" direction
                    if next_edge and next_edge not in visited:
                        loop_edges.append(next_edge)
                        visited.add(next_edge)
                        previous = current
                        current = next_edge
                    else:
                        break
                
                # Add all found edges
                all_loop_edges.update(loop_edges)
            
            # Select all found edges
            if all_loop_edges:
                cmds.select(list(all_loop_edges), replace=True)
                show_viewport_message(f"Selected {len(all_loop_edges)} edges to corners")
                return True
            else:
                show_viewport_message("No loop edges found")
                return False
                
        except Exception as e:
            show_viewport_message(f"Error: {str(e)}")
            print(f"Error: {e}")
            return False


class EdgeLoopToCornerUI(_AbClickAway, QtWidgets.QWidget):
    """
    Compact UI for edge loop to corner selection.
    """
    
    def __init__(self, parent=None):
        """Initialize the compact UI."""
        super(EdgeLoopToCornerUI, self).__init__(parent or maya_main_window())
        
        # Window properties
        self.window_title = "Loop to Corner"
        self.setWindowTitle(self.window_title)
        self.setWindowFlags(QtCore.Qt.FramelessWindowHint | QtCore.Qt.Window)
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        
        # Drag functionality
        self._drag_pos = None
        self.setFixedSize(200, 120)
        
        # Maya-style gray color scheme
        self.colors = {
            'bg_primary': '#393939',
            'bg_secondary': '#4A4A4A',
            'accent': '#5A9FD4',
            'accent_hover': '#6BB6E8',
            'success': '#5CB85C',
            'warning': '#F0AD4E',
            'danger': '#D9534F',
            'text': '#CCCCCC',
            'text_muted': '#888888'
        }
        
        # Font size
        self.base_font_size = 13
        
        # Create tool instance
        self.tool = EdgeLoopToCornerSimple()
        
        self.build_ui()
        
        # Position window
        self.move(520, 226)
    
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
        
        # Add stretch at bottom
        main_layout.addStretch()
    
    def _update_styles(self):
        """Update styles."""
        self.setStyleSheet(f"""
            QWidget {{
                background-color: {self.colors['bg_primary']};
                border-radius: 8px;
                color: {self.colors['text']};
                font-family: 'Segoe UI', Arial, sans-serif;
                font-size: {self.base_font_size}px;
            }}
            
            QLabel {{
                background-color: transparent;
                border: none;
                padding: 1px;
            }}
            
            QPushButton {{
                background-color: {self.colors['bg_secondary']};
                color: {self.colors['text']};
                border-radius: 4px;
                padding: 4px 6px;
                font-weight: bold;
                border: 1px solid {self.colors['bg_secondary']};
                font-size: {self.base_font_size - 1}px;
            }}
            
            QPushButton:hover {{
                border: 1px solid {self.colors['accent']};
            }}
            
            QSlider::groove:horizontal {{
                height: 6px;
                background: {self.colors['bg_secondary']};
                border-radius: 3px;
            }}
            
            QSlider::handle:horizontal {{
                background: {self.colors['accent']};
                border: 2px solid {self.colors['bg_primary']};
                width: 14px;
                height: 14px;
                margin: -5px 0;
                border-radius: 7px;
            }}
            
            QToolTip {{
                background-color: {self.colors['bg_primary']};
                color: {self.colors['text']};
                border: 1px solid {self.colors['accent']};
                border-radius: 4px;
                padding: 6px;
                font-size: {self.base_font_size}px;
            }}
        """)
    
    def _create_header(self, parent_layout):
        """Create compact header."""
        header_layout = QtWidgets.QHBoxLayout()
        header_layout.setSpacing(3)
        
        # Title
        title_label = QtWidgets.QLabel(self.window_title)
        title_label.setStyleSheet(f"""
            QLabel {{
                font-size: {self.base_font_size + 1}px; 
                font-weight: bold;
                color: {self.colors['text']};
            }}
        """)
        
        # Settings button
        settings_btn = QtWidgets.QPushButton("⚙")
        settings_btn.setFixedSize(18, 18)
        settings_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['warning']};
                color: white;
                border-radius: 9px;
                font-size: 11px;
                padding: 0px;
                border: none;
            }}
            QPushButton:hover {{
                background-color: #F2A659;
            }}
        """)
        settings_btn.clicked.connect(self._show_settings)
        settings_btn.setToolTip("Adjust angle tolerance")
        
        # Help button
        help_btn = QtWidgets.QPushButton("?")
        help_btn.setFixedSize(18, 18)
        help_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['accent']};
                color: white;
                border-radius: 9px;
                font-size: 11px;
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
        close_btn.setFixedSize(18, 18)
        close_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['danger']};
                color: white;
                border-radius: 9px;
                font-size: 13px;
                padding: 0px;
                border: none;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: #D95959;
            }}
        """)
        close_btn.clicked.connect(self.close)
        close_btn.setToolTip("Close")
        
        header_layout.addWidget(title_label)
        header_layout.addStretch()
        header_layout.addWidget(settings_btn)
        header_layout.addWidget(help_btn)
        header_layout.addWidget(close_btn)
        
        parent_layout.addLayout(header_layout)
    
    def _create_main_content(self, parent_layout):
        """Create the main content area."""
        # Info text
        info_label = QtWidgets.QLabel("Select edge(s)")
        info_label.setStyleSheet(f"""
            QLabel {{
                font-size: {self.base_font_size - 2}px;
                color: {self.colors['text_muted']};
            }}
        """)
        info_label.setAlignment(QtCore.Qt.AlignCenter)
        parent_layout.addWidget(info_label)
        
        # Execute button
        execute_btn = QtWidgets.QPushButton("Select Loop to Corner")
        execute_btn.setFixedHeight(30)
        execute_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['success']};
                color: white;
                font-size: {self.base_font_size}px;
            }}
            QPushButton:hover {{
                background-color: #3DBD73;
            }}
        """)
        execute_btn.clicked.connect(self._execute)
        parent_layout.addWidget(execute_btn)
    
    def _execute(self):
        """Execute the loop selection."""
        self.tool.select_loop_to_corner()
    
    def _show_settings(self):
        """Show settings dialog."""
        settings = QtWidgets.QDialog(self)
        settings.setWindowTitle("Settings")
        settings.setModal(False)
        settings.setFixedSize(300, 220)
        settings.setStyleSheet(f"""
            QDialog {{ 
                background-color: {self.colors['bg_primary']}; 
                color: {self.colors['text']}; 
            }}
            QLabel {{
                color: {self.colors['text']};
            }}
        """)
        
        # Position dialog
        main_rect = self.geometry()
        main_global_pos = self.mapToGlobal(self.rect().topLeft())
        
        x = main_global_pos.x() + main_rect.width() + 15
        y = main_global_pos.y()
        
        desktop = QtWidgets.QApplication.desktop()
        screen_rect = desktop.availableGeometry()
        if x + 300 > screen_rect.right():
            x = main_global_pos.x() - 315
        
        settings.move(x, y)
        
        layout = QtWidgets.QVBoxLayout(settings)
        layout.setSpacing(10)
        layout.setContentsMargins(15, 15, 15, 15)
        
        # Title
        title_label = QtWidgets.QLabel("Corner Detection")
        title_label.setStyleSheet(f"font-size: {self.base_font_size + 1}px; font-weight: bold;")
        layout.addWidget(title_label)
        
        # Angle tolerance
        tolerance_label = QtWidgets.QLabel(f"Angle: {int(self.tool.angle_tolerance)}°")
        
        tolerance_slider = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        tolerance_slider.setMinimum(5)
        tolerance_slider.setMaximum(45)
        tolerance_slider.setValue(int(self.tool.angle_tolerance))
        tolerance_slider.setStyleSheet(f"""
            QSlider::groove:horizontal {{
                height: 6px;
                background: {self.colors['bg_secondary']};
                border-radius: 3px;
            }}
            QSlider::handle:horizontal {{
                background: {self.colors['accent']};
                width: 14px;
                height: 14px;
                margin: -5px 0;
                border-radius: 7px;
            }}
        """)
        
        def update_tolerance(value):
            tolerance_label.setText(f"Angle: {value}°")
            self.tool.angle_tolerance = float(value)
        
        tolerance_slider.valueChanged.connect(update_tolerance)
        
        layout.addWidget(tolerance_label)
        layout.addWidget(tolerance_slider)
        
        # Face normal checking
        face_normal_cb = QtWidgets.QCheckBox("Check face normals (better corner detection)")
        face_normal_cb.setChecked(self.tool.check_face_normals)
        face_normal_cb.setStyleSheet(f"""
            QCheckBox {{
                color: {self.colors['text']};
                font-size: 11px;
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
        
        def toggle_face_normals(state):
            self.tool.check_face_normals = (state == QtCore.Qt.Checked)
        
        face_normal_cb.stateChanged.connect(toggle_face_normals)
        layout.addWidget(face_normal_cb)
        
        # Info
        info_label = QtWidgets.QLabel(
            "Lower angle = stops at gentle curves\n"
            "Higher angle = only stops at sharp corners\n\n"
            "Face normals = more accurate corner detection"
        )
        info_label.setStyleSheet(f"font-size: 10px; color: {self.colors['text_muted']};")
        info_label.setWordWrap(True)
        layout.addWidget(info_label)
        
        layout.addStretch()
        
        # Close button
        close_btn = QtWidgets.QPushButton("Close")
        close_btn.setFixedHeight(26)
        close_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['accent']}; 
                color: white;
            }}
            QPushButton:hover {{
                background-color: {self.colors['accent_hover']};
            }}
        """)
        close_btn.clicked.connect(settings.close)
        layout.addWidget(close_btn)
        
        settings.show()
    
    def _show_help(self):
        """Show help dialog."""
        help_dialog = QtWidgets.QDialog(self)
        help_dialog.setWindowTitle("Help")
        help_dialog.setFixedSize(340, 380)
        help_dialog.setStyleSheet(f"""
            QDialog {{ 
                background-color: {self.colors['bg_primary']}; 
                color: {self.colors['text']}; 
            }}
        """)
        
        # Position dialog
        main_rect = self.geometry()
        main_global_pos = self.mapToGlobal(self.rect().topLeft())
        
        x = main_global_pos.x() + main_rect.width() + 15
        y = main_global_pos.y()
        
        desktop = QtWidgets.QApplication.desktop()
        screen_rect = desktop.availableGeometry()
        if x + 340 > screen_rect.right():
            x = main_global_pos.x() - 355
        
        help_dialog.move(x, y)
        
        layout = QtWidgets.QVBoxLayout(help_dialog)
        layout.setSpacing(12)
        layout.setContentsMargins(15, 15, 15, 15)
        
        # Help text
        help_text = QtWidgets.QLabel("""
<b>Edge Loop to Corner (3ds Max Style)</b><br><br>
<b>What it does:</b><br>
Selects an entire edge loop from your selection, but automatically stops at corners where the edge direction changes.<br><br>
<b>How to use:</b><br>
1. Select one or more edges<br>
2. Click "Select Loop to Corner"<br>
3. The entire loop is selected until corners<br><br>
<b>Settings:</b><br>
• <b>Angle Tolerance:</b> Controls corner sensitivity (5-45°)<br>
• <b>Check Face Normals:</b> Uses face angles for more accurate corner detection (recommended)<br><br>
<b>Corner Detection:</b><br>
The tool detects corners by checking both edge direction changes AND face normal angles. This ensures it stops at both sharp and gradual corners.<br><br>
<b>Perfect for:</b><br>
• Selecting edge loops on rounded geometry<br>
• Stopping at hard edges/corners<br>
• Quick box modeling workflows<br><br>
<i>Created by ameneu and AI<br>
November 2025 - v.n03_001</i>
        """)
        help_text.setWordWrap(True)
        help_text.setStyleSheet(f"font-size: 11px; padding: 4px;")
        
        layout.addWidget(help_text)
        
        # Close button
        close_btn = QtWidgets.QPushButton("Close")
        close_btn.setFixedHeight(28)
        close_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['accent']}; 
                color: white;
            }}
            QPushButton:hover {{
                background-color: {self.colors['accent_hover']};
            }}
        """)
        close_btn.clicked.connect(help_dialog.close)
        layout.addWidget(close_btn)
        
        help_dialog.show()
    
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
    Show the edge loop to corner UI.
    
    Returns:
        EdgeLoopToCornerUI: The UI instance
    """
    global loop_corner_ui
    try:
        loop_corner_ui.close()
    except:
        pass
    
    loop_corner_ui = EdgeLoopToCornerUI()
    loop_corner_ui.show()
    return loop_corner_ui


# Auto-executable line
if __name__ == "__main__":
    show_ui()

# ── Callable entry point ──────────────────────────────────────────────────
show = show_ui  # alias — call: import ab_edgeLoopToCorner_v01; ab_edgeLoopToCorner_v01.show()
