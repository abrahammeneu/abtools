#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_creaseMaster_v01.py  (was ab_CreaseMaster)
"""
Crease Master
=============
A comprehensive tool for managing creases and hard edges in Maya.
This script provides an intuitive interface for working with edge creases
and hard/soft edges, including the ability to convert them to bevels with adjustable parameters.
Features:
    * Crease selected edges with customizable values
    * Launch Maya's native crease tool
    * Un-crease edges
    * Display and select creased edges
    * Remove all creases from mesh
    * Harden/soften edges
    * Display and select hard edges
    * Convert creased edges to bevels
    * Convert hard edges to bevels with auto-smooth
    * Adjust parameters for recently created bevel using sliders and spinboxes
Usage:
    Run the script in Maya's Script Editor or save as .py file and import.
    The tool will appear at position X:520, Y:226.
Requirements:
    * Maya 2017+ (for PySide2 support)
    * PySide2 (included with Maya)
Examples:
    .. code-block:: python
       
        import crease_master
        crease_master.show_ui()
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
        print(f"Crease Master: {message}")
class CreaseMaster(_AbClickAway, QtWidgets.QWidget):
    """
    Crease Master - Tool for managing creases and hard edges.
   
    A comprehensive interface for working with edge creases and hard/soft edges,
    with the ability to convert them to bevels.
    """
   
    def __init__(self, parent=None):
        """Initialize the Crease Master tool."""
        super(CreaseMaster, self).__init__(parent or maya_main_window())
       
        # Window properties
        self.window_title = "Crease Master"
        self.setWindowTitle(self.window_title)
        self.setWindowFlags(QtCore.Qt.FramelessWindowHint | QtCore.Qt.Window)
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)
       
        # Drag functionality
        self._drag_pos = None
        self.setFixedSize(300, 550)
       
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
       
        # Default crease value
        self.crease_value = 1.0
       
        # Hard edge display state
        self.hard_edge_display = False
       
        # Last bevel node
        self.last_bevel_node = None
       
        self.build_ui()
       
        # Set window position
        self.move(520, 226)
   
    def build_ui(self):
        """Create the main user interface."""
        self._update_styles()
       
        main_layout = QtWidgets.QVBoxLayout(self)
        main_layout.setContentsMargins(8, 8, 8, 8)
        main_layout.setSpacing(6)
       
        # Create header
        self._create_header(main_layout)
       
        # Create crease section
        self._create_crease_section(main_layout)
       
        # Create hard edge section
        self._create_hard_edge_section(main_layout)
       
        # Create bevel conversion section
        self._create_bevel_section(main_layout)
       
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
           
            QDoubleSpinBox, QSpinBox {{
                background-color: {self.colors['bg_primary']};
                color: {self.colors['text']};
                border: 1px solid {self.colors['text_muted']};
                border-radius: 4px;
                padding: 2px;
                min-width: 50px;
            }}
           
            QSlider::groove:horizontal {{
                border: 1px solid {self.colors['text_muted']};
                height: 6px;
                background: {self.colors['bg_primary']};
                border-radius: 3px;
            }}
           
            QSlider::handle:horizontal {{
                background: {self.colors['accent']};
                border: 1px solid {self.colors['accent_hover']};
                width: 14px;
                height: 14px;
                margin: -4px 0;
                border-radius: 7px;
            }}
           
            QSlider::handle:horizontal:hover {{
                background: {self.colors['accent_hover']};
            }}
           
            QCheckBox {{
                spacing: 5px;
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
                font-size: {self.base_font_size + 2}px;
                font-weight: bold;
                color: {self.colors['text']};
            }}
        """)
       
        # Help button
        help_btn = QtWidgets.QPushButton("?")
        help_btn.setFixedSize(22, 22)
        help_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['accent']};
                color: white;
                border-radius: 11px;
                font-size: {self.base_font_size}px;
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
        close_btn.setFixedSize(22, 22)
        close_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['danger']};
                color: white;
                border-radius: 11px;
                font-size: {self.base_font_size + 2}px;
                padding: 0px;
                border: none;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: #B86B6B;
            }}
        """)
        close_btn.clicked.connect(self.close)
        close_btn.setToolTip("Close")
       
        header_layout.addWidget(title_label)
        header_layout.addStretch()
        header_layout.addWidget(help_btn)
        header_layout.addWidget(close_btn)
       
        parent_layout.addLayout(header_layout)
   
    def _create_crease_section(self, parent_layout):
        """Create the crease management section."""
        # Section frame
        crease_frame = QtWidgets.QFrame()
        crease_layout = QtWidgets.QVBoxLayout(crease_frame)
        crease_layout.setContentsMargins(8, 8, 8, 8)
        crease_layout.setSpacing(4)
       
        # Section title
        title_label = QtWidgets.QLabel("Crease Controls")
        title_label.setStyleSheet(f"font-weight: bold; font-size: {self.base_font_size}px;")
        crease_layout.addWidget(title_label)
       
        # Row 1: Crease and Crease Tool
        row1 = QtWidgets.QHBoxLayout()
        row1.setSpacing(4)
       
        crease_btn = QtWidgets.QPushButton("Crease")
        crease_btn.setFixedHeight(28)
        crease_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['success']};
                color: white;
                font-size: {self.base_font_size}px;
            }}
            QPushButton:hover {{
                background-color: #6FCF6F;
            }}
        """)
        crease_btn.clicked.connect(self._crease_edges)
        crease_btn.setToolTip("Crease selected edges")
       
        crease_tool_btn = QtWidgets.QPushButton("Crease Tool")
        crease_tool_btn.setFixedHeight(28)
        crease_tool_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['accent']};
                color: white;
                font-size: {self.base_font_size}px;
            }}
            QPushButton:hover {{
                background-color: {self.colors['accent_hover']};
            }}
        """)
        crease_tool_btn.clicked.connect(self._launch_crease_tool)
        crease_tool_btn.setToolTip("Launch Maya's crease tool")
       
        row1.addWidget(crease_btn)
        row1.addWidget(crease_tool_btn)
       
        # Row 2: Un-crease and Display Crease
        row2 = QtWidgets.QHBoxLayout()
        row2.setSpacing(4)
       
        uncrease_btn = QtWidgets.QPushButton("Un-crease")
        uncrease_btn.setFixedHeight(28)
        uncrease_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['warning']};
                color: white;
                font-size: {self.base_font_size}px;
            }}
            QPushButton:hover {{
                background-color: #F5B760;
            }}
        """)
        uncrease_btn.clicked.connect(self._uncrease_edges)
        uncrease_btn.setToolTip("Remove creases from selected edges")
       
        display_crease_btn = QtWidgets.QPushButton("Display Crease")
        display_crease_btn.setFixedHeight(28)
        display_crease_btn.clicked.connect(self._toggle_crease_display)
        display_crease_btn.setToolTip("Toggle crease edge display")
       
        row2.addWidget(uncrease_btn)
        row2.addWidget(display_crease_btn)
       
        # Row 3: Select Creased Edges and Remove All
        row3 = QtWidgets.QHBoxLayout()
        row3.setSpacing(4)
       
        select_creased_btn = QtWidgets.QPushButton("Select Creased")
        select_creased_btn.setFixedHeight(28)
        select_creased_btn.clicked.connect(self._select_creased_edges)
        select_creased_btn.setToolTip("Select all creased edges on mesh")
       
        remove_all_crease_btn = QtWidgets.QPushButton("Remove All")
        remove_all_crease_btn.setFixedHeight(28)
        remove_all_crease_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['danger']};
                color: white;
                font-size: {self.base_font_size}px;
            }}
            QPushButton:hover {{
                background-color: #E56565;
            }}
        """)
        remove_all_crease_btn.clicked.connect(self._remove_all_creases)
        remove_all_crease_btn.setToolTip("Remove all creases from mesh")
       
        row3.addWidget(select_creased_btn)
        row3.addWidget(remove_all_crease_btn)
       
        crease_layout.addLayout(row1)
        crease_layout.addLayout(row2)
        crease_layout.addLayout(row3)
       
        parent_layout.addWidget(crease_frame)
   
    def _create_hard_edge_section(self, parent_layout):
        """Create the hard edge management section."""
        # Section frame
        hard_edge_frame = QtWidgets.QFrame()
        hard_edge_layout = QtWidgets.QVBoxLayout(hard_edge_frame)
        hard_edge_layout.setContentsMargins(8, 8, 8, 8)
        hard_edge_layout.setSpacing(4)
       
        # Section title
        title_label = QtWidgets.QLabel("Hard Edge Controls")
        title_label.setStyleSheet(f"font-weight: bold; font-size: {self.base_font_size}px;")
        hard_edge_layout.addWidget(title_label)
       
        # Row 1: Harden and Unharden
        row1 = QtWidgets.QHBoxLayout()
        row1.setSpacing(4)
       
        harden_btn = QtWidgets.QPushButton("Harden")
        harden_btn.setFixedHeight(28)
        harden_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['success']};
                color: white;
                font-size: {self.base_font_size}px;
            }}
            QPushButton:hover {{
                background-color: #6FCF6F;
            }}
        """)
        harden_btn.clicked.connect(self._harden_edges)
        harden_btn.setToolTip("Harden selected edges")
       
        unharden_btn = QtWidgets.QPushButton("Unharden")
        unharden_btn.setFixedHeight(28)
        unharden_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['warning']};
                color: white;
                font-size: {self.base_font_size}px;
            }}
            QPushButton:hover {{
                background-color: #F5B760;
            }}
        """)
        unharden_btn.clicked.connect(self._unharden_edges)
        unharden_btn.setToolTip("Soften selected edges")
       
        row1.addWidget(harden_btn)
        row1.addWidget(unharden_btn)
       
        # Row 2: Show Hard and Select Hard Edges
        row2 = QtWidgets.QHBoxLayout()
        row2.setSpacing(4)
       
        self.show_hard_btn = QtWidgets.QPushButton("Show Hard: OFF")
        self.show_hard_btn.setFixedHeight(28)
        self.show_hard_btn.clicked.connect(self._toggle_hard_edge_display)
        self.show_hard_btn.setToolTip("Toggle hard edge display")
       
        select_hard_btn = QtWidgets.QPushButton("Select Hard")
        select_hard_btn.setFixedHeight(28)
        select_hard_btn.clicked.connect(self._select_hard_edges)
        select_hard_btn.setToolTip("Select all hard edges on mesh")
       
        row2.addWidget(self.show_hard_btn)
        row2.addWidget(select_hard_btn)
       
        # Row 3: Remove All
        row3 = QtWidgets.QHBoxLayout()
        row3.setSpacing(4)
       
        remove_all_hard_btn = QtWidgets.QPushButton("Remove All (Smooth All)")
        remove_all_hard_btn.setFixedHeight(28)
        remove_all_hard_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['danger']};
                color: white;
                font-size: {self.base_font_size}px;
            }}
            QPushButton:hover {{
                background-color: #E56565;
            }}
        """)
        remove_all_hard_btn.clicked.connect(self._remove_all_hard_edges)
        remove_all_hard_btn.setToolTip("Smooth all edges on mesh")
       
        row3.addWidget(remove_all_hard_btn)
       
        hard_edge_layout.addLayout(row1)
        hard_edge_layout.addLayout(row2)
        hard_edge_layout.addLayout(row3)
       
        parent_layout.addWidget(hard_edge_frame)
   
    def _create_bevel_section(self, parent_layout):
        """Create the bevel conversion section."""
        # Section frame
        bevel_frame = QtWidgets.QFrame()
        bevel_layout = QtWidgets.QVBoxLayout(bevel_frame)
        bevel_layout.setContentsMargins(8, 8, 8, 8)
        bevel_layout.setSpacing(4)
       
        # Section title
        title_label = QtWidgets.QLabel("Bevel Conversion")
        title_label.setStyleSheet(f"font-weight: bold; font-size: {self.base_font_size}px;")
        bevel_layout.addWidget(title_label)
       
        # Fraction
        fraction_layout = QtWidgets.QHBoxLayout()
        fraction_label = QtWidgets.QLabel("Fraction:")
        self.fraction_spin = QtWidgets.QDoubleSpinBox()
        self.fraction_spin.setRange(0.001, 1.0)
        self.fraction_spin.setSingleStep(0.01)
        self.fraction_spin.setValue(0.1)
        self.fraction_spin.setDecimals(3)
        self.fraction_slider = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self.fraction_slider.setRange(1, 1000)
        self.fraction_slider.setValue(100)
        fraction_layout.addWidget(fraction_label)
        fraction_layout.addWidget(self.fraction_spin)
        fraction_layout.addWidget(self.fraction_slider)
        bevel_layout.addLayout(fraction_layout)
       
        # Segments
        segments_layout = QtWidgets.QHBoxLayout()
        segments_label = QtWidgets.QLabel("Segments:")
        self.segments_spin = QtWidgets.QSpinBox()
        self.segments_spin.setRange(1, 20)
        self.segments_spin.setValue(2)
        self.segments_slider = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self.segments_slider.setRange(1, 20)
        self.segments_slider.setValue(2)
        segments_layout.addWidget(segments_label)
        segments_layout.addWidget(self.segments_spin)
        segments_layout.addWidget(self.segments_slider)
        bevel_layout.addLayout(segments_layout)
       
        # Chamfer
        chamfer_layout = QtWidgets.QHBoxLayout()
        chamfer_label = QtWidgets.QLabel("Chamfer:")
        self.chamfer_check = QtWidgets.QCheckBox()
        self.chamfer_check.setChecked(True)
        chamfer_layout.addWidget(chamfer_label)
        chamfer_layout.addWidget(self.chamfer_check)
        chamfer_layout.addStretch()
        bevel_layout.addLayout(chamfer_layout)
       
        # Connect signals for real-time updates
        self.fraction_spin.valueChanged.connect(self._update_fraction_slider)
        self.fraction_slider.valueChanged.connect(self._update_fraction_spin)
        self.segments_spin.valueChanged.connect(self._update_segments_slider)
        self.segments_slider.valueChanged.connect(self._update_segments_spin)
        self.chamfer_check.stateChanged.connect(self._update_bevel)
       
        # Bevel from creased button
        bevel_from_crease_btn = QtWidgets.QPushButton("Create Bevel from Creased")
        bevel_from_crease_btn.setFixedHeight(32)
        bevel_from_crease_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['accent']};
                color: white;
                font-size: {self.base_font_size}px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {self.colors['accent_hover']};
            }}
        """)
        bevel_from_crease_btn.clicked.connect(self._bevel_from_creased)
        bevel_from_crease_btn.setToolTip("Select creased edges, create bevel, and remove creases")
       
        # Bevel from hard button
        bevel_from_hard_btn = QtWidgets.QPushButton("Create Bevel from Hard")
        bevel_from_hard_btn.setFixedHeight(32)
        bevel_from_hard_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['accent']};
                color: white;
                font-size: {self.base_font_size}px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {self.colors['accent_hover']};
            }}
        """)
        bevel_from_hard_btn.clicked.connect(self._bevel_from_hard)
        bevel_from_hard_btn.setToolTip("Select hard edges, create bevel, smooth all, and open settings")
       
        bevel_layout.addWidget(bevel_from_crease_btn)
        bevel_layout.addWidget(bevel_from_hard_btn)
       
        parent_layout.addWidget(bevel_frame)
   
    def _update_fraction_slider(self, value):
        self.fraction_slider.blockSignals(True)
        self.fraction_slider.setValue(int(value * 1000))
        self.fraction_slider.blockSignals(False)
        self._update_bevel()
   
    def _update_fraction_spin(self, value):
        self.fraction_spin.blockSignals(True)
        self.fraction_spin.setValue(value / 1000.0)
        self.fraction_spin.blockSignals(False)
        self._update_bevel()
   
    def _update_segments_slider(self, value):
        self.segments_slider.blockSignals(True)
        self.segments_slider.setValue(value)
        self.segments_slider.blockSignals(False)
        self._update_bevel()
   
    def _update_segments_spin(self, value):
        self.segments_spin.blockSignals(True)
        self.segments_spin.setValue(value)
        self.segments_spin.blockSignals(False)
        self._update_bevel()
   
    # ========== Crease Functions ==========
   
    def _crease_edges(self):
        """Apply crease to selected edges."""
        selection = cmds.ls(selection=True, flatten=True)
       
        if not selection:
            show_viewport_message("No edges selected")
            return
       
        try:
            cmds.polyCrease(value=self.crease_value)
            show_viewport_message(f"Creased {len(selection)} edge(s)")
        except Exception as e:
            show_viewport_message(f"Error: {str(e)}")
   
    def _launch_crease_tool(self):
        """Launch Maya's native crease tool."""
        try:
            # Create or use existing crease context and activate it
            if not cmds.polyCreaseCtx('polyCreaseContext1', exists=True):
                cmds.polyCreaseCtx('polyCreaseContext1')
            cmds.setToolTo('polyCreaseContext1')
            show_viewport_message("Crease Tool activated")
        except Exception as e:
            show_viewport_message(f"Error launching Crease Tool: {str(e)}")
   
    def _uncrease_edges(self):
        """Remove crease from selected edges."""
        selection = cmds.ls(selection=True, flatten=True)
       
        if not selection:
            show_viewport_message("No edges selected")
            return
       
        try:
            cmds.polyCrease(value=0)
            show_viewport_message(f"Removed crease from {len(selection)} edge(s)")
        except Exception as e:
            show_viewport_message(f"Error: {str(e)}")
   
    def _toggle_crease_display(self):
        """Toggle display of creased edges."""
        try:
            selection = cmds.ls(selection=True, objectsOnly=True)
           
            if not selection:
                show_viewport_message("No mesh selected")
                return
           
            # Toggle crease edge display using polyOptions
            # Query current state
            current_state = cmds.polyOptions(selection[0], query=True, displayCreaseEdge=True)
           
            # Toggle the display
            if current_state and current_state[0]:
                cmds.polyOptions(selection, displayCreaseEdge=False)
                show_viewport_message("Crease display: OFF")
            else:
                cmds.polyOptions(selection, displayCreaseEdge=True)
                show_viewport_message("Crease display: ON")
        except Exception as e:
            show_viewport_message(f"Error: {str(e)}")
   
    def _select_creased_edges(self):
        """Select all creased edges on the mesh."""
        selection = cmds.ls(selection=True, objectsOnly=True)
       
        if not selection:
            show_viewport_message("No mesh selected")
            return
       
        try:
            mesh = selection[0]
           
            # Get all edges on the mesh
            all_edges = cmds.ls(f"{mesh}.e[*]", flatten=True)
           
            # Query crease values
            crease_values = cmds.polyCrease(all_edges, query=True, value=True)
           
            # Find creased edges
            creased_edges = []
            for i, value in enumerate(crease_values):
                if value > 0:
                    creased_edges.append(all_edges[i])
           
            if creased_edges:
                cmds.select(creased_edges, replace=True)
                show_viewport_message(f"Selected {len(creased_edges)} creased edge(s)")
            else:
                show_viewport_message("No creased edges found")
        except Exception as e:
            show_viewport_message(f"Error: {str(e)}")
   
    def _remove_all_creases(self):
        """Remove all creases from the mesh."""
        selection = cmds.ls(selection=True, objectsOnly=True)
       
        if not selection:
            show_viewport_message("No mesh selected")
            return
       
        try:
            mesh = selection[0]
            all_edges = cmds.ls(f"{mesh}.e[*]", flatten=True)
            cmds.polyCrease(all_edges, value=0)
            show_viewport_message(f"Removed all creases from {mesh}")
        except Exception as e:
            show_viewport_message(f"Error: {str(e)}")
   
    # ========== Hard Edge Functions ==========
   
    def _harden_edges(self):
        """Harden selected edges."""
        selection = cmds.ls(selection=True, flatten=True)
       
        if not selection:
            show_viewport_message("No edges selected")
            return
       
        try:
            cmds.polySoftEdge(angle=0)
            show_viewport_message(f"Hardened {len(selection)} edge(s)")
        except Exception as e:
            show_viewport_message(f"Error: {str(e)}")
   
    def _unharden_edges(self):
        """Soften selected edges."""
        selection = cmds.ls(selection=True, flatten=True)
       
        if not selection:
            show_viewport_message("No edges selected")
            return
       
        try:
            cmds.polySoftEdge(angle=180)
            show_viewport_message(f"Softened {len(selection)} edge(s)")
        except Exception as e:
            show_viewport_message(f"Error: {str(e)}")
   
    def _toggle_hard_edge_display(self):
        """Toggle display of hard edges in color."""
        try:
            selection = cmds.ls(selection=True, objectsOnly=True)
           
            if not selection:
                show_viewport_message("No mesh selected")
                return
           
            # Toggle hard edge color display using polyOptions
            self.hard_edge_display = not self.hard_edge_display
           
            if self.hard_edge_display:
                cmds.polyOptions(selection, hardEdgeColor=True)
                state_msg = "ON"
            else:
                cmds.polyOptions(selection, hardEdgeColor=False)
                state_msg = "OFF"
           
            # Update button text
            self.show_hard_btn.setText(f"Show Hard: {state_msg}")
            show_viewport_message(f"Hard edge display: {state_msg}")
        except Exception as e:
            show_viewport_message(f"Error: {str(e)}")
   
    def _select_hard_edges(self):
        """Select all hard edges on the mesh."""
        try:
            # Store original selection
            orig_sel = cmds.ls(selection=True)
           
            if not orig_sel:
                show_viewport_message("No mesh selected")
                return
           
            # Convert to edges if needed
            cmds.ConvertSelectionToEdges()
           
            # Use polySelectConstraint to select hard edges
            cmds.polySelectConstraint(mode=3, type=0x8000, smoothness=1)
           
            # Get the hard edges
            hard_edges = cmds.ls(selection=True, flatten=True)
           
            # Reset constraint
            cmds.polySelectConstraint(mode=0, smoothness=0)
           
            if hard_edges:
                cmds.select(hard_edges, replace=True)
                show_viewport_message(f"Selected {len(hard_edges)} hard edge(s)")
            else:
                show_viewport_message("No hard edges found")
        except Exception as e:
            show_viewport_message(f"Error: {str(e)}")
            cmds.polySelectConstraint(mode=0)
   
    def _remove_all_hard_edges(self):
        """Smooth all edges on the mesh."""
        selection = cmds.ls(selection=True, objectsOnly=True)
       
        if not selection:
            show_viewport_message("No mesh selected")
            return
       
        try:
            mesh = selection[0]
            all_edges = cmds.ls(f"{mesh}.e[*]", flatten=True)
            cmds.polySoftEdge(all_edges, angle=180)
            show_viewport_message(f"Smoothed all edges on {mesh}")
        except Exception as e:
            show_viewport_message(f"Error: {str(e)}")
   
    # ========== Bevel Functions ==========
   
    def _update_bevel(self):
        """Update the last created bevel node with current settings."""
        if not self.last_bevel_node:
            return
       
        try:
            cmds.setAttr(f"{self.last_bevel_node}.fraction", self.fraction_spin.value())
            cmds.setAttr(f"{self.last_bevel_node}.segments", self.segments_spin.value())
            cmds.setAttr(f"{self.last_bevel_node}.chamfer", self.chamfer_check.isChecked())
            # Force update
            cmds.refresh()
        except Exception as e:
            show_viewport_message(f"Error updating bevel: {str(e)}")
   
    def _bevel_from_creased(self):
        """Create bevel from creased edges and remove creases."""
        selection = cmds.ls(selection=True, objectsOnly=True)
       
        if not selection:
            show_viewport_message("No mesh selected")
            return
       
        try:
            mesh = selection[0]
           
            # Get all edges
            all_edges = cmds.ls(f"{mesh}.e[*]", flatten=True)
           
            # Query crease values
            crease_values = cmds.polyCrease(all_edges, query=True, value=True)
           
            # Find creased edges
            creased_edges = []
            for i, value in enumerate(crease_values):
                if value > 0:
                    creased_edges.append(all_edges[i])
           
            if not creased_edges:
                show_viewport_message("No creased edges found")
                return
           
            # Select creased edges
            cmds.select(creased_edges, replace=True)
           
            # Remove all creases
            cmds.polyCrease(all_edges, value=0)
           
            # Create bevel with current UI values on selected edges
            bevel_node = cmds.polyBevel3(
                offsetAsFraction=True,
                fraction=self.fraction_spin.value(),
                segments=self.segments_spin.value(),
                chamfer=self.chamfer_check.isChecked()
            )[0]
           
            self.last_bevel_node = bevel_node
           
            show_viewport_message(f"Bevel created from {len(creased_edges)} edge(s). Adjust using settings.")
               
        except Exception as e:
            show_viewport_message(f"Error: {str(e)}")
   
    def _bevel_from_hard(self):
        """Create bevel from hard edges, smooth all, and activate tool."""
        selection = cmds.ls(selection=True, objectsOnly=True)
       
        if not selection:
            show_viewport_message("No mesh selected")
            return
       
        try:
            mesh = selection[0]
           
            # Select the mesh
            cmds.select(mesh, replace=True)
           
            # Convert to edges
            cmds.ConvertSelectionToEdges()
           
            # Select hard edges using constraint
            cmds.polySelectConstraint(mode=3, type=0x8000, smoothness=1)
            hard_edges = cmds.ls(selection=True, flatten=True)
            cmds.polySelectConstraint(mode=0, smoothness=0)
           
            if not hard_edges:
                show_viewport_message("No hard edges found")
                return
           
            # Keep hard edges selected
            cmds.select(hard_edges, replace=True)
           
            # Smooth all edges first
            all_edges = cmds.ls(f"{mesh}.e[*]", flatten=True)
            cmds.polySoftEdge(all_edges, angle=180)
           
            # Re-select the hard edges for beveling
            cmds.select(hard_edges, replace=True)
           
            # Create bevel with current UI values on selected edges
            bevel_node = cmds.polyBevel3(
                offsetAsFraction=True,
                fraction=self.fraction_spin.value(),
                segments=self.segments_spin.value(),
                chamfer=self.chamfer_check.isChecked()
            )[0]
           
            self.last_bevel_node = bevel_node
           
            show_viewport_message(f"Bevel created from {len(hard_edges)} edge(s). Adjust using settings.")
               
        except Exception as e:
            show_viewport_message(f"Error: {str(e)}")
            cmds.polySelectConstraint(mode=0)
   
    def _show_help(self):
        """Show help dialog."""
        help_dialog = QtWidgets.QDialog()
        help_dialog.setWindowTitle("Help - Crease Master")
        help_dialog.setFixedSize(420, 480)
        help_dialog.setStyleSheet(f"""
            QDialog {{
                background-color: {self.colors['bg_primary']};
                color: {self.colors['text']};
                font-family: 'Segoe UI', Arial, sans-serif;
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
<b>Crease Master</b><br><br>
<b>What this script does:</b><br>
Crease Master is a comprehensive tool for managing edge creases and
hard/soft edges in Maya. It provides quick access to crease operations,
hard edge management, and the ability to convert both to bevels.<br><br>
<b>How it works:</b><br><br>
<b>Crease Section:</b><br>
• <b>Crease</b> - Applies crease to selected edges<br>
• <b>Crease Tool</b> - Launches Maya's interactive crease tool<br>
• <b>Un-crease</b> - Removes crease from selected edges<br>
• <b>Display Crease</b> - Toggles crease edge visibility<br>
• <b>Select Creased</b> - Selects all creased edges on mesh<br>
• <b>Remove All</b> - Removes all creases from mesh<br><br>
<b>Hard Edge Section:</b><br>
• <b>Harden</b> - Hardens selected edges (angle 0°)<br>
• <b>Unharden</b> - Softens selected edges (angle 180°)<br>
• <b>Show Hard</b> - Toggles hard edge display<br>
• <b>Select Hard</b> - Selects all hard edges on mesh<br>
• <b>Remove All</b> - Smooths all edges on mesh<br><br>
<b>Bevel Conversion:</b><br>
• Adjust Fraction, Segments using sliders and spinboxes, and Chamfer checkbox<br>
• <b>Create Bevel from Creased</b> - Selects creased edges, creates
  bevel using settings, and removes all creases<br>
• <b>Create Bevel from Hard</b> - Selects hard edges, creates bevel
  using settings, and smooths all edges<br>
• Settings update the most recent bevel in real-time<br><br>
<i>Created by ameneu and Claude Sonnet 4.5<br>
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
                font-weight: bold;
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
    Convenience function to show the Crease Master UI.
   
    Returns:
        CreaseMaster: The UI instance
    """
    global crease_master_ui
    try:
        crease_master_ui.close()
    except:
        pass
   
    crease_master_ui = CreaseMaster()
    crease_master_ui.show()
    return crease_master_ui
# Auto-executable line
if __name__ == "__main__":
    show_ui()

# ── Callable entry point ──────────────────────────────────────────────────
show = show_ui  # alias — call: import ab_creaseMaster_v01; ab_creaseMaster_v01.show()
