#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_arnoldLookDev_v01.py  (was ab_ArnoldLookDev)
"""
Arnold Look-Dev Tools
====================

A comprehensive toolkit for Arnold look development in Maya.

This tool provides:
- Auto-material creation (Standard Surface, SSS, Metal, Toon presets)
- Rapid lighting tools (3-point setup, dome lights, light linking, exposure balancing)
- Look-dev utilities (material picker, replacer, copy/paste shading networks)
- Arnold properties batch editor
- Vertex color rendering setup

The script automatically loads the Arnold (mtoa) plugin if it's not already loaded.

Usage:
    Run the script in Maya's Script Editor or save as .py file and import.

Requirements:
    * Maya 2017+ (for PySide2 support)
    * Arnold renderer (MtoA plugin) - auto-loaded by script
    * PySide2 (included with Maya)

Examples:
    .. code-block:: python
        
        import arnold_lookdev_tools
        arnold_lookdev_tools.show_ui()

Notes:
    Script created by ameneu and Claude Sonnet 4.5
    Date: 2025-11-28
    Version: n02_002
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
import traceback


WINDOW_OBJECT_NAME = "ArnoldLookDevToolsWindow"


def maya_main_window():
    """
    Returns the Maya main window as a QtWidgets.QWidget.
    
    Returns:
        QtWidgets.QWidget: Maya main window widget
    """
    ptr = omui.MQtUtil.mainWindow()
    if ptr is None:
        return None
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
        print(f"Arnold Tools: {message}")


def load_arnold_plugin():
    """
    Check if Arnold (mtoa) plugin is loaded, and load it if not.
    
    Returns:
        bool: True if Arnold is loaded (or successfully loaded), False otherwise
    """
    try:
        # Check if plugin is loaded
        if not cmds.pluginInfo('mtoa', query=True, loaded=True):
            # Try to load it
            try:
                cmds.loadPlugin('mtoa')
                show_viewport_message("Arnold plugin loaded successfully!")
                return True
            except:
                # Plugin might not be installed
                show_viewport_message("Arnold plugin not found! Please install MtoA.")
                return False
        return True
    except:
        # Plugin doesn't exist
        show_viewport_message("Arnold plugin not available!")
        return False


def _close_existing_window():
    """Close any existing instance of this tool."""
    for widget in QtWidgets.QApplication.allWidgets():
        if widget.objectName() == WINDOW_OBJECT_NAME:
            widget.close()
            widget.deleteLater()


class ArnoldLookDevTools(_AbClickAway, QtWidgets.QWidget):
    """
    Arnold Look-Dev Tools UI with modern design.
    
    Comprehensive toolkit for Arnold material creation, lighting setup,
    and look development workflows in Maya.
    """
    
    def __init__(self, parent=None):
        """Initialize the Arnold Look-Dev Tools."""
        super(ArnoldLookDevTools, self).__init__(parent)
        
        self.setObjectName(WINDOW_OBJECT_NAME)
        self.setWindowTitle("Arnold Look-Dev Tools")
        self.setWindowFlags(
            QtCore.Qt.Tool |
            QtCore.Qt.FramelessWindowHint
        )
        self.setAttribute(QtCore.Qt.WA_DeleteOnClose)
        
        # Drag functionality
        self._drag_active = False
        self._drag_pos = QtCore.QPoint()
        
        # Stored materials for various operations
        self.copied_material = None
        self.picked_material = None
        self.picked_shading_group = None
        
        # Try to load Arnold plugin
        load_arnold_plugin()
        
        self._build_ui()
        self._apply_style()
        
        self.resize(420, 720)
    
    def _build_ui(self):
        """Build the main user interface."""
        main_layout = QtWidgets.QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # Header (custom title bar)
        self._create_header(main_layout)
        
        # Body (main content)
        self._create_body(main_layout)
    
    def _create_header(self, parent_layout):
        """Create custom header/title bar."""
        self.header_frame = QtWidgets.QFrame()
        self.header_frame.setObjectName("HeaderFrame")
        header_layout = QtWidgets.QHBoxLayout(self.header_frame)
        header_layout.setContentsMargins(8, 4, 6, 4)
        header_layout.setSpacing(6)
        
        # Icon
        self.icon_label = QtWidgets.QLabel("?")
        self.icon_label.setObjectName("HeaderIcon")
        
        # Title
        self.title_label = QtWidgets.QLabel("Arnold Look-Dev Tools")
        self.title_label.setObjectName("HeaderTitle")
        
        header_layout.addWidget(self.icon_label)
        header_layout.addWidget(self.title_label)
        header_layout.addStretch()
        
        # Help button
        self.help_button = QtWidgets.QToolButton()
        self.help_button.setObjectName("HelpButton")
        self.help_button.setText("?")
        self.help_button.clicked.connect(self._show_help)
        header_layout.addWidget(self.help_button)
        
        # Close button
        self.close_button = QtWidgets.QToolButton()
        self.close_button.setObjectName("CloseButton")
        self.close_button.setIcon(
            self.style().standardIcon(QtWidgets.QStyle.SP_TitleBarCloseButton)
        )
        self.close_button.clicked.connect(self.close)
        header_layout.addWidget(self.close_button)
        
        parent_layout.addWidget(self.header_frame)
    
    def _create_body(self, parent_layout):
        """Create main body with tabbed content."""
        self.body_frame = QtWidgets.QFrame()
        self.body_frame.setObjectName("BodyFrame")
        body_layout = QtWidgets.QVBoxLayout(self.body_frame)
        body_layout.setContentsMargins(10, 8, 10, 10)
        body_layout.setSpacing(10)
        
        # Tabbed interface
        self.tab_widget = QtWidgets.QTabWidget()
        self.tab_widget.setObjectName("MainTabs")
        
        # Create tabs
        self._create_materials_tab()
        self._create_lighting_tab()
        self._create_utilities_tab()
        
        body_layout.addWidget(self.tab_widget)
        
        parent_layout.addWidget(self.body_frame)
    
    def _create_materials_tab(self):
        """Create the Materials tab."""
        materials_widget = QtWidgets.QWidget()
        materials_layout = QtWidgets.QVBoxLayout(materials_widget)
        materials_layout.setContentsMargins(5, 10, 5, 5)
        materials_layout.setSpacing(10)
        
        # Standard Surface group
        standard_group = QtWidgets.QGroupBox("Standard Surface Presets")
        standard_group.setObjectName("MaterialGroup")
        standard_layout = QtWidgets.QVBoxLayout(standard_group)
        standard_layout.setContentsMargins(8, 8, 8, 8)
        standard_layout.setSpacing(6)
        
        # Buttons in 2x2 grid
        grid1 = QtWidgets.QGridLayout()
        grid1.setSpacing(6)
        
        plastic_btn = QtWidgets.QPushButton("Plastic")
        plastic_btn.clicked.connect(lambda: self._create_standard_surface("plastic"))
        glass_btn = QtWidgets.QPushButton("Glass")
        glass_btn.clicked.connect(lambda: self._create_standard_surface("glass"))
        rubber_btn = QtWidgets.QPushButton("Rubber")
        rubber_btn.clicked.connect(lambda: self._create_standard_surface("rubber"))
        wood_btn = QtWidgets.QPushButton("Wood")
        wood_btn.clicked.connect(lambda: self._create_standard_surface("wood"))
        
        grid1.addWidget(plastic_btn, 0, 0)
        grid1.addWidget(glass_btn, 0, 1)
        grid1.addWidget(rubber_btn, 1, 0)
        grid1.addWidget(wood_btn, 1, 1)
        
        standard_layout.addLayout(grid1)
        materials_layout.addWidget(standard_group)
        
        # SSS Materials group
        sss_group = QtWidgets.QGroupBox("SSS Materials")
        sss_group.setObjectName("MaterialGroup")
        sss_layout = QtWidgets.QVBoxLayout(sss_group)
        sss_layout.setContentsMargins(8, 8, 8, 8)
        sss_layout.setSpacing(6)
        
        grid2 = QtWidgets.QGridLayout()
        grid2.setSpacing(6)
        
        skin_btn = QtWidgets.QPushButton("Skin")
        skin_btn.clicked.connect(lambda: self._create_sss_material("skin"))
        wax_btn = QtWidgets.QPushButton("Wax")
        wax_btn.clicked.connect(lambda: self._create_sss_material("wax"))
        marble_btn = QtWidgets.QPushButton("Marble")
        marble_btn.clicked.connect(lambda: self._create_sss_material("marble"))
        
        grid2.addWidget(skin_btn, 0, 0)
        grid2.addWidget(wax_btn, 0, 1)
        grid2.addWidget(marble_btn, 1, 0, 1, 2)
        
        sss_layout.addLayout(grid2)
        materials_layout.addWidget(sss_group)
        
        # Metal Presets group
        metal_group = QtWidgets.QGroupBox("Metal Presets")
        metal_group.setObjectName("MaterialGroup")
        metal_layout = QtWidgets.QVBoxLayout(metal_group)
        metal_layout.setContentsMargins(8, 8, 8, 8)
        metal_layout.setSpacing(6)
        
        grid3 = QtWidgets.QGridLayout()
        grid3.setSpacing(6)
        
        gold_btn = QtWidgets.QPushButton("Gold")
        gold_btn.clicked.connect(lambda: self._create_metal("gold"))
        silver_btn = QtWidgets.QPushButton("Silver")
        silver_btn.clicked.connect(lambda: self._create_metal("silver"))
        copper_btn = QtWidgets.QPushButton("Copper")
        copper_btn.clicked.connect(lambda: self._create_metal("copper"))
        chrome_btn = QtWidgets.QPushButton("Chrome")
        chrome_btn.clicked.connect(lambda: self._create_metal("chrome"))
        
        grid3.addWidget(gold_btn, 0, 0)
        grid3.addWidget(silver_btn, 0, 1)
        grid3.addWidget(copper_btn, 1, 0)
        grid3.addWidget(chrome_btn, 1, 1)
        
        metal_layout.addLayout(grid3)
        materials_layout.addWidget(metal_group)
        
        # Auto Toon Shader
        toon_group = QtWidgets.QGroupBox("Toon Shader")
        toon_group.setObjectName("MaterialGroup")
        toon_layout = QtWidgets.QVBoxLayout(toon_group)
        toon_layout.setContentsMargins(8, 8, 8, 8)
        
        toon_btn = QtWidgets.QPushButton("Create Auto Toon")
        toon_btn.clicked.connect(self._create_auto_toon)
        toon_layout.addWidget(toon_btn)
        
        materials_layout.addWidget(toon_group)
        materials_layout.addStretch()
        
        self.tab_widget.addTab(materials_widget, "Materials")
    
    def _create_lighting_tab(self):
        """Create the Lighting tab."""
        lighting_widget = QtWidgets.QWidget()
        lighting_layout = QtWidgets.QVBoxLayout(lighting_widget)
        lighting_layout.setContentsMargins(5, 10, 5, 5)
        lighting_layout.setSpacing(10)
        
        # 3-Point Light group
        three_point_group = QtWidgets.QGroupBox("3-Point Light Rig")
        three_point_group.setObjectName("LightGroup")
        three_point_layout = QtWidgets.QVBoxLayout(three_point_group)
        three_point_layout.setContentsMargins(8, 8, 8, 8)
        
        create_3pt_btn = QtWidgets.QPushButton("Create 3-Point Rig")
        create_3pt_btn.clicked.connect(self._create_three_point_light)
        three_point_layout.addWidget(create_3pt_btn)
        
        lighting_layout.addWidget(three_point_group)
        
        # Dome Light group
        dome_group = QtWidgets.QGroupBox("Dome Light Presets")
        dome_group.setObjectName("LightGroup")
        dome_layout = QtWidgets.QVBoxLayout(dome_group)
        dome_layout.setContentsMargins(8, 8, 8, 8)
        dome_layout.setSpacing(6)
        
        dome_row = QtWidgets.QHBoxLayout()
        dome_row.setSpacing(6)
        
        studio_btn = QtWidgets.QPushButton("Studio")
        studio_btn.clicked.connect(lambda: self._create_dome_light("studio"))
        outdoor_btn = QtWidgets.QPushButton("Outdoor")
        outdoor_btn.clicked.connect(lambda: self._create_dome_light("outdoor"))
        
        dome_row.addWidget(studio_btn)
        dome_row.addWidget(outdoor_btn)
        
        dome_layout.addLayout(dome_row)
        lighting_layout.addWidget(dome_group)
        
        # Light Linking group
        linking_group = QtWidgets.QGroupBox("Light Linking")
        linking_group.setObjectName("LightGroup")
        linking_layout = QtWidgets.QVBoxLayout(linking_group)
        linking_layout.setContentsMargins(8, 8, 8, 8)
        linking_layout.setSpacing(6)
        
        link_label = QtWidgets.QLabel("Select light first, then objects")
        link_label.setStyleSheet("color: #9da3b8; font-size: 11px;")
        linking_layout.addWidget(link_label)
        
        link_row = QtWidgets.QHBoxLayout()
        link_row.setSpacing(6)
        
        link_btn = QtWidgets.QPushButton("Link")
        link_btn.clicked.connect(self._link_light)
        unlink_btn = QtWidgets.QPushButton("Unlink")
        unlink_btn.clicked.connect(self._unlink_light)
        
        link_row.addWidget(link_btn)
        link_row.addWidget(unlink_btn)
        
        linking_layout.addLayout(link_row)
        lighting_layout.addWidget(linking_group)
        
        # Exposure Adjustment group
        exposure_group = QtWidgets.QGroupBox("Exposure Adjustment")
        exposure_group.setObjectName("LightGroup")
        exposure_layout = QtWidgets.QVBoxLayout(exposure_group)
        exposure_layout.setContentsMargins(8, 8, 8, 8)
        exposure_layout.setSpacing(6)
        
        exp_label = QtWidgets.QLabel("Adjust exposure for selected lights")
        exp_label.setStyleSheet("color: #9da3b8; font-size: 11px;")
        exposure_layout.addWidget(exp_label)
        
        # Slider row
        slider_row = QtWidgets.QHBoxLayout()
        slider_row.setSpacing(8)
        
        slider_label_low = QtWidgets.QLabel("-5")
        slider_label_low.setStyleSheet("font-size: 10px;")
        
        self.exposure_slider = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self.exposure_slider.setMinimum(-10)
        self.exposure_slider.setMaximum(10)
        self.exposure_slider.setValue(0)
        self.exposure_slider.setTickPosition(QtWidgets.QSlider.TicksBelow)
        self.exposure_slider.setTickInterval(2)
        
        self.exposure_value_label = QtWidgets.QLabel("0.0")
        self.exposure_value_label.setStyleSheet("font-size: 11px; min-width: 30px;")
        
        self.exposure_slider.valueChanged.connect(
            lambda v: self.exposure_value_label.setText(f"{v / 2.0:.1f}")
        )
        
        slider_label_high = QtWidgets.QLabel("+5")
        slider_label_high.setStyleSheet("font-size: 10px;")
        
        slider_row.addWidget(slider_label_low)
        slider_row.addWidget(self.exposure_slider)
        slider_row.addWidget(self.exposure_value_label)
        slider_row.addWidget(slider_label_high)
        
        exposure_layout.addLayout(slider_row)
        
        # Apply button
        apply_exposure_btn = QtWidgets.QPushButton("Apply Exposure")
        apply_exposure_btn.clicked.connect(self._apply_exposure)
        exposure_layout.addWidget(apply_exposure_btn)
        
        lighting_layout.addWidget(exposure_group)
        lighting_layout.addStretch()
        
        self.tab_widget.addTab(lighting_widget, "Lighting")
    
    def _create_utilities_tab(self):
        """Create the Utilities tab."""
        utilities_widget = QtWidgets.QWidget()
        utilities_layout = QtWidgets.QVBoxLayout(utilities_widget)
        utilities_layout.setContentsMargins(5, 10, 5, 5)
        utilities_layout.setSpacing(10)
        
        # Material Picker group
        picker_group = QtWidgets.QGroupBox("Material Picker/Applicator")
        picker_group.setObjectName("UtilityGroup")
        picker_layout = QtWidgets.QVBoxLayout(picker_group)
        picker_layout.setContentsMargins(8, 8, 8, 8)
        picker_layout.setSpacing(6)
        
        picker_row = QtWidgets.QHBoxLayout()
        picker_row.setSpacing(6)
        
        pick_btn = QtWidgets.QPushButton("Pick Material")
        pick_btn.clicked.connect(self._pick_material)
        apply_btn = QtWidgets.QPushButton("Apply Material")
        apply_btn.clicked.connect(self._apply_material)
        
        picker_row.addWidget(pick_btn)
        picker_row.addWidget(apply_btn)
        
        picker_layout.addLayout(picker_row)
        utilities_layout.addWidget(picker_group)
        
        # Replace Material group
        replace_group = QtWidgets.QGroupBox("Replace Material")
        replace_group.setObjectName("UtilityGroup")
        replace_layout = QtWidgets.QVBoxLayout(replace_group)
        replace_layout.setContentsMargins(8, 8, 8, 8)
        
        replace_label = QtWidgets.QLabel("Select objects with old mat, then object with new mat")
        replace_label.setWordWrap(True)
        replace_label.setStyleSheet("color: #9da3b8; font-size: 11px;")
        replace_layout.addWidget(replace_label)
        
        replace_btn = QtWidgets.QPushButton("Replace Material")
        replace_btn.clicked.connect(self._replace_material)
        replace_layout.addWidget(replace_btn)
        
        utilities_layout.addWidget(replace_group)
        
        # Copy/Paste Shading group
        copy_paste_group = QtWidgets.QGroupBox("Copy/Paste Shading Network")
        copy_paste_group.setObjectName("UtilityGroup")
        copy_paste_layout = QtWidgets.QVBoxLayout(copy_paste_group)
        copy_paste_layout.setContentsMargins(8, 8, 8, 8)
        copy_paste_layout.setSpacing(6)
        
        copy_paste_row = QtWidgets.QHBoxLayout()
        copy_paste_row.setSpacing(6)
        
        copy_btn = QtWidgets.QPushButton("Copy Material")
        copy_btn.clicked.connect(self._copy_material)
        paste_btn = QtWidgets.QPushButton("Paste Material")
        paste_btn.clicked.connect(self._paste_material)
        
        copy_paste_row.addWidget(copy_btn)
        copy_paste_row.addWidget(paste_btn)
        
        copy_paste_layout.addLayout(copy_paste_row)
        utilities_layout.addWidget(copy_paste_group)
        
        # Arnold Properties group
        arnold_props_group = QtWidgets.QGroupBox("Arnold Properties")
        arnold_props_group.setObjectName("UtilityGroup")
        arnold_props_layout = QtWidgets.QVBoxLayout(arnold_props_group)
        arnold_props_layout.setContentsMargins(8, 8, 8, 8)
        
        arnold_props_btn = QtWidgets.QPushButton("Batch Edit Arnold Properties")
        arnold_props_btn.clicked.connect(self._show_arnold_properties_editor)
        arnold_props_layout.addWidget(arnold_props_btn)
        
        utilities_layout.addWidget(arnold_props_group)
        
        # Vertex Colors group
        vertex_group = QtWidgets.QGroupBox("Vertex Color Rendering")
        vertex_group.setObjectName("UtilityGroup")
        vertex_layout = QtWidgets.QVBoxLayout(vertex_group)
        vertex_layout.setContentsMargins(8, 8, 8, 8)
        
        vertex_btn = QtWidgets.QPushButton("Setup Vertex Colors")
        vertex_btn.clicked.connect(self._setup_vertex_colors)
        vertex_layout.addWidget(vertex_btn)
        
        utilities_layout.addWidget(vertex_group)
        
        # Select by Material group
        select_group = QtWidgets.QGroupBox("Select by Material")
        select_group.setObjectName("UtilityGroup")
        select_layout = QtWidgets.QVBoxLayout(select_group)
        select_layout.setContentsMargins(8, 8, 8, 8)
        
        select_btn = QtWidgets.QPushButton("Select Objects by Material")
        select_btn.clicked.connect(self._select_by_material)
        select_layout.addWidget(select_btn)
        
        utilities_layout.addWidget(select_group)
        utilities_layout.addStretch()
        
        self.tab_widget.addTab(utilities_widget, "Utilities")
    
    def _apply_style(self):
        """Apply modern stylesheet."""
        style = """
        QWidget#%(root)s {
            background-color: #191b20;
            border-radius: 10px;
            border: 1px solid #343843;
            color: #e3e5ec;
            font-family: "Segoe UI", "Helvetica Neue", sans-serif;
            font-size: 12px;
        }

        QFrame#HeaderFrame {
            background-color: #21232c;
            border-top-left-radius: 10px;
            border-top-right-radius: 10px;
        }

        QLabel#HeaderTitle {
            font-size: 13px;
            font-weight: 600;
        }

        QLabel#HeaderIcon {
            font-size: 14px;
            color: #58d3ff;
        }

        QFrame#BodyFrame {
            background-color: #191b20;
            border-bottom-left-radius: 10px;
            border-bottom-right-radius: 10px;
        }

        QTabWidget#MainTabs {
            border: none;
        }
        
        QTabWidget#MainTabs::pane {
            border: 1px solid #2b303b;
            border-radius: 6px;
            top: -1px;
            background: #1a1c22;
        }
        
        QTabWidget#MainTabs::tab-bar {
            alignment: center;
        }
        
        QTabBar::tab {
            background-color: #232632;
            border: 1px solid #363b47;
            border-bottom: none;
            border-top-left-radius: 6px;
            border-top-right-radius: 6px;
            padding: 6px 20px;
            margin-right: 2px;
            color: #9da3b8;
        }
        
        QTabBar::tab:selected {
            background-color: #1a1c22;
            color: #58d3ff;
            border-color: #2b303b;
        }
        
        QTabBar::tab:hover {
            background-color: #2a2e3a;
        }

        QGroupBox {
            border: 1px solid #2b303b;
            border-radius: 6px;
            margin-top: 10px;
            font-weight: 600;
            color: #9da3b8;
        }
        
        QGroupBox::title {
            subcontrol-origin: margin;
            left: 10px;
            padding: 0 5px 0 5px;
        }
        
        QGroupBox#MaterialGroup {
            border-color: #58d3ff;
        }
        
        QGroupBox#LightGroup {
            border-color: #ffa858;
        }
        
        QGroupBox#UtilityGroup {
            border-color: #58ffa8;
        }

        QPushButton {
            background-color: #2a2e3a;
            border-radius: 6px;
            border: 1px solid #3a3f4c;
            padding: 6px 12px;
            color: #e3e5ec;
        }
        QPushButton:hover {
            background-color: #343848;
            border-color: #58d3ff;
        }
        QPushButton:pressed {
            background-color: #1a1c24;
        }

        QSlider::groove:horizontal {
            border: 1px solid #343843;
            height: 4px;
            background: #262a35;
            margin: 0 8px;
            border-radius: 2px;
        }
        QSlider::handle:horizontal {
            background: #6ac8ff;
            border: 1px solid #9fe0ff;
            width: 12px;
            height: 12px;
            margin: -5px 0;
            border-radius: 6px;
        }

        QToolButton#HelpButton {
            background-color: #58d3ff;
            color: #191b20;
            border-radius: 10px;
            font-size: 12px;
            font-weight: bold;
            padding: 2px;
            margin-left: 4px;
            min-width: 20px;
            min-height: 20px;
        }
        QToolButton#HelpButton:hover {
            background-color: #6ac8ff;
        }

        QToolButton#CloseButton {
            border: none;
            padding: 2px;
            margin-left: 4px;
        }
        QToolButton#CloseButton:hover {
            background-color: #3c2020;
        }

        QCheckBox {
            spacing: 4px;
        }
        QCheckBox::indicator {
            width: 12px;
            height: 12px;
            border-radius: 3px;
            border: 1px solid #3a3f4c;
            background: #232632;
        }
        QCheckBox::indicator:checked {
            background: #6ac8ff;
            border-color: #9fe0ff;
        }
        
        QScrollArea {
            border: none;
            background: transparent;
        }
        """ % {"root": WINDOW_OBJECT_NAME}
        self.setStyleSheet(style)
    
    # ========================================================================
    # Materials Tab Methods
    # ========================================================================
    
    def _create_standard_surface(self, preset_type):
        """Create a standard surface shader with preset values."""
        try:
            # Check if Arnold is loaded, load if not
            if not load_arnold_plugin():
                return
            
            from mtoa.utils import createLocator
            
            selection = cmds.ls(selection=True)
            if not selection:
                show_viewport_message("Please select objects first!")
                return
            
            # Preset configurations
            presets = {
                "plastic": {
                    "baseColor": (0.8, 0.2, 0.2),
                    "specular": 0.5,
                    "specularRoughness": 0.3
                },
                "glass": {
                    "base": 0.0,
                    "transmission": 1.0,
                    "specular": 1.0,
                    "specularRoughness": 0.0,
                    "specularIOR": 1.5
                },
                "rubber": {
                    "baseColor": (0.1, 0.1, 0.1),
                    "specular": 0.3,
                    "specularRoughness": 0.7,
                    "subsurface": 0.2
                },
                "wood": {
                    "baseColor": (0.45, 0.25, 0.1),
                    "specular": 0.4,
                    "specularRoughness": 0.6
                }
            }
            
            config = presets.get(preset_type, {})
            
            # Create shader
            shader = cmds.shadingNode('aiStandardSurface', asShader=True, name=f"{preset_type}_aiStandardSurface")
            shading_group = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=f"{shader}_SG")
            cmds.connectAttr(f"{shader}.outColor", f"{shading_group}.surfaceShader", force=True)
            
            # Apply preset values
            for attr, value in config.items():
                if isinstance(value, tuple):
                    cmds.setAttr(f"{shader}.{attr}", *value, type="double3")
                else:
                    cmds.setAttr(f"{shader}.{attr}", value)
            
            # Assign to selection
            cmds.sets(selection, edit=True, forceElement=shading_group)
            
            show_viewport_message(f"{preset_type.capitalize()} material created and assigned!")
            
        except Exception as e:
            print(f"Error creating standard surface: {traceback.format_exc()}")
            show_viewport_message(f"Error creating material: {str(e)}")
    
    def _create_sss_material(self, sss_type):
        """Create a subsurface scattering material."""
        try:
            if not load_arnold_plugin():
                return
            
            selection = cmds.ls(selection=True)
            if not selection:
                show_viewport_message("Please select objects first!")
                return
            
            # SSS Preset configurations
            presets = {
                "skin": {
                    "baseColor": (0.95, 0.75, 0.65),
                    "subsurface": 1.0,
                    "subsurfaceColor": (1.0, 0.6, 0.5),
                    "subsurfaceRadius": (1.5, 0.8, 0.4)
                },
                "wax": {
                    "baseColor": (0.95, 0.95, 0.85),
                    "subsurface": 1.0,
                    "subsurfaceColor": (1.0, 0.9, 0.7),
                    "subsurfaceRadius": (2.0, 1.5, 1.0)
                },
                "marble": {
                    "baseColor": (0.95, 0.95, 0.95),
                    "subsurface": 0.8,
                    "subsurfaceColor": (1.0, 1.0, 1.0),
                    "subsurfaceRadius": (3.0, 3.0, 3.0)
                }
            }
            
            config = presets.get(sss_type, {})
            
            # Create shader
            shader = cmds.shadingNode('aiStandardSurface', asShader=True, name=f"{sss_type}_SSS_aiStandardSurface")
            shading_group = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=f"{shader}_SG")
            cmds.connectAttr(f"{shader}.outColor", f"{shading_group}.surfaceShader", force=True)
            
            # Apply preset values
            for attr, value in config.items():
                if isinstance(value, tuple):
                    cmds.setAttr(f"{shader}.{attr}", *value, type="double3")
                else:
                    cmds.setAttr(f"{shader}.{attr}", value)
            
            # Assign to selection
            cmds.sets(selection, edit=True, forceElement=shading_group)
            
            show_viewport_message(f"{sss_type.capitalize()} SSS material created!")
            
        except Exception as e:
            print(f"Error creating SSS material: {traceback.format_exc()}")
            show_viewport_message(f"Error: {str(e)}")
    
    def _create_metal(self, metal_type):
        """Create a metal material with preset values."""
        try:
            if not load_arnold_plugin():
                return
            
            selection = cmds.ls(selection=True)
            if not selection:
                show_viewport_message("Please select objects first!")
                return
            
            # Metal preset configurations
            presets = {
                "gold": {
                    "baseColor": (1.0, 0.766, 0.336),
                    "metalness": 1.0,
                    "specularRoughness": 0.15
                },
                "silver": {
                    "baseColor": (0.972, 0.960, 0.915),
                    "metalness": 1.0,
                    "specularRoughness": 0.1
                },
                "copper": {
                    "baseColor": (0.955, 0.637, 0.538),
                    "metalness": 1.0,
                    "specularRoughness": 0.2
                },
                "chrome": {
                    "baseColor": (0.95, 0.95, 0.95),
                    "metalness": 1.0,
                    "specularRoughness": 0.05
                }
            }
            
            config = presets.get(metal_type, {})
            
            # Create shader
            shader = cmds.shadingNode('aiStandardSurface', asShader=True, name=f"{metal_type}_Metal_aiStandardSurface")
            shading_group = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=f"{shader}_SG")
            cmds.connectAttr(f"{shader}.outColor", f"{shading_group}.surfaceShader", force=True)
            
            # Apply preset values
            for attr, value in config.items():
                if isinstance(value, tuple):
                    cmds.setAttr(f"{shader}.{attr}", *value, type="double3")
                else:
                    cmds.setAttr(f"{shader}.{attr}", value)
            
            # Assign to selection
            cmds.sets(selection, edit=True, forceElement=shading_group)
            
            show_viewport_message(f"{metal_type.capitalize()} metal created!")
            
        except Exception as e:
            print(f"Error creating metal: {traceback.format_exc()}")
            show_viewport_message(f"Error: {str(e)}")
    
    def _create_auto_toon(self):
        """Create an automatic toon shader setup."""
        try:
            if not load_arnold_plugin():
                return
            
            selection = cmds.ls(selection=True)
            if not selection:
                show_viewport_message("Please select objects first!")
                return
            
            # Create aiToon shader
            shader = cmds.shadingNode('aiToon', asShader=True, name="autoToon_aiToon")
            shading_group = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=f"{shader}_SG")
            cmds.connectAttr(f"{shader}.outColor", f"{shading_group}.surfaceShader", force=True)
            
            # Create ramp for tone mapping
            ramp = cmds.shadingNode('ramp', asTexture=True, name=f"{shader}_ramp")
            place2d = cmds.shadingNode('place2dTexture', asUtility=True, name=f"{shader}_place2d")
            
            # Connect place2d to ramp
            cmds.connectAttr(f"{place2d}.outUV", f"{ramp}.uv")
            cmds.connectAttr(f"{place2d}.outUvFilterSize", f"{ramp}.uvFilterSize")
            
            # Connect ramp to shader
            cmds.connectAttr(f"{ramp}.outColor", f"{shader}.baseColor", force=True)
            
            # Configure ramp (3-tone)
            cmds.removeMultiInstance(f"{ramp}.colorEntryList[1]", b=True)
            cmds.removeMultiInstance(f"{ramp}.colorEntryList[2]", b=True)
            
            # Set ramp colors and positions
            cmds.setAttr(f"{ramp}.colorEntryList[0].position", 0.0)
            cmds.setAttr(f"{ramp}.colorEntryList[0].color", 0.1, 0.1, 0.1, type="double3")
            
            cmds.setAttr(f"{ramp}.colorEntryList[1].position", 0.5)
            cmds.setAttr(f"{ramp}.colorEntryList[1].color", 0.5, 0.5, 0.5, type="double3")
            
            cmds.setAttr(f"{ramp}.colorEntryList[2].position", 1.0)
            cmds.setAttr(f"{ramp}.colorEntryList[2].color", 0.9, 0.9, 0.9, type="double3")
            
            # Set interpolation to 0 (none) for hard edges
            cmds.setAttr(f"{ramp}.interpolation", 0)
            
            # Configure aiToon edge detection
            cmds.setAttr(f"{shader}.angleThreshold", 80.0)
            cmds.setAttr(f"{shader}.edgeWidth", 0.5)
            cmds.setAttr(f"{shader}.edgeColor", 0, 0, 0, type="double3")
            
            # Assign to selection
            cmds.sets(selection, edit=True, forceElement=shading_group)
            
            show_viewport_message("Auto Toon shader created!")
            
        except Exception as e:
            print(f"Error creating toon shader: {traceback.format_exc()}")
            show_viewport_message(f"Error: {str(e)}")
    
    # ========================================================================
    # Lighting Tab Methods
    # ========================================================================
    
    def _create_three_point_light(self):
        """Create a 3-point lighting setup."""
        try:
            if not load_arnold_plugin():
                return
            
            from mtoa.utils import createLocator
            
            selection = cmds.ls(selection=True)
            
            # Get center position
            if selection:
                bbox = cmds.exactWorldBoundingBox(selection)
                center_x = (bbox[0] + bbox[3]) / 2
                center_y = (bbox[1] + bbox[4]) / 2
                center_z = (bbox[2] + bbox[5]) / 2
            else:
                center_x, center_y, center_z = 0, 0, 0
            
            lights = []
            
            # Key Light (main light)
            key_light = createLocator('aiAreaLight', asLight=True)
            key_transform = cmds.listRelatives(key_light, parent=True, fullPath=True)[0]
            cmds.setAttr(f"{key_light}.intensity", 3.0)
            cmds.setAttr(f"{key_light}.exposure", 2.0)
            cmds.setAttr(f"{key_light}.color", 1.0, 0.95, 0.9, type="double3")
            cmds.setAttr(f"{key_transform}.translateX", center_x + 5)
            cmds.setAttr(f"{key_transform}.translateY", center_y + 5)
            cmds.setAttr(f"{key_transform}.translateZ", center_z + 5)
            cmds.setAttr(f"{key_transform}.rotateX", 25)
            cmds.setAttr(f"{key_transform}.rotateY", -45)
            key_transform = cmds.rename(key_transform, "keyLight")
            lights.append(key_transform)
            
            # Fill Light (softer light from opposite side)
            fill_light = createLocator('aiAreaLight', asLight=True)
            fill_transform = cmds.listRelatives(fill_light, parent=True, fullPath=True)[0]
            cmds.setAttr(f"{fill_light}.intensity", 1.5)
            cmds.setAttr(f"{fill_light}.exposure", 1.0)
            cmds.setAttr(f"{fill_light}.color", 0.9, 0.9, 1.0, type="double3")
            cmds.setAttr(f"{fill_transform}.translateX", center_x - 3)
            cmds.setAttr(f"{fill_transform}.translateY", center_y + 2)
            cmds.setAttr(f"{fill_transform}.translateZ", center_z + 3)
            cmds.setAttr(f"{fill_transform}.rotateX", 15)
            cmds.setAttr(f"{fill_transform}.rotateY", 135)
            fill_transform = cmds.rename(fill_transform, "fillLight")
            lights.append(fill_transform)
            
            # Rim Light (backlight for edge highlighting)
            rim_light = createLocator('aiAreaLight', asLight=True)
            rim_transform = cmds.listRelatives(rim_light, parent=True, fullPath=True)[0]
            cmds.setAttr(f"{rim_light}.intensity", 2.0)
            cmds.setAttr(f"{rim_light}.exposure", 1.5)
            cmds.setAttr(f"{rim_light}.color", 1.0, 1.0, 0.95, type="double3")
            cmds.setAttr(f"{rim_transform}.translateX", center_x)
            cmds.setAttr(f"{rim_transform}.translateY", center_y + 3)
            cmds.setAttr(f"{rim_transform}.translateZ", center_z - 6)
            cmds.setAttr(f"{rim_transform}.rotateX", -15)
            rim_transform = cmds.rename(rim_transform, "rimLight")
            lights.append(rim_transform)
            
            # Group lights
            light_group = cmds.group(lights, name="threePoint_LightRig")
            
            cmds.select(light_group)
            show_viewport_message("3-Point light rig created!")
            
        except Exception as e:
            print(f"Error creating 3-point light: {traceback.format_exc()}")
            show_viewport_message(f"Error: {str(e)}")
    
    def _create_dome_light(self, preset_type):
        """Create a dome light with preset values."""
        try:
            if not load_arnold_plugin():
                return
            
            from mtoa.utils import createLocator
            
            # Preset configurations
            presets = {
                "studio": {
                    "color": (1.0, 1.0, 1.0),
                    "intensity": 1.0,
                    "exposure": 0.0,
                    "camera": 0
                },
                "outdoor": {
                    "color": (0.53, 0.81, 1.0),
                    "intensity": 1.0,
                    "exposure": 1.0,
                    "camera": 1
                }
            }
            
            config = presets.get(preset_type, {})
            
            # Create dome light
            dome_light = createLocator('aiSkyDomeLight', asLight=True)
            dome_transform = cmds.listRelatives(dome_light, parent=True, fullPath=True)[0]
            
            # Apply preset values
            cmds.setAttr(f"{dome_light}.color", *config["color"], type="double3")
            cmds.setAttr(f"{dome_light}.intensity", config["intensity"])
            cmds.setAttr(f"{dome_light}.exposure", config["exposure"])
            cmds.setAttr(f"{dome_light}.camera", config["camera"])
            
            # Rename
            dome_transform = cmds.rename(dome_transform, f"{preset_type}DomeLight")
            
            cmds.select(dome_transform)
            show_viewport_message(f"{preset_type.capitalize()} dome light created!")
            
        except Exception as e:
            print(f"Error creating dome light: {traceback.format_exc()}")
            show_viewport_message(f"Error: {str(e)}")
    
    def _link_light(self):
        """Link selected light to selected objects."""
        try:
            selection = cmds.ls(selection=True)
            if len(selection) < 2:
                show_viewport_message("Select light first, then objects to link!")
                return
            
            light = selection[0]
            objects = selection[1:]
            
            for obj in objects:
                cmds.lightlink(make=True, light=light, object=obj)
            
            show_viewport_message(f"Linked {len(objects)} object(s) to {light}")
            
        except Exception as e:
            print(f"Error linking light: {traceback.format_exc()}")
            show_viewport_message(f"Error: {str(e)}")
    
    def _unlink_light(self):
        """Unlink selected light from selected objects."""
        try:
            selection = cmds.ls(selection=True)
            if len(selection) < 2:
                show_viewport_message("Select light first, then objects to unlink!")
                return
            
            light = selection[0]
            objects = selection[1:]
            
            for obj in objects:
                cmds.lightlink(b=True, light=light, object=obj)
            
            show_viewport_message(f"Unlinked {len(objects)} object(s) from {light}")
            
        except Exception as e:
            print(f"Error unlinking light: {traceback.format_exc()}")
            show_viewport_message(f"Error: {str(e)}")
    
    def _apply_exposure(self):
        """Apply exposure adjustment to selected lights."""
        try:
            selection = cmds.ls(selection=True)
            if not selection:
                show_viewport_message("Please select Arnold lights first!")
                return
            
            exposure_value = self.exposure_slider.value() / 2.0
            
            adjusted_count = 0
            for obj in selection:
                # Get shape node
                shapes = cmds.listRelatives(obj, shapes=True, fullPath=True) or []
                for shape in shapes:
                    node_type = cmds.nodeType(shape)
                    if 'aiAreaLight' in node_type or 'aiSkyDomeLight' in node_type or 'aiMeshLight' in node_type:
                        current_exposure = cmds.getAttr(f"{shape}.exposure")
                        new_exposure = current_exposure + exposure_value
                        cmds.setAttr(f"{shape}.exposure", new_exposure)
                        adjusted_count += 1
            
            if adjusted_count > 0:
                show_viewport_message(f"Adjusted exposure on {adjusted_count} light(s) by {exposure_value:+.1f} stops")
                # Reset slider
                self.exposure_slider.setValue(0)
            else:
                show_viewport_message("No Arnold lights found in selection!")
            
        except Exception as e:
            print(f"Error applying exposure: {traceback.format_exc()}")
            show_viewport_message(f"Error: {str(e)}")
    
    # ========================================================================
    # Utilities Tab Methods
    # ========================================================================
    
    def _pick_material(self):
        """Pick material from selected object."""
        try:
            selection = cmds.ls(selection=True)
            if not selection:
                show_viewport_message("Please select an object first!")
                return
            
            obj = selection[0]
            
            # Get shape node
            shapes = cmds.listRelatives(obj, shapes=True, fullPath=True, noIntermediate=True) or []
            if not shapes:
                shapes = [obj]
            
            shape = shapes[0]
            
            # Get shading group
            shading_groups = cmds.listSets(object=shape, type=1, extendToShape=True) or []
            shading_groups = [sg for sg in shading_groups if cmds.nodeType(sg) == 'shadingEngine']
            
            if not shading_groups:
                show_viewport_message("No material found on object!")
                return
            
            shading_group = shading_groups[0]
            
            # Get material from shading group
            materials = cmds.listConnections(f"{shading_group}.surfaceShader", source=True, destination=False)
            
            if not materials:
                show_viewport_message("No material connected!")
                return
            
            self.picked_material = materials[0]
            self.picked_shading_group = shading_group
            
            show_viewport_message(f"Picked material: {self.picked_material}")
            
        except Exception as e:
            print(f"Error picking material: {traceback.format_exc()}")
            show_viewport_message(f"Error: {str(e)}")
    
    def _apply_material(self):
        """Apply picked material to selected objects."""
        try:
            if not self.picked_material or not self.picked_shading_group:
                show_viewport_message("Please pick a material first!")
                return
            
            selection = cmds.ls(selection=True)
            if not selection:
                show_viewport_message("Please select objects to apply material!")
                return
            
            # Assign material
            cmds.sets(selection, edit=True, forceElement=self.picked_shading_group)
            
            show_viewport_message(f"Applied {self.picked_material} to {len(selection)} object(s)")
            
        except Exception as e:
            print(f"Error applying material: {traceback.format_exc()}")
            show_viewport_message(f"Error: {str(e)}")
    
    def _replace_material(self):
        """Replace material on selected objects with new material."""
        try:
            selection = cmds.ls(selection=True)
            if len(selection) < 2:
                show_viewport_message("Select objects with old mat, then object with new mat!")
                return
            
            # Last object has the new material
            new_mat_obj = selection[-1]
            old_mat_objs = selection[:-1]
            
            # Get new material's shading group
            shapes = cmds.listRelatives(new_mat_obj, shapes=True, fullPath=True, noIntermediate=True) or []
            if not shapes:
                shapes = [new_mat_obj]
            
            shape = shapes[0]
            shading_groups = cmds.listSets(object=shape, type=1, extendToShape=True) or []
            shading_groups = [sg for sg in shading_groups if cmds.nodeType(sg) == 'shadingEngine']
            
            if not shading_groups:
                show_viewport_message("No material found on target object!")
                return
            
            new_sg = shading_groups[0]
            
            # Apply to all other objects
            cmds.sets(old_mat_objs, edit=True, forceElement=new_sg)
            
            show_viewport_message(f"Replaced material on {len(old_mat_objs)} object(s)")
            
        except Exception as e:
            print(f"Error replacing material: {traceback.format_exc()}")
            show_viewport_message(f"Error: {str(e)}")
    
    def _copy_material(self):
        """Copy material from selected object."""
        try:
            selection = cmds.ls(selection=True)
            if not selection:
                show_viewport_message("Please select an object first!")
                return
            
            obj = selection[0]
            
            # Get shape node
            shapes = cmds.listRelatives(obj, shapes=True, fullPath=True, noIntermediate=True) or []
            if not shapes:
                shapes = [obj]
            
            shape = shapes[0]
            
            # Get shading group
            shading_groups = cmds.listSets(object=shape, type=1, extendToShape=True) or []
            shading_groups = [sg for sg in shading_groups if cmds.nodeType(sg) == 'shadingEngine']
            
            if not shading_groups:
                show_viewport_message("No material found on object!")
                return
            
            shading_group = shading_groups[0]
            
            # Get material
            materials = cmds.listConnections(f"{shading_group}.surfaceShader", source=True, destination=False)
            
            if not materials:
                show_viewport_message("No material connected!")
                return
            
            self.copied_material = materials[0]
            
            show_viewport_message(f"Copied material: {self.copied_material}")
            
        except Exception as e:
            print(f"Error copying material: {traceback.format_exc()}")
            show_viewport_message(f"Error: {str(e)}")
    
    def _paste_material(self):
        """Paste copied material to selected objects."""
        try:
            if not self.copied_material:
                show_viewport_message("Please copy a material first!")
                return
            
            selection = cmds.ls(selection=True)
            if not selection:
                show_viewport_message("Please select objects to paste material!")
                return
            
            # Duplicate the shader and its network
            new_shader = cmds.duplicate(self.copied_material, upstreamNodes=True)[0]
            
            # Create new shading group
            new_sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=f"{new_shader}_SG")
            cmds.connectAttr(f"{new_shader}.outColor", f"{new_sg}.surfaceShader", force=True)
            
            # Assign to selection
            cmds.sets(selection, edit=True, forceElement=new_sg)
            
            show_viewport_message(f"Pasted material to {len(selection)} object(s)")
            
        except Exception as e:
            print(f"Error pasting material: {traceback.format_exc()}")
            show_viewport_message(f"Error: {str(e)}")
    
    def _show_arnold_properties_editor(self):
        """Show Arnold Properties batch editor dialog."""
        try:
            selection = cmds.ls(selection=True)
            if not selection:
                show_viewport_message("Please select objects first!")
                return
            
            # Create dialog
            dialog = ArnoldPropertiesDialog(self)
            dialog.show()
            
        except Exception as e:
            print(f"Error showing Arnold properties editor: {traceback.format_exc()}")
            show_viewport_message(f"Error: {str(e)}")
    
    def _setup_vertex_colors(self):
        """Setup vertex color rendering."""
        try:
            if not load_arnold_plugin():
                return
            
            selection = cmds.ls(selection=True)
            if not selection:
                show_viewport_message("Please select objects first!")
                return
            
            for obj in selection:
                # Get shape
                shapes = cmds.listRelatives(obj, shapes=True, fullPath=True, noIntermediate=True) or []
                if not shapes:
                    continue
                
                shape = shapes[0]
                
                # Enable aiExportColors
                if cmds.attributeQuery('aiExportColors', node=shape, exists=True):
                    cmds.setAttr(f"{shape}.aiExportColors", True)
                
                # Get current shading group
                sgs = cmds.listSets(object=shape, type=1, extendToShape=True) or []
                sgs = [sg for sg in sgs if cmds.nodeType(sg) == 'shadingEngine']
                
                if not sgs:
                    continue
                
                sg = sgs[0]
                materials = cmds.listConnections(f"{sg}.surfaceShader", source=True, destination=False)
                
                if not materials:
                    continue
                
                original_mat = materials[0]
                
                # Duplicate shader network
                new_mat = cmds.duplicate(original_mat, upstreamNodes=True)[0]
                new_mat = cmds.rename(new_mat, f"{original_mat}_VC")
                
                # Create new shading group
                new_sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=f"{new_mat}_SG")
                cmds.connectAttr(f"{new_mat}.outColor", f"{new_sg}.surfaceShader", force=True)
                
                # Create aiUserDataColor node
                user_data = cmds.shadingNode('aiUserDataColor', asShader=True, name=f"{new_mat}_vertexColor")
                cmds.setAttr(f"{user_data}.attribute", "colorSet", type="string")
                cmds.setAttr(f"{user_data}.defaultValue", 1, 1, 1, type="double3")
                
                # Create aiMultiply node
                multiply = cmds.shadingNode('aiMultiply', asShader=True, name=f"{new_mat}_multiply")
                
                # Connect vertex color to multiply input1
                cmds.connectAttr(f"{user_data}.outColor", f"{multiply}.input1", force=True)
                
                # Get original base color connection
                mat_type = cmds.nodeType(new_mat)
                base_color_attr = None
                
                if mat_type == 'aiStandardSurface':
                    base_color_attr = 'baseColor'
                elif mat_type == 'aiToon':
                    base_color_attr = 'baseColor'
                elif mat_type in ['lambert', 'blinn', 'phong']:
                    base_color_attr = 'color'
                
                if base_color_attr:
                    # Check if there's a connection to base color
                    connections = cmds.listConnections(f"{new_mat}.{base_color_attr}", source=True, plugs=True)
                    
                    if connections:
                        # Disconnect and reconnect through multiply
                        source_plug = connections[0]
                        cmds.disconnectAttr(source_plug, f"{new_mat}.{base_color_attr}")
                        cmds.connectAttr(source_plug, f"{multiply}.input2", force=True)
                    else:
                        # Get color value and connect
                        color_value = cmds.getAttr(f"{new_mat}.{base_color_attr}")[0]
                        cmds.setAttr(f"{multiply}.input2", *color_value, type="double3")
                    
                    # Connect multiply output to shader base color
                    cmds.connectAttr(f"{multiply}.outColor", f"{new_mat}.{base_color_attr}", force=True)
                
                # Assign new shader to object
                cmds.sets(obj, edit=True, forceElement=new_sg)
            
            show_viewport_message(f"Vertex color setup complete for {len(selection)} object(s)!")
            
        except Exception as e:
            print(f"Error setting up vertex colors: {traceback.format_exc()}")
            show_viewport_message(f"Error: {str(e)}")
    
    def _select_by_material(self):
        """Select all objects with same material as selected object."""
        try:
            selection = cmds.ls(selection=True)
            if not selection:
                show_viewport_message("Please select an object first!")
                return
            
            obj = selection[0]
            
            # Get shape
            shapes = cmds.listRelatives(obj, shapes=True, fullPath=True, noIntermediate=True) or []
            if not shapes:
                shapes = [obj]
            
            shape = shapes[0]
            
            # Get shading group
            sgs = cmds.listSets(object=shape, type=1, extendToShape=True) or []
            sgs = [sg for sg in sgs if cmds.nodeType(sg) == 'shadingEngine']
            
            if not sgs:
                show_viewport_message("No material found!")
                return
            
            sg = sgs[0]
            
            # Get all objects in this shading group
            members = cmds.sets(sg, query=True) or []
            
            # Filter to get transforms
            transforms = []
            for member in members:
                if cmds.nodeType(member) == 'mesh':
                    parent = cmds.listRelatives(member, parent=True, fullPath=True)
                    if parent:
                        transforms.extend(parent)
                elif cmds.nodeType(member) == 'transform':
                    transforms.append(member)
            
            transforms = list(set(transforms))
            
            if transforms:
                cmds.select(transforms)
                show_viewport_message(f"Selected {len(transforms)} object(s) with same material")
            else:
                show_viewport_message("No other objects found with this material")
            
        except Exception as e:
            print(f"Error selecting by material: {traceback.format_exc()}")
            show_viewport_message(f"Error: {str(e)}")
    
    def _show_help(self):
        """Show help dialog."""
        help_dialog = QtWidgets.QDialog(self)
        help_dialog.setWindowTitle("Help")
        help_dialog.setFixedSize(420, 480)
        help_dialog.setStyleSheet(f"""
            QDialog {{
                background-color: #191b20;
                color: #e3e5ec;
            }}
            QPushButton {{
                background-color: #58d3ff;
                color: #191b20;
                border-radius: 6px;
                padding: 8px 16px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: #6ac8ff;
            }}
        """)
        
        # Position next to main window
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
<b style="color: #58d3ff;">Arnold Look-Dev Tools</b><br><br>
<b>What this script does:</b><br>
A comprehensive toolkit for Arnold look development in Maya. Quick access to material creation, lighting setup, and shading network management.<br>
<b>The script automatically loads Arnold plugin if needed.</b><br><br>
<b>How it works:</b><br>
<u style="color: #58d3ff;">Materials Tab:</u><br>
• Standard Surface presets (Plastic, Glass, Rubber, Wood)<br>
• SSS materials (Skin, Wax, Marble)<br>
• Metal presets (Gold, Silver, Copper, Chrome)<br>
• Auto Toon shader with ramp-based tones<br><br>
<u style="color: #ffa858;">Lighting Tab:</u><br>
• 3-Point light rig (Key, Fill, Rim)<br>
• Dome light presets (Studio, Outdoor)<br>
• Light linking helper<br>
• Exposure adjustment slider<br><br>
<u style="color: #58ffa8;">Utilities Tab:</u><br>
• Pick/apply materials<br>
• Replace materials on multiple objects<br>
• Copy/paste complete shading networks<br>
• Arnold Properties Editor - Batch apply attributes<br>
• Setup Vertex Colors - Duplicates shader with "_VC" suffix<br>
• Select objects by material<br><br>
<i>Created by ameneu and AI<br>
November 2025 - v.n02_002</i>
        """)
        help_text.setWordWrap(True)
        help_text.setStyleSheet("font-size: 12px; padding: 6px;")
        
        scroll = QtWidgets.QScrollArea()
        scroll.setWidget(help_text)
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        layout.addWidget(scroll)
        
        # Close button
        close_btn = QtWidgets.QPushButton("Close")
        close_btn.clicked.connect(help_dialog.close)
        layout.addWidget(close_btn)
        
        help_dialog.exec_()
    
    # ========================================================================
    # Drag Support
    # ========================================================================
    
    def mousePressEvent(self, event):
        """Handle mouse press for dragging."""
        if event.button() == QtCore.Qt.LeftButton and event.pos().y() <= self.header_frame.height():
            self._drag_active = True
            self._drag_pos = event.globalPos() - self.frameGeometry().topLeft()
            event.accept()
        else:
            self._drag_active = False
            super(ArnoldLookDevTools, self).mousePressEvent(event)
    
    def mouseMoveEvent(self, event):
        """Handle mouse move for dragging."""
        if self._drag_active and event.buttons() & QtCore.Qt.LeftButton:
            self.move(event.globalPos() - self._drag_pos)
            event.accept()
        else:
            super(ArnoldLookDevTools, self).mouseMoveEvent(event)
    
    def mouseReleaseEvent(self, event):
        """Handle mouse release for dragging."""
        self._drag_active = False
        super(ArnoldLookDevTools, self).mouseReleaseEvent(event)


class ArnoldPropertiesDialog(QtWidgets.QDialog):
    """Dialog for batch editing Arnold properties on selected objects."""
    
    def __init__(self, parent=None):
        """Initialize the Arnold Properties dialog."""
        super(ArnoldPropertiesDialog, self).__init__(parent)
        
        self.setWindowTitle("Arnold Properties Editor")
        self.setFixedSize(380, 520)
        self.setStyleSheet("""
            QDialog {
                background-color: #191b20;
                color: #e3e5ec;
            }
            QGroupBox {
                border: 1px solid #2b303b;
                border-radius: 6px;
                margin-top: 10px;
                font-weight: 600;
                color: #58d3ff;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px 0 5px;
            }
            QCheckBox {
                spacing: 6px;
            }
            QCheckBox::indicator {
                width: 14px;
                height: 14px;
                border-radius: 3px;
                border: 1px solid #3a3f4c;
                background: #232632;
            }
            QCheckBox::indicator:checked {
                background: #6ac8ff;
                border-color: #9fe0ff;
            }
            QPushButton {
                background-color: #2a2e3a;
                border-radius: 6px;
                border: 1px solid #3a3f4c;
                padding: 8px 16px;
                color: #e3e5ec;
            }
            QPushButton:hover {
                background-color: #343848;
                border-color: #58d3ff;
            }
            QPushButton#ApplyButton {
                background-color: #58d3ff;
                color: #191b20;
                font-weight: bold;
            }
            QPushButton#ApplyButton:hover {
                background-color: #6ac8ff;
            }
        """)
        
        # Position next to parent
        if parent:
            parent_rect = parent.geometry()
            parent_global_pos = parent.mapToGlobal(parent.rect().topLeft())
            
            x = parent_global_pos.x() + parent_rect.width() + 15
            y = parent_global_pos.y()
            
            desktop = QtWidgets.QApplication.desktop()
            screen_rect = desktop.availableGeometry()
            if x + 380 > screen_rect.right():
                x = parent_global_pos.x() - 395
            
            self.move(x, y)
        
        self._build_ui()
    
    def _build_ui(self):
        """Build the properties dialog UI."""
        layout = QtWidgets.QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 20, 20, 20)
        
        # Title
        title_label = QtWidgets.QLabel("Batch Edit Arnold Attributes")
        title_label.setStyleSheet("font-size: 14px; font-weight: bold; color: #58d3ff;")
        layout.addWidget(title_label)
        
        # Visibility group
        vis_group = QtWidgets.QGroupBox("Visibility")
        vis_layout = QtWidgets.QVBoxLayout(vis_group)
        vis_layout.setSpacing(6)
        
        self.cam_vis_cb = QtWidgets.QCheckBox("Camera Visibility")
        self.cam_vis_cb.setChecked(True)
        self.diff_refl_cb = QtWidgets.QCheckBox("Diffuse Reflection")
        self.diff_refl_cb.setChecked(True)
        self.spec_refl_cb = QtWidgets.QCheckBox("Specular Reflection")
        self.spec_refl_cb.setChecked(True)
        self.diff_trans_cb = QtWidgets.QCheckBox("Diffuse Transmission")
        self.diff_trans_cb.setChecked(True)
        self.spec_trans_cb = QtWidgets.QCheckBox("Specular Transmission")
        self.spec_trans_cb.setChecked(True)
        self.volume_cb = QtWidgets.QCheckBox("Volume")
        self.volume_cb.setChecked(True)
        
        vis_layout.addWidget(self.cam_vis_cb)
        vis_layout.addWidget(self.diff_refl_cb)
        vis_layout.addWidget(self.spec_refl_cb)
        vis_layout.addWidget(self.diff_trans_cb)
        vis_layout.addWidget(self.spec_trans_cb)
        vis_layout.addWidget(self.volume_cb)
        
        layout.addWidget(vis_group)
        
        # Shadow group
        shadow_group = QtWidgets.QGroupBox("Shadows")
        shadow_layout = QtWidgets.QVBoxLayout(shadow_group)
        shadow_layout.setSpacing(6)
        
        self.self_shadow_cb = QtWidgets.QCheckBox("Self Shadows")
        self.self_shadow_cb.setChecked(True)
        self.cast_shadow_cb = QtWidgets.QCheckBox("Cast Shadows")
        self.cast_shadow_cb.setChecked(True)
        self.recv_shadow_cb = QtWidgets.QCheckBox("Receive Shadows")
        self.recv_shadow_cb.setChecked(True)
        
        shadow_layout.addWidget(self.self_shadow_cb)
        shadow_layout.addWidget(self.cast_shadow_cb)
        shadow_layout.addWidget(self.recv_shadow_cb)
        
        layout.addWidget(shadow_group)
        
        # Other properties group
        other_group = QtWidgets.QGroupBox("Other Properties")
        other_layout = QtWidgets.QVBoxLayout(other_group)
        other_layout.setSpacing(6)
        
        self.opaque_cb = QtWidgets.QCheckBox("Opaque")
        self.opaque_cb.setChecked(True)
        self.matte_cb = QtWidgets.QCheckBox("Matte")
        self.matte_cb.setChecked(False)
        self.primary_vis_cb = QtWidgets.QCheckBox("Primary Visibility")
        self.primary_vis_cb.setChecked(True)
        
        other_layout.addWidget(self.opaque_cb)
        other_layout.addWidget(self.matte_cb)
        other_layout.addWidget(self.primary_vis_cb)
        
        layout.addWidget(other_group)
        
        layout.addStretch()
        
        # Buttons
        button_layout = QtWidgets.QHBoxLayout()
        button_layout.setSpacing(10)
        
        apply_btn = QtWidgets.QPushButton("Apply to Selection")
        apply_btn.setObjectName("ApplyButton")
        apply_btn.clicked.connect(self._apply_properties)
        
        close_btn = QtWidgets.QPushButton("Close")
        close_btn.clicked.connect(self.close)
        
        button_layout.addWidget(close_btn)
        button_layout.addWidget(apply_btn)
        
        layout.addLayout(button_layout)
    
    def _apply_properties(self):
        """Apply Arnold properties to selected objects."""
        try:
            selection = cmds.ls(selection=True)
            if not selection:
                show_viewport_message("No objects selected!")
                return
            
            applied_count = 0
            
            for obj in selection:
                shapes = cmds.listRelatives(obj, shapes=True, fullPath=True, noIntermediate=True) or []
                
                for shape in shapes:
                    # Visibility
                    if cmds.attributeQuery('aiVisibleInCamera', node=shape, exists=True):
                        cmds.setAttr(f"{shape}.aiVisibleInCamera", self.cam_vis_cb.isChecked())
                    if cmds.attributeQuery('aiVisibleInDiffuseReflection', node=shape, exists=True):
                        cmds.setAttr(f"{shape}.aiVisibleInDiffuseReflection", self.diff_refl_cb.isChecked())
                    if cmds.attributeQuery('aiVisibleInSpecularReflection', node=shape, exists=True):
                        cmds.setAttr(f"{shape}.aiVisibleInSpecularReflection", self.spec_refl_cb.isChecked())
                    if cmds.attributeQuery('aiVisibleInDiffuseTransmission', node=shape, exists=True):
                        cmds.setAttr(f"{shape}.aiVisibleInDiffuseTransmission", self.diff_trans_cb.isChecked())
                    if cmds.attributeQuery('aiVisibleInSpecularTransmission', node=shape, exists=True):
                        cmds.setAttr(f"{shape}.aiVisibleInSpecularTransmission", self.spec_trans_cb.isChecked())
                    if cmds.attributeQuery('aiVisibleInVolume', node=shape, exists=True):
                        cmds.setAttr(f"{shape}.aiVisibleInVolume", self.volume_cb.isChecked())
                    
                    # Shadows
                    if cmds.attributeQuery('aiSelfShadows', node=shape, exists=True):
                        cmds.setAttr(f"{shape}.aiSelfShadows", self.self_shadow_cb.isChecked())
                    if cmds.attributeQuery('castsShadows', node=shape, exists=True):
                        cmds.setAttr(f"{shape}.castsShadows", self.cast_shadow_cb.isChecked())
                    if cmds.attributeQuery('receiveShadows', node=shape, exists=True):
                        cmds.setAttr(f"{shape}.receiveShadows", self.recv_shadow_cb.isChecked())
                    
                    # Other
                    if cmds.attributeQuery('aiOpaque', node=shape, exists=True):
                        cmds.setAttr(f"{shape}.aiOpaque", self.opaque_cb.isChecked())
                    if cmds.attributeQuery('aiMatte', node=shape, exists=True):
                        cmds.setAttr(f"{shape}.aiMatte", self.matte_cb.isChecked())
                    if cmds.attributeQuery('primaryVisibility', node=shape, exists=True):
                        cmds.setAttr(f"{shape}.primaryVisibility", self.primary_vis_cb.isChecked())
                    
                    applied_count += 1
            
            show_viewport_message(f"Arnold properties applied to {applied_count} shape(s)!")
            self.close()
            
        except Exception as e:
            print(f"Error applying Arnold properties: {traceback.format_exc()}")
            show_viewport_message(f"Error: {str(e)}")


def show_ui():
    """
    Show the Arnold Look-Dev Tools UI.
    
    Returns:
        ArnoldLookDevTools: The tool instance
    """
    _close_existing_window()
    parent = maya_main_window()
    tool = ArnoldLookDevTools(parent=parent)
    tool.move(520, 226)  # Standard position
    tool.show()
    return tool


# Auto-executable line
if __name__ == "__main__":
    show_ui()

# ── Callable entry point ──────────────────────────────────────────────────
show = show_ui  # alias — call: import ab_arnoldLookDev_v01; ab_arnoldLookDev_v01.show()
