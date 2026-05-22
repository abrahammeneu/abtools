#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_heightRef_v01.py  (was ab_HightRef)
"""
Height Reference Creator - Mug Shot Style
=========================================

Create locator-based height references with police lineup mug shot style.
Perfect for scale reference when modeling characters or creatures.

This script creates height references with:
- Locators at the specified height
- Optional height lines from ground to locator
- Optional horizontal cap lines at locator position
- Annotations pointing to locators
- Cap lines from selected geometry bounding boxes
- Organized by category in display layers

Usage:
    Run the script in Maya's Script Editor or save as .py file and import.
    Click any button to create a height reference at the origin.

Requirements:
    * Maya 2017+ (for PySide2 support)
    * PySide2 (included with Maya)

Examples:
    .. code-block:: python
        
        import height_reference_mugshot
        height_reference_mugshot.show_ui()

Notes:
    Script created by ameneu and Claude Sonnet 4.5
    Date: 2025-12-12
    Version: n09_001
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
        print(f"Height Reference: {message}")


# DreamWorks Scale Conversion Functions
# DreamWorks scale: 120 real inches = 39.4 DW inches
# Therefore: 1 DW inch = 3.0457 real inches
# In Maya (cm): 1 Maya unit = 3.0457 real cm
DW_SCALE_FACTOR = 3.0457  # real cm per Maya DW unit


def real_to_dw_maya(cm):
    """
    Convert real-world centimeters to DreamWorks Maya units.
    
    Args:
        cm (float): Real-world measurement in centimeters
        
    Returns:
        float: DreamWorks Maya units
    """
    return cm / DW_SCALE_FACTOR


def dw_maya_to_real(maya_units):
    """
    Convert DreamWorks Maya units to real-world centimeters.
    
    Args:
        maya_units (float): DreamWorks Maya units
        
    Returns:
        float: Real-world measurement in centimeters
    """
    return maya_units * DW_SCALE_FACTOR


class ClickableHeaderWidget(QtWidgets.QWidget):
    """
    Clickable header widget for collapsible sections.
    
    This widget acts as a clickable bar that triggers the section toggle.
    """
    
    clicked = QtCore.Signal()
    
    def __init__(self, parent=None):
        """Initialize the clickable header widget."""
        super(ClickableHeaderWidget, self).__init__(parent)
        self.setCursor(QtCore.Qt.PointingHandCursor)
    
    def mousePressEvent(self, event):
        """Handle mouse press to emit clicked signal."""
        if event.button() == QtCore.Qt.LeftButton:
            self.clicked.emit()
            event.accept()
        else:
            super(ClickableHeaderWidget, self).mousePressEvent(event)


class HeightReferenceCreator(_AbClickAway, QtWidgets.QWidget):
    """
    Height reference creator with mug shot style.
    
    Creates locator-based references with optional cap lines and height lines,
    organized in display layers by category.
    """
    
    # Height reference data (name, height_cm, category, layer_name, layer_color_index)
    # Maya layer colors: 3=lightgray, 14=green, 17=yellow, 9=purple
    REFERENCES = {
        'Humans': [
            ('Superhero', 200, 'Humans', 'HR_Humans', 3),
            ('Man', 175, 'Humans', 'HR_Humans', 3),
            ('Woman', 162, 'Humans', 'HR_Humans', 3),
            ('Children', 120, 'Humans', 'HR_Humans', 3),
        ],
        'Animals': [
            ('Elephant', 320, 'Animals', 'HR_Animals', 14),
            ('Horse', 160, 'Animals', 'HR_Animals', 14),
            ('Lion', 120, 'Animals', 'HR_Animals', 14),
            ('Chicken', 40, 'Animals', 'HR_Animals', 14),
            ('Mouse', 8, 'Animals', 'HR_Animals', 14),
        ],
        'Envir': [
            ('Door', 210, 'Envir', 'HR_Envir', 17),
            ('Table', 75, 'Envir', 'HR_Envir', 17),
            ('1st_Floor', 300, 'Envir', 'HR_Envir', 17),
            ('Car_Sedan', 145, 'Envir', 'HR_Envir', 17),
            ('Car_SUV', 180, 'Envir', 'HR_Envir', 17),
            ('Bus', 340, 'Envir', 'HR_Envir', 17),
        ],
        'FilmChar': [
            ('Elsa', 170, 'FilmChar', 'HR_FilmChar', 9),
            ('Anna', 165, 'FilmChar', 'HR_FilmChar', 9),
            ('Belle', 165, 'FilmChar', 'HR_FilmChar', 9),
            ('Ariel', 162, 'FilmChar', 'HR_FilmChar', 9),
            ('Bob_Incredible', 190, 'FilmChar', 'HR_FilmChar', 9),
            ('Helen_Elastigirl', 172, 'FilmChar', 'HR_FilmChar', 9),
            ('Violet', 162, 'FilmChar', 'HR_FilmChar', 9),
            ('Shrek', 230, 'FilmChar', 'HR_FilmChar', 9),
            ('Fiona', 168, 'FilmChar', 'HR_FilmChar', 9),
            ('Donkey', 122, 'FilmChar', 'HR_FilmChar', 9),
        ]
    }
    
    @staticmethod
    def cm_to_inches(cm):
        """Convert centimeters to inches."""
        return cm / 2.54
    
    def __init__(self, parent=None):
        """Initialize the height reference creator."""
        super(HeightReferenceCreator, self).__init__(parent or maya_main_window())
        
        # Window properties
        self.window_title = "Height Reference"
        self.setWindowTitle(self.window_title)
        self.setWindowFlags(QtCore.Qt.FramelessWindowHint | QtCore.Qt.Window)
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        
        # Drag functionality
        self._drag_pos = None
        self.setMinimumSize(220, 800)  # Narrower and taller
        
        # Maya-style gray color scheme
        self.colors = {
            'bg_primary': '#393939',
            'bg_secondary': '#4A4A4A',
            'bg_section': '#505050',
            'accent': '#5A9FD4',
            'accent_hover': '#6BB6E8',
            'success': '#5CB85C',
            'warning': '#F0AD4E',
            'danger': '#D9534F',
            'text': '#CCCCCC',
            'text_muted': '#888888',
            'border': '#2B2B2B'
        }
        
        # Font size
        self.base_font_size = 13
        
        # Checkbox states - Default: Cap line ON, Height line OFF
        self.create_cap_line = True
        self.create_height_line = False
        self.create_name_tag = True  # For Height Selected annotations
        self.use_dreamworks_units = False  # DreamWorks scale conversion
        
        # Track collapsible sections for accordion behavior
        self.collapsible_sections = []
        
        # Smart Search setting (opt-in via Settings, stored in Maya preferences)
        self.smart_search_enabled = cmds.optionVar(q='hrMugshot_smartSearchEnabled') if cmds.optionVar(exists='hrMugshot_smartSearchEnabled') else False
        
        # Custom height settings
        self.custom_height_value = 100.0  # Default 100cm
        self.custom_unit_is_cm = True  # True = cm, False = inches
        
        self.build_ui()
    
    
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
                background-color: {self.colors['bg_section']};
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0px;
            }}
        """)
        
        # Content widget inside scroll area
        content_widget = QtWidgets.QWidget()
        content_layout = QtWidgets.QVBoxLayout(content_widget)
        content_layout.setContentsMargins(6, 6, 6, 6)
        content_layout.setSpacing(4)
        
        # Top control panel
        self._create_control_panel(content_layout)
        
        # Height Selected button
        self._create_height_selected_button(content_layout)
        
        # Create category sections
        self._create_humans_section(content_layout, collapsed=False)  # Expanded by default
        self._create_animals_section(content_layout, collapsed=True)  # Collapsed
        self._create_envir_section(content_layout, collapsed=True)    # Collapsed
        self._create_filmchar_section(content_layout, collapsed=True) # Collapsed
        
        # Bottom action buttons
        self._create_action_buttons(content_layout)
        
        # Add stretch at bottom
        content_layout.addStretch()
        
        scroll_area.setWidget(content_widget)
        main_layout.addWidget(scroll_area)
        
        # Adjust window size to content
        QtCore.QTimer.singleShot(100, self._adjust_window_size)
    
    def _adjust_window_size(self):
        """Adjust window height to fit content."""
        self.adjustSize()
    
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
                padding: 6px 8px;
                font-weight: bold;
                border: 1px solid {self.colors['bg_secondary']};
                font-size: {self.base_font_size - 2}px;
            }}
            
            QPushButton:hover {{
                border: 1px solid {self.colors['accent']};
            }}
            
            QLineEdit {{
                background-color: {self.colors['bg_secondary']};
                border: 1px solid {self.colors['border']};
                border-radius: 3px;
                padding: 3px 4px;
                font-size: {self.base_font_size - 3}px;
                color: {self.colors['text']};
            }}
            
            QLineEdit:focus {{
                border: 1px solid {self.colors['accent']};
            }}
            
            QCheckBox {{
                color: {self.colors['text']};
                font-size: {self.base_font_size - 2}px;
                spacing: 6px;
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
        header_layout.setContentsMargins(6, 4, 6, 4)
        header_layout.setSpacing(3)
        
        # Title
        title_label = QtWidgets.QLabel(self.window_title)
        title_label.setStyleSheet(f"""
            QLabel {{
                font-size: {self.base_font_size}px; 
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
        
        # Settings button
        settings_btn = QtWidgets.QPushButton("⚙")
        settings_btn.setFixedSize(20, 20)
        settings_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['warning']};
                color: white;
                border-radius: 10px;
                font-size: {self.base_font_size - 2}px;
                padding: 0px;
                border: none;
            }}
            QPushButton:hover {{
                background-color: #F2B860;
            }}
        """)
        settings_btn.clicked.connect(self._show_settings)
        settings_btn.setToolTip("Settings")
        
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
        header_layout.addWidget(settings_btn)
        header_layout.addWidget(help_btn)
        header_layout.addWidget(close_btn)
        
        parent_layout.addWidget(header_widget)
    
    def _create_control_panel(self, parent_layout):
        """Create top control panel with checkboxes and custom height."""
        panel_frame = QtWidgets.QFrame()
        panel_frame.setStyleSheet(f"""
            QFrame {{
                background-color: {self.colors['bg_secondary']};
                border-radius: 4px;
                border: 1px solid {self.colors['border']};
            }}
        """)
        
        panel_layout = QtWidgets.QVBoxLayout(panel_frame)
        panel_layout.setContentsMargins(6, 6, 6, 6)
        panel_layout.setSpacing(4)
        
        # Checkboxes row
        checkbox_row = QtWidgets.QHBoxLayout()
        checkbox_row.setSpacing(8)
        
        self.cap_line_cb = QtWidgets.QCheckBox("Cap Line")
        self.cap_line_cb.setChecked(self.create_cap_line)
        self.cap_line_cb.toggled.connect(lambda checked: setattr(self, 'create_cap_line', checked))
        
        self.height_line_cb = QtWidgets.QCheckBox("Height Line")
        self.height_line_cb.setChecked(self.create_height_line)
        self.height_line_cb.toggled.connect(lambda checked: setattr(self, 'create_height_line', checked))
        
        checkbox_row.addWidget(self.cap_line_cb)
        checkbox_row.addWidget(self.height_line_cb)
        checkbox_row.addStretch()
        
        # NameTag checkbox row (for Height Selected)
        nametag_row = QtWidgets.QHBoxLayout()
        nametag_row.setSpacing(8)
        
        self.name_tag_cb = QtWidgets.QCheckBox("NameTag")
        self.name_tag_cb.setChecked(self.create_name_tag)
        self.name_tag_cb.toggled.connect(lambda checked: setattr(self, 'create_name_tag', checked))
        self.name_tag_cb.setToolTip("Create annotation for Height Selected cap lines")
        
        nametag_row.addWidget(self.name_tag_cb)
        nametag_row.addStretch()
        
        # DreamWorks Units checkbox row
        dw_row = QtWidgets.QHBoxLayout()
        dw_row.setSpacing(8)
        
        self.dw_units_cb = QtWidgets.QCheckBox("DreamWorks Units")
        self.dw_units_cb.setChecked(self.use_dreamworks_units)
        self.dw_units_cb.toggled.connect(lambda checked: setattr(self, 'use_dreamworks_units', checked))
        self.dw_units_cb.setToolTip("Convert real-world measurements to DreamWorks scale\n(~3.05 cm per Maya unit) and add _DW suffix")
        
        dw_row.addWidget(self.dw_units_cb)
        dw_row.addStretch()
        
        # Smart Search section (only if enabled in settings)
        if self.smart_search_enabled:
            search_row = QtWidgets.QVBoxLayout()
            search_row.setSpacing(3)
            
            search_label = QtWidgets.QLabel("Smart Search:")
            search_label.setStyleSheet(f"font-size: {self.base_font_size - 3}px; color: {self.colors['text_muted']};")
            
            search_input_row = QtWidgets.QHBoxLayout()
            search_input_row.setSpacing(4)
            
            self.search_field = QtWidgets.QLineEdit()
            self.search_field.setPlaceholderText("e.g., boxer dog, giraffe, door...")
            self.search_field.setFixedHeight(22)
            self.search_field.returnPressed.connect(self._search_and_create)
            
            self.search_btn = QtWidgets.QPushButton("🔍")
            self.search_btn.setFixedSize(30, 22)
            self.search_btn.clicked.connect(self._search_and_create)
            self.search_btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {self.colors['success']};
                    color: white;
                    font-size: {self.base_font_size - 2}px;
                }}
                QPushButton:hover {{
                    background-color: #3DBD73;
                }}
            """)
            self.search_btn.setToolTip("Search for average height/size")
            
            search_input_row.addWidget(self.search_field)
            search_input_row.addWidget(self.search_btn)
            
            search_row.addWidget(search_label)
            search_row.addLayout(search_input_row)
        
        # Custom height row
        custom_row = QtWidgets.QHBoxLayout()
        custom_row.setSpacing(4)
        
        custom_label = QtWidgets.QLabel("Custom:")
        custom_label.setStyleSheet(f"font-size: {self.base_font_size - 3}px;")
        
        self.custom_height_field = QtWidgets.QLineEdit("100.0")
        self.custom_height_field.setFixedWidth(50)
        self.custom_height_field.setFixedHeight(22)
        self.custom_height_field.setAlignment(QtCore.Qt.AlignRight)
        
        self.custom_unit_btn = QtWidgets.QPushButton("cm")
        self.custom_unit_btn.setFixedSize(35, 22)
        self.custom_unit_btn.clicked.connect(self._toggle_custom_unit)
        self.custom_unit_btn.setStyleSheet(f"""
            QPushButton {{
                font-size: {self.base_font_size - 3}px;
                padding: 2px 4px;
            }}
        """)
        
        self.custom_create_btn = QtWidgets.QPushButton("Create")
        self.custom_create_btn.setFixedHeight(22)
        self.custom_create_btn.clicked.connect(self._create_custom_reference)
        self.custom_create_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['accent']};
                color: white;
                font-size: {self.base_font_size - 3}px;
            }}
            QPushButton:hover {{
                background-color: {self.colors['accent_hover']};
            }}
        """)
        
        custom_row.addWidget(custom_label)
        custom_row.addWidget(self.custom_height_field)
        custom_row.addWidget(self.custom_unit_btn)
        custom_row.addWidget(self.custom_create_btn)
        
        panel_layout.addLayout(checkbox_row)
        panel_layout.addLayout(nametag_row)
        panel_layout.addLayout(dw_row)
        if self.smart_search_enabled:
            panel_layout.addLayout(search_row)
        panel_layout.addLayout(custom_row)
        
        parent_layout.addWidget(panel_frame)
    
    def _create_height_selected_button(self, parent_layout):
        """Create Height Selected button."""
        height_selected_btn = QtWidgets.QPushButton("Height Selected")
        height_selected_btn.setFixedHeight(32)
        height_selected_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['accent']};
                color: white;
                font-size: {self.base_font_size - 1}px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {self.colors['accent_hover']};
            }}
        """)
        height_selected_btn.clicked.connect(self._height_selected)
        height_selected_btn.setToolTip("Create cap line at bounding box top of selected objects")
        
        parent_layout.addWidget(height_selected_btn)
    
    def _toggle_custom_unit(self):
        """Toggle between cm and inches for custom height."""
        try:
            current_value = float(self.custom_height_field.text())
            
            if self.custom_unit_is_cm:
                # Convert cm to inches
                new_value = self.cm_to_inches(current_value)
                self.custom_unit_btn.setText("in")
                self.custom_unit_is_cm = False
            else:
                # Convert inches to cm
                new_value = current_value * 2.54
                self.custom_unit_btn.setText("cm")
                self.custom_unit_is_cm = True
            
            self.custom_height_field.setText(f"{new_value:.1f}")
        except ValueError:
            show_viewport_message("Invalid height value!")
    
    def _create_custom_reference(self):
        """Create a custom height reference."""
        try:
            value = float(self.custom_height_field.text())
            
            # Convert to cm if needed
            if self.custom_unit_is_cm:
                height_cm = value
            else:
                height_cm = value * 2.54
            
            # Create the reference with "Custom" name
            self._create_reference('Custom', height_cm, 'Custom', 'HR_Custom', 6)  # Color index 6 = blue
            
        except ValueError:
            show_viewport_message("Invalid height value!")
    
    def _get_height_database(self):
        """Built-in height database from humansizecomparison.com and other sources."""
        # Data format: 'search_key': (height_cm, 'Display Name')
        return {
            # ANIMALS - Mammals
            'african elephant': (400, 'African_Elephant'),
            'elephant': (400, 'African_Elephant'),
            'giraffe': (550, 'Giraffe'),
            'brown bear': (300, 'Brown_Bear'),
            'bear': (300, 'Brown_Bear'),
            'polar bear': (350, 'Polar_Bear'),
            'rhino': (180, 'Rhino'),
            'rhinoceros': (180, 'Rhino'),
            'hippo': (165, 'Hippo'),
            'hippopotamus': (165, 'Hippo'),
            'lion': (120, 'Lion'),
            'tiger': (110, 'Tiger'),
            'gorilla': (170, 'Gorilla'),
            'horse': (160, 'Horse'),
            'cow': (150, 'Cow'),
            'moose': (210, 'Moose'),
            'camel': (210, 'Camel'),
            'zebra': (140, 'Zebra'),
            'kangaroo': (180, 'Kangaroo'),
            'ostrich': (250, 'Ostrich'),
            
            # ANIMALS - Dogs
            'great dane': (80, 'Great_Dane'),
            'german shepherd': (63, 'German_Shepherd'),
            'labrador': (57, 'Labrador'),
            'golden retriever': (58, 'Golden_Retriever'),
            'boxer': (60, 'Boxer_Dog'),
            'boxer dog': (60, 'Boxer_Dog'),
            'chihuahua': (20, 'Chihuahua'),
            'bulldog': (38, 'Bulldog'),
            'poodle': (38, 'Poodle'),
            'husky': (56, 'Siberian_Husky'),
            'corgi': (30, 'Corgi'),
            'beagle': (38, 'Beagle'),
            
            # ANIMALS - Other
            'penguin': (100, 'Emperor_Penguin'),
            'eagle': (90, 'Bald_Eagle'),
            'flamingo': (140, 'Flamingo'),
            'chicken': (50, 'Chicken'),
            'cat': (25, 'Domestic_Cat'),
            'domestic cat': (25, 'Domestic_Cat'),
            
            # OBJECTS - Architecture/Building
            'door': (203, 'Standard_Door'),
            'standard door': (203, 'Standard_Door'),
            'ceiling': (244, 'Standard_Ceiling'),
            'room height': (244, 'Room_Height'),
            'table': (76, 'Dining_Table'),
            'dining table': (76, 'Dining_Table'),
            'desk': (74, 'Office_Desk'),
            'chair': (91, 'Standard_Chair'),
            'kitchen counter': (91, 'Kitchen_Counter'),
            'counter': (91, 'Counter'),
            'fence': (183, 'Privacy_Fence'),
            'garage door': (213, 'Garage_Door'),
            
            # OBJECTS - Appliances
            'refrigerator': (170, 'Refrigerator'),
            'fridge': (170, 'Refrigerator'),
            'oven': (90, 'Oven'),
            'stove': (90, 'Stove'),
            'washing machine': (85, 'Washing_Machine'),
            'dishwasher': (85, 'Dishwasher'),
            
            # OBJECTS - Sports
            'basketball hoop': (305, 'Basketball_Hoop'),
            'basketball rim': (305, 'Basketball_Rim'),
            'soccer goal': (244, 'Soccer_Goal'),
            'football goal': (244, 'Soccer_Goal'),
            'tennis net': (107, 'Tennis_Net'),
            'volleyball net': (243, 'Volleyball_Net'),
            'hockey goal': (122, 'Hockey_Goal'),
            'baseball bat': (86, 'Baseball_Bat'),
            'golf club': (110, 'Golf_Driver'),
            
            # OBJECTS - Vehicles
            'car': (145, 'Sedan_Car'),
            'sedan': (145, 'Sedan_Car'),
            'suv': (180, 'SUV'),
            'truck': (195, 'Pickup_Truck'),
            'bus': (310, 'City_Bus'),
            'school bus': (310, 'School_Bus'),
            'semi truck': (400, 'Semi_Truck'),
            'motorcycle': (120, 'Motorcycle'),
            'bicycle': (110, 'Bicycle'),
            'bike': (110, 'Bicycle'),
            
            # OBJECTS - Everyday
            'traffic light': (366, 'Traffic_Light'),
            'stop sign': (213, 'Stop_Sign'),
            'mailbox': (110, 'Mailbox'),
            'fire hydrant': (76, 'Fire_Hydrant'),
            'street lamp': (457, 'Street_Lamp'),
            'phone booth': (244, 'Phone_Booth'),
            'vending machine': (183, 'Vending_Machine'),
            'atm': (140, 'ATM'),
            
            # PEOPLE - Average Heights
            'adult male': (175, 'Average_Adult_Male'),
            'man': (175, 'Average_Adult_Male'),
            'adult female': (162, 'Average_Adult_Female'),
            'woman': (162, 'Average_Adult_Female'),
            'child': (120, 'Average_Child_6yr'),
            'toddler': (90, 'Toddler_3yr'),
            'baby': (70, 'Baby_1yr'),
            'teenager': (165, 'Teenager_15yr'),
            
            # PLANTS/TREES
            'sunflower': (250, 'Sunflower'),
            'corn stalk': (250, 'Corn_Stalk'),
            'bamboo': (300, 'Bamboo'),
            'palm tree': (1000, 'Palm_Tree'),
            'oak tree': (2000, 'Oak_Tree'),
            'pine tree': (2500, 'Pine_Tree'),
            'cactus': (150, 'Saguaro_Cactus'),
        }
    
    def _search_database(self, query):
        """Search built-in database with fuzzy matching."""
        query_lower = query.lower().strip()
        db = self._get_height_database()
        
        # Try exact match first
        if query_lower in db:
            height_cm, name = db[query_lower]
            return height_cm, name
        
        # Try fuzzy matching - check if query is contained in any key
        for key, (height_cm, name) in db.items():
            if query_lower in key or key in query_lower:
                return height_cm, name
        
        # Try word matching - split query into words
        query_words = query_lower.split()
        if len(query_words) > 1:
            for key, (height_cm, name) in db.items():
                key_words = key.split()
                # Check if all query words are in the key
                if all(qw in key_words for qw in query_words):
                    return height_cm, name
        
        return None, None
    
    def _search_and_create(self):
        """Search for measurements using built-in database + web fallback."""
        import re
        import ssl
        
        # Safety check - make sure search field exists
        if not hasattr(self, 'search_field'):
            show_viewport_message("Smart Search not enabled. Enable in Settings ⚙")
            return
        
        query = self.search_field.text().strip()
        if not query:
            show_viewport_message("Please enter a search term!")
            return
        
        # Show searching message
        show_viewport_message("Searching for '{}'...".format(query))
        
        try:
            # Try Source 1: Built-in database (FASTEST, NO INTERNET NEEDED)
            height_cm, found_name = self._search_database(query)
            
            if height_cm:
                # Found in database!
                self._create_reference(found_name, height_cm, 'Search', 'HR_Custom', 6)
                self.search_field.clear()
                show_viewport_message("Created '{}' at {:.1f}cm! [Database]".format(found_name, height_cm))
                return
            
            # Not in database - try web sources (requires internet)
            # Disable SSL verification
            try:
                _create_unverified_https_context = ssl._create_unverified_context
            except AttributeError:
                pass
            else:
                ssl._create_default_https_context = _create_unverified_https_context
            
            # Python 2/3 compatibility
            try:
                from urllib2 import urlopen, quote, Request
            except ImportError:
                from urllib.request import urlopen, Request
                from urllib.parse import quote
            
            import json
            
            # Try Source 2: humansizecomparison.com website
            height_cm = self._search_humansize(query, quote, urlopen, Request, re)
            
            # Try Source 3: Wikipedia full content if still not found
            if not height_cm:
                height_cm = self._search_wikipedia_full(query, quote, urlopen, Request, json, re)
            
            if height_cm and 1 <= height_cm <= 10000:  # Reasonable range (1cm to 100m)
                # Clean up the name
                clean_name = re.sub(r'[^\w\s-]', '', query.title()).replace(' ', '_')
                
                # Create the reference
                self._create_reference(clean_name, height_cm, 'Search', 'HR_Custom', 6)
                
                # Clear search field
                self.search_field.clear()
                show_viewport_message("Created '{}' at {:.1f}cm! [Web]".format(clean_name, height_cm))
            else:
                show_viewport_message("No measurement found for '{}'. Try being more specific!".format(query))
        
        except Exception as e:
            # Show the actual error to help debug
            error_msg = str(e)
            if 'HTTP Error 404' in error_msg or 'Not Found' in error_msg:
                show_viewport_message("'{}' not found. Try a different search term.".format(query))
            else:
                show_viewport_message("Search failed: {}".format(error_msg))
            print("Smart Search Error Details:")
            print("  Query: {}".format(query))
            print("  Error: {}".format(error_msg))
            import traceback
            traceback.print_exc()
    
    def _search_humansize(self, query, quote, urlopen, Request, re):
        """Search humansizecomparison.com for measurements."""
        try:
            # Convert query to URL-friendly format
            search_term = quote(query.lower().replace(' ', '-'))
            url = "https://www.humansizecomparison.com/{}".format(search_term)
            
            request = Request(url)
            request.add_header('User-Agent', 'Mozilla/5.0')
            
            response = urlopen(request, timeout=5)
            html = response.read().decode('utf-8')
            
            # Look for common measurement patterns in the HTML
            # Pattern: "Height: 180 cm" or similar
            height_match = re.search(r'(?:height|tall|size)[:=\s]+(\d+\.?\d*)\s*(?:cm|centimeters?)', html, re.IGNORECASE)
            if height_match:
                return float(height_match.group(1))
            
            # Pattern: meters
            m_match = re.search(r'(?:height|tall|size)[:=\s]+(\d+\.?\d*)\s*(?:m|meters?)\s', html, re.IGNORECASE)
            if m_match:
                meters = float(m_match.group(1))
                if 0.1 <= meters <= 50:
                    return meters * 100
            
            # Pattern: feet/inches
            ft_match = re.search(r'(?:height|tall|size)[:=\s]+(\d+)\s*(?:feet|ft|\')\s*(\d+)?\s*(?:in|inches)?', html, re.IGNORECASE)
            if ft_match:
                feet = float(ft_match.group(1))
                inches = float(ft_match.group(2)) if ft_match.group(2) else 0
                return (feet * 12 + inches) * 2.54
            
            return None
            
        except:
            # If humansizecomparison fails, just return None to try next source
            return None
    
    def _search_wikipedia_full(self, query, quote, urlopen, Request, json, re):
        """Search Wikipedia full page content for measurements with context awareness."""
        try:
            # Use Wikipedia search API to find the page
            search_term = quote(query.encode('utf-8'))
            search_url = "https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch={}&format=json".format(search_term)
            
            request = Request(search_url)
            request.add_header('User-Agent', 'Mozilla/5.0')
            
            response = urlopen(request, timeout=5)
            search_data = json.loads(response.read().decode('utf-8'))
            
            # Get first search result
            if 'query' in search_data and 'search' in search_data['query'] and search_data['query']['search']:
                page_title = search_data['query']['search'][0]['title']
                
                # Get page extract (longer version)
                page_title_quoted = quote(page_title.encode('utf-8'))
                extract_url = "https://en.wikipedia.org/w/api.php?action=query&prop=extracts&titles={}&format=json&explaintext=1".format(page_title_quoted)
                
                request2 = Request(extract_url)
                request2.add_header('User-Agent', 'Mozilla/5.0')
                
                response2 = urlopen(request2, timeout=5)
                extract_data = json.loads(response2.read().decode('utf-8'))
                
                # Extract the text content
                pages = extract_data.get('query', {}).get('pages', {})
                if pages:
                    page_id = list(pages.keys())[0]
                    extract = pages[page_id].get('extract', '')
                    
                    # Split into sentences for better context
                    sentences = re.split(r'[.!?]+', extract)
                    
                    # Search for measurements with HEIGHT context words
                    height_keywords = r'(?:height|tall|stand|shoulder|head|average|typical|reach|grow)'
                    
                    best_match = None
                    best_confidence = 0
                    
                    for sentence in sentences:
                        # Skip very short sentences
                        if len(sentence) < 20:
                            continue
                        
                        # Check if sentence has height context
                        has_context = re.search(height_keywords, sentence, re.IGNORECASE)
                        if not has_context:
                            continue
                        
                        # Pattern 1: CM with context
                        cm_match = re.search(r'(\d+\.?\d*)\s*(?:cm|centimeters?|centimetres?)', sentence, re.IGNORECASE)
                        if cm_match:
                            value = float(cm_match.group(1))
                            if 10 <= value <= 10000:  # Reasonable range
                                confidence = 3
                                if re.search(r'height.*?' + re.escape(cm_match.group(0)), sentence, re.IGNORECASE):
                                    confidence = 5  # Very high confidence if "height" comes before number
                                if confidence > best_confidence:
                                    best_match = value
                                    best_confidence = confidence
                        
                        # Pattern 2: Meters with context
                        m_match = re.search(r'(\d+\.?\d*)\s*(?:m|meters?|metres?)(?:\s|,|\.|\)|;)', sentence, re.IGNORECASE)
                        if m_match:
                            value = float(m_match.group(1))
                            if 0.5 <= value <= 50:  # Reasonable range for meters
                                value_cm = value * 100
                                confidence = 3
                                if re.search(r'height.*?' + re.escape(m_match.group(0)), sentence, re.IGNORECASE):
                                    confidence = 5
                                if confidence > best_confidence:
                                    best_match = value_cm
                                    best_confidence = confidence
                        
                        # Pattern 3: Feet/inches with context
                        ft_match = re.search(r'(\d+\.?\d*)\s*(?:feet|foot|ft)(?:\s+(\d+)\s*(?:inches?|in))?', sentence, re.IGNORECASE)
                        if ft_match:
                            feet = float(ft_match.group(1))
                            inches = float(ft_match.group(2)) if ft_match.group(2) else 0
                            if 1 <= feet <= 100:  # Reasonable range
                                value_cm = (feet * 12 + inches) * 2.54
                                confidence = 3
                                if re.search(r'height.*?' + re.escape(ft_match.group(0)), sentence, re.IGNORECASE):
                                    confidence = 5
                                if confidence > best_confidence:
                                    best_match = value_cm
                                    best_confidence = confidence
                        
                        # Pattern 4: Range (take average)
                        range_match = re.search(r'(\d+)\s*(?:to|–|-)\s*(\d+)\s*(?:cm|centimeters?)', sentence, re.IGNORECASE)
                        if range_match:
                            low = float(range_match.group(1))
                            high = float(range_match.group(2))
                            if 10 <= low <= 10000 and 10 <= high <= 10000:
                                value_cm = (low + high) / 2.0
                                confidence = 4  # Ranges are often accurate
                                if confidence > best_confidence:
                                    best_match = value_cm
                                    best_confidence = confidence
                    
                    return best_match if best_confidence >= 3 else None
            
            return None
            
        except:
            return None
    
    def _create_collapsible_section(self, parent_layout, title, collapsed=False):
        """Create a collapsible section frame."""
        section_frame = QtWidgets.QFrame()
        section_frame.setStyleSheet(f"""
            QFrame {{
                background-color: {self.colors['bg_secondary']};
                border-radius: 4px;
                border: 1px solid {self.colors['border']};
            }}
        """)
        
        section_main_layout = QtWidgets.QVBoxLayout(section_frame)
        section_main_layout.setContentsMargins(0, 0, 0, 0)
        section_main_layout.setSpacing(0)
        
        # Header - Use clickable widget
        header_widget = ClickableHeaderWidget()
        header_widget.setStyleSheet(f"""
            QWidget {{
                background-color: {self.colors['bg_section']};
                border-top-left-radius: 4px;
                border-top-right-radius: 4px;
            }}
            QWidget:hover {{
                background-color: {self.colors['bg_primary']};
            }}
        """)
        header_layout = QtWidgets.QHBoxLayout(header_widget)
        header_layout.setContentsMargins(6, 3, 6, 3)
        header_layout.setSpacing(4)
        
        # Toggle button (arrow)
        toggle_btn = QtWidgets.QPushButton("▼" if not collapsed else "▶")
        toggle_btn.setFixedSize(14, 14)
        toggle_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                color: {self.colors['text']};
                border: none;
                font-size: 9px;
                padding: 0px;
            }}
            QPushButton:hover {{
                color: {self.colors['accent']};
            }}
        """)
        # Prevent button from intercepting clicks
        toggle_btn.setFocusPolicy(QtCore.Qt.NoFocus)
        
        # Title
        title_label = QtWidgets.QLabel(title)
        title_label.setStyleSheet(f"""
            font-weight: bold;
            font-size: {self.base_font_size - 2}px;
            color: {self.colors['text']};
        """)
        
        header_layout.addWidget(toggle_btn)
        header_layout.addWidget(title_label)
        header_layout.addStretch()
        
        section_main_layout.addWidget(header_widget)
        
        # Content area
        content_widget = QtWidgets.QWidget()
        content_layout = QtWidgets.QVBoxLayout(content_widget)
        content_layout.setContentsMargins(6, 6, 6, 6)
        content_layout.setSpacing(4)
        
        section_main_layout.addWidget(content_widget)
        
        # Toggle functionality with accordion behavior
        content_widget.setVisible(not collapsed)
        
        # Store section info for accordion behavior
        section_info = {
            'content': content_widget,
            'toggle_btn': toggle_btn,
            'title': title
        }
        self.collapsible_sections.append(section_info)
        
        def toggle_section():
            # Check if Shift key is held
            modifiers = QtWidgets.QApplication.keyboardModifiers()
            shift_held = modifiers == QtCore.Qt.ShiftModifier
            
            is_visible = content_widget.isVisible()
            
            # If Shift is NOT held, collapse all other sections first
            if not shift_held and not is_visible:
                for section in self.collapsible_sections:
                    if section['content'] is not content_widget and section['content'].isVisible():
                        section['content'].setVisible(False)
                        section['toggle_btn'].setText("▶")
            
            # Toggle current section
            content_widget.setVisible(not is_visible)
            toggle_btn.setText("▶" if is_visible else "▼")
            
            # Adjust window size after toggle
            QtCore.QTimer.singleShot(50, self._adjust_window_size)
        
        # Connect header click to toggle
        header_widget.clicked.connect(toggle_section)
        
        parent_layout.addWidget(section_frame)
        
        return content_layout
    
    def _create_humans_section(self, parent_layout, collapsed=False):
        """Create Humans reference buttons section."""
        content_layout = self._create_collapsible_section(parent_layout, "Humans", collapsed)
        
        for name, height_cm, category, layer_name, layer_color in self.REFERENCES['Humans']:
            inches = self.cm_to_inches(height_cm)
            btn = QtWidgets.QPushButton(f"{name} ({height_cm:.0f}cm / {inches:.1f}in)")
            btn.setFixedHeight(28)
            btn.clicked.connect(lambda checked=False, n=name, h=height_cm, c=category, ln=layer_name, lc=layer_color: 
                              self._create_reference(n, h, c, ln, lc))
            content_layout.addWidget(btn)
    
    def _create_animals_section(self, parent_layout, collapsed=True):
        """Create Animals reference buttons section."""
        content_layout = self._create_collapsible_section(parent_layout, "Animals", collapsed)
        
        for name, height_cm, category, layer_name, layer_color in self.REFERENCES['Animals']:
            inches = self.cm_to_inches(height_cm)
            btn = QtWidgets.QPushButton(f"{name} ({height_cm:.0f}cm / {inches:.1f}in)")
            btn.setFixedHeight(28)
            btn.clicked.connect(lambda checked=False, n=name, h=height_cm, c=category, ln=layer_name, lc=layer_color: 
                              self._create_reference(n, h, c, ln, lc))
            content_layout.addWidget(btn)
    
    def _create_envir_section(self, parent_layout, collapsed=True):
        """Create Environment reference buttons section."""
        content_layout = self._create_collapsible_section(parent_layout, "Envir", collapsed)
        
        for name, height_cm, category, layer_name, layer_color in self.REFERENCES['Envir']:
            inches = self.cm_to_inches(height_cm)
            btn = QtWidgets.QPushButton(f"{name} ({height_cm:.0f}cm / {inches:.1f}in)")
            btn.setFixedHeight(28)
            btn.clicked.connect(lambda checked=False, n=name, h=height_cm, c=category, ln=layer_name, lc=layer_color: 
                              self._create_reference(n, h, c, ln, lc))
            content_layout.addWidget(btn)
    
    def _create_filmchar_section(self, parent_layout, collapsed=True):
        """Create Film Characters reference buttons section."""
        content_layout = self._create_collapsible_section(parent_layout, "Film Char", collapsed)
        
        for name, height_cm, category, layer_name, layer_color in self.REFERENCES['FilmChar']:
            inches = self.cm_to_inches(height_cm)
            btn = QtWidgets.QPushButton(f"{name} ({height_cm:.0f}cm / {inches:.1f}in)")
            btn.setFixedHeight(28)
            btn.clicked.connect(lambda checked=False, n=name, h=height_cm, c=category, ln=layer_name, lc=layer_color: 
                              self._create_reference(n, h, c, ln, lc))
            content_layout.addWidget(btn)
    
    def _create_action_buttons(self, parent_layout):
        """Create action buttons at bottom."""
        # Rename button
        rename_btn = QtWidgets.QPushButton("Rename Selected")
        rename_btn.setFixedHeight(28)
        rename_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['warning']};
                color: white;
                font-size: {self.base_font_size - 2}px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: #F2B860;
            }}
        """)
        rename_btn.clicked.connect(self._rename_selected)
        
        # Remove all button
        remove_btn = QtWidgets.QPushButton("Remove All")
        remove_btn.setFixedHeight(28)
        remove_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['danger']};
                color: white;
                font-size: {self.base_font_size - 2}px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: #E65959;
            }}
        """)
        remove_btn.clicked.connect(self._remove_all_references)
        
        parent_layout.addWidget(rename_btn)
        parent_layout.addWidget(remove_btn)
    
    def _height_selected(self):
        """
        Create cap lines at bounding box top of selected objects.
        
        Rules:
        - Multiple individual objects: Create one cap line at tallest bounding box
        - Multiple groups: Create separate cap line for each group
        - Name format: {name}_line
        """
        selection = cmds.ls(selection=True, long=True)
        if not selection:
            show_viewport_message("No objects selected!")
            return
        
        # Ensure layer exists for selected cap lines
        layer_name = 'HR_Selected'
        layer_color = 13  # Red color for selected items
        self._ensure_layer_exists(layer_name, layer_color)
        
        # Separate groups from individual objects
        groups = []
        individual_objects = []
        
        for obj in selection:
            # Check if it's a group (has children that are transforms)
            children = cmds.listRelatives(obj, children=True, type='transform', fullPath=True) or []
            if children:
                groups.append(obj)
            else:
                individual_objects.append(obj)
        
        created_count = 0
        
        # Process groups - one cap line per group
        for group in groups:
            # Get bounding box of entire group
            bbox = cmds.exactWorldBoundingBox(group)
            # bbox format: [xmin, ymin, zmin, xmax, ymax, zmax]
            top_y = bbox[4]  # ymax
            
            # Get clean name from group
            clean_name = group.split('|')[-1].replace(':', '_')
            cap_line_name = f"{clean_name}_line"
            
            # Create cap line at top of bounding box
            cap_line = cmds.curve(
                name=cap_line_name,
                degree=1,
                point=[(-100, top_y, 0), (100, top_y, 0)]
            )
            
            # Conditionally create annotation if NameTag is enabled
            if self.create_name_tag:
                # Create annotation showing name and height
                inches = self.cm_to_inches(top_y)
                annotation_text = f"{clean_name}\n{top_y:.1f}cm / {inches:.1f}in"
                
                # Create locator at cap line position for annotation to point to
                temp_locator = cmds.spaceLocator(name=f"{cap_line_name}_LOC")[0]
                cmds.move(0, top_y, 0, temp_locator)
                
                # Create annotation pointing to locator
                annotation = cmds.annotate(temp_locator, text=annotation_text, point=(0, top_y, 0))
                annotation_transform = cmds.listRelatives(annotation, parent=True)[0]
                annotation_transform = cmds.rename(annotation_transform, f"{cap_line_name}_ANN")
                
                # Position annotation to the side
                cmds.move(30, top_y, 0, annotation_transform)
                
                # Group everything together
                line_group = cmds.group(cap_line, temp_locator, annotation_transform, name=f"{cap_line_name}_GRP")
            else:
                # Just the cap line, no annotation
                line_group = cmds.group(cap_line, name=f"{cap_line_name}_GRP")
            
            # Add group to layer
            cmds.editDisplayLayerMembers(layer_name, line_group, noRecurse=True)
            created_count += 1
        
        # Process individual objects - one cap line at tallest
        if individual_objects:
            # Find tallest bounding box
            max_y = -float('inf')
            tallest_obj = None
            
            for obj in individual_objects:
                try:
                    bbox = cmds.exactWorldBoundingBox(obj)
                    top_y = bbox[4]  # ymax
                    if top_y > max_y:
                        max_y = top_y
                        tallest_obj = obj
                except:
                    # Skip if bounding box fails
                    continue
            
            if tallest_obj:
                # Use last object in selection for naming
                last_obj = selection[-1]
                clean_name = last_obj.split('|')[-1].replace(':', '_')
                cap_line_name = f"{clean_name}_line"
                
                # Create cap line at tallest height
                cap_line = cmds.curve(
                    name=cap_line_name,
                    degree=1,
                    point=[(-100, max_y, 0), (100, max_y, 0)]
                )
                
                # Conditionally create annotation if NameTag is enabled
                if self.create_name_tag:
                    # Create annotation showing name and height
                    inches = self.cm_to_inches(max_y)
                    annotation_text = f"{clean_name}\n{max_y:.1f}cm / {inches:.1f}in"
                    
                    # Create locator at cap line position for annotation to point to
                    temp_locator = cmds.spaceLocator(name=f"{cap_line_name}_LOC")[0]
                    cmds.move(0, max_y, 0, temp_locator)
                    
                    # Create annotation pointing to locator
                    annotation = cmds.annotate(temp_locator, text=annotation_text, point=(0, max_y, 0))
                    annotation_transform = cmds.listRelatives(annotation, parent=True)[0]
                    annotation_transform = cmds.rename(annotation_transform, f"{cap_line_name}_ANN")
                    
                    # Position annotation to the side
                    cmds.move(30, max_y, 0, annotation_transform)
                    
                    # Group everything together
                    line_group = cmds.group(cap_line, temp_locator, annotation_transform, name=f"{cap_line_name}_GRP")
                else:
                    # Just the cap line, no annotation
                    line_group = cmds.group(cap_line, name=f"{cap_line_name}_GRP")
                
                # Add group to layer
                cmds.editDisplayLayerMembers(layer_name, line_group, noRecurse=True)
                created_count += 1
        
        if created_count > 0:
            show_viewport_message(f"Created {created_count} cap line(s) from selection")
        else:
            show_viewport_message("Could not create cap lines from selection")
    
    def _ensure_layer_exists(self, layer_name, color_index):
        """
        Ensure a display layer exists with specified color.
        
        Args:
            layer_name (str): Name of the layer
            color_index (int): Maya color index for the layer
        """
        if not cmds.objExists(layer_name):
            cmds.createDisplayLayer(name=layer_name, empty=True)
            cmds.setAttr(f"{layer_name}.color", color_index)
            cmds.setAttr(f"{layer_name}.displayType", 2)  # Reference mode
    
    def _create_reference(self, name, height_cm, category, layer_name, layer_color):
        """
        Create a mug shot style height reference.
        
        Args:
            name (str): Reference name
            height_cm (float): Height in centimeters (real-world)
            category (str): Category name
            layer_name (str): Display layer name
            layer_color (int): Maya color index for layer
        """
        # Ensure layer exists
        self._ensure_layer_exists(layer_name, layer_color)
        
        # Apply DreamWorks scale conversion if enabled
        if self.use_dreamworks_units:
            maya_height = real_to_dw_maya(height_cm)
            name_suffix = "_DW"
            annotation_text = f"{name}\nReal: {height_cm:.0f}cm\nDW: {maya_height:.2f} units"
        else:
            maya_height = height_cm
            name_suffix = ""
            inches = self.cm_to_inches(height_cm)
            annotation_text = f"{name}\n{height_cm:.0f}cm / {inches:.1f}in"
        
        # Create main group
        group_name = f"HR_{name}{name_suffix}"
        if cmds.objExists(group_name):
            # Find next available number
            counter = 1
            while cmds.objExists(f"{group_name}_{counter:02d}"):
                counter += 1
            group_name = f"{group_name}_{counter:02d}"
        
        main_group = cmds.group(empty=True, name=group_name)
        
        # Create locator at height (using maya_height which is converted if DW mode)
        locator = cmds.spaceLocator(name=f"{group_name}_LOC")[0]
        cmds.move(0, maya_height, 0, locator)
        cmds.parent(locator, main_group)
        
        # Create annotation pointing to locator
        annotation = cmds.annotate(locator, text=annotation_text, point=(0, maya_height, 0))
        annotation_transform = cmds.listRelatives(annotation, parent=True)[0]
        annotation_transform = cmds.rename(annotation_transform, f"{group_name}_ANN")
        
        # Position annotation to the side
        cmds.move(30, maya_height, 0, annotation_transform)
        cmds.parent(annotation_transform, main_group)
        
        # Create cap line if enabled (horizontal line at locator height)
        if self.create_cap_line:
            cap_line = cmds.curve(
                name=f"{group_name}_CAP",
                degree=1,
                point=[(-100, maya_height, 0), (100, maya_height, 0)]
            )
            cmds.parent(cap_line, main_group)
        
        # Create height line if enabled (vertical from ground to locator)
        if self.create_height_line:
            height_line = cmds.curve(
                name=f"{group_name}_HEIGHT",
                degree=1,
                point=[(0, 0, 0), (0, maya_height, 0)]
            )
            cmds.parent(height_line, main_group)
        
        # Add group to layer
        cmds.editDisplayLayerMembers(layer_name, main_group, noRecurse=True)
        
        # Select the created group
        cmds.select(main_group)
        
        # Show appropriate message
        if self.use_dreamworks_units:
            show_viewport_message(f"Created {name} reference: {height_cm:.0f}cm → {maya_height:.2f} DW units")
        else:
            show_viewport_message(f"Created {name} reference at {height_cm:.0f}cm")
    
    def _rename_selected(self):
        """Rename selected height references with hierarchy support."""
        selection = cmds.ls(selection=True, long=True)
        if not selection:
            show_viewport_message("No objects selected!")
            return
        
        # Find all root groups from selection
        root_groups = set()
        for obj in selection:
            # Walk up hierarchy to find HR_ group
            current = obj
            while current:
                if current.split('|')[-1].startswith('HR_'):
                    root_groups.add(current)
                    break
                parents = cmds.listRelatives(current, parent=True, fullPath=True)
                current = parents[0] if parents else None
        
        if not root_groups:
            show_viewport_message("No height reference groups found in selection!")
            return
        
        # Prompt for new name
        result = cmds.promptDialog(
            title='Rename Height Reference',
            message='Enter new name:',
            button=['OK', 'Cancel'],
            defaultButton='OK',
            cancelButton='Cancel',
            dismissString='Cancel'
        )
        
        if result == 'OK':
            new_name = cmds.promptDialog(query=True, text=True)
            if not new_name:
                show_viewport_message("No name entered!")
                return
            
            # Rename each group with suffix if multiple
            root_groups_list = sorted(list(root_groups))
            for i, group in enumerate(root_groups_list):
                if len(root_groups_list) > 1:
                    suffix = f"_{i+1:02d}"
                else:
                    suffix = ""
                
                final_name = f"HR_{new_name}{suffix}"
                
                # Rename group
                short_name = group.split('|')[-1]
                new_group = cmds.rename(group, final_name)
                
                # Update annotation text
                annotations = cmds.listRelatives(new_group, children=True, type='annotationShape', fullPath=True)
                if annotations:
                    for ann_shape in annotations:
                        # Get current text to preserve height info
                        current_text = cmds.getAttr(f"{ann_shape}.text")
                        # Extract height info (second line)
                        lines = current_text.split('\n')
                        if len(lines) >= 2:
                            height_info = lines[1]
                            new_text = f"{new_name}{suffix}\n{height_info}"
                            cmds.setAttr(f"{ann_shape}.text", new_text, type="string")
                
                # Rename child objects
                children = cmds.listRelatives(new_group, children=True, fullPath=True) or []
                for child in children:
                    child_short = child.split('|')[-1]
                    if '_LOC' in child_short:
                        cmds.rename(child, f"{final_name}_LOC")
                    elif '_ANN' in child_short:
                        cmds.rename(child, f"{final_name}_ANN")
                    elif '_CAP' in child_short:
                        cmds.rename(child, f"{final_name}_CAP")
                    elif '_HEIGHT' in child_short:
                        cmds.rename(child, f"{final_name}_HEIGHT")
            
            show_viewport_message(f"Renamed {len(root_groups_list)} reference(s) to {new_name}")
    
    def _remove_all_references(self):
        """Remove all height reference groups and layers."""
        # Find all HR_ groups
        all_transforms = cmds.ls(type='transform')
        hr_groups = [t for t in all_transforms if t.startswith('HR_')]
        
        if not hr_groups:
            show_viewport_message("No height references found!")
            return
        
        # Delete all groups
        for group in hr_groups:
            if cmds.objExists(group):
                cmds.delete(group)
        
        # Delete all HR_ layers
        all_layers = cmds.ls(type='displayLayer')
        hr_layers = [layer for layer in all_layers if layer.startswith('HR_')]
        for layer in hr_layers:
            if cmds.objExists(layer):
                cmds.delete(layer)
        
        show_viewport_message(f"Removed {len(hr_groups)} reference(s) and {len(hr_layers)} layer(s)")
    
    
    def _show_settings(self):
        """Show settings dialog with Smart Search option."""
        settings = QtWidgets.QDialog()
        settings.setWindowTitle("Settings")
        settings.setModal(False)
        settings.setFixedSize(350, 200)
        settings.setStyleSheet(f"""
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
        if x + 350 > screen_rect.right():
            x = main_global_pos.x() - 365
        
        settings.move(x, y)
        
        layout = QtWidgets.QVBoxLayout(settings)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 20, 20, 20)
        
        # Title
        title_label = QtWidgets.QLabel("Height Reference Settings")
        title_label.setStyleSheet(f"font-size: {self.base_font_size + 1}px; font-weight: bold;")
        layout.addWidget(title_label)
        
        # Smart Search checkbox
        smart_search_cb = QtWidgets.QCheckBox("Enable Smart Search (requires internet)")
        smart_search_cb.setChecked(self.smart_search_enabled)
        smart_search_cb.setStyleSheet(f"""
            QCheckBox {{
                color: {self.colors['text']};
                font-size: {self.base_font_size}px;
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
        """)
        layout.addWidget(smart_search_cb)
        
        # Info label
        info_label = QtWidgets.QLabel(
            "Smart Search uses:\n"
            "1. Built-in database (100+ entries, works offline)\n"
            "2. humansizecomparison.com (web fallback)\n"
            "3. Wikipedia full content (web fallback)\n\n"
            "Web sources may not work in studio environments."
        )
        info_label.setStyleSheet(f"font-size: {self.base_font_size - 2}px; color: {self.colors['text_muted']};")
        info_label.setWordWrap(True)
        layout.addWidget(info_label)
        
        layout.addStretch()
        
        # Buttons row
        button_layout = QtWidgets.QHBoxLayout()
        
        # Save button
        save_btn = QtWidgets.QPushButton("Save & Restart UI")
        save_btn.setFixedHeight(32)
        save_btn.setStyleSheet(f"""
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
        
        def save_and_restart():
            # Save setting to Maya preferences
            new_value = smart_search_cb.isChecked()
            cmds.optionVar(intValue=('hrMugshot_smartSearchEnabled', 1 if new_value else 0))
            
            # Close settings dialog
            settings.close()
            
            # Rebuild UI by closing and reopening the tool
            show_viewport_message("Settings saved! Restarting UI...")
            self.close()
            
            # Reopen the tool after a brief delay
            cmds.evalDeferred(lambda: show_ui())
        
        save_btn.clicked.connect(save_and_restart)
        
        # Cancel button
        cancel_btn = QtWidgets.QPushButton("Cancel")
        cancel_btn.setFixedHeight(32)
        cancel_btn.setStyleSheet(f"background-color: {self.colors['accent']}; color: white;")
        cancel_btn.clicked.connect(settings.close)
        
        button_layout.addWidget(cancel_btn)
        button_layout.addWidget(save_btn)
        
        layout.addLayout(button_layout)
        
        settings.exec_()
    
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
<b>Height Reference Creator - Mug Shot Style</b><br><br>
<b>What this script does:</b><br>
Creates police lineup style height references with locators at specified 
heights. Perfect for scale reference when modeling characters or creatures.<br><br>
<b>Categories:</b><br>
• <b>Humans</b>: Superhero, Man, Woman, Children (Gray)<br>
• <b>Animals</b>: Elephant, Horse, Lion, Chicken, Mouse (Green)<br>
• <b>Envir</b>: Door, Table, Floor, Cars, Bus (Yellow)<br>
• <b>Film Char</b>: Disney/DreamWorks characters (Purple)<br>
  - Elsa, Anna, Belle, Ariel<br>
  - Bob/Helen/Violet Incredibles<br>
  - Shrek, Fiona, Donkey<br><br>
<b>How it works:</b><br>
• Click any button to create a reference at the origin<br>
• Click section headers to expand/collapse (auto-collapses others)<br>
• Hold <b>Shift</b> while clicking headers to keep multiple sections open<br>
• <b>Cap Line</b>: Horizontal line at locator height (mug shot style)<br>
• <b>Height Line</b>: Vertical line from ground to locator<br>
• <b>NameTag</b>: Create annotations for Height Selected (ON by default)<br>
• <b>DreamWorks Units</b>: Convert real-world measurements to DW scale<br>
  - Adds "_DW" suffix to names<br>
  - Shows both real (cm) and DW Maya units (~3.05 cm per unit)<br>
  - Example: 180cm becomes 59.00 DW units<br>
{smart_search_text}• <b>Custom</b>: Enter any height value, toggle cm/inches<br>
• <b>Height Selected</b>: Create cap line at bounding box top<br>
  - Multiple objects: One line at tallest height<br>
  - Multiple groups: Separate line for each group<br>
• <b>Rename Selected</b>: Select ANY part of hierarchy to rename<br>
• <b>Remove All</b>: Deletes all references AND layers instantly<br><br>
<b>Features:</b><br>
• Annotations show name and dual units (cm + inches or DW units)<br>
• Collapsible sections (collapsed by default except Humans)<br>
• Display layers by category (gray/green/yellow/purple/red)<br><br>
<i>Created by ameneu and Claude Sonnet 4.5<br>
December 2025 - v.n09_001</i>
        """.format(
            smart_search_text="• <b>Smart Search</b>: Find average measurements for anything!<br>\n  - Type: \"boxer dog\", \"giraffe\", \"door\", \"basketball hoop\"<br>\n  - Press Enter or click 🔍 to search<br>\n  - Automatically creates reference from found measurement<br>\n  - Enable/disable in Settings ⚙<br>\n" if self.smart_search_enabled else ""
        ))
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
    Convenience function to show the height reference creator UI.
    
    Returns:
        HeightReferenceCreator: The UI instance
    """
    global height_reference_ui
    try:
        height_reference_ui.close()
    except:
        pass
    
    height_reference_ui = HeightReferenceCreator()
    height_reference_ui.move(520, 226)  # Standard position
    height_reference_ui.show()
    return height_reference_ui


# Auto-executable line
if __name__ == "__main__":
    show_ui()

# ── Callable entry point ──────────────────────────────────────────────────
show = show_ui  # alias — call: import ab_heightRef_v01; ab_heightRef_v01.show()
