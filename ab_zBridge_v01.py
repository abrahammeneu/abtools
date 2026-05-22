#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_zBridge_v01.py  (was ab_ZBridge)
"""
AB ZBridge - Maya to ZBrush Bridge
===================================

A comprehensive bridge tool for seamless data exchange between Maya and ZBrush.

This tool provides automated export/import workflows with support for OBJ and FBX
formats, automatic macro generation for ZBrush, and persistent settings management.
Perfect for students and professional workflows.

Usage:
    Run the script in Maya's Script Editor or save as .py file and import.

Requirements:
    * Maya 2017+ (for PySide2 support)
    * PySide2 (included with Maya)
    * ZBrush 2019+ installed

Examples:
    .. code-block:: python
        
        import AB_ZBridge_Maya
        AB_ZBridge_Maya.show_ui()

Notes:
    Script created by ameneu and Claude Sonnet 4.5
    Date: 2025-01-09
    Version: n01_002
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
import os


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
        print(f"AB ZBridge: {message}")


class SetupDialog(_AbClickAway, QtWidgets.QDialog):
    """
    Modern setup dialog for configuring AB ZBridge.
    
    Collects bridge folder location and ZBrush installation path.
    """
    
    def __init__(self, parent=None):
        """Initialize the setup dialog."""
        super(SetupDialog, self).__init__(parent)
        
        self.setWindowTitle("AB ZBridge Setup")
        self.setModal(True)
        self.setFixedSize(480, 300)
        
        # Store paths
        self.bridge_folder = ""
        self.zbrush_path = ""
        
        self._build_ui()
        self._load_defaults()
        
        # Force proper initial display
        QtCore.QTimer.singleShot(0, self._ensure_visible)
    
    def _build_ui(self):
        """Create the setup dialog UI."""
        # Modern dark blue theme
        self.setStyleSheet("""
            QDialog {
                background-color: #1a1d2e;
                color: #e3e5ec;
                font-family: 'Segoe UI', 'Helvetica Neue', sans-serif;
            }
            QLabel {
                color: #d0d5e3;
                font-size: 13px;
            }
            QGroupBox {
                border: 1px solid #2d3548;
                border-radius: 8px;
                margin-top: 12px;
                padding-top: 12px;
                font-weight: 600;
                color: #9da3b8;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px;
                padding: 0 5px 0 5px;
            }
            QLineEdit {
                background-color: #232632;
                border: 1px solid #363b47;
                border-radius: 6px;
                padding: 8px;
                color: #ffffff;
                font-size: 12px;
            }
            QLineEdit:focus {
                border: 1px solid #6ac8ff;
            }
            QPushButton {
                background-color: #2a2e3a;
                border: 1px solid #3a3f4c;
                border-radius: 6px;
                padding: 8px 16px;
                color: #e3e5ec;
                font-weight: 600;
                font-size: 13px;
            }
            QPushButton:hover {
                background-color: #343848;
                border: 1px solid #6ac8ff;
            }
            QPushButton#saveBtn {
                background-color: #4a9eff;
                border: 1px solid #6ac8ff;
                color: white;
            }
            QPushButton#saveBtn:hover {
                background-color: #5aafff;
            }
        """)
        
        layout = QtWidgets.QVBoxLayout(self)
        layout.setSpacing(15)
        layout.setContentsMargins(24, 24, 24, 24)
        
        # Title
        title_label = QtWidgets.QLabel("⚙ AB ZBridge Setup")
        title_label.setStyleSheet("font-size: 18px; font-weight: bold; color: #6ac8ff; margin-bottom: 4px;")
        layout.addWidget(title_label)
        
        info_label = QtWidgets.QLabel(
            "Configure your bridge folder and ZBrush path.\n"
            "These settings will be saved permanently."
        )
        info_label.setWordWrap(True)
        info_label.setStyleSheet("color: #7a8199; font-size: 12px; margin-bottom: 8px;")
        layout.addWidget(info_label)
        
        # Bridge folder
        bridge_group = QtWidgets.QGroupBox("📁 Bridge Folder")
        bridge_layout = QtWidgets.QVBoxLayout(bridge_group)
        bridge_layout.setSpacing(8)
        
        bridge_info = QtWidgets.QLabel("Select a folder to store bridge files:")
        bridge_info.setStyleSheet("color: #9da3b8; font-size: 12px;")
        bridge_layout.addWidget(bridge_info)
        
        bridge_path_layout = QtWidgets.QHBoxLayout()
        bridge_path_layout.setSpacing(8)
        self.bridge_path_field = QtWidgets.QLineEdit()
        self.bridge_path_field.setPlaceholderText("No folder selected...")
        browse_bridge_btn = QtWidgets.QPushButton("Browse")
        browse_bridge_btn.setFixedWidth(90)
        browse_bridge_btn.clicked.connect(self._browse_bridge_folder)
        bridge_path_layout.addWidget(self.bridge_path_field)
        bridge_path_layout.addWidget(browse_bridge_btn)
        bridge_layout.addLayout(bridge_path_layout)
        
        layout.addWidget(bridge_group)
        
        # ZBrush path
        zbrush_group = QtWidgets.QGroupBox("🎨 ZBrush Path (Optional)")
        zbrush_layout = QtWidgets.QVBoxLayout(zbrush_group)
        zbrush_layout.setSpacing(8)
        
        zbrush_info = QtWidgets.QLabel("Select ZBrush executable (optional):")
        zbrush_info.setStyleSheet("color: #9da3b8; font-size: 12px;")
        zbrush_layout.addWidget(zbrush_info)
        
        zbrush_path_layout = QtWidgets.QHBoxLayout()
        zbrush_path_layout.setSpacing(8)
        self.zbrush_path_field = QtWidgets.QLineEdit()
        self.zbrush_path_field.setPlaceholderText("Optional...")
        browse_zbrush_btn = QtWidgets.QPushButton("Browse")
        browse_zbrush_btn.setFixedWidth(90)
        browse_zbrush_btn.clicked.connect(self._browse_zbrush_path)
        zbrush_path_layout.addWidget(self.zbrush_path_field)
        zbrush_path_layout.addWidget(browse_zbrush_btn)
        zbrush_layout.addLayout(zbrush_path_layout)
        
        layout.addWidget(zbrush_group)
        
        layout.addStretch()
        
        # Buttons
        button_layout = QtWidgets.QHBoxLayout()
        button_layout.setSpacing(10)
        
        save_btn = QtWidgets.QPushButton("Save Settings")
        save_btn.setObjectName("saveBtn")
        save_btn.setFixedHeight(40)
        save_btn.clicked.connect(self._save_and_close)
        
        cancel_btn = QtWidgets.QPushButton("Cancel")
        cancel_btn.setFixedHeight(40)
        cancel_btn.clicked.connect(self.reject)
        
        button_layout.addWidget(cancel_btn)
        button_layout.addWidget(save_btn)
        
        layout.addLayout(button_layout)
    
    def _load_defaults(self):
        """Load default paths if they exist."""
        if cmds.optionVar(exists='abzbridge_bridgeFolder'):
            self.bridge_path_field.setText(cmds.optionVar(query='abzbridge_bridgeFolder'))
        
        if cmds.optionVar(exists='abzbridge_zbrushPath'):
            self.zbrush_path_field.setText(cmds.optionVar(query='abzbridge_zbrushPath'))
    
    def _ensure_visible(self):
        """Force all widgets to display properly."""
        self.layout().activate()
        self.layout().update()
        self.update()
        self.repaint()
        
        # Ensure input fields are visible
        self.bridge_path_field.update()
        self.zbrush_path_field.update()
    
    def _browse_bridge_folder(self):
        """Browse for bridge folder location."""
        folder = QtWidgets.QFileDialog.getExistingDirectory(
            self,
            "Select Bridge Folder",
            self.bridge_path_field.text() or os.path.expanduser("~"),
            QtWidgets.QFileDialog.ShowDirsOnly
        )
        
        if folder:
            self.bridge_path_field.setText(folder)
    
    def _browse_zbrush_path(self):
        """Browse for ZBrush executable."""
        file_path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self,
            "Select ZBrush Executable",
            self.zbrush_path_field.text() or "C:/Program Files/Pixologic",
            "Executable (*.exe)"
        )
        
        if file_path:
            self.zbrush_path_field.setText(file_path)
    
    def _save_and_close(self):
        """Validate and save settings."""
        bridge_folder = self.bridge_path_field.text().strip()
        zbrush_path = self.zbrush_path_field.text().strip()
        
        if not bridge_folder:
            QtWidgets.QMessageBox.warning(
                self,
                "Missing Bridge Folder",
                "Please select a bridge folder location."
            )
            return
        
        if not os.path.isdir(bridge_folder):
            QtWidgets.QMessageBox.warning(
                self,
                "Invalid Folder",
                "The selected bridge folder does not exist."
            )
            return
        
        self.bridge_folder = bridge_folder
        self.zbrush_path = zbrush_path
        
        self.accept()


class ABZBridge(QtWidgets.QWidget):
    """
    Modern AB ZBridge main window with card-based UI.
    
    Provides export/import functionality between Maya and ZBrush.
    """
    
    def __init__(self, parent=None):
        """Initialize AB ZBridge."""
        super(ABZBridge, self).__init__(parent or maya_main_window())
        
        # Window properties
        self.window_title = "AB ZBridge"
        self.setWindowTitle(self.window_title)
        self.setWindowFlags(QtCore.Qt.Tool | QtCore.Qt.FramelessWindowHint)
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        
        # Drag functionality
        self._drag_pos = None
        self.setFixedSize(300, 440)
        
        # Settings
        self.bridge_folder = ""
        self.zbrush_path = ""
        self.file_format = "OBJ"
        
        # Load settings
        self._load_settings()
        
        # Check if setup is needed
        if not self.bridge_folder or not os.path.isdir(self.bridge_folder):
            self._run_setup()
        
        self.build_ui()
        
        # Force proper initial display
        QtCore.QTimer.singleShot(0, self._ensure_display)
    
    def _load_settings(self):
        """Load tool settings from Maya preferences."""
        if cmds.optionVar(exists='abzbridge_bridgeFolder'):
            self.bridge_folder = cmds.optionVar(query='abzbridge_bridgeFolder')
        
        if cmds.optionVar(exists='abzbridge_zbrushPath'):
            self.zbrush_path = cmds.optionVar(query='abzbridge_zbrushPath')
        
        if cmds.optionVar(exists='abzbridge_fileFormat'):
            self.file_format = cmds.optionVar(query='abzbridge_fileFormat')
    
    def _save_settings(self):
        """Save tool settings to Maya preferences."""
        cmds.optionVar(stringValue=('abzbridge_bridgeFolder', self.bridge_folder))
        cmds.optionVar(stringValue=('abzbridge_zbrushPath', self.zbrush_path))
        cmds.optionVar(stringValue=('abzbridge_fileFormat', self.file_format))
    
    def _run_setup(self):
        """Run the setup dialog."""
        setup_dialog = SetupDialog(self)
        
        if setup_dialog.exec_() == QtWidgets.QDialog.Accepted:
            self.bridge_folder = setup_dialog.bridge_folder
            self.zbrush_path = setup_dialog.zbrush_path
            self._save_settings()
            show_viewport_message("AB ZBridge configured successfully!")
        else:
            show_viewport_message("Setup cancelled. Run setup from Settings.")
    
    def _ensure_display(self):
        """Force all widgets to display properly."""
        self.layout().activate()
        self.layout().update()
        self.update()
        self.repaint()
    
    def build_ui(self):
        """Create the main user interface."""
        # Modern dark blue color scheme
        self.setStyleSheet("""
            QWidget {
                background-color: #0f1419;
                border-radius: 12px;
                color: #e3e5ec;
                font-family: 'Segoe UI', 'Helvetica Neue', sans-serif;
                font-size: 13px;
            }
            
            QLabel {
                background-color: transparent;
                border: none;
            }
            
            QPushButton {
                background-color: #1e2433;
                border: 1px solid #2a3142;
                border-radius: 8px;
                padding: 10px 14px;
                color: #d0d5e3;
                font-weight: 600;
            }
            
            QPushButton:hover {
                background-color: #252d3f;
                border: 1px solid #4a9eff;
            }
            
            QPushButton:pressed {
                background-color: #1a2030;
            }
            
            QPushButton#formatBtn {
                background-color: #1a2333;
                padding: 8px 12px;
            }
            
            QPushButton#formatBtn:checked {
                background-color: #4a9eff;
                border: 1px solid #6ac8ff;
                color: white;
            }
            
            QPushButton#importBtn {
                background-color: #2d5a8f;
                border: 1px solid #3d6a9f;
                color: white;
                font-size: 14px;
                padding: 14px;
            }
            
            QPushButton#importBtn:hover {
                background-color: #3d6a9f;
                border: 1px solid #4a9eff;
            }
            
            QPushButton#exportBtn {
                background-color: #2d7d4f;
                border: 1px solid #3d8d5f;
                color: white;
                font-size: 14px;
                padding: 14px;
            }
            
            QPushButton#exportBtn:hover {
                background-color: #3d8d5f;
                border: 1px solid #4dbf7f;
            }
            
            QPushButton#macroBtn {
                background-color: #8f5a2d;
                border: 1px solid #9f6a3d;
                color: white;
                padding: 10px;
            }
            
            QPushButton#macroBtn:hover {
                background-color: #9f6a3d;
                border: 1px solid #bf8a5d;
            }
            
            QPushButton#headerBtn {
                background-color: transparent;
                border: none;
                border-radius: 10px;
                padding: 4px;
            }
            
            QPushButton#headerBtn:hover {
                background-color: rgba(74, 160, 255, 0.2);
            }
            
            QFrame#card {
                background-color: #161b24;
                border: 1px solid #1e2433;
                border-radius: 10px;
            }
        """)
        
        main_layout = QtWidgets.QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # Header
        self._create_header(main_layout)
        
        # Content
        content_widget = QtWidgets.QWidget()
        content_layout = QtWidgets.QVBoxLayout(content_widget)
        content_layout.setContentsMargins(12, 8, 12, 12)
        content_layout.setSpacing(12)
        
        self._create_content(content_layout)
        
        main_layout.addWidget(content_widget)
    
    def _create_header(self, parent_layout):
        """Create modern header."""
        header = QtWidgets.QWidget()
        header.setStyleSheet("""
            QWidget {
                background-color: #1a2030;
                border-top-left-radius: 12px;
                border-top-right-radius: 12px;
                border-bottom: 1px solid #252d3f;
            }
        """)
        header.setFixedHeight(48)
        
        header_layout = QtWidgets.QHBoxLayout(header)
        header_layout.setContentsMargins(16, 0, 12, 0)
        header_layout.setSpacing(8)
        
        # Icon and title
        icon_label = QtWidgets.QLabel("🔄")
        icon_label.setStyleSheet("font-size: 18px; background: transparent;")
        
        title_label = QtWidgets.QLabel("AB ZBridge")
        title_label.setStyleSheet("font-size: 16px; font-weight: 600; color: #6ac8ff; background: transparent;")
        
        header_layout.addWidget(icon_label)
        header_layout.addWidget(title_label)
        header_layout.addStretch()
        
        # Header buttons
        settings_btn = QtWidgets.QPushButton("⚙")
        settings_btn.setObjectName("headerBtn")
        settings_btn.setFixedSize(32, 32)
        settings_btn.setStyleSheet("font-size: 16px;")
        settings_btn.setToolTip("Settings")
        settings_btn.clicked.connect(self._show_settings)
        
        help_btn = QtWidgets.QPushButton("?")
        help_btn.setObjectName("headerBtn")
        help_btn.setFixedSize(32, 32)
        help_btn.setStyleSheet("font-size: 14px; font-weight: bold;")
        help_btn.setToolTip("Help")
        help_btn.clicked.connect(self._show_help)
        
        close_btn = QtWidgets.QPushButton("×")
        close_btn.setObjectName("headerBtn")
        close_btn.setFixedSize(32, 32)
        close_btn.setStyleSheet("font-size: 20px; font-weight: bold;")
        close_btn.setToolTip("Close")
        close_btn.clicked.connect(self.close)
        
        header_layout.addWidget(settings_btn)
        header_layout.addWidget(help_btn)
        header_layout.addWidget(close_btn)
        
        parent_layout.addWidget(header)
    
    def _create_content(self, parent_layout):
        """Create main content cards."""
        # Format card
        format_card = QtWidgets.QFrame()
        format_card.setObjectName("card")
        format_layout = QtWidgets.QVBoxLayout(format_card)
        format_layout.setContentsMargins(14, 12, 14, 12)
        format_layout.setSpacing(8)
        
        format_label = QtWidgets.QLabel("File Format")
        format_label.setStyleSheet("font-size: 11px; font-weight: 600; color: #7a8199; text-transform: uppercase; letter-spacing: 1px;")
        format_layout.addWidget(format_label)
        
        format_btn_layout = QtWidgets.QHBoxLayout()
        format_btn_layout.setSpacing(8)
        
        self.obj_btn = QtWidgets.QPushButton("OBJ")
        self.obj_btn.setObjectName("formatBtn")
        self.obj_btn.setCheckable(True)
        self.obj_btn.setChecked(self.file_format == "OBJ")
        self.obj_btn.clicked.connect(lambda: self._set_format("OBJ"))
        
        self.fbx_btn = QtWidgets.QPushButton("FBX")
        self.fbx_btn.setObjectName("formatBtn")
        self.fbx_btn.setCheckable(True)
        self.fbx_btn.setChecked(self.file_format == "FBX")
        self.fbx_btn.clicked.connect(lambda: self._set_format("FBX"))
        
        format_btn_layout.addWidget(self.obj_btn)
        format_btn_layout.addWidget(self.fbx_btn)
        format_layout.addLayout(format_btn_layout)
        
        parent_layout.addWidget(format_card)
        
        # Import card
        import_card = QtWidgets.QFrame()
        import_card.setObjectName("card")
        import_layout = QtWidgets.QVBoxLayout(import_card)
        import_layout.setContentsMargins(14, 12, 14, 12)
        import_layout.setSpacing(10)
        
        import_label = QtWidgets.QLabel("Import from ZBrush")
        import_label.setStyleSheet("font-size: 11px; font-weight: 600; color: #7a8199; text-transform: uppercase; letter-spacing: 1px;")
        import_layout.addWidget(import_label)
        
        import_btn = QtWidgets.QPushButton("↓ Import File")
        import_btn.setObjectName("importBtn")
        import_btn.clicked.connect(self._import_from_zbrush)
        import_layout.addWidget(import_btn)
        
        import_info = QtWidgets.QLabel("Imports file exported from ZBrush")
        import_info.setStyleSheet("font-size: 11px; color: #5a6078;")
        import_layout.addWidget(import_info)
        
        parent_layout.addWidget(import_card)
        
        # Export card
        export_card = QtWidgets.QFrame()
        export_card.setObjectName("card")
        export_layout = QtWidgets.QVBoxLayout(export_card)
        export_layout.setContentsMargins(14, 12, 14, 12)
        export_layout.setSpacing(10)
        
        export_label = QtWidgets.QLabel("Export to ZBrush")
        export_label.setStyleSheet("font-size: 11px; font-weight: 600; color: #7a8199; text-transform: uppercase; letter-spacing: 1px;")
        export_layout.addWidget(export_label)
        
        export_btn = QtWidgets.QPushButton("↑ Export Selected")
        export_btn.setObjectName("exportBtn")
        export_btn.clicked.connect(self._export_to_zbrush)
        export_layout.addWidget(export_btn)
        
        export_info = QtWidgets.QLabel("Exports selected objects to bridge")
        export_info.setStyleSheet("font-size: 11px; color: #5a6078;")
        export_layout.addWidget(export_info)
        
        macro_btn = QtWidgets.QPushButton("⚡ Generate ZBrush Macros")
        macro_btn.setObjectName("macroBtn")
        macro_btn.clicked.connect(self._generate_macros)
        export_layout.addWidget(macro_btn)
        
        parent_layout.addWidget(export_card)
    
    def _set_format(self, format_type):
        """Set the file format."""
        self.file_format = format_type
        self.obj_btn.setChecked(format_type == "OBJ")
        self.fbx_btn.setChecked(format_type == "FBX")
        self._save_settings()
        show_viewport_message(f"Format set to {format_type}")
    
    def _export_to_zbrush(self):
        """Export selected objects to bridge folder."""
        if not self._validate_setup():
            return
        
        selection = cmds.ls(selection=True, long=True)
        
        if not selection:
            QtWidgets.QMessageBox.warning(
                self,
                "No Selection",
                "Please select objects to export."
            )
            return
        
        file_ext = self.file_format.lower()
        export_file = os.path.join(self.bridge_folder, f"MayaExport.{file_ext}")
        
        try:
            if self.file_format == "OBJ":
                cmds.file(
                    export_file,
                    force=True,
                    options="groups=1;ptgroups=1;materials=1;smoothing=1;normals=1",
                    type="OBJexport",
                    exportSelected=True
                )
            else:
                cmds.file(
                    export_file,
                    force=True,
                    options="",
                    type="FBX export",
                    exportSelected=True
                )
            
            show_viewport_message(f"✓ Exported {len(selection)} object(s) as {self.file_format}")
            
        except Exception as e:
            QtWidgets.QMessageBox.critical(
                self,
                "Export Failed",
                f"Failed to export:\n{str(e)}"
            )
    
    def _import_from_zbrush(self):
        """Import file from bridge folder."""
        if not self._validate_setup():
            return
        
        file_ext = self.file_format.lower()
        import_file = os.path.join(self.bridge_folder, f"ZBrushExport.{file_ext}")
        
        if not os.path.isfile(import_file):
            QtWidgets.QMessageBox.warning(
                self,
                "File Not Found",
                f"No {self.file_format} file found from ZBrush.\n\n"
                f"Make sure to export from ZBrush first."
            )
            return
        
        try:
            if self.file_format == "OBJ":
                cmds.file(
                    import_file,
                    i=True,
                    type="OBJ",
                    options="mo=1",
                    groupReference=True,
                    groupName="ZBrush_Import"
                )
            else:
                cmds.file(
                    import_file,
                    i=True,
                    type="FBX",
                    options="",
                    groupReference=True,
                    groupName="ZBrush_Import"
                )
            
            show_viewport_message(f"✓ Imported {self.file_format} from ZBrush")
            
        except Exception as e:
            QtWidgets.QMessageBox.critical(
                self,
                "Import Failed",
                f"Failed to import:\n{str(e)}"
            )
    
    def _generate_macros(self):
        """Generate ZBrush macro files."""
        if not self._validate_setup():
            return
        
        file_ext = self.file_format.lower()
        maya_export = os.path.join(self.bridge_folder, f"MayaExport.{file_ext}")
        zbrush_export = os.path.join(self.bridge_folder, f"ZBrushExport.{file_ext}")
        
        # Import macro
        import_macro = f"""//ZBRUSH MACRO - AB ZBridge
[IButton,ImportFromMaya,"Import from Maya bridge",
[IShowActions,0]
[IConfig,2023]
[IPress,Tool:SubTool:Duplicate]
[FileNameSetNext,"{maya_export}"]
[IPress,Tool:Import]
]
"""
        
        # Export macro
        export_macro = f"""//ZBRUSH MACRO - AB ZBridge
[IButton,ExportToMaya,"Export to Maya bridge",
[IShowActions,0]
[IConfig,2023]
[IUnPress,Tool:Export:Grp]
[FileNameSetNext,"{zbrush_export}"]
[IPress,Tool:Export]
]
"""
        
        try:
            with open(os.path.join(self.bridge_folder, "AB_ImportFromMaya.txt"), 'w') as f:
                f.write(import_macro)
            
            with open(os.path.join(self.bridge_folder, "AB_ExportToMaya.txt"), 'w') as f:
                f.write(export_macro)
            
            QtWidgets.QMessageBox.information(
                self,
                "✓ Macros Generated",
                f"ZBrush macros created successfully!\n\n"
                f"Files created:\n"
                f"• AB_ImportFromMaya.txt\n"
                f"• AB_ExportToMaya.txt\n\n"
                f"Load them in ZBrush:\n"
                f"Macro > Load Macro > Select files"
            )
            
        except Exception as e:
            QtWidgets.QMessageBox.critical(
                self,
                "Failed",
                f"Failed to create macros:\n{str(e)}"
            )
    
    def _validate_setup(self):
        """Validate setup."""
        if not self.bridge_folder or not os.path.isdir(self.bridge_folder):
            reply = QtWidgets.QMessageBox.question(
                self,
                "Setup Required",
                "Bridge folder not configured.\nRun setup now?",
                QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No
            )
            
            if reply == QtWidgets.QMessageBox.Yes:
                self._run_setup()
                return self.bridge_folder and os.path.isdir(self.bridge_folder)
            return False
        
        return True
    
    def _show_settings(self):
        """Show settings dialog."""
        settings = SetupDialog(self)
        settings.setWindowTitle("AB ZBridge Settings")
        
        if settings.exec_() == QtWidgets.QDialog.Accepted:
            self.bridge_folder = settings.bridge_folder
            self.zbrush_path = settings.zbrush_path
            self._save_settings()
            show_viewport_message("Settings updated!")
    
    def _show_help(self):
        """Show help dialog."""
        help_dialog = QtWidgets.QDialog(self)
        help_dialog.setWindowTitle("AB ZBridge Help")
        help_dialog.setModal(False)
        help_dialog.setFixedSize(440, 520)
        help_dialog.setStyleSheet("""
            QDialog {
                background-color: #1a1d2e;
                color: #e3e5ec;
            }
            QTextEdit {
                background-color: #0f1419;
                border: 1px solid #2a3142;
                border-radius: 8px;
                padding: 12px;
                color: #d0d5e3;
                font-size: 13px;
            }
            QPushButton {
                background-color: #4a9eff;
                border: none;
                border-radius: 8px;
                padding: 12px;
                color: white;
                font-weight: 600;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #5aafff;
            }
        """)
        
        layout = QtWidgets.QVBoxLayout(help_dialog)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 20, 20, 20)
        
        help_text = QtWidgets.QTextEdit()
        help_text.setReadOnly(True)
        help_text.setHtml("""
<h2 style='color: #6ac8ff;'>🔄 AB ZBridge Help</h2>

<h3 style='color: #9da3b8;'>Quick Start</h3>
<p><b>1. Setup:</b> Configure bridge folder (one-time setup)</p>
<p><b>2. Export:</b> Select objects in Maya → Export Selected</p>
<p><b>3. Import:</b> Use ZBrush macro or plugin to import</p>
<p><b>4. Return:</b> Export from ZBrush → Import File in Maya</p>

<h3 style='color: #9da3b8;'>File Formats</h3>
<p><b>OBJ:</b> Recommended for most workflows</p>
<p><b>FBX:</b> Preserves more data, may have compatibility issues</p>

<h3 style='color: #9da3b8;'>ZBrush Macros</h3>
<p>Click "Generate ZBrush Macros" to create macro files.</p>
<p>Load in ZBrush: <b>Macro → Load Macro</b></p>
<p>Files: AB_ImportFromMaya.txt, AB_ExportToMaya.txt</p>

<h3 style='color: #9da3b8;'>Tips</h3>
<p>• Keep bridge folder clean and dedicated</p>
<p>• Match file format on both sides</p>
<p>• Regenerate macros if paths change</p>

<p style='color: #7a8199; margin-top: 20px;'><i>Created by ameneu and Claude Sonnet 4.5<br>
January 2025 - Version: n01_002</i></p>
        """)
        layout.addWidget(help_text)
        
        close_btn = QtWidgets.QPushButton("Close")
        close_btn.clicked.connect(help_dialog.close)
        layout.addWidget(close_btn)
        
        # Position next to main window
        main_rect = self.geometry()
        main_global_pos = self.mapToGlobal(self.rect().topLeft())
        x = main_global_pos.x() + main_rect.width() + 15
        y = main_global_pos.y()
        
        desktop = QtWidgets.QApplication.desktop()
        if x + 440 > desktop.availableGeometry().right():
            x = main_global_pos.x() - 455
        
        help_dialog.move(x, y)
        help_dialog.show()
    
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
    Convenience function to show AB ZBridge.
    
    Returns:
        ABZBridge: The tool instance
    """
    global ab_zbridge
    try:
        ab_zbridge.close()
    except:
        pass
    
    ab_zbridge = ABZBridge()
    ab_zbridge.move(520, 226)
    ab_zbridge.show()
    return ab_zbridge


# Auto-executable line
if __name__ == "__main__":
    show_ui()
fileCmdCallback;
about -application;
// Result: maya
about -product;
// Result: Maya 2024
about -version;
// Result: 2024
about -cutIdentifier;
// Result: 202302170737-4500172811
about -osv;
// Result: Windows 11 Pro v2009 (Build: 26200)
ls -sets;
// Result: defaultLightSet defaultObjectSet initialParticleSE initialShadingGroup
listRelatives -ap -f |pTorus1|pTorusShape1;
// Result: |pTorus1
listRelatives -ap |pTorus1|pTorusShape1;
// Result: pTorus1
nodeType |pTorus1;
// Result: transform
listRelatives -ap -f |pTorus1;
listRelatives -ap |pTorus1;
listRelatives -ap -f |pTorus1|pTorusShape1;
// Result: |pTorus1
listRelatives -ap |pTorus1|pTorusShape1;
// Result: pTorus1
nodeType |pTorus1;
// Result: transform
listRelatives -ap -f |pTorus1;
listRelatives -ap |pTorus1;
listConnections -t file .color;
listConnections -t file .ambientColor;
listConnections -t bump2d .normalCamera;
memory -he -mb -af;
// Result: 1416.347656
memory -fr -mb -af;
// Result: 15389.160156
memory -pf;
// Result: 595324
fileCmdRestoreCallback;
// Error: line 1: No object matches name: .color
// Error: line 1: No object matches name: .ambientColor
// Error: line 1: No object matches name: .normalCamera
selectToolValues nurbsSelect;
toolPropertyShow;
changeToolIcon;
dR_contextChanged;
currentCtx;
// Result: selectSuperContext
if(`exists dR_updateCommandPanel`) dR_updateCommandPanel;
dR_updateToolSettings;


# ── Callable entry point ──────────────────────────────────────────────────
show = show_ui  # alias — call: import ab_zBridge_v01; ab_zBridge_v01.show()
