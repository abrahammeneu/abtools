#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_workWeekTracker_v04.py  (was ab_ArnoldStudio_v3)
"""
Work Week Tracker - Calendar Grid UI v.n01_004
===============================================

A compact calendar-style work week tracker with visible task notes.
Grid layout showing days side-by-side with actual task content displayed.

NEW IN v.n01_004:
    * Send button - Generate email/chat messages
    * Maya-style gray color scheme
    * Customizable intro/outro messages

Features:
    * Calendar grid layout (Monday-Friday in columns)
    * Visible task notes in each day cell
    * Week number display with navigation
    * Project/show management
    * Rapid task entry with Enter key
    * Email/chat message generation
    * Persistent JSON data storage
    * Adjustable font sizes
    * Drag-to-move functionality

Usage:
    Run the script in Maya's Script Editor or save as .py file and import.

Requirements:
    * Maya 2017+ (for PySide2 support)
    * PySide2 (included with Maya)

Examples:
    .. code-block:: python
        
        import work_week_tracker_v4
        work_week_tracker_v4.show_ui()

Notes:
    Script created by ameneu and Claude Sonnet 4
    Date: 2025-09-10
    Version: n01_004
"""

import json
import os
import datetime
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


def maya_main_window():
    """Returns the Maya main window as a QtWidgets.QWidget."""
    ptr = omui.MQtUtil.mainWindow()
    return wrapInstance(int(ptr), QtWidgets.QWidget)


def _documents_path():
    """Get Documents path for data storage."""
    base = os.path.join(os.path.expanduser("~"), "Documents", "AB_mayaScripts", "WorkWeekLogger")
    if not os.path.isdir(base):
        os.makedirs(base, exist_ok=True)
    return base


class CalendarGridWorkWeek(_AbClickAway, QtWidgets.QWidget):
    """
    Calendar-style work week tracker with visible task notes.
    
    Grid layout showing days side-by-side like a traditional calendar
    with actual task content visible in each day cell.
    """
    
    def __init__(self, parent=None):
        """Initialize the calendar grid work week tracker."""
        super(CalendarGridWorkWeek, self).__init__(parent or maya_main_window())
        
        # Window properties - compact calendar grid
        self.window_title = "Work Week v.004"
        self.setWindowTitle(self.window_title)
        self.setWindowFlags(QtCore.Qt.FramelessWindowHint | QtCore.Qt.Window)
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        
        # Drag functionality
        self._drag_pos = None
        self.setFixedSize(420, 300)  # Calendar grid size
        
        # Maya-style gray color scheme
        self.colors = {
            'bg_primary': '#393939',      # Maya dark gray
            'bg_secondary': '#4A4A4A',    # Maya medium gray
            'accent': '#5A9FD4',          # Maya blue accent
            'accent_hover': '#6BB6E8',    # Lighter Maya blue
            'success': '#5CB85C',         # Maya green
            'warning': '#F0AD4E',         # Maya orange
            'danger': '#D9534F',          # Maya red
            'text': '#CCCCCC',            # Maya light gray text
            'text_muted': '#888888'       # Maya muted text
        }
        
        # Data management
        self.data_file = os.path.join(_documents_path(), "work_week_data.json")
        self.data = self._load_data()
        
        # Current week tracking - ensure we get the correct current date
        today = datetime.date.today()
        self.isoyear, self.isoweek, _ = today.isocalendar()
        
        # Debug: Print current date info for verification
        print(f"Work Week Tracker v.004 - Today: {today}, ISO Year: {self.isoyear}, ISO Week: {self.isoweek}")
        
        # Day widgets storage
        self.day_widgets = {}
        
        # Font size (now adjustable)
        self.base_font_size = self.data.get("settings", {}).get("font_size", 15)  # increased by 4px
        
        self.build_ui()
        self._refresh_week_data()
    
    def _load_data(self):
        """Load data from JSON file."""
        default_data = {
            "current_show": "",
            "shows": {},
            "weeks": {},
            "settings": {
                "font_size": 15,  # Default font size (increased by 4px)
                "message_intro": "Hello, this is my work week...",
                "message_outro": "Thanks,\nAb."
            }
        }
        
        try:
            if os.path.exists(self.data_file):
                with open(self.data_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                # Ensure settings exist with defaults
                if "settings" not in data:
                    data["settings"] = default_data["settings"]
                else:
                    # Ensure message settings exist
                    if "message_intro" not in data["settings"]:
                        data["settings"]["message_intro"] = default_data["settings"]["message_intro"]
                    if "message_outro" not in data["settings"]:
                        data["settings"]["message_outro"] = default_data["settings"]["message_outro"]
                return data
            return default_data
        except Exception:
            return default_data
    
    def _save_data(self):
        """Save data to JSON file."""
        try:
            tmp_file = self.data_file + ".tmp"
            with open(tmp_file, 'w', encoding='utf-8') as f:
                json.dump(self.data, f, indent=2, ensure_ascii=False)
            os.replace(tmp_file, self.data_file)
        except Exception:
            pass
    
    def _iso_key(self):
        """Get current ISO week key."""
        return f"{self.isoyear}-W{self.isoweek:02d}"
    
    def _ensure_week_data(self):
        """Ensure current week data exists."""
        key = self._iso_key()
        if key not in self.data["weeks"]:
            self.data["weeks"][key] = {
                "show": self.data.get("current_show", ""),
                "Mon": [], "Tue": [], "Wed": [], "Thu": [], "Fri": []
            }
            self._save_data()
    
    def _get_week_dates(self):
        """Get the dates for the current week (Mon-Fri) based on actual calendar."""
        # Get Monday of the current ISO week
        monday = datetime.date.fromisocalendar(self.isoyear, self.isoweek, 1)
        dates = {}
        
        # Calculate actual calendar dates for Mon-Fri
        for i, day_key in enumerate(["Mon", "Tue", "Wed", "Thu", "Fri"]):
            day_date = monday + datetime.timedelta(days=i)
            dates[day_key] = day_date.day
        
        return dates
    
    def _get_current_day_key(self):
        """Get the current day key if we're viewing current week."""
        today = datetime.date.today()
        current_year, current_week, current_weekday = today.isocalendar()
        
        # Only highlight if we're viewing the current week
        if current_year == self.isoyear and current_week == self.isoweek:
            day_keys = ["Mon", "Tue", "Wed", "Thu", "Fri"]
            if 1 <= current_weekday <= 5:  # Monday=1, Friday=5
                return day_keys[current_weekday - 1]
        return None
    
    def _get_week_info(self):
        """Get detailed week information for display."""
        monday = datetime.date.fromisocalendar(self.isoyear, self.isoweek, 1)
        friday = monday + datetime.timedelta(days=4)
        
        # If week spans months, show both months
        if monday.month != friday.month:
            week_str = f"{monday.strftime('%b %d')} - {friday.strftime('%b %d')}"
        else:
            week_str = f"{monday.strftime('%b %d-%d')}"
        
        return week_str
    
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
                padding: 4px 6px;
                font-weight: bold;
                border: 1px solid {self.colors['bg_secondary']};
                font-size: {self.base_font_size - 1}px;
            }}
            
            QPushButton:hover {{
                border: 1px solid {self.colors['accent']};
            }}
            
            QLineEdit {{
                background-color: {self.colors['bg_secondary']};
                border: 1px solid {self.colors['bg_secondary']};
                border-radius: 3px;
                padding: 3px 4px;
                font-size: {self.base_font_size - 1}px;
                color: {self.colors['text']};
            }}
            
            QLineEdit:focus {{
                border: 1px solid {self.colors['accent']};
            }}
            
            QComboBox {{
                background-color: {self.colors['bg_secondary']};
                border-radius: 3px;
                padding: 3px 5px;
                border: 1px solid {self.colors['bg_secondary']};
                font-size: {self.base_font_size - 1}px;
            }}
            
            QComboBox:hover {{
                border: 1px solid {self.colors['accent']};
            }}
            
            QComboBox::drop-down {{
                border: none;
                width: 15px;
            }}
            
            QComboBox::down-arrow {{
                image: none;
                border-left: 4px solid transparent;
                border-right: 4px solid transparent;
                border-top: 4px solid {self.colors['text']};
            }}
            
            QTextEdit {{
                background-color: {self.colors['bg_primary']};
                border: 1px solid {self.colors['bg_secondary']};
                border-radius: 3px;
                padding: 3px;
                font-size: {self.base_font_size - 2}px;
                color: {self.colors['text']};
            }}
            
            QScrollArea {{
                border: none;
                background-color: transparent;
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
    
    def build_ui(self):
        """Create the calendar grid user interface."""
        # Apply initial styles
        self._update_styles()
        
        # Main layout
        main_layout = QtWidgets.QVBoxLayout(self)
        main_layout.setContentsMargins(6, 6, 6, 6)
        main_layout.setSpacing(4)
        
        # Create UI sections
        self._create_header(main_layout)
        self._create_calendar_grid(main_layout)
    
    def _create_header(self, parent_layout):
        """Create compact header with week info and controls."""
        # Header row 1: Title and icons
        header1_layout = QtWidgets.QHBoxLayout()
        header1_layout.setSpacing(3)
        
        # Week number - now shows month, week, year
        monday = datetime.date.fromisocalendar(self.isoyear, self.isoweek, 1)
        week_text = f"{monday.strftime('%b')} - W{self.isoweek} - {self.isoyear}"
        self.week_label = QtWidgets.QLabel(week_text)
        self.week_label.setFixedSize(100, 22)
        self.week_label.setStyleSheet(f"""
            QLabel {{
                background-color: {self.colors['accent']};
                color: white;
                border-radius: 3px;
                font-size: {self.base_font_size - 3}px;
                font-weight: bold;
            }}
        """)
        self.week_label.setAlignment(QtCore.Qt.AlignCenter)
        
        # Title
        title_label = QtWidgets.QLabel("WORK WEEK")
        title_label.setStyleSheet(f"font-size: {self.base_font_size + 1}px; font-weight: bold;")
        
        # Send button - NEW!
        send_btn = QtWidgets.QPushButton("📧")
        send_btn.setFixedSize(20, 20)
        send_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['success']};
                color: white;
                border-radius: 10px;
                font-size: {self.base_font_size - 2}px;
                padding: 0px;
                border: none;
                font-weight: bold;
            }}
        """)
        send_btn.clicked.connect(self._show_send_message)
        send_btn.setToolTip("Generate message for email/chat")
        
        # Settings
        settings_btn = QtWidgets.QPushButton("⚙")
        settings_btn.setFixedSize(20, 20)
        settings_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['warning']};
                color: white;
                border-radius: 10px;
                font-size: {self.base_font_size - 1}px;
                padding: 0px;
                border: none;
            }}
        """)
        settings_btn.clicked.connect(self._show_settings)
        settings_btn.setToolTip("Settings")
        
        # Help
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
        """)
        close_btn.clicked.connect(self.close)
        close_btn.setToolTip("Close")
        
        header1_layout.addWidget(self.week_label)
        header1_layout.addWidget(title_label)
        header1_layout.addStretch()
        header1_layout.addWidget(send_btn)  # NEW! Send button added
        header1_layout.addWidget(settings_btn)
        header1_layout.addWidget(help_btn)
        header1_layout.addWidget(close_btn)
        
        # Header row 2: Show and navigation
        header2_layout = QtWidgets.QHBoxLayout()
        header2_layout.setSpacing(3)
        
        # Show selector
        show_label = QtWidgets.QLabel("Show:")
        show_label.setFixedWidth(35)
        
        self.show_combo = QtWidgets.QComboBox()
        self.show_combo.setFixedHeight(24)
        self._refresh_show_combo()
        self.show_combo.currentTextChanged.connect(self._on_show_changed)
        
        # Week navigation
        prev_btn = QtWidgets.QPushButton("◀")
        prev_btn.setFixedSize(24, 24)
        prev_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['warning']};
                color: white;
                font-size: {self.base_font_size - 1}px;
            }}
        """)
        prev_btn.clicked.connect(self._prev_week)
        
        self.week_display = QtWidgets.QLabel(f"Week {self.isoweek}")
        self.week_display.setAlignment(QtCore.Qt.AlignCenter)
        self.week_display.setStyleSheet(f"font-size: {self.base_font_size - 2}px; font-weight: bold;")
        self.week_display.setFixedWidth(80)
        
        next_btn = QtWidgets.QPushButton("▶")
        next_btn.setFixedSize(24, 24)
        next_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['warning']};
                color: white;
                font-size: {self.base_font_size - 1}px;
            }}
        """)
        next_btn.clicked.connect(self._next_week)
        
        today_btn = QtWidgets.QPushButton("Today")
        today_btn.setFixedHeight(24)
        today_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['accent']};
                color: white;
                font-size: {self.base_font_size - 2}px;
            }}
        """)
        today_btn.clicked.connect(self._go_today)
        
        header2_layout.addWidget(show_label)
        header2_layout.addWidget(self.show_combo)
        header2_layout.addStretch()
        header2_layout.addWidget(prev_btn)
        header2_layout.addWidget(self.week_display)
        header2_layout.addWidget(next_btn)
        header2_layout.addWidget(today_btn)
        
        parent_layout.addLayout(header1_layout)
        parent_layout.addLayout(header2_layout)
    
    def _create_calendar_grid(self, parent_layout):
        """Create the main calendar grid like traditional calendar."""
        # Calendar container
        calendar_frame = QtWidgets.QFrame()
        calendar_frame.setStyleSheet(f"""
            QFrame {{
                background-color: {self.colors['bg_secondary']};
                border-radius: 6px;
                padding: 4px;
            }}
        """)
        
        calendar_layout = QtWidgets.QVBoxLayout(calendar_frame)
        calendar_layout.setContentsMargins(4, 4, 4, 4)
        calendar_layout.setSpacing(2)
        
        # Day headers with dates
        headers_layout = QtWidgets.QHBoxLayout()
        headers_layout.setSpacing(1)
        
        days = [("Mon", "Monday"), ("Tue", "Tuesday"), ("Wed", "Wednesday"), 
                ("Thu", "Thursday"), ("Fri", "Friday")]
        
        # Get dates for this week and current day
        week_dates = self._get_week_dates()
        current_day = self._get_current_day_key()
        
        # Store header labels for updating
        self.day_headers = {}
        
        for day_key, day_name in days:
            # Check if this is the current day for highlighting
            is_current_day = (day_key == current_day)
            
            header_label = QtWidgets.QLabel(f"{day_key} - {week_dates[day_key]}")
            
            if is_current_day:
                # Highlight current day with different color
                header_label.setStyleSheet(f"""
                    QLabel {{
                        background-color: {self.colors['success']};
                        color: white;
                        border-radius: 3px;
                        font-size: {self.base_font_size - 2}px;
                        font-weight: bold;
                        padding: 3px;
                        border: 2px solid {self.colors['warning']};
                    }}
                """)
            else:
                # Normal day styling
                header_label.setStyleSheet(f"""
                    QLabel {{
                        background-color: {self.colors['accent']};
                        color: white;
                        border-radius: 3px;
                        font-size: {self.base_font_size - 2}px;
                        font-weight: bold;
                        padding: 3px;
                    }}
                """)
            
            header_label.setAlignment(QtCore.Qt.AlignCenter)
            header_label.setFixedHeight(22)
            headers_layout.addWidget(header_label)
            self.day_headers[day_key] = header_label
        
        calendar_layout.addLayout(headers_layout)
        
        # Day cells grid
        cells_layout = QtWidgets.QHBoxLayout()
        cells_layout.setSpacing(1)
        
        for day_key, day_name in days:
            self._create_day_cell(cells_layout, day_key, day_name)
        
        calendar_layout.addLayout(cells_layout, 1)
        
        # Edit buttons row (renamed from Add to Edit)
        edit_buttons_layout = QtWidgets.QHBoxLayout()
        edit_buttons_layout.setSpacing(1)
        
        for day_key, day_name in days:
            edit_btn = QtWidgets.QPushButton(f"Edit")
            edit_btn.setFixedHeight(26)
            edit_btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {self.colors['warning']};
                    color: white;
                    font-size: {self.base_font_size - 2}px;
                }}
                QPushButton:hover {{
                    background-color: #F2A659;
                }}
            """)
            
            # Fixed: Properly handle the clicked signal with a closure
            def make_edit_handler(dk):
                def handler():
                    self._edit_day_content(dk)
                return handler
            
            edit_btn.clicked.connect(make_edit_handler(day_key))
            edit_buttons_layout.addWidget(edit_btn)
        
        calendar_layout.addLayout(edit_buttons_layout)
        
        parent_layout.addWidget(calendar_frame)
    
    def _create_day_cell(self, parent_layout, day_key, day_name):
        """Create a single day cell showing task content."""
        # Day cell container
        day_cell = QtWidgets.QFrame()
        day_cell.setStyleSheet(f"""
            QFrame {{
                background-color: {self.colors['bg_primary']};
                border: 1px solid {self.colors['bg_secondary']};
                border-radius: 4px;
            }}
        """)
        
        cell_layout = QtWidgets.QVBoxLayout(day_cell)
        cell_layout.setContentsMargins(3, 3, 3, 3)
        cell_layout.setSpacing(1)
        
        # Task display area
        task_display = QtWidgets.QTextEdit()
        task_display.setReadOnly(True)
        task_display.setFixedHeight(140)
        task_display.setStyleSheet(f"""
            QTextEdit {{
                background-color: {self.colors['bg_primary']};
                border: none;
                font-size: {self.base_font_size - 2}px;
                color: {self.colors['text']};
                padding: 2px;
            }}
        """)
        task_display.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAsNeeded)
        task_display.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        
        # Quick add input
        quick_input = QtWidgets.QLineEdit()
        quick_input.setPlaceholderText("Type & Enter...")
        quick_input.setFixedHeight(22)
        quick_input.setStyleSheet(f"""
            QLineEdit {{
                font-size: {self.base_font_size - 2}px;
                padding: 3px;
            }}
        """)
        
        # Fixed: Properly handle returnPressed signal
        def make_quick_add_handler(dk, qi):
            def handler():
                self._quick_add_task(dk, qi)
            return handler
        
        quick_input.returnPressed.connect(make_quick_add_handler(day_key, quick_input))
        
        cell_layout.addWidget(task_display)
        cell_layout.addWidget(quick_input)
        
        # Store references
        self.day_widgets[day_key] = {
            'display': task_display,
            'input': quick_input
        }
        
        # Context menu for editing/deleting
        task_display.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        
        def make_context_handler(dk):
            def handler(pos):
                self._show_context_menu(dk, pos)
            return handler
        
        task_display.customContextMenuRequested.connect(make_context_handler(day_key))
        
        parent_layout.addWidget(day_cell)
    
    def _show_context_menu(self, day_key, pos):
        """Show context menu for task management."""
        display = self.day_widgets[day_key]['display']
        
        menu = QtWidgets.QMenu(display)
        menu.setStyleSheet(f"""
            QMenu {{
                background-color: {self.colors['bg_primary']};
                color: {self.colors['text']};
                border: 1px solid {self.colors['accent']};
                font-size: {self.base_font_size - 1}px;
            }}
            QMenu::item:selected {{
                background-color: {self.colors['accent']};
            }}
        """)
        
        add_action = menu.addAction("Add Task")
        edit_action = menu.addAction("Edit All Content")
        clear_action = menu.addAction("Clear All")
        
        action = menu.exec_(display.mapToGlobal(pos))
        
        if action == add_action:
            self._add_task_dialog(day_key)
        elif action == edit_action:
            self._edit_day_content(day_key)
        elif action == clear_action:
            self._clear_all_tasks(day_key)
    
    def _quick_add_task(self, day_key, line_edit):
        """Add task from quick entry line."""
        text = line_edit.text().strip()
        if not text:
            return
        
        # Add to data
        key = self._iso_key()
        self.data["weeks"][key][day_key].append(text)
        self._save_data()
        
        # Clear input and refresh display
        line_edit.clear()
        line_edit.setFocus()
        self._refresh_day_display(day_key)
    
    def _add_task_dialog(self, day_key):
        """Show add task dialog."""
        text, ok = QtWidgets.QInputDialog.getText(
            self, f"Add Task - {day_key}", "Enter task:"
        )
        
        if ok and text.strip():
            key = self._iso_key()
            self.data["weeks"][key][day_key].append(text.strip())
            self._save_data()
            self._refresh_day_display(day_key)
    
    def _edit_day_content(self, day_key):
        """Edit all content for a day in a large text area."""
        print(f"Editing content for {day_key}")  # Debug print
        
        key = self._iso_key()
        tasks = self.data["weeks"][key].get(day_key, [])
        
        # Join all tasks with newlines for editing
        current_content = "\n".join(tasks)
        
        # Create edit dialog
        dialog = QtWidgets.QDialog(self)
        dialog.setWindowTitle(f"Edit {day_key} Content - W{self.isoweek}")
        dialog.setFixedSize(350, 300)
        dialog.setStyleSheet(f"""
            QDialog {{ 
                background-color: {self.colors['bg_primary']}; 
                color: {self.colors['text']}; 
            }}
        """)
        
        layout = QtWidgets.QVBoxLayout(dialog)
        
        # Instruction label
        instruction = QtWidgets.QLabel("Edit all content for this day (one task per line):")
        instruction.setStyleSheet(f"font-size: {self.base_font_size - 1}px; font-weight: bold;")
        layout.addWidget(instruction)
        
        # Large text edit
        text_edit = QtWidgets.QTextEdit()
        text_edit.setPlainText(current_content)
        text_edit.setStyleSheet(f"""
            QTextEdit {{
                background-color: {self.colors['bg_secondary']};
                border-radius: 4px;
                font-size: {self.base_font_size - 1}px;
                padding: 6px;
                color: {self.colors['text']};
                border: 1px solid {self.colors['accent']};
            }}
        """)
        layout.addWidget(text_edit)
        
        # Buttons
        btn_layout = QtWidgets.QHBoxLayout()
        
        save_btn = QtWidgets.QPushButton("Save")
        save_btn.setStyleSheet(f"background-color: {self.colors['success']}; color: white; font-size: {self.base_font_size - 1}px; padding: 6px 12px;")
        
        def save_handler():
            self._save_day_content(day_key, text_edit.toPlainText(), dialog)
        
        save_btn.clicked.connect(save_handler)
        
        cancel_btn = QtWidgets.QPushButton("Cancel")
        cancel_btn.setStyleSheet(f"background-color: {self.colors['danger']}; color: white; font-size: {self.base_font_size - 1}px; padding: 6px 12px;")
        cancel_btn.clicked.connect(dialog.close)
        
        btn_layout.addWidget(save_btn)
        btn_layout.addWidget(cancel_btn)
        layout.addLayout(btn_layout)
        
        text_edit.setFocus()
        dialog.exec_()
    
    def _save_day_content(self, day_key, content, dialog):
        """Save the edited day content."""
        print(f"Saving content for {day_key}: {content}")  # Debug print
        
        # Split content into lines and filter empty ones
        lines = [line.strip() for line in content.split('\n') if line.strip()]
        
        # Update data
        key = self._iso_key()
        self.data["weeks"][key][day_key] = lines
        self._save_data()
        
        # Refresh display and close dialog
        self._refresh_day_display(day_key)
        dialog.close()
    
    def _clear_all_tasks(self, day_key):
        """Clear all tasks for a day."""
        reply = QtWidgets.QMessageBox.question(
            self, "Clear All Tasks",
            f"Clear all tasks for {day_key}?",
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
            QtWidgets.QMessageBox.No
        )
        
        if reply == QtWidgets.QMessageBox.Yes:
            key = self._iso_key()
            self.data["weeks"][key][day_key] = []
            self._save_data()
            self._refresh_day_display(day_key)
    
    def _show_send_message(self):
        """Generate and show formatted message for email/chat."""
        print("Send button clicked!")  # Debug
        
        # Get current week data
        key = self._iso_key()
        week_data = self.data["weeks"].get(key, {})
        
        # Get message settings
        intro = self.data.get("settings", {}).get("message_intro", "Hello, this is my work week...")
        outro = self.data.get("settings", {}).get("message_outro", "Thanks,\nAb.")
        
        # Generate week info
        monday = datetime.date.fromisocalendar(self.isoyear, self.isoweek, 1)
        week_text = f"{monday.strftime('%b')} - W{self.isoweek} - {self.isoyear}"
        
        # Build message
        message_lines = [intro, ""]
        message_lines.append(f"Week: {week_text}")
        
        if self.data.get("current_show"):
            message_lines.append(f"Show: {self.data['current_show']}")
        
        message_lines.append("")
        
        # Add daily tasks
        days = [("Mon", "Monday"), ("Tue", "Tuesday"), ("Wed", "Wednesday"), 
                ("Thu", "Thursday"), ("Fri", "Friday")]
        
        for day_key, day_name in days:
            tasks = week_data.get(day_key, [])
            if tasks:
                task_text = ", ".join(tasks)
                message_lines.append(f"{day_name} = {task_text}")
            else:
                message_lines.append(f"{day_name} = (no tasks)")
        
        message_lines.extend(["", outro])
        
        # Join all lines
        full_message = "\n".join(message_lines)
        
        # Show message dialog
        self._show_message_dialog(full_message)
    
    def _show_message_dialog(self, message):
        """Show dialog with generated message for copying."""
        dialog = QtWidgets.QDialog(self)
        dialog.setWindowTitle("Generated Message")
        dialog.setFixedSize(450, 400)
        dialog.setStyleSheet(f"""
            QDialog {{ 
                background-color: {self.colors['bg_primary']}; 
                color: {self.colors['text']}; 
            }}
        """)
        
        layout = QtWidgets.QVBoxLayout(dialog)
        
        # Instruction label
        instruction = QtWidgets.QLabel("Copy this message for email or chat:")
        instruction.setStyleSheet(f"font-size: {self.base_font_size}px; font-weight: bold;")
        layout.addWidget(instruction)
        
        # Message text area
        text_area = QtWidgets.QTextEdit()
        text_area.setPlainText(message)
        text_area.setStyleSheet(f"""
            QTextEdit {{
                background-color: {self.colors['bg_secondary']};
                border-radius: 4px;
                font-size: {self.base_font_size - 1}px;
                padding: 8px;
                color: {self.colors['text']};
                border: 1px solid {self.colors['accent']};
                font-family: 'Consolas', 'Monaco', monospace;
            }}
        """)
        layout.addWidget(text_area)
        
        # Buttons
        btn_layout = QtWidgets.QHBoxLayout()
        
        copy_btn = QtWidgets.QPushButton("Copy to Clipboard")
        copy_btn.setStyleSheet(f"background-color: {self.colors['success']}; color: white; font-size: {self.base_font_size - 1}px; padding: 6px 12px;")
        copy_btn.clicked.connect(lambda: self._copy_to_clipboard(message))
        
        close_btn = QtWidgets.QPushButton("Close")
        close_btn.setStyleSheet(f"background-color: {self.colors['accent']}; color: white; font-size: {self.base_font_size - 1}px; padding: 6px 12px;")
        close_btn.clicked.connect(dialog.close)
        
        btn_layout.addWidget(copy_btn)
        btn_layout.addWidget(close_btn)
        layout.addLayout(btn_layout)
        
        # Select all text for easy copying
        text_area.selectAll()
        text_area.setFocus()
        
        dialog.exec_()
    
    def _copy_to_clipboard(self, text):
        """Copy text to system clipboard."""
        try:
            clipboard = QtWidgets.QApplication.clipboard()
            clipboard.setText(text)
            
            # Show confirmation
            QtWidgets.QMessageBox.information(
                self, "Copied", 
                "Message copied to clipboard!",
                QtWidgets.QMessageBox.Ok
            )
        except Exception as e:
            QtWidgets.QMessageBox.warning(
                self, "Error", 
                f"Could not copy to clipboard: {str(e)}",
                QtWidgets.QMessageBox.Ok
            )
    
    def _refresh_day_display(self, day_key):
        """Refresh the task display for a specific day."""
        key = self._iso_key()
        tasks = self.data["weeks"][key].get(day_key, [])
        
        # Format tasks with bullet points and extra space between notes
        display_text = ""
        for i, task in enumerate(tasks):
            display_text += f"• {task}\n"
            if i < len(tasks) - 1:  # Add extra space between tasks (except last one)
                display_text += "\n"
        
        # Update display
        display = self.day_widgets[day_key]['display']
        display.setPlainText(display_text.strip())
        
        # Scroll to bottom to show newest tasks
        cursor = display.textCursor()
        cursor.movePosition(QtGui.QTextCursor.End)
        display.setTextCursor(cursor)
    
    def _prev_week(self):
        """Go to previous week."""
        monday = datetime.date.fromisocalendar(self.isoyear, self.isoweek, 1)
        prev_monday = monday - datetime.timedelta(days=7)
        self.isoyear, self.isoweek, _ = prev_monday.isocalendar()
        print(f"Previous week: {prev_monday}, ISO Year: {self.isoyear}, ISO Week: {self.isoweek}")
        self._refresh_week_data()
    
    def _next_week(self):
        """Go to next week."""
        monday = datetime.date.fromisocalendar(self.isoyear, self.isoweek, 1)
        next_monday = monday + datetime.timedelta(days=7)
        self.isoyear, self.isoweek, _ = next_monday.isocalendar()
        print(f"Next week: {next_monday}, ISO Year: {self.isoyear}, ISO Week: {self.isoweek}")
        self._refresh_week_data()
    
    def _go_today(self):
        """Go to current week."""
        today = datetime.date.today()
        self.isoyear, self.isoweek, _ = today.isocalendar()
        print(f"Back to today: {today}, ISO Year: {self.isoyear}, ISO Week: {self.isoweek}")
        self._refresh_week_data()
    
    def _refresh_week_data(self):
        """Refresh UI for current week."""
        self._ensure_week_data()
        
        # Update week label with new format (MMM - W## - YYYY)
        monday = datetime.date.fromisocalendar(self.isoyear, self.isoweek, 1)
        week_text = f"{monday.strftime('%b')} - W{self.isoweek} - {self.isoyear}"
        self.week_label.setText(week_text)
        
        week_info = self._get_week_info()
        self.week_display.setText(f"W{self.isoweek}")
        self.week_display.setToolTip(f"Week {self.isoweek} ({week_info})")
        
        # Update day headers with actual calendar dates and current day highlighting
        week_dates = self._get_week_dates()
        current_day = self._get_current_day_key()
        
        for day_key in ["Mon", "Tue", "Wed", "Thu", "Fri"]:
            if day_key in self.day_headers:
                is_current_day = (day_key == current_day)
                self.day_headers[day_key].setText(f"{day_key} - {week_dates[day_key]}")
                
                # Update styling based on current day
                if is_current_day:
                    # Highlight current day
                    self.day_headers[day_key].setStyleSheet(f"""
                        QLabel {{
                            background-color: {self.colors['success']};
                            color: white;
                            border-radius: 3px;
                            font-size: {self.base_font_size - 2}px;
                            font-weight: bold;
                            padding: 3px;
                            border: 2px solid {self.colors['warning']};
                        }}
                    """)
                else:
                    # Normal day styling
                    self.day_headers[day_key].setStyleSheet(f"""
                        QLabel {{
                            background-color: {self.colors['accent']};
                            color: white;
                            border-radius: 3px;
                            font-size: {self.base_font_size - 2}px;
                            font-weight: bold;
                            padding: 3px;
                        }}
                    """)
        
        # Refresh all day displays
        for day_key in ["Mon", "Tue", "Wed", "Thu", "Fri"]:
            self._refresh_day_display(day_key)
    
    def _refresh_show_combo(self):
        """Refresh show dropdown."""
        current = self.data.get("current_show", "")
        self.show_combo.blockSignals(True)
        self.show_combo.clear()
        self.show_combo.addItem("")
        shows = sorted(self.data.get("shows", {}).keys())
        self.show_combo.addItems(shows)
        if current:
            idx = self.show_combo.findText(current)
            if idx != -1:
                self.show_combo.setCurrentIndex(idx)
        self.show_combo.blockSignals(False)
    
    def _on_show_changed(self, show_name):
        """Handle show change."""
        self.data["current_show"] = show_name
        key = self._iso_key()
        self.data["weeks"][key]["show"] = show_name
        self._save_data()
    
    def _show_settings(self):
        """Show settings dialog with message customization."""
        settings = QtWidgets.QDialog(self)
        settings.setWindowTitle("Settings")
        settings.setFixedSize(450, 420)
        settings.setStyleSheet(f"""
            QDialog {{ 
                background-color: {self.colors['bg_primary']}; 
                color: {self.colors['text']}; 
            }}
        """)
        
        layout = QtWidgets.QVBoxLayout(settings)
        
        # Font size setting
        font_group = QtWidgets.QGroupBox("Font Size")
        font_group.setStyleSheet(f"font-size: {self.base_font_size - 1}px; font-weight: bold;")
        font_layout = QtWidgets.QHBoxLayout(font_group)
        
        font_label = QtWidgets.QLabel("Size:")
        font_spinner = QtWidgets.QSpinBox()
        font_spinner.setRange(10, 24)
        font_spinner.setValue(self.base_font_size)
        font_spinner.setStyleSheet(f"""
            QSpinBox {{
                background-color: {self.colors['bg_secondary']};
                border-radius: 3px;
                padding: 3px;
                font-size: {self.base_font_size - 1}px;
            }}
        """)
        
        apply_font_btn = QtWidgets.QPushButton("Apply")
        apply_font_btn.setStyleSheet(f"background-color: {self.colors['accent']}; color: white; font-size: {self.base_font_size - 2}px;")
        
        def apply_font_handler():
            self._apply_font_size(font_spinner.value())
        
        apply_font_btn.clicked.connect(apply_font_handler)
        
        font_layout.addWidget(font_label)
        font_layout.addWidget(font_spinner)
        font_layout.addWidget(apply_font_btn)
        layout.addWidget(font_group)
        
        # Message settings - NEW!
        message_group = QtWidgets.QGroupBox("Email/Chat Message")
        message_group.setStyleSheet(f"font-size: {self.base_font_size - 1}px; font-weight: bold;")
        message_layout = QtWidgets.QVBoxLayout(message_group)
        
        # Intro message
        intro_label = QtWidgets.QLabel("Intro message:")
        intro_label.setStyleSheet(f"font-size: {self.base_font_size - 2}px;")
        self.intro_edit = QtWidgets.QLineEdit()
        self.intro_edit.setText(self.data.get("settings", {}).get("message_intro", "Hello, this is my work week..."))
        self.intro_edit.setStyleSheet(f"""
            QLineEdit {{
                background-color: {self.colors['bg_secondary']};
                border-radius: 3px;
                padding: 4px;
                font-size: {self.base_font_size - 2}px;
            }}
        """)
        
        # Outro message
        outro_label = QtWidgets.QLabel("Outro message:")
        outro_label.setStyleSheet(f"font-size: {self.base_font_size - 2}px;")
        self.outro_edit = QtWidgets.QTextEdit()
        self.outro_edit.setPlainText(self.data.get("settings", {}).get("message_outro", "Thanks,\nAb."))
        self.outro_edit.setFixedHeight(60)
        self.outro_edit.setStyleSheet(f"""
            QTextEdit {{
                background-color: {self.colors['bg_secondary']};
                border-radius: 3px;
                padding: 4px;
                font-size: {self.base_font_size - 2}px;
            }}
        """)
        
        # Save message settings button
        save_msg_btn = QtWidgets.QPushButton("Save Message Settings")
        save_msg_btn.setStyleSheet(f"background-color: {self.colors['success']}; color: white; font-size: {self.base_font_size - 2}px;")
        
        def save_message_handler():
            self.data["settings"]["message_intro"] = self.intro_edit.text()
            self.data["settings"]["message_outro"] = self.outro_edit.toPlainText()
            self._save_data()
            QtWidgets.QMessageBox.information(settings, "Saved", "Message settings saved!")
        
        save_msg_btn.clicked.connect(save_message_handler)
        
        message_layout.addWidget(intro_label)
        message_layout.addWidget(self.intro_edit)
        message_layout.addWidget(outro_label)
        message_layout.addWidget(self.outro_edit)
        message_layout.addWidget(save_msg_btn)
        layout.addWidget(message_group)
        
        # Show management
        shows_group = QtWidgets.QGroupBox("Shows")
        shows_group.setStyleSheet(f"font-size: {self.base_font_size - 1}px; font-weight: bold;")
        shows_layout = QtWidgets.QVBoxLayout(shows_group)
        
        shows_list = QtWidgets.QListWidget()
        shows_list.setFixedHeight(80)
        shows_list.setStyleSheet(f"""
            QListWidget {{
                background-color: {self.colors['bg_secondary']};
                border-radius: 4px;
                font-size: {self.base_font_size - 2}px;
            }}
        """)
        
        for show in self.data.get("shows", {}).keys():
            shows_list.addItem(show)
        
        shows_layout.addWidget(shows_list)
        
        # Show buttons
        show_btn_layout = QtWidgets.QHBoxLayout()
        
        add_btn = QtWidgets.QPushButton("Add Show")
        add_btn.setStyleSheet(f"background-color: {self.colors['success']}; color: white; font-size: {self.base_font_size - 2}px;")
        
        def add_show_handler():
            self._add_show(shows_list)
        
        add_btn.clicked.connect(add_show_handler)
        
        del_btn = QtWidgets.QPushButton("Delete Show")
        del_btn.setStyleSheet(f"background-color: {self.colors['danger']}; color: white; font-size: {self.base_font_size - 2}px;")
        
        def delete_show_handler():
            self._delete_show(shows_list)
        
        del_btn.clicked.connect(delete_show_handler)
        
        show_btn_layout.addWidget(add_btn)
        show_btn_layout.addWidget(del_btn)
        shows_layout.addLayout(show_btn_layout)
        layout.addWidget(shows_group)
        
        # Close button
        close_btn = QtWidgets.QPushButton("Close")
        close_btn.setStyleSheet(f"background-color: {self.colors['accent']}; color: white; font-size: {self.base_font_size - 1}px; padding: 6px;")
        close_btn.clicked.connect(settings.close)
        layout.addWidget(close_btn)
        
        settings.exec_()
    
    def _apply_font_size(self, new_size):
        """Apply new font size."""
        self.base_font_size = new_size
        self.data["settings"]["font_size"] = new_size
        self._save_data()
        self._update_styles()
    
    def _add_show(self, shows_list):
        """Add new show."""
        name, ok = QtWidgets.QInputDialog.getText(self, "Add Show", "Show name:")
        if ok and name.strip():
            today = datetime.date.today().isoformat()
            self.data.setdefault("shows", {})[name] = {"start": today, "end": ""}
            self._save_data()
            shows_list.addItem(name)
            self._refresh_show_combo()
    
    def _delete_show(self, shows_list):
        """Delete selected show."""
        item = shows_list.currentItem()
        if item:
            name = item.text()
            if name in self.data.get("shows", {}):
                del self.data["shows"][name]
                if self.data.get("current_show") == name:
                    self.data["current_show"] = ""
                self._save_data()
                shows_list.takeItem(shows_list.row(item))
                self._refresh_show_combo()
    
    def _show_help(self):
        """Show help dialog."""
        help_dialog = QtWidgets.QDialog(self)
        help_dialog.setWindowTitle("Help")
        help_dialog.setFixedSize(380, 270)
        help_dialog.setStyleSheet(f"""
            QDialog {{ 
                background-color: {self.colors['bg_primary']}; 
                color: {self.colors['text']}; 
            }}
        """)
        
        layout = QtWidgets.QVBoxLayout(help_dialog)
        
        help_text = QtWidgets.QLabel("""
<b>Calendar Grid Work Week Tracker</b><br><br>
<b>What it does:</b><br>
Track daily tasks in a calendar grid layout with visible task notes<br><br>
<b>How to use:</b><br>
• Type in day text boxes & press Enter for quick add<br>
• Click "Edit" buttons to edit all content for a day<br>
• Click 📧 to generate email/chat message<br>
• Right-click day cells for context menu options<br>
• Navigate weeks with ◀ ▶ buttons<br>
• View actual task content in each day cell<br>
• Adjust font size and messages in Settings ⚙<br>
• Manage shows in Settings ⚙<br><br>
<i>Created by ameneu and AI<br>
September 2025 - v.n01_004</i>
        """)
        help_text.setWordWrap(True)
        help_text.setStyleSheet(f"font-size: {self.base_font_size - 1}px; padding: 6px;")
        
        layout.addWidget(help_text)
        
        close_btn = QtWidgets.QPushButton("Close")
        close_btn.setStyleSheet(f"background-color: {self.colors['accent']}; color: white; font-size: {self.base_font_size - 1}px;")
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
    """Show the calendar grid work week tracker v.004."""
    global work_week_tracker_v4
    try:
        work_week_tracker_v4.close()
        work_week_tracker_v4 = None
        print("Closed previous instance")
    except:
        pass
    
    work_week_tracker_v4 = CalendarGridWorkWeek()
    work_week_tracker_v4.show()
    print("Work Week Tracker v.004 launched!")
    return work_week_tracker_v4


# Auto-executable line
if __name__ == "__main__":
    show_ui()

# ── Callable entry point ──────────────────────────────────────────────────
show = show_ui  # alias — call: import ab_workWeekTracker_v04; ab_workWeekTracker_v04.show()
