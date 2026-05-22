#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_distributeX_v01.py  (was ab_DistributeX)
"""
Ultra Compact Distribute Objects Tool
=====================================

A ultra compact frameless tool for distributing selected objects along the X-axis 
with minimal space usage and essential controls only.

Notes:
    Script created by ameneu and Claude Sonnet 4
    Date: 2025-07-17
    Version: n02_005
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
import math
import maya.OpenMayaUI as omui


def maya_main_window():
    """
    Returns the Maya main window as a QtWidgets.QWidget.
    
    Returns:
        QtWidgets.QWidget: Maya main window widget
    """
    ptr = omui.MQtUtil.mainWindow()
    return wrapInstance(int(ptr), QtWidgets.QWidget)


class CompactDistributeObjects(QtWidgets.QWidget):
    """
    Ultra compact frameless Maya tool for object distribution.
    
    This class creates a tiny, efficient frameless window that 
    maximizes functionality while minimizing screen real estate.
    """
    
    def __init__(self, parent=None):
        """Initialize the compact tool."""
        super(CompactDistributeObjects, self).__init__(parent or maya_main_window())
        
        # Window properties - ultra compact
        self.window_title = "Distribute X"
        self.setWindowTitle(self.window_title)
        self.setWindowFlags(QtCore.Qt.FramelessWindowHint | QtCore.Qt.Window)
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        
        # Drag functionality
        self._drag_pos = None
        self.setFixedSize(180, 120)  # Back to working size
        
        # ameneu color scheme (converted to hex for Qt)
        self.colors = {
            'bg_primary': '#333340',      # [0.2, 0.2, 0.25] -> #333340
            'bg_secondary': '#40404D',    # [0.25, 0.25, 0.3] -> #40404D
            'accent': '#4D99E6',          # [0.3, 0.6, 0.9] -> #4D99E6
            'accent_hover': '#59A6F2',    # [0.35, 0.65, 0.95] -> #59A6F2
            'success': '#33B366',         # [0.2, 0.7, 0.4] -> #33B366
            'warning': '#E6994D',         # [0.9, 0.6, 0.2] -> #E6994D
            'danger': '#CC4D4D',          # [0.8, 0.3, 0.3] -> #CC4D4D
            'text': '#E6E6E6',            # [0.9, 0.9, 0.9] -> #E6E6E6
            'text_muted': '#999999'       # [0.6, 0.6, 0.6] -> #999999
        }
        
        # Tool data
        self.original_positions = {}
        self.selected_objects = []
        
        # Store original positions when tool opens
        self._store_original_positions()
        
        self.build_ui()
    
    def build_ui(self):
        """Create the ultra compact user interface."""
        # Compact styling
        self.setStyleSheet(f"""
            QWidget {{
                background-color: {self.colors['bg_primary']};
                border-radius: 8px;
                color: {self.colors['text']};
                font-family: 'Segoe UI', Arial, sans-serif;
                font-size: 12px;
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
                font-size: 11px;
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
            
            QToolTip {{
                background-color: {self.colors['bg_primary']};
                color: {self.colors['text']};
                border: 1px solid {self.colors['accent']};
                border-radius: 4px;
                padding: 8px;
                font-size: 12px;
            }}
        """)
        
        # Main layout - ultra compact
        main_layout = QtWidgets.QVBoxLayout(self)
        main_layout.setContentsMargins(6, 6, 6, 6)
        main_layout.setSpacing(4)
        
        # Compact header with info icon
        self._create_compact_header(main_layout)
        
        # Compact controls
        self._create_compact_controls(main_layout)
        
        # Compact actions
        self._create_compact_actions(main_layout)
    
    def _create_compact_header(self, parent_layout):
        """Create compact header with title and info icon."""
        header_layout = QtWidgets.QHBoxLayout()
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(4)
        
        # Compact title
        title_label = QtWidgets.QLabel(self.window_title)
        title_label.setStyleSheet(f"""
            font-size: 13px;
            font-weight: bold;
            color: {self.colors['text']};
        """)
        
        # Small info icon with help popup
        info_btn = QtWidgets.QPushButton("i")
        info_btn.setFixedSize(14, 14)
        info_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['accent']};
                color: white;
                border-radius: 7px;
                font-size: 10px;
                font-weight: bold;
                border: none;
                padding: 0px;
            }}
            QPushButton:hover {{
                background-color: {self.colors['accent_hover']};
            }}
        """)
        
        info_btn.clicked.connect(self._show_help_popup)
        info_btn.setToolTip("Show help information")
        
        header_layout.addWidget(title_label)
        header_layout.addStretch()
        header_layout.addWidget(info_btn)
        
        parent_layout.addLayout(header_layout)
    
    def _create_compact_controls(self, parent_layout):
        """Create compact control section."""
        # Spacing with compact layout
        spacing_layout = QtWidgets.QVBoxLayout()
        spacing_layout.setSpacing(2)
        
        # Slider label and value
        label_layout = QtWidgets.QHBoxLayout()
        label_layout.setSpacing(3)
        
        spacing_label = QtWidgets.QLabel("Spacing:")
        spacing_label.setFixedWidth(45)
        spacing_label.setStyleSheet("font-size: 11px;")
        
        self.spacing_value = QtWidgets.QLabel("1.0")
        self.spacing_value.setFixedWidth(20)
        self.spacing_value.setStyleSheet(f"""
            font-size: 11px;
            color: {self.colors['accent']};
            font-weight: bold;
        """)
        self.spacing_value.setAlignment(QtCore.Qt.AlignRight)
        
        label_layout.addWidget(spacing_label)
        label_layout.addStretch()
        label_layout.addWidget(self.spacing_value)
        
        # Compact slider
        self.spacing_slider = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self.spacing_slider.setMinimum(-1000)  # -100.0 * 10
        self.spacing_slider.setMaximum(1000)   # 100.0 * 10
        self.spacing_slider.setValue(10)       # 1.0 * 10
        self.spacing_slider.setFixedHeight(14)
        
        self.spacing_slider.valueChanged.connect(
            lambda v: self._on_spacing_changed(v)
        )
        
        spacing_layout.addLayout(label_layout)
        spacing_layout.addWidget(self.spacing_slider)
        
        parent_layout.addLayout(spacing_layout)
    
    def _create_compact_actions(self, parent_layout):
        """Create compact action buttons."""
        # Auto arrange button
        auto_btn = QtWidgets.QPushButton("Auto Arrange")
        auto_btn.setFixedHeight(20)
        auto_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['success']};
                color: white;
                font-size: 11px;
                padding: 3px 6px;
            }}
            QPushButton:hover {{
                background-color: #3DBD73;
            }}
        """)
        auto_btn.clicked.connect(self._auto_arrange)
        
        # Bottom buttons row
        buttons_layout = QtWidgets.QHBoxLayout()
        buttons_layout.setSpacing(2)
        
        # OK button (accent blue)
        ok_btn = QtWidgets.QPushButton("OK")
        ok_btn.setFixedHeight(20)
        ok_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['accent']};
                color: white;
                font-size: 11px;
            }}
            QPushButton:hover {{
                background-color: {self.colors['accent_hover']};
            }}
        """)
        ok_btn.clicked.connect(self.close)
        
        # Revert button (warning orange)
        revert_btn = QtWidgets.QPushButton("Revert")
        revert_btn.setFixedHeight(20)
        revert_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['warning']};
                color: white;
                font-size: 11px;
            }}
            QPushButton:hover {{
                background-color: #F2A659;
            }}
        """)
        revert_btn.clicked.connect(self._revert_positions)
        
        # Refresh button
        refresh_btn = QtWidgets.QPushButton("↻")
        refresh_btn.setFixedHeight(20)
        refresh_btn.setFixedWidth(20)
        refresh_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['bg_secondary']};
                color: {self.colors['text']};
                font-size: 11px;
            }}
            QPushButton:hover {{
                border: 1px solid {self.colors['accent']};
            }}
        """)
        refresh_btn.clicked.connect(self._refresh_selection)
        refresh_btn.setToolTip("Refresh selection")
        
        buttons_layout.addWidget(ok_btn)
        buttons_layout.addWidget(revert_btn)
        buttons_layout.addWidget(refresh_btn)
        
        parent_layout.addWidget(auto_btn)
        parent_layout.addLayout(buttons_layout)
    
    def _store_original_positions(self):
        """Store original positions of selected objects."""
        self.original_positions = {}
        self.selected_objects = cmds.ls(selection=True)
        if self.selected_objects:
            for obj in self.selected_objects:
                try:
                    self.original_positions[obj] = cmds.getAttr(obj + ".translateX")
                except:
                    pass
    
    def _show_temp_message(self, message):
        """Show temporary status message in tooltip."""
        # Create a temporary tooltip-like message
        # Since we removed the status label, we'll show feedback via window title temporarily
        original_title = self.windowTitle()
        self.setWindowTitle(message)
        
        # Restore original title after 2 seconds
        QtCore.QTimer.singleShot(2000, lambda: self.setWindowTitle(original_title))
    
    def _refresh_selection(self):
        """Refresh selection."""
        self._store_original_positions()
        
        if self.selected_objects:
            self._show_temp_message(f"↻ {len(self.selected_objects)}")
        else:
            self._show_temp_message("No selection")
    
    def _on_spacing_changed(self, value):
        """Handle spacing slider changes."""
        spacing_value = value / 10.0
        self.spacing_value.setText(f"{spacing_value:.1f}")
        self._update_distribution(spacing_value)
    
    def _update_distribution(self, spacing):
        """Update object positions based on spacing."""
        if not self.selected_objects:
            return
        
        for i, obj in enumerate(self.selected_objects):
            if obj in self.original_positions:
                try:
                    original_x = self.original_positions[obj]
                    offset = i * spacing
                    cmds.setAttr(obj + ".translateX", original_x + offset)
                except:
                    pass
    
    def _auto_arrange(self):
        """Auto arrange objects based on bounding boxes."""
        sel = cmds.ls(selection=True, transforms=True)
        if not sel:
            self._show_temp_message("No objects")
            return
        
        top_sel = [obj for obj in sel if not cmds.listRelatives(obj, parent=True) 
                  or cmds.listRelatives(obj, parent=True)[0] not in sel]
        
        if top_sel:
            try:
                bb_first = cmds.xform(top_sel[0], q=True, bb=True, ws=True)
                next_X = int(math.ceil(bb_first[3]))
                
                for obj in top_sel[1:]:
                    bb = cmds.xform(obj, q=True, bb=True, ws=True)
                    min_X = bb[0]
                    width = bb[3] - min_X
                    translate_X = next_X - min_X
                    cmds.xform(obj, translation=[int(translate_X), 0, 0], 
                              worldSpace=True, relative=True)
                    next_X = int(math.ceil(next_X + width))
                
                self._store_original_positions()
                self._show_temp_message(f"⚡ {len(top_sel)}")
                
            except Exception:
                self._show_temp_message("Failed")
    
    def _revert_positions(self):
        """Revert objects to original positions."""
        if not self.original_positions:
            self._show_temp_message("No positions")
            return
        
        reverted_count = 0
        for obj in self.selected_objects:
            if obj in self.original_positions:
                try:
                    cmds.setAttr(obj + ".translateX", self.original_positions[obj])
                    reverted_count += 1
                except:
                    pass
        
        self.spacing_slider.setValue(10)  # Reset to 1.0
        
        if reverted_count > 0:
            self._show_temp_message(f"↶ {reverted_count}")
        else:
            self._show_temp_message("Failed")
    
    def _show_help_popup(self):
        """Show the help popup window."""
        self.help_popup = CompactHelpPopup(self.colors, parent=self)
        self.help_popup.show()
        
        # Position popup near the main window
        main_rect = self.geometry()
        popup_rect = self.help_popup.geometry()
        
        # Position to the right of main window, or left if not enough space
        x = main_rect.right() + 10
        if x + popup_rect.width() > QtWidgets.QApplication.desktop().width():
            x = main_rect.left() - popup_rect.width() - 10
        
        y = main_rect.top()
        self.help_popup.move(x, y)
    
    def mousePressEvent(self, event):
        """Handle mouse press for dragging."""
        widget = self.childAt(event.pos())
        if isinstance(widget, (QtWidgets.QPushButton, QtWidgets.QSlider)):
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
    """
    Compact help popup window for the distribution tool.
    
    This class creates a small frameless popup window that displays
    help information without disturbing the main UI layout.
    """
    
    def __init__(self, colors, parent=None):
        """Initialize the compact help popup."""
        super(CompactHelpPopup, self).__init__(parent)
        
        self.colors = colors
        self.setWindowFlags(QtCore.Qt.FramelessWindowHint | QtCore.Qt.Tool)
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        self.setFixedSize(280, 200)
        
        # Drag functionality
        self._drag_pos = None
        
        self.build_ui()
    
    def build_ui(self):
        """Create the help popup UI."""
        self.setStyleSheet(f"""
            QWidget {{
                background-color: {self.colors['bg_primary']};
                border-radius: 8px;
                border: 2px solid {self.colors['accent']};
                color: {self.colors['text']};
                font-family: 'Segoe UI', Arial, sans-serif;
                font-size: 11px;
            }}
            
            QLabel {{
                background-color: transparent;
                border: none;
                padding: 2px;
            }}
            
            QPushButton {{
                background-color: {self.colors['accent']};
                color: white;
                border-radius: 4px;
                padding: 6px 12px;
                font-weight: bold;
                border: none;
                font-size: 11px;
            }}
            
            QPushButton:hover {{
                background-color: {self.colors['accent_hover']};
            }}
        """)
        
        main_layout = QtWidgets.QVBoxLayout(self)
        main_layout.setContentsMargins(12, 12, 12, 12)
        main_layout.setSpacing(8)
        
        # Header
        header_label = QtWidgets.QLabel("Help & Information")
        header_label.setStyleSheet(f"""
            font-size: 13px;
            font-weight: bold;
            color: {self.colors['text']};
        """)
        header_label.setAlignment(QtCore.Qt.AlignCenter)
        
        # Content
        content_layout = QtWidgets.QVBoxLayout()
        content_layout.setSpacing(6)
        
        # What the script does
        what_label = QtWidgets.QLabel("What this script does:")
        what_label.setStyleSheet("font-weight: bold; font-size: 11px;")
        
        what_text = QtWidgets.QLabel(
            "Distributes selected objects along the X-axis with precise "
            "spacing control and intelligent auto-arrangement features."
        )
        what_text.setWordWrap(True)
        what_text.setStyleSheet(f"color: {self.colors['text_muted']};")
        
        # How it works
        how_label = QtWidgets.QLabel("How it works:")
        how_label.setStyleSheet("font-weight: bold; font-size: 11px;")
        
        how_text = QtWidgets.QLabel(
            "• Select objects to distribute\n"
            "• Adjust spacing with slider\n"
            "• Use Auto Arrange for smart positioning\n"
            "• Revert restores original positions"
        )
        how_text.setWordWrap(True)
        how_text.setStyleSheet(f"color: {self.colors['text_muted']};")
        
        content_layout.addWidget(what_label)
        content_layout.addWidget(what_text)
        content_layout.addWidget(how_label)
        content_layout.addWidget(how_text)
        
        # Close button
        close_btn = QtWidgets.QPushButton("Close")
        close_btn.clicked.connect(self.close)
        
        # Credits
        credits_label = QtWidgets.QLabel("Created by ameneu and AI - July 2025 - Version: n02_005")
        credits_label.setStyleSheet(f"""
            font-size: 9px;
            color: {self.colors['text_muted']};
            font-style: italic;
        """)
        credits_label.setAlignment(QtCore.Qt.AlignCenter)
        
        main_layout.addWidget(header_label)
        main_layout.addLayout(content_layout)
        main_layout.addWidget(close_btn)
        main_layout.addWidget(credits_label)
    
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
    Show the ultra compact distribute objects tool.
    
    Returns:
        CompactDistributeObjects: The tool instance
    """
    global compact_distribute_tool
    try:
        compact_distribute_tool.close()
    except:
        pass
    
    compact_distribute_tool = CompactDistributeObjects()
    compact_distribute_tool.show()
    return compact_distribute_tool


# Auto-executable line
if __name__ == "__main__":
    show_ui()


# ── Callable entry point ──────────────────────────────────────────────────
show = show_ui  # alias — call: import ab_distributeX_v01; ab_distributeX_v01.show()
