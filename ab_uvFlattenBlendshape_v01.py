#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_uvFlattenBlendshape_v01.py  (was ab_UVFlattenBlendshape)
"""
UV Flatten Blendshape Tool
==========================

A tool that flattens an object to the ground floor based on UVs and creates a blendshape.

This tool creates two versions of your mesh:
- A flattened version matching the UV layout (visible)
- A cut version with separated UV shells (hidden)
Then creates a blendshape between them for morphing effects.

Usage:
    Select a mesh object and click "Create Flatten Setup"

Requirements:
    * Maya 2017+ (for PySide2 support)
    * Object must have valid UV coordinates

Notes:
    Script created by ameneu and Claude Sonnet 4.5
    Date: 2025-10-31
    Version: n01_003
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
        print(f"Tool: {message}")


class UVFlattenBlendshapeTool(_AbClickAway, QtWidgets.QWidget):
    """
    UV Flatten Blendshape Tool - Creates flattened mesh based on UVs with blendshape.
    """
    
    def __init__(self, parent=None):
        """Initialize the UV Flatten Blendshape Tool."""
        super(UVFlattenBlendshapeTool, self).__init__(parent or maya_main_window())
        
        # Window properties
        self.window_title = "UV Flatten Blendshape"
        self.setWindowTitle(self.window_title)
        self.setWindowFlags(QtCore.Qt.FramelessWindowHint | QtCore.Qt.Window)
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        
        # Drag functionality
        self._drag_pos = None
        self.setFixedSize(280, 290)
        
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
        
        # Store created objects
        self.created_flat_obj = None
        self.created_cut_obj = None
        self.blendshape_node = None
        
        # Set window position
        self.move(520, 226)
        
        self.build_ui()
    
    def build_ui(self):
        """Create the main user interface."""
        self._update_styles()
        
        main_layout = QtWidgets.QVBoxLayout(self)
        main_layout.setContentsMargins(8, 8, 8, 8)
        main_layout.setSpacing(6)
        
        # Create header
        self._create_header(main_layout)
        
        # Create main content area
        self._create_main_content(main_layout)
        
        # Add stretch at bottom
        main_layout.addStretch()
    
    def _update_styles(self):
        """Update styles with current font size."""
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
                padding: 6px 8px;
                font-weight: bold;
                border: 1px solid {self.colors['bg_secondary']};
                font-size: {self.base_font_size - 1}px;
            }}
            
            QPushButton:hover {{
                border: 1px solid {self.colors['accent']};
            }}
            
            QCheckBox {{
                color: {self.colors['text']};
                font-size: {self.base_font_size - 1}px;
                spacing: 8px;
            }}
            
            QCheckBox::indicator {{
                width: 16px;
                height: 16px;
                border-radius: 3px;
                border: 2px solid {self.colors['accent']};
                background-color: {self.colors['bg_primary']};
            }}
            
            QCheckBox::indicator:checked {{
                background-color: {self.colors['success']};
                border: 2px solid {self.colors['success']};
            }}
            
            QSpinBox {{
                background-color: {self.colors['bg_secondary']};
                border: 1px solid {self.colors['bg_secondary']};
                border-radius: 3px;
                padding: 4px;
                font-size: {self.base_font_size - 1}px;
                color: {self.colors['text']};
            }}
            
            QSpinBox:focus {{
                border: 1px solid {self.colors['accent']};
            }}
            
            QComboBox {{
                background-color: {self.colors['bg_secondary']};
                border: 1px solid {self.colors['bg_secondary']};
                border-radius: 3px;
                padding: 4px;
                font-size: {self.base_font_size - 1}px;
                color: {self.colors['text']};
            }}
            
            QComboBox:hover {{
                border: 1px solid {self.colors['accent']};
            }}
            
            QComboBox::drop-down {{
                border: none;
                width: 20px;
            }}
            
            QComboBox::down-arrow {{
                image: none;
                border-left: 4px solid transparent;
                border-right: 4px solid transparent;
                border-top: 5px solid {self.colors['text']};
                margin-right: 5px;
            }}
            
            QComboBox QAbstractItemView {{
                background-color: {self.colors['bg_secondary']};
                color: {self.colors['text']};
                selection-background-color: {self.colors['accent']};
                border: 1px solid {self.colors['accent']};
            }}
            
            QFrame {{
                background-color: {self.colors['bg_secondary']};
                border-radius: 4px;
                border: 1px solid {self.colors['bg_secondary']};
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
        """Create compact header with title and control buttons."""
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
        
        # Help button
        help_btn = QtWidgets.QPushButton("?")
        help_btn.setFixedSize(20, 20)
        help_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['accent']};
                color: white;
                border-radius: 10px;
                font-size: {self.base_font_size - 1}px;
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
                background-color: #D95959;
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
        """Create the main content area."""
        # Content frame
        content_frame = QtWidgets.QFrame()
        content_frame.setStyleSheet(f"""
            QFrame {{
                background-color: {self.colors['bg_secondary']};
                border-radius: 6px;
                padding: 8px;
            }}
        """)
        
        content_layout = QtWidgets.QVBoxLayout(content_frame)
        content_layout.setContentsMargins(8, 8, 8, 8)
        content_layout.setSpacing(8)
        
        # Info label
        info_label = QtWidgets.QLabel("Select a mesh with UVs")
        info_label.setStyleSheet(f"""
            QLabel {{
                font-size: {self.base_font_size - 1}px;
                color: {self.colors['text_muted']};
            }}
        """)
        info_label.setAlignment(QtCore.Qt.AlignCenter)
        content_layout.addWidget(info_label)
        
        # Scale mode
        scale_mode_layout = QtWidgets.QHBoxLayout()
        scale_mode_label = QtWidgets.QLabel("Scale:")
        scale_mode_label.setFixedWidth(50)
        
        self.scale_mode_combo = QtWidgets.QComboBox()
        self.scale_mode_combo.addItems(["Match Original Size", "Custom Multiplier"])
        self.scale_mode_combo.setToolTip("Match Original Size preserves mesh proportions")
        self.scale_mode_combo.currentIndexChanged.connect(self._on_scale_mode_changed)
        
        scale_mode_layout.addWidget(scale_mode_label)
        scale_mode_layout.addWidget(self.scale_mode_combo)
        content_layout.addLayout(scale_mode_layout)
        
        # Custom scale multiplier (hidden by default)
        self.scale_layout = QtWidgets.QHBoxLayout()
        scale_label = QtWidgets.QLabel("Multiplier:")
        scale_label.setFixedWidth(70)
        
        self.scale_spin = QtWidgets.QSpinBox()
        self.scale_spin.setRange(1, 100)
        self.scale_spin.setValue(10)
        self.scale_spin.setToolTip("Scale multiplier for flattened mesh (UVs are 0-1 range)")
        
        self.scale_layout.addWidget(scale_label)
        self.scale_layout.addWidget(self.scale_spin)
        content_layout.addLayout(self.scale_layout)
        
        # Hide custom scale by default
        scale_label.hide()
        self.scale_spin.hide()
        
        # Auto open shape editor checkbox
        self.auto_open_cb = QtWidgets.QCheckBox("Auto-open Shape Editor")
        self.auto_open_cb.setChecked(True)
        content_layout.addWidget(self.auto_open_cb)
        
        # Merge vertices checkbox (addresses mopKnit's known issue)
        self.merge_verts_cb = QtWidgets.QCheckBox("Merge Split Vertices")
        self.merge_verts_cb.setChecked(False)
        self.merge_verts_cb.setToolTip("Weld vertices back together after flattening (cleaner geometry)")
        content_layout.addWidget(self.merge_verts_cb)
        
        # Create button
        create_btn = QtWidgets.QPushButton("Create Flatten Setup")
        create_btn.setFixedHeight(32)
        create_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['success']};
                color: white;
                font-size: {self.base_font_size}px;
            }}
            QPushButton:hover {{
                background-color: #3DBD73;
            }}
        """)
        create_btn.clicked.connect(self._create_flatten_setup)
        content_layout.addWidget(create_btn)
        
        # Clean button
        clean_btn = QtWidgets.QPushButton("Clean (Remove Created Objects)")
        clean_btn.setFixedHeight(28)
        clean_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['danger']};
                color: white;
                font-size: {self.base_font_size - 1}px;
            }}
            QPushButton:hover {{
                background-color: #D95959;
            }}
        """)
        clean_btn.clicked.connect(self._clean_objects)
        content_layout.addWidget(clean_btn)
        
        parent_layout.addWidget(content_frame)
    
    def _on_scale_mode_changed(self, index):
        """Toggle visibility of custom scale multiplier."""
        # Get widgets from layout
        scale_label = self.scale_layout.itemAt(0).widget()
        scale_spin = self.scale_layout.itemAt(1).widget()
        
        if index == 0:  # Match Original Size
            scale_label.hide()
            scale_spin.hide()
        else:  # Custom Multiplier
            scale_label.show()
            scale_spin.show()
    
    def _create_flatten_setup(self):
        """Create the UV flatten blendshape setup."""
        try:
            # Get selection
            selection = cmds.ls(selection=True, type='transform')
            if not selection:
                show_viewport_message("Please select a mesh object")
                return
            
            original_obj = selection[0]
            
            # Verify it has UVs
            shapes = cmds.listRelatives(original_obj, shapes=True, noIntermediate=True)
            if not shapes:
                show_viewport_message("Selected object has no shape")
                return
            
            # Check for UVs
            uv_count = cmds.polyEvaluate(original_obj, uvcoord=True)
            if not uv_count or uv_count == 0:
                show_viewport_message("Selected object has no UVs")
                return
            
            show_viewport_message("Creating flatten setup...")
            
            # Calculate scale based on mode
            if self.scale_mode_combo.currentIndex() == 0:  # Match Original Size
                # Get original mesh bounding box to determine appropriate scale
                bbox = cmds.exactWorldBoundingBox(original_obj)
                orig_width = bbox[3] - bbox[0]   # X dimension
                orig_height = bbox[4] - bbox[1]  # Y dimension
                orig_depth = bbox[5] - bbox[2]   # Z dimension
                
                # Use the largest dimension for scaling reference
                orig_max_dim = max(orig_width, orig_height, orig_depth)
                
                # Scale by 1.8x for better visual proportions
                # This makes the flattened UV layout match the original size better
                scale_mult = orig_max_dim * 1.8
            else:  # Custom Multiplier
                scale_mult = self.scale_spin.value()
            
            # Step 1: Duplicate the object for the cut version
            cut_obj = cmds.duplicate(original_obj, name=original_obj + "_cut")[0]
            
            # Step 2: Split vertices that have multiple UV coordinates
            # This is crucial for poles and UV seams
            # At sphere poles, one vertex has many different UV coordinates
            
            show_viewport_message("Splitting vertices at UV seams and poles...")
            
            # Get all vertices
            vertex_count = cmds.polyEvaluate(cut_obj, vertex=True)
            vertices_to_split = []
            
            # Check each vertex to see if it has multiple UV coordinates
            for i in range(vertex_count):
                vtx_name = f"{cut_obj}.vtx[{i}]"
                
                # Convert vertex to its UV points
                uv_points = cmds.polyListComponentConversion(vtx_name, 
                                                             fromVertex=True, 
                                                             toUV=True)
                if uv_points:
                    uv_points = cmds.ls(uv_points, flatten=True)
                    
                    # If a vertex has more than one UV point, it needs to be split
                    # This happens at poles and UV seams
                    if len(uv_points) > 1:
                        # Check if the UV coordinates are actually different
                        uv_coords = []
                        for uv in uv_points:
                            uv_pos = cmds.polyEditUV(uv, query=True)
                            if uv_pos:
                                uv_coords.append((uv_pos[0], uv_pos[1]))
                        
                        # If we have different UV coordinates for this vertex, split it
                        unique_coords = set(uv_coords)
                        if len(unique_coords) > 1:
                            vertices_to_split.append(vtx_name)
            
            # Split all vertices that need splitting
            if vertices_to_split:
                cmds.select(vertices_to_split, replace=True)
                cmds.polySplitVertex()
                cmds.select(clear=True)
                show_viewport_message(f"Split {len(vertices_to_split)} vertices")
            
            # Step 3: Duplicate for the flat version
            flat_obj = cmds.duplicate(cut_obj, name=original_obj + "_flat")[0]
            
            # Step 4: Flatten the mesh to match UV layout
            # The key is to iterate through UV POINTS (.map[]), not vertices!
            # Each UV point maps to a vertex, handling UV seams correctly
            
            num_uvs = cmds.polyEvaluate(flat_obj, uvcoord=True)
            
            show_viewport_message(f"Flattening {num_uvs} UV points...")
            
            # Iterate through each UV map point
            for i in range(num_uvs):
                try:
                    # Get the UV coordinates for this map point
                    uv_name = f"{flat_obj}.map[{i}]"
                    uv_pos = cmds.polyEditUV(uv_name, query=True)
                    
                    if uv_pos and len(uv_pos) >= 2:
                        # Convert this UV point to its corresponding vertex
                        geo_vert = cmds.polyListComponentConversion(uv_name, 
                                                                    fromUV=True, 
                                                                    toVertex=True)
                        if geo_vert:
                            geo_vert = cmds.ls(geo_vert, flatten=True)[0]
                            
                            # Set vertex position to UV coordinates (scaled)
                            new_x = uv_pos[0] * scale_mult
                            new_y = uv_pos[1] * scale_mult
                            cmds.xform(geo_vert, worldSpace=True, 
                                      translation=[new_x, new_y, 0])
                except:
                    continue
            
            # Step 4.5: Merge vertices if option is enabled (fixes mopKnit's known issue)
            if self.merge_verts_cb.isChecked():
                try:
                    # Select all vertices
                    cmds.select(f"{flat_obj}.vtx[*]", replace=True)
                    # Merge vertices that are very close together (0.001 threshold)
                    cmds.polyMergeVertex(distance=0.001, alwaysMergeTwoVertices=False, 
                                        constructionHistory=False)
                    cmds.select(clear=True)
                except:
                    pass
            
            # Step 5: Hide the cut object, keep flat visible
            cmds.hide(cut_obj)
            cmds.showHidden(flat_obj)
            
            # Step 6: Create blendshape from flat to cut
            # Blendshape syntax: target(s) first, then base
            blendshape_node = cmds.blendShape(cut_obj, flat_obj, name=f"{original_obj}_flattenBS", 
                                             frontOfChain=False, origin="world")[0]
            
            # Store created objects
            self.created_flat_obj = flat_obj
            self.created_cut_obj = cut_obj
            self.blendshape_node = blendshape_node
            
            # Select the flat object
            cmds.select(flat_obj, replace=True)
            
            # Step 7: Open Shape Editor if checkbox is enabled
            if self.auto_open_cb.isChecked():
                try:
                    # Open Shape Editor
                    cmds.ShapeEditor()
                except:
                    print("Could not open Shape Editor automatically")
            
            show_viewport_message(f"Flatten setup created! Blend: {blendshape_node}")
            
        except Exception as e:
            error_msg = f"Error creating flatten setup: {str(e)}"
            show_viewport_message(error_msg)
            print(error_msg)
            import traceback
            traceback.print_exc()
    
    def _clean_objects(self):
        """Remove all created objects."""
        try:
            objects_to_delete = []
            
            if self.created_flat_obj and cmds.objExists(self.created_flat_obj):
                objects_to_delete.append(self.created_flat_obj)
            
            if self.created_cut_obj and cmds.objExists(self.created_cut_obj):
                objects_to_delete.append(self.created_cut_obj)
            
            if objects_to_delete:
                cmds.delete(objects_to_delete)
                show_viewport_message(f"Cleaned {len(objects_to_delete)} object(s)")
                
                # Reset stored objects
                self.created_flat_obj = None
                self.created_cut_obj = None
                self.blendshape_node = None
            else:
                show_viewport_message("No created objects to clean")
                
        except Exception as e:
            error_msg = f"Error cleaning objects: {str(e)}"
            show_viewport_message(error_msg)
            print(error_msg)
    
    def _show_help(self):
        """Show help dialog."""
        help_dialog = QtWidgets.QDialog()
        help_dialog.setWindowTitle("Help")
        help_dialog.setFixedSize(400, 540)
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
        if x + 400 > screen_rect.right():
            x = main_global_pos.x() - 415
        
        help_dialog.move(x, y)
        
        layout = QtWidgets.QVBoxLayout(help_dialog)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 20, 20, 20)
        
        # Help text
        help_text = QtWidgets.QLabel("""
<b>UV Flatten Blendshape Tool</b><br><br>

<b>What it does:</b><br>
Creates a flattened mesh that exactly matches your UV layout 
(as shown in the UV Editor), with proper pole handling and a 
blendshape to morph between flat and 3D versions.<br><br>

<b>How it works:</b><br>
1. Duplicates your selected mesh<br>
2. Intelligently splits vertices that have multiple UV coords<br>
   (handles poles, seams, and UV borders)<br>
3. Flattens mesh to match UV layout exactly<br>
4. Each UV map point moves to its coordinate position<br>
5. Optionally merges vertices for cleaner geometry<br>
6. Sets up a blendshape from flat to cut version<br><br>

<b>Usage:</b><br>
• Select a mesh with valid UVs<br>
• Choose "Match Original Size" (uses mesh size as scale)<br>
• Or choose "Custom Multiplier" for manual control<br>
• Enable "Merge Split Vertices" if desired<br>
• Click "Create Flatten Setup"<br>
• Use Shape Editor to blend between states<br><br>

<b>Pole Handling:</b><br>
Sphere poles (and similar) are properly split so they<br>
spread out in zigzag pattern, not collapse to points.<br><br>

<b>Scale Modes:</b><br>
• <b>Match Original Size:</b> Scales UV layout to be<br>
  approximately the same size as original mesh<br>
• <b>Custom Multiplier:</b> Manual scale control<br><br>

<b>Example:</b><br>
A sphere flattens to a rectangular strip with<br>
zigzag edges at top/bottom (poles), matching UV Editor.<br><br>

<i>Created by ameneu and Claude Sonnet 4.5<br>
Inspired by mopKnit (MoP, 2008)<br>
October 2025 - v.n01_003</i>
        """)
        help_text.setWordWrap(True)
        help_text.setStyleSheet(f"font-size: {self.base_font_size - 1}px; padding: 6px;")
        
        layout.addWidget(help_text)
        
        # Close button
        close_btn = QtWidgets.QPushButton("Close")
        close_btn.setFixedHeight(32)
        close_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['accent']}; 
                color: white; 
                font-size: {self.base_font_size}px;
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
    Convenience function to show the UV Flatten Blendshape Tool.
    
    Returns:
        UVFlattenBlendshapeTool: The UI instance
    """
    global uv_flatten_tool
    try:
        uv_flatten_tool.close()
    except:
        pass
    
    uv_flatten_tool = UVFlattenBlendshapeTool()
    uv_flatten_tool.show()
    return uv_flatten_tool


# Auto-executable line
if __name__ == "__main__":
    show_ui()

# ── Callable entry point ──────────────────────────────────────────────────
show = show_ui  # alias — call: import ab_uvFlattenBlendshape_v01; ab_uvFlattenBlendshape_v01.show()
