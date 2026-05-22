#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_camRefArtCompact_v01.py  (was ab_CamRefArt_compact)
"""
Cam Ref Art – Easy Image Reference for Maya
===========================================

Duplicate the **current perspective view** camera (Create Camera from View behavior),
attach an image plane (Monitor sRGB color space), and control it with a super compact UI.

Key updates in n01_006
----------------------
- **FIXED: Combined Camera/Image selector** - Shows "Cam_Ref_Art / image.jpg" format
- **FIXED: 2-Panel layout** - Uses proper "Two Panes Side by Side" layout
- **FIXED: 2D Zoom/Pan** - Same tool (PanZoomTool), different modes
- **FIXED: Undo/Redo** - Uses Maya's UndoViewChange/RedoViewChange commands
- **FIXED: Depth slider** - No longer drags the UI
- **FIXED: Nudge arrows** - Working with visual feedback
- **Super compact frameless UI** - 280x500px minimal space usage
- **Camera/Image pairs** - Each camera shows all its images in dropdown
- **Multiple images per camera** - Load and switch between references
- **No automatic image loading** - Clean startup, load when ready

Internal note
-------------
Script created by ameneu and Claude Sonnet 4.5
Date: 2025-11-17
Version: n01_006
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
__version__ = "n01_006"
__date__    = "2025-11-17"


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
        self.setFixedSize(280, 500)
        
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
        self.available_image_planes = []
        self.available_cameras = []
        self.camera_image_pairs = []  # List of (camera, image) tuples
        
        # Initialize camera setup - find all existing cameras first
        self.available_cameras = self._find_all_ref_cameras()
        
        if self.available_cameras:
            # Use the first available camera
            self._bind_to_camera(self.available_cameras[0])
        else:
            # Create new camera from current view
            self._ensure_from_current_view()
            self.available_cameras = self._find_all_ref_cameras()
        
        self.build_ui()
        self._sync_ui_from_scene()
        
        # Position window at specified coordinates
        self.move(520, 226)
    
    # ============ Camera Setup Methods ============
    
    def _find_all_ref_cameras(self):
        """Find all Cam_Ref_Art cameras in the scene."""
        cameras = []
        
        # Look for base name
        if cmds.objExists("Cam_Ref_Art"):
            shapes = cmds.listRelatives("Cam_Ref_Art", s=True, type="camera") or []
            if shapes:
                cameras.append("Cam_Ref_Art")
        
        # Look for numbered variants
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
        
        # Find all image planes on this camera
        self.available_image_planes = self._find_all_image_planes(self.cam_shape)
        
        # Set current image plane to first available
        if self.available_image_planes:
            self.image_plane = self.available_image_planes[0]
        else:
            self.image_plane = None
        
        return True
    
    def _build_camera_image_pairs(self):
        """Build list of (camera, image_plane) pairs for all ref cameras."""
        self.camera_image_pairs = []
        
        cameras = self._find_all_ref_cameras()
        
        for cam in cameras:
            shapes = cmds.listRelatives(cam, s=True, type="camera") or []
            if not shapes:
                continue
            
            cam_shape = shapes[0]
            image_planes = self._find_all_image_planes(cam_shape)
            
            if image_planes:
                # Add pair for each image plane
                for img_plane in image_planes:
                    self.camera_image_pairs.append((cam, img_plane))
            else:
                # Add camera with no image
                self.camera_image_pairs.append((cam, None))
    
    def _bind_existing(self) -> bool:
        """If a camera transform named 'Cam_Ref_Art' exists, bind to it."""
        base = "Cam_Ref_Art"
        if not cmds.objExists(base):
            return False
        
        candidates = [base] + [n for n in cmds.ls("Cam_Ref_Art_*", type="transform") or []]
        for x in candidates:
            if cmds.objExists(x):
                shapes = cmds.listRelatives(x, s=True, type="camera") or []
                if shapes:
                    self.cam_transform = x
                    self.cam_shape = shapes[0]
                    self.image_plane = self._find_image_plane(self.cam_shape)
                    return True
        return False
    
    def _ensure_from_current_view(self):
        """Duplicate camera from current active modelPanel and force perspective."""
        panel = cmds.getPanel(withFocus=True)
        if not panel or not cmds.getPanel(typeOf=panel) == "modelPanel":
            panels = cmds.getPanel(type="modelPanel") or []
            panel = panels[0] if panels else None
        if not panel:
            show_viewport_message("No active model panel found", 2000)
            raise RuntimeError("No active model panel found")
        
        current_cam = cmds.modelPanel(panel, q=True, camera=True)
        if not current_cam:
            raise RuntimeError("No camera found for the active panel")
        
        if cmds.objectType(current_cam, isAType="camera"):
            src_shape = current_cam
            src_xform = cmds.listRelatives(src_shape, p=True, f=False)[0]
        else:
            src_xform = current_cam
            shapes = cmds.listRelatives(src_xform, s=True, type="camera") or []
            if not shapes:
                raise RuntimeError("Active camera has no camera shape")
            src_shape = shapes[0]
        
        dup_xform = cmds.duplicate(src_xform, rr=True)[0]
        
        base = "Cam_Ref_Art"
        name = base
        i = 1
        while cmds.objExists(name):
            name = f"{base}_{i:02d}"
            i += 1
        dup_xform = cmds.rename(dup_xform, name)
        
        self.cam_transform = dup_xform
        self.cam_shape = cmds.listRelatives(dup_xform, s=True, type="camera")[0]
        
        if cmds.attributeQuery("orthographic", n=self.cam_shape, exists=True):
            try:
                cmds.setAttr(f"{self.cam_shape}.orthographic", 0)
            except:
                pass
        
        self._copy_camera_shape_attrs(src=src_shape, dst=self.cam_shape)
        cmds.modelPanel(panel, e=True, camera=self.cam_transform)
        
        # Initialize image planes list
        self.available_image_planes = []
        self.image_plane = None
        
        show_viewport_message(f"Created: {self.cam_transform}")
    
    def _copy_camera_shape_attrs(self, src, dst):
        """Copy key camera shape attributes from src to dst."""
        try:
            for a in ("focalLength", "lensSqueezeRatio", "horizontalFilmAperture",
                      "verticalFilmAperture", "filmFit", "nearClipPlane", "farClipPlane"):
                if cmds.attributeQuery(a, n=src, exists=True) and cmds.attributeQuery(a, n=dst, exists=True):
                    cmds.setAttr(f"{dst}.{a}", cmds.getAttr(f"{src}.{a}"))
        except:
            pass
    
    def _find_image_plane(self, cam_shape):
        """Find an imagePlane connected to the given camera shape."""
        try:
            conns = cmds.listConnections(cam_shape, s=True, d=False) or []
            for n in conns:
                if cmds.nodeType(n) == "imagePlane":
                    return n
        except:
            pass
        return None
    
    def _find_all_image_planes(self, cam_shape):
        """Find all imagePlanes connected to the given camera shape."""
        planes = []
        
        if not cam_shape or not cmds.objExists(cam_shape):
            return planes
        
        try:
            # Method 1: Check direct connections to imagePlane attribute
            if cmds.attributeQuery("imagePlane", node=cam_shape, exists=True):
                conns = cmds.listConnections(f"{cam_shape}.imagePlane", s=True, d=False) or []
                for n in conns:
                    if cmds.objExists(n) and cmds.nodeType(n) == "imagePlane":
                        if n not in planes:
                            planes.append(n)
            
            # Method 2: Check all connections from camera shape
            all_conns = cmds.listConnections(cam_shape, s=True, d=False, type="imagePlane") or []
            for n in all_conns:
                if cmds.objExists(n) and n not in planes:
                    planes.append(n)
            
            # Method 3: List all image planes and check their camera connection
            all_image_planes = cmds.ls(type="imagePlane") or []
            for img_plane in all_image_planes:
                try:
                    # Check if this image plane is connected to our camera
                    connected_cams = cmds.imagePlane(img_plane, q=True, camera=True) or []
                    if cam_shape in connected_cams:
                        if img_plane not in planes:
                            planes.append(img_plane)
                except:
                    pass
                    
        except Exception as e:
            print(f"Error finding image planes: {e}")
        
        return planes
    
    def _attach_image_plane(self):
        """Prompt for file and attach an imagePlane to the current camera."""
        file_path = cmds.fileDialog2(fileMode=1, caption="Select Reference Image", okCaption="Import")
        if not file_path:
            show_viewport_message("Cancelled - No image selected")
            return False
        file_path = file_path[0]
        
        img_shape, img_xform = cmds.imagePlane(camera=self.cam_shape, fileName=file_path)
        self.image_plane = img_shape
        
        try:
            if cmds.attributeQuery("type", n=img_shape, exists=True):
                cmds.setAttr(f"{img_shape}.type", 3)
            if cmds.attributeQuery("displayOnlyIfCurrent", n=img_shape, exists=True):
                cmds.setAttr(f"{img_shape}.displayOnlyIfCurrent", 1)
        except:
            pass
        
        self._set_image_plane_colorspace(img_shape, preferred=("Monitor sRGB", "sRGB"))
        
        # Refresh available image planes list
        self.available_image_planes = self._find_all_image_planes(self.cam_shape)
        
        show_viewport_message(f"Loaded: {os.path.basename(file_path)}")
        return True
    
    def _set_image_plane_colorspace(self, img_plane, preferred=("Monitor sRGB", "sRGB")):
        """Try to assign an sRGB monitor-friendly color space to the imagePlane."""
        def _try_set(name):
            try:
                cmds.setAttr(f"{img_plane}.colorSpace", name, type="string")
                return True
            except:
                return False
        
        for name in preferred:
            if _try_set(name):
                return
        
        try:
            spaces = cmds.colorManagementPrefs(q=True, inputColorSpaces=True) or []
        except:
            spaces = []
        
        candidates = []
        for s in spaces:
            if isinstance(s, (list, tuple)) and len(s) >= 1:
                s = s[0]
            if isinstance(s, str) and ("sRGB" in s or "SRGB" in s or "srgb" in s):
                candidates.append(s)
        
        for c in candidates:
            if _try_set(c):
                return
        _try_set("sRGB")
    
    # ============ UI Building ============
    
    def build_ui(self):
        """Create the main user interface."""
        self._update_styles()
        
        main_layout = QtWidgets.QVBoxLayout(self)
        main_layout.setContentsMargins(6, 6, 6, 6)
        main_layout.setSpacing(4)
        
        self._create_header(main_layout)
        self._create_main_content(main_layout)
        
        main_layout.addStretch()
    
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
                height: 4px;
                background: {self.colors['bg_secondary']};
                border-radius: 2px;
            }}
            
            QSlider::handle:horizontal {{
                background: {self.colors['accent']};
                border: 1px solid {self.colors['bg_primary']};
                width: 12px;
                height: 12px;
                margin: -4px 0;
                border-radius: 6px;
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
            
            QDoubleSpinBox {{
                background-color: {self.colors['bg_secondary']};
                border: 1px solid {self.colors['bg_secondary']};
                border-radius: 3px;
                padding: 2px;
            }}
            
            QFrame {{
                background-color: {self.colors['bg_secondary']};
                border-radius: 4px;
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
        refresh_btn.setToolTip("Refresh camera/image list")
        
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
        """Create the main content area with all controls."""
        # Combined Camera/Image selector
        cam_img_label = QtWidgets.QLabel("Camera / Image:")
        cam_img_label.setStyleSheet("font-weight: bold; font-size: 10px;")
        parent_layout.addWidget(cam_img_label)
        
        cam_img_row = QtWidgets.QHBoxLayout()
        cam_img_row.setSpacing(2)
        
        self.cam_img_selector = QtWidgets.QComboBox()
        self.cam_img_selector.setMinimumHeight(22)
        self.cam_img_selector.currentIndexChanged.connect(self._on_cam_img_selection_changed)
        
        new_cam_btn = QtWidgets.QPushButton("+")
        new_cam_btn.setFixedSize(22, 22)
        new_cam_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['accent']};
                color: white;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {self.colors['accent_hover']};
            }}
        """)
        new_cam_btn.clicked.connect(self._create_new_camera)
        new_cam_btn.setToolTip("Create new reference camera")
        
        load_btn = QtWidgets.QPushButton("Load")
        load_btn.setFixedSize(45, 22)
        load_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['success']};
                color: white;
            }}
            QPushButton:hover {{
                background-color: #3DBD73;
            }}
        """)
        load_btn.clicked.connect(self._load_new_image)
        load_btn.setToolTip("Load image for current camera")
        
        cam_img_row.addWidget(self.cam_img_selector)
        cam_img_row.addWidget(new_cam_btn)
        cam_img_row.addWidget(load_btn)
        parent_layout.addLayout(cam_img_row)
        
        # Separator
        sep_cam = QtWidgets.QFrame()
        sep_cam.setFrameShape(QtWidgets.QFrame.HLine)
        sep_cam.setStyleSheet(f"background-color: {self.colors['text_muted']};")
        sep_cam.setMaximumHeight(1)
        parent_layout.addWidget(sep_cam)
        
        # Toggles
        self.lock_cam_cb = QtWidgets.QCheckBox("Lock Cam")
        self.lock_cam_cb.stateChanged.connect(self._toggle_camera_lock)
        
        self.show_ref_cb = QtWidgets.QCheckBox("Show Ref")
        self.show_ref_cb.setChecked(True)
        self.show_ref_cb.stateChanged.connect(self._toggle_reference_visibility)
        
        toggle_row = QtWidgets.QHBoxLayout()
        toggle_row.addWidget(self.lock_cam_cb)
        toggle_row.addWidget(self.show_ref_cb)
        parent_layout.addLayout(toggle_row)
        
        # 2-Panel button
        panel_btn = QtWidgets.QPushButton("2-Panel: Cam | Persp")
        panel_btn.setMinimumHeight(24)
        panel_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['accent']};
                color: white;
            }}
            QPushButton:hover {{
                background-color: {self.colors['accent_hover']};
            }}
        """)
        panel_btn.clicked.connect(self._create_two_panel_layout)
        parent_layout.addWidget(panel_btn)
        
        # Separator
        sep = QtWidgets.QFrame()
        sep.setFrameShape(QtWidgets.QFrame.HLine)
        sep.setStyleSheet(f"background-color: {self.colors['text_muted']};")
        sep.setMaximumHeight(1)
        parent_layout.addWidget(sep)
        
        # Depth
        depth_label = QtWidgets.QLabel("Depth")
        depth_label.setStyleSheet("font-weight: bold;")
        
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
        
        parent_layout.addWidget(depth_label)
        parent_layout.addLayout(depth_row)
        
        # Nudge
        nudge_label = QtWidgets.QLabel("Nudge")
        nudge_label.setStyleSheet("font-weight: bold;")
        parent_layout.addWidget(nudge_label)
        
        step_row = QtWidgets.QHBoxLayout()
        step_row.setSpacing(2)
        step_lbl = QtWidgets.QLabel("Step:")
        step_lbl.setFixedWidth(30)
        
        self.offset_step = QtWidgets.QDoubleSpinBox()
        self.offset_step.setMinimumHeight(20)
        self.offset_step.setRange(0.001, 1.0)
        self.offset_step.setValue(0.05)
        self.offset_step.setDecimals(3)
        
        step_row.addWidget(step_lbl)
        step_row.addWidget(self.offset_step)
        parent_layout.addLayout(step_row)
        
        # Arrow grid
        arrow_grid = QtWidgets.QGridLayout()
        arrow_grid.setSpacing(2)
        
        up_btn = QtWidgets.QPushButton("▲")
        up_btn.setFixedHeight(24)
        up_btn.clicked.connect(lambda: self._nudge(0, 1))
        
        down_btn = QtWidgets.QPushButton("▼")
        down_btn.setFixedHeight(24)
        down_btn.clicked.connect(lambda: self._nudge(0, -1))
        
        left_btn = QtWidgets.QPushButton("◀")
        left_btn.setFixedHeight(24)
        left_btn.clicked.connect(lambda: self._nudge(-1, 0))
        
        right_btn = QtWidgets.QPushButton("▶")
        right_btn.setFixedHeight(24)
        right_btn.clicked.connect(lambda: self._nudge(1, 0))
        
        reset_btn = QtWidgets.QPushButton("Reset")
        reset_btn.setFixedHeight(24)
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
        
        parent_layout.addLayout(arrow_grid)
        
        # Separator
        sep2 = QtWidgets.QFrame()
        sep2.setFrameShape(QtWidgets.QFrame.HLine)
        sep2.setStyleSheet(f"background-color: {self.colors['text_muted']};")
        sep2.setMaximumHeight(1)
        parent_layout.addWidget(sep2)
        
        # Pan/Zoom
        self.panzoom_cb = QtWidgets.QCheckBox("2D Pan/Zoom")
        self.panzoom_cb.stateChanged.connect(self._toggle_panzoom)
        parent_layout.addWidget(self.panzoom_cb)
        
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
        
        zoom_btn = QtWidgets.QPushButton("2D Zoom")
        zoom_btn.setMinimumHeight(22)
        zoom_btn.clicked.connect(self._enter_2d_zoom_tool)
        
        pan_btn = QtWidgets.QPushButton("2D Pan")
        pan_btn.setMinimumHeight(22)
        pan_btn.clicked.connect(self._enter_2d_pan_tool)
        
        pz_grid.addWidget(reset_pz, 0, 0, 1, 2)
        pz_grid.addWidget(zoom_btn, 1, 0)
        pz_grid.addWidget(pan_btn, 1, 1)
        
        parent_layout.addLayout(pz_grid)
        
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
        parent_layout.addLayout(undo_row)
    
    # ============ UI Callbacks ============
    
    def _force_refresh(self):
        """Force refresh the camera and image plane lists."""
        try:
            # Re-scan for all cameras
            self.available_cameras = self._find_all_ref_cameras()
            
            # If we have a current camera, re-scan its image planes
            if self.cam_transform and cmds.objExists(self.cam_transform):
                shapes = cmds.listRelatives(self.cam_transform, s=True, type="camera") or []
                if shapes:
                    self.cam_shape = shapes[0]
                    self.available_image_planes = self._find_all_image_planes(self.cam_shape)
                    
                    print(f"DEBUG: Camera: {self.cam_transform}")
                    print(f"DEBUG: Shape: {self.cam_shape}")
                    print(f"DEBUG: Found {len(self.available_image_planes)} image planes: {self.available_image_planes}")
            
            # Refresh UI
            self._sync_ui_from_scene()
            show_viewport_message(f"Refreshed: {len(self.available_cameras)} cameras found")
        except Exception as e:
            show_viewport_message(f"Refresh error: {str(e)}")
    
    def _sync_ui_from_scene(self):
        """Sync UI values from the current image plane & camera."""
        # Build camera/image pairs
        self._build_camera_image_pairs()
        
        # Populate combined selector
        self.cam_img_selector.blockSignals(True)
        self.cam_img_selector.clear()
        
        if self.camera_image_pairs:
            for cam, img_plane in self.camera_image_pairs:
                # Get image filename if available
                img_name = "(no image)"
                if img_plane:
                    try:
                        file_path = cmds.getAttr(f"{img_plane}.imageName")
                        if file_path:
                            img_name = os.path.basename(file_path)
                        else:
                            img_name = img_plane
                    except:
                        img_name = img_plane
                
                # Format: "Cam_Ref_Art / image.jpg"
                display_name = f"{cam} / {img_name}"
                self.cam_img_selector.addItem(display_name, (cam, img_plane))
            
            # Select current camera/image pair
            if self.cam_transform:
                for i in range(self.cam_img_selector.count()):
                    cam, img = self.cam_img_selector.itemData(i)
                    if cam == self.cam_transform and img == self.image_plane:
                        self.cam_img_selector.setCurrentIndex(i)
                        break
        else:
            self.cam_img_selector.addItem("(no camera)", (None, None))
        
        self.cam_img_selector.blockSignals(False)
        
        # Enable/disable controls
        has_image = self.image_plane is not None and cmds.objExists(self.image_plane)
        self.show_ref_cb.setEnabled(has_image)
        self.depth_slider.setEnabled(has_image)
        self.offset_step.setEnabled(has_image)
        
        # Sync values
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
        
        if self.cam_shape and cmds.objExists(self.cam_shape):
            try:
                pz = cmds.getAttr(f"{self.cam_shape}.panZoomEnabled")
                self.panzoom_cb.setChecked(bool(pz))
            except:
                pass
        
        if self.cam_transform and cmds.objExists(self.cam_transform):
            try:
                locked = cmds.getAttr(f"{self.cam_transform}.tx", lock=True)
                self.lock_cam_cb.setChecked(locked)
            except:
                pass
    
    def _on_cam_img_selection_changed(self, index):
        """Handle camera/image pair selection change."""
        selected_data = self.cam_img_selector.itemData(index)
        
        if not selected_data:
            return
        
        cam, img_plane = selected_data
        
        if cam and (cam != self.cam_transform or img_plane != self.image_plane):
            # Bind to the selected camera
            if self._bind_to_camera(cam):
                # Set the specific image plane
                self.image_plane = img_plane
                
                # Update controls
                self._sync_controls_from_camera()
                
                show_viewport_message(f"Switched to: {self.cam_img_selector.currentText()}")
                
                # Look through this camera in active panel
                try:
                    panel = cmds.getPanel(withFocus=True)
                    if panel and cmds.getPanel(typeOf=panel) == "modelPanel":
                        cmds.modelPanel(panel, e=True, camera=self.cam_transform)
                except:
                    pass
    
    def _sync_controls_from_camera(self):
        """Sync control values from current camera and image plane."""
        # Enable/disable controls
        has_image = self.image_plane is not None and cmds.objExists(self.image_plane)
        self.show_ref_cb.setEnabled(has_image)
        self.depth_slider.setEnabled(has_image)
        self.offset_step.setEnabled(has_image)
    
    def _create_new_camera(self):
        """Create a new reference camera from current view."""
        try:
            self._ensure_from_current_view()
            
            # Refresh camera list
            self.available_cameras = self._find_all_ref_cameras()
            
            # Update UI
            self._sync_ui_from_scene()
            
            show_viewport_message(f"Created: {self.cam_transform}")
        except Exception as e:
            show_viewport_message(f"Error creating camera: {str(e)}")
    
    def _load_new_image(self):
        """Load a new reference image."""
        if self._attach_image_plane():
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
            
            # Show feedback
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
    
    def _toggle_panzoom(self):
        """Toggle 2D pan/zoom on camera."""
        if not (self.cam_shape and cmds.objExists(self.cam_shape)):
            return
        
        try:
            state = 1 if self.panzoom_cb.isChecked() else 0
            cmds.setAttr(f"{self.cam_shape}.panZoomEnabled", state)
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
    
    def _enter_2d_zoom_tool(self):
        """Enter 2D zoom tool (PanZoomTool with 2D Zoom mode)."""
        try:
            # Enable pan/zoom first
            if self.cam_shape and cmds.objExists(self.cam_shape):
                cmds.setAttr(f"{self.cam_shape}.panZoomEnabled", 1)
            
            # Activate pan/zoom tool
            mel.eval('PanZoomTool;')
            
            # Set mode to 2D Zoom (mode 1)
            try:
                mel.eval('toolPropertyWindow;')  # Open tool settings if needed
                mel.eval('panZoomCtx -e -mode "track" `currentCtx`;')
            except:
                pass
            
            show_viewport_message("2D Zoom - MMB drag to zoom")
        except Exception as e:
            show_viewport_message(f"2D Zoom error: {str(e)}")
    
    def _enter_2d_pan_tool(self):
        """Enter 2D pan tool (PanZoomTool with 2D Pan mode)."""
        try:
            # Enable pan/zoom first
            if self.cam_shape and cmds.objExists(self.cam_shape):
                cmds.setAttr(f"{self.cam_shape}.panZoomEnabled", 1)
            
            # Activate pan/zoom tool
            mel.eval('PanZoomTool;')
            
            # Set mode to 2D Pan (mode 0)
            try:
                mel.eval('panZoomCtx -e -mode "pan" `currentCtx`;')
            except:
                pass
            
            show_viewport_message("2D Pan - MMB drag to pan")
        except Exception as e:
            show_viewport_message(f"2D Pan error: {str(e)}")
    
    def _create_two_panel_layout(self):
        """Create a 2-panel layout with camera on left and perspective on right."""
        try:
            # Get the main pane layout
            main_pane = mel.eval('$temp = $gMainPane;')
            
            # Delete existing pane layout if it exists
            if cmds.paneLayout('viewPanes', exists=True):
                cmds.deleteUI('viewPanes')
            
            # Create new pane layout with 2 vertical sections
            pane = cmds.paneLayout(
                'viewPanes',
                configuration='vertical2',
                parent=main_pane
            )
            
            # Create left panel for camera
            cmds.setParent(pane)
            left_panel = cmds.modelPanel()
            cmds.modelPanel(left_panel, edit=True, camera=self.cam_transform)
            cmds.modelPanel(left_panel, edit=True, label=f"Camera: {self.cam_transform}")
            
            # Create right panel for perspective
            cmds.setParent(pane)
            right_panel = cmds.modelPanel()
            cmds.modelPanel(right_panel, edit=True, camera="persp")
            cmds.modelPanel(right_panel, edit=True, label="Perspective")
            
            show_viewport_message("2-Panel: Camera (left) | Perspective (right)")
            
        except Exception as e:
            # Fallback: try using existing panels
            try:
                panels = cmds.getPanel(type="modelPanel") or []
                if len(panels) >= 2:
                    cmds.modelPanel(panels[0], edit=True, camera=self.cam_transform)
                    cmds.modelPanel(panels[1], edit=True, camera="persp")
                    show_viewport_message(f"Panels updated: {self.cam_transform} | persp")
                else:
                    show_viewport_message(f"Layout error: {str(e)}")
            except:
                show_viewport_message(f"Could not create 2-panel layout: {str(e)}")
    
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
    
    def _show_help(self):
        """Show help dialog."""
        help_dialog = QtWidgets.QDialog(self)
        help_dialog.setWindowTitle("Cam Ref Art - Help")
        help_dialog.setFixedSize(380, 420)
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

<b>Quick Start:</b><br>
1. Select "Camera / Image" or create new (+)<br>
2. Click "Load" to import image for camera<br>
3. Use depth slider to position front/back<br>
4. Arrow buttons for X/Y offset nudging<br>
5. Click "2-Panel" for split view<br><br>

<b>Controls:</b><br>
• <b>Camera/Image:</b> Shows "Cam_Ref_Art / image.jpg"<br>
• <b>+:</b> Create new reference camera<br>
• <b>Load:</b> Add image to current camera<br>
• <b>Lock Cam:</b> Prevent camera movement<br>
• <b>Show Ref:</b> Toggle image visibility<br>
• <b>2-Panel:</b> Side-by-side view (Cam | Persp)<br>
• <b>2D Zoom:</b> MMB drag to zoom in/out<br>
• <b>2D Pan:</b> MMB drag to pan around<br>
• <b>Undo/Redo:</b> Maya's view change history<br><br>

<b>Tips:</b><br>
• Each camera can have multiple images<br>
• Switch between camera/image pairs<br>
• Same tool with different modes (Pan/Zoom)<br>
• Undo/Redo work for all view changes<br><br>

<i>Created by ameneu and Claude Sonnet 4.5<br>
November 2025 - Version n01_006</i>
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
        # Don't drag if clicking on interactive elements
        widget = self.childAt(event.pos())
        if isinstance(widget, (QtWidgets.QPushButton, QtWidgets.QSlider, 
                              QtWidgets.QCheckBox, QtWidgets.QComboBox,
                              QtWidgets.QDoubleSpinBox, QtWidgets.QAbstractSpinBox)):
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
    except RuntimeError as e:
        show_viewport_message(str(e), 3000)
    except Exception as e:
        show_viewport_message(f"Error: {e}", 3000)


# Auto-executable line
if __name__ == "__main__":
    show_ui()

# ── Callable entry point ──────────────────────────────────────────────────
show = show_ui  # alias — call: import ab_camRefArtCompact_v01; ab_camRefArtCompact_v01.show()
