#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_sceneCleanup_v01.py  (was ab_SceneCleanup)
"""
Maya Scene Cleanup Tool
=======================

A comprehensive scene cleanup utility for Maya with modern card-style UI.

This tool provides automated scene cleanup operations including:
- Delete hidden geometry, lights, and cameras
- Delete layers with visibility off (including layer contents)
- Delete all construction history
- Freeze transformations on all objects
- Remove unused nodes and deformers

The tool uses Maya's undo system to allow reviewing and reverting changes.

Usage:
    Run the script in Maya's Script Editor to launch the tool.

Requirements:
    * Maya 2017+ (for PySide2 support)
    * PySide2 (included with Maya)

Examples:
    .. code-block:: python
        
        import maya_scene_cleanup_tool
        maya_scene_cleanup_tool.show_ui()

Notes:
    Script created by ameneu and Claude Sonnet 4.5
    Date: 2025-12-04
    Version: n01_007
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
import maya.mel as mel


WINDOW_OBJECT_NAME = "SceneCleanupModernToolWindow"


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
        print(f"Cleanup Tool: {message}")


class StylizedCard(QtWidgets.QFrame):
    """
    Simple rounded-card container for grouping UI elements.
    """
    
    def __init__(self, title, parent=None):
        super(StylizedCard, self).__init__(parent)
        
        self.setObjectName("StylizedCard")
        self.setFrameShape(QtWidgets.QFrame.NoFrame)
        
        self._title_label = QtWidgets.QLabel(title)
        self._title_label.setObjectName("CardTitle")
        
        self._content_widget = QtWidgets.QWidget()
        self._content_layout = QtWidgets.QVBoxLayout(self._content_widget)
        self._content_layout.setContentsMargins(0, 6, 0, 0)
        self._content_layout.setSpacing(6)
        
        main_layout = QtWidgets.QVBoxLayout(self)
        main_layout.setContentsMargins(12, 10, 12, 10)
        main_layout.setSpacing(6)
        main_layout.addWidget(self._title_label)
        main_layout.addWidget(self._content_widget)
    
    def content_layout(self):
        """Return the internal body layout for adding widgets."""
        return self._content_layout


class SceneCleanupTool(_AbClickAway, QtWidgets.QDialog):
    """
    Maya Scene Cleanup Tool with modern card-style UI.
    
    Provides comprehensive scene cleanup operations with preview
    and commit workflow using Maya's undo system.
    """
    
    def __init__(self, parent=None):
        """Initialize the scene cleanup tool."""
        super(SceneCleanupTool, self).__init__(parent or maya_main_window())
        
        self.setObjectName(WINDOW_OBJECT_NAME)
        self.setWindowTitle("Scene Cleanup Tool")
        self.setWindowFlags(QtCore.Qt.Tool | QtCore.Qt.FramelessWindowHint)
        self.setAttribute(QtCore.Qt.WA_DeleteOnClose)
        
        # Drag functionality
        self._drag_active = False
        self._drag_pos = QtCore.QPoint()
        
        self.setMinimumWidth(280)
        
        self._build_ui()
        self._apply_styles()
        
        self.resize(280, 480)
    
    def _build_ui(self):
        """Build all widgets and layouts for the window."""
        main_layout = QtWidgets.QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # Header
        self._create_header(main_layout)
        
        # Body with scroll
        scroll_area = QtWidgets.QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        scroll_area.setObjectName("BodyScrollArea")
        
        body_widget = QtWidgets.QWidget()
        body_layout = QtWidgets.QVBoxLayout(body_widget)
        body_layout.setContentsMargins(12, 12, 12, 12)
        body_layout.setSpacing(10)
        
        # Delete Hidden Card
        self._create_delete_card(body_layout)
        
        # Operations Card
        self._create_operations_card(body_layout)
        
        body_layout.addStretch()
        
        scroll_area.setWidget(body_widget)
        main_layout.addWidget(scroll_area)
    
    def _create_header(self, parent_layout):
        """Create the header with title and buttons."""
        self.header_frame = QtWidgets.QFrame()
        self.header_frame.setObjectName("HeaderFrame")
        self.header_frame.setFixedHeight(36)
        
        header_layout = QtWidgets.QHBoxLayout(self.header_frame)
        header_layout.setContentsMargins(8, 4, 6, 4)
        header_layout.setSpacing(6)
        
        # Icon
        icon_label = QtWidgets.QLabel("◆")
        icon_label.setObjectName("HeaderIcon")
        
        # Title
        title_label = QtWidgets.QLabel("Scene Cleanup Tool")
        title_label.setObjectName("HeaderTitle")
        
        header_layout.addWidget(icon_label)
        header_layout.addWidget(title_label)
        header_layout.addStretch()
        
        # Help button
        help_button = QtWidgets.QToolButton()
        help_button.setObjectName("HelpButton")
        help_button.setText("?")
        help_button.setFixedSize(22, 22)
        help_button.clicked.connect(self._show_help)
        header_layout.addWidget(help_button)
        
        # Close button
        close_button = QtWidgets.QToolButton()
        close_button.setObjectName("CloseButton")
        close_button.setIcon(
            self.style().standardIcon(QtWidgets.QStyle.SP_TitleBarCloseButton)
        )
        close_button.clicked.connect(self.close)
        header_layout.addWidget(close_button)
        
        parent_layout.addWidget(self.header_frame)
    
    def _create_delete_card(self, parent_layout):
        """Create delete hidden objects card."""
        delete_card = StylizedCard("Delete Hidden")
        d_layout = delete_card.content_layout()
        
        # Checkboxes
        self.cb_hidden_geo = QtWidgets.QCheckBox("Geometry")
        self.cb_hidden_geo.setChecked(True)
        d_layout.addWidget(self.cb_hidden_geo)
        
        self.cb_hidden_lights = QtWidgets.QCheckBox("Lights")
        self.cb_hidden_lights.setChecked(True)
        d_layout.addWidget(self.cb_hidden_lights)
        
        self.cb_hidden_cameras = QtWidgets.QCheckBox("Cameras (non-default)")
        self.cb_hidden_cameras.setChecked(False)
        d_layout.addWidget(self.cb_hidden_cameras)
        
        self.cb_hidden_layers = QtWidgets.QCheckBox("Layers + Contents")
        self.cb_hidden_layers.setChecked(True)
        d_layout.addWidget(self.cb_hidden_layers)
        
        self.cb_hidden_groups = QtWidgets.QCheckBox("Hidden Groups + Contents")
        self.cb_hidden_groups.setChecked(True)
        d_layout.addWidget(self.cb_hidden_groups)
        
        self.cb_empty_groups = QtWidgets.QCheckBox("Empty Groups")
        self.cb_empty_groups.setChecked(True)
        d_layout.addWidget(self.cb_empty_groups)
        
        # RUN button
        run_delete_btn = QtWidgets.QPushButton("RUN")
        run_delete_btn.setObjectName("RunDeleteButton")
        run_delete_btn.setFixedHeight(36)
        run_delete_btn.clicked.connect(self._run_delete_operations)
        d_layout.addWidget(run_delete_btn)
        
        parent_layout.addWidget(delete_card)
    
    def _create_operations_card(self, parent_layout):
        """Create operations card."""
        ops_card = StylizedCard("Operations")
        o_layout = ops_card.content_layout()
        
        # Checkboxes
        self.cb_delete_history = QtWidgets.QCheckBox("Delete All History")
        self.cb_delete_history.setChecked(True)
        o_layout.addWidget(self.cb_delete_history)
        
        self.cb_freeze_transforms = QtWidgets.QCheckBox("Freeze Transforms")
        self.cb_freeze_transforms.setChecked(True)
        o_layout.addWidget(self.cb_freeze_transforms)
        
        self.cb_remove_nodes = QtWidgets.QCheckBox("Remove Unused Nodes")
        self.cb_remove_nodes.setChecked(True)
        o_layout.addWidget(self.cb_remove_nodes)
        
        # RUN button
        run_ops_btn = QtWidgets.QPushButton("RUN")
        run_ops_btn.setObjectName("RunOpsButton")
        run_ops_btn.setFixedHeight(36)
        run_ops_btn.clicked.connect(self._run_cleanup_operations)
        o_layout.addWidget(run_ops_btn)
        
        parent_layout.addWidget(ops_card)
    
    def _apply_styles(self):
        """Apply centralized stylesheet with modern UI_modern theme."""
        style = """
        QDialog#%(root)s {
            background-color: #191b20;
            border-radius: 10px;
            border: 1px solid #343843;
            color: #e3e5ec;
            font-family: "Segoe UI", "Helvetica Neue", sans-serif;
            font-size: 12px;
        }

        QLabel {
            color: #e3e5ec;
        }

        QLabel#CardTitle {
            font-size: 13px;
            font-weight: 600;
            color: #f5f8ff;
        }

        QFrame#StylizedCard {
            background-color: #21232c;
            border-radius: 12px;
            border: 1px solid #2b303b;
        }

        QFrame#HeaderFrame {
            background-color: #21232c;
            border-bottom: 1px solid #2b303b;
        }

        QLabel#HeaderIcon {
            font-size: 14px;
            color: #58d3ff;
        }

        QLabel#HeaderTitle {
            font-size: 13px;
            font-weight: 600;
            color: #e3e5ec;
        }

        QToolButton#HelpButton {
            background-color: #58d3ff;
            color: #191b20;
            border-radius: 11px;
            font-size: 12px;
            font-weight: bold;
            border: none;
            padding: 0px;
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

        QPushButton {
            background-color: #2a2e3a;
            border-radius: 6px;
            border: 1px solid #3a3f4c;
            padding: 8px 12px;
            color: #e3e5ec;
            font-weight: 600;
        }
        QPushButton:hover {
            background-color: #343848;
        }
        QPushButton:pressed {
            background-color: #1a1c24;
        }

        QPushButton#RunDeleteButton {
            background-color: #5c1f1f;
            border-color: #7c2a2a;
            color: #ffc9c9;
        }
        QPushButton#RunDeleteButton:hover {
            background-color: #7c2a2a;
            border-color: #993636;
        }

        QPushButton#RunOpsButton {
            background-color: #1f4d2e;
            border-color: #2a6640;
            color: #c9ffd7;
        }
        QPushButton#RunOpsButton:hover {
            background-color: #2a6640;
            border-color: #367f52;
        }

        QCheckBox {
            spacing: 6px;
            color: #e3e5ec;
        }
        QCheckBox::indicator {
            width: 12px;
            height: 12px;
            border-radius: 3px;
            border: 1px solid #3a3f4c;
            background-color: #232632;
        }
        QCheckBox::indicator:checked {
            background-color: #6ac8ff;
            border-color: #9fe0ff;
        }

        QScrollArea#BodyScrollArea {
            border: none;
            background-color: #191b20;
        }
        QScrollBar:vertical {
            background-color: #191b20;
            width: 12px;
            border-radius: 6px;
        }
        QScrollBar::handle:vertical {
            background-color: #262a35;
            border-radius: 6px;
            min-height: 20px;
        }
        QScrollBar::handle:vertical:hover {
            background-color: #343843;
        }
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
            height: 0px;
        }

        QTextEdit {
            background-color: #262a35;
            border: 1px solid #343843;
            border-radius: 6px;
            padding: 8px;
            font-size: 11px;
            color: #e3e5ec;
            font-family: 'Courier New', monospace;
        }
        """ % {"root": WINDOW_OBJECT_NAME}
        self.setStyleSheet(style)
    
    def _run_delete_operations(self):
        """Execute delete operations and show results dialog."""
        # Check if any options are selected
        if not any([
            self.cb_hidden_geo.isChecked(),
            self.cb_hidden_lights.isChecked(),
            self.cb_hidden_cameras.isChecked(),
            self.cb_hidden_layers.isChecked(),
            self.cb_hidden_groups.isChecked(),
            self.cb_empty_groups.isChecked()
        ]):
            show_viewport_message("No options selected!")
            return
        
        # Open undo chunk
        cmds.undoInfo(openChunk=True, chunkName="SceneCleanup_Delete")
        
        try:
            operations = []
            
            # Delete hidden geometry
            if self.cb_hidden_geo.isChecked():
                hidden_geo = self._find_hidden_geometry()
                deleted_count = 0
                for obj in hidden_geo:
                    try:
                        if cmds.objExists(obj):
                            cmds.delete(obj)
                            deleted_count += 1
                    except:
                        pass
                operations.append(f"Deleted {deleted_count} hidden geometry objects")
            
            # Delete hidden lights
            if self.cb_hidden_lights.isChecked():
                hidden_lights = self._find_hidden_lights()
                light_count = 0
                for obj in hidden_lights:
                    try:
                        if cmds.objExists(obj):
                            cmds.delete(obj)
                            light_count += 1
                    except:
                        pass
                operations.append(f"Deleted {light_count} hidden lights")
            
            # Delete hidden cameras (excluding default Maya cameras)
            if self.cb_hidden_cameras.isChecked():
                hidden_cameras = self._find_hidden_cameras()
                cam_count = 0
                for obj in hidden_cameras:
                    try:
                        if cmds.objExists(obj):
                            cmds.delete(obj)
                            cam_count += 1
                    except:
                        pass
                operations.append(f"Deleted {cam_count} hidden cameras (kept default cameras)")
            
            # Delete layers and their contents
            if self.cb_hidden_layers.isChecked():
                hidden_layers = self._find_hidden_layers()
                layer_count = 0
                objects_in_layers = 0
                for layer in hidden_layers:
                    try:
                        if cmds.objExists(layer):
                            # Get all objects in the layer
                            layer_members = cmds.editDisplayLayerMembers(layer, query=True, fullNames=True) or []
                            # Delete layer members first
                            for member in layer_members:
                                try:
                                    if cmds.objExists(member):
                                        cmds.delete(member)
                                        objects_in_layers += 1
                                except:
                                    pass
                            # Then delete the layer
                            cmds.delete(layer)
                            layer_count += 1
                    except:
                        pass
                operations.append(f"Deleted {layer_count} layers with {objects_in_layers} objects")
            
            # Delete hidden groups and their contents
            if self.cb_hidden_groups.isChecked():
                hidden_groups = self._find_hidden_groups()
                groups_deleted = 0
                objects_in_groups = 0
                for group in hidden_groups:
                    try:
                        if cmds.objExists(group):
                            # Get all descendants (children at all levels)
                            descendants = cmds.listRelatives(group, allDescendents=True, fullPath=True) or []
                            objects_in_groups += len(descendants)
                            # Delete the entire group hierarchy (includes all children)
                            cmds.delete(group)
                            groups_deleted += 1
                    except:
                        pass
                operations.append(f"Deleted {groups_deleted} hidden groups with {objects_in_groups} objects")
            
            # Delete empty groups
            if self.cb_empty_groups.isChecked():
                empty_groups = self._find_empty_groups()
                groups_deleted = 0
                for group in empty_groups:
                    try:
                        if cmds.objExists(group):
                            cmds.delete(group)
                            groups_deleted += 1
                    except:
                        pass
                operations.append(f"Deleted {groups_deleted} empty groups")
            
            # Close undo chunk
            cmds.undoInfo(closeChunk=True)
            
            # Show results dialog
            self._show_results_dialog(operations, "Delete Operations")
            
        except Exception as e:
            cmds.undoInfo(closeChunk=True)
            QtWidgets.QMessageBox.critical(
                self,
                "Error",
                f"Error during delete operations:\n{str(e)}"
            )
    
    def _run_cleanup_operations(self):
        """Execute cleanup operations and show results dialog."""
        # Check if any options are selected
        if not any([
            self.cb_delete_history.isChecked(),
            self.cb_freeze_transforms.isChecked(),
            self.cb_remove_nodes.isChecked()
        ]):
            show_viewport_message("No operations selected!")
            return
        
        # Open undo chunk
        cmds.undoInfo(openChunk=True, chunkName="SceneCleanup_Operations")
        
        try:
            operations = []
            
            # Delete history
            if self.cb_delete_history.isChecked():
                try:
                    cmds.select(all=True)
                    mel.eval('DeleteAllHistory;')
                    operations.append("Deleted all construction history")
                except Exception as e:
                    operations.append(f"History deletion: {str(e)}")
            
            # Freeze transformations
            if self.cb_freeze_transforms.isChecked():
                try:
                    all_transforms = cmds.ls(transforms=True)
                    # Filter out default objects and cameras
                    valid_transforms = [t for t in all_transforms if not any(
                        default in t for default in ['persp', 'top', 'front', 'side', 'default']
                    )]
                    
                    if valid_transforms:
                        cmds.select(valid_transforms)
                        cmds.makeIdentity(apply=True, translate=True, rotate=True, scale=True)
                        operations.append(f"Froze transformations on {len(valid_transforms)} objects")
                except Exception as e:
                    operations.append(f"Freeze transforms: {str(e)}")
            
            # Remove unused nodes
            if self.cb_remove_nodes.isChecked():
                try:
                    mel.eval('MLdeleteUnused;')
                    operations.append("Removed unused nodes")
                except Exception as e:
                    operations.append(f"Remove nodes: {str(e)}")
            
            # Close undo chunk
            cmds.undoInfo(closeChunk=True)
            
            # Show results dialog
            self._show_results_dialog(operations, "Cleanup Operations")
            
        except Exception as e:
            cmds.undoInfo(closeChunk=True)
            QtWidgets.QMessageBox.critical(
                self,
                "Error",
                f"Error during cleanup operations:\n{str(e)}"
            )
    
    def _show_results_dialog(self, operations, title):
        """Show results dialog with Commit/Revert options."""
        """Show results dialog with Commit/Revert options."""
        dialog = QtWidgets.QDialog(self)
        dialog.setWindowTitle(title)
        dialog.setModal(True)
        dialog.setFixedSize(380, 320)
        dialog.setStyleSheet("""
            QDialog {
                background-color: #191b20;
                color: #e3e5ec;
            }
            QLabel {
                color: #e3e5ec;
            }
            QPushButton {
                background-color: #2a2e3a;
                border-radius: 6px;
                border: 1px solid #3a3f4c;
                padding: 10px 16px;
                color: #e3e5ec;
                font-weight: 600;
                font-size: 13px;
            }
            QPushButton:hover {
                background-color: #343848;
            }
            QPushButton#RevertButton {
                background-color: #5c1f1f;
                border-color: #7c2a2a;
                color: #ffc9c9;
            }
            QPushButton#RevertButton:hover {
                background-color: #7c2a2a;
            }
            QPushButton#CommitButton {
                background-color: #1f4d2e;
                border-color: #2a6640;
                color: #c9ffd7;
            }
            QPushButton#CommitButton:hover {
                background-color: #2a6640;
            }
            QTextEdit {
                background-color: #262a35;
                border: 1px solid #343843;
                border-radius: 6px;
                padding: 8px;
                font-size: 11px;
                color: #e3e5ec;
                font-family: 'Courier New', monospace;
            }
        """)
        
        layout = QtWidgets.QVBoxLayout(dialog)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 20, 20, 20)
        
        # Title
        title_label = QtWidgets.QLabel("Operations Completed")
        title_label.setStyleSheet("font-size: 15px; font-weight: bold;")
        title_label.setAlignment(QtCore.Qt.AlignCenter)
        layout.addWidget(title_label)
        
        # Results text
        results_text = QtWidgets.QTextEdit()
        results_text.setReadOnly(True)
        
        results_msg = "\n".join([f"✓ {op}" for op in operations])
        results_text.setText(results_msg)
        layout.addWidget(results_text)
        
        # Info label
        info_label = QtWidgets.QLabel("Review the changes and choose:")
        info_label.setStyleSheet("font-size: 11px; color: #9CA3AF;")
        info_label.setAlignment(QtCore.Qt.AlignCenter)
        layout.addWidget(info_label)
        
        # Buttons layout
        button_layout = QtWidgets.QHBoxLayout()
        button_layout.setSpacing(10)
        
        # Revert button
        revert_btn = QtWidgets.QPushButton("REVERT")
        revert_btn.setObjectName("RevertButton")
        revert_btn.setFixedHeight(40)
        
        def on_revert():
            try:
                cmds.undo()
                show_viewport_message("Changes reverted!")
            except:
                show_viewport_message("Undo failed!")
            dialog.accept()
        
        revert_btn.clicked.connect(on_revert)
        
        # Commit button
        commit_btn = QtWidgets.QPushButton("COMMIT")
        commit_btn.setObjectName("CommitButton")
        commit_btn.setFixedHeight(40)
        
        def on_commit():
            show_viewport_message("Changes committed!")
            dialog.accept()
        
        commit_btn.clicked.connect(on_commit)
        
        button_layout.addWidget(revert_btn)
        button_layout.addWidget(commit_btn)
        
        layout.addLayout(button_layout)
        
        dialog.exec_()
    
    def _is_visibility_animated(self, node):
        """
        Check if the visibility attribute has animation (keyframes or connections).
        
        Args:
            node (str): Node name to check
            
        Returns:
            bool: True if visibility is animated, False otherwise
        """
        try:
            visibility_attr = f"{node}.visibility"
            
            # Check for keyframes on visibility
            keyframes = cmds.keyframe(visibility_attr, query=True, keyframeCount=True)
            if keyframes and keyframes > 0:
                return True
            
            # Check for incoming connections to visibility
            connections = cmds.listConnections(visibility_attr, source=True, destination=False)
            if connections:
                return True
            
            return False
        except:
            return False
    
    def _find_hidden_geometry(self):
        """Find all hidden geometry in the scene."""
        hidden = []
        try:
            # Get all mesh transforms
            all_meshes = cmds.ls(type='mesh', long=True)
            
            for mesh in all_meshes:
                # Get transform node
                transforms = cmds.listRelatives(mesh, parent=True, fullPath=True)
                if transforms:
                    transform = transforms[0]
                    # Check visibility
                    try:
                        if not cmds.getAttr(f"{transform}.visibility"):
                            # Skip if visibility is animated
                            if self._is_visibility_animated(transform):
                                continue
                            # Don't include default cameras or their children
                            if not any(default in transform for default in ['persp', 'top', 'front', 'side']):
                                hidden.append(transform)
                    except:
                        pass
        except Exception as e:
            print(f"Error finding hidden geometry: {e}")
        
        return list(set(hidden))  # Remove duplicates
    
    def _find_hidden_lights(self):
        """Find all hidden lights in the scene."""
        hidden = []
        try:
            # Get all lights
            all_lights = cmds.ls(lights=True, long=True)
            
            for light in all_lights:
                # Get transform node
                transforms = cmds.listRelatives(light, parent=True, fullPath=True)
                if transforms:
                    transform = transforms[0]
                    # Check visibility
                    try:
                        if not cmds.getAttr(f"{transform}.visibility"):
                            # Skip if visibility is animated
                            if self._is_visibility_animated(transform):
                                continue
                            hidden.append(transform)
                    except:
                        pass
        except Exception as e:
            print(f"Error finding hidden lights: {e}")
        
        return hidden
    
    def _find_hidden_cameras(self):
        """
        Find all hidden cameras (excluding default Maya cameras: top, side, front, persp).
        
        Returns:
            list: List of hidden camera transform nodes (full paths)
        """
        hidden = []
        try:
            # Default camera names to ALWAYS keep (never delete these)
            default_cameras = ['persp', 'top', 'front', 'side']
            
            # Get all cameras in the scene
            all_cameras = cmds.ls(cameras=True, long=True)
            
            for camera in all_cameras:
                # Get transform node from camera shape
                transforms = cmds.listRelatives(camera, parent=True, fullPath=True)
                if not transforms:
                    continue
                
                transform = transforms[0]
                
                # Get the short name (without namespace/path) for checking
                short_name = transform.split('|')[-1].split(':')[-1]
                
                # Skip if this is a default Maya camera
                if short_name in default_cameras:
                    continue
                
                # Check if the camera is hidden (visibility off)
                try:
                    # Check transform visibility first
                    is_visible = cmds.getAttr(f"{transform}.visibility")
                    
                    # If transform is visible, check camera shape visibility too
                    if is_visible:
                        is_visible = cmds.getAttr(f"{camera}.visibility")
                    
                    # If not visible, check if it's animated before adding to list
                    if not is_visible:
                        # Skip if visibility is animated
                        if self._is_visibility_animated(transform):
                            continue
                        hidden.append(transform)
                        
                except Exception as e:
                    # If we can't get visibility, skip this camera
                    print(f"Could not check visibility for {transform}: {e}")
                    pass
                    
        except Exception as e:
            print(f"Error finding hidden cameras: {e}")
        
        return hidden
    
    def _find_hidden_layers(self):
        """Find all layers with visibility off."""
        hidden = []
        try:
            # Get all display layers
            all_layers = cmds.ls(type='displayLayer')
            
            for layer in all_layers:
                # Skip default layer
                if layer == 'defaultLayer':
                    continue
                
                # Check visibility
                try:
                    if not cmds.getAttr(f"{layer}.visibility"):
                        hidden.append(layer)
                except:
                    pass
        except Exception as e:
            print(f"Error finding hidden layers: {e}")
        
        return hidden
    
    def _find_hidden_groups(self):
        """
        Find all hidden groups (transform nodes with visibility off).
        
        Returns:
            list: List of hidden group transform nodes (full paths)
        """
        hidden = []
        try:
            # Get all transform nodes
            all_transforms = cmds.ls(type='transform', long=True)
            
            # Default nodes to skip
            default_objects = ['persp', 'top', 'front', 'side']
            
            for transform in all_transforms:
                # Get short name for checking defaults
                short_name = transform.split('|')[-1].split(':')[-1]
                
                # Skip default objects
                if short_name in default_objects:
                    continue
                
                # Check if it has shape nodes
                shapes = cmds.listRelatives(transform, shapes=True, fullPath=True) or []
                
                # Skip if it has mesh shapes (that's geometry, not a group)
                has_mesh = False
                has_camera = False
                has_light = False
                
                for shape in shapes:
                    node_type = cmds.nodeType(shape)
                    if node_type == 'mesh':
                        has_mesh = True
                        break
                    elif node_type == 'camera':
                        has_camera = True
                        break
                    elif 'Light' in node_type or node_type in ['pointLight', 'spotLight', 'directionalLight', 'areaLight', 'volumeLight']:
                        has_light = True
                        break
                
                # Skip if it's geometry, camera, or light (those are handled separately)
                if has_mesh or has_camera or has_light:
                    continue
                
                # Check visibility
                try:
                    is_visible = cmds.getAttr(f"{transform}.visibility")
                    
                    # If not visible, check if it's animated before adding
                    if not is_visible:
                        # Skip if visibility is animated
                        if self._is_visibility_animated(transform):
                            continue
                        hidden.append(transform)
                        
                except Exception as e:
                    # If we can't get visibility, skip this transform
                    pass
                    
        except Exception as e:
            print(f"Error finding hidden groups: {e}")
        
        return hidden
    
    def _find_empty_groups(self):
        """
        Find all empty groups (transform nodes with no children).
        
        Returns:
            list: List of empty group transform nodes (full paths)
        """
        empty = []
        try:
            # Get all transform nodes
            all_transforms = cmds.ls(type='transform', long=True)
            
            # Default nodes to skip
            default_objects = ['persp', 'top', 'front', 'side']
            
            for transform in all_transforms:
                # Get short name for checking defaults
                short_name = transform.split('|')[-1].split(':')[-1]
                
                # Skip default objects
                if short_name in default_objects:
                    continue
                
                # Skip if it's a camera
                shapes = cmds.listRelatives(transform, shapes=True, fullPath=True) or []
                if shapes:
                    # Check if any shape is a camera
                    is_camera = False
                    for shape in shapes:
                        if cmds.nodeType(shape) == 'camera':
                            is_camera = True
                            break
                    if is_camera:
                        continue
                
                # Check if the transform has any children (shapes or other transforms)
                children = cmds.listRelatives(transform, children=True, fullPath=True) or []
                
                # If no children, it's an empty group
                if not children:
                    empty.append(transform)
                    
        except Exception as e:
            print(f"Error finding empty groups: {e}")
        
        return empty
    
    def _show_help(self):
        """Show help dialog."""
        help_dialog = QtWidgets.QDialog(self)
        help_dialog.setWindowTitle("Help")
        help_dialog.setFixedSize(420, 520)
        help_dialog.setStyleSheet("""
            QDialog {
                background-color: #191b20;
                color: #e3e5ec;
            }
            QLabel {
                color: #e3e5ec;
            }
            QPushButton {
                background-color: #58d3ff;
                color: #191b20;
                border-radius: 6px;
                padding: 10px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #6ac8ff;
            }
        """)
        
        layout = QtWidgets.QVBoxLayout(help_dialog)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 20, 20, 20)
        
        # Help text
        help_text = QtWidgets.QLabel("""
<b>Maya Scene Cleanup Tool</b><br><br>
<b>What this script does:</b><br>
This tool provides comprehensive scene cleanup operations to optimize
your Maya scenes. It can delete hidden objects, remove unused nodes,
delete construction history, and freeze transformations.<br><br>
<b>How it works:</b><br>
1. Select the cleanup options you want to perform<br>
2. Click 'RUN' to execute the operations immediately<br>
3. Review the results in the popup dialog<br>
4. Click 'COMMIT' to keep the changes or 'REVERT' to undo<br><br>
<b>Two Sections:</b><br>
• <b>Delete Hidden:</b> Removes hidden objects (RED button)<br>
• <b>Operations:</b> Scene optimization tasks (GREEN button)<br><br>
<b>Delete Options:</b><br>
• <b>Geometry:</b> Deletes mesh objects with visibility off<br>
• <b>Lights:</b> Removes lights that are hidden<br>
• <b>Cameras (non-default):</b> Deletes hidden cameras<br>
  <i>KEEPS default Maya cameras: top, side, front, persp</i><br>
• <b>Layers + Contents:</b> Removes layers with visibility off<br>
  <i>including all objects inside those layers</i><br>
• <b>Hidden Groups + Contents:</b> Deletes groups with visibility off<br>
  <i>including all child objects and nested groups</i><br>
• <b>Empty Groups:</b> Deletes transform nodes with no children<br>
  <i>Cleans up unused group nodes in your scene</i><br><br>
<b>PROTECTED:</b> Objects with animated visibility (keyframes or<br>
connections on visibility attribute) will NOT be deleted.<br><br>
<b>Operations:</b><br>
• <b>Delete All History:</b> Removes construction history<br>
• <b>Freeze Transforms:</b> Applies transformations to objects<br>
• <b>Remove Unused Nodes:</b> Deletes unused nodes/deformers<br><br>
<b>Note:</b> Changes can be reverted before committing!<br><br>
<i>Created by ameneu and Claude Sonnet 4.5<br>
December 2025 - v.n01_007</i>
        """)
        help_text.setWordWrap(True)
        help_text.setStyleSheet("font-size: 12px; padding: 6px;")
        
        layout.addWidget(help_text)
        
        # Close button
        close_btn = QtWidgets.QPushButton("Close")
        close_btn.setFixedHeight(36)
        close_btn.clicked.connect(help_dialog.close)
        layout.addWidget(close_btn)
        
        help_dialog.exec_()
    
    # Drag functionality
    def mousePressEvent(self, event):
        """Handle mouse press for dragging."""
        if event.button() == QtCore.Qt.LeftButton and event.pos().y() <= self.header_frame.height():
            self._drag_active = True
            self._drag_pos = event.globalPos() - self.frameGeometry().topLeft()
            event.accept()
        else:
            self._drag_active = False
            super(SceneCleanupTool, self).mousePressEvent(event)
    
    def mouseMoveEvent(self, event):
        """Handle mouse move for dragging."""
        if self._drag_active and event.buttons() & QtCore.Qt.LeftButton:
            self.move(event.globalPos() - self._drag_pos)
            event.accept()
        else:
            super(SceneCleanupTool, self).mouseMoveEvent(event)
    
    def mouseReleaseEvent(self, event):
        """Handle mouse release for dragging."""
        self._drag_active = False
        super(SceneCleanupTool, self).mouseReleaseEvent(event)


def show_ui():
    """
    Convenience function to show the scene cleanup tool.
    
    Returns:
        SceneCleanupTool: The tool instance
    """
    # Close existing window
    for widget in QtWidgets.QApplication.allWidgets():
        if widget.objectName() == WINDOW_OBJECT_NAME:
            widget.close()
            widget.deleteLater()
    
    tool = SceneCleanupTool()
    tool.move(520, 226)  # Standard position
    tool.show()
    return tool


# Auto-executable line
if __name__ == "__main__":
    show_ui()

# ── Callable entry point ──────────────────────────────────────────────────
show = show_ui  # alias — call: import ab_sceneCleanup_v01; ab_sceneCleanup_v01.show()
