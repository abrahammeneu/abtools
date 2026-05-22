#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_arnoldRenderStats_v01.py  (was ab_ArnoldRenderStats)
"""
Arnold Render Stats Manager
============================

A compact tool to batch-edit Arnold render stats and subdivision settings 
for multiple selected objects.

This tool provides an elegant interface to manage Arnold visibility, render
settings, and subdivision across multiple objects simultaneously, showing 
mixed states when values differ across selection.

Features:
    * Batch edit Arnold render stats for multiple objects
    * Control subdivision type (none, catclark, linear) and iterations
    * Visual feedback for mixed states (tri-state checkboxes, colored controls)
    * Enable/Disable all buttons for render stats
    * Real-time selection updates
    * Viewport message feedback
    * Compact, elegant UI

Usage:
    1. Select one or more objects with Arnold attributes
    2. Toggle render stats on/off
    3. Set subdivision type and iterations
    4. Changes apply immediately to all selected objects

Requirements:
    * Maya 2017+ (for PySide2 support)
    * Arnold for Maya (mtoa)

Notes:
    Script created by ameneu and Claude Sonnet 4.5
    Date: 2025-01-29
    Version: n01_001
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
        print(f"Arnold Render Stats: {message}")


class ArnoldRenderStatsManager(_AbClickAway, QtWidgets.QWidget):
    """
    Arnold Render Stats Manager UI.
    
    Provides batch editing capabilities for Arnold render stats across
    multiple selected objects with visual feedback for mixed states.
    """
    
    # Arnold render stats attributes (attribute_name, display_label)
    ARNOLD_STATS = [
        ('aiOpaque', 'Opaque'),
        ('aiMatte', 'Matte'),
        ('primaryVisibility', 'Primary Visibility'),
        ('castsShadows', 'Casts Shadows'),
        ('aiVisibleInDiffuseReflection', 'Diffuse Reflection'),
        ('aiVisibleInSpecularReflection', 'Specular Reflection'),
        ('aiVisibleInDiffuseTransmission', 'Diffuse Transmission'),
        ('aiVisibleInSpecularTransmission', 'Specular Transmission'),
        ('aiVisibleInVolume', 'Volume'),
        ('aiSelfShadows', 'Self Shadows')
    ]
    
    # Subdivision types mapping
    SUBDIV_TYPES = {
        'none': 0,
        'catclark': 1,
        'linear': 2
    }
    SUBDIV_TYPE_NAMES = ['none', 'catclark', 'linear']
    
    def __init__(self, parent=None):
        """Initialize the Arnold Render Stats Manager."""
        super(ArnoldRenderStatsManager, self).__init__(parent or maya_main_window())
        
        # Window properties
        self.window_title = "Arnold Render Stats"
        self.setWindowTitle(self.window_title)
        self.setWindowFlags(QtCore.Qt.FramelessWindowHint | QtCore.Qt.Window)
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        
        # Drag functionality
        self._drag_pos = None
        self.setFixedSize(280, 560)  # Increased height for subdivision section
        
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
        
        # Store checkbox references
        self.stat_checkboxes = {}
        
        # Store subdivision control references
        self.subdiv_type_combo = None
        self.subdiv_iterations_spin = None
        
        # Selection changed callback
        self.selection_callback = None
        
        self.build_ui()
        self._setup_selection_callback()
        self._update_ui_from_selection()
    
    def build_ui(self):
        """Create the main user interface."""
        self._update_styles()
        
        main_layout = QtWidgets.QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # Create header
        self._create_header(main_layout)
        
        # Create scrollable content area
        scroll_area = QtWidgets.QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        scroll_area.setStyleSheet(f"""
            QScrollArea {{
                border: none;
                background-color: {self.colors['bg_primary']};
            }}
            QScrollBar:vertical {{
                background-color: {self.colors['bg_primary']};
                width: 12px;
                border-radius: 6px;
            }}
            QScrollBar::handle:vertical {{
                background-color: {self.colors['bg_secondary']};
                border-radius: 6px;
                min-height: 20px;
            }}
            QScrollBar::handle:vertical:hover {{
                background-color: #555555;
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0px;
            }}
        """)
        
        # Content widget inside scroll area
        content_widget = QtWidgets.QWidget()
        content_layout = QtWidgets.QVBoxLayout(content_widget)
        content_layout.setContentsMargins(8, 8, 8, 8)
        content_layout.setSpacing(6)
        
        # Create render stats controls
        self._create_render_stats_section(content_layout)
        
        # Add separator
        separator = QtWidgets.QFrame()
        separator.setFrameShape(QtWidgets.QFrame.HLine)
        separator.setStyleSheet(f"background-color: {self.colors['bg_secondary']};")
        separator.setFixedHeight(2)
        content_layout.addWidget(separator)
        
        # Create subdivision controls
        self._create_subdivision_section(content_layout)
        
        # Add stretch at bottom
        content_layout.addStretch()
        
        scroll_area.setWidget(content_widget)
        main_layout.addWidget(scroll_area)
        
        # Create bottom buttons
        self._create_bottom_buttons(main_layout)
    
    def _update_styles(self):
        """Update styles with current font size and dark theme."""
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
                padding: 4px 8px;
                font-weight: bold;
                border: 1px solid {self.colors['bg_secondary']};
                font-size: {self.base_font_size - 2}px;
            }}
            
            QPushButton:hover {{
                border: 1px solid {self.colors['accent']};
            }}
            
            QCheckBox {{
                color: {self.colors['text']};
                font-size: {self.base_font_size - 1}px;
                spacing: 6px;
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
            
            QCheckBox::indicator:indeterminate {{
                background-color: {self.colors['warning']};
                border: 2px solid {self.colors['warning']};
            }}
            
            QComboBox {{
                background-color: {self.colors['bg_secondary']};
                border: 1px solid #2B2B2B;
                border-radius: 3px;
                padding: 4px 8px;
                font-size: {self.base_font_size - 1}px;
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
                border-top: 6px solid {self.colors['text']};
            }}
            
            QComboBox QAbstractItemView {{
                background-color: {self.colors['bg_secondary']};
                color: {self.colors['text']};
                selection-background-color: {self.colors['accent']};
                border: 1px solid {self.colors['accent']};
            }}
            
            QSpinBox {{
                background-color: {self.colors['bg_secondary']};
                border: 1px solid #2B2B2B;
                border-radius: 3px;
                padding: 4px 8px;
                font-size: {self.base_font_size - 1}px;
            }}
            
            QSpinBox:hover {{
                border: 1px solid {self.colors['accent']};
            }}
            
            QSpinBox::up-button, QSpinBox::down-button {{
                background-color: {self.colors['bg_primary']};
                border: none;
                width: 16px;
            }}
            
            QSpinBox::up-button:hover, QSpinBox::down-button:hover {{
                background-color: {self.colors['accent']};
            }}
            
            QSpinBox::up-arrow {{
                image: none;
                border-left: 4px solid transparent;
                border-right: 4px solid transparent;
                border-bottom: 5px solid {self.colors['text']};
            }}
            
            QSpinBox::down-arrow {{
                image: none;
                border-left: 4px solid transparent;
                border-right: 4px solid transparent;
                border-top: 5px solid {self.colors['text']};
            }}
            
            QFrame {{
                background-color: {self.colors['bg_secondary']};
                border-radius: 4px;
                border: 1px solid #2B2B2B;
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
        """Create header with title and control buttons."""
        header_widget = QtWidgets.QWidget()
        header_widget.setStyleSheet(f"""
            QWidget {{
                background-color: {self.colors['bg_secondary']};
                border-top-left-radius: 8px;
                border-top-right-radius: 8px;
                border-bottom-left-radius: 0px;
                border-bottom-right-radius: 0px;
            }}
        """)
        
        header_layout = QtWidgets.QHBoxLayout(header_widget)
        header_layout.setContentsMargins(8, 4, 8, 4)
        header_layout.setSpacing(4)
        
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
        
        parent_layout.addWidget(header_widget)
    
    def _create_render_stats_section(self, parent_layout):
        """Create the render stats controls section."""
        # Section label
        section_label = QtWidgets.QLabel("Arnold Visibility & Render Stats")
        section_label.setStyleSheet(f"""
            font-weight: bold;
            font-size: {self.base_font_size}px;
            color: {self.colors['text']};
            padding: 4px 0px;
        """)
        parent_layout.addWidget(section_label)
        
        # Create checkbox for each stat
        for attr, label in self.ARNOLD_STATS:
            self._create_stat_control(parent_layout, attr, label)
    
    def _create_stat_control(self, parent_layout, attr, label):
        """
        Create a control row for a single render stat.
        
        Args:
            parent_layout (QVBoxLayout): Parent layout
            attr (str): Attribute name
            label (str): Display label
        """
        # Container frame
        row_frame = QtWidgets.QFrame()
        row_frame.setStyleSheet(f"""
            QFrame {{
                background-color: {self.colors['bg_secondary']};
                border-radius: 4px;
                padding: 2px;
            }}
        """)
        
        row_layout = QtWidgets.QHBoxLayout(row_frame)
        row_layout.setContentsMargins(6, 4, 6, 4)
        row_layout.setSpacing(6)
        
        # Checkbox
        checkbox = QtWidgets.QCheckBox(label)
        checkbox.setTristate(True)  # Allow indeterminate state
        checkbox.stateChanged.connect(
            lambda state, a=attr: self._on_stat_changed(a, state)
        )
        
        # Store reference
        self.stat_checkboxes[attr] = checkbox
        
        row_layout.addWidget(checkbox)
        row_layout.addStretch()
        
        parent_layout.addWidget(row_frame)
    
    def _create_subdivision_section(self, parent_layout):
        """Create the subdivision controls section."""
        # Section label
        section_label = QtWidgets.QLabel("Subdivision")
        section_label.setStyleSheet(f"""
            font-weight: bold;
            font-size: {self.base_font_size}px;
            color: {self.colors['text']};
            padding: 4px 0px;
        """)
        parent_layout.addWidget(section_label)
        
        # Container frame for subdivision controls
        subdiv_frame = QtWidgets.QFrame()
        subdiv_frame.setStyleSheet(f"""
            QFrame {{
                background-color: {self.colors['bg_secondary']};
                border-radius: 4px;
                padding: 6px;
            }}
        """)
        
        subdiv_layout = QtWidgets.QVBoxLayout(subdiv_frame)
        subdiv_layout.setContentsMargins(6, 6, 6, 6)
        subdiv_layout.setSpacing(8)
        
        # Subdivision Type row
        type_row = QtWidgets.QHBoxLayout()
        type_row.setSpacing(8)
        
        type_label = QtWidgets.QLabel("Type:")
        type_label.setFixedWidth(80)
        type_label.setStyleSheet(f"font-size: {self.base_font_size - 1}px;")
        
        self.subdiv_type_combo = QtWidgets.QComboBox()
        self.subdiv_type_combo.addItems(['none', 'catclark', 'linear'])
        self.subdiv_type_combo.setFixedHeight(26)
        self.subdiv_type_combo.currentTextChanged.connect(self._on_subdiv_type_changed)
        
        type_row.addWidget(type_label)
        type_row.addWidget(self.subdiv_type_combo)
        
        # Subdivision Iterations row
        iterations_row = QtWidgets.QHBoxLayout()
        iterations_row.setSpacing(8)
        
        iterations_label = QtWidgets.QLabel("Iterations:")
        iterations_label.setFixedWidth(80)
        iterations_label.setStyleSheet(f"font-size: {self.base_font_size - 1}px;")
        
        self.subdiv_iterations_spin = QtWidgets.QSpinBox()
        self.subdiv_iterations_spin.setMinimum(0)
        self.subdiv_iterations_spin.setMaximum(10)
        self.subdiv_iterations_spin.setValue(0)
        self.subdiv_iterations_spin.setFixedHeight(26)
        self.subdiv_iterations_spin.valueChanged.connect(self._on_subdiv_iterations_changed)
        
        iterations_row.addWidget(iterations_label)
        iterations_row.addWidget(self.subdiv_iterations_spin)
        
        subdiv_layout.addLayout(type_row)
        subdiv_layout.addLayout(iterations_row)
        
        parent_layout.addWidget(subdiv_frame)
    
    def _create_bottom_buttons(self, parent_layout):
        """Create bottom action buttons."""
        button_widget = QtWidgets.QWidget()
        button_widget.setStyleSheet(f"""
            QWidget {{
                background-color: {self.colors['bg_secondary']};
                border-bottom-left-radius: 8px;
                border-bottom-right-radius: 8px;
            }}
        """)
        
        button_layout = QtWidgets.QHBoxLayout(button_widget)
        button_layout.setContentsMargins(8, 6, 8, 6)
        button_layout.setSpacing(6)
        
        # Enable All button
        enable_all_btn = QtWidgets.QPushButton("Enable All")
        enable_all_btn.setFixedHeight(28)
        enable_all_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['success']};
                color: white;
                font-size: {self.base_font_size - 1}px;
            }}
            QPushButton:hover {{
                background-color: #3DBD73;
            }}
        """)
        enable_all_btn.clicked.connect(lambda: self._set_all_stats(True))
        
        # Disable All button
        disable_all_btn = QtWidgets.QPushButton("Disable All")
        disable_all_btn.setFixedHeight(28)
        disable_all_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['danger']};
                color: white;
                font-size: {self.base_font_size - 1}px;
            }}
            QPushButton:hover {{
                background-color: #E65959;
            }}
        """)
        disable_all_btn.clicked.connect(lambda: self._set_all_stats(False))
        
        # Refresh button
        refresh_btn = QtWidgets.QPushButton("↻")
        refresh_btn.setFixedSize(28, 28)
        refresh_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['accent']};
                color: white;
                font-size: 16px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {self.colors['accent_hover']};
            }}
        """)
        refresh_btn.clicked.connect(self._update_ui_from_selection)
        refresh_btn.setToolTip("Refresh from selection")
        
        button_layout.addWidget(enable_all_btn)
        button_layout.addWidget(disable_all_btn)
        button_layout.addWidget(refresh_btn)
        
        parent_layout.addWidget(button_widget)
    
    def _setup_selection_callback(self):
        """Setup Maya selection changed callback."""
        try:
            import maya.OpenMaya as om
            self.selection_callback = om.MEventMessage.addEventCallback(
                'SelectionChanged', 
                lambda *args: self._update_ui_from_selection()
            )
        except Exception as e:
            print(f"Could not setup selection callback: {e}")
    
    def _update_ui_from_selection(self):
        """Update UI checkboxes based on current selection."""
        selection = cmds.ls(selection=True, long=True)
        
        if not selection:
            # No selection - set all to unchecked/default
            for checkbox in self.stat_checkboxes.values():
                checkbox.blockSignals(True)
                checkbox.setCheckState(QtCore.Qt.Unchecked)
                checkbox.blockSignals(False)
            
            # Reset subdivision controls
            self.subdiv_type_combo.blockSignals(True)
            self.subdiv_type_combo.setCurrentText('none')
            self.subdiv_type_combo.blockSignals(False)
            
            self.subdiv_iterations_spin.blockSignals(True)
            self.subdiv_iterations_spin.setValue(0)
            self.subdiv_iterations_spin.blockSignals(False)
            return
        
        # Check each attribute across all selected objects
        for attr, checkbox in self.stat_checkboxes.items():
            states = []
            
            for obj in selection:
                # Get shape node if transform
                shapes = cmds.listRelatives(obj, shapes=True, fullPath=True) or []
                target = shapes[0] if shapes else obj
                
                # Check if attribute exists
                if cmds.attributeQuery(attr, node=target, exists=True):
                    try:
                        value = cmds.getAttr(f"{target}.{attr}")
                        states.append(bool(value))
                    except:
                        pass
            
            # Determine checkbox state
            checkbox.blockSignals(True)
            
            if not states:
                # No valid attributes found
                checkbox.setCheckState(QtCore.Qt.Unchecked)
            elif all(states):
                # All enabled
                checkbox.setCheckState(QtCore.Qt.Checked)
            elif any(states):
                # Mixed state
                checkbox.setCheckState(QtCore.Qt.PartiallyChecked)
            else:
                # All disabled
                checkbox.setCheckState(QtCore.Qt.Unchecked)
            
            checkbox.blockSignals(False)
        
        # Update subdivision controls
        self._update_subdivision_controls(selection)
    
    def _on_stat_changed(self, attr, state):
        """
        Handle checkbox state change.
        
        Args:
            attr (str): Attribute name
            state (int): Qt.CheckState value
        """
        selection = cmds.ls(selection=True, long=True)
        
        if not selection:
            show_viewport_message("No objects selected")
            return
        
        # Convert Qt state to boolean
        if state == QtCore.Qt.PartiallyChecked:
            # If clicking on mixed state, enable all
            value = True
        else:
            value = (state == QtCore.Qt.Checked)
        
        # Apply to all selected objects
        applied_count = 0
        for obj in selection:
            # Get shape node if transform
            shapes = cmds.listRelatives(obj, shapes=True, fullPath=True) or []
            target = shapes[0] if shapes else obj
            
            # Set attribute if it exists
            if cmds.attributeQuery(attr, node=target, exists=True):
                try:
                    cmds.setAttr(f"{target}.{attr}", value)
                    applied_count += 1
                except Exception as e:
                    print(f"Could not set {attr} on {target}: {e}")
        
        if applied_count > 0:
            state_text = "enabled" if value else "disabled"
            attr_label = dict(self.ARNOLD_STATS).get(attr, attr)
            show_viewport_message(f"{attr_label} {state_text} on {applied_count} object(s)")
    
    def _update_subdivision_controls(self, selection):
        """
        Update subdivision controls based on selection.
        
        Args:
            selection (list): List of selected objects
        """
        subdiv_types = []
        subdiv_iterations = []
        
        for obj in selection:
            # Get shape node if transform
            shapes = cmds.listRelatives(obj, shapes=True, fullPath=True) or []
            target = shapes[0] if shapes else obj
            
            # Get subdivision type
            if cmds.attributeQuery('aiSubdivType', node=target, exists=True):
                try:
                    type_value = cmds.getAttr(f"{target}.aiSubdivType")
                    subdiv_types.append(type_value)
                except:
                    pass
            
            # Get subdivision iterations
            if cmds.attributeQuery('aiSubdivIterations', node=target, exists=True):
                try:
                    iterations_value = cmds.getAttr(f"{target}.aiSubdivIterations")
                    subdiv_iterations.append(iterations_value)
                except:
                    pass
        
        # Update subdivision type combo
        self.subdiv_type_combo.blockSignals(True)
        if subdiv_types:
            # Get most common type
            most_common_type = max(set(subdiv_types), key=subdiv_types.count)
            type_name = self.SUBDIV_TYPE_NAMES[most_common_type]
            self.subdiv_type_combo.setCurrentText(type_name)
            
            # Visual feedback for mixed types
            if len(set(subdiv_types)) > 1:
                self.subdiv_type_combo.setStyleSheet(f"""
                    QComboBox {{
                        background-color: {self.colors['warning']};
                        border: 1px solid {self.colors['warning']};
                    }}
                """)
            else:
                self.subdiv_type_combo.setStyleSheet("")
        else:
            self.subdiv_type_combo.setCurrentText('none')
        self.subdiv_type_combo.blockSignals(False)
        
        # Update subdivision iterations spin
        self.subdiv_iterations_spin.blockSignals(True)
        if subdiv_iterations:
            # Get most common iteration value
            most_common_iterations = max(set(subdiv_iterations), key=subdiv_iterations.count)
            self.subdiv_iterations_spin.setValue(most_common_iterations)
            
            # Visual feedback for mixed iterations
            if len(set(subdiv_iterations)) > 1:
                self.subdiv_iterations_spin.setStyleSheet(f"""
                    QSpinBox {{
                        background-color: {self.colors['warning']};
                        border: 1px solid {self.colors['warning']};
                    }}
                """)
            else:
                self.subdiv_iterations_spin.setStyleSheet("")
        else:
            self.subdiv_iterations_spin.setValue(0)
        self.subdiv_iterations_spin.blockSignals(False)
    
    def _on_subdiv_type_changed(self, type_name):
        """
        Handle subdivision type change.
        
        Args:
            type_name (str): Subdivision type name ('none', 'catclark', 'linear')
        """
        selection = cmds.ls(selection=True, long=True)
        
        if not selection:
            show_viewport_message("No objects selected")
            return
        
        type_value = self.SUBDIV_TYPES.get(type_name, 0)
        applied_count = 0
        
        for obj in selection:
            # Get shape node if transform
            shapes = cmds.listRelatives(obj, shapes=True, fullPath=True) or []
            target = shapes[0] if shapes else obj
            
            # Set subdivision type
            if cmds.attributeQuery('aiSubdivType', node=target, exists=True):
                try:
                    cmds.setAttr(f"{target}.aiSubdivType", type_value)
                    applied_count += 1
                except Exception as e:
                    print(f"Could not set aiSubdivType on {target}: {e}")
        
        if applied_count > 0:
            show_viewport_message(f"Subdivision type set to '{type_name}' on {applied_count} object(s)")
            # Clear mixed state styling
            self.subdiv_type_combo.setStyleSheet("")
    
    def _on_subdiv_iterations_changed(self, iterations):
        """
        Handle subdivision iterations change.
        
        Args:
            iterations (int): Number of subdivision iterations
        """
        selection = cmds.ls(selection=True, long=True)
        
        if not selection:
            show_viewport_message("No objects selected")
            return
        
        applied_count = 0
        
        for obj in selection:
            # Get shape node if transform
            shapes = cmds.listRelatives(obj, shapes=True, fullPath=True) or []
            target = shapes[0] if shapes else obj
            
            # Set subdivision iterations
            if cmds.attributeQuery('aiSubdivIterations', node=target, exists=True):
                try:
                    cmds.setAttr(f"{target}.aiSubdivIterations", iterations)
                    applied_count += 1
                except Exception as e:
                    print(f"Could not set aiSubdivIterations on {target}: {e}")
        
        if applied_count > 0:
            show_viewport_message(f"Subdivision iterations set to {iterations} on {applied_count} object(s)")
            # Clear mixed state styling
            self.subdiv_iterations_spin.setStyleSheet("")
    
    def _set_all_stats(self, value):
        """
        Set all render stats to the same value.
        
        Args:
            value (bool): True to enable, False to disable
        """
        selection = cmds.ls(selection=True, long=True)
        
        if not selection:
            show_viewport_message("No objects selected")
            return
        
        applied_count = 0
        
        for obj in selection:
            # Get shape node if transform
            shapes = cmds.listRelatives(obj, shapes=True, fullPath=True) or []
            target = shapes[0] if shapes else obj
            
            # Set all attributes
            for attr, _ in self.ARNOLD_STATS:
                if cmds.attributeQuery(attr, node=target, exists=True):
                    try:
                        cmds.setAttr(f"{target}.{attr}", value)
                    except Exception as e:
                        print(f"Could not set {attr} on {target}: {e}")
            
            applied_count += 1
        
        # Update UI
        self._update_ui_from_selection()
        
        state_text = "enabled" if value else "disabled"
        show_viewport_message(f"All render stats {state_text} on {applied_count} object(s)")
    
    def _show_help(self):
        """Show help dialog."""
        help_dialog = QtWidgets.QDialog()
        help_dialog.setWindowTitle("Help")
        help_dialog.setFixedSize(400, 380)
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
<b>Arnold Render Stats Manager</b><br><br>
<b>What this script does:</b><br>
Batch-edit Arnold visibility, render stats, and subdivision settings for 
multiple selected objects simultaneously. Changes apply to all selected 
objects at once, with visual feedback for mixed states.<br><br>
<b>How it works:</b><br>
• Select one or more objects with Arnold attributes<br>
• Toggle checkboxes to enable/disable render stats<br>
• Set subdivision type and iterations for all objects<br>
• Orange/yellow color indicates mixed states across selection<br>
• Use "Enable All" / "Disable All" for quick render stats setup<br>
• Changes apply immediately to all selected objects<br>
• UI updates automatically when selection changes<br><br>
<b>Render Stats:</b><br>
• <b>Opaque/Matte:</b> Object opacity and matte rendering<br>
• <b>Primary Visibility:</b> Object visibility in camera<br>
• <b>Casts Shadows:</b> Whether object casts shadows<br>
• <b>Diffuse/Specular Reflection:</b> Reflection visibility<br>
• <b>Diffuse/Specular Transmission:</b> Refraction visibility<br>
• <b>Volume:</b> Volume scattering visibility<br>
• <b>Self Shadows:</b> Object casts shadows on itself<br><br>
<b>Subdivision:</b><br>
• <b>Type:</b> none, catclark (smooth), or linear subdivision<br>
• <b>Iterations:</b> Number of subdivision levels (0-10)<br>
• Higher iterations = smoother but slower to render<br><br>
<i>Created by ameneu and AI<br>
January 2025 - v.n01_001</i>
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
    
    def closeEvent(self, event):
        """Clean up callback when closing."""
        if self.selection_callback:
            try:
                import maya.OpenMaya as om
                om.MMessage.removeCallback(self.selection_callback)
            except:
                pass
        event.accept()


def show_ui():
    """
    Convenience function to show the Arnold Render Stats Manager.
    
    Returns:
        ArnoldRenderStatsManager: The UI instance
    """
    global arnold_render_stats_ui
    try:
        arnold_render_stats_ui.close()
    except:
        pass
    
    arnold_render_stats_ui = ArnoldRenderStatsManager()
    arnold_render_stats_ui.move(520, 226)  # Standard position
    arnold_render_stats_ui.show()
    return arnold_render_stats_ui


# Auto-executable line
if __name__ == "__main__":
    show_ui()

# ── Callable entry point ──────────────────────────────────────────────────
show = show_ui  # alias — call: import ab_arnoldRenderStats_v01; ab_arnoldRenderStats_v01.show()
