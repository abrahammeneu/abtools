#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_dynamicExtrusion_v01.py  (was ab_DynamicExtrusion)
"""
Dynamic Extrusion
=================

Creates live shells/extrusions from single-sided meshes with non-destructive workflow.
Supports multiple meshes simultaneously with independent controls.

This tool creates offset duplicate meshes that maintain live connections to the 
originals, allowing for real-time adjustments to thickness, offset, and divisions.
Perfect for creating shells, solidifying surfaces, and adding thickness to meshes.

Usage:
    Run the script to open the UI, then select meshes and click "Shell Selected"
    to create shells. Adjust parameters in real-time, then bake when satisfied.

Requirements:
    * Maya 2017+ (for PySide2 support)
    * PySide2 (included with Maya)

Examples:
    .. code-block:: python
        
        import dynamic_extrusion
        dynamic_extrusion.show_ui()

Notes:
    Script created by ameneu and Claude Sonnet 4.5
    Date: 2025-10-10
    Version: v7.02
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
import maya.OpenMayaUI as omui


# ============================================================================
# GLOBAL VARIABLES
# ============================================================================
active_shells = {}  # Dictionary to store all active shells
current_shell_id = None  # Currently active shell ID
next_shell_letter = ord('A')  # ASCII code for next shell letter
ui_instance = None  # Store UI instance globally


# ============================================================================
# MAYA INTEGRATION
# ============================================================================
def maya_main_window():
    """
    Returns the Maya main window as a QtWidgets.QWidget.
    
    Returns:
        QtWidgets.QWidget: Maya main window widget
    """
    ptr = omui.MQtUtil.mainWindow()
    return wrapInstance(int(ptr), QtWidgets.QWidget)


# ============================================================================
# CORE FUNCTIONS
# ============================================================================
def cleanup_mesh(mesh_object):
    """
    Clean up mesh to ensure proper extrusion behavior.
    
    Unlocks normals, conforms them, and ensures the mesh is clean.
    This prevents issues where some faces don't follow correctly.
    """
    if not mesh_object or not cmds.objExists(mesh_object):
        return False
    
    try:
        # Unlock all normals
        cmds.polyNormalPerVertex(mesh_object, unFreezeNormal=True)
        
        # Conform normals (recalculate based on geometry)
        cmds.polyNormal(mesh_object, normalMode=2, userNormalMode=0, constructionHistory=False)
        
        # Unlock normals again after conform
        cmds.polyNormalPerVertex(mesh_object, unFreezeNormal=True)
        
        return True
    except Exception as e:
        cmds.warning(f"Could not clean mesh: {str(e)}")
        return False


def get_next_shell_id():
    """Get the next available shell ID letter."""
    global next_shell_letter
    shell_id = chr(next_shell_letter)
    next_shell_letter += 1
    return shell_id


def create_shell_from_selection():
    """Create a shell from the currently selected object."""
    global active_shells, current_shell_id, ui_instance
    
    selection = cmds.ls(selection=True)
    
    if not selection:
        cmds.inViewMessage(
            assistMessage="<span style='color:#E6994D;'>Please select a mesh to create a shell</span>",
            position="topCenter",
            fade=True,
            fadeStayTime=2000,
            fadeOutTime=500
        )
        return False
    
    selected_object = selection[0]
    
    # Verify it's a polygon object
    original_shapes = cmds.listRelatives(selected_object, shapes=True, fullPath=True)
    if not original_shapes or not cmds.objectType(original_shapes[0], isType="mesh"):
        cmds.warning("Selected object must be a polygon mesh.")
        return False
    
    # Get next shell ID
    shell_id = get_next_shell_id()
    
    # Clean up the original mesh
    cleanup_mesh(selected_object)
    
    # Create display layers with ID
    original_layer = f"shell_Original_{shell_id}"
    shell_layer = f"shell_Shell_{shell_id}"
    
    if not cmds.objExists(original_layer):
        cmds.createDisplayLayer(name=original_layer, empty=True)
    cmds.editDisplayLayerMembers(original_layer, selected_object, noRecurse=True)
    
    # Duplicate to create shell
    shell_object = cmds.duplicate(selected_object, n=f"{selected_object}_shell_{shell_id}")[0]
    
    # Get shape nodes
    original_shape = cmds.listRelatives(selected_object, shapes=True, fullPath=True)[0]
    shell_shape = cmds.listRelatives(shell_object, shapes=True, fullPath=True)[0]
    
    # Copy shaders
    copy_shaders(selected_object, shell_object)
    
    # Connect meshes
    cmds.connectAttr(f"{original_shape}.outMesh", f"{shell_shape}.inMesh", force=True)
    
    # Create control group
    control_group = cmds.group(empty=True, name=f"{selected_object}_shellControl_{shell_id}")
    cmds.addAttr(control_group, longName="thickness", attributeType="float", 
               defaultValue=-0.1, minValue=-5.0, maxValue=5.0, keyable=True)
    cmds.addAttr(control_group, longName="divisions", attributeType="short", 
               defaultValue=1, minValue=1, maxValue=10, keyable=True)
    cmds.addAttr(control_group, longName="offset", attributeType="float", 
               defaultValue=0.0, minValue=-5.0, maxValue=5.0, keyable=True)
    
    # Apply extrusion
    extrusion_node = cmds.polyExtrudeFacet(shell_object, ltz=-0.1, 
                                          constructionHistory=True, 
                                          keepFacesTogether=True)[0]
    cmds.polyNormal(shell_object, normalMode=0, userNormalMode=0, constructionHistory=True)
    cmds.polyNormalPerVertex(shell_object, unFreezeNormal=True)
    
    # Connect attributes
    cmds.connectAttr(f"{control_group}.thickness", 
                   f"{extrusion_node}.localTranslateZ", force=True)
    cmds.connectAttr(f"{control_group}.divisions", 
                   f"{extrusion_node}.divisions", force=True)
    cmds.connectAttr(f"{control_group}.offset", 
                   f"{extrusion_node}.offset", force=True)
    
    # Create shell layer
    if not cmds.objExists(shell_layer):
        cmds.createDisplayLayer(name=shell_layer, empty=True)
    cmds.editDisplayLayerMembers(shell_layer, shell_object, noRecurse=True)
    cmds.setAttr(f"{shell_layer}.displayType", 2)  # Reference mode
    
    # Store shell data
    active_shells[shell_id] = {
        'shell_id': shell_id,
        'original_object': selected_object,
        'shell_object': shell_object,
        'extrusion_node': extrusion_node,
        'control_group': control_group,
        'normal_state': 'reversed',
        'last_thickness': -0.1,
        'shell_smooth_state': False,
        'transparent_state': False,
        'thickness_range': (-1.0, 1.0)  # Start with compact range
    }
    
    # Set as current shell
    current_shell_id = shell_id
    
    # Select shell
    cmds.select(shell_object)
    
    # Update UI
    if ui_instance:
        ui_instance.update_ui_for_current_shell()
    
    return True


def copy_shaders(source, target):
    """Copy shaders from source to target object"""
    source_shapes = cmds.listRelatives(source, shapes=True, fullPath=True) or []
    target_shapes = cmds.listRelatives(target, shapes=True, fullPath=True) or []
    for i, source_shape in enumerate(source_shapes):
        if i >= len(target_shapes):
            break
        shading_engines = cmds.listConnections(source_shape, type="shadingEngine") or []
        for sg in shading_engines:
            cmds.sets(target_shapes[i], edit=True, forceElement=sg)


def flip_normals(shell_id):
    """Flip shell normals"""
    if shell_id not in active_shells:
        return
    
    shell_data = active_shells[shell_id]
    shell_object = shell_data['shell_object']
    
    if not shell_object or not cmds.objExists(shell_object):
        return
    
    if shell_data['normal_state'] == "normal":
        cmds.polyNormal(shell_object, normalMode=0, userNormalMode=0, constructionHistory=True)
        shell_data['normal_state'] = "reversed"
    else:
        cmds.polyNormal(shell_object, normalMode=0, userNormalMode=1, constructionHistory=True)
        shell_data['normal_state'] = "normal"
    
    cmds.select(shell_object)
    cmds.inViewMessage(assistMessage=f"Shell {shell_id} Normals: {shell_data['normal_state'].capitalize()}", 
                      position="topCenter", fade=True)


def toggle_xray_on_object(obj):
    """Toggle X-ray mode on the given object"""
    if not cmds.objExists(obj):
        return None
    shapes = cmds.listRelatives(obj, shapes=True, fullPath=True) or []
    for shape in shapes:
        if cmds.objectType(shape) in ["mesh", "nurbsSurface"]:
            current_xray = cmds.displaySurface(shape, q=True, xRay=True)[0]
            new_xray = not current_xray
            cmds.displaySurface(shape, xRay=new_xray)
            return new_xray
    return None


def bake_shell(shell_id, remove_original=False):
    """Bake a specific shell"""
    if shell_id not in active_shells:
        return False
    
    shell_data = active_shells[shell_id]
    shell_object = shell_data['shell_object']
    original_object = shell_data['original_object']
    control_group = shell_data['control_group']
    
    if not shell_object or not cmds.objExists(shell_object):
        cmds.warning(f"Shell {shell_id} object not found.")
        return False
    if not original_object or not cmds.objExists(original_object):
        cmds.warning(f"Original object for shell {shell_id} not found.")
        return False
    
    # Turn off x-ray if on
    if shell_data['transparent_state']:
        toggle_xray_on_object(original_object)
    
    # Disconnect mesh connection
    shell_shape = cmds.listRelatives(shell_object, shapes=True, fullPath=True)[0]
    original_shape = cmds.listRelatives(original_object, shapes=True, fullPath=True)[0]
    try:
        cmds.disconnectAttr(f"{original_shape}.outMesh", f"{shell_shape}.inMesh")
    except:
        pass
    
    # Delete control group
    if control_group and cmds.objExists(control_group):
        cmds.delete(control_group)
    
    # Fix normals
    last_thickness = shell_data['last_thickness']
    normal_state = shell_data['normal_state']
    
    if last_thickness < 0:
        if normal_state == "normal":
            cmds.polyNormal(shell_object, normalMode=0, userNormalMode=0)
        cmds.polyNormalPerVertex(shell_object, unFreezeNormal=True)
    else:
        if normal_state == "reversed":
            cmds.polyNormal(shell_object, normalMode=0, userNormalMode=1)
        cmds.polyNormalPerVertex(shell_object, unFreezeNormal=True)
    
    # Delete construction history
    cmds.delete(shell_object, constructionHistory=True)
    
    # Clean up display layers
    original_layer = f"shell_Original_{shell_id}"
    shell_layer = f"shell_Shell_{shell_id}"
    
    if cmds.objExists(shell_layer):
        cmds.delete(shell_layer)
    if cmds.objExists(original_layer):
        cmds.delete(original_layer)
    
    # Remove shell from any layers
    try:
        shell_transforms = cmds.ls(shell_object, type='transform')
        if shell_transforms:
            shell_transform = shell_transforms[0]
            all_layers = cmds.ls(type='displayLayer')
            for layer in all_layers:
                if layer != "defaultLayer":
                    try:
                        layer_members = cmds.editDisplayLayerMembers(layer, query=True, fullNames=True) or []
                        if shell_transform in layer_members or shell_object in layer_members:
                            cmds.editDisplayLayerMembers(layer, shell_transform, remove=True, noRecurse=True)
                    except:
                        pass
    except:
        pass
    
    # Handle original object
    if remove_original:
        cmds.delete(original_object)
    else:
        if not cmds.objExists("Original"):
            cmds.createDisplayLayer(name="Original", number=1, empty=True)
        cmds.editDisplayLayerMembers("Original", original_object, noRecurse=True)
        cmds.setAttr("Original.visibility", 0)
    
    # Select result
    if cmds.objExists(original_object) and not remove_original:
        cmds.select(original_object)
        cmds.select(shell_object, add=True)
    else:
        cmds.select(shell_object)
    
    # Remove from active shells
    del active_shells[shell_id]
    
    cmds.inViewMessage(assistMessage=f"Shell {shell_id} baked successfully!", 
                      position="topCenter", fade=True)
    return True


def revert_shell(shell_id):
    """Revert a specific shell"""
    if shell_id not in active_shells:
        return False
    
    shell_data = active_shells[shell_id]
    shell_object = shell_data['shell_object']
    original_object = shell_data['original_object']
    control_group = shell_data['control_group']
    
    if not shell_object or not cmds.objExists(shell_object):
        cmds.warning(f"Shell {shell_id} object not found.")
        return False
    
    # Turn off x-ray if on
    if shell_data['transparent_state']:
        toggle_xray_on_object(original_object)
    
    if cmds.objExists(shell_object):
        cmds.delete(shell_object)
    if control_group and cmds.objExists(control_group):
        cmds.delete(control_group)
    
    original_layer = f"shell_Original_{shell_id}"
    shell_layer = f"shell_Shell_{shell_id}"
    
    if cmds.objExists(shell_layer):
        cmds.delete(shell_layer)
    if cmds.objExists(original_layer):
        cmds.delete(original_layer)
    
    if original_object and cmds.objExists(original_object):
        cmds.select(original_object)
    
    # Remove from active shells
    del active_shells[shell_id]
    
    cmds.inViewMessage(assistMessage=f"Shell {shell_id} removed. Original object restored.", 
                      position="topCenter", fade=True)
    return True


def bake_all_shells(remove_originals=False):
    """Bake all active shells"""
    if not active_shells:
        cmds.inViewMessage(assistMessage="No active shells to bake", 
                          position="topCenter", fade=True)
        return
    
    shell_ids = list(active_shells.keys())
    for shell_id in shell_ids:
        bake_shell(shell_id, remove_originals)
    
    cmds.inViewMessage(assistMessage="All shells baked successfully!", 
                      position="topCenter", fade=True)


def revert_all_shells():
    """Revert all active shells"""
    if not active_shells:
        cmds.inViewMessage(assistMessage="No active shells to revert", 
                          position="topCenter", fade=True)
        return
    
    shell_ids = list(active_shells.keys())
    for shell_id in shell_ids:
        revert_shell(shell_id)
    
    cmds.inViewMessage(assistMessage="All shells reverted successfully!", 
                      position="topCenter", fade=True)


# ============================================================================
# COMPACT UI CLASS
# ============================================================================
class DynamicExtrusionUI(_AbClickAway, QtWidgets.QWidget):
    """
    Ultra compact frameless UI for Dynamic Extrusion tool with multi-mesh support.
    """
    
    def __init__(self, parent=None):
        """Initialize the compact tool."""
        super(DynamicExtrusionUI, self).__init__(parent or maya_main_window())
        
        # Window properties
        self.window_title = "Dynamic Extrusion"
        self.setWindowTitle(self.window_title)
        self.setWindowFlags(QtCore.Qt.FramelessWindowHint | QtCore.Qt.Window)
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        
        # Drag functionality
        self._drag_pos = None
        self.setFixedSize(240, 540)
        
        # Selection monitoring
        self.selection_job = None
        
        # ameneu color scheme
        self.colors = {
            'bg_primary': '#333340',
            'bg_secondary': '#40404D',
            'accent': '#4D99E6',
            'accent_hover': '#59A6F2',
            'success': '#33B366',
            'warning': '#E6994D',
            'danger': '#CC4D4D',
            'text': '#E6E6E6',
            'text_muted': '#999999'
        }
        
        self.build_ui()
        
        # Store globally
        global ui_instance
        ui_instance = self
    
    def build_ui(self):
        """Create the compact user interface."""
        self.setStyleSheet(f"""
            QWidget {{
                background-color: {self.colors['bg_primary']};
                border-radius: 8px;
                color: {self.colors['text']};
                font-family: 'Segoe UI', Arial, sans-serif;
                font-size: 14px;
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
                font-size: 13px;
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
                spacing: 4px;
                font-size: 13px;
            }}
            
            QCheckBox::indicator {{
                width: 12px;
                height: 12px;
                border-radius: 2px;
                border: 1px solid {self.colors['bg_secondary']};
                background-color: {self.colors['bg_primary']};
            }}
            
            QCheckBox::indicator:checked {{
                background-color: {self.colors['success']};
                border: 1px solid {self.colors['success']};
            }}
            
            QDoubleSpinBox, QSpinBox {{
                background-color: {self.colors['bg_secondary']};
                color: {self.colors['accent']};
                border: 1px solid {self.colors['bg_secondary']};
                border-radius: 3px;
                padding: 2px 4px;
                font-size: 13px;
            }}
            
            QDoubleSpinBox:hover, QSpinBox:hover {{
                border: 1px solid {self.colors['accent']};
            }}
            
            QDoubleSpinBox::up-button, QSpinBox::up-button,
            QDoubleSpinBox::down-button, QSpinBox::down-button {{
                width: 0px;
                border: none;
            }}
            
            QToolTip {{
                background-color: {self.colors['bg_primary']};
                color: {self.colors['text']};
                border: 1px solid {self.colors['accent']};
                border-radius: 4px;
                padding: 6px;
                font-size: 14px;
            }}
        """)
        
        # Main layout
        main_layout = QtWidgets.QVBoxLayout(self)
        main_layout.setContentsMargins(6, 6, 6, 6)
        main_layout.setSpacing(3)
        
        # Sections
        self._create_header(main_layout)
        self._create_shell_button(main_layout)
        self._create_controls(main_layout)
        self._create_toggle_buttons(main_layout)
        self._create_action_buttons(main_layout)
        self._create_all_buttons(main_layout)
    
    def _create_header(self, parent_layout):
        """Create compact header."""
        header_layout = QtWidgets.QHBoxLayout()
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(4)
        
        title_label = QtWidgets.QLabel(self.window_title)
        title_label.setStyleSheet(f"""
            font-size: 16px;
            font-weight: bold;
            color: {self.colors['text']};
        """)
        
        info_btn = QtWidgets.QPushButton("?")
        info_btn.setFixedSize(20, 20)
        info_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['accent']};
                color: white;
                border-radius: 10px;
                font-size: 14px;
                font-weight: bold;
                border: none;
                padding: 0px;
            }}
            QPushButton:hover {{
                background-color: {self.colors['accent_hover']};
            }}
        """)
        info_btn.clicked.connect(self._show_help)
        info_btn.setToolTip("Show Help")
        
        close_btn = QtWidgets.QPushButton("×")
        close_btn.setFixedSize(20, 20)
        close_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['danger']};
                color: white;
                border-radius: 10px;
                font-size: 18px;
                font-weight: bold;
                border: none;
                padding: 0px;
            }}
            QPushButton:hover {{
                background-color: #D95959;
            }}
        """)
        close_btn.clicked.connect(self.close)
        close_btn.setToolTip("Close")
        
        header_layout.addWidget(title_label)
        header_layout.addStretch()
        header_layout.addWidget(info_btn)
        header_layout.addWidget(close_btn)
        
        parent_layout.addLayout(header_layout)
    
    def _create_shell_button(self, parent_layout):
        """Create shell selected button and shell selector dropdown."""
        # Shell selector dropdown
        selector_layout = QtWidgets.QHBoxLayout()
        selector_layout.setSpacing(3)
        
        selector_label = QtWidgets.QLabel("Active:")
        selector_label.setFixedWidth(40)
        selector_label.setStyleSheet("font-size: 12px;")
        
        self.shell_selector = QtWidgets.QComboBox()
        self.shell_selector.setStyleSheet(f"""
            QComboBox {{
                background-color: {self.colors['bg_secondary']};
                border: 1px solid {self.colors['accent']};
                border-radius: 4px;
                padding: 4px 8px;
                font-size: 12px;
                color: {self.colors['text']};
            }}
            QComboBox:hover {{
                border: 1px solid {self.colors['accent_hover']};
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
        """)
        self.shell_selector.currentIndexChanged.connect(self._on_shell_selector_changed)
        
        selector_layout.addWidget(selector_label)
        selector_layout.addWidget(self.shell_selector)
        
        # Shell Selected button
        shell_btn = QtWidgets.QPushButton("Shell Selected")
        shell_btn.setFixedHeight(32)
        shell_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['accent']};
                color: white;
                font-size: 14px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {self.colors['accent_hover']};
            }}
        """)
        shell_btn.clicked.connect(self._shell_selected)
        
        parent_layout.addLayout(selector_layout)
        parent_layout.addWidget(shell_btn)
        
        # Separator
        sep = QtWidgets.QFrame()
        sep.setFrameShape(QtWidgets.QFrame.HLine)
        sep.setStyleSheet(f"background-color: {self.colors['bg_secondary']};")
        sep.setFixedHeight(2)
        parent_layout.addWidget(sep)
        
        # Initial update
        self._update_shell_selector()
    
    def _create_controls(self, parent_layout):
        """Create control sliders."""
        # Thickness
        thick_layout = QtWidgets.QHBoxLayout()
        thick_layout.setSpacing(3)
        
        thick_label = QtWidgets.QLabel("Thick:")
        thick_label.setFixedWidth(40)
        thick_label.setStyleSheet("font-size: 13px;")
        
        self.thick_slider = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self.thick_slider.setMinimum(-100)
        self.thick_slider.setMaximum(100)
        self.thick_slider.setValue(-10)
        self.thick_slider.setFixedHeight(16)
        
        self.thick_spinbox = QtWidgets.QDoubleSpinBox()
        self.thick_spinbox.setMinimum(-100.0)
        self.thick_spinbox.setMaximum(100.0)
        self.thick_spinbox.setValue(-0.1)
        self.thick_spinbox.setSingleStep(0.1)
        self.thick_spinbox.setDecimals(2)
        self.thick_spinbox.setFixedWidth(60)
        
        self.thick_slider.valueChanged.connect(self._update_thickness_from_slider)
        self.thick_spinbox.valueChanged.connect(self._update_thickness_from_spinbox)
        
        thick_layout.addWidget(thick_label)
        thick_layout.addWidget(self.thick_slider)
        thick_layout.addWidget(self.thick_spinbox)
        
        # Offset
        offset_layout = QtWidgets.QHBoxLayout()
        offset_layout.setSpacing(3)
        
        offset_label = QtWidgets.QLabel("Offset:")
        offset_label.setFixedWidth(40)
        offset_label.setStyleSheet("font-size: 13px;")
        
        self.offset_slider = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self.offset_slider.setMinimum(-500)
        self.offset_slider.setMaximum(500)
        self.offset_slider.setValue(0)
        self.offset_slider.setFixedHeight(16)
        
        self.offset_spinbox = QtWidgets.QDoubleSpinBox()
        self.offset_spinbox.setMinimum(-100.0)
        self.offset_spinbox.setMaximum(100.0)
        self.offset_spinbox.setValue(0.0)
        self.offset_spinbox.setSingleStep(0.1)
        self.offset_spinbox.setDecimals(2)
        self.offset_spinbox.setFixedWidth(60)
        
        self.offset_slider.valueChanged.connect(self._update_offset_from_slider)
        self.offset_spinbox.valueChanged.connect(self._update_offset_from_spinbox)
        
        offset_layout.addWidget(offset_label)
        offset_layout.addWidget(self.offset_slider)
        offset_layout.addWidget(self.offset_spinbox)
        
        # Divisions
        div_layout = QtWidgets.QHBoxLayout()
        div_layout.setSpacing(3)
        
        div_label = QtWidgets.QLabel("Divs:")
        div_label.setFixedWidth(40)
        div_label.setStyleSheet("font-size: 13px;")
        
        self.div_slider = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self.div_slider.setMinimum(1)
        self.div_slider.setMaximum(10)
        self.div_slider.setValue(1)
        self.div_slider.setFixedHeight(16)
        
        self.div_spinbox = QtWidgets.QSpinBox()
        self.div_spinbox.setMinimum(1)
        self.div_spinbox.setMaximum(20)
        self.div_spinbox.setValue(1)
        self.div_spinbox.setSingleStep(1)
        self.div_spinbox.setFixedWidth(60)
        
        self.div_slider.valueChanged.connect(self._update_divisions_from_slider)
        self.div_spinbox.valueChanged.connect(self._update_divisions_from_spinbox)
        
        div_layout.addWidget(div_label)
        div_layout.addWidget(self.div_slider)
        div_layout.addWidget(self.div_spinbox)
        
        # Keep faces together
        self.keep_faces_cb = QtWidgets.QCheckBox("Keep Faces Together")
        self.keep_faces_cb.setChecked(True)
        self.keep_faces_cb.stateChanged.connect(self._update_keep_faces)
        
        parent_layout.addLayout(thick_layout)
        parent_layout.addLayout(offset_layout)
        parent_layout.addLayout(div_layout)
        parent_layout.addWidget(self.keep_faces_cb)
        
        # Separator
        sep = QtWidgets.QFrame()
        sep.setFrameShape(QtWidgets.QFrame.HLine)
        sep.setStyleSheet(f"background-color: {self.colors['bg_secondary']};")
        sep.setFixedHeight(2)
        parent_layout.addWidget(sep)
    
    def _create_toggle_buttons(self, parent_layout):
        """Create toggle buttons."""
        # Shell controls
        shell_label = QtWidgets.QLabel("Shell:")
        shell_label.setStyleSheet("font-weight: bold; font-size: 13px;")
        parent_layout.addWidget(shell_label)
        
        shell_row = QtWidgets.QHBoxLayout()
        shell_row.setSpacing(3)
        
        self.sel_shell_btn = QtWidgets.QPushButton("Select")
        self.sel_shell_btn.setFixedHeight(28)
        self.sel_shell_btn.setToolTip("Select Shell")
        self.sel_shell_btn.clicked.connect(self._select_shell)
        
        self.show_shell_btn = QtWidgets.QPushButton("Show")
        self.show_shell_btn.setFixedHeight(28)
        self.show_shell_btn.setToolTip("Toggle Shell Visibility")
        self.show_shell_btn.clicked.connect(self._toggle_shell_vis)
        
        self.smooth_shell_btn = QtWidgets.QPushButton("Smooth")
        self.smooth_shell_btn.setFixedHeight(28)
        self.smooth_shell_btn.setToolTip("Toggle Shell Smooth")
        self.smooth_shell_btn.clicked.connect(self._toggle_shell_smooth)
        
        shell_row.addWidget(self.sel_shell_btn)
        shell_row.addWidget(self.show_shell_btn)
        shell_row.addWidget(self.smooth_shell_btn)
        
        parent_layout.addLayout(shell_row)
        
        # Original controls
        orig_label = QtWidgets.QLabel("Original:")
        orig_label.setStyleSheet("font-weight: bold; font-size: 13px;")
        parent_layout.addWidget(orig_label)
        
        orig_row = QtWidgets.QHBoxLayout()
        orig_row.setSpacing(3)
        
        self.sel_orig_btn = QtWidgets.QPushButton("Select")
        self.sel_orig_btn.setFixedHeight(28)
        self.sel_orig_btn.setToolTip("Select Original")
        self.sel_orig_btn.clicked.connect(self._select_original)
        
        self.show_orig_btn = QtWidgets.QPushButton("Show")
        self.show_orig_btn.setFixedHeight(28)
        self.show_orig_btn.setToolTip("Toggle Original Visibility")
        self.show_orig_btn.clicked.connect(self._toggle_original_vis)
        
        self.xray_orig_btn = QtWidgets.QPushButton("X-ray")
        self.xray_orig_btn.setFixedHeight(28)
        self.xray_orig_btn.setToolTip("Toggle X-ray")
        self.xray_orig_btn.clicked.connect(self._toggle_original_xray)
        
        orig_row.addWidget(self.sel_orig_btn)
        orig_row.addWidget(self.show_orig_btn)
        orig_row.addWidget(self.xray_orig_btn)
        
        parent_layout.addLayout(orig_row)
        
        # Start selection monitoring
        self._start_selection_monitoring()
        
        # Separator
        sep = QtWidgets.QFrame()
        sep.setFrameShape(QtWidgets.QFrame.HLine)
        sep.setStyleSheet(f"background-color: {self.colors['bg_secondary']};")
        sep.setFixedHeight(2)
        parent_layout.addWidget(sep)
    
    def _create_action_buttons(self, parent_layout):
        """Create action buttons."""
        # Bake button
        bake_btn = QtWidgets.QPushButton("Bake Shell")
        bake_btn.setFixedHeight(32)
        bake_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['success']};
                color: white;
                font-size: 14px;
            }}
            QPushButton:hover {{
                background-color: #3DBD73;
            }}
        """)
        bake_btn.clicked.connect(self._bake_shell)
        
        # Remove original checkbox
        self.remove_orig_cb = QtWidgets.QCheckBox("Remove original")
        self.remove_orig_cb.setChecked(False)
        
        # Revert button
        revert_btn = QtWidgets.QPushButton("Revert Shell")
        revert_btn.setFixedHeight(32)
        revert_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['warning']};
                color: white;
                font-size: 14px;
            }}
            QPushButton:hover {{
                background-color: #F2A659;
            }}
        """)
        revert_btn.clicked.connect(self._revert_shell)
        
        parent_layout.addWidget(bake_btn)
        parent_layout.addWidget(self.remove_orig_cb)
        parent_layout.addWidget(revert_btn)
    
    def _create_all_buttons(self, parent_layout):
        """Create ALL section buttons."""
        # Separator
        sep = QtWidgets.QFrame()
        sep.setFrameShape(QtWidgets.QFrame.HLine)
        sep.setStyleSheet(f"background-color: {self.colors['accent']};")
        sep.setFixedHeight(3)
        parent_layout.addWidget(sep)
        
        # ALL label
        all_label = QtWidgets.QLabel("ALL:")
        all_label.setStyleSheet("font-weight: bold; font-size: 13px;")
        parent_layout.addWidget(all_label)
        
        # Bake All button
        bake_all_btn = QtWidgets.QPushButton("Bake All Shells")
        bake_all_btn.setFixedHeight(28)
        bake_all_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['success']};
                color: white;
                font-size: 13px;
            }}
            QPushButton:hover {{
                background-color: #3DBD73;
            }}
        """)
        bake_all_btn.clicked.connect(self._bake_all_shells)
        
        # Revert All button
        revert_all_btn = QtWidgets.QPushButton("Revert All Shells")
        revert_all_btn.setFixedHeight(28)
        revert_all_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['danger']};
                color: white;
                font-size: 13px;
            }}
            QPushButton:hover {{
                background-color: #D95959;
            }}
        """)
        revert_all_btn.clicked.connect(self._revert_all_shells)
        
        parent_layout.addWidget(bake_all_btn)
        parent_layout.addWidget(revert_all_btn)
        parent_layout.addStretch()
    
    def _shell_selected(self):
        """Create shell from selected object."""
        if create_shell_from_selection():
            self._update_shell_selector()
            self.update_ui_for_current_shell()
    
    def _update_shell_selector(self):
        """Update the shell selector dropdown with active shells."""
        global active_shells, current_shell_id
        
        # Block signals to prevent triggering change event
        self.shell_selector.blockSignals(True)
        
        # Clear and repopulate
        self.shell_selector.clear()
        
        if not active_shells:
            self.shell_selector.addItem("No active shells")
            self.shell_selector.setEnabled(False)
        else:
            self.shell_selector.setEnabled(True)
            
            # Sort shells by ID (A, B, C, etc.)
            sorted_ids = sorted(active_shells.keys())
            
            for shell_id in sorted_ids:
                shell_data = active_shells[shell_id]
                display_text = f"Shell {shell_id}: {shell_data['original_object']}"
                self.shell_selector.addItem(display_text, shell_id)
            
            # Set current shell as selected
            if current_shell_id and current_shell_id in active_shells:
                index = sorted_ids.index(current_shell_id)
                self.shell_selector.setCurrentIndex(index)
        
        self.shell_selector.blockSignals(False)
    
    def _on_shell_selector_changed(self, index):
        """Handle shell selector change."""
        global current_shell_id
        
        if index < 0:
            return
        
        shell_id = self.shell_selector.itemData(index)
        if shell_id and shell_id in active_shells:
            current_shell_id = shell_id
            self.update_ui_for_current_shell()
    
    def update_ui_for_current_shell(self):
        """Update UI to show current shell parameters."""
        global current_shell_id, active_shells
        
        if current_shell_id and current_shell_id in active_shells:
            shell_data = active_shells[current_shell_id]
            
            # Update thickness
            thickness = shell_data['last_thickness']
            self.thick_spinbox.blockSignals(True)
            self.thick_slider.blockSignals(True)
            self.thick_spinbox.setValue(thickness)
            
            # Update slider range based on thickness range
            t_min, t_max = shell_data['thickness_range']
            self.thick_slider.setMinimum(int(t_min * 100))
            self.thick_slider.setMaximum(int(t_max * 100))
            self.thick_slider.setValue(int(thickness * 100))
            
            self.thick_slider.blockSignals(False)
            self.thick_spinbox.blockSignals(False)
            
            # Update visibility buttons
            shell_layer = f"shell_Shell_{current_shell_id}"
            orig_layer = f"shell_Original_{current_shell_id}"
            
            if cmds.objExists(shell_layer):
                shell_vis = cmds.getAttr(f"{shell_layer}.visibility")
                self._update_button_state(self.show_shell_btn, shell_vis)
            
            if cmds.objExists(orig_layer):
                orig_vis = cmds.getAttr(f"{orig_layer}.visibility")
                self._update_button_state(self.show_orig_btn, orig_vis)
            
            # Update smooth button
            self._update_button_state(self.smooth_shell_btn, shell_data['shell_smooth_state'])
            
            # Update xray button
            self._update_button_state(self.xray_orig_btn, shell_data['transparent_state'])
    
    def _update_thickness_range(self, new_value):
        """Update thickness slider range dynamically - expands or contracts."""
        global current_shell_id, active_shells
        
        if not current_shell_id or current_shell_id not in active_shells:
            return
        
        shell_data = active_shells[current_shell_id]
        t_min, t_max = shell_data['thickness_range']
        
        import math
        
        # Calculate appropriate range based on value
        abs_value = abs(new_value)
        
        # Determine new max (round up to next integer)
        if abs_value <= 1.0:
            new_max = 1.0
        elif abs_value <= 3.0:
            new_max = 3.0
        elif abs_value <= 5.0:
            new_max = 5.0
        else:
            # For larger values, round up to next integer
            new_max = math.ceil(abs_value)
        
        new_min = -new_max
        
        # Only update if range actually changed
        if new_min != t_min or new_max != t_max:
            # Update stored range
            shell_data['thickness_range'] = (new_min, new_max)
            
            # Update slider
            self.thick_slider.blockSignals(True)
            self.thick_slider.setMinimum(int(new_min * 100))
            self.thick_slider.setMaximum(int(new_max * 100))
            self.thick_slider.setValue(int(new_value * 100))
            self.thick_slider.blockSignals(False)
    
    def _update_thickness_from_slider(self, value):
        """Update thickness from slider."""
        global current_shell_id, active_shells
        
        if not current_shell_id or current_shell_id not in active_shells:
            return
        
        shell_data = active_shells[current_shell_id]
        thickness = value / 100.0
        
        self.thick_spinbox.blockSignals(True)
        self.thick_spinbox.setValue(thickness)
        self.thick_spinbox.blockSignals(False)
        
        control_group = shell_data['control_group']
        if control_group and cmds.objExists(control_group):
            last_thickness = shell_data['last_thickness']
            
            # Check zone crossing
            last_was_negative = last_thickness < 0
            now_is_negative = thickness < 0
            
            if last_was_negative != now_is_negative:
                flip_normals(current_shell_id)
            
            cmds.setAttr(f"{control_group}.thickness", thickness)
            shell_data['last_thickness'] = thickness
    
    def _update_thickness_from_spinbox(self, value):
        """Update thickness from spinbox."""
        global current_shell_id, active_shells
        
        if not current_shell_id or current_shell_id not in active_shells:
            return
        
        shell_data = active_shells[current_shell_id]
        
        # Update range if needed
        self._update_thickness_range(value)
        
        self.thick_slider.blockSignals(True)
        self.thick_slider.setValue(int(value * 100))
        self.thick_slider.blockSignals(False)
        
        control_group = shell_data['control_group']
        if control_group and cmds.objExists(control_group):
            last_thickness = shell_data['last_thickness']
            
            # Check zone crossing
            last_was_negative = last_thickness < 0
            now_is_negative = value < 0
            
            if last_was_negative != now_is_negative:
                flip_normals(current_shell_id)
            
            cmds.setAttr(f"{control_group}.thickness", value)
            shell_data['last_thickness'] = value
    
    def _update_offset_from_slider(self, value):
        """Update offset from slider."""
        global current_shell_id, active_shells
        
        if not current_shell_id or current_shell_id not in active_shells:
            return
        
        shell_data = active_shells[current_shell_id]
        offset = value / 100.0
        
        self.offset_spinbox.blockSignals(True)
        self.offset_spinbox.setValue(offset)
        self.offset_spinbox.blockSignals(False)
        
        control_group = shell_data['control_group']
        if control_group and cmds.objExists(control_group):
            cmds.setAttr(f"{control_group}.offset", offset)
    
    def _update_offset_from_spinbox(self, value):
        """Update offset from spinbox."""
        global current_shell_id, active_shells
        
        if not current_shell_id or current_shell_id not in active_shells:
            return
        
        shell_data = active_shells[current_shell_id]
        
        self.offset_slider.blockSignals(True)
        self.offset_slider.setValue(int(value * 100))
        self.offset_slider.blockSignals(False)
        
        control_group = shell_data['control_group']
        if control_group and cmds.objExists(control_group):
            cmds.setAttr(f"{control_group}.offset", value)
    
    def _update_divisions_from_slider(self, value):
        """Update divisions from slider."""
        global current_shell_id, active_shells
        
        if not current_shell_id or current_shell_id not in active_shells:
            return
        
        shell_data = active_shells[current_shell_id]
        
        self.div_spinbox.blockSignals(True)
        self.div_spinbox.setValue(value)
        self.div_spinbox.blockSignals(False)
        
        control_group = shell_data['control_group']
        if control_group and cmds.objExists(control_group):
            cmds.setAttr(f"{control_group}.divisions", value)
    
    def _update_divisions_from_spinbox(self, value):
        """Update divisions from spinbox."""
        global current_shell_id, active_shells
        
        if not current_shell_id or current_shell_id not in active_shells:
            return
        
        shell_data = active_shells[current_shell_id]
        
        self.div_slider.blockSignals(True)
        self.div_slider.setValue(value)
        self.div_slider.blockSignals(False)
        
        control_group = shell_data['control_group']
        if control_group and cmds.objExists(control_group):
            cmds.setAttr(f"{control_group}.divisions", value)
    
    def _update_keep_faces(self):
        """Update keep faces together."""
        global current_shell_id, active_shells
        
        if not current_shell_id or current_shell_id not in active_shells:
            return
        
        shell_data = active_shells[current_shell_id]
        keep_faces = self.keep_faces_cb.isChecked()
        extrusion_node = shell_data['extrusion_node']
        
        if extrusion_node and cmds.objExists(extrusion_node):
            cmds.setAttr(f"{extrusion_node}.keepFacesTogether", keep_faces)
    
    def _toggle_original_vis(self):
        """Toggle original visibility."""
        global current_shell_id
        
        if not current_shell_id:
            return
        
        orig_layer = f"shell_Original_{current_shell_id}"
        if cmds.objExists(orig_layer):
            current = cmds.getAttr(f"{orig_layer}.visibility")
            new_state = not current
            cmds.setAttr(f"{orig_layer}.visibility", new_state)
            self._update_button_state(self.show_orig_btn, new_state)
    
    def _toggle_shell_vis(self):
        """Toggle shell visibility."""
        global current_shell_id
        
        if not current_shell_id:
            return
        
        shell_layer = f"shell_Shell_{current_shell_id}"
        if cmds.objExists(shell_layer):
            current = cmds.getAttr(f"{shell_layer}.visibility")
            new_state = not current
            cmds.setAttr(f"{shell_layer}.visibility", new_state)
            self._update_button_state(self.show_shell_btn, new_state)
    
    def _select_original(self):
        """Select original object."""
        global current_shell_id, active_shells
        
        if current_shell_id and current_shell_id in active_shells:
            original = active_shells[current_shell_id]['original_object']
            if cmds.objExists(original):
                cmds.select(original)
    
    def _select_shell(self):
        """Select shell object."""
        global current_shell_id, active_shells
        
        if current_shell_id and current_shell_id in active_shells:
            shell = active_shells[current_shell_id]['shell_object']
            if cmds.objExists(shell):
                cmds.select(shell)
    
    def _toggle_original_xray(self):
        """Toggle original X-ray."""
        global current_shell_id, active_shells
        
        if not current_shell_id or current_shell_id not in active_shells:
            return
        
        shell_data = active_shells[current_shell_id]
        original = shell_data['original_object']
        
        if cmds.objExists(original):
            new_state = toggle_xray_on_object(original)
            if new_state is not None:
                shell_data['transparent_state'] = new_state
                self._update_button_state(self.xray_orig_btn, new_state)
    
    def _toggle_shell_smooth(self):
        """Toggle shell smooth."""
        global current_shell_id, active_shells
        
        if not current_shell_id or current_shell_id not in active_shells:
            return
        
        shell_data = active_shells[current_shell_id]
        shell = shell_data['shell_object']
        
        if cmds.objExists(shell):
            shell_data['shell_smooth_state'] = not shell_data['shell_smooth_state']
            cmds.displaySmoothness(shell, polygonObject=3 if shell_data['shell_smooth_state'] else 0)
            self._update_button_state(self.smooth_shell_btn, shell_data['shell_smooth_state'])
    
    def _bake_shell(self):
        """Bake current shell."""
        global current_shell_id
        
        if not current_shell_id:
            cmds.inViewMessage(assistMessage="No active shell to bake", 
                              position="topCenter", fade=True)
            return
        
        remove_orig = self.remove_orig_cb.isChecked()
        
        if bake_shell(current_shell_id, remove_orig):
            # Update dropdown and switch to next shell if any
            self._update_shell_selector()
            
            if active_shells:
                current_shell_id = list(active_shells.keys())[0]
                self.update_ui_for_current_shell()
            else:
                current_shell_id = None
    
    def _revert_shell(self):
        """Revert current shell."""
        global current_shell_id
        
        if not current_shell_id:
            cmds.inViewMessage(assistMessage="No active shell to revert", 
                              position="topCenter", fade=True)
            return
        
        if revert_shell(current_shell_id):
            # Update dropdown and switch to next shell if any
            self._update_shell_selector()
            
            if active_shells:
                current_shell_id = list(active_shells.keys())[0]
                self.update_ui_for_current_shell()
            else:
                current_shell_id = None
    
    def _bake_all_shells(self):
        """Bake all shells."""
        remove_orig = self.remove_orig_cb.isChecked()
        bake_all_shells(remove_orig)
        
        global current_shell_id
        current_shell_id = None
        self._update_shell_selector()
    
    def _revert_all_shells(self):
        """Revert all shells."""
        revert_all_shells()
        
        global current_shell_id
        current_shell_id = None
        self._update_shell_selector()
    
    def _show_help(self):
        """Show help popup."""
        self.help_popup = CompactHelpPopup(self.colors, parent=self)
        self.help_popup.show()
        
        main_rect = self.geometry()
        popup_rect = self.help_popup.geometry()
        
        x = main_rect.right() + 10
        if x + popup_rect.width() > QtWidgets.QApplication.desktop().width():
            x = main_rect.left() - popup_rect.width() - 10
        
        y = main_rect.top()
        self.help_popup.move(x, y)
    
    def _update_button_state(self, button, state):
        """Update toggle button color."""
        color = self.colors['success'] if state else self.colors['bg_secondary']
        button.setStyleSheet(f"""
            QPushButton {{
                background-color: {color};
                color: white;
            }}
        """)
    
    def _update_selection_button_state(self, button, selected):
        """Update selection button color based on selection."""
        if selected:
            button.setStyleSheet(f"""
                QPushButton {{
                    background-color: {self.colors['success']};
                    color: white;
                    font-weight: bold;
                }}
            """)
        else:
            button.setStyleSheet(f"""
                QPushButton {{
                    background-color: {self.colors['bg_secondary']};
                    color: {self.colors['text']};
                    border-radius: 4px;
                    padding: 6px 8px;
                    font-weight: bold;
                    border: 1px solid {self.colors['bg_secondary']};
                    font-size: 13px;
                }}
            """)
    
    def _start_selection_monitoring(self):
        """Start monitoring Maya selection changes."""
        if self.selection_job is not None:
            try:
                cmds.scriptJob(kill=self.selection_job, force=True)
            except:
                pass
        
        self.selection_job = cmds.scriptJob(event=["SelectionChanged", self._on_selection_changed])
        self._on_selection_changed()
    
    def _on_selection_changed(self):
        """Handle selection changes in Maya."""
        global current_shell_id, active_shells
        
        if not current_shell_id or current_shell_id not in active_shells:
            return
        
        shell_data = active_shells[current_shell_id]
        selection = cmds.ls(selection=True)
        
        orig_selected = shell_data['original_object'] in selection
        shell_selected = shell_data['shell_object'] in selection
        
        self._update_selection_button_state(self.sel_orig_btn, orig_selected)
        self._update_selection_button_state(self.sel_shell_btn, shell_selected)
    
    def closeEvent(self, event):
        """Handle window close event."""
        if self.selection_job is not None:
            try:
                cmds.scriptJob(kill=self.selection_job, force=True)
            except:
                pass
            self.selection_job = None
        
        global ui_instance
        ui_instance = None
        
        super(DynamicExtrusionUI, self).closeEvent(event)
    
    def mousePressEvent(self, event):
        """Handle mouse press for dragging."""
        widget = self.childAt(event.pos())
        if isinstance(widget, (QtWidgets.QPushButton, QtWidgets.QSlider, 
                              QtWidgets.QCheckBox)):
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


class CompactHelpPopup(QtWidgets.QWidget):
    """Compact help popup window."""
    
    def __init__(self, colors, parent=None):
        """Initialize help popup."""
        super(CompactHelpPopup, self).__init__(parent)
        
        self.colors = colors
        self.setWindowFlags(QtCore.Qt.FramelessWindowHint | QtCore.Qt.Tool)
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        self.setFixedSize(320, 380)
        
        self._drag_pos = None
        self.build_ui()
    
    def build_ui(self):
        """Build help popup UI."""
        self.setStyleSheet(f"""
            QWidget {{
                background-color: {self.colors['bg_primary']};
                border-radius: 8px;
                border: 2px solid {self.colors['accent']};
                color: {self.colors['text']};
                font-family: 'Segoe UI', Arial, sans-serif;
                font-size: 14px;
            }}
            
            QPushButton {{
                background-color: {self.colors['accent']};
                color: white;
                border-radius: 4px;
                padding: 8px 14px;
                font-weight: bold;
                border: none;
                font-size: 13px;
            }}
            
            QPushButton:hover {{
                background-color: {self.colors['accent_hover']};
            }}
        """)
        
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)
        
        # Title
        title = QtWidgets.QLabel("Dynamic Extrusion Help")
        title.setStyleSheet("font-size: 17px; font-weight: bold;")
        title.setAlignment(QtCore.Qt.AlignCenter)
        
        # What it does
        what_title = QtWidgets.QLabel("What it does:")
        what_title.setStyleSheet("font-weight: bold; font-size: 14px;")
        
        what_text = QtWidgets.QLabel(
            "Creates live shells from meshes with dynamic connections. "
            "Supports multiple meshes simultaneously."
        )
        what_text.setWordWrap(True)
        what_text.setStyleSheet(f"color: {self.colors['text_muted']}; font-size: 12px;")
        
        # How it works
        how_title = QtWidgets.QLabel("How to use:")
        how_title.setStyleSheet("font-weight: bold; font-size: 14px;")
        
        how_text = QtWidgets.QLabel(
            "1. Select mesh\n"
            "2. Click 'Shell Selected'\n"
            "3. Adjust thickness/offset/divs\n"
            "4. Normals auto-flip at zero\n"
            "5. Create more shells\n"
            "6. Use dropdown to switch\n"
            "7. Bake or revert shells"
        )
        how_text.setWordWrap(True)
        how_text.setStyleSheet(f"color: {self.colors['text_muted']}; font-size: 12px;")
        
        # Close button
        close_btn = QtWidgets.QPushButton("Close")
        close_btn.clicked.connect(self.close)
        
        # Add all widgets
        layout.addWidget(title)
        layout.addWidget(what_title)
        layout.addWidget(what_text)
        layout.addWidget(how_title)
        layout.addWidget(how_text)
        layout.addWidget(close_btn)
        layout.addStretch()
        
        # Credits - plain text at bottom
        credits_label = QtWidgets.QLabel(
            "Created by ameneu and AI\n"
            "October 2025 - Version: v7.02"
        )
        credits_label.setStyleSheet(f"font-size: 10px; color: {self.colors['text_muted']};")
        credits_label.setAlignment(QtCore.Qt.AlignCenter)
        layout.addWidget(credits_label)
    
    def mousePressEvent(self, event):
        """Handle drag."""
        if event.button() == QtCore.Qt.LeftButton:
            self._drag_pos = event.globalPos() - self.frameGeometry().topLeft()
    
    def mouseMoveEvent(self, event):
        """Handle drag."""
        if self._drag_pos and event.buttons() == QtCore.Qt.LeftButton:
            self.move(event.globalPos() - self._drag_pos)
    
    def mouseReleaseEvent(self, event):
        """Handle drag."""
        self._drag_pos = None


def show_ui():
    """Show the Dynamic Extrusion UI."""
    global ui_instance
    
    try:
        if ui_instance:
            ui_instance.close()
    except:
        pass
    
    ui_instance = DynamicExtrusionUI()
    ui_instance.show()
    return ui_instance


# ============================================================================
# AUTO-EXECUTABLE LINE
# ============================================================================
if __name__ == "__main__":
    show_ui()

# ── Callable entry point ──────────────────────────────────────────────────
show = show_ui  # alias — call: import ab_dynamicExtrusion_v01; ab_dynamicExtrusion_v01.show()
