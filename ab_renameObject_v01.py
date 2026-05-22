#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_renameObject_v01.py  (was ab_RenameObject)
"""
Maya Inline Object Renamer
===========================

A compact floating UI for quick object renaming with inline editing.

This script creates a minimal frameless window that displays the current
selected object's name and allows instant renaming by clicking on the text.
Perfect for quick renaming workflows without cluttering the interface.

Usage:
    Run the script in Maya's Script Editor or save as .py file and import.
    The tool will automatically show the current selection or prompt to select an object.

Requirements:
    * Maya 2017+ (for PySide2 support)
    * PySide2 (included with Maya)

Examples:
    .. code-block:: python
        
        import maya_inline_renamer
        maya_inline_renamer.show_ui()

Notes:
    Script created by ameneu and Claude Sonnet 4
    Date: 2025-07-22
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

import maya.cmds as cmds
import maya.OpenMayaUI as omui


def maya_main_window():
    """
    Returns the Maya main window as a QtWidgets.QWidget.
    
    Returns:
        QtWidgets.QWidget: Maya main window widget
    """
    ptr = omui.MQtUtil.mainWindow()
    return wrapInstance(int(ptr), QtWidgets.QWidget)


class InlineObjectRenamer(_AbClickAway, QtWidgets.QWidget):
    """
    Compact floating rename tool with inline editing capabilities.
    
    This class creates a minimal frameless window that allows users to quickly
    rename Maya objects by clicking on the displayed name and typing a new one.
    The interface is designed to be as unobtrusive as possible while providing
    essential rename functionality.
    """
    
    def __init__(self, parent=None):
        """Initialize the inline renamer tool."""
        super(InlineObjectRenamer, self).__init__(parent or maya_main_window())
        
        # Window properties - ultra compact
        self.window_title = "Rename Object"
        self.setWindowTitle(self.window_title)
        self.setObjectName("InlineObjectRenamer_Widget")  # Set proper object name
        self.setWindowFlags(QtCore.Qt.FramelessWindowHint | QtCore.Qt.Tool)  # Removed WindowStaysOnTopHint
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        
        # Drag functionality
        self._drag_pos = None
        self.setFixedSize(280, 30)  # More compact size
        
        # Initialize scriptJob variable
        self.selection_job = None
        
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
        
        # Current object tracking
        self.current_object = None
        self.original_name = None
        
        self.build_ui()
        # Initial update will be called after script job creation
    
    def build_ui(self):
        """Create the ultra-compact user interface."""
        # Ultra compact styling
        self.setStyleSheet(f"""
            QWidget {{
                background-color: {self.colors['bg_primary']};
                border-radius: 4px;
                color: {self.colors['text']};
                font-family: 'Segoe UI', Arial, sans-serif;
                font-size: 11px;
            }}
            
            QLabel {{
                background-color: transparent;
                border: none;
                padding: 2px;
            }}
            
            QLineEdit {{
                background-color: {self.colors['bg_secondary']};
                color: {self.colors['text']};
                border-radius: 2px;
                padding: 2px 4px;
                font-weight: normal;
                border: 1px solid {self.colors['bg_secondary']};
                font-size: 11px;
            }}
            
            QLineEdit:focus {{
                border: 1px solid {self.colors['accent']};
                background-color: {self.colors['bg_primary']};
            }}
            
            QLineEdit:hover {{
                border: 1px solid {self.colors['accent_hover']};
            }}
            
            QPushButton {{
                background-color: {self.colors['bg_secondary']};
                color: {self.colors['text']};
                border-radius: 2px;
                padding: 1px 3px;
                font-weight: bold;
                border: 1px solid {self.colors['bg_secondary']};
                font-size: 10px;
            }}
            
            QPushButton:hover {{
                border: 1px solid {self.colors['accent']};
            }}
            
            QPushButton:pressed {{
                background-color: {self.colors['bg_primary']};
            }}
            
            QToolTip {{
                background-color: {self.colors['bg_primary']};
                color: {self.colors['text']};
                border: 1px solid {self.colors['accent']};
                border-radius: 4px;
                padding: 6px;
                font-size: 11px;
            }}
        """)
        
        # Main layout - extremely compact
        main_layout = QtWidgets.QHBoxLayout(self)
        main_layout.setContentsMargins(4, 4, 4, 4)  # Tighter margins
        main_layout.setSpacing(3)  # Tighter spacing
        
        # Drag handle (small empty space on the left)
        self.drag_handle = QtWidgets.QLabel()
        self.drag_handle.setFixedSize(6, 16)  # Smaller drag handle
        self.drag_handle.setStyleSheet(f"""
            QLabel {{
                background-color: {self.colors['accent']};
                border-radius: 2px;
            }}
        """)
        self.drag_handle.setToolTip("Drag to move window")
        
        # Name editor - the main component
        self.name_editor = QtWidgets.QLineEdit()
        self.name_editor.setFixedHeight(16)  # Smaller height
        self.name_editor.setPlaceholderText("No object selected")
        self.name_editor.returnPressed.connect(self._apply_rename)
        self.name_editor.editingFinished.connect(self._on_editing_finished)
        self.name_editor.textChanged.connect(self._on_text_changed)
        
        # Info icon button
        self.info_btn = QtWidgets.QPushButton("?")
        self.info_btn.setFixedSize(14, 16)  # Smaller button
        self.info_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['accent']};
                color: white;
                border-radius: 2px;
                font-size: 9px;
                font-weight: bold;
                border: none;
                padding: 0px;
            }}
            QPushButton:hover {{
                background-color: {self.colors['accent_hover']};
            }}
        """)
        self.info_btn.clicked.connect(self._show_help_popup)
        self.info_btn.setToolTip("Show help information")
        
        # Close button
        self.close_btn = QtWidgets.QPushButton("×")
        self.close_btn.setFixedSize(14, 16)  # Smaller button
        self.close_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['danger']};
                color: white;
                border-radius: 2px;
                font-size: 10px;
                font-weight: bold;
                border: none;
                padding: 0px;
            }}
            QPushButton:hover {{
                background-color: #D95959;
            }}
        """)
        self.close_btn.clicked.connect(self.close)
        self.close_btn.setToolTip("Close rename tool")
        
        main_layout.addWidget(self.drag_handle)
        main_layout.addWidget(self.name_editor, 1)  # Give it most of the space
        main_layout.addWidget(self.info_btn)
        main_layout.addWidget(self.close_btn)
        
        # Set up selection change callback (create after UI is built)
        QtCore.QTimer.singleShot(100, self._create_script_job)
    
    def _create_script_job(self):
        """Create the selection change script job."""
        try:
            self.selection_job = cmds.scriptJob(
                event=['SelectionChanged', self.update_current_object]
            )
        except Exception as e:
            print(f"Warning: Could not create selection script job: {e}")
        
        # Update current object after script job is created
        self.update_current_object()
    
    def update_current_object(self):
        """Update the displayed object name based on current selection."""
        selection = cmds.ls(selection=True)
        
        if selection:
            self.current_object = selection[0]
            self.original_name = self.current_object
            
            # Get short name (without path)
            short_name = self.current_object.split('|')[-1]
            self.name_editor.setText(short_name)
            self.name_editor.setPlaceholderText("Click to rename")
            self.name_editor.setEnabled(True)
            
            # Visual feedback that object is ready to rename
            self.name_editor.setStyleSheet(self.name_editor.styleSheet() + f"""
                QLineEdit {{
                    border: 1px solid {self.colors['success']};
                }}
            """)
        else:
            self.current_object = None
            self.original_name = None
            self.name_editor.setText("")
            self.name_editor.setPlaceholderText("No object selected")
            self.name_editor.setEnabled(False)
            
            # Reset styling
            self.name_editor.setStyleSheet(self.name_editor.styleSheet().replace(
                f"border: 1px solid {self.colors['success']};", ""
            ))
    
    def _apply_rename(self):
        """Apply the rename operation."""
        if not self.current_object:
            self._show_message("No Selection", "Please select an object to rename.")
            return
            
        new_name = self.name_editor.text().strip()
        if not new_name:
            self._show_message("Invalid Name", "Name cannot be empty.")
            self.name_editor.setText(self.original_name.split('|')[-1])
            return
            
        # Check if name actually changed
        current_short_name = self.current_object.split('|')[-1]
        if new_name == current_short_name:
            return  # No change needed
            
        try:
            # Attempt to rename
            new_object = cmds.rename(self.current_object, new_name)
            self.current_object = new_object
            self.original_name = new_object
            
            # Visual feedback for successful rename
            self.name_editor.setStyleSheet(self.name_editor.styleSheet() + f"""
                QLineEdit {{
                    border: 2px solid {self.colors['success']};
                }}
            """)
            
            # Reset border after brief delay
            QtCore.QTimer.singleShot(1000, self._reset_editor_style)
            
            # Update selection to maintain consistency
            if cmds.objExists(new_object):
                cmds.select(new_object, replace=True)
                
        except RuntimeError as e:
            error_msg = str(e)
            if "already exists" in error_msg:
                self._show_message("Name Exists", f"An object named '{new_name}' already exists.")
            elif "invalid" in error_msg.lower():
                self._show_message("Invalid Name", f"'{new_name}' is not a valid object name.")
            else:
                self._show_message("Rename Error", f"Could not rename object: {error_msg}")
            
            # Reset to original name
            self.name_editor.setText(current_short_name)
    
    def _on_editing_finished(self):
        """Handle when editing is finished (focus lost or Enter pressed)."""
        # Only apply rename if Enter was pressed, not if focus was lost
        # This prevents unwanted renames when clicking elsewhere
        pass
    
    def _on_text_changed(self, text):
        """Handle text changes to provide visual feedback."""
        if not self.current_object:
            return
            
        current_short_name = self.current_object.split('|')[-1]
        if text.strip() and text != current_short_name:
            # Show that there are pending changes
            self.name_editor.setStyleSheet(self.name_editor.styleSheet() + f"""
                QLineEdit {{
                    border: 1px solid {self.colors['warning']};
                }}
            """)
        else:
            self._reset_editor_style()
    
    def _reset_editor_style(self):
        """Reset the name editor to default styling."""
        base_style = f"""
            QLineEdit {{
                background-color: {self.colors['bg_secondary']};
                color: {self.colors['text']};
                border-radius: 2px;
                padding: 2px 4px;
                font-weight: normal;
                border: 1px solid {self.colors['success'] if self.current_object else self.colors['bg_secondary']};
                font-size: 11px;
            }}
            QLineEdit:focus {{
                border: 1px solid {self.colors['accent']};
                background-color: {self.colors['bg_primary']};
            }}
            QLineEdit:hover {{
                border: 1px solid {self.colors['accent_hover']};
            }}
        """
        self.name_editor.setStyleSheet(base_style)
    
    def _show_help_popup(self):
        """Show the help popup window."""
        self.help_popup = HelpPopup(self.colors, parent=self)
        self.help_popup.show()
        
        # Position popup above the main window
        main_rect = self.geometry()
        popup_rect = self.help_popup.geometry()
        
        x = main_rect.left()
        y = main_rect.top() - popup_rect.height() - 5  # Closer gap due to smaller window
        
        # Make sure popup stays on screen
        if y < 0:
            y = main_rect.bottom() + 5  # Closer gap
            
        self.help_popup.move(x, y)
    
    def _show_message(self, title, message):
        """Show a compact message dialog."""
        msg_box = QtWidgets.QMessageBox(self)
        msg_box.setWindowTitle(title)
        msg_box.setText(message)
        msg_box.setStyleSheet(f"""
            QMessageBox {{
                background-color: {self.colors['bg_primary']};
                color: {self.colors['text']};
            }}
            QMessageBox QPushButton {{
                background-color: {self.colors['accent']};
                color: white;
                padding: 4px 8px;
                border-radius: 3px;
            }}
        """)
        msg_box.exec_()
    
    def mousePressEvent(self, event):
        """Handle mouse press for dragging."""
        # Only allow dragging from the drag handle
        widget = self.childAt(event.pos())
        if widget == self.drag_handle:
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
        """Handle window close event."""
        # Clean up the script job
        if hasattr(self, 'selection_job') and self.selection_job is not None:
            try:
                if cmds.scriptJob(exists=self.selection_job):
                    cmds.scriptJob(kill=self.selection_job)
                    self.selection_job = None
            except Exception as e:
                print(f"Warning: Could not kill script job: {e}")
        event.accept()


class HelpPopup(QtWidgets.QWidget):
    """
    Compact help popup window for the inline renamer.
    
    This class creates a small popup that explains how to use the rename tool
    without cluttering the main interface.
    """
    
    def __init__(self, colors, parent=None):
        """Initialize the help popup."""
        super(HelpPopup, self).__init__(parent)
        
        self.colors = colors
        self.setWindowFlags(QtCore.Qt.FramelessWindowHint | QtCore.Qt.Tool)
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        self.setFixedSize(300, 240)
        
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
                font-size: 12px;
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
            }}
            
            QPushButton:hover {{
                background-color: {self.colors['accent_hover']};
            }}
        """)
        
        main_layout = QtWidgets.QVBoxLayout(self)
        main_layout.setContentsMargins(12, 12, 12, 12)
        main_layout.setSpacing(12)
        
        # Header
        header_label = QtWidgets.QLabel("Inline Object Renamer")
        header_label.setStyleSheet(f"""
            font-size: 14px;
            font-weight: bold;
            color: {self.colors['text']};
        """)
        header_label.setAlignment(QtCore.Qt.AlignCenter)
        
        # What the script does
        what_label = QtWidgets.QLabel("What this script does:")
        what_label.setStyleSheet("font-weight: bold; font-size: 12px;")
        
        what_text = QtWidgets.QLabel(
            "Provides instant object renaming with a compact floating interface. "
            "Click on the object name to edit it, press Enter to apply changes. "
            "The tool automatically updates when you select different objects."
        )
        what_text.setWordWrap(True)
        what_text.setStyleSheet(f"color: {self.colors['text_muted']};")
        
        # How it works
        how_label = QtWidgets.QLabel("How it works:")
        how_label.setStyleSheet("font-weight: bold; font-size: 12px;")
        
        how_text = QtWidgets.QLabel(
            "Select any object in Maya and the tool displays its name. Click in the "
            "text field to edit the name, then press Enter to apply. The drag handle "
            "on the left lets you move the window around your workspace."
        )
        how_text.setWordWrap(True)
        how_text.setStyleSheet(f"color: {self.colors['text_muted']};")
        
        # Close button
        close_btn = QtWidgets.QPushButton("Close")
        close_btn.clicked.connect(self.close)
        
        # Credits
        credits_frame = QtWidgets.QFrame()
        credits_frame.setStyleSheet(f"""
            QFrame {{
                background-color: {self.colors['accent']};
                border-radius: 4px;
                padding: 4px;
            }}
        """)
        credits_layout = QtWidgets.QVBoxLayout(credits_frame)
        credits_layout.setContentsMargins(6, 4, 6, 4)
        
        credits_label = QtWidgets.QLabel("Created by ameneu and AI - July 2025 - Version: n01_001")
        credits_label.setStyleSheet(f"""
            font-size: 9px;
            color: white;
            font-weight: normal;
        """)
        credits_label.setAlignment(QtCore.Qt.AlignCenter)
        credits_layout.addWidget(credits_label)
        
        main_layout.addWidget(header_label)
        main_layout.addWidget(what_label)
        main_layout.addWidget(what_text)
        main_layout.addWidget(how_label)
        main_layout.addWidget(how_text)
        main_layout.addWidget(close_btn)
        main_layout.addWidget(credits_frame)
    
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
    Convenience function to show the inline renamer UI.
    
    Returns:
        InlineObjectRenamer: The renamer tool instance
    """
    global inline_renamer
    
    # Clean up existing instance
    try:
        if 'inline_renamer' in globals() and inline_renamer:
            inline_renamer.close()
            inline_renamer.deleteLater()
    except:
        pass
    
    # Create new instance
    inline_renamer = InlineObjectRenamer()
    inline_renamer.show()
    
    # Position the tool in a convenient location
    desktop = QtWidgets.QApplication.desktop()
    screen_rect = desktop.screenGeometry()
    tool_rect = inline_renamer.geometry()
    
    # Position in upper right area, but not at the very edge
    x = screen_rect.width() - tool_rect.width() - 100
    y = 100
    
    inline_renamer.move(x, y)
    
    return inline_renamer


# Auto-executable line
if __name__ == "__main__":
    show_ui()

# ── Callable entry point ──────────────────────────────────────────────────
show = show_ui  # alias — call: import ab_renameObject_v01; ab_renameObject_v01.show()
