#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_camRefArt_v01.py  (was ab_CamRefArt)
"""
Cam Ref Art – Easy Image Reference for Maya
===========================================

Duplicate the **current perspective view** camera (Create Camera from View behavior),
attach an image plane (Monitor sRGB color space), and control it with a super compact UI.

Key updates in n05_003
----------------------
- **FIXED: Art on Top depth** - Depth only changes during Art on Top, restores when leaving
- **FIXED: Tear-off image planes** - Checks current state, only enables if OFF
- Normal mode preserves user's depth setting
- 4-Step View Mode with proper depth management

Internal note
-------------
Script created by ameneu and Claude Sonnet 4.5
Date: 2025-11-20
Version: n05_003
"""

from __future__ import annotations
import os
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

__author__  = "ameneu and Claude Sonnet 4.5"
__version__ = "n05_003"
__date__    = "2025-11-20"


def maya_main_window():
    """Returns the Maya main window as a QtWidgets.QWidget."""
    ptr = omui.MQtUtil.mainWindow()
    return wrapInstance(int(ptr), QtWidgets.QWidget)


def show_viewport_message(message, duration=3000):
    """Show temporary message in Maya viewport at bottom."""
    try:
        cmds.inViewMessage(amg=message, pos='botCenter', fade=True, fst=duration, fontSize=16)
    except:
        print(f"Cam Ref Art: {message}")


class CamRefArtCompactUI(_AbClickAway, QtWidgets.QWidget):
    """Super compact frameless Maya UI for Cam Ref Art tool."""
    
    def __init__(self, parent=None):
        """Initialize the Cam Ref Art UI."""
        super(CamRefArtCompactUI, self).__init__(parent or maya_main_window())
        
        # Window properties
        self.window_title = "Cam Ref Art"
        self.setWindowTitle(self.window_title)
        self.setWindowFlags(QtCore.Qt.FramelessWindowHint | QtCore.Qt.Window)
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        
        # Drag functionality
        self._drag_pos = None
        
        # Fixed width only - height will adjust dynamically
        self.setFixedWidth(260)
        self.setMinimumHeight(100)
        self.setMaximumHeight(900)
        
        # ameneu color scheme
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
        
        self.base_font_size = 11
        
        # Camera and image plane references
        self.cam_transform = None
        self.cam_shape = None
        self.image_plane = None
        self.image_plane_transform = None
        self.available_cameras = []
        
        # Saved depth for Art on Top mode
        self.saved_depth = 100.0
        self.previous_view_mode = 1  # Track previous mode (default is Normal)
        
        # Initialize camera list (but don't create camera)
        self.available_cameras = self._find_all_ref_cameras()
        
        # If cameras exist, bind to first one
        if self.available_cameras:
            self._bind_to_camera(self.available_cameras[0])
        
        self.build_ui()
        self._sync_ui_from_scene()
        
        # Position window at specified coordinates
        self.move(520, 226)
        
        # Adjust size to content after UI is built
        QtCore.QTimer.singleShot(0, self._adjust_window_size)
    
    def _adjust_window_size(self):
        """Adjust window size to fit content."""
        self.adjustSize()
    
    # ============ Camera Setup Methods ============
    
    def _find_all_ref_cameras(self):
        """Find all Cam_Ref_Art cameras in the scene."""
        cameras = []
        
        if cmds.objExists("Cam_Ref_Art"):
            shapes = cmds.listRelatives("Cam_Ref_Art", s=True, type="camera") or []
            if shapes:
                cameras.append("Cam_Ref_Art")
        
        all_transforms = cmds.ls("Cam_Ref_Art_*", type="transform") or []
        for xform in all_transforms:
            if cmds.objExists(xform):
                shapes = cmds.listRelatives(xform, s=True, type="camera") or []
                if shapes:
                    cameras.append(xform)
        
        return sorted(cameras)
    
    def _bind_to_camera(self, cam_name):
        """Bind to a specific camera by name."""
        if not cmds.objExists(cam_name):
            return False
        
        shapes = cmds.listRelatives(cam_name, s=True, type="camera") or []
        if not shapes:
            return False
        
        self.cam_transform = cam_name
        self.cam_shape = shapes[0]
        
        # Find image planes
        image_planes = self._find_all_image_planes(self.cam_shape)
        
        if image_planes:
            self.image_plane = image_planes[0]
            parents = cmds.listRelatives(self.image_plane, parent=True) or []
            self.image_plane_transform = parents[0] if parents else None
        else:
            self.image_plane = None
            self.image_plane_transform = None
        
        return True
    
    def _create_camera_and_load_image(self):
        """Create new camera from current view and load image in one step."""
        try:
            # Step 1: Create camera from current view
            panel = cmds.getPanel(withFocus=True)
            if not panel or not cmds.getPanel(typeOf=panel) == "modelPanel":
                panels = cmds.getPanel(type="modelPanel") or []
                panel = panels[0] if panels else None
            if not panel:
                show_viewport_message("No active model panel found", 2000)
                return False
            
            current_cam = cmds.modelPanel(panel, q=True, camera=True)
            if not current_cam:
                show_viewport_message("No camera found", 2000)
                return False
            
            if cmds.objectType(current_cam, isAType="camera"):
                src_shape = current_cam
                src_xform = cmds.listRelatives(src_shape, p=True, f=False)[0]
            else:
                src_xform = current_cam
                shapes = cmds.listRelatives(src_xform, s=True, type="camera") or []
                if not shapes:
                    show_viewport_message("No camera shape found", 2000)
                    return False
                src_shape = shapes[0]
            
            # Duplicate camera
            dup_xform = cmds.duplicate(src_xform, rr=True)[0]
            
            # Generate unique name
            base = "Cam_Ref_Art"
            name = base
            i = 1
            while cmds.objExists(name):
                name = f"{base}_{i:02d}"
                i += 1
            dup_xform = cmds.rename(dup_xform, name)
            
            self.cam_transform = dup_xform
            self.cam_shape = cmds.listRelatives(dup_xform, s=True, type="camera")[0]
            
            # Force perspective
            if cmds.attributeQuery("orthographic", n=self.cam_shape, exists=True):
                try:
                    cmds.setAttr(f"{self.cam_shape}.orthographic", 0)
                except:
                    pass
            
            # Copy camera attributes
            self._copy_camera_shape_attrs(src=src_shape, dst=self.cam_shape)
            
            # Switch to new camera
            cmds.modelPanel(panel, e=True, camera=self.cam_transform)
            
            # Step 2: Load image
            file_path = cmds.fileDialog2(fileMode=1, caption="Select Reference Image", okCaption="Import")
            if not file_path:
                show_viewport_message("Cancelled - No image selected")
                return False
            file_path = file_path[0]
            
            # Create image plane
            img_shape, img_xform = cmds.imagePlane(camera=self.cam_shape, fileName=file_path)
            self.image_plane = img_shape
            self.image_plane_transform = img_xform
            
            # Configure image plane
            try:
                if cmds.attributeQuery("type", n=img_shape, exists=True):
                    cmds.setAttr(f"{img_shape}.type", 3)
                if cmds.attributeQuery("displayOnlyIfCurrent", n=img_shape, exists=True):
                    cmds.setAttr(f"{img_shape}.displayOnlyIfCurrent", 1)
            except:
                pass
            
            # Set color space to Monitor sRGB
            self._set_image_plane_colorspace_monitor_srgb(img_shape)
            
            # Lock art by default
            self._lock_image_plane(True)
            
            # Update camera list
            self.available_cameras = self._find_all_ref_cameras()
            
            show_viewport_message(f"Created: {self.cam_transform} / {os.path.basename(file_path)}")
            return True
            
        except Exception as e:
            show_viewport_message(f"Error: {str(e)}")
            return False
    
    def _copy_camera_shape_attrs(self, src, dst):
        """Copy key camera shape attributes from src to dst."""
        try:
            for a in ("focalLength", "lensSqueezeRatio", "horizontalFilmAperture",
                      "verticalFilmAperture", "filmFit", "nearClipPlane", "farClipPlane"):
                if cmds.attributeQuery(a, n=src, exists=True) and cmds.attributeQuery(a, n=dst, exists=True):
                    cmds.setAttr(f"{dst}.{a}", cmds.getAttr(f"{src}.{a}"))
        except:
            pass
    
    def _find_all_image_planes(self, cam_shape):
        """Find all imagePlanes connected to the given camera shape."""
        planes = []
        
        if not cam_shape or not cmds.objExists(cam_shape):
            return planes
        
        try:
            if cmds.attributeQuery("imagePlane", node=cam_shape, exists=True):
                conns = cmds.listConnections(f"{cam_shape}.imagePlane", s=True, d=False) or []
                for n in conns:
                    if cmds.objExists(n) and cmds.nodeType(n) == "imagePlane":
                        if n not in planes:
                            planes.append(n)
            
            all_conns = cmds.listConnections(cam_shape, s=True, d=False, type="imagePlane") or []
            for n in all_conns:
                if cmds.objExists(n) and n not in planes:
                    planes.append(n)
            
            all_image_planes = cmds.ls(type="imagePlane") or []
            for img_plane in all_image_planes:
                try:
                    connected_cams = cmds.imagePlane(img_plane, q=True, camera=True) or []
                    if cam_shape in connected_cams:
                        if img_plane not in planes:
                            planes.append(img_plane)
                except:
                    pass
                    
        except Exception as e:
            print(f"Error finding image planes: {e}")
        
        return planes
    
    def _set_image_plane_colorspace_monitor_srgb(self, img_plane):
        """Set color space to Monitor sRGB as requested."""
        try:
            preferred_spaces = [
                "sRGB",
                "Monitor sRGB", 
                "srgb",
                "Utility - sRGB - Texture",
                "ACES - sRGB"
            ]
            
            for space in preferred_spaces:
                try:
                    cmds.setAttr(f"{img_plane}.colorSpace", space, type="string")
                    print(f"Color space set to: {space}")
                    return
                except:
                    continue
            
            try:
                all_spaces = cmds.colorManagementPrefs(q=True, inputColorSpaces=True) or []
                for s in all_spaces:
                    if isinstance(s, (list, tuple)) and len(s) >= 1:
                        s = s[0]
                    if isinstance(s, str) and "sRGB" in s:
                        try:
                            cmds.setAttr(f"{img_plane}.colorSpace", s, type="string")
                            print(f"Color space set to: {s}")
                            return
                        except:
                            continue
            except:
                pass
            
            cmds.setAttr(f"{img_plane}.colorSpace", "sRGB", type="string")
            
        except Exception as e:
            print(f"Warning: Could not set color space to sRGB: {e}")
    
    def _lock_image_plane(self, locked):
        """Lock or unlock the image plane transform to prevent selection."""
        if not self.image_plane_transform or not cmds.objExists(self.image_plane_transform):
            return
        
        try:
            attrs = ['tx', 'ty', 'tz', 'rx', 'ry', 'rz', 'sx', 'sy', 'sz', 'v']
            for attr in attrs:
                cmds.setAttr(f"{self.image_plane_transform}.{attr}", lock=locked)
            
            if locked:
                cmds.setAttr(f"{self.image_plane_transform}.overrideEnabled", 1)
                cmds.setAttr(f"{self.image_plane_transform}.overrideDisplayType", 2)
            else:
                cmds.setAttr(f"{self.image_plane_transform}.overrideEnabled", 0)
        except Exception as e:
            print(f"Lock art error: {e}")
    
    def _get_camera_panel(self):
        """Get the model panel currently showing this camera."""
        if not self.cam_transform or not cmds.objExists(self.cam_transform):
            return None
        
        try:
            all_panels = cmds.getPanel(type="modelPanel") or []
            for panel in all_panels:
                panel_cam = cmds.modelPanel(panel, q=True, camera=True)
                
                # Handle both transform and shape names
                if panel_cam == self.cam_transform or panel_cam == self.cam_shape:
                    return panel
                
                # Check if panel cam is the shape of our transform
                if cmds.objectType(panel_cam, isAType="transform"):
                    panel_cam_shapes = cmds.listRelatives(panel_cam, s=True, type="camera") or []
                    if self.cam_shape in panel_cam_shapes:
                        return panel
                elif cmds.objectType(panel_cam, isAType="camera"):
                    panel_cam_xform = cmds.listRelatives(panel_cam, p=True) or []
                    if panel_cam_xform and panel_cam_xform[0] == self.cam_transform:
                        return panel
        except:
            pass
        
        return None
    
    # ============ UI Building ============
    
    def build_ui(self):
        """Create the main user interface."""
        self._update_styles()
        
        main_layout = QtWidgets.QVBoxLayout(self)
        main_layout.setContentsMargins(6, 6, 6, 6)
        main_layout.setSpacing(4)
        main_layout.setSizeConstraint(QtWidgets.QLayout.SetMinAndMaxSize)
        
        self._create_header(main_layout)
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
            
            QLabel {{
                background-color: transparent;
                border: none;
            }}
            
            QPushButton {{
                background-color: {self.colors['bg_secondary']};
                color: {self.colors['text']};
                border-radius: 3px;
                padding: 4px;
                font-weight: bold;
                border: 1px solid {self.colors['bg_secondary']};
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
                width: 16px;
                height: 16px;
                margin: -5px 0;
                border-radius: 8px;
            }}
            
            QCheckBox {{
                spacing: 6px;
            }}
            
            QCheckBox::indicator {{
                width: 14px;
                height: 14px;
                border-radius: 2px;
                border: 1px solid {self.colors['accent']};
                background-color: {self.colors['bg_primary']};
            }}
            
            QCheckBox::indicator:checked {{
                background-color: {self.colors['success']};
                border: 1px solid {self.colors['success']};
            }}
            
            QComboBox {{
                background-color: {self.colors['bg_secondary']};
                border-radius: 3px;
                padding: 3px;
                border: 1px solid {self.colors['bg_secondary']};
            }}
            
            QComboBox:hover {{
                border: 1px solid {self.colors['accent']};
            }}
            
            QComboBox QAbstractItemView {{
                background-color: {self.colors['bg_secondary']};
                color: {self.colors['text']};
                selection-background-color: {self.colors['accent']};
            }}
            
            QDoubleSpinBox, QSpinBox {{
                background-color: {self.colors['bg_secondary']};
                border: 1px solid {self.colors['bg_secondary']};
                border-radius: 3px;
                padding: 2px;
            }}
            
            QFrame {{
                background-color: {self.colors['bg_secondary']};
                border-radius: 4px;
            }}
            
            QGroupBox {{
                font-weight: bold;
                border: 1px solid {self.colors['text_muted']};
                border-radius: 4px;
                margin-top: 6px;
                padding-top: 6px;
            }}
            
            QGroupBox::title {{
                subcontrol-origin: margin;
                left: 8px;
                padding: 0 3px;
            }}
        """)
    
    def _create_header(self, parent_layout):
        """Create compact header with title and control buttons."""
        header_layout = QtWidgets.QHBoxLayout()
        header_layout.setSpacing(2)
        
        title_label = QtWidgets.QLabel(self.window_title)
        title_label.setStyleSheet(f"font-size: {self.base_font_size + 2}px; font-weight: bold;")
        
        # Refresh button
        refresh_btn = QtWidgets.QPushButton("↻")
        refresh_btn.setFixedSize(18, 18)
        refresh_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['success']};
                color: white;
                border-radius: 9px;
                padding: 0px;
                border: none;
                font-size: {self.base_font_size}px;
            }}
            QPushButton:hover {{
                background-color: #3DBD73;
            }}
        """)
        refresh_btn.clicked.connect(self._force_refresh)
        refresh_btn.setToolTip("Refresh camera list")
        
        # Help button
        help_btn = QtWidgets.QPushButton("?")
        help_btn.setFixedSize(18, 18)
        help_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['accent']};
                color: white;
                border-radius: 9px;
                padding: 0px;
                border: none;
            }}
            QPushButton:hover {{
                background-color: {self.colors['accent_hover']};
            }}
        """)
        help_btn.clicked.connect(self._show_help)
        
        # Close button
        close_btn = QtWidgets.QPushButton("×")
        close_btn.setFixedSize(18, 18)
        close_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['danger']};
                color: white;
                border-radius: 9px;
                padding: 0px;
                border: none;
                font-size: {self.base_font_size + 2}px;
            }}
            QPushButton:hover {{
                background-color: #D95959;
            }}
        """)
        close_btn.clicked.connect(self.close)
        
        header_layout.addWidget(title_label)
        header_layout.addStretch()
        header_layout.addWidget(refresh_btn)
        header_layout.addWidget(help_btn)
        header_layout.addWidget(close_btn)
        
        parent_layout.addLayout(header_layout)
    
    def _create_main_content(self, parent_layout):
        """Create the main content area with SETUP and WORK sections."""
        # ============ SETUP SECTION ============
        self.setup_group = QtWidgets.QGroupBox("SETUP")
        self.setup_group.setCheckable(True)
        self.setup_group.setChecked(True)
        
        setup_container = QtWidgets.QWidget()
        setup_layout = QtWidgets.QVBoxLayout(setup_container)
        setup_layout.setSpacing(8)
        setup_layout.setContentsMargins(0, 0, 0, 0)
        
        # Camera selector
        cam_label = QtWidgets.QLabel("Camera:")
        cam_label.setStyleSheet("font-weight: normal; font-size: 10px;")
        setup_layout.addWidget(cam_label)
        
        cam_row = QtWidgets.QHBoxLayout()
        cam_row.setSpacing(2)
        
        self.cam_selector = QtWidgets.QComboBox()
        self.cam_selector.setMinimumHeight(22)
        self.cam_selector.currentIndexChanged.connect(self._on_cam_selection_changed)
        
        load_btn = QtWidgets.QPushButton("Load")
        load_btn.setFixedSize(50, 22)
        load_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['success']};
                color: white;
            }}
        """)
        load_btn.clicked.connect(self._load_camera_and_image)
        load_btn.setToolTip("Create camera from view + load image")
        
        cam_row.addWidget(self.cam_selector)
        cam_row.addWidget(load_btn)
        setup_layout.addLayout(cam_row)
        
        # Lock Camera
        self.lock_cam_cb = QtWidgets.QCheckBox("Lock Camera")
        self.lock_cam_cb.setStyleSheet("font-weight: normal;")
        self.lock_cam_cb.stateChanged.connect(self._toggle_camera_lock)
        setup_layout.addWidget(self.lock_cam_cb)
        
        # Depth
        depth_label = QtWidgets.QLabel("Depth:")
        depth_label.setStyleSheet("font-weight: normal;")
        setup_layout.addWidget(depth_label)
        
        depth_row = QtWidgets.QHBoxLayout()
        depth_row.setSpacing(2)
        
        self.depth_slider = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self.depth_slider.setMinimum(10)
        self.depth_slider.setMaximum(2000)
        self.depth_slider.setValue(100)
        self.depth_slider.setMinimumHeight(18)
        self.depth_slider.valueChanged.connect(self._on_depth_change)
        
        auto_btn = QtWidgets.QPushButton("A")
        auto_btn.setFixedSize(20, 18)
        auto_btn.clicked.connect(self._auto_fit_depth)
        auto_btn.setToolTip("Auto")
        
        depth_row.addWidget(self.depth_slider)
        depth_row.addWidget(auto_btn)
        setup_layout.addLayout(depth_row)
        
        # Nudge
        nudge_label = QtWidgets.QLabel("Nudge:")
        nudge_label.setStyleSheet("font-weight: normal;")
        setup_layout.addWidget(nudge_label)
        
        step_row = QtWidgets.QHBoxLayout()
        step_row.setSpacing(2)
        step_lbl = QtWidgets.QLabel("Step:")
        step_lbl.setFixedWidth(30)
        step_lbl.setStyleSheet("font-weight: normal; font-size: 10px;")
        
        self.offset_step = QtWidgets.QDoubleSpinBox()
        self.offset_step.setMinimumHeight(20)
        self.offset_step.setRange(0.001, 1.0)
        self.offset_step.setValue(0.05)
        self.offset_step.setDecimals(3)
        
        step_row.addWidget(step_lbl)
        step_row.addWidget(self.offset_step)
        setup_layout.addLayout(step_row)
        
        # Arrow grid
        arrow_grid = QtWidgets.QGridLayout()
        arrow_grid.setSpacing(4)
        
        up_btn = QtWidgets.QPushButton("▲")
        up_btn.setFixedHeight(28)
        up_btn.clicked.connect(lambda: self._nudge(0, 1))
        
        down_btn = QtWidgets.QPushButton("▼")
        down_btn.setFixedHeight(28)
        down_btn.clicked.connect(lambda: self._nudge(0, -1))
        
        left_btn = QtWidgets.QPushButton("◀")
        left_btn.setFixedHeight(28)
        left_btn.clicked.connect(lambda: self._nudge(-1, 0))
        
        right_btn = QtWidgets.QPushButton("▶")
        right_btn.setFixedHeight(28)
        right_btn.clicked.connect(lambda: self._nudge(1, 0))
        
        reset_btn = QtWidgets.QPushButton("Reset")
        reset_btn.setFixedHeight(28)
        reset_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['warning']};
                color: white;
            }}
        """)
        reset_btn.clicked.connect(self._reset_offsets)
        
        arrow_grid.addWidget(up_btn, 0, 1)
        arrow_grid.addWidget(left_btn, 1, 0)
        arrow_grid.addWidget(reset_btn, 1, 1)
        arrow_grid.addWidget(right_btn, 1, 2)
        arrow_grid.addWidget(down_btn, 2, 1)
        
        setup_layout.addLayout(arrow_grid)
        
        # All/Zoomed checkbox
        self.all_zoomed_cb = QtWidgets.QCheckBox("All/Zoomed")
        self.all_zoomed_cb.setStyleSheet("font-weight: normal;")
        self.all_zoomed_cb.stateChanged.connect(self._toggle_panzoom_mode)
        setup_layout.addWidget(self.all_zoomed_cb)
        
        # Pan/Zoom tools
        pz_grid = QtWidgets.QGridLayout()
        pz_grid.setSpacing(2)
        
        reset_pz = QtWidgets.QPushButton("Reset 1:1")
        reset_pz.setMinimumHeight(22)
        reset_pz.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['success']};
                color: white;
            }}
        """)
        reset_pz.clicked.connect(self._reset_panzoom)
        
        pan_btn = QtWidgets.QPushButton("2D Pan")
        pan_btn.setMinimumHeight(22)
        pan_btn.clicked.connect(self._enter_2d_pan_tool)
        
        zoom_btn = QtWidgets.QPushButton("2D Zoom")
        zoom_btn.setMinimumHeight(22)
        zoom_btn.clicked.connect(self._enter_2d_zoom_tool)
        
        pz_grid.addWidget(reset_pz, 0, 0, 1, 2)
        pz_grid.addWidget(pan_btn, 1, 0)
        pz_grid.addWidget(zoom_btn, 1, 1)
        
        setup_layout.addLayout(pz_grid)
        
        # Undo/Redo
        undo_row = QtWidgets.QHBoxLayout()
        undo_row.setSpacing(2)
        
        undo_btn = QtWidgets.QPushButton("Undo")
        undo_btn.setMinimumHeight(22)
        undo_btn.clicked.connect(self._undo)
        
        redo_btn = QtWidgets.QPushButton("Redo")
        redo_btn.setMinimumHeight(22)
        redo_btn.clicked.connect(self._redo)
        
        undo_row.addWidget(undo_btn)
        undo_row.addWidget(redo_btn)
        setup_layout.addLayout(undo_row)
        
        # ============ CAMERA ATTRIBUTES ============
        cam_attrs_label = QtWidgets.QLabel("Camera Attributes")
        cam_attrs_label.setStyleSheet("font-weight: bold; font-size: 12px;")
        setup_layout.addWidget(cam_attrs_label)
        
        # Angle of View
        aov_row = QtWidgets.QHBoxLayout()
        aov_lbl = QtWidgets.QLabel("Angle of View:")
        aov_lbl.setStyleSheet("font-weight: normal; font-size: 11px;")
        self.aov_value = QtWidgets.QLabel("54.43")
        self.aov_value.setStyleSheet(f"color: {self.colors['accent']}; font-weight: bold; font-size: 11px;")
        aov_row.addWidget(aov_lbl)
        aov_row.addStretch()
        aov_row.addWidget(self.aov_value)
        setup_layout.addLayout(aov_row)
        
        # Focal Length
        focal_label = QtWidgets.QLabel("Focal Length:")
        focal_label.setStyleSheet("font-weight: normal; font-size: 11px;")
        setup_layout.addWidget(focal_label)
        
        focal_row = QtWidgets.QHBoxLayout()
        focal_row.setSpacing(4)
        
        self.focal_slider = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self.focal_slider.setMinimum(10)
        self.focal_slider.setMaximum(200)
        self.focal_slider.setValue(35)
        self.focal_slider.setMinimumHeight(20)
        self.focal_slider.valueChanged.connect(self._on_focal_slider_change)
        
        self.focal_value_label = QtWidgets.QLabel("35.0")
        self.focal_value_label.setStyleSheet(f"color: {self.colors['text']}; font-size: 11px; min-width: 40px;")
        self.focal_value_label.setAlignment(QtCore.Qt.AlignRight)
        
        focal_row.addWidget(self.focal_slider)
        focal_row.addWidget(self.focal_value_label)
        setup_layout.addLayout(focal_row)
        
        # Camera Scale
        scale_label = QtWidgets.QLabel("Camera Scale:")
        scale_label.setStyleSheet("font-weight: normal; font-size: 11px;")
        setup_layout.addWidget(scale_label)
        
        scale_row = QtWidgets.QHBoxLayout()
        scale_row.setSpacing(4)
        
        self.cam_scale_slider = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self.cam_scale_slider.setMinimum(10)
        self.cam_scale_slider.setMaximum(1000)
        self.cam_scale_slider.setValue(100)
        self.cam_scale_slider.setMinimumHeight(20)
        self.cam_scale_slider.valueChanged.connect(self._on_cam_scale_slider_change)
        
        self.cam_scale_value_label = QtWidgets.QLabel("1.000")
        self.cam_scale_value_label.setStyleSheet(f"color: {self.colors['text']}; font-size: 11px; min-width: 40px;")
        self.cam_scale_value_label.setAlignment(QtCore.Qt.AlignRight)
        
        scale_row.addWidget(self.cam_scale_slider)
        scale_row.addWidget(self.cam_scale_value_label)
        setup_layout.addLayout(scale_row)
        
        # Camera presets
        preset_row = QtWidgets.QHBoxLayout()
        preset_row.setSpacing(2)
        
        preset_35mm = QtWidgets.QPushButton("35mm Std")
        preset_35mm.setMinimumHeight(24)
        preset_35mm.clicked.connect(lambda: self._apply_camera_preset("35mm"))
        
        preset_portrait = QtWidgets.QPushButton("Portrait")
        preset_portrait.setMinimumHeight(24)
        preset_portrait.clicked.connect(lambda: self._apply_camera_preset("portrait"))
        
        preset_row.addWidget(preset_35mm)
        preset_row.addWidget(preset_portrait)
        setup_layout.addLayout(preset_row)
        
        # Add container to group box
        group_layout = QtWidgets.QVBoxLayout()
        group_layout.setContentsMargins(6, 6, 6, 6)
        group_layout.addWidget(setup_container)
        self.setup_group.setLayout(group_layout)
        
        self.setup_container = setup_container
        
        parent_layout.addWidget(self.setup_group)
        
        # Connect toggle to resize window
        self.setup_group.toggled.connect(self._on_section_toggle)
        
        # ============ WORK SECTION ============
        self.work_group = QtWidgets.QGroupBox("WORK")
        self.work_group.setCheckable(True)
        self.work_group.setChecked(True)
        
        work_container = QtWidgets.QWidget()
        work_layout = QtWidgets.QVBoxLayout(work_container)
        work_layout.setSpacing(4)
        work_layout.setContentsMargins(0, 0, 0, 0)
        
        # Show Ref & X-Ray
        toggle_row1 = QtWidgets.QHBoxLayout()
        
        self.show_ref_cb = QtWidgets.QCheckBox("Show Ref")
        self.show_ref_cb.setStyleSheet("font-weight: normal;")
        self.show_ref_cb.setChecked(True)
        self.show_ref_cb.stateChanged.connect(self._toggle_reference_visibility)
        
        self.xray_cb = QtWidgets.QCheckBox("X-Ray")
        self.xray_cb.setStyleSheet("font-weight: normal;")
        self.xray_cb.setChecked(False)
        self.xray_cb.stateChanged.connect(self._toggle_xray_mode)
        
        toggle_row1.addWidget(self.show_ref_cb)
        toggle_row1.addWidget(self.xray_cb)
        work_layout.addLayout(toggle_row1)
        
        # Lock Art & Camera View Only
        toggle_row2 = QtWidgets.QHBoxLayout()
        
        self.lock_art_cb = QtWidgets.QCheckBox("Lock Art")
        self.lock_art_cb.setStyleSheet("font-weight: normal;")
        self.lock_art_cb.setChecked(True)
        self.lock_art_cb.stateChanged.connect(self._toggle_lock_art)
        
        self.cam_view_only_cb = QtWidgets.QCheckBox("Cam View Only")
        self.cam_view_only_cb.setStyleSheet("font-weight: normal;")
        self.cam_view_only_cb.setChecked(True)
        self.cam_view_only_cb.stateChanged.connect(self._toggle_camera_view_only)
        
        toggle_row2.addWidget(self.lock_art_cb)
        toggle_row2.addWidget(self.cam_view_only_cb)
        work_layout.addLayout(toggle_row2)
        
        # Tear Off Camera View button
        tearoff_btn = QtWidgets.QPushButton("Tear Off Camera View")
        tearoff_btn.setMinimumHeight(24)
        tearoff_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['warning']};
                color: white;
            }}
        """)
        tearoff_btn.clicked.connect(self._tear_off_camera_view)
        tearoff_btn.setToolTip("Create tear-off view WITHOUT art or HUD")
        work_layout.addWidget(tearoff_btn)
        
        # 4-Step View Slider
        view_label = QtWidgets.QLabel("View Mode:")
        view_label.setStyleSheet("font-weight: bold;")
        work_layout.addWidget(view_label)
        
        self.view_mode_slider = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self.view_mode_slider.setMinimum(0)
        self.view_mode_slider.setMaximum(3)  # Changed from 2 to 3 for 4 steps
        self.view_mode_slider.setValue(1)
        self.view_mode_slider.setTickPosition(QtWidgets.QSlider.TicksBelow)
        self.view_mode_slider.setTickInterval(1)
        self.view_mode_slider.setMinimumHeight(30)
        self.view_mode_slider.setStyleSheet(f"""
            QSlider::groove:horizontal {{
                height: 12px;
                background: {self.colors['bg_secondary']};
                border-radius: 6px;
            }}
            
            QSlider::handle:horizontal {{
                background: {self.colors['accent']};
                border: 3px solid {self.colors['bg_primary']};
                width: 24px;
                height: 24px;
                margin: -6px 0;
                border-radius: 12px;
            }}
        """)
        self.view_mode_slider.valueChanged.connect(self._on_view_mode_change)
        work_layout.addWidget(self.view_mode_slider)
        
        # View mode labels (4 steps)
        mode_labels_layout = QtWidgets.QGridLayout()
        mode_labels_layout.setSpacing(0)
        mode_labels_layout.setContentsMargins(0, 0, 0, 0)
        
        only_art_lbl = QtWidgets.QLabel("Only\nArt")
        only_art_lbl.setStyleSheet(f"font-size: 8px; color: {self.colors['text_muted']};")
        only_art_lbl.setAlignment(QtCore.Qt.AlignLeft | QtCore.Qt.AlignTop)
        
        normal_lbl = QtWidgets.QLabel("Normal")
        normal_lbl.setStyleSheet(f"font-size: 8px; color: {self.colors['text_muted']};")
        normal_lbl.setAlignment(QtCore.Qt.AlignCenter | QtCore.Qt.AlignTop)
        
        hide_art_lbl = QtWidgets.QLabel("Hide\nArt")
        hide_art_lbl.setStyleSheet(f"font-size: 8px; color: {self.colors['text_muted']};")
        hide_art_lbl.setAlignment(QtCore.Qt.AlignCenter | QtCore.Qt.AlignTop)
        
        art_top_lbl = QtWidgets.QLabel("Art on\nTop")
        art_top_lbl.setStyleSheet(f"font-size: 8px; color: {self.colors['text_muted']};")
        art_top_lbl.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignTop)
        
        mode_labels_layout.addWidget(only_art_lbl, 0, 0)
        mode_labels_layout.addWidget(normal_lbl, 0, 1)
        mode_labels_layout.addWidget(hide_art_lbl, 0, 2)
        mode_labels_layout.addWidget(art_top_lbl, 0, 3)
        work_layout.addLayout(mode_labels_layout)
        
        # Add container to group box
        work_group_layout = QtWidgets.QVBoxLayout()
        work_group_layout.setContentsMargins(6, 6, 6, 6)
        work_group_layout.addWidget(work_container)
        self.work_group.setLayout(work_group_layout)
        
        self.work_container = work_container
        
        parent_layout.addWidget(self.work_group)
        
        # Connect toggle to resize window
        self.work_group.toggled.connect(self._on_section_toggle)
    
    def _on_section_toggle(self, checked):
        """Handle section toggle and adjust window size."""
        # Hide/show container
        if self.sender() == self.setup_group:
            self.setup_container.setVisible(checked)
        elif self.sender() == self.work_group:
            self.work_container.setVisible(checked)
        
        # Adjust window size after a short delay to allow layout to update
        QtCore.QTimer.singleShot(0, self._adjust_window_size)
    
    # ============ UI Callbacks ============
    
    def _force_refresh(self):
        """Force refresh the camera list."""
        try:
            self.available_cameras = self._find_all_ref_cameras()
            self._sync_ui_from_scene()
            show_viewport_message(f"Refreshed: {len(self.available_cameras)} cameras found")
        except Exception as e:
            show_viewport_message(f"Refresh error: {str(e)}")
    
    def _sync_ui_from_scene(self):
        """Sync UI values from the current camera and image plane."""
        # Update camera selector
        self.cam_selector.blockSignals(True)
        self.cam_selector.clear()
        
        if self.available_cameras:
            for cam in self.available_cameras:
                self.cam_selector.addItem(cam)
            
            if self.cam_transform and self.cam_transform in self.available_cameras:
                index = self.available_cameras.index(self.cam_transform)
                self.cam_selector.setCurrentIndex(index)
        else:
            self.cam_selector.addItem("(no camera)")
        
        self.cam_selector.blockSignals(False)
        
        # Sync camera attributes
        if self.cam_shape and cmds.objExists(self.cam_shape):
            try:
                fl = cmds.getAttr(f"{self.cam_shape}.focalLength")
                self.focal_slider.blockSignals(True)
                self.focal_slider.setValue(int(fl))
                self.focal_value_label.setText(f"{fl:.1f}")
                self.focal_slider.blockSignals(False)
                
                aov = cmds.camera(self.cam_shape, q=True, hfv=True)
                self.aov_value.setText(f"{aov:.2f}")
                
                cam_scale = cmds.getAttr(f"{self.cam_shape}.cameraScale")
                self.cam_scale_slider.blockSignals(True)
                self.cam_scale_slider.setValue(int(cam_scale * 100))
                self.cam_scale_value_label.setText(f"{cam_scale:.3f}")
                self.cam_scale_slider.blockSignals(False)
                
                pz = cmds.getAttr(f"{self.cam_shape}.panZoomEnabled")
                self.all_zoomed_cb.setChecked(bool(pz))
            except:
                pass
        
        # Enable/disable controls
        has_image = self.image_plane is not None and cmds.objExists(self.image_plane)
        self.show_ref_cb.setEnabled(has_image)
        self.depth_slider.setEnabled(has_image)
        self.offset_step.setEnabled(has_image)
        
        if has_image:
            try:
                depth = cmds.getAttr(f"{self.image_plane}.depth")
                self.depth_slider.setValue(int(depth))
            except:
                pass
            
            try:
                visible = cmds.getAttr(f"{self.image_plane}.visibility")
                self.show_ref_cb.setChecked(bool(visible))
            except:
                pass
            
            try:
                display_only = cmds.getAttr(f"{self.image_plane}.displayOnlyIfCurrent")
                self.cam_view_only_cb.setChecked(bool(display_only))
            except:
                pass
        
        if self.cam_transform and cmds.objExists(self.cam_transform):
            try:
                locked = cmds.getAttr(f"{self.cam_transform}.tx", lock=True)
                self.lock_cam_cb.setChecked(locked)
            except:
                pass
    
    def _on_cam_selection_changed(self, index):
        """Handle camera selection change."""
        if index < 0 or index >= len(self.available_cameras):
            return
        
        cam = self.available_cameras[index]
        
        if cam != self.cam_transform:
            if self._bind_to_camera(cam):
                self._sync_ui_from_scene()
                show_viewport_message(f"Switched to: {cam}")
                
                # Switch viewport to this camera
                try:
                    panel = cmds.getPanel(withFocus=True)
                    if panel and cmds.getPanel(typeOf=panel) == "modelPanel":
                        cmds.modelPanel(panel, e=True, camera=self.cam_transform)
                except:
                    pass
    
    def _load_camera_and_image(self):
        """Load button: Create camera from view + load image."""
        if self._create_camera_and_load_image():
            self._sync_ui_from_scene()
    
    def _toggle_camera_lock(self):
        """Lock or unlock camera transform attributes."""
        if not self.cam_transform or not cmds.objExists(self.cam_transform):
            return
        
        locked = self.lock_cam_cb.isChecked()
        attrs = ['tx', 'ty', 'tz', 'rx', 'ry', 'rz', 'sx', 'sy', 'sz']
        
        try:
            for attr in attrs:
                cmds.setAttr(f"{self.cam_transform}.{attr}", lock=locked)
            
            show_viewport_message(f"Camera {'locked' if locked else 'unlocked'}")
        except:
            pass
    
    def _toggle_reference_visibility(self):
        """Toggle image plane visibility."""
        if not self.image_plane or not cmds.objExists(self.image_plane):
            return
        
        visible = self.show_ref_cb.isChecked()
        
        try:
            cmds.setAttr(f"{self.image_plane}.visibility", int(visible))
            show_viewport_message(f"Reference {'visible' if visible else 'hidden'}")
        except:
            pass
    
    def _on_focal_slider_change(self, value):
        """Update camera focal length from slider."""
        if self.cam_shape and cmds.objExists(self.cam_shape):
            try:
                cmds.setAttr(f"{self.cam_shape}.focalLength", float(value))
                self.focal_value_label.setText(f"{float(value):.1f}")
                
                aov = cmds.camera(self.cam_shape, q=True, hfv=True)
                self.aov_value.setText(f"{aov:.2f}")
            except:
                pass
    
    def _on_cam_scale_slider_change(self, value):
        """Update camera scale from slider."""
        if self.cam_shape and cmds.objExists(self.cam_shape):
            try:
                scale_value = value / 100.0
                cmds.setAttr(f"{self.cam_shape}.cameraScale", scale_value)
                self.cam_scale_value_label.setText(f"{scale_value:.3f}")
            except:
                pass
    
    def _apply_camera_preset(self, preset_type):
        """Apply camera preset (35mm or portrait)."""
        if not self.cam_shape or not cmds.objExists(self.cam_shape):
            return
        
        try:
            if preset_type == "35mm":
                cmds.setAttr(f"{self.cam_shape}.focalLength", 35.0)
                cmds.setAttr(f"{self.cam_shape}.cameraScale", 1.0)
                show_viewport_message("Applied: 35mm Standard preset")
            elif preset_type == "portrait":
                cmds.setAttr(f"{self.cam_shape}.focalLength", 85.0)
                cmds.setAttr(f"{self.cam_shape}.cameraScale", 1.0)
                show_viewport_message("Applied: Portrait preset (85mm)")
            
            self._sync_ui_from_scene()
        except Exception as e:
            show_viewport_message(f"Preset error: {str(e)}")
    
    def _on_depth_change(self, value):
        """Update image plane depth."""
        if self.image_plane and cmds.objExists(self.image_plane):
            try:
                cmds.setAttr(f"{self.image_plane}.depth", float(value))
            except:
                pass
    
    def _auto_fit_depth(self):
        """Auto-fit depth based on focal length."""
        if not (self.cam_shape and self.image_plane):
            return
        
        try:
            fl = cmds.getAttr(f"{self.cam_shape}.focalLength")
        except:
            fl = 35.0
        
        target = max(50.0, min(600.0, fl * 3.0))
        
        try:
            cmds.setAttr(f"{self.image_plane}.depth", target)
            self.depth_slider.setValue(int(target))
            show_viewport_message(f"Depth: {target:.0f}")
        except:
            pass
    
    def _nudge(self, dx: int, dy: int):
        """Nudge image plane offset."""
        if not self.image_plane or not cmds.objExists(self.image_plane):
            show_viewport_message("No image plane selected")
            return
        
        step = self.offset_step.value()
        
        try:
            ox = cmds.getAttr(f"{self.image_plane}.offsetX")
            oy = cmds.getAttr(f"{self.image_plane}.offsetY")
            
            new_x = ox + (dx * step)
            new_y = oy + (dy * step)
            
            cmds.setAttr(f"{self.image_plane}.offsetX", new_x)
            cmds.setAttr(f"{self.image_plane}.offsetY", new_y)
            
            direction = ""
            if dx > 0:
                direction = "Right"
            elif dx < 0:
                direction = "Left"
            elif dy > 0:
                direction = "Up"
            elif dy < 0:
                direction = "Down"
            
            show_viewport_message(f"Nudged {direction}: X={new_x:.3f}, Y={new_y:.3f}")
        except Exception as e:
            show_viewport_message(f"Nudge error: {str(e)}")
    
    def _reset_offsets(self):
        """Reset image plane offsets to zero."""
        if not self.image_plane or not cmds.objExists(self.image_plane):
            return
        
        try:
            cmds.setAttr(f"{self.image_plane}.offsetX", 0.0)
            cmds.setAttr(f"{self.image_plane}.offsetY", 0.0)
            show_viewport_message("Offsets reset")
        except:
            pass
    
    def _toggle_panzoom_mode(self):
        """Toggle All/Zoomed mode (panZoomEnabled on camera)."""
        if not (self.cam_shape and cmds.objExists(self.cam_shape)):
            return
        
        try:
            state = 1 if self.all_zoomed_cb.isChecked() else 0
            cmds.setAttr(f"{self.cam_shape}.panZoomEnabled", state)
            
            mode_name = "Zoomed" if state else "All"
            show_viewport_message(f"Camera mode: {mode_name}")
        except:
            pass
    
    def _reset_panzoom(self):
        """Reset pan/zoom to 1:1."""
        if not (self.cam_shape and cmds.objExists(self.cam_shape)):
            return
        
        try:
            cmds.setAttr(f"{self.cam_shape}.panZoomEnabled", 1)
            cmds.setAttr(f"{self.cam_shape}.zoom", 1.0)
            cmds.setAttr(f"{self.cam_shape}.horizontalPan", 0.0)
            cmds.setAttr(f"{self.cam_shape}.verticalPan", 0.0)
            show_viewport_message("Pan/Zoom reset to 1:1")
        except:
            pass
    
    def _enter_2d_pan_tool(self):
        """Enter 2D Pan tool - sets mode to 2D Pan."""
        try:
            if self.cam_shape and cmds.objExists(self.cam_shape):
                cmds.setAttr(f"{self.cam_shape}.panZoomEnabled", 1)
            
            mel.eval('PanZoomTool;')
            mel.eval('panZoomCtx -e -panMode `currentCtx`;')
            
            show_viewport_message("2D Pan Tool - MMB drag to pan")
        except Exception as e:
            show_viewport_message(f"2D Pan Tool error: {str(e)}")
    
    def _enter_2d_zoom_tool(self):
        """Enter 2D Zoom tool - sets mode to 2D Zoom."""
        try:
            if self.cam_shape and cmds.objExists(self.cam_shape):
                cmds.setAttr(f"{self.cam_shape}.panZoomEnabled", 1)
            
            mel.eval('PanZoomTool;')
            mel.eval('panZoomCtx -e -zoomMode `currentCtx`;')
            
            show_viewport_message("2D Zoom Tool - MMB drag to zoom")
        except Exception as e:
            show_viewport_message(f"2D Zoom Tool error: {str(e)}")
    
    def _undo(self):
        """Undo view change."""
        try:
            mel.eval('UndoViewChange;')
            show_viewport_message("View undo")
        except Exception as e:
            show_viewport_message(f"Undo error: {str(e)}")
    
    def _redo(self):
        """Redo view change."""
        try:
            mel.eval('RedoViewChange;')
            show_viewport_message("View redo")
        except Exception as e:
            show_viewport_message(f"Redo error: {str(e)}")
    
    # ============ WORK Section Callbacks ============
    
    def _toggle_xray_mode(self):
        """Toggle X-Ray display mode ONLY in the panel showing this camera."""
        try:
            panel = self._get_camera_panel()
            
            if not panel:
                show_viewport_message("Camera not in any viewport")
                return
            
            xray_enabled = self.xray_cb.isChecked()
            cmds.modelEditor(panel, edit=True, xray=xray_enabled)
            
            show_viewport_message(f"X-Ray {'ON' if xray_enabled else 'OFF'} (camera view only)")
        except Exception as e:
            show_viewport_message(f"X-Ray error: {str(e)}")
    
    def _toggle_lock_art(self):
        """Toggle Lock Art on/off."""
        locked = self.lock_art_cb.isChecked()
        self._lock_image_plane(locked)
        show_viewport_message(f"Art {'locked' if locked else 'unlocked'}")
    
    def _toggle_camera_view_only(self):
        """Toggle art visibility only in camera view."""
        if not self.image_plane or not cmds.objExists(self.image_plane):
            return
        
        try:
            cam_only = 1 if self.cam_view_only_cb.isChecked() else 0
            cmds.setAttr(f"{self.image_plane}.displayOnlyIfCurrent", cam_only)
            
            mode_name = "Camera View Only" if cam_only else "All Views"
            show_viewport_message(f"Art visibility: {mode_name}")
        except Exception as e:
            show_viewport_message(f"Camera view toggle error: {str(e)}")
    
    def _tear_off_camera_view(self):
        """Create a tear-off window showing camera view WITHOUT the art/reference image and HUD."""
        try:
            # Get the panel showing this camera
            panel = self._get_camera_panel()
            
            if not panel:
                show_viewport_message("Camera not in any viewport")
                return
            
            # Check current global image plane visibility state
            try:
                current_imagePlane_state = cmds.modelEditor(panel, query=True, imagePlane=True)
            except:
                current_imagePlane_state = True
            
            # If image planes are OFF, turn them ON globally
            if not current_imagePlane_state:
                try:
                    cmds.modelEditor(panel, edit=True, imagePlane=True)
                    show_viewport_message("Enabled global image plane visibility")
                except:
                    pass
            
            # Create unique window name
            import time
            window_name = f"camRefTearOff_{int(time.time() * 1000)}"
            
            # Create new window
            if cmds.window(window_name, exists=True):
                cmds.deleteUI(window_name)
            
            window = cmds.window(
                window_name,
                title=f"Camera View - {self.cam_transform}",
                widthHeight=(800, 600),
                resizeToFitChildren=False,
                sizeable=True
            )
            
            # Create paneLayout to hold the modelPanel
            pane_layout = cmds.paneLayout(parent=window)
            
            # Create new model panel
            torn_panel = cmds.modelPanel(parent=pane_layout)
            
            # Set the camera
            cmds.modelPanel(torn_panel, edit=True, camera=self.cam_transform)
            
            # Copy display settings from original panel
            try:
                # Copy common display flags
                display_attrs = [
                    'displayAppearance',
                    'displayTextures', 
                    'displayLights',
                    'shadows',
                    'wireframeOnShaded',
                    'grid'
                ]
                
                for attr in display_attrs:
                    try:
                        value = cmds.modelEditor(panel, query=True, **{attr: True})
                        cmds.modelEditor(torn_panel, edit=True, **{attr: value})
                    except:
                        pass
                
                # Disable image planes in THIS tear-off panel only (art won't show here)
                try:
                    cmds.modelEditor(torn_panel, edit=True, imagePlane=False)
                except:
                    pass
                
                # IMPORTANT: Disable HUD in the tear-off view
                try:
                    cmds.modelEditor(torn_panel, edit=True, headsUpDisplay=False)
                except:
                    pass
                
                # Copy X-Ray mode if enabled
                try:
                    xray = cmds.modelEditor(panel, query=True, xray=True)
                    cmds.modelEditor(torn_panel, edit=True, xray=xray)
                except:
                    pass
                    
            except Exception as e:
                print(f"Warning: Could not copy all display settings: {e}")
            
            # Show window
            cmds.showWindow(window)
            
            show_viewport_message(f"Created tear-off camera view (no art, no HUD)")
            
        except Exception as e:
            show_viewport_message(f"Tear off error: {str(e)}")
    
    def _on_view_mode_change(self, value):
        """Handle 4-step view mode slider change - ONLY affects camera view panel."""
        if not self.image_plane or not cmds.objExists(self.image_plane):
            return
        
        panel = self._get_camera_panel()
        
        if not panel:
            show_viewport_message("Camera not in any viewport")
            return
        
        try:
            # If leaving Art on Top mode (previous was 3, new is not 3), restore depth
            if self.previous_view_mode == 3 and value != 3:
                if hasattr(self, 'saved_depth') and self.saved_depth > 0:
                    try:
                        cmds.setAttr(f"{self.image_plane}.depth", self.saved_depth)
                        self.depth_slider.blockSignals(True)
                        self.depth_slider.setValue(int(self.saved_depth))
                        self.depth_slider.blockSignals(False)
                    except:
                        pass
            
            # Update previous mode
            self.previous_view_mode = value
            
            # Apply the selected mode
            if value == 0:
                self._apply_only_art_mode(panel)
            elif value == 1:
                self._apply_normal_mode(panel)
            elif value == 2:
                self._apply_hide_art_mode(panel)
            elif value == 3:
                self._apply_art_on_top_mode(panel)
        except Exception as e:
            show_viewport_message(f"View mode error: {str(e)}")
    
    def _apply_only_art_mode(self, panel):
        """Apply Only Art mode - hide all geometry in specified panel."""
        try:
            cmds.modelEditor(panel, edit=True, polymeshes=False)
            cmds.modelEditor(panel, edit=True, nurbsSurfaces=False)
            cmds.modelEditor(panel, edit=True, subdivSurfaces=False)
            
            # Ensure image plane is visible
            if self.image_plane and cmds.objExists(self.image_plane):
                cmds.setAttr(f"{self.image_plane}.visibility", 1)
            
            show_viewport_message("Mode: Only Art (camera view)")
        except Exception as e:
            print(f"Only Art mode error: {e}")
    
    def _apply_normal_mode(self, panel):
        """Apply Normal mode - restore default view in specified panel."""
        try:
            cmds.modelEditor(panel, edit=True, polymeshes=True)
            cmds.modelEditor(panel, edit=True, nurbsSurfaces=True)
            cmds.modelEditor(panel, edit=True, subdivSurfaces=True)
            
            # Ensure image plane is visible
            if self.image_plane and cmds.objExists(self.image_plane):
                cmds.setAttr(f"{self.image_plane}.visibility", 1)
            
            show_viewport_message("Mode: Normal (camera view)")
        except Exception as e:
            print(f"Normal mode error: {e}")
    
    def _apply_hide_art_mode(self, panel):
        """Apply Hide Art mode - show geometry but hide image plane."""
        try:
            cmds.modelEditor(panel, edit=True, polymeshes=True)
            cmds.modelEditor(panel, edit=True, nurbsSurfaces=True)
            cmds.modelEditor(panel, edit=True, subdivSurfaces=True)
            
            # Hide image plane
            if self.image_plane and cmds.objExists(self.image_plane):
                cmds.setAttr(f"{self.image_plane}.visibility", 0)
            
            show_viewport_message("Mode: Hide Art (camera view)")
        except Exception as e:
            print(f"Hide Art mode error: {e}")
    
    def _apply_art_on_top_mode(self, panel):
        """Apply Art on Top mode - save current depth and set very close to camera."""
        try:
            cmds.modelEditor(panel, edit=True, polymeshes=True)
            cmds.modelEditor(panel, edit=True, nurbsSurfaces=True)
            cmds.modelEditor(panel, edit=True, subdivSurfaces=True)
            
            # Ensure image plane is visible
            if self.image_plane and cmds.objExists(self.image_plane):
                cmds.setAttr(f"{self.image_plane}.visibility", 1)
            
            # Save current depth before modifying
            try:
                self.saved_depth = cmds.getAttr(f"{self.image_plane}.depth")
            except:
                self.saved_depth = 100.0
            
            # Calculate close depth
            try:
                near_clip = cmds.getAttr(f"{self.cam_shape}.nearClipPlane")
            except:
                near_clip = 1.0
            
            on_top_depth = max(near_clip * 1.1, 2.0)
            
            # Set art close to camera
            cmds.setAttr(f"{self.image_plane}.depth", on_top_depth)
            
            show_viewport_message(f"Mode: Art on Top (depth: {on_top_depth:.1f}, saved: {self.saved_depth:.1f})")
        except Exception as e:
            print(f"Art on Top mode error: {e}")
    
    def _show_help(self):
        """Show help dialog."""
        help_dialog = QtWidgets.QDialog(self)
        help_dialog.setWindowTitle("Cam Ref Art - Help")
        help_dialog.setFixedSize(380, 580)
        help_dialog.setStyleSheet(f"""
            QDialog {{ 
                background-color: {self.colors['bg_primary']}; 
                color: {self.colors['text']};
            }}
        """)
        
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
        layout.setSpacing(10)
        layout.setContentsMargins(15, 15, 15, 15)
        
        help_text = QtWidgets.QLabel("""
<b>Cam Ref Art - Reference Image Tool</b><br><br>

<b>NEW in v05_003:</b><br>
- Art on Top only modifies depth temporarily<br>
- Depth automatically restores when leaving Art on Top<br>
- Tear-off checks image plane state before enabling<br>
- Proper depth management across all view modes<br><br>

<b>SETUP Section:</b><br>
- <b>Load:</b> Create camera from view + load image<br>
- Camera creation, focal length control<br>
- Depth control, nudge positioning<br>
- All/Zoomed + Pan/zoom tools (2D Pan, 2D Zoom)<br>
- <b>Camera Attributes:</b> Angle of View, Focal Length, Camera Scale<br>
- <b>Presets:</b> 35mm Standard, Portrait (85mm)<br><br>

<b>WORK Section:</b><br>
- <b>Show Ref:</b> Toggle reference visibility<br>
- <b>X-Ray:</b> Toggle X-Ray (camera view only)<br>
- <b>Lock Art:</b> Prevent art selection (on by default)<br>
- <b>Cam View Only:</b> Art visible only in cam view (ON by default)<br>
- <b>Tear Off Camera View:</b> Create window WITHOUT art or HUD<br><br>

<b>View Mode (4-Step Slider):</b><br>
Works only in camera view panel<br>
- <b>Only Art:</b> Hide all geometry<br>
- <b>Normal:</b> Standard view (default)<br>
- <b>Hide Art:</b> Show geometry, hide reference<br>
- <b>Art on Top:</b> Temporarily move art closer (auto-restores)<br><br>

<i>Created by ameneu and Claude Sonnet 4.5<br>
November 2025 - Version n05_003</i>
        """)
        help_text.setWordWrap(True)
        help_text.setStyleSheet(f"font-size: {self.base_font_size}px;")
        
        layout.addWidget(help_text)
        
        close_btn = QtWidgets.QPushButton("Close")
        close_btn.setMinimumHeight(28)
        close_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['accent']}; 
                color: white;
            }}
        """)
        close_btn.clicked.connect(help_dialog.close)
        layout.addWidget(close_btn)
        
        help_dialog.exec_()
    
    def mousePressEvent(self, event):
        """Handle mouse press for dragging."""
        widget = self.childAt(event.pos())
        if isinstance(widget, (QtWidgets.QPushButton, QtWidgets.QSlider, 
                              QtWidgets.QCheckBox, QtWidgets.QComboBox,
                              QtWidgets.QDoubleSpinBox, QtWidgets.QAbstractSpinBox,
                              QtWidgets.QGroupBox)):
            return
        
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
    """Launch the Cam Ref Art UI."""
    global cam_ref_art_ui
    try:
        cam_ref_art_ui.close()
    except:
        pass
    
    try:
        cam_ref_art_ui = CamRefArtCompactUI()
        cam_ref_art_ui.show()
        return cam_ref_art_ui
    except Exception as e:
        show_viewport_message(f"Error: {e}", 3000)


# Auto-executable line
if __name__ == "__main__":
    show_ui()

# ── Callable entry point ──────────────────────────────────────────────────
show = show_ui  # alias — call: import ab_camRefArt_v01; ab_camRefArt_v01.show()
