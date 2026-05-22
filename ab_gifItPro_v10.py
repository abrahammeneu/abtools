#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_gifItPro_v10.py  (was ab_GifItPro_v10)
"""
Gifit Pro - Maya GIF Creator with Viewport Capture
==================================================

Enhanced GIF creation tool with improved color quality, viewport storage,
and manual two-frame capture mode.

Usage:
    Run the script in Maya's Script Editor or save as .py file and import.

Requirements:
    * Maya 2017+ (for PySide2 support)
    * PIL/Pillow (install with: pip install Pillow)

Examples:
    .. code-block:: python
        
        import gifit_pro_v09
        gifit_pro_v09.create_gifit_pro()

Notes:
    Script created by ameneu and Claude Sonnet 4.5
    Date: 2025-01-17
    Version: n09_001
    
Changes in v09:
    - FIXED: Viewport storage error - now properly handles camera shape vs transform nodes
    - IMPROVED: High-quality GIF method - uses master image stacking for better color consistency
    - All frames now use a single shared adaptive palette for consistent colors

Changes in v08:
    - Improved GIF color quality with adaptive palettes and dithering
    - Added viewport storage/recall functionality
    - Added manual two-frame capture mode (OLD/NEW buttons)
    - Better color accuracy from source images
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
import os
import tempfile
import shutil
from PIL import Image, ImageDraw, ImageFont
import sys
import subprocess
import platform
import json

class GifitProCreator:
    """
    Gifit Pro - Enhanced Maya tool for creating animated GIFs.
    
    This class provides complete UI and functionality for:
    - Creating animated GIFs from viewport sequences
    - Single viewport captures
    - Manual two-frame capture mode
    - Viewport storage and recall
    - Improved color quality and banding reduction
    """
    
    def __init__(self):
        """Initialize the Gifit Pro tool."""
        self.window_name = "gifitProCreator"
        self.window_title = "Gifit Pro"
        self.temp_dir = None
        self.ui_elements = {}
        self.last_gif_path = None
        self.last_image_path = None
        self.stored_viewport = None  # Stored viewport data
        self.stored_frames = {
            'old': None,  # Path to OLD frame image
            'new': None   # Path to NEW frame image
        }
        
    def show_ui(self):
        """Display the enhanced user interface."""
        # Delete existing window
        if cmds.window(self.window_name, exists=True):
            cmds.deleteUI(self.window_name, window=True)
            
        # Create main window
        self.ui_elements['window'] = cmds.window(
            self.window_name,
            title=self.window_title,
            widthHeight=(400, 550),
            resizeToFitChildren=True
        )
        
        # Main layout
        main_layout = cmds.columnLayout(
            adjustableColumn=True,
            columnAttach=('both', 10),
            rowSpacing=8,
            parent=self.ui_elements['window']
        )
        
        # Title
        cmds.text(label="Gifit Pro", font="boldLabelFont", height=25, parent=main_layout)
        cmds.separator(height=10, parent=main_layout)
        
        # Output Path
        cmds.text(label="Output Path:", align="left", font="boldLabelFont", parent=main_layout)
        path_layout = cmds.rowLayout(numberOfColumns=3, columnWidth3=(240, 70, 100), parent=main_layout)
        self.ui_elements['path_field'] = cmds.textField(text=os.path.expanduser("~/Pictures"), parent=path_layout)
        cmds.button(label="Browse", command=self._browse_output_path, parent=path_layout)
        cmds.button(label="Set to Project", command=self._go_to_project_folder, parent=path_layout)
        
        cmds.setParent(main_layout)
        cmds.separator(height=8, parent=main_layout)
        
        # Viewport Storage Section
        cmds.text(label="Viewport Storage:", align="left", font="boldLabelFont", parent=main_layout)
        viewport_layout = cmds.rowLayout(numberOfColumns=3, columnWidth3=(133, 133, 74), parent=main_layout)
        self.ui_elements['store_viewport_button'] = cmds.button(
            label="Store Viewport", 
            height=30, 
            backgroundColor=(0.4,0.7,0.9), 
            command=self._store_viewport, 
            parent=viewport_layout,
            annotation="Store current camera view"
        )
        self.ui_elements['recall_viewport_button'] = cmds.button(
            label="Recall Viewport", 
            height=30, 
            backgroundColor=(0.5,0.8,0.6),
            enable=False,
            command=self._recall_viewport, 
            parent=viewport_layout,
            annotation="Restore stored camera view"
        )
        self.ui_elements['viewport_status'] = cmds.text(label="—", parent=viewport_layout)
        
        cmds.setParent(main_layout)
        cmds.separator(height=8, parent=main_layout)
        
        # Manual Capture Section
        cmds.text(label="Manual Capture Mode:", align="left", font="boldLabelFont", parent=main_layout)
        cmds.text(label="(Capture two frames manually, then create GIF)", align="left", parent=main_layout)
        
        manual_capture_layout = cmds.rowLayout(numberOfColumns=3, columnWidth3=(113, 113, 114), parent=main_layout)
        self.ui_elements['capture_old_button'] = cmds.button(
            label="📷 Capture OLD", 
            height=35, 
            backgroundColor=(0.9,0.6,0.4), 
            command=self._capture_old_frame, 
            parent=manual_capture_layout,
            annotation="Capture current viewport as OLD frame"
        )
        self.ui_elements['capture_new_button'] = cmds.button(
            label="📷 Capture NEW", 
            height=35, 
            backgroundColor=(0.6,0.8,0.5), 
            command=self._capture_new_frame, 
            parent=manual_capture_layout,
            annotation="Capture current viewport as NEW frame"
        )
        self.ui_elements['create_manual_gif_button'] = cmds.button(
            label="Create GIF", 
            height=35, 
            backgroundColor=(0.7,0.7,0.9),
            enable=False,
            command=self._create_manual_gif, 
            parent=manual_capture_layout,
            annotation="Create GIF from captured OLD and NEW frames"
        )
        
        cmds.setParent(main_layout)
        
        # Manual capture status
        manual_status_layout = cmds.rowLayout(numberOfColumns=2, columnWidth2=(170, 170), parent=main_layout)
        self.ui_elements['old_frame_status'] = cmds.text(label="OLD: Not captured", parent=manual_status_layout)
        self.ui_elements['new_frame_status'] = cmds.text(label="NEW: Not captured", parent=manual_status_layout)
        
        cmds.setParent(main_layout)
        cmds.separator(height=8, parent=main_layout)
        
        # Quick Capture Section
        cmds.text(label="Quick Capture:", align="left", font="boldLabelFont", parent=main_layout)
        capture_layout = cmds.rowLayout(numberOfColumns=2, columnWidth2=(200, 140), parent=main_layout)
        self.ui_elements['viewport_grab_button'] = cmds.button(
            label="Viewport-Grab", 
            height=30, 
            backgroundColor=(0.7,0.6,0.8), 
            command=self._viewport_grab, 
            parent=capture_layout,
            annotation="Capture current viewport as JPG image"
        )
        cmds.text(label="Single frame capture", parent=capture_layout)
        
        cmds.setParent(main_layout)
        cmds.separator(height=8, parent=main_layout)
        
        # Frame Range & Duration
        cmds.text(label="Automatic GIF Settings:", align="left", font="boldLabelFont", parent=main_layout)
        range_layout = cmds.rowLayout(
            numberOfColumns=6, 
            columnWidth6=(40, 50, 40, 50, 50, 120),
            parent=main_layout
        )
        cmds.text(label="Start:", parent=range_layout)
        self.ui_elements['start_frame'] = cmds.intField(value=0, parent=range_layout)
        cmds.text(label="End:", parent=range_layout) 
        self.ui_elements['end_frame'] = cmds.intField(value=1, parent=range_layout)
        cmds.button(label="Set", command=self._set_frame_range, parent=range_layout)
        cmds.button(label="Timeline", command=self._update_frame_range, parent=range_layout)
        
        cmds.setParent(main_layout)
        cmds.text(label="(0-1 default) - Set: apply entered values, Timeline: use Maya range", align="left", parent=main_layout)
        
        duration_layout = cmds.rowLayout(numberOfColumns=3, columnWidth3=(80, 60, 120), parent=main_layout)
        cmds.text(label="Duration:", parent=duration_layout)
        self.ui_elements['frame_duration'] = cmds.intField(value=1000, parent=duration_layout)
        cmds.text(label="ms per frame", parent=duration_layout)
        
        cmds.setParent(main_layout)
        cmds.separator(height=8, parent=main_layout)
        
        # Frame Labels
        cmds.text(label="Frame Labels:", align="left", font="boldLabelFont", parent=main_layout)
        
        # Text settings
        text_layout = cmds.rowLayout(numberOfColumns=4, columnWidth4=(50, 80, 60, 100), parent=main_layout)
        cmds.text(label="Color:", parent=text_layout)
        self.ui_elements['text_color'] = cmds.colorSliderGrp(rgb=(1,1,0), columnWidth=[(1,30),(2,30)], parent=text_layout)
        cmds.text(label="Position:", parent=text_layout)
        self.ui_elements['label_position'] = cmds.optionMenu(parent=text_layout)
        cmds.menuItem(label="Top Left")
        cmds.menuItem(label="Top Center")
        cmds.menuItem(label="Top Right")
        cmds.menuItem(label="Bottom Left")
        cmds.menuItem(label="Bottom Center")
        cmds.menuItem(label="Bottom Right")
        
        cmds.setParent(main_layout)
        
        # Dynamic frame names container
        self.ui_elements['frame_names_layout'] = cmds.scrollLayout(
            height=140,
            childResizable=True,
            parent=main_layout
        )
        
        self.ui_elements['frame_names_column'] = cmds.columnLayout(
            adjustableColumn=True,
            parent=self.ui_elements['frame_names_layout']
        )
        
        cmds.setParent(main_layout)
        
        # Update button
        cmds.button(
            label="Update Frame Labels",
            command=self._update_frame_name_fields,
            height=20,
            parent=main_layout
        )
        
        cmds.setParent(main_layout)
        cmds.separator(height=8, parent=main_layout)
        
        # GIF Settings
        cmds.text(label="GIF Quality Settings:", align="left", font="boldLabelFont", parent=main_layout)
        size_layout = cmds.rowLayout(numberOfColumns=3, columnWidth3=(40, 100, 120), parent=main_layout)
        cmds.text(label="Size:", parent=size_layout)
        self.ui_elements['gif_size'] = cmds.optionMenu(parent=size_layout)
        cmds.menuItem(label="100% (Viewport)")
        cmds.menuItem(label="75% (Medium)")
        cmds.menuItem(label="50% (Fast)")
        cmds.optionMenu(self.ui_elements['gif_size'], edit=True, value="100% (Viewport)")
        cmds.text(label="(100% recommended)", parent=size_layout)
        
        cmds.setParent(main_layout)
        format_layout = cmds.rowLayout(numberOfColumns=3, columnWidth3=(50, 100, 120), parent=main_layout)
        cmds.text(label="Format:", parent=format_layout)
        self.ui_elements['image_format'] = cmds.optionMenu(parent=format_layout)
        cmds.menuItem(label="JPG (Solid)")
        cmds.menuItem(label="PNG (Transparent)")
        cmds.optionMenu(self.ui_elements['image_format'], edit=True, value="JPG (Solid)")
        cmds.text(label="(JPG for GIFs)", parent=format_layout)
        
        cmds.setParent(main_layout)
        
        # Color quality option
        quality_layout = cmds.rowLayout(numberOfColumns=2, columnWidth2=(180, 160), parent=main_layout)
        self.ui_elements['high_quality_colors'] = cmds.checkBox(
            label="High Quality Colors", 
            value=True, 
            parent=quality_layout,
            annotation="Use adaptive palette with dithering for better color quality"
        )
        cmds.text(label="(Reduces banding)", parent=quality_layout)
        
        cmds.setParent(main_layout)
        viewport_layout = cmds.rowLayout(numberOfColumns=2, columnWidth2=(150, 120), parent=main_layout)
        self.ui_elements['show_viewport_elements'] = cmds.checkBox(label="Show Grid/HUD", value=False, parent=viewport_layout)
        cmds.text(label="(Clean by default)", parent=viewport_layout)
        
        cmds.setParent(main_layout)
        cmds.separator(height=8, parent=main_layout)
        
        # Action Buttons
        shelf_layout = cmds.rowLayout(numberOfColumns=2, columnWidth2=(120, 220), parent=main_layout)
        cmds.button(label="One Click GIF!", command=self._create_shelf_button, backgroundColor=(0.5,0.7,1), parent=shelf_layout)
        cmds.text(label="Create Quick Access Icon to active shelf", parent=shelf_layout)
        
        cmds.setParent(main_layout)
        cmds.separator(height=5, parent=main_layout)
        
        # Main Create Button
        self.ui_elements['create_button'] = cmds.button(
            label="Create Automatic GIF", 
            height=35, 
            backgroundColor=(0.6,0.8,0.6), 
            command=self._create_gif, 
            parent=main_layout
        )
        
        # Status & Progress
        self.ui_elements['progress'] = cmds.progressBar(maxValue=100, visible=False, parent=main_layout)
        self.ui_elements['status'] = cmds.text(label="Ready", parent=main_layout)
        
        # Copy Buttons (hidden initially)
        copy_layout = cmds.rowLayout(numberOfColumns=4, columnWidth4=(85,85,85,85), visible=False, parent=main_layout)
        self.ui_elements['copy_buttons_layout'] = copy_layout
        self.ui_elements['copy_path_button'] = cmds.button(label="Copy Path", command=self._copy_gif_path, parent=copy_layout)
        self.ui_elements['open_folder_button'] = cmds.button(label="Folder", command=self._open_output_folder, parent=copy_layout)
        self.ui_elements['open_gif_button'] = cmds.button(label="Open GIF", command=self._open_gif_in_viewer, parent=copy_layout)
        self.ui_elements['copy_gif_button'] = cmds.button(label="Copy Image", command=self._copy_gif_file, parent=copy_layout)
        
        cmds.setParent(main_layout)
        cmds.separator(height=8, parent=main_layout)
        
        # Cleanup Section
        cleanup_layout = cmds.rowLayout(numberOfColumns=2, columnWidth2=(180, 160), parent=main_layout)
        self.ui_elements['cleanup_button'] = cmds.button(
            label="Remove ALL Saved Files", 
            height=25, 
            backgroundColor=(0.8,0.4,0.4), 
            command=self._cleanup_saved_files, 
            parent=cleanup_layout,
            annotation="Delete all GIFs and images created by this tool"
        )
        cmds.text(label="⚠️ Deletes all tool outputs", parent=cleanup_layout)
        
        cmds.setParent(main_layout)
        cmds.separator(height=8, parent=main_layout)
        
        # Help Section
        help_frame = cmds.frameLayout(label="Help", collapsable=True, collapse=True, parent=main_layout)
        help_layout = cmds.columnLayout(adjustableColumn=True, columnAttach=('both', 10), rowSpacing=5, parent=help_frame)
        
        # What it does
        cmds.text(label="What Gifit Pro Does:", font="boldLabelFont", align="left", parent=help_layout)
        cmds.text(label="• Creates animated GIFs with improved color quality", align="left", parent=help_layout)
        cmds.text(label="• Manual two-frame capture mode (OLD/NEW buttons)", align="left", parent=help_layout)
        cmds.text(label="• Viewport storage and recall functionality", align="left", parent=help_layout)
        cmds.text(label="• Single viewport captures", align="left", parent=help_layout)
        cmds.text(label="• Automatic frame sequence GIFs", align="left", parent=help_layout)
        cmds.separator(height=8, parent=help_layout)
        
        # How to use
        cmds.text(label="How to Use:", font="boldLabelFont", align="left", parent=help_layout)
        cmds.text(label="MANUAL MODE:", font="boldLabelFont", align="left", parent=help_layout)
        cmds.text(label="1. Set up your OLD view, click 'Capture OLD'", align="left", parent=help_layout)
        cmds.text(label="2. Change to NEW view, click 'Capture NEW'", align="left", parent=help_layout)
        cmds.text(label="3. Click 'Create GIF' to generate comparison", align="left", parent=help_layout)
        cmds.separator(height=5, parent=help_layout)
        cmds.text(label="AUTOMATIC MODE:", font="boldLabelFont", align="left", parent=help_layout)
        cmds.text(label="1. Set frame range (manual or Timeline)", align="left", parent=help_layout)
        cmds.text(label="2. Configure frame labels (optional)", align="left", parent=help_layout)
        cmds.text(label="3. Click 'Create Automatic GIF'", align="left", parent=help_layout)
        cmds.separator(height=8, parent=help_layout)
        
        # Tips
        cmds.text(label="Tips:", font="boldLabelFont", align="left", parent=help_layout)
        cmds.text(label="• Use 'Store Viewport' to save a camera view", align="left", parent=help_layout)
        cmds.text(label="• 'High Quality Colors' reduces banding in GIFs", align="left", parent=help_layout)
        cmds.text(label="• Manual mode uses frame label settings from frames 0 and 1", align="left", parent=help_layout)
        cmds.text(label="• One Click GIF creates shelf button with current settings", align="left", parent=help_layout)
        cmds.separator(height=8, parent=help_layout)
        
        # Requirements
        cmds.text(label="Requirements:", font="boldLabelFont", align="left", parent=help_layout)
        cmds.text(label="• PIL/Pillow library (install with: pip install Pillow)", align="left", parent=help_layout)
        cmds.separator(height=8, parent=help_layout)
        
        # Credits
        cmds.text(label="Created by ameneu and Claude Sonnet 4.5 - January 2025 - Version: n08_001", align="center", parent=help_layout)
        
        # Show window
        cmds.showWindow(self.ui_elements['window'])
        
        # Move to standard position
        cmds.window(self.ui_elements['window'], edit=True, topLeftCorner=(520, 226))
        
        # Initialize frame name fields
        self._update_frame_name_fields()
    
    def _store_viewport(self, *args):
        """Store current viewport camera settings."""
        try:
            # Get active panel
            panel = cmds.getPanel(withFocus=True)
            if not cmds.modelPanel(panel, exists=True):
                cmds.confirmDialog(
                    title="Error",
                    message="No active viewport panel found!",
                    button=["OK"]
                )
                return
            
            # Get camera from panel
            camera = cmds.modelPanel(panel, query=True, camera=True)
            
            # Get camera transform node (parent of shape node)
            if cmds.nodeType(camera) == 'camera':
                # Camera is the shape node, get its transform parent
                camera_transform = cmds.listRelatives(camera, parent=True)[0]
            else:
                # Camera is already the transform node
                camera_transform = camera
            
            # Store camera transform
            translation = cmds.xform(camera_transform, query=True, worldSpace=True, translation=True)
            rotation = cmds.xform(camera_transform, query=True, worldSpace=True, rotation=True)
            
            # Store camera attributes (use shape node for camera-specific attrs)
            focal_length = cmds.camera(camera, query=True, focalLength=True)
            near_clip = cmds.camera(camera, query=True, nearClipPlane=True)
            far_clip = cmds.camera(camera, query=True, farClipPlane=True)
            
            # Store viewport data
            self.stored_viewport = {
                'camera': camera,
                'camera_transform': camera_transform,
                'translation': translation,
                'rotation': rotation,
                'focal_length': focal_length,
                'near_clip': near_clip,
                'far_clip': far_clip
            }
            
            # Update UI
            cmds.button(self.ui_elements['recall_viewport_button'], edit=True, enable=True)
            cmds.text(self.ui_elements['viewport_status'], edit=True, label="✓")
            
            self._update_status("Viewport stored!")
            cmds.inViewMessage(
                amg="📐 Viewport stored successfully!", 
                pos='midCenter', 
                fade=True, 
                fadeStayTime=1000, 
                fadeOutTime=300
            )
            
        except Exception as e:
            cmds.confirmDialog(
                title="Error",
                message=f"Failed to store viewport:\n{str(e)}",
                button=["OK"]
            )
    
    def _recall_viewport(self, *args):
        """Restore stored viewport camera settings."""
        try:
            if not self.stored_viewport:
                return
            
            # Get active panel
            panel = cmds.getPanel(withFocus=True)
            if not cmds.modelPanel(panel, exists=True):
                cmds.confirmDialog(
                    title="Error",
                    message="No active viewport panel found!",
                    button=["OK"]
                )
                return
            
            # Get current camera
            camera = cmds.modelPanel(panel, query=True, camera=True)
            
            # Get camera transform node
            if cmds.nodeType(camera) == 'camera':
                camera_transform = cmds.listRelatives(camera, parent=True)[0]
            else:
                camera_transform = camera
            
            # Restore transform
            cmds.xform(
                camera_transform, 
                worldSpace=True, 
                translation=self.stored_viewport['translation']
            )
            cmds.xform(
                camera_transform, 
                worldSpace=True, 
                rotation=self.stored_viewport['rotation']
            )
            
            # Restore camera attributes
            cmds.camera(
                camera, 
                edit=True, 
                focalLength=self.stored_viewport['focal_length']
            )
            cmds.camera(
                camera, 
                edit=True, 
                nearClipPlane=self.stored_viewport['near_clip']
            )
            cmds.camera(
                camera, 
                edit=True, 
                farClipPlane=self.stored_viewport['far_clip']
            )
            
            # Refresh viewport
            cmds.refresh()
            
            self._update_status("Viewport recalled!")
            cmds.inViewMessage(
                amg="📐 Viewport restored successfully!", 
                pos='midCenter', 
                fade=True, 
                fadeStayTime=1000, 
                fadeOutTime=300
            )
            
        except Exception as e:
            cmds.confirmDialog(
                title="Error",
                message=f"Failed to recall viewport:\n{str(e)}",
                button=["OK"]
            )
    
    def _capture_old_frame(self, *args):
        """Capture current viewport as OLD frame."""
        try:
            # Get settings
            output_path = cmds.textField(self.ui_elements['path_field'], query=True, text=True)
            show_viewport_elements = cmds.checkBox(self.ui_elements['show_viewport_elements'], query=True, value=True)
            
            # Validate output path
            if not os.path.exists(output_path):
                os.makedirs(output_path)
            
            # Disable button during capture
            cmds.button(self.ui_elements['capture_old_button'], edit=True, enable=False)
            self._update_status("Capturing OLD frame...")
            
            # Create temp directory
            temp_dir = tempfile.mkdtemp()
            temp_file = os.path.join(temp_dir, "old_frame")
            
            try:
                # Get current frame
                current_frame = int(cmds.currentTime(query=True))
                
                # Capture frame
                cmds.playblast(
                    filename=temp_file,
                    format="image",
                    compression="jpg",
                    startTime=current_frame,
                    endTime=current_frame,
                    viewer=False,
                    showOrnaments=show_viewport_elements,
                    framePadding=4,
                    percent=100,
                    quality=90
                )
                
                # Find captured file
                captured_file = f"{temp_file}.{current_frame:04d}.jpg"
                
                if not os.path.exists(captured_file):
                    raise Exception("Failed to capture OLD frame!")
                
                # Store in permanent location
                old_frame_path = os.path.join(temp_dir, "old_frame_stored.jpg")
                shutil.copy(captured_file, old_frame_path)
                self.stored_frames['old'] = old_frame_path
                
                # Update UI
                cmds.text(self.ui_elements['old_frame_status'], edit=True, label="OLD: ✓ Captured")
                
                # Enable Create GIF button if both frames captured
                if self.stored_frames['old'] and self.stored_frames['new']:
                    cmds.button(self.ui_elements['create_manual_gif_button'], edit=True, enable=True)
                
                self._update_status("OLD frame captured!")
                cmds.inViewMessage(
                    amg="📸 OLD frame captured!", 
                    pos='midCenter', 
                    fade=True, 
                    fadeStayTime=1000, 
                    fadeOutTime=300
                )
                
            except Exception as e:
                raise Exception(f"OLD frame capture failed: {str(e)}")
                
        except Exception as e:
            self._update_status("OLD frame capture failed!")
            cmds.confirmDialog(
                title="Error",
                message=f"Failed to capture OLD frame:\n{str(e)}",
                button=["OK"]
            )
            
        finally:
            cmds.button(self.ui_elements['capture_old_button'], edit=True, enable=True)
    
    def _capture_new_frame(self, *args):
        """Capture current viewport as NEW frame."""
        try:
            # Get settings
            output_path = cmds.textField(self.ui_elements['path_field'], query=True, text=True)
            show_viewport_elements = cmds.checkBox(self.ui_elements['show_viewport_elements'], query=True, value=True)
            
            # Validate output path
            if not os.path.exists(output_path):
                os.makedirs(output_path)
            
            # Disable button during capture
            cmds.button(self.ui_elements['capture_new_button'], edit=True, enable=False)
            self._update_status("Capturing NEW frame...")
            
            # Create temp directory
            temp_dir = tempfile.mkdtemp()
            temp_file = os.path.join(temp_dir, "new_frame")
            
            try:
                # Get current frame
                current_frame = int(cmds.currentTime(query=True))
                
                # Capture frame
                cmds.playblast(
                    filename=temp_file,
                    format="image",
                    compression="jpg",
                    startTime=current_frame,
                    endTime=current_frame,
                    viewer=False,
                    showOrnaments=show_viewport_elements,
                    framePadding=4,
                    percent=100,
                    quality=90
                )
                
                # Find captured file
                captured_file = f"{temp_file}.{current_frame:04d}.jpg"
                
                if not os.path.exists(captured_file):
                    raise Exception("Failed to capture NEW frame!")
                
                # Store in permanent location
                new_frame_path = os.path.join(temp_dir, "new_frame_stored.jpg")
                shutil.copy(captured_file, new_frame_path)
                self.stored_frames['new'] = new_frame_path
                
                # Update UI
                cmds.text(self.ui_elements['new_frame_status'], edit=True, label="NEW: ✓ Captured")
                
                # Enable Create GIF button if both frames captured
                if self.stored_frames['old'] and self.stored_frames['new']:
                    cmds.button(self.ui_elements['create_manual_gif_button'], edit=True, enable=True)
                
                self._update_status("NEW frame captured!")
                cmds.inViewMessage(
                    amg="📸 NEW frame captured!", 
                    pos='midCenter', 
                    fade=True, 
                    fadeStayTime=1000, 
                    fadeOutTime=300
                )
                
            except Exception as e:
                raise Exception(f"NEW frame capture failed: {str(e)}")
                
        except Exception as e:
            self._update_status("NEW frame capture failed!")
            cmds.confirmDialog(
                title="Error",
                message=f"Failed to capture NEW frame:\n{str(e)}",
                button=["OK"]
            )
            
        finally:
            cmds.button(self.ui_elements['capture_new_button'], edit=True, enable=True)
    
    def _create_manual_gif(self, *args):
        """Create GIF from manually captured OLD and NEW frames."""
        try:
            if not self.stored_frames['old'] or not self.stored_frames['new']:
                cmds.confirmDialog(
                    title="Error",
                    message="Both OLD and NEW frames must be captured first!",
                    button=["OK"]
                )
                return
            
            # Get settings
            output_path = cmds.textField(self.ui_elements['path_field'], query=True, text=True)
            frame_duration = cmds.intField(self.ui_elements['frame_duration'], query=True, value=True)
            high_quality = cmds.checkBox(self.ui_elements['high_quality_colors'], query=True, value=True)
            
            # Get text settings
            text_color_rgb = cmds.colorSliderGrp(self.ui_elements['text_color'], query=True, rgb=True)
            text_color = tuple(int(c * 255) for c in text_color_rgb)
            label_position = cmds.optionMenu(self.ui_elements['label_position'], query=True, value=True)
            
            # Get frame names for frames 0 and 1 from frame label settings
            frame_names = {0: "OLD", 1: "NEW"}  # Defaults
            if 'frame_name_fields' in self.ui_elements:
                for frame in [0, 1]:
                    if frame in self.ui_elements['frame_name_fields']:
                        field = self.ui_elements['frame_name_fields'][frame]
                        if cmds.textField(field, exists=True):
                            name = cmds.textField(field, query=True, text=True).strip()
                            if name:
                                frame_names[frame] = name
            
            # Disable button
            cmds.button(self.ui_elements['create_manual_gif_button'], edit=True, enable=False)
            cmds.rowLayout(self.ui_elements['copy_buttons_layout'], edit=True, visible=False)
            self._update_progress(0, True)
            self._update_status("Creating manual GIF...")
            
            try:
                # Process frames with text overlays
                frame_files = [self.stored_frames['old'], self.stored_frames['new']]
                processed_files = []
                
                for i, frame_file in enumerate(frame_files):
                    frame_name = frame_names[i]
                    
                    img = Image.open(frame_file)
                    draw = ImageDraw.Draw(img)
                    
                    # Font
                    try:
                        font_size = max(16, int(img.height * 0.05))
                        try:
                            font = ImageFont.truetype("/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf", font_size)
                        except:
                            font = ImageFont.load_default()
                    except:
                        font = ImageFont.load_default()
                    
                    # Position
                    try:
                        bbox = draw.textbbox((0, 0), frame_name, font=font)
                        text_width, text_height = bbox[2] - bbox[0], bbox[3] - bbox[1]
                    except:
                        text_width, text_height = draw.textsize(frame_name, font=font)
                    
                    padding = 20
                    img_width, img_height = img.size
                    
                    if "Left" in label_position:
                        text_x = padding
                    elif "Center" in label_position:
                        text_x = (img_width - text_width) // 2
                    elif "Right" in label_position:
                        text_x = img_width - text_width - padding
                    else:
                        text_x = padding
                    
                    if "Top" in label_position:
                        text_y = padding
                    elif "Bottom" in label_position:
                        text_y = img_height - text_height - padding
                    else:
                        text_y = padding
                    
                    # Draw with outline
                    for dx in range(-2, 3):
                        for dy in range(-2, 3):
                            if dx != 0 or dy != 0:
                                draw.text((text_x + dx, text_y + dy), frame_name, font=font, fill=(0, 0, 0))
                    
                    draw.text((text_x, text_y), frame_name, font=font, fill=text_color)
                    
                    # Save processed frame
                    temp_dir = os.path.dirname(frame_file)
                    processed_file = os.path.join(temp_dir, f"processed_{i}.jpg")
                    img.save(processed_file)
                    processed_files.append(processed_file)
                
                self._update_progress(50)
                self._update_status("Creating GIF with improved colors...")
                
                # Load images
                images = [Image.open(f) for f in processed_files]
                
                # Generate filename
                scene_name = cmds.file(query=True, sceneName=True, shortName=True)
                base_name = os.path.splitext(scene_name)[0] if scene_name else "maya_manual"
                gif_filename = f"{base_name}_OLD_NEW.gif"
                gif_path = os.path.join(output_path, gif_filename)
                
                # Create GIF with high quality if enabled
                if high_quality:
                    # Method from Pillow issue #3788: Create master image with all frames
                    # stacked together, then generate adaptive palette from that
                    frame_width, frame_height = images[0].size
                    master_height = frame_height * len(images)
                    master = Image.new('RGB', (frame_width, master_height))
                    
                    # Paste all frames into master image
                    for index, img in enumerate(images):
                        master.paste(img.convert('RGB'), (0, frame_height * index))
                    
                    # Convert master to P mode with ADAPTIVE palette
                    master = master.convert('P', palette=Image.ADAPTIVE, colors=256)
                    
                    # Apply master palette to all frames
                    quantized_images = []
                    for img in images:
                        img_rgb = img.convert('RGB')
                        # Convert using master palette
                        img_p = img_rgb.quantize(palette=master, dither=Image.FLOYDSTEINBERG)
                        quantized_images.append(img_p)
                    
                    # Save with shared palette
                    quantized_images[0].save(
                        gif_path,
                        save_all=True,
                        append_images=quantized_images[1:],
                        duration=frame_duration,
                        loop=0,
                        optimize=True,
                        disposal=2
                    )
                else:
                    # Standard save
                    images[0].save(
                        gif_path,
                        save_all=True,
                        append_images=images[1:],
                        duration=frame_duration,
                        loop=0,
                        optimize=True
                    )
                
                # Store path
                self.last_gif_path = gif_path
                
                self._update_progress(100)
                self._update_status("Manual GIF created successfully!")
                
                # Auto-copy path and open GIF
                self._copy_to_clipboard(gif_path)
                try:
                    system = platform.system()
                    if system == "Linux":
                        subprocess.Popen(["xdg-open", gif_path])
                    elif system == "Darwin":
                        subprocess.Popen(["open", gif_path])
                    elif system == "Windows":
                        subprocess.Popen(["start", gif_path], shell=True)
                except:
                    pass
                
                # Show copy buttons
                cmds.rowLayout(self.ui_elements['copy_buttons_layout'], edit=True, visible=True)
                
                cmds.inViewMessage(
                    amg="🎬 Manual GIF created! Path copied to clipboard", 
                    pos='midCenter', 
                    fade=True, 
                    fadeStayTime=1500, 
                    fadeOutTime=500
                )
                
            except Exception as e:
                raise Exception(f"GIF creation failed: {str(e)}")
                
        except Exception as e:
            self._update_status("Manual GIF creation failed!")
            cmds.confirmDialog(
                title="Error",
                message=f"Failed to create manual GIF:\n{str(e)}",
                button=["OK"]
            )
            
        finally:
            cmds.button(self.ui_elements['create_manual_gif_button'], edit=True, enable=True)
            self._update_progress(0, False)
        
    def _viewport_grab(self, *args):
        """Capture current viewport as a single JPG image."""
        try:
            # Get settings
            output_path = cmds.textField(self.ui_elements['path_field'], query=True, text=True)
            show_viewport_elements = cmds.checkBox(self.ui_elements['show_viewport_elements'], query=True, value=True)
            
            # Validate output path
            if not os.path.exists(output_path):
                os.makedirs(output_path)
            
            # Disable button during capture
            cmds.button(self.ui_elements['viewport_grab_button'], edit=True, enable=False)
            self._update_status("Capturing viewport...")
            
            # Create temp directory
            temp_dir = tempfile.mkdtemp()
            temp_file = os.path.join(temp_dir, "viewport_grab")
            
            try:
                # Get current frame
                current_frame = int(cmds.currentTime(query=True))
                
                # Capture single frame using playblast
                cmds.playblast(
                    filename=temp_file,
                    format="image",
                    compression="jpg",
                    startTime=current_frame,
                    endTime=current_frame,
                    viewer=False,
                    showOrnaments=show_viewport_elements,
                    framePadding=4,
                    percent=100,
                    quality=90
                )
                
                # Find the captured file
                captured_file = f"{temp_file}.{current_frame:04d}.jpg"
                
                if not os.path.exists(captured_file):
                    raise Exception("Failed to capture viewport image!")
                
                # Generate output filename
                scene_name = cmds.file(query=True, sceneName=True, shortName=True)
                base_name = os.path.splitext(scene_name)[0] if scene_name else "maya_viewport"
                timestamp = __import__('datetime').datetime.now().strftime("%Y%m%d_%H%M%S")
                image_filename = f"{base_name}_viewport_{timestamp}.jpg"
                final_path = os.path.join(output_path, image_filename)
                
                # Move file to final location
                shutil.move(captured_file, final_path)
                self.last_image_path = final_path
                
                # Copy path to clipboard
                self._copy_to_clipboard(final_path)
                
                # Open image in default viewer
                try:
                    system = platform.system()
                    if system == "Linux":
                        subprocess.Popen(["xdg-open", final_path])
                    elif system == "Darwin":
                        subprocess.Popen(["open", final_path])
                    elif system == "Windows":
                        subprocess.Popen(["start", final_path], shell=True)
                except:
                    pass
                
                self._update_status("Viewport captured successfully!")
                cmds.inViewMessage(
                    amg="📸 Viewport captured! Path copied to clipboard", 
                    pos='midCenter', 
                    fade=True, 
                    fadeStayTime=1500, 
                    fadeOutTime=500
                )
                
            except Exception as e:
                raise Exception(f"Viewport capture failed: {str(e)}")
            
            finally:
                # Cleanup temp directory
                if os.path.exists(temp_dir):
                    shutil.rmtree(temp_dir)
                
        except Exception as e:
            self._update_status("Viewport capture failed!")
            cmds.confirmDialog(
                title="Error", 
                message=f"Failed to capture viewport:\n{str(e)}", 
                button=["OK"]
            )
            
        finally:
            # Re-enable button
            cmds.button(self.ui_elements['viewport_grab_button'], edit=True, enable=True)
        
    def _browse_output_path(self, *args):
        """Browse for output directory."""
        current_path = cmds.textField(self.ui_elements['path_field'], query=True, text=True)
        result = cmds.fileDialog2(dialogStyle=2, fileMode=3, caption="Select Output Directory", startingDirectory=current_path)
        if result:
            cmds.textField(self.ui_elements['path_field'], edit=True, text=result[0])
            
    def _go_to_project_folder(self, *args):
        """Set path to current project directory."""
        project_path = self._get_project_output_path()
        cmds.textField(self.ui_elements['path_field'], edit=True, text=project_path)
        
    def _get_project_output_path(self):
        """Get the project output path."""
        try:
            project_path = cmds.workspace(query=True, rootDirectory=True)
            if project_path:
                return os.path.join(project_path, "images")
            else:
                return os.path.expanduser("~/Pictures")
        except:
            return os.path.expanduser("~/Pictures")
    
    def _set_frame_range(self, *args):
        """Apply the manually entered frame range and update frame name fields."""
        try:
            start_frame = cmds.intField(self.ui_elements['start_frame'], query=True, value=True)
            end_frame = cmds.intField(self.ui_elements['end_frame'], query=True, value=True)
            
            if start_frame >= end_frame:
                cmds.confirmDialog(
                    title="Invalid Range", 
                    message="Start frame must be less than end frame!", 
                    button=["OK"]
                )
                return
            
            # Update frame name fields based on the entered values
            self._update_frame_name_fields()
            
            # Show feedback
            self._update_status(f"Frame range set: {start_frame} to {end_frame}")
            cmds.inViewMessage(
                amg=f"📋 Frame range set: {start_frame}-{end_frame}", 
                pos='midCenter', 
                fade=True, 
                fadeStayTime=1000, 
                fadeOutTime=300
            )
            
        except Exception as e:
            cmds.confirmDialog(
                title="Error", 
                message=f"Failed to set frame range:\n{str(e)}", 
                button=["OK"]
            )
            
    def _update_frame_range(self, *args):
        """Update frame range from current timeline."""
        start_frame = int(cmds.playbackOptions(query=True, minTime=True))
        end_frame = int(cmds.playbackOptions(query=True, maxTime=True))
        cmds.intField(self.ui_elements['start_frame'], edit=True, value=start_frame)
        cmds.intField(self.ui_elements['end_frame'], edit=True, value=end_frame)
        
        # Auto-update frame name fields
        self._update_frame_name_fields()
        
        # Show feedback
        self._update_status(f"Timeline range: {start_frame} to {end_frame}")
        cmds.inViewMessage(
            amg=f"📈 Timeline range: {start_frame}-{end_frame}", 
            pos='midCenter', 
            fade=True, 
            fadeStayTime=1000, 
            fadeOutTime=300
        )
        
    def _update_frame_name_fields(self, *args):
        """Update frame naming fields based on current frame range."""
        try:
            start_frame = cmds.intField(self.ui_elements['start_frame'], query=True, value=True)
            end_frame = cmds.intField(self.ui_elements['end_frame'], query=True, value=True)
            
            if start_frame >= end_frame:
                return
                
            # Clear existing frame name fields
            if 'frame_name_fields' in self.ui_elements:
                for field in self.ui_elements['frame_name_fields'].values():
                    if cmds.textField(field, exists=True):
                        cmds.deleteUI(field)
            
            # Clear the layout
            children = cmds.columnLayout(self.ui_elements['frame_names_column'], query=True, childArray=True)
            if children:
                for child in children:
                    cmds.deleteUI(child)
            
            # Create new frame name fields
            self.ui_elements['frame_name_fields'] = {}
            
            for frame in range(start_frame, end_frame + 1):
                frame_layout = cmds.rowLayout(
                    numberOfColumns=2,
                    columnWidth2=(80, 200),
                    columnAttach=[(1, 'left', 0), (2, 'left', 10)],
                    parent=self.ui_elements['frame_names_column']
                )
                
                cmds.text(label=f"Frame {frame}:", parent=frame_layout)
                
                # Default names based on common usage
                default_names = {0: "OLD", 1: "NEW"}
                default_name = default_names.get(frame, f"Option{chr(65 + (frame - 2))}" if frame >= 2 else "")
                
                self.ui_elements['frame_name_fields'][frame] = cmds.textField(
                    text=default_name,
                    placeholderText=f"Label for frame {frame}",
                    parent=frame_layout
                )
                
        except Exception as e:
            print(f"Error updating frame name fields: {e}")
        
    def _update_status(self, message):
        """Update status message."""
        cmds.text(self.ui_elements['status'], edit=True, label=message)
        cmds.refresh()
        
    def _update_progress(self, value, visible=True):
        """Update progress bar."""
        cmds.progressBar(self.ui_elements['progress'], edit=True, progress=value, visible=visible)
        cmds.refresh()
        
    def _create_gif(self, *args):
        """Create the animated GIF from Maya viewport captures with improved color quality."""
        try:
            # Get settings
            output_path = cmds.textField(self.ui_elements['path_field'], query=True, text=True)
            start_frame = cmds.intField(self.ui_elements['start_frame'], query=True, value=True)
            end_frame = cmds.intField(self.ui_elements['end_frame'], query=True, value=True)
            frame_duration = cmds.intField(self.ui_elements['frame_duration'], query=True, value=True)
            size_option = cmds.optionMenu(self.ui_elements['gif_size'], query=True, value=True)
            format_option = cmds.optionMenu(self.ui_elements['image_format'], query=True, value=True)
            show_viewport_elements = cmds.checkBox(self.ui_elements['show_viewport_elements'], query=True, value=True)
            high_quality = cmds.checkBox(self.ui_elements['high_quality_colors'], query=True, value=True)
            
            # Get text settings
            text_color_rgb = cmds.colorSliderGrp(self.ui_elements['text_color'], query=True, rgb=True)
            text_color = tuple(int(c * 255) for c in text_color_rgb)
            label_position = cmds.optionMenu(self.ui_elements['label_position'], query=True, value=True)
            
            # Get frame names (dynamic system)
            frame_names = {}
            if 'frame_name_fields' in self.ui_elements:
                for frame, field in self.ui_elements['frame_name_fields'].items():
                    if cmds.textField(field, exists=True):
                        name = cmds.textField(field, query=True, text=True).strip()
                        frame_names[frame] = name if name else ""
            
            # Validate
            if start_frame >= end_frame:
                cmds.confirmDialog(title="Error", message="Start frame must be less than end frame!", button=["OK"])
                return
                
            if not os.path.exists(output_path):
                os.makedirs(output_path)
                
            # Setup
            cmds.button(self.ui_elements['create_button'], edit=True, enable=False)
            cmds.rowLayout(self.ui_elements['copy_buttons_layout'], edit=True, visible=False)
            self._update_progress(0, True)
            self._update_status("Creating GIF...")
            
            # Determine format
            if "JPG" in format_option:
                image_format, file_extension = "jpg", "jpg"
            else:
                image_format, file_extension = "png", "png"
            
            # Playblast settings
            if "100%" in size_option:
                use_viewport_size, playblast_percent = True, 100
            else:
                use_viewport_size = False
                playblast_percent = 75 if "75%" in size_option else 50
            
            # Create temp directory and playblast
            self.temp_dir = tempfile.mkdtemp()
            temp_file = os.path.join(self.temp_dir, "frame")
            current_time = cmds.currentTime(query=True)
            
            try:
                if use_viewport_size:
                    cmds.playblast(filename=temp_file, format="image", compression=image_format,
                                 startTime=start_frame, endTime=end_frame, viewer=False,
                                 showOrnaments=show_viewport_elements, framePadding=4,
                                 percent=playblast_percent, quality=90)
                else:
                    width, height = int(640 * (playblast_percent/100)), int(480 * (playblast_percent/100))
                    cmds.playblast(filename=temp_file, format="image", compression=image_format,
                                 startTime=start_frame, endTime=end_frame, viewer=False,
                                 showOrnaments=show_viewport_elements, framePadding=4,
                                 percent=playblast_percent, quality=90, widthHeight=[width, height])
                
                self._update_progress(40)
                self._update_status("Processing frames...")
                
                # Collect frames
                frame_files = []
                for frame in range(start_frame, end_frame + 1):
                    frame_file = f"{temp_file}.{frame:04d}.{file_extension}"
                    if os.path.exists(frame_file):
                        frame_files.append(frame_file)
                
                if not frame_files:
                    raise Exception("No frames captured!")
                
                # Add text overlays
                if any(frame_names.values()):
                    self._update_status("Adding text labels...")
                    frame_files = self._add_text_overlays(frame_files, frame_names, text_color, label_position, start_frame)
                
                self._update_progress(60)
                self._update_status("Creating GIF with improved colors...")
                
                # Load images
                images = [Image.open(f) for f in frame_files]
                
                # Generate filename
                scene_name = cmds.file(query=True, sceneName=True, shortName=True)
                base_name = os.path.splitext(scene_name)[0] if scene_name else "maya_gif"
                gif_filename = f"{base_name}_frames_{start_frame}_{end_frame}.gif"
                gif_path = os.path.join(output_path, gif_filename)
                
                # Create GIF with improved color quality
                if high_quality:
                    # Method from Pillow issue #3788: Create master image with all frames
                    # stacked together, then generate adaptive palette from that
                    frame_width, frame_height = images[0].size
                    master_height = frame_height * len(images)
                    master = Image.new('RGB', (frame_width, master_height))
                    
                    # Paste all frames into master image
                    for index, img in enumerate(images):
                        master.paste(img.convert('RGB'), (0, frame_height * index))
                    
                    # Convert master to P mode with ADAPTIVE palette
                    master = master.convert('P', palette=Image.ADAPTIVE, colors=256)
                    
                    # Apply master palette to all frames
                    quantized_images = []
                    for img in images:
                        img_rgb = img.convert('RGB')
                        # Convert using master palette
                        img_p = img_rgb.quantize(palette=master, dither=Image.FLOYDSTEINBERG)
                        quantized_images.append(img_p)
                    
                    # Save with shared palette
                    quantized_images[0].save(
                        gif_path,
                        save_all=True,
                        append_images=quantized_images[1:],
                        duration=frame_duration,
                        loop=0,
                        optimize=True,
                        disposal=2  # Clear previous frame
                    )
                else:
                    # Standard save (faster but lower quality)
                    images[0].save(
                        gif_path,
                        save_all=True,
                        append_images=images[1:],
                        duration=frame_duration,
                        loop=0,
                        optimize=True
                    )
                
                # Store path
                self.last_gif_path = gif_path
                
                self._update_progress(100)
                self._update_status("GIF created successfully!")
                
                # Auto-copy path and open GIF
                self._copy_to_clipboard(gif_path)
                try:
                    system = platform.system()
                    if system == "Linux":
                        subprocess.Popen(["xdg-open", gif_path])
                    elif system == "Darwin":
                        subprocess.Popen(["open", gif_path])
                    elif system == "Windows":
                        subprocess.Popen(["start", gif_path], shell=True)
                except:
                    pass
                
                # Restore time and show copy buttons
                cmds.currentTime(current_time)
                cmds.rowLayout(self.ui_elements['copy_buttons_layout'], edit=True, visible=True)
                
                cmds.inViewMessage(
                    amg="🎬 GIF created! Path copied to clipboard", 
                    pos='midCenter', 
                    fade=True, 
                    fadeStayTime=1500, 
                    fadeOutTime=500
                )
                
            except Exception as e:
                raise Exception(f"Playblast failed: {str(e)}")
                
        except Exception as e:
            self._update_status("Error occurred!")
            cmds.confirmDialog(title="Error", message=f"Failed to create GIF:\n{str(e)}", button=["OK"])
            
        finally:
            if self.temp_dir and os.path.exists(self.temp_dir):
                shutil.rmtree(self.temp_dir)
            cmds.button(self.ui_elements['create_button'], edit=True, enable=True)
            self._update_progress(0, False)
            
    def _add_text_overlays(self, frame_files, frame_names, text_color, label_position, start_frame):
        """Add text overlays to frames."""
        processed_files = []
        
        for i, frame_file in enumerate(frame_files):
            frame_num = start_frame + i
            frame_name = frame_names.get(frame_num, "")
            
            if frame_name:
                img = Image.open(frame_file)
                draw = ImageDraw.Draw(img)
                
                # Font
                try:
                    font_size = max(16, int(img.height * 0.05))
                    try:
                        font = ImageFont.truetype("/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf", font_size)
                    except:
                        font = ImageFont.load_default()
                except:
                    font = ImageFont.load_default()
                
                # Position
                try:
                    bbox = draw.textbbox((0, 0), frame_name, font=font)
                    text_width, text_height = bbox[2] - bbox[0], bbox[3] - bbox[1]
                except:
                    text_width, text_height = draw.textsize(frame_name, font=font)
                
                padding = 20
                img_width, img_height = img.size
                
                if "Left" in label_position:
                    text_x = padding
                elif "Center" in label_position:
                    text_x = (img_width - text_width) // 2
                elif "Right" in label_position:
                    text_x = img_width - text_width - padding
                else:
                    text_x = padding
                
                if "Top" in label_position:
                    text_y = padding
                elif "Middle" in label_position:
                    text_y = (img_height - text_height) // 2
                elif "Bottom" in label_position:
                    text_y = img_height - text_height - padding
                else:
                    text_y = padding
                
                # Draw with outline
                for dx in range(-2, 3):
                    for dy in range(-2, 3):
                        if dx != 0 or dy != 0:
                            draw.text((text_x + dx, text_y + dy), frame_name, font=font, fill=(0, 0, 0))
                
                draw.text((text_x, text_y), frame_name, font=font, fill=text_color)
                
                new_file = frame_file.replace('.', '_labeled.')
                img.save(new_file)
                processed_files.append(new_file)
            else:
                processed_files.append(frame_file)
        
        return processed_files
        
    def _create_shelf_button(self, *args):
        """Create a shelf button with current settings."""
        try:
            # Get all current settings
            output_path = cmds.textField(self.ui_elements['path_field'], query=True, text=True)
            start_frame = cmds.intField(self.ui_elements['start_frame'], query=True, value=True)
            end_frame = cmds.intField(self.ui_elements['end_frame'], query=True, value=True)
            frame_duration = cmds.intField(self.ui_elements['frame_duration'], query=True, value=True)
            size_option = cmds.optionMenu(self.ui_elements['gif_size'], query=True, value=True)
            format_option = cmds.optionMenu(self.ui_elements['image_format'], query=True, value=True)
            show_viewport_elements = cmds.checkBox(self.ui_elements['show_viewport_elements'], query=True, value=True)
            high_quality = cmds.checkBox(self.ui_elements['high_quality_colors'], query=True, value=True)
            text_color_rgb = cmds.colorSliderGrp(self.ui_elements['text_color'], query=True, rgb=True)
            text_color = tuple(int(c * 255) for c in text_color_rgb)
            label_position = cmds.optionMenu(self.ui_elements['label_position'], query=True, value=True)
            
            frame_names = {}
            if 'frame_name_fields' in self.ui_elements:
                for frame, field in self.ui_elements['frame_name_fields'].items():
                    if cmds.textField(field, exists=True):
                        name = cmds.textField(field, query=True, text=True).strip()
                        frame_names[frame] = name if name else ""
            
            if "JPG" in format_option:
                image_format, file_extension = "jpg", "jpg"
            else:
                image_format, file_extension = "png", "png"
            
            if "100%" in size_option:
                use_viewport_size, playblast_percent = True, 100
            else:
                use_viewport_size = False
                playblast_percent = 75 if "75%" in size_option else 50
            
            # Create shelf button on Custom shelf
            try:
                # Compact shelf script with high quality support
                shelf_script = f'''# Gifit Pro One Click GIF v08
import maya.cmds as cmds, os, tempfile, shutil, subprocess, platform
from PIL import Image, ImageDraw, ImageFont

def one_click_gif():
    try:
        os.makedirs("{output_path}", exist_ok=True)
        temp_dir, temp_file = tempfile.mkdtemp(), tempfile.mkdtemp() + "/frame"
        current_time = cmds.currentTime(query=True)
        
        # Playblast
        if {use_viewport_size}:
            cmds.playblast(filename=temp_file, format="image", compression="{image_format}",
                         startTime={start_frame}, endTime={end_frame}, viewer=False,
                         showOrnaments={show_viewport_elements}, framePadding=4, percent={playblast_percent}, quality=90)
        else:
            cmds.playblast(filename=temp_file, format="image", compression="{image_format}",
                         startTime={start_frame}, endTime={end_frame}, viewer=False, showOrnaments={show_viewport_elements},
                         framePadding=4, percent={playblast_percent}, quality=90, widthHeight=[{int(640*(playblast_percent/100))}, {int(480*(playblast_percent/100))}])
        
        # Process frames
        frame_files = [f"{{temp_file}}.{{i:04d}}.{file_extension}" for i in range({start_frame}, {end_frame}+1) if os.path.exists(f"{{temp_file}}.{{i:04d}}.{file_extension}")]
        frame_names = {frame_names}
        
        # Add text if needed
        for i, frame_file in enumerate(frame_files):
            frame_num = {start_frame} + i
            if frame_num in frame_names and frame_names[frame_num]:
                img = Image.open(frame_file)
                draw = ImageDraw.Draw(img)
                font_size = max(16, int(img.height * 0.05))
                try: font = ImageFont.truetype("/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf", font_size)
                except: font = ImageFont.load_default()
                
                text = frame_names[frame_num]
                padding = 20
                if "Left" in "{label_position}": x = padding
                elif "Center" in "{label_position}": x = (img.width - len(text)*font_size//2) // 2
                else: x = img.width - len(text)*font_size//2 - padding
                if "Top" in "{label_position}": y = padding
                else: y = img.height - font_size - padding
                
                for dx in [-2,-1,0,1,2]:
                    for dy in [-2,-1,0,1,2]:
                        if dx or dy: draw.text((x+dx,y+dy), text, font=font, fill=(0,0,0))
                draw.text((x,y), text, font=font, fill={text_color})
                img.save(frame_file)
        
        # Load images
        images = [Image.open(f) for f in frame_files]
        scene_name = cmds.file(query=True, sceneName=True, shortName=True)
        base_name = os.path.splitext(scene_name)[0] if scene_name else "maya_gif"
        gif_path = os.path.join("{output_path}", f"{{base_name}}_{start_frame}_{end_frame}.gif")
        
        # Create GIF with quality
        if {high_quality}:
            all_pixels = []
            for img in images:
                all_pixels.extend(list(img.convert('RGB').getdata()))
            palette_img = Image.new('RGB', (1, len(all_pixels)))
            palette_img.putdata(all_pixels)
            palette_img = palette_img.quantize(colors=256, method=Image.MEDIANCUT)
            quantized = [img.convert('RGB').quantize(palette=palette_img, dither=Image.FLOYDSTEINBERG) for img in images]
            quantized[0].save(gif_path, save_all=True, append_images=quantized[1:], duration={frame_duration}, loop=0, optimize=True, disposal=2)
        else:
            images[0].save(gif_path, save_all=True, append_images=images[1:], duration={frame_duration}, loop=0, optimize=True)
        
        # Copy and open
        system = platform.system()
        try:
            if system == "Linux": subprocess.run(["xclip", "-selection", "clipboard"], input=gif_path.encode())
            elif system == "Darwin": subprocess.run(["pbcopy"], input=gif_path.encode())
            elif system == "Windows": subprocess.run(["clip"], input=gif_path.encode())
        except: pass
        
        try:
            if system == "Linux": subprocess.Popen(["xdg-open", gif_path])
            elif system == "Darwin": subprocess.Popen(["open", gif_path])
            elif system == "Windows": subprocess.Popen(["start", gif_path], shell=True)
        except: pass
        
        cmds.currentTime(current_time)
        cmds.inViewMessage(amg="🎬 One Click GIF created!", pos='midCenter', fade=True, fadeStayTime=1500, fadeOutTime=500)
        shutil.rmtree(temp_dir)
    except Exception as e:
        cmds.inViewMessage(amg=f"❌ Error: {{str(e)[:40]}}", pos='midCenter', fade=True, fadeStayTime=2000, fadeOutTime=500)

one_click_gif()'''
                
                cmds.shelfButton(
                    parent="Custom",
                    label="GIF",
                    command=shelf_script,
                    annotation=f"One Click GIF: {start_frame}-{end_frame}, {frame_duration}ms, HQ={high_quality}",
                    image="frameCache.svg",
                    sourceType="python"
                )
                
                cmds.inViewMessage(
                    amg="🔥 One Click GIF icon created on Custom shelf!", 
                    pos='midCenter', 
                    fade=True, 
                    fadeStayTime=1500, 
                    fadeOutTime=500
                )
                
            except:
                cmds.inViewMessage(
                    amg="⚠️ Check Custom shelf tab", 
                    pos='midCenter', 
                    fade=True, 
                    fadeStayTime=1500, 
                    fadeOutTime=500
                )
                print("# Gifit Pro One Click GIF Script:")
                print(shelf_script)
                
        except Exception as e:
            cmds.inViewMessage(
                amg=f"❌ One Click GIF creation failed", 
                pos='midCenter', 
                fade=True, 
                fadeStayTime=1500, 
                fadeOutTime=500
            )
    
    def _cleanup_saved_files(self, *args):
        """Remove all files created by this tool from the output directory."""
        try:
            output_path = cmds.textField(self.ui_elements['path_field'], query=True, text=True)
            
            if not os.path.exists(output_path):
                cmds.confirmDialog(
                    title="No Output Directory", 
                    message="Output directory doesn't exist. Nothing to clean up!", 
                    button=["OK"]
                )
                return
            
            # Find files created by this tool
            files_to_delete = []
            
            # Look for GIF files with our naming pattern
            for file in os.listdir(output_path):
                file_path = os.path.join(output_path, file)
                if os.path.isfile(file_path):
                    # GIF files: "*_frames_*.gif" or "*_OLD_NEW.gif"
                    if ("_frames_" in file or "_OLD_NEW" in file) and file.endswith(".gif"):
                        files_to_delete.append(file_path)
                    # Viewport captures: "*_viewport_*.jpg"
                    elif "_viewport_" in file and file.endswith(".jpg"):
                        files_to_delete.append(file_path)
            
            if not files_to_delete:
                cmds.confirmDialog(
                    title="Nothing to Clean", 
                    message="No files created by Gifit Pro found in output directory.", 
                    button=["OK"]
                )
                return
            
            # Show confirmation dialog
            file_count = len(files_to_delete)
            file_list = "\n".join([os.path.basename(f) for f in files_to_delete[:10]])
            if file_count > 10:
                file_list += f"\n... and {file_count - 10} more files"
            
            confirm_message = f"Delete {file_count} files created by Gifit Pro?\n\nFiles to delete:\n{file_list}"
            
            result = cmds.confirmDialog(
                title="Confirm Cleanup",
                message=confirm_message,
                button=["Delete All", "Cancel"],
                defaultButton="Cancel",
                cancelButton="Cancel",
                dismissString="Cancel"
            )
            
            if result == "Delete All":
                # Delete the files
                deleted_count = 0
                failed_count = 0
                
                for file_path in files_to_delete:
                    try:
                        os.remove(file_path)
                        deleted_count += 1
                    except Exception as e:
                        failed_count += 1
                        print(f"Failed to delete {file_path}: {e}")
                
                # Clear stored paths if they were deleted
                if self.last_gif_path and self.last_gif_path in files_to_delete:
                    self.last_gif_path = None
                    cmds.rowLayout(self.ui_elements['copy_buttons_layout'], edit=True, visible=False)
                    
                if self.last_image_path and self.last_image_path in files_to_delete:
                    self.last_image_path = None
                
                # Show results
                if failed_count == 0:
                    self._update_status(f"Cleanup complete! Deleted {deleted_count} files.")
                    cmds.inViewMessage(
                        amg=f"🗑️ Deleted {deleted_count} files!", 
                        pos='midCenter', 
                        fade=True, 
                        fadeStayTime=1500, 
                        fadeOutTime=500
                    )
                else:
                    self._update_status(f"Deleted {deleted_count} files, {failed_count} failed.")
                    cmds.confirmDialog(
                        title="Cleanup Results",
                        message=f"Deleted {deleted_count} files successfully.\n{failed_count} files could not be deleted.",
                        button=["OK"]
                    )
            
        except Exception as e:
            cmds.confirmDialog(
                title="Cleanup Error", 
                message=f"Error during cleanup:\n{str(e)}", 
                button=["OK"]
            )
            
    def _open_output_folder(self, *args):
        """Open the output folder."""
        if self.last_gif_path:
            output_folder = os.path.dirname(self.last_gif_path)
            self._open_folder(output_folder)
        else:
            output_path = cmds.textField(self.ui_elements['path_field'], query=True, text=True)
            if os.path.exists(output_path):
                self._open_folder(output_path)
    
    def _open_gif_in_viewer(self, *args):
        """Open GIF in image viewer."""
        if self.last_gif_path and os.path.exists(self.last_gif_path):
            try:
                system = platform.system()
                if system == "Linux":
                    subprocess.Popen(["xdg-open", self.last_gif_path])
                elif system == "Darwin":
                    subprocess.Popen(["open", self.last_gif_path])
                elif system == "Windows":
                    subprocess.Popen(["start", self.last_gif_path], shell=True)
                
                cmds.inViewMessage(
                    amg="📖 GIF opened - copy from viewer!", 
                    pos='midCenter', 
                    fade=True, 
                    fadeStayTime=1500, 
                    fadeOutTime=500
                )
            except:
                cmds.inViewMessage(
                    amg="❌ Could not open GIF", 
                    pos='midCenter', 
                    fade=True, 
                    fadeStayTime=1500, 
                    fadeOutTime=500
                )
    
    def _copy_gif_path(self, *args):
        """Copy GIF path to clipboard."""
        if self.last_gif_path:
            self._copy_to_clipboard(self.last_gif_path)
            cmds.inViewMessage(
                amg="📋 Path copied!", 
                pos='midCenter', 
                fade=True, 
                fadeStayTime=1000, 
                fadeOutTime=300
            )
        else:
            cmds.inViewMessage(
                amg="❌ No GIF created yet!", 
                pos='midCenter', 
                fade=True, 
                fadeStayTime=1000, 
                fadeOutTime=300
            )
    
    def _copy_gif_file(self, *args):
        """Try to copy GIF image to clipboard."""
        if not self.last_gif_path or not os.path.exists(self.last_gif_path):
            cmds.inViewMessage(
                amg="❌ No GIF found!", 
                pos='midCenter', 
                fade=True, 
                fadeStayTime=1000, 
                fadeOutTime=300
            )
            return
        
        try:
            system = platform.system()
            if system == "Linux":
                with open(self.last_gif_path, 'rb') as f:
                    gif_data = f.read()
                subprocess.run(["xclip", "-selection", "clipboard", "-t", "image/gif"], input=gif_data, check=True)
                cmds.inViewMessage(
                    amg="📋 GIF data copied!", 
                    pos='midCenter', 
                    fade=True, 
                    fadeStayTime=1000, 
                    fadeOutTime=300
                )
            else:
                cmds.inViewMessage(
                    amg="⚠️ Use 'Open GIF' to copy manually", 
                    pos='midCenter', 
                    fade=True, 
                    fadeStayTime=1500, 
                    fadeOutTime=500
                )
        except:
            cmds.inViewMessage(
                amg="⚠️ Copy failed - use 'Open GIF'", 
                pos='midCenter', 
                fade=True, 
                fadeStayTime=1500, 
                fadeOutTime=500
            )
    
    def _copy_to_clipboard(self, text):
        """Copy text to clipboard."""
        try:
            system = platform.system()
            if system == "Linux":
                try:
                    subprocess.run(["xclip", "-selection", "clipboard"], input=text.encode(), check=True)
                except:
                    subprocess.run(["xsel", "--clipboard", "--input"], input=text.encode(), check=True)
            elif system == "Darwin":
                subprocess.run(["pbcopy"], input=text.encode(), check=True)
            elif system == "Windows":
                subprocess.run(["clip"], input=text.encode(), check=True)
        except:
            pass
    
    def _open_folder(self, path):
        """Open folder in file manager."""
        try:
            system = platform.system()
            if system == "Linux":
                subprocess.Popen(["xdg-open", path])
            elif system == "Darwin":
                subprocess.Popen(["open", path])
            elif system == "Windows":
                subprocess.Popen(["explorer", path])
        except:
            pass


def create_gifit_pro():
    """
    Main function to create and show Gifit Pro.
    
    Returns:
        GifitProCreator: The tool instance
    """
    try:
        import PIL
    except ImportError:
        cmds.confirmDialog(
            title="Missing Dependency",
            message="Gifit Pro requires PIL (Pillow).\nInstall with: pip install Pillow",
            button=["OK"]
        )
        return
    
    tool = GifitProCreator()
    tool.show_ui()
    return tool


# Auto-executable line
if __name__ == "__main__":
    create_gifit_pro()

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
