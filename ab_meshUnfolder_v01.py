#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_meshUnfolder_v01.py  (was ab_MeshUnfolder)
"""
Mesh Unfolder
=============

A tool that unfolds 3D meshes to match UV layout with blendshape morphing.

This tool creates two versions of your mesh:
- An unfolded version matching the UV layout (visible)
- A cut version with separated UV shells (hidden)
Then creates a blendshape between them for morphing effects.

New in v03:
- Fixed "Match Original Size" to truly match mesh dimensions
- Proper UV bounding box calculation for accurate scaling
- Offset slider with 5-unit increments (0-100, default 10)
- Multiple object batch processing
- _AB_flat and _AB_cut naming convention
- Auto Wrap Sel. + Manual Wrap Tool buttons
- Clean Last (session) and Clean All buttons

New in v04:
- Intelligent Auto Wrap selection detection
- Select wrap targets, then shift-select driver _AB_flat mesh
- Auto-detects which flat mesh to use based on selection order
- Renamed to "Mesh Unfolder" with "UNFOLD MESH" button

Usage:
    Select a mesh object and click "UNFOLD MESH"

Requirements:
    * Maya 2017+ (for PySide2 support)
    * Object must have valid UV coordinates

Notes:
    Script created by ameneu and AI
    Date: 2025-11-16
    Version: n04_001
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
        self.window_title = "Mesh Unfolder"
        self.setWindowTitle(self.window_title)
        self.setWindowFlags(QtCore.Qt.FramelessWindowHint | QtCore.Qt.Window)
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        
        # Drag functionality
        self._drag_pos = None
        self.setFixedSize(280, 430)
        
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
        self.original_obj = None
        
        # Track all objects created in current session
        self.session_flat_objs = []
        self.session_cut_objs = []
        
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
            
            QSlider::groove:horizontal {{
                height: 6px;
                background: {self.colors['bg_secondary']};
                border-radius: 3px;
            }}
            
            QSlider::handle:horizontal {{
                background: {self.colors['accent']};
                border: 2px solid {self.colors['bg_primary']};
                width: 16px;
                height: 16px;
                margin: -6px 0;
                border-radius: 8px;
            }}
            
            QSlider::handle:horizontal:hover {{
                background: {self.colors['accent_hover']};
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
        
        # Flatten axis selection
        axis_layout = QtWidgets.QHBoxLayout()
        axis_label = QtWidgets.QLabel("Flatten:")
        axis_label.setFixedWidth(50)
        
        self.axis_combo = QtWidgets.QComboBox()
        self.axis_combo.addItems(["XY (Front View)", "XZ (Top View)", "YZ (Side View)"])
        self.axis_combo.setToolTip("Choose which plane to flatten to")
        
        axis_layout.addWidget(axis_label)
        axis_layout.addWidget(self.axis_combo)
        content_layout.addLayout(axis_layout)
        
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
        
        # Place next to original with slider
        place_layout = QtWidgets.QVBoxLayout()
        place_layout.setSpacing(4)
        
        self.place_next_cb = QtWidgets.QCheckBox("Place Next to Original")
        self.place_next_cb.setChecked(True)  # Default ON
        self.place_next_cb.setToolTip("Position flattened mesh away from original")
        
        # Offset slider with value on top
        offset_container = QtWidgets.QVBoxLayout()
        offset_container.setSpacing(6)  # More space between rows
        
        # Top row: Label and Value
        offset_top_row = QtWidgets.QHBoxLayout()
        offset_top_row.setSpacing(4)
        
        offset_label = QtWidgets.QLabel("Offset:")
        offset_label.setAlignment(QtCore.Qt.AlignCenter)
        offset_label.setFixedHeight(32)
        offset_label.setStyleSheet(f"""
            QLabel {{
                color: white;
                background-color: {self.colors['bg_secondary']};
                font-size: {self.base_font_size}px;
                font-weight: bold;
                border-radius: 4px;
                padding: 6px;
            }}
        """)
        
        self.offset_value = QtWidgets.QLabel("10")
        self.offset_value.setAlignment(QtCore.Qt.AlignCenter)
        self.offset_value.setFixedWidth(50)
        self.offset_value.setFixedHeight(32)
        self.offset_value.setStyleSheet(f"""
            QLabel {{
                color: white;
                background-color: {self.colors['accent']};
                font-weight: bold;
                font-size: 18px;
                border-radius: 4px;
                padding: 6px;
            }}
        """)
        
        offset_top_row.addWidget(offset_label)
        offset_top_row.addStretch()
        offset_top_row.addWidget(self.offset_value)
        
        # Slider below
        self.offset_slider = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self.offset_slider.setMinimum(0)
        self.offset_slider.setMaximum(100)
        self.offset_slider.setValue(10)  # Default 10
        self.offset_slider.setSingleStep(5)
        self.offset_slider.setPageStep(5)
        self.offset_slider.setFixedHeight(24)  # Taller slider
        self.offset_slider.setTickPosition(QtWidgets.QSlider.NoTicks)  # Remove ticks
        self.offset_slider.setToolTip("Offset distance in units (0-100)")
        self.offset_slider.setStyleSheet(f"""
            QSlider {{
                background: transparent;
            }}
            QSlider::groove:horizontal {{
                height: 8px;
                background: {self.colors['bg_secondary']};
                border-radius: 4px;
                border: 1px solid {self.colors['accent']};
            }}
            QSlider::handle:horizontal {{
                background: {self.colors['accent']};
                border: 2px solid {self.colors['bg_primary']};
                width: 18px;
                height: 18px;
                margin: -6px 0;
                border-radius: 9px;
            }}
            QSlider::handle:horizontal:hover {{
                background: {self.colors['accent_hover']};
            }}
            QSlider::sub-page:horizontal {{
                background: {self.colors['accent']};
                border-radius: 4px;
            }}
        """)
        
        # Connect slider to update label
        self.offset_slider.valueChanged.connect(self._on_offset_changed)
        
        offset_container.addLayout(offset_top_row)
        offset_container.addWidget(self.offset_slider)
        
        place_layout.addWidget(self.place_next_cb)
        place_layout.addLayout(offset_container)
        
        content_layout.addLayout(place_layout)
        
        # Auto open shape editor checkbox
        self.auto_open_cb = QtWidgets.QCheckBox("Auto-open Shape Editor")
        self.auto_open_cb.setChecked(True)
        self.auto_open_cb.setToolTip("Automatically open Shape Editor after unfolding to adjust blendshape weight")
        content_layout.addWidget(self.auto_open_cb)
        
        # Merge vertices checkbox
        self.merge_verts_cb = QtWidgets.QCheckBox("Merge Split Vertices")
        self.merge_verts_cb.setChecked(False)
        self.merge_verts_cb.setToolTip("Weld vertices back together after flattening (cleaner geometry)")
        content_layout.addWidget(self.merge_verts_cb)
        
        # Create button
        create_btn = QtWidgets.QPushButton("UNFOLD MESH")
        create_btn.setFixedHeight(32)
        create_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['success']};
                color: white;
                font-size: {self.base_font_size}px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: #3DBD73;
            }}
        """)
        create_btn.clicked.connect(self._create_flatten_setup)
        create_btn.setToolTip("Unfold selected mesh(es) to match UV layout")
        content_layout.addWidget(create_btn)
        
        # Utility buttons row
        util_layout = QtWidgets.QHBoxLayout()
        util_layout.setSpacing(4)
        
        # Auto Wrap button
        wrap_btn = QtWidgets.QPushButton("Auto Wrap Sel.")
        wrap_btn.setFixedHeight(28)
        wrap_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['accent']};
                color: white;
                font-size: {self.base_font_size - 1}px;
            }}
            QPushButton:hover {{
                background-color: {self.colors['accent_hover']};
            }}
        """)
        wrap_btn.clicked.connect(self._apply_wrap)
        wrap_btn.setToolTip("Select targets, then shift-select driver _AB_flat mesh\n(or uses last created flat mesh)")
        
        # Manual Wrap Tool button
        manual_wrap_btn = QtWidgets.QPushButton("Manual Wrap Tool")
        manual_wrap_btn.setFixedHeight(28)
        manual_wrap_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['accent']};
                color: white;
                font-size: {self.base_font_size - 1}px;
            }}
            QPushButton:hover {{
                background-color: {self.colors['accent_hover']};
            }}
        """)
        manual_wrap_btn.clicked.connect(self._open_manual_wrap)
        manual_wrap_btn.setToolTip("Open Maya's Wrap Deformer tool (Deform > Wrap)")
        
        util_layout.addWidget(wrap_btn)
        util_layout.addWidget(manual_wrap_btn)
        content_layout.addLayout(util_layout)
        
        # Second utility row
        util_layout2 = QtWidgets.QHBoxLayout()
        util_layout2.setSpacing(4)
        
        # Clean Last button
        clean_btn = QtWidgets.QPushButton("Clean Last")
        clean_btn.setFixedHeight(28)
        clean_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['warning']};
                color: white;
                font-size: {self.base_font_size - 1}px;
            }}
            QPushButton:hover {{
                background-color: #F2A659;
            }}
        """)
        clean_btn.clicked.connect(self._clean_objects)
        clean_btn.setToolTip("Remove created objects from this session")
        
        util_layout2.addWidget(clean_btn)
        content_layout.addLayout(util_layout2)
        
        # Clean All button
        clean_all_btn = QtWidgets.QPushButton("Clean All (Remove All Flatten Meshes)")
        clean_all_btn.setFixedHeight(28)
        clean_all_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['danger']};
                color: white;
                font-size: {self.base_font_size - 1}px;
            }}
            QPushButton:hover {{
                background-color: #D95959;
            }}
        """)
        clean_all_btn.clicked.connect(self._clean_all_flatten_meshes)
        clean_all_btn.setToolTip("Remove ALL flatten work meshes from entire scene")
        content_layout.addWidget(clean_all_btn)
        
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
    
    def _on_offset_changed(self, value):
        """Update offset value label and snap to increments of 5."""
        # Snap to nearest 5
        snapped_value = round(value / 5) * 5
        if snapped_value != value:
            self.offset_slider.setValue(snapped_value)
        else:
            self.offset_value.setText(str(snapped_value))
    
    def _create_flatten_setup(self):
        """Create the UV flatten blendshape setup."""
        try:
            # Get selection
            selection = cmds.ls(selection=True, type='transform')
            if not selection:
                show_viewport_message("Please select mesh object(s)")
                return
            
            # Process each selected object
            total_objects = len(selection)
            successful = 0
            failed = 0
            
            # Store all created objects
            all_flat_objs = []
            all_cut_objs = []
            all_blendshapes = []
            
            for obj_index, original_obj in enumerate(selection):
                try:
                    show_viewport_message(f"Processing {obj_index + 1}/{total_objects}: {original_obj}")
                    
                    # Verify it has UVs
                    shapes = cmds.listRelatives(original_obj, shapes=True, noIntermediate=True)
                    if not shapes:
                        print(f"Skipping {original_obj}: No shape")
                        failed += 1
                        continue
                    
                    # Check for UVs
                    uv_count = cmds.polyEvaluate(original_obj, uvcoord=True)
                    if not uv_count or uv_count == 0:
                        print(f"Skipping {original_obj}: No UVs")
                        failed += 1
                        continue
                    
                    # Process this object
                    flat_obj, cut_obj, blendshape = self._process_single_object(original_obj)
                    
                    if flat_obj and cut_obj and blendshape:
                        all_flat_objs.append(flat_obj)
                        all_cut_objs.append(cut_obj)
                        all_blendshapes.append(blendshape)
                        successful += 1
                    else:
                        failed += 1
                        
                except Exception as e:
                    print(f"Error processing {original_obj}: {e}")
                    failed += 1
                    continue
            
            # Store all created objects in session
            self.session_flat_objs = all_flat_objs
            self.session_cut_objs = all_cut_objs
            
            # Store the last created objects (for convenience)
            if all_flat_objs:
                self.created_flat_obj = all_flat_objs[-1]
            if all_cut_objs:
                self.created_cut_obj = all_cut_objs[-1]
            if all_blendshapes:
                self.blendshape_node = all_blendshapes[-1]
            
            # Select all created flat objects
            if all_flat_objs:
                cmds.select(all_flat_objs, replace=True)
            
            # Open Shape Editor if checkbox is enabled
            if self.auto_open_cb.isChecked() and all_blendshapes:
                try:
                    cmds.ShapeEditor()
                except:
                    print("Could not open Shape Editor automatically")
            
            # Final message
            if successful > 0:
                show_viewport_message(f"Complete! {successful} object(s) processed, {failed} failed")
            else:
                show_viewport_message(f"Failed to process any objects")
            
        except Exception as e:
            error_msg = f"Error creating flatten setup: {str(e)}"
            show_viewport_message(error_msg)
            print(error_msg)
            import traceback
            traceback.print_exc()
    
    def _process_single_object(self, original_obj):
        """Process a single object to create flatten setup. Returns (flat_obj, cut_obj, blendshape_node)."""
        try:
            axis_index = self.axis_combo.currentIndex()
            axis_names = ["XY", "XZ", "YZ"]
            axis_name = axis_names[axis_index]
            
            # Calculate scale based on mode
            if self.scale_mode_combo.currentIndex() == 0:  # Match Original Size
                # Get original mesh bounding box
                orig_bbox = cmds.exactWorldBoundingBox(original_obj)
                orig_width = orig_bbox[3] - orig_bbox[0]
                orig_height = orig_bbox[4] - orig_bbox[1]
                orig_depth = orig_bbox[5] - orig_bbox[2]
                orig_max = max(orig_width, orig_height, orig_depth)
                
                # Sample UVs to find their actual range
                num_uvs = cmds.polyEvaluate(original_obj, uvcoord=True)
                min_u, max_u = float('inf'), float('-inf')
                min_v, max_v = float('inf'), float('-inf')
                
                for i in range(0, num_uvs, max(1, num_uvs // 100)):  # Sample every 1% for speed
                    try:
                        uv_pos = cmds.polyEditUV(f"{original_obj}.map[{i}]", query=True)
                        if uv_pos and len(uv_pos) >= 2:
                            min_u = min(min_u, uv_pos[0])
                            max_u = max(max_u, uv_pos[0])
                            min_v = min(min_v, uv_pos[1])
                            max_v = max(max_v, uv_pos[1])
                    except:
                        continue
                
                uv_width = max_u - min_u
                uv_height = max_v - min_v
                uv_max = max(uv_width, uv_height)
                
                # Calculate scale: original size divided by UV size
                if uv_max > 0:
                    scale_mult = orig_max / uv_max
                else:
                    scale_mult = orig_max
                
                show_viewport_message(f"UV: {uv_width:.3f}x{uv_height:.3f}, Scale: {scale_mult:.3f}x")
                match_size_mode = False  # Don't need post-scaling anymore
                
            else:  # Custom Multiplier
                scale_mult = self.scale_spin.value()
                match_size_mode = False
            
            # Step 1: Duplicate the object for the cut version
            cut_obj = cmds.duplicate(original_obj, name=original_obj + "_AB_cut")[0]
            
            # Step 2: Split vertices that have multiple UV coordinates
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
            flat_obj = cmds.duplicate(cut_obj, name=original_obj + "_AB_flat")[0]
            
            # Step 4: Flatten the mesh to match UV layout
            num_uvs = cmds.polyEvaluate(flat_obj, uvcoord=True)
            
            show_viewport_message(f"Flattening {num_uvs} UV points to {axis_name} plane...")
            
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
                            
                            # Set vertex position based on selected axis
                            u_scaled = uv_pos[0] * scale_mult
                            v_scaled = uv_pos[1] * scale_mult
                            
                            if axis_index == 0:  # XY (Front View) - flatten Z to 0
                                new_pos = [u_scaled, v_scaled, 0]
                            elif axis_index == 1:  # XZ (Top View) - flatten Y to 0
                                new_pos = [u_scaled, 0, v_scaled]
                            else:  # YZ (Side View) - flatten X to 0
                                new_pos = [0, u_scaled, v_scaled]
                            
                            cmds.xform(geo_vert, worldSpace=True, translation=new_pos)
                except:
                    continue
            
            # Step 4.5: If Match Original Size mode, scale the flattened mesh to match original
            if match_size_mode:
                # Get original mesh bounding box
                orig_bbox = cmds.exactWorldBoundingBox(original_obj)
                orig_width = orig_bbox[3] - orig_bbox[0]
                orig_height = orig_bbox[4] - orig_bbox[1]
                orig_depth = orig_bbox[5] - orig_bbox[2]
                orig_max = max(orig_width, orig_height, orig_depth)
                
                # Get flattened mesh bounding box
                flat_bbox = cmds.exactWorldBoundingBox(flat_obj)
                flat_width = flat_bbox[3] - flat_bbox[0]
                flat_height = flat_bbox[4] - flat_bbox[1]
                flat_depth = flat_bbox[5] - flat_bbox[2]
                flat_max = max(flat_width, flat_height, flat_depth)
                
                # Calculate scale factor to match sizes
                if flat_max > 0:
                    size_scale = orig_max / flat_max
                    
                    # Scale the flat object uniformly
                    cmds.scale(size_scale, size_scale, size_scale, flat_obj, 
                              centerPivot=True, absolute=False)
                    
                    show_viewport_message(f"Scaled to match: {size_scale:.2f}x")
            
            # Step 4.6: Position next to original if option is enabled
            if self.place_next_cb.isChecked():
                # Get offset value from slider
                offset_distance = self.offset_slider.value()
                
                # Get original object position and bounding box
                orig_pos = cmds.xform(original_obj, query=True, worldSpace=True, translation=True)
                orig_bbox = cmds.exactWorldBoundingBox(original_obj)
                
                # Calculate offset based on flatten axis
                if axis_index == 0:  # XY plane - offset in X, keep Y
                    offset = [offset_distance, 0, 0]
                elif axis_index == 1:  # XZ plane - offset in X, keep Z  
                    offset = [offset_distance, 0, 0]
                else:  # YZ plane - offset in Z, keep Y
                    offset = [0, 0, offset_distance]
                
                # Move flat object
                cmds.move(offset[0], offset[1], offset[2], flat_obj, relative=True)
                
                # Keep same Y height as original center
                flat_bbox = cmds.exactWorldBoundingBox(flat_obj)
                flat_center_y = (flat_bbox[1] + flat_bbox[4]) / 2
                orig_center_y = (orig_bbox[1] + orig_bbox[4]) / 2
                y_diff = orig_center_y - flat_center_y
                
                cmds.move(0, y_diff, 0, flat_obj, relative=True, worldSpace=True)
            
            # Step 4.7: Merge vertices if option is enabled
            if self.merge_verts_cb.isChecked():
                try:
                    # Select all vertices
                    cmds.select(f"{flat_obj}.vtx[*]", replace=True)
                    # Merge vertices that are very close together
                    cmds.polyMergeVertex(distance=0.001, alwaysMergeTwoVertices=False, 
                                        constructionHistory=False)
                    cmds.select(clear=True)
                except:
                    pass
            
            # Step 5: Hide the cut object, keep flat visible
            cmds.hide(cut_obj)
            cmds.showHidden(flat_obj)
            
            # Step 6: Create blendshape from flat to cut
            blendshape_node = cmds.blendShape(cut_obj, flat_obj, name=f"{original_obj}_flattenBS", 
                                             frontOfChain=False, origin="world")[0]
            
            # Return the created objects
            return (flat_obj, cut_obj, blendshape_node)
            
        except Exception as e:
            print(f"Error processing {original_obj}: {e}")
            import traceback
            traceback.print_exc()
            return (None, None, None)
    
    def _apply_wrap(self):
        """
        Intelligent Auto Wrap - detects driver mesh from selection order.
        
        Usage:
        1. Select object(s) to wrap (targets)
        2. Shift-select the _AB_flat mesh to wrap TO (driver)
        3. Last selected object becomes the driver
        
        Falls back to last created flat object if no _AB_flat in selection.
        """
        try:
            # Get selection in order
            selection = cmds.ls(orderedSelection=True, type='transform')
            if not selection:
                show_viewport_message("Select object(s) to wrap, then shift-select driver _AB_flat mesh")
                return
            
            # Determine driver mesh (the _AB_flat to wrap to)
            driver_mesh = None
            wrap_targets = []
            
            # Check if last selected is an _AB_flat mesh
            if len(selection) >= 2:
                last_selected = selection[-1]
                if last_selected.endswith('_AB_flat'):
                    # Smart mode: Last selected is the driver
                    driver_mesh = last_selected
                    wrap_targets = selection[:-1]  # Everything except last
                    show_viewport_message(f"Wrapping to: {driver_mesh}")
            
            # Fallback: Use last created flat object
            if not driver_mesh:
                if self.created_flat_obj and cmds.objExists(self.created_flat_obj):
                    driver_mesh = self.created_flat_obj
                    wrap_targets = selection
                    show_viewport_message(f"Using last created: {driver_mesh}")
                else:
                    show_viewport_message("No driver mesh found. Select targets, then shift-select _AB_flat mesh")
                    return
            
            # Verify driver mesh exists
            if not cmds.objExists(driver_mesh):
                show_viewport_message(f"Driver mesh not found: {driver_mesh}")
                return
            
            # Check if any target already has a wrap deformer
            for target in wrap_targets:
                existing_wraps = cmds.ls(cmds.listHistory(target), type='wrap')
                if existing_wraps:
                    show_viewport_message(f"{target} already has wrap: {existing_wraps[0]}")
                    return
            
            show_viewport_message(f"Wrapping {len(wrap_targets)} object(s)...")
            
            # REPLICATE MANUAL WORKFLOW:
            # Step 1: Select targets first, then add driver last (the influence)
            cmds.select(wrap_targets, replace=True)
            cmds.select(driver_mesh, add=True)
            
            # Step 2: Execute Deform > Wrap
            try:
                mel.eval('CreateWrap;')
                show_viewport_message(f"Wrap created! Wrapped to {driver_mesh}")
            except Exception as wrap_error:
                error_msg = f"Wrap creation failed: {wrap_error}"
                show_viewport_message(error_msg)
                print(error_msg)
                return
            
            # Step 3: Find and set blendshape to 1 (if driver has one)
            # Look for blendshape on the driver mesh
            blendshapes = cmds.ls(cmds.listHistory(driver_mesh), type='blendShape')
            if blendshapes:
                blendshape_node = blendshapes[0]
                try:
                    cmds.setAttr(f"{blendshape_node}.weight[0]", 1.0)
                    show_viewport_message("Blendshape set to 1")
                    cmds.refresh()
                except Exception as e:
                    print(f"Could not set blendshape weight: {e}")
            
            # Keep the wrapped objects selected
            cmds.select(wrap_targets, replace=True)
            
            # Step 4: Frame view (F key)
            cmds.viewFit()
            
            show_viewport_message("Wrap complete! View framed.")
            
        except Exception as e:
            error_msg = f"Error applying wrap: {str(e)}"
            show_viewport_message(error_msg)
            print(error_msg)
            import traceback
            traceback.print_exc()
    
    def _open_manual_wrap(self):
        """Open Maya's manual Wrap Deformer tool (same as Deform > Wrap menu)."""
        try:
            # Check if we have a flat object to help guide the user
            if self.created_flat_obj and cmds.objExists(self.created_flat_obj):
                show_viewport_message(f"Select objects to wrap, then select {self.created_flat_obj}, then use the tool")
            
            # Open Maya's Wrap Deformer tool
            mel.eval('CreateWrap;')
            
        except Exception as e:
            error_msg = f"Error opening wrap tool: {str(e)}"
            show_viewport_message(error_msg)
            print(error_msg)
    
    def _clean_objects(self):
        """Remove objects created in this session."""
        try:
            objects_to_delete = []
            
            # Add all session flat objects
            for obj in self.session_flat_objs:
                if cmds.objExists(obj):
                    objects_to_delete.append(obj)
            
            # Add all session cut objects
            for obj in self.session_cut_objs:
                if cmds.objExists(obj):
                    objects_to_delete.append(obj)
            
            if objects_to_delete:
                cmds.delete(objects_to_delete)
                show_viewport_message(f"Cleaned {len(objects_to_delete)} object(s) from session")
                
                # Reset stored objects
                self.session_flat_objs = []
                self.session_cut_objs = []
                self.created_flat_obj = None
                self.created_cut_obj = None
                self.blendshape_node = None
            else:
                show_viewport_message("No session objects to clean")
                
        except Exception as e:
            error_msg = f"Error cleaning objects: {str(e)}"
            show_viewport_message(error_msg)
            print(error_msg)
    
    def _clean_all_flatten_meshes(self):
        """Remove all flatten work meshes from the entire scene."""
        try:
            # Find all objects with "_AB_flat" or "_AB_cut" suffix
            all_transforms = cmds.ls(type='transform')
            
            objects_to_delete = []
            for obj in all_transforms:
                if obj.endswith('_AB_flat') or obj.endswith('_AB_cut'):
                    objects_to_delete.append(obj)
            
            if objects_to_delete:
                cmds.delete(objects_to_delete)
                show_viewport_message(f"Cleaned {len(objects_to_delete)} flatten mesh(es)")
                
                # Clear all session tracking
                self.session_flat_objs = []
                self.session_cut_objs = []
                self.created_flat_obj = None
                self.created_cut_obj = None
                self.blendshape_node = None
            else:
                show_viewport_message("No flatten meshes found in scene")
                
        except Exception as e:
            error_msg = f"Error cleaning all: {str(e)}"
            show_viewport_message(error_msg)
            print(error_msg)
    
    def _show_help(self):
        """Show help dialog."""
        help_dialog = QtWidgets.QDialog()
        help_dialog.setWindowTitle("Help")
        help_dialog.setFixedSize(420, 480)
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
        if x + 420 > screen_rect.right():
            x = main_global_pos.x() - 435
        
        help_dialog.move(x, y)
        
        layout = QtWidgets.QVBoxLayout(help_dialog)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 20, 20, 20)
        
        # Help text
        help_text = QtWidgets.QLabel("""
<b>Mesh Unfolder v04</b><br><br>

<b>What the script does:</b><br>
Unfolds 3D meshes to match their UV layout.<br>
Outputs: _AB_flat (visible) and _AB_cut (hidden) with blendshape.<br>
Supports batch processing multiple objects at once.<br><br>

<b>Buttons:</b><br>
• <b>UNFOLD MESH:</b> Main button - unfolds selected mesh(es)<br>
• <b>Auto Wrap Sel.:</b> Intelligent wrap - select targets, then<br>
  shift-select driver _AB_flat mesh (or uses last created)<br>
• <b>Manual Wrap Tool:</b> Opens Maya's Wrap Deformer<br>
• <b>Clean Last:</b> Removes objects from current session<br>
• <b>Clean All:</b> Removes all _AB_flat/_AB_cut from scene<br><br>

<b>Options:</b><br>
• <b>Auto-open Shape Editor:</b> Opens Shape Editor after<br>
  unfolding to show blendshape slider (0=flat, 1=original)<br>
• <b>Merge Split Vertices:</b> Welds close vertices back<br>
  together after unfolding for cleaner geometry<br><br>

<b>How to use:</b><br>
1. Select mesh(es) with UVs<br>
2. Choose unfold axis (XY/XZ/YZ)<br>
3. Set scale mode and options<br>
4. Click "UNFOLD MESH"<br>
5. Work on unfolded geometry<br>
6. Select new geo → Shift-select _AB_flat → Auto Wrap Sel.<br>
7. Blendshape transfers details back to original<br><br>

<i>Created by ameneu and AI.<br>
November 2025 - v.n04_001</i>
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
show = show_ui  # alias — call: import ab_meshUnfolder_v01; ab_meshUnfolder_v01.show()
