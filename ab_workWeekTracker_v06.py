#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_workWeekTracker_v06.py  (was ab_ScriptCollector_v4)
"""
Work Week Tracker - Calendar Grid UI with Weekly Tasks v.n01_006
================================================================

A compact calendar-style work week tracker with visible task notes and weekly task management.
Grid layout showing days side-by-side with actual task content displayed, plus dedicated weekly tasks section.

NEW IN v.n01_006:
    * Tasks toggle button to show/hide weekly tasks section
    * No confirmation popups - direct actions
    * Temporary viewport messages instead of dialogs
    * Darker task input box styling
    * Larger task text (+3px)
    * Tasks section hidden by default

Features:
    * Calendar grid layout (Monday-Friday in columns)
    * Visible task notes in each day cell
    * Week number display with navigation
    * Toggleable weekly tasks with individual action buttons
    * Mark Done (✓), Remove (×), Rename (R) buttons for each task
    * Tasks reset each week but can copy from previous week
    * Project/show management
    * Rapid task entry with Enter key
    * Email/chat message generation including weekly tasks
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
        
        import work_week_tracker_v6
        work_week_tracker_v6.show_ui()

Notes:
    Script created by ameneu and Claude Sonnet 4
    Date: 2025-09-23
    Version: n01_006
"""

import json
import os
import datetime
from functools import partial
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
    """Returns the Maya main window as a QtWidgets.QWidget."""
    ptr = omui.MQtUtil.mainWindow()
    return wrapInstance(int(ptr), QtWidgets.QWidget)


def _documents_path():
    """Get Documents path for data storage."""
    base = os.path.join(os.path.expanduser("~"), "Documents", "AB_mayaScripts", "WorkWeekLogger")
    if not os.path.isdir(base):
        os.makedirs(base, exist_ok=True)
    return base


def show_viewport_message(message, duration=3000):
    """Show temporary message in Maya viewport at bottom."""
    try:
        cmds.inViewMessage(amg=message, pos='botCenter', fade=True, fst=duration, fontSize=16)
    except:
        # Fallback if inViewMessage fails
        print(f"Work Week: {message}")


class WeeklyTaskItem(_AbClickAway, QtWidgets.QWidget):
    """Custom widget for individual weekly tasks with action buttons."""
    
    def __init__(self, task_text, task_id, parent_tracker, is_completed=False):
        """Initialize task item widget."""
        super(WeeklyTaskItem, self).__init__()
        
        self.task_text = task_text
        self.task_id = task_id
        self.parent_tracker = parent_tracker
        self.is_completed = is_completed
        
        self.build_ui()
    
    def build_ui(self):
        """Create the task item UI."""
        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(4, 2, 4, 2)
        layout.setSpacing(4)
        
        # Task text label - increased font size by +3px
        self.task_label = QtWidgets.QLabel(self.task_text)
        self.task_label.setWordWrap(True)
        
        # Apply completed styling if needed
        self.update_task_styling()
        
        layout.addWidget(self.task_label, 1)  # Takes up remaining space
        
        # Action buttons
        colors = self.parent_tracker.colors
        
        # Mark Done button
        self.done_btn = QtWidgets.QPushButton("✓" if not self.is_completed else "↶")
        self.done_btn.setFixedSize(22, 22)
        self.done_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {colors['success'] if not self.is_completed else colors['warning']};
                color: white;
                border-radius: 11px;
                font-size: {self.parent_tracker.base_font_size - 3}px;
                font-weight: bold;
                border: none;
                padding: 0px;
            }}
            QPushButton:hover {{
                background-color: {'#3DBD73' if not self.is_completed else '#F2A659'};
            }}
        """)
        self.done_btn.setToolTip("Mark as done" if not self.is_completed else "Mark as undone")
        self.done_btn.clicked.connect(self.toggle_completion)
        
        # Rename button
        self.rename_btn = QtWidgets.QPushButton("R")
        self.rename_btn.setFixedSize(22, 22)
        self.rename_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {colors['accent']};
                color: white;
                border-radius: 11px;
                font-size: {self.parent_tracker.base_font_size - 4}px;
                font-weight: bold;
                border: none;
                padding: 0px;
            }}
            QPushButton:hover {{
                background-color: {colors['accent_hover']};
            }}
        """)
        self.rename_btn.setToolTip("Rename task")
        self.rename_btn.clicked.connect(self.rename_task)
        
        # Remove button
        self.remove_btn = QtWidgets.QPushButton("×")
        self.remove_btn.setFixedSize(22, 22)
        self.remove_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {colors['danger']};
                color: white;
                border-radius: 11px;
                font-size: {self.parent_tracker.base_font_size - 2}px;
                font-weight: bold;
                border: none;
                padding: 0px;
            }}
            QPushButton:hover {{
                background-color: #D95959;
            }}
        """)
        self.remove_btn.setToolTip("Remove task")
        self.remove_btn.clicked.connect(self.remove_task)
        
        layout.addWidget(self.done_btn)
        layout.addWidget(self.rename_btn)
        layout.addWidget(self.remove_btn)
    
    def update_task_styling(self):
        """Update task label styling based on completion status."""
        colors = self.parent_tracker.colors
        
        if self.is_completed:
            # Completed task styling - strikethrough and muted color, +6px font size, darker background
            self.task_label.setStyleSheet(f"""
                QLabel {{
                    color: {colors['text_muted']};
                    text-decoration: line-through;
                    font-size: {self.parent_tracker.base_font_size + 4}px;
                    background-color: #1E1E1E;
                    padding: 4px;
                    border-radius: 3px;
                }}
            """)
        else:
            # Normal task styling - +6px font size, darker background
            self.task_label.setStyleSheet(f"""
                QLabel {{
                    color: {self.parent_tracker.colors['text']};
                    font-size: {self.parent_tracker.base_font_size + 4}px;
                    background-color: #1E1E1E;
                    padding: 4px;
                    border-radius: 3px;
                }}
            """)
    
    def toggle_completion(self):
        """Toggle task completion status."""
        self.parent_tracker._toggle_weekly_task_completion(self.task_id)
    
    def rename_task(self):
        """Rename the task."""
        self.parent_tracker._rename_weekly_task(self.task_id)
    
    def remove_task(self):
        """Remove the task."""
        self.parent_tracker._remove_weekly_task(self.task_id)


class CalendarGridWorkWeek(QtWidgets.QWidget):
    """
    Calendar-style work week tracker with visible task notes and weekly tasks.
    
    Grid layout showing days side-by-side like a traditional calendar
    with actual task content visible in each day cell, plus toggleable weekly task management.
    """
    
    def __init__(self, parent=None):
        """Initialize the calendar grid work week tracker."""
        super(CalendarGridWorkWeek, self).__init__(parent or maya_main_window())
        
        # Window properties - base size without weekly tasks
        self.window_title = "Work Week v.006"
        self.setWindowTitle(self.window_title)
        self.setWindowFlags(QtCore.Qt.FramelessWindowHint | QtCore.Qt.Window)
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        
        # Drag functionality
        self._drag_pos = None
        self.collapsed_height = 60   # Even smaller since we hide more content
        self.base_window_height = 300  # Base height without tasks
        self.expanded_window_height = 480  # Height with tasks
        self.setFixedSize(420, self.base_window_height)  # Start with base size
        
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
        
        # Current week tracking
        today = datetime.date.today()
        self.isoyear, self.isoweek, _ = today.isocalendar()
        
        # Debug: Print current date info for verification
        print(f"Work Week Tracker v.006 - Today: {today}, ISO Year: {self.isoyear}, ISO Week: {self.isoweek}")
        
        # Day widgets storage
        self.day_widgets = {}
        
        # Font size (fixed at 15px)
        self.base_font_size = 15
        
        # Weekly tasks widgets
        self.weekly_tasks_list = None
        self.weekly_tasks_frame = None
        self.tasks_toggle_btn = None
        
        # Main content widgets
        self.calendar_frame = None
        self.title_btn = None
        self.header2_widget = None  # Store reference to second header row
        
        # UI visibility states - start with normal view
        self.tasks_visible = self.data.get("settings", {}).get("tasks_visible", False)
        self.view_collapsed = self.data.get("settings", {}).get("view_collapsed", False)
        
        self.build_ui()
        self._refresh_week_data()
    
    def _load_data(self):
        """Load data from JSON file."""
        default_data = {
            "current_show": "",
            "shows": {},
            "weeks": {},
            "settings": {
                "message_intro": "Hello, this is my work week...",
                "message_outro": "Thanks,\nAb.",
                "tasks_visible": False,  # Setting for tasks visibility
                "view_collapsed": False  # New setting for main view collapse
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
                    # Ensure all settings exist
                    for key, value in default_data["settings"].items():
                        if key not in data["settings"]:
                            data["settings"][key] = value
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
        """Ensure current week data exists including weekly tasks."""
        key = self._iso_key()
        if key not in self.data["weeks"]:
            self.data["weeks"][key] = {
                "show": self.data.get("current_show", ""),
                "Mon": [], "Tue": [], "Wed": [], "Thu": [], "Fri": [],
                "weekly_tasks": []  # Weekly tasks storage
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
    
    def _toggle_main_view(self):
        """Toggle the main view between collapsed and normal."""
        self.view_collapsed = not self.view_collapsed
        
        # Save preference
        self.data["settings"]["view_collapsed"] = self.view_collapsed
        self._save_data()
        
        # Update UI
        self._update_main_view_visibility()
        
        # Show viewport message
        status = "collapsed" if self.view_collapsed else "expanded"
        show_viewport_message(f"Main view {status}")

    def _toggle_tasks_section(self):
        """Toggle the visibility of the weekly tasks section."""
        self.tasks_visible = not self.tasks_visible
        
        # Save preference
        self.data["settings"]["tasks_visible"] = self.tasks_visible
        self._save_data()
        
        # Update UI
        self._update_tasks_visibility()
        
        # Show viewport message
        status = "shown" if self.tasks_visible else "hidden"
        show_viewport_message(f"Weekly tasks {status}")
    
    def _update_main_view_visibility(self):
        """Update the visibility of the main calendar and tasks sections."""
        # Update second header row visibility (show/tasks/navigation)
        if self.header2_widget:
            self.header2_widget.setVisible(not self.view_collapsed)
        
        # Update calendar frame visibility
        if self.calendar_frame:
            self.calendar_frame.setVisible(not self.view_collapsed)
        
        # Update tasks frame visibility (only show if not collapsed AND tasks are enabled)
        if self.weekly_tasks_frame:
            self.weekly_tasks_frame.setVisible(not self.view_collapsed and self.tasks_visible)
        
        # Update window size based on current state
        if self.view_collapsed:
            self.setFixedSize(420, self.collapsed_height)
        elif self.tasks_visible:
            self.setFixedSize(420, self.expanded_window_height)
        else:
            self.setFixedSize(420, self.base_window_height)
        
        # Update title button appearance
        if self.title_btn:
            if self.view_collapsed:
                self.title_btn.setStyleSheet(f"""
                    QPushButton {{
                        font-size: {self.base_font_size + 1}px; 
                        font-weight: bold;
                        background-color: {self.colors['success']};
                        color: white;
                        border-radius: 4px;
                        padding: 2px 8px;
                        border: none;
                    }}
                    QPushButton:hover {{
                        background-color: #3DBD73;
                    }}
                """)
            else:
                self.title_btn.setStyleSheet(f"""
                    QPushButton {{
                        font-size: {self.base_font_size + 1}px; 
                        font-weight: bold;
                        background-color: transparent;
                        color: {self.colors['text']};
                        border: none;
                        padding: 2px 8px;
                    }}
                    QPushButton:hover {{
                        background-color: {self.colors['bg_secondary']};
                        border-radius: 4px;
                    }}
                """)

    def _update_tasks_visibility(self):
        """Update the visibility of the tasks section and window size."""
        if self.weekly_tasks_frame:
            # Only show tasks if not collapsed AND tasks are enabled
            self.weekly_tasks_frame.setVisible(not self.view_collapsed and self.tasks_visible)
        
        # Update window size based on current states
        if self.view_collapsed:
            self.setFixedSize(420, self.collapsed_height)
        elif self.tasks_visible:
            self.setFixedSize(420, self.expanded_window_height)
        else:
            self.setFixedSize(420, self.base_window_height)
        
        # Update button appearance
        if self.tasks_toggle_btn:
            if self.tasks_visible:
                self.tasks_toggle_btn.setStyleSheet(f"""
                    QPushButton {{
                        background-color: {self.colors['success']};
                        color: white;
                        font-size: {self.base_font_size - 2}px;
                        padding: 2px 6px;
                        border-radius: 3px;
                    }}
                    QPushButton:hover {{
                        background-color: #3DBD73;
                    }}
                """)
            else:
                self.tasks_toggle_btn.setStyleSheet(f"""
                    QPushButton {{
                        background-color: {self.colors['bg_secondary']};
                        color: {self.colors['text']};
                        font-size: {self.base_font_size - 2}px;
                        padding: 2px 6px;
                        border-radius: 3px;
                    }}
                    QPushButton:hover {{
                        border: 1px solid {self.colors['accent']};
                    }}
                """)
    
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
            
            QListWidget {{
                background-color: {self.colors['bg_primary']};
                border: 1px solid {self.colors['bg_secondary']};
                border-radius: 4px;
                outline: none;
                padding: 2px;
            }}
            
            QListWidget::item {{
                border: none;
                padding: 1px;
                margin: 1px 0px;
            }}
            
            QListWidget::item:selected {{
                background-color: transparent;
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
        """Create the calendar grid user interface with weekly tasks."""
        # Apply initial styles
        self._update_styles()
        
        # Main layout
        main_layout = QtWidgets.QVBoxLayout(self)
        main_layout.setContentsMargins(6, 6, 6, 6)
        main_layout.setSpacing(4)
        
        # Create UI sections
        self._create_header(main_layout)
        self._create_calendar_grid(main_layout)
        self._create_weekly_tasks_section(main_layout)
        
        # Initial visibility states - apply both main view and tasks visibility
        self._update_main_view_visibility()
        self._update_tasks_visibility()
    
    def _create_header(self, parent_layout):
        """Create compact header with week info and controls."""
        # Header row 1: Title and icons
        header1_layout = QtWidgets.QHBoxLayout()
        header1_layout.setSpacing(3)
        
        # Week number - shows month, week, year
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
        
        # Title - make it a clickable button for collapsing
        self.title_btn = QtWidgets.QPushButton("WORK WEEK")
        self.title_btn.setStyleSheet(f"""
            QPushButton {{
                font-size: {self.base_font_size + 1}px; 
                font-weight: bold;
                background-color: transparent;
                color: {self.colors['text']};
                border: none;
                padding: 2px 8px;
            }}
            QPushButton:hover {{
                background-color: {self.colors['bg_secondary']};
                border-radius: 4px;
            }}
        """)
        self.title_btn.clicked.connect(self._toggle_main_view)
        self.title_btn.setToolTip("Click to collapse/expand main view")
        
        # Send button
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
        header1_layout.addWidget(self.title_btn)  # Changed from title_label to title_btn
        header1_layout.addStretch()
        header1_layout.addWidget(send_btn)
        header1_layout.addWidget(settings_btn)
        header1_layout.addWidget(help_btn)
        header1_layout.addWidget(close_btn)
        
        # Header row 2: Show, Tasks toggle, and navigation - wrap in widget for visibility control
        self.header2_widget = QtWidgets.QWidget()
        header2_layout = QtWidgets.QHBoxLayout(self.header2_widget)
        header2_layout.setContentsMargins(0, 0, 0, 0)
        header2_layout.setSpacing(3)
        
        # Show selector - make label a button
        show_btn = QtWidgets.QPushButton("Show:")
        show_btn.setFixedWidth(45)
        show_btn.setFixedHeight(24)
        show_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['bg_secondary']};
                color: {self.colors['text']};
                border-radius: 3px;
                padding: 2px 4px;
                font-size: {self.base_font_size - 2}px;
                font-weight: bold;
                text-align: left;
                border: 1px solid {self.colors['bg_secondary']};
            }}
            QPushButton:hover {{
                border: 1px solid {self.colors['accent']};
                background-color: {self.colors['accent']};
                color: white;
            }}
        """)
        show_btn.clicked.connect(self._show_show_manager)
        show_btn.setToolTip("Click to manage shows")
        
        self.show_combo = QtWidgets.QComboBox()
        self.show_combo.setFixedHeight(24)
        self._refresh_show_combo()
        self.show_combo.currentTextChanged.connect(self._on_show_changed)
        
        # Tasks toggle button - NEW!
        self.tasks_toggle_btn = QtWidgets.QPushButton("Tasks")
        self.tasks_toggle_btn.setFixedHeight(24)
        self.tasks_toggle_btn.clicked.connect(self._toggle_tasks_section)
        self.tasks_toggle_btn.setToolTip("Toggle weekly tasks section")
        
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
        
        header2_layout.addWidget(show_btn)
        header2_layout.addWidget(self.show_combo)
        header2_layout.addWidget(self.tasks_toggle_btn)  # NEW! Tasks toggle button
        header2_layout.addStretch()
        header2_layout.addWidget(prev_btn)
        header2_layout.addWidget(self.week_display)
        header2_layout.addWidget(next_btn)
        header2_layout.addWidget(today_btn)
        
        parent_layout.addLayout(header1_layout)
        parent_layout.addWidget(self.header2_widget)  # Add as widget instead of layout
    
    def _create_calendar_grid(self, parent_layout):
        """Create the main calendar grid like traditional calendar."""
        # Calendar container - store as instance variable for visibility control
        self.calendar_frame = QtWidgets.QFrame()
        self.calendar_frame.setStyleSheet(f"""
            QFrame {{
                background-color: {self.colors['bg_secondary']};
                border-radius: 6px;
                padding: 4px;
            }}
        """)
        
        calendar_layout = QtWidgets.QVBoxLayout(self.calendar_frame)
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
        
        # Edit and copy buttons row - single row with Ed and <-- side by side
        buttons_layout = QtWidgets.QHBoxLayout()
        buttons_layout.setSpacing(1)
        
        for i, (day_key, day_name) in enumerate(days):
            # Container for day buttons - horizontal layout
            day_buttons = QtWidgets.QHBoxLayout()
            day_buttons.setSpacing(1)
            day_buttons.setContentsMargins(0, 0, 0, 0)
            
            # Edit button - shortened to "Ed"
            edit_btn = QtWidgets.QPushButton("Ed")
            edit_btn.setFixedSize(30, 20)  # Fixed width for consistent layout
            edit_btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {self.colors['warning']};
                    color: white;
                    font-size: {self.base_font_size - 3}px;
                    font-weight: bold;
                }}
                QPushButton:hover {{
                    background-color: #F2A659;
                }}
            """)
            
            # Copy previous day button
            copy_btn = QtWidgets.QPushButton("<--")
            copy_btn.setFixedSize(30, 20)  # Fixed width for consistent layout
            copy_btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {self.colors['accent']};
                    color: white;
                    font-size: {self.base_font_size - 4}px;
                    font-weight: bold;
                }}
                QPushButton:hover {{
                    background-color: {self.colors['accent_hover']};
                }}
            """)
            copy_btn.setToolTip("Copy from previous day")
            
            # Create handlers
            def make_edit_handler(dk):
                def handler():
                    self._edit_day_content(dk)
                return handler
            
            def make_copy_handler(dk, day_index):
                def handler():
                    self._copy_from_previous_day(dk, day_index)
                return handler
            
            edit_btn.clicked.connect(make_edit_handler(day_key))
            copy_btn.clicked.connect(make_copy_handler(day_key, i))
            
            day_buttons.addWidget(edit_btn)
            day_buttons.addWidget(copy_btn)
            
            # Add to main layout
            day_widget = QtWidgets.QWidget()
            day_widget.setLayout(day_buttons)
            buttons_layout.addWidget(day_widget)
        
        calendar_layout.addLayout(buttons_layout)
        
        parent_layout.addWidget(self.calendar_frame)
    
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
        task_display.setFixedHeight(80)
        task_display.setStyleSheet(f"""
            QTextEdit {{
                background-color: {self.colors['bg_primary']};
                border: none;
                font-size: {self.base_font_size - 3}px;
                color: {self.colors['text']};
                padding: 2px;
            }}
        """)
        task_display.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAsNeeded)
        task_display.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        
        # Quick add input
        quick_input = QtWidgets.QLineEdit()
        quick_input.setPlaceholderText("Type & Enter...")
        quick_input.setFixedHeight(18)
        quick_input.setStyleSheet(f"""
            QLineEdit {{
                font-size: {self.base_font_size - 3}px;
                padding: 2px;
            }}
        """)
        
        # Quick add handler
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
    
    def _create_weekly_tasks_section(self, parent_layout):
        """Create the weekly tasks section with individual task management."""
        # Weekly tasks frame
        self.weekly_tasks_frame = QtWidgets.QFrame()
        self.weekly_tasks_frame.setStyleSheet(f"""
            QFrame {{
                background-color: {self.colors['bg_secondary']};
                border-radius: 6px;
                padding: 4px;
            }}
        """)
        
        tasks_layout = QtWidgets.QVBoxLayout(self.weekly_tasks_frame)
        tasks_layout.setContentsMargins(4, 4, 4, 4)
        tasks_layout.setSpacing(3)
        
        # Section header with copy from previous week button
        header_layout = QtWidgets.QHBoxLayout()
        header_layout.setSpacing(4)
        
        section_title = QtWidgets.QLabel("Week Tasks:")
        section_title.setStyleSheet(f"""
            QLabel {{
                font-size: {self.base_font_size - 1}px;
                font-weight: bold;
                color: {self.colors['text']};
            }}
        """)
        
        # "<--Same" button to copy from previous week
        copy_prev_btn = QtWidgets.QPushButton("<--Same")
        copy_prev_btn.setFixedHeight(22)
        copy_prev_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['warning']};
                color: white;
                font-size: {self.base_font_size - 3}px;
                padding: 2px 6px;
            }}
            QPushButton:hover {{
                background-color: #F2A659;
            }}
        """)
        copy_prev_btn.clicked.connect(self._copy_from_previous_week)
        copy_prev_btn.setToolTip("Copy tasks from previous week")
        
        header_layout.addWidget(section_title)
        header_layout.addStretch()
        header_layout.addWidget(copy_prev_btn)
        
        tasks_layout.addLayout(header_layout)
        
        # Task input area - darker styling for better visibility
        input_layout = QtWidgets.QHBoxLayout()
        input_layout.setSpacing(3)
        
        self.weekly_task_input = QtWidgets.QLineEdit()
        self.weekly_task_input.setPlaceholderText("Type new task & press Enter...")
        self.weekly_task_input.setFixedHeight(22)
        # Darker styling for the task input box
        self.weekly_task_input.setStyleSheet(f"""
            QLineEdit {{
                background-color: {self.colors['bg_primary']};
                border: 2px solid {self.colors['accent']};
                border-radius: 4px;
                padding: 4px 6px;
                font-size: {self.base_font_size - 1}px;
                color: {self.colors['text']};
                font-weight: bold;
            }}
            QLineEdit:focus {{
                border: 2px solid {self.colors['accent_hover']};
                background-color: #2A2A2A;
            }}
        """)
        self.weekly_task_input.returnPressed.connect(self._add_weekly_task)
        
        input_layout.addWidget(self.weekly_task_input)
        tasks_layout.addLayout(input_layout)
        
        # Task list widget
        self.weekly_tasks_list = QtWidgets.QListWidget()
        self.weekly_tasks_list.setFixedHeight(120)
        self.weekly_tasks_list.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAsNeeded)
        self.weekly_tasks_list.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        
        tasks_layout.addWidget(self.weekly_tasks_list)
        
        parent_layout.addWidget(self.weekly_tasks_frame)
    
    def _refresh_weekly_tasks(self):
        """Refresh the weekly tasks list widget."""
        self.weekly_tasks_list.clear()
        
        key = self._iso_key()
        weekly_tasks = self.data["weeks"][key].get("weekly_tasks", [])
        
        for i, task_data in enumerate(weekly_tasks):
            # Handle both old format (string) and new format (dict)
            if isinstance(task_data, str):
                # Convert old format to new format
                task_text = task_data
                is_completed = False
                task_id = i
                # Update data to new format
                weekly_tasks[i] = {
                    "text": task_text,
                    "completed": is_completed,
                    "id": task_id
                }
            else:
                # New format
                task_text = task_data.get("text", "")
                is_completed = task_data.get("completed", False)
                task_id = task_data.get("id", i)
            
            # Create list item
            item = QtWidgets.QListWidgetItem()
            
            # Create custom widget for task
            task_widget = WeeklyTaskItem(task_text, task_id, self, is_completed)
            
            # Set item size to match widget
            item.setSizeHint(task_widget.sizeHint())
            
            # Add to list and set widget
            self.weekly_tasks_list.addItem(item)
            self.weekly_tasks_list.setItemWidget(item, task_widget)
        
        # Save any format updates
        if weekly_tasks:
            self.data["weeks"][key]["weekly_tasks"] = weekly_tasks
            self._save_data()
    
    def _add_weekly_task(self):
        """Add new weekly task."""
        task_text = self.weekly_task_input.text().strip()
        if not task_text:
            return
        
        key = self._iso_key()
        weekly_tasks = self.data["weeks"][key].get("weekly_tasks", [])
        
        # Generate unique ID
        task_id = max([t.get("id", 0) if isinstance(t, dict) else i for i, t in enumerate(weekly_tasks)], default=-1) + 1
        
        # Add new task in new format
        new_task = {
            "text": task_text,
            "completed": False,
            "id": task_id
        }
        
        weekly_tasks.append(new_task)
        self.data["weeks"][key]["weekly_tasks"] = weekly_tasks
        self._save_data()
        
        # Clear input and refresh
        self.weekly_task_input.clear()
        self.weekly_task_input.setFocus()
        self._refresh_weekly_tasks()
    
    def _toggle_weekly_task_completion(self, task_id):
        """Toggle completion status of a weekly task."""
        key = self._iso_key()
        weekly_tasks = self.data["weeks"][key].get("weekly_tasks", [])
        
        for i, task_data in enumerate(weekly_tasks):
            if isinstance(task_data, dict) and task_data.get("id") == task_id:
                weekly_tasks[i]["completed"] = not weekly_tasks[i].get("completed", False)
                break
        
        self.data["weeks"][key]["weekly_tasks"] = weekly_tasks
        self._save_data()
        self._refresh_weekly_tasks()
    
    def _rename_weekly_task(self, task_id):
        """Rename a weekly task."""
        key = self._iso_key()
        weekly_tasks = self.data["weeks"][key].get("weekly_tasks", [])
        
        # Find current task text
        current_text = ""
        for task_data in weekly_tasks:
            if isinstance(task_data, dict) and task_data.get("id") == task_id:
                current_text = task_data.get("text", "")
                break
        
        # Get new text
        new_text, ok = QtWidgets.QInputDialog.getText(
            self, "Rename Task", "Enter new task text:", 
            QtWidgets.QLineEdit.Normal, current_text
        )
        
        if ok and new_text.strip():
            # Update task
            for i, task_data in enumerate(weekly_tasks):
                if isinstance(task_data, dict) and task_data.get("id") == task_id:
                    weekly_tasks[i]["text"] = new_text.strip()
                    break
            
            self.data["weeks"][key]["weekly_tasks"] = weekly_tasks
            self._save_data()
            self._refresh_weekly_tasks()
    
    def _remove_weekly_task(self, task_id):
        """Remove a weekly task - no confirmation dialog."""
        key = self._iso_key()
        weekly_tasks = self.data["weeks"][key].get("weekly_tasks", [])
        
        # Remove task with matching ID
        weekly_tasks = [task for task in weekly_tasks 
                      if not (isinstance(task, dict) and task.get("id") == task_id)]
        
        self.data["weeks"][key]["weekly_tasks"] = weekly_tasks
        self._save_data()
        self._refresh_weekly_tasks()
        
        # Show viewport message
        show_viewport_message("Task removed")
    
    def _copy_from_previous_day(self, day_key, day_index):
        """Copy tasks from the previous day."""
        days = ["Mon", "Tue", "Wed", "Thu", "Fri"]
        
        if day_index == 0:  # Monday - copy from Friday of previous week
            # Calculate previous week
            monday = datetime.date.fromisocalendar(self.isoyear, self.isoweek, 1)
            prev_monday = monday - datetime.timedelta(days=7)
            prev_year, prev_week, _ = prev_monday.isocalendar()
            prev_key = f"{prev_year}-W{prev_week:02d}"
            source_day = "Fri"
            
            # Check if previous week data exists
            if prev_key not in self.data["weeks"]:
                show_viewport_message("No previous week data found")
                return
            
            source_tasks = self.data["weeks"][prev_key].get(source_day, [])
            source_name = f"Fri (prev week)"
            
        else:  # Copy from previous day in same week
            source_day = days[day_index - 1]
            key = self._iso_key()
            source_tasks = self.data["weeks"][key].get(source_day, [])
            source_name = source_day
        
        if not source_tasks:
            show_viewport_message(f"No tasks in {source_name}")
            return
        
        # Copy tasks to current day
        key = self._iso_key()
        current_tasks = self.data["weeks"][key].get(day_key, [])
        
        # Add copied tasks to current day (don't replace, append)
        copied_tasks = source_tasks.copy()
        current_tasks.extend(copied_tasks)
        
        self.data["weeks"][key][day_key] = current_tasks
        self._save_data()
        
        # Refresh display and show message
        self._refresh_day_display(day_key)
        show_viewport_message(f"Copied {len(copied_tasks)} task(s) from {source_name}")

    def _copy_from_previous_week(self):
        """Copy weekly tasks from the previous week - no confirmation popup."""
        # Calculate previous week
        monday = datetime.date.fromisocalendar(self.isoyear, self.isoweek, 1)
        prev_monday = monday - datetime.timedelta(days=7)
        prev_year, prev_week, _ = prev_monday.isocalendar()
        prev_key = f"{prev_year}-W{prev_week:02d}"
        
        # Check if previous week data exists
        if prev_key not in self.data["weeks"]:
            show_viewport_message("No previous week data found")
            return
        
        prev_weekly_tasks = self.data["weeks"][prev_key].get("weekly_tasks", [])
        
        if not prev_weekly_tasks:
            show_viewport_message("No tasks in previous week")
            return
        
        # Copy tasks (reset completion status and update IDs)
        key = self._iso_key()
        current_weekly_tasks = self.data["weeks"][key].get("weekly_tasks", [])
        
        # Generate new IDs starting from highest current ID + 1
        max_id = max([t.get("id", 0) if isinstance(t, dict) else i 
                     for i, t in enumerate(current_weekly_tasks)], default=-1)
        
        copied_tasks = []
        for i, prev_task in enumerate(prev_weekly_tasks):
            if isinstance(prev_task, dict):
                # Copy task but reset completion and update ID
                copied_task = {
                    "text": prev_task.get("text", ""),
                    "completed": False,  # Reset completion
                    "id": max_id + i + 1
                }
            else:
                # Handle old format
                copied_task = {
                    "text": str(prev_task),
                    "completed": False,
                    "id": max_id + i + 1
                }
            copied_tasks.append(copied_task)
        
        # Add to current week
        current_weekly_tasks.extend(copied_tasks)
        self.data["weeks"][key]["weekly_tasks"] = current_weekly_tasks
        self._save_data()
        
        # Refresh and show message
        self._refresh_weekly_tasks()
        show_viewport_message(f"Copied {len(copied_tasks)} task(s) from previous week")
    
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
        """Clear all tasks for a day - no confirmation."""
        key = self._iso_key()
        self.data["weeks"][key][day_key] = []
        self._save_data()
        self._refresh_day_display(day_key)
        
        # Show viewport message
        show_viewport_message(f"{day_key} tasks cleared")
    
    def _calculate_task_analytics(self, week_data):
        """Calculate days spent on each task with fractional counting."""
        task_totals = {}
        days = [("Mon", "Monday"), ("Tue", "Tuesday"), ("Wed", "Wednesday"), 
                ("Thu", "Thursday"), ("Fri", "Friday")]
        
        for day_key, day_name in days:
            daily_tasks = week_data.get(day_key, [])
            if daily_tasks:
                # Split all tasks and clean them up
                all_tasks_for_day = []
                for task_entry in daily_tasks:
                    # Split by comma and clean up each task
                    tasks = [task.strip() for task in task_entry.replace(',', ',').split(',') if task.strip()]
                    all_tasks_for_day.extend(tasks)
                
                # Remove duplicates for the day (in case same task listed multiple times)
                unique_tasks_for_day = list(set(all_tasks_for_day))
                
                if unique_tasks_for_day:
                    # Calculate fractional day for each unique task
                    fraction_per_task = 1.0 / len(unique_tasks_for_day)
                    
                    for task in unique_tasks_for_day:
                        if task not in task_totals:
                            task_totals[task] = 0.0
                        task_totals[task] += fraction_per_task
        
        return task_totals
    
    def _format_task_analytics(self, task_totals):
        """Format task analytics into readable text."""
        if not task_totals:
            return ""
        
        # Sort by days (descending) then alphabetically
        sorted_tasks = sorted(task_totals.items(), key=lambda x: (-x[1], x[0].lower()))
        
        analytics_lines = ["", "Time Breakdown:"]
        
        for task, days in sorted_tasks:
            # Format days nicely
            if days == int(days):
                day_str = f"{int(days)} day{'s' if days != 1 else ''}"
            else:
                day_str = f"{days:.1f} days"
            
            analytics_lines.append(f"{day_str} = {task}")
        
        return "\n".join(analytics_lines)

    def _show_send_message(self):
        """Generate and show formatted message for email/chat including weekly tasks and analytics."""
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
        
        # Add show and production info
        current_show = self.data.get("current_show", "")
        if current_show:
            show_data = self.data.get("shows", {}).get(current_show, {})
            production = show_data.get("production", "")
            if production:
                message_lines.append(f"Show: {current_show} [{production}]")
            else:
                message_lines.append(f"Show: {current_show}")
        
        message_lines.append("")
        
        # Add weekly tasks if any
        weekly_tasks = week_data.get("weekly_tasks", [])
        if weekly_tasks:
            message_lines.append("Weekly Tasks:")
            for task_data in weekly_tasks:
                if isinstance(task_data, dict):
                    task_text = task_data.get("text", "")
                    is_completed = task_data.get("completed", False)
                    status = "✓" if is_completed else "○"
                    message_lines.append(f"  {status} {task_text}")
                else:
                    message_lines.append(f"  ○ {task_data}")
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
        
        # Add task analytics
        task_totals = self._calculate_task_analytics(week_data)
        analytics_text = self._format_task_analytics(task_totals)
        if analytics_text:
            message_lines.append(analytics_text)
        
        message_lines.extend(["", outro])
        
        # Join all lines
        full_message = "\n".join(message_lines)
        
        # Show message dialog
        self._show_message_dialog(full_message)
    
    def _show_message_dialog(self, message):
        """Show dialog with generated message for copying."""
        dialog = QtWidgets.QDialog()  # Remove parent to avoid positioning issues
        dialog.setWindowTitle("Generated Message")
        dialog.setFixedSize(480, 420)
        dialog.setStyleSheet(f"""
            QDialog {{ 
                background-color: {self.colors['bg_primary']}; 
                color: {self.colors['text']}; 
            }}
        """)
        
        # Position dialog to the right of main window with better calculation
        main_rect = self.geometry()
        main_global_pos = self.mapToGlobal(self.rect().topLeft())
        
        x = main_global_pos.x() + main_rect.width() + 15
        y = main_global_pos.y()
        
        # Check screen boundaries
        desktop = QtWidgets.QApplication.desktop()
        screen_rect = desktop.availableGeometry()
        if x + 480 > screen_rect.right():
            x = main_global_pos.x() - 495  # Position to the left
        
        dialog.move(x, y)
        
        layout = QtWidgets.QVBoxLayout(dialog)
        layout.setSpacing(12)
        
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
        btn_layout.setSpacing(8)
        
        send_btn = QtWidgets.QPushButton("SEND")
        send_btn.setFixedHeight(35)
        send_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['success']};
                color: white;
                font-size: {self.base_font_size}px;
                font-weight: bold;
                padding: 8px 16px;
                border-radius: 6px;
                border: none;
            }}
            QPushButton:hover {{
                background-color: #3DBD73;
            }}
        """)
        send_btn.clicked.connect(lambda: self._copy_to_clipboard(message))
        
        close_btn = QtWidgets.QPushButton("Close")
        close_btn.setFixedHeight(35)
        close_btn.setStyleSheet(f"background-color: {self.colors['accent']}; color: white; font-size: {self.base_font_size - 1}px; padding: 6px 12px;")
        close_btn.clicked.connect(dialog.close)
        
        btn_layout.addWidget(send_btn)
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
            show_viewport_message("Message copied to clipboard!")
        except Exception as e:
            show_viewport_message(f"Could not copy: {str(e)}")
    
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
        self._refresh_week_data()
    
    def _next_week(self):
        """Go to next week."""
        monday = datetime.date.fromisocalendar(self.isoyear, self.isoweek, 1)
        next_monday = monday + datetime.timedelta(days=7)
        self.isoyear, self.isoweek, _ = next_monday.isocalendar()
        self._refresh_week_data()
    
    def _go_today(self):
        """Go to current week."""
        today = datetime.date.today()
        self.isoyear, self.isoweek, _ = today.isocalendar()
        self._refresh_week_data()
    
    def _refresh_week_data(self):
        """Refresh UI for current week including weekly tasks."""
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
        
        # Refresh weekly tasks
        if self.weekly_tasks_list:
            self._refresh_weekly_tasks()
        
        # Update tasks button appearance
        self._update_tasks_visibility()
    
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
    
    def _show_show_manager(self):
        """Show the show management dialog."""
        show_dialog = QtWidgets.QDialog()
        show_dialog.setWindowTitle("Manage Shows")
        show_dialog.setModal(False)
        show_dialog.setFixedSize(450, 350)
        show_dialog.setStyleSheet(f"""
            QDialog {{ 
                background-color: {self.colors['bg_primary']}; 
                color: {self.colors['text']}; 
            }}
        """)
        
        # Position dialog to the right of main window
        main_rect = self.geometry()
        main_global_pos = self.mapToGlobal(self.rect().topLeft())
        
        x = main_global_pos.x() + main_rect.width() + 15
        y = main_global_pos.y()
        
        # Check screen boundaries
        desktop = QtWidgets.QApplication.desktop()
        screen_rect = desktop.availableGeometry()
        if x + 450 > screen_rect.right():
            x = main_global_pos.x() - 465
        
        show_dialog.move(x, y)
        
        layout = QtWidgets.QVBoxLayout(show_dialog)
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)
        
        # Title
        title_label = QtWidgets.QLabel("Shows & Productions")
        title_label.setStyleSheet(f"font-size: {self.base_font_size + 2}px; font-weight: bold;")
        layout.addWidget(title_label)
        
        # Show list and production in horizontal layout
        content_layout = QtWidgets.QHBoxLayout()
        content_layout.setSpacing(20)
        
        # Left side - shows list
        left_layout = QtWidgets.QVBoxLayout()
        left_layout.setSpacing(10)
        
        shows_label = QtWidgets.QLabel("Shows:")
        shows_label.setStyleSheet(f"font-size: {self.base_font_size}px; font-weight: bold;")
        
        shows_list = QtWidgets.QListWidget()
        shows_list.setFixedHeight(150)
        shows_list.setFixedWidth(180)
        shows_list.setStyleSheet(f"""
            QListWidget {{
                background-color: #2A2A2A;
                border: 2px solid {self.colors['accent']};
                border-radius: 5px;
                font-size: {self.base_font_size - 2}px;
                padding: 8px;
                color: white;
            }}
            QListWidget::item {{
                padding: 6px;
                border-radius: 3px;
                margin: 2px 0px;
            }}
            QListWidget::item:selected {{
                background-color: {self.colors['accent']};
            }}
        """)
        
        for show_name, show_data in self.data.get("shows", {}).items():
            production = show_data.get("production", "")
            display_text = f"{show_name}" + (f" [{production}]" if production else "")
            shows_list.addItem(display_text)
        
        left_layout.addWidget(shows_label)
        left_layout.addWidget(shows_list)
        
        # Right side - production field
        right_layout = QtWidgets.QVBoxLayout()
        right_layout.setSpacing(10)
        
        production_label = QtWidgets.QLabel("Production:")
        production_label.setStyleSheet(f"font-size: {self.base_font_size}px; font-weight: bold;")
        
        production_edit = QtWidgets.QLineEdit()
        production_edit.setPlaceholderText("Enter production...")
        production_edit.setFixedHeight(40)
        production_edit.setFixedWidth(180)
        production_edit.setStyleSheet(f"""
            QLineEdit {{
                background-color: #2A2A2A;
                border: 2px solid {self.colors['accent']};
                border-radius: 5px;
                padding: 10px;
                font-size: {self.base_font_size - 1}px;
                color: white;
            }}
            QLineEdit:focus {{
                border: 2px solid {self.colors['accent_hover']};
                background-color: #333333;
            }}
        """)
        
        # Update production when show selected
        def on_show_selected():
            current_item = shows_list.currentItem()
            if current_item:
                show_text = current_item.text()
                show_name = show_text.split(" [")[0]
                show_data = self.data.get("shows", {}).get(show_name, {})
                production = show_data.get("production", "")
                production_edit.setText(production)
        
        shows_list.itemSelectionChanged.connect(on_show_selected)
        
        right_layout.addWidget(production_label)
        right_layout.addWidget(production_edit)
        
        content_layout.addLayout(left_layout)
        content_layout.addLayout(right_layout)
        layout.addLayout(content_layout)
        
        # Buttons
        btn_layout = QtWidgets.QHBoxLayout()
        btn_layout.setSpacing(10)
        
        add_btn = QtWidgets.QPushButton("Add Show")
        add_btn.setFixedHeight(35)
        add_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['success']};
                color: white;
                font-size: {self.base_font_size - 1}px;
                font-weight: bold;
                border-radius: 5px;
                padding: 8px 12px;
            }}
            QPushButton:hover {{
                background-color: #3DBD73;
            }}
        """)
        
        update_btn = QtWidgets.QPushButton("Update Production")
        update_btn.setFixedHeight(35)
        update_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['accent']};
                color: white;
                font-size: {self.base_font_size - 1}px;
                font-weight: bold;
                border-radius: 5px;
                padding: 8px 12px;
            }}
            QPushButton:hover {{
                background-color: {self.colors['accent_hover']};
            }}
        """)
        
        del_btn = QtWidgets.QPushButton("Delete Show")
        del_btn.setFixedHeight(35)
        del_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['danger']};
                color: white;
                font-size: {self.base_font_size - 1}px;
                font-weight: bold;
                border-radius: 5px;
                padding: 8px 12px;
            }}
            QPushButton:hover {{
                background-color: #D95959;
            }}
        """)
        
        close_btn = QtWidgets.QPushButton("Close")
        close_btn.setFixedHeight(35)
        close_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['bg_secondary']};
                color: {self.colors['text']};
                font-size: {self.base_font_size - 1}px;
                font-weight: bold;
                border-radius: 5px;
                padding: 8px 12px;
            }}
            QPushButton:hover {{
                border: 1px solid {self.colors['accent']};
            }}
        """)
        close_btn.clicked.connect(show_dialog.close)
        
        # Connect button handlers with closures to capture widgets
        def add_handler():
            self._add_show_with_production_dialog(shows_list, show_dialog)
        
        def update_handler():
            self._update_show_production_dialog(shows_list, production_edit)
        
        def delete_handler():
            self._delete_show_dialog(shows_list)
        
        add_btn.clicked.connect(add_handler)
        update_btn.clicked.connect(update_handler)
        del_btn.clicked.connect(delete_handler)
        
        btn_layout.addWidget(add_btn)
        btn_layout.addWidget(update_btn)
        btn_layout.addWidget(del_btn)
        layout.addLayout(btn_layout)
        
        layout.addWidget(close_btn)
        
        show_dialog.exec_()

    def _add_show_with_production_dialog(self, shows_list, parent_dialog):
        """Add new show from show manager dialog."""
        name, ok = QtWidgets.QInputDialog.getText(parent_dialog, "Add Show", "Show name:")
        if ok and name.strip():
            production, prod_ok = QtWidgets.QInputDialog.getText(
                parent_dialog, "Add Production", f"Production for '{name.strip()}':", 
                QtWidgets.QLineEdit.Normal, ""
            )
            
            today = datetime.date.today().isoformat()
            show_data = {
                "start": today, 
                "end": "",
                "production": production.strip() if prod_ok else ""
            }
            
            self.data.setdefault("shows", {})[name.strip()] = show_data
            self._save_data()
            
            # Update display
            display_text = f"{name.strip()}" + (f" [{production.strip()}]" if production.strip() else "")
            shows_list.addItem(display_text)
            self._refresh_show_combo()
            
            show_viewport_message(f"Added show: {name.strip()}")

    def _update_show_production_dialog(self, shows_list, production_edit):
        """Update production from show manager dialog."""
        current_item = shows_list.currentItem()
        if not current_item:
            show_viewport_message("No show selected")
            return
        
        show_text = current_item.text()
        show_name = show_text.split(" [")[0]
        new_production = production_edit.text().strip()
        
        if show_name in self.data.get("shows", {}):
            self.data["shows"][show_name]["production"] = new_production
            self._save_data()
            
            # Update current week to use this production if this is the current show
            key = self._iso_key()
            if self.data.get("current_show") == show_name:
                self.data["weeks"][key]["production"] = new_production
                self._save_data()
            
            # Update display
            current_row = shows_list.currentRow()
            display_text = f"{show_name}" + (f" [{new_production}]" if new_production else "")
            shows_list.item(current_row).setText(display_text)
            self._refresh_show_combo()
            
            show_viewport_message(f"Updated production for {show_name}")

    def _delete_show_dialog(self, shows_list):
        """Delete show from show manager dialog."""
        item = shows_list.currentItem()
        if item:
            show_text = item.text()
            show_name = show_text.split(" [")[0]
            
            if show_name in self.data.get("shows", {}):
                del self.data["shows"][show_name]
                if self.data.get("current_show") == show_name:
                    self.data["current_show"] = ""
                self._save_data()
                shows_list.takeItem(shows_list.row(item))
                self._refresh_show_combo()
                show_viewport_message(f"Show '{show_name}' deleted")

    def _show_settings(self):
        """Show settings dialog with message customization."""
        settings = QtWidgets.QDialog()
        settings.setWindowTitle("Settings")
        settings.setModal(False)
        settings.setFixedSize(480, 300)  # Smaller now without show management
        settings.setStyleSheet(f"""
            QDialog {{ 
                background-color: {self.colors['bg_primary']}; 
                color: {self.colors['text']}; 
            }}
        """)
        
        # Position dialog to the right of main window
        main_rect = self.geometry()
        main_global_pos = self.mapToGlobal(self.rect().topLeft())
        
        x = main_global_pos.x() + main_rect.width() + 15
        y = main_global_pos.y()
        
        # Check screen boundaries
        desktop = QtWidgets.QApplication.desktop()
        screen_rect = desktop.availableGeometry()
        if x + 480 > screen_rect.right():
            x = main_global_pos.x() - 495
        
        settings.move(x, y)
        
        layout = QtWidgets.QVBoxLayout(settings)
        layout.setSpacing(20)
        layout.setContentsMargins(20, 20, 20, 20)
        
        # Message settings
        message_group = QtWidgets.QGroupBox("Email/Chat Message")
        message_group.setStyleSheet(f"""
            QGroupBox {{
                font-size: {self.base_font_size - 1}px; 
                font-weight: bold; 
                padding-top: 15px;
                margin-top: 10px;
            }}
            QGroupBox::title {{
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px 0 5px;
            }}
        """)
        message_layout = QtWidgets.QVBoxLayout(message_group)
        message_layout.setSpacing(15)  # Much more spacing between elements
        message_layout.setContentsMargins(15, 20, 15, 15)  # More margins
        
        # Intro message
        intro_label = QtWidgets.QLabel("Intro message:")
        intro_label.setStyleSheet(f"font-size: {self.base_font_size - 1}px; margin-bottom: 5px; color: {self.colors['text']};")
        
        self.intro_edit = QtWidgets.QLineEdit()
        self.intro_edit.setText(self.data.get("settings", {}).get("message_intro", "Hello, this is my work week..."))
        self.intro_edit.setFixedHeight(35)  # Taller input field
        self.intro_edit.setStyleSheet(f"""
            QLineEdit {{
                background-color: #2A2A2A;
                border: 2px solid {self.colors['accent']};
                border-radius: 5px;
                padding: 8px;
                font-size: {self.base_font_size - 1}px;
                color: white;
            }}
            QLineEdit:focus {{
                border: 2px solid {self.colors['accent_hover']};
                background-color: #333333;
            }}
        """)
        
        # Spacing between intro and outro
        spacer1 = QtWidgets.QLabel("")
        spacer1.setFixedHeight(10)
        
        # Outro message
        outro_label = QtWidgets.QLabel("Outro message:")
        outro_label.setStyleSheet(f"font-size: {self.base_font_size - 1}px; margin-bottom: 5px; color: {self.colors['text']};")
        
        self.outro_edit = QtWidgets.QTextEdit()
        self.outro_edit.setPlainText(self.data.get("settings", {}).get("message_outro", "Thanks,\nAb."))
        self.outro_edit.setFixedHeight(80)  # Taller text area
        self.outro_edit.setStyleSheet(f"""
            QTextEdit {{
                background-color: #2A2A2A;
                border: 2px solid {self.colors['accent']};
                border-radius: 5px;
                padding: 8px;
                font-size: {self.base_font_size - 1}px;
                color: white;
            }}
            QTextEdit:focus {{
                border: 2px solid {self.colors['accent_hover']};
                background-color: #333333;
            }}
        """)
        
        # Spacing before button
        spacer2 = QtWidgets.QLabel("")
        spacer2.setFixedHeight(10)
        
        # Save message settings button
        save_msg_btn = QtWidgets.QPushButton("Save Message Settings")
        save_msg_btn.setFixedHeight(35)
        save_msg_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['success']}; 
                color: white; 
                font-size: {self.base_font_size - 1}px;
                font-weight: bold;
                border-radius: 5px;
                border: none;
                padding: 8px;
            }}
            QPushButton:hover {{
                background-color: #3DBD73;
            }}
        """)
        
        def save_message_handler():
            self.data["settings"]["message_intro"] = self.intro_edit.text()
            self.data["settings"]["message_outro"] = self.outro_edit.toPlainText()
            self._save_data()
            show_viewport_message("Message settings saved!")
        
        save_msg_btn.clicked.connect(save_message_handler)
        
        message_layout.addWidget(intro_label)
        message_layout.addWidget(self.intro_edit)
        message_layout.addWidget(spacer1)
        message_layout.addWidget(outro_label)
        message_layout.addWidget(self.outro_edit)
        message_layout.addWidget(spacer2)
        message_layout.addWidget(save_msg_btn)
        layout.addWidget(message_group)
        
        # Show management with productions
        shows_group = QtWidgets.QGroupBox("Shows & Productions")
        shows_group.setStyleSheet(f"""
            QGroupBox {{
                font-size: {self.base_font_size - 1}px; 
                font-weight: bold; 
                padding-top: 25px;
                margin-top: 15px;
                border: 1px solid {self.colors['bg_secondary']};
                border-radius: 5px;
            }}
            QGroupBox::title {{
                subcontrol-origin: margin;
                left: 15px;
                padding: 0 8px 0 8px;
                top: -10px;
            }}
        """)
        shows_layout = QtWidgets.QVBoxLayout(shows_group)
        shows_layout.setSpacing(20)  # Even more spacing
        shows_layout.setContentsMargins(20, 25, 20, 20)  # Much larger margins
        
        # Show list and production field
        show_info_layout = QtWidgets.QHBoxLayout()
        show_info_layout.setSpacing(25)  # More space between left and right panels
        
        # Left side - shows list
        left_layout = QtWidgets.QVBoxLayout()
        left_layout.setSpacing(10)
        
        shows_label = QtWidgets.QLabel("Shows:")
        shows_label.setStyleSheet(f"font-size: {self.base_font_size}px; margin-bottom: 8px; color: {self.colors['text']}; font-weight: bold;")
        
        shows_list = QtWidgets.QListWidget()
        shows_list.setFixedHeight(100)  # Taller list
        shows_list.setFixedWidth(200)  # Wider list
        shows_list.setStyleSheet(f"""
            QListWidget {{
                background-color: #2A2A2A;
                border: 2px solid {self.colors['accent']};
                border-radius: 5px;
                font-size: {self.base_font_size - 2}px;
                padding: 8px;
                color: white;
            }}
            QListWidget::item {{
                padding: 6px;
                border-radius: 3px;
                margin: 2px 0px;
            }}
            QListWidget::item:selected {{
                background-color: {self.colors['accent']};
            }}
        """)
        
        for show_name, show_data in self.data.get("shows", {}).items():
            production = show_data.get("production", "")
            display_text = f"{show_name}" + (f" [{production}]" if production else "")
            shows_list.addItem(display_text)
        
        left_layout.addWidget(shows_label)
        left_layout.addWidget(shows_list)
        
        # Right side - production field
        right_layout = QtWidgets.QVBoxLayout()
        right_layout.setSpacing(10)
        
        production_label = QtWidgets.QLabel("Production:")
        production_label.setStyleSheet(f"font-size: {self.base_font_size}px; margin-bottom: 8px; color: {self.colors['text']}; font-weight: bold;")
        
        self.production_edit = QtWidgets.QLineEdit()
        self.production_edit.setPlaceholderText("Enter production name...")
        self.production_edit.setFixedHeight(40)  # Even taller
        self.production_edit.setFixedWidth(200)  # Wider field
        self.production_edit.setStyleSheet(f"""
            QLineEdit {{
                background-color: #2A2A2A;
                border: 2px solid {self.colors['accent']};
                border-radius: 5px;
                padding: 10px;
                font-size: {self.base_font_size - 1}px;
                color: white;
            }}
            QLineEdit:focus {{
                border: 2px solid {self.colors['accent_hover']};
                background-color: #333333;
            }}
        """)
        
        # Update production field when show selection changes
        def on_show_selection_changed():
            current_item = shows_list.currentItem()
            if current_item:
                show_text = current_item.text()
                show_name = show_text.split(" [")[0]  # Remove production part
                show_data = self.data.get("shows", {}).get(show_name, {})
                production = show_data.get("production", "")
                self.production_edit.setText(production)
        
        shows_list.itemSelectionChanged.connect(on_show_selection_changed)
        
        right_layout.addWidget(production_label)
        right_layout.addWidget(self.production_edit)
        
        show_info_layout.addLayout(left_layout)
        show_info_layout.addLayout(right_layout)
        shows_layout.addLayout(show_info_layout)
        
        # Large spacing before buttons
        spacer3 = QtWidgets.QLabel("")
        spacer3.setFixedHeight(20)
        shows_layout.addWidget(spacer3)
        
        # Show buttons
        show_btn_layout = QtWidgets.QHBoxLayout()
        show_btn_layout.setSpacing(15)  # More space between buttons
        
        add_btn = QtWidgets.QPushButton("Add Show")
        add_btn.setFixedHeight(35)
        add_btn.setFixedWidth(120)
        add_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['success']}; 
                color: white; 
                font-size: {self.base_font_size - 2}px;
                font-weight: bold;
                border-radius: 5px;
                border: none;
                padding: 8px 12px;
            }}
            QPushButton:hover {{
                background-color: #3DBD73;
            }}
        """)
        
        def add_show_handler():
            self._add_show_with_production(shows_list)
        
        add_btn.clicked.connect(add_show_handler)
        
        update_btn = QtWidgets.QPushButton("Update Production")
        update_btn.setFixedHeight(35)
        update_btn.setFixedWidth(140)
        update_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['accent']}; 
                color: white; 
                font-size: {self.base_font_size - 2}px;
                font-weight: bold;
                border-radius: 5px;
                border: none;
                padding: 8px 12px;
            }}
            QPushButton:hover {{
                background-color: {self.colors['accent_hover']};
            }}
        """)
        
        def update_production_handler():
            self._update_show_production(shows_list)
        
        update_btn.clicked.connect(update_production_handler)
        
        del_btn = QtWidgets.QPushButton("Delete Show")
        del_btn.setFixedHeight(35)
        del_btn.setFixedWidth(120)
        del_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['danger']}; 
                color: white; 
                font-size: {self.base_font_size - 2}px;
                font-weight: bold;
                border-radius: 5px;
                border: none;
                padding: 8px 12px;
            }}
            QPushButton:hover {{
                background-color: #D95959;
            }}
        """)
        
        def delete_show_handler():
            self._delete_show(shows_list)
        
        del_btn.clicked.connect(delete_show_handler)
        
        show_btn_layout.addWidget(add_btn)
        show_btn_layout.addWidget(update_btn)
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
        """Apply new font size and update UI immediately."""
        self.base_font_size = new_size
        self.data["settings"]["font_size"] = new_size
        self._save_data()
        
        # Update styles immediately
        self._update_styles()
        
        # Refresh weekly tasks to apply new font size to task items
        if self.weekly_tasks_list:
            self._refresh_weekly_tasks()
        
        # Update main view and tasks button styling
        self._update_main_view_visibility()
        self._update_tasks_visibility()
        
        # Show confirmation
        show_viewport_message(f"Font size changed to {new_size}px")
    
    def _add_show_with_production(self, shows_list):
        """Add new show with production."""
        name, ok = QtWidgets.QInputDialog.getText(self, "Add Show", "Show name:")
        if ok and name.strip():
            production, prod_ok = QtWidgets.QInputDialog.getText(
                self, "Add Production", f"Production for '{name.strip()}':", 
                QtWidgets.QLineEdit.Normal, ""
            )
            
            today = datetime.date.today().isoformat()
            show_data = {
                "start": today, 
                "end": "",
                "production": production.strip() if prod_ok else ""
            }
            
            self.data.setdefault("shows", {})[name.strip()] = show_data
            self._save_data()
            
            # Update display
            display_text = f"{name.strip()}" + (f" [{production.strip()}]" if production.strip() else "")
            shows_list.addItem(display_text)
            self._refresh_show_combo()
            
            show_viewport_message(f"Added show: {name.strip()}")

    def _update_show_production(self, shows_list):
        """Update production for selected show."""
        current_item = shows_list.currentItem()
        if not current_item:
            show_viewport_message("No show selected")
            return
        
        show_text = current_item.text()
        show_name = show_text.split(" [")[0]  # Remove production part
        new_production = self.production_edit.text().strip()
        
        if show_name in self.data.get("shows", {}):
            self.data["shows"][show_name]["production"] = new_production
            self._save_data()
            
            # Update current week to use this production
            key = self._iso_key()
            if self.data.get("current_show") == show_name:
                self.data["weeks"][key]["production"] = new_production
                self._save_data()
            
            # Update display
            current_row = shows_list.currentRow()
            display_text = f"{show_name}" + (f" [{new_production}]" if new_production else "")
            shows_list.item(current_row).setText(display_text)
            
            show_viewport_message(f"Updated production for {show_name}")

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
        """Delete selected show - no confirmation."""
        item = shows_list.currentItem()
        if item:
            show_text = item.text()
            show_name = show_text.split(" [")[0]  # Remove production part
            
            if show_name in self.data.get("shows", {}):
                del self.data["shows"][show_name]
                if self.data.get("current_show") == show_name:
                    self.data["current_show"] = ""
                self._save_data()
                shows_list.takeItem(shows_list.row(item))
                self._refresh_show_combo()
                show_viewport_message(f"Show '{show_name}' deleted")
    
    def _show_help(self):
        """Show help dialog."""
        help_dialog = QtWidgets.QDialog(self)
        help_dialog.setWindowTitle("Help")
        help_dialog.setFixedSize(400, 340)
        help_dialog.setStyleSheet(f"""
            QDialog {{ 
                background-color: {self.colors['bg_primary']}; 
                color: {self.colors['text']}; 
            }}
        """)
        
        layout = QtWidgets.QVBoxLayout(help_dialog)
        
        help_text = QtWidgets.QLabel("""
<b>Work Week Tracker with Weekly Tasks v.006</b><br><br>
<b>What it does:</b><br>
Track daily tasks in a calendar grid layout with visible task notes<br>
PLUS manage weekly tasks with individual action buttons<br><br>
<b>How to use:</b><br>
• Type in day text boxes & press Enter for quick add<br>
• Click "Edit" buttons to edit all content for a day<br>
• Click "Tasks" to toggle weekly tasks section on/off<br>
• Type in "Week Tasks" field & press Enter for weekly tasks<br>
• Use task buttons: ✓ (mark done), R (rename), × (remove)<br>
• Click "<--Same" to copy tasks from previous week<br>
• Click 📧 to generate email/chat message<br>
• Right-click day cells for context menu options<br>
• Navigate weeks with ◀ ▶ buttons<br>
• Adjust font size and messages in Settings ⚙<br>
• No confirmation dialogs - direct actions with viewport messages<br><br>
<i>Created by ameneu and AI<br>
September 2025 - v.n01_006</i>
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
    """Show the calendar grid work week tracker v.006 with weekly tasks."""
    global work_week_tracker_v6
    try:
        work_week_tracker_v6.close()
        work_week_tracker_v6 = None
        print("Closed previous instance")
    except:
        pass
    
    work_week_tracker_v6 = CalendarGridWorkWeek()
    work_week_tracker_v6.show()
    print("Work Week Tracker v.006 with Weekly Tasks launched!")
    return work_week_tracker_v6


# Auto-executable line
if __name__ == "__main__":
    show_ui()

# ── Callable entry point ──────────────────────────────────────────────────
show = show_ui  # alias — call: import ab_workWeekTracker_v06; ab_workWeekTracker_v06.show()
