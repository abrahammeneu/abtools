# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_cameraViewManager_v01.py  (was ab_CollapsibleGroupBox)
"""
Maya Camera View Manager

A tool for storing and managing camera views with custom names and drag-and-drop reordering.

.. module:: camera_view_manager
   :platform: Maya 2024
   :synopsis: Camera view bookmark manager with timeline-like interface

.. moduleauthor:: ameneu and Claude Sonnet 4

Script created by ameneu and Claude Sonnet 4
Date: 2025-07-15
Version: v01_001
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
import maya.mel as mel
import maya.OpenMayaUI as omui
import json
import time


def maya_main_window():
    """
    Get Maya's main window as a Python object.
    
    :return: Maya main window
    :rtype: QWidget
    """
    main_window_ptr = omui.MQtUtil.mainWindow()
    return wrapInstance(int(main_window_ptr), QtWidgets.QWidget)


class QCollapsibleGroupBox(_AbClickAway, QtWidgets.QWidget):
    """
    A collapsible group box widget.
    """
    def __init__(self, title="", parent=None):
        super(QCollapsibleGroupBox, self).__init__(parent)
        
        self.toggle_button = QtWidgets.QToolButton(text=title, checkable=True, checked=False)
        self.toggle_button.setStyleSheet("QToolButton { border: none; }")
        self.toggle_button.setToolButtonStyle(QtCore.Qt.ToolButtonTextBesideIcon)
        self.toggle_button.setArrowType(QtCore.Qt.RightArrow)
        self.toggle_button.pressed.connect(self.on_pressed)

        self.toggle_animation = QtCore.QParallelAnimationGroup(self)

        self.content_area = QtWidgets.QScrollArea(maximumHeight=0, minimumHeight=0)
        self.content_area.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
        self.content_area.setFrameShape(QtWidgets.QFrame.NoFrame)

        lay = QtWidgets.QVBoxLayout(self)
        lay.setSpacing(0)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.toggle_button)
        lay.addWidget(self.content_area)

        self.toggle_animation.addAnimation(QtCore.QPropertyAnimation(self, b"minimumHeight"))
        self.toggle_animation.addAnimation(QtCore.QPropertyAnimation(self, b"maximumHeight"))
        self.toggle_animation.addAnimation(QtCore.QPropertyAnimation(self.content_area, b"maximumHeight"))

    def on_pressed(self):
        checked = self.toggle_button.isChecked()
        self.toggle_button.setArrowType(QtCore.Qt.DownArrow if not checked else QtCore.Qt.RightArrow)
        self.toggle_animation.setDirection(QtCore.QAbstractAnimation.Forward if not checked else QtCore.QAbstractAnimation.Backward)
        self.toggle_animation.start()

    def setContentLayout(self, layout):
        lay = self.content_area.layout()
        del lay
        self.content_area.setLayout(layout)
        collapsed_height = (self.sizeHint().height() - self.content_area.maximumHeight())
        content_height = layout.sizeHint().height()
        for i in range(self.toggle_animation.animationCount()):
            animation = self.toggle_animation.animationAt(i)
            animation.setDuration(200)
            animation.setStartValue(collapsed_height)
            animation.setEndValue(collapsed_height + content_height)

        content_animation = self.toggle_animation.animationAt(self.toggle_animation.animationCount() - 1)
        content_animation.setDuration(200)
        content_animation.setStartValue(0)
        content_animation.setEndValue(content_height)


class DraggableListWidget(QListWidget):
    """
    Custom QListWidget with drag and drop reordering capability.
    """
    
    items_reordered = Signal()
    
    def __init__(self, parent=None):
        super(DraggableListWidget, self).__init__(parent)
        self.setDragDropMode(QListWidget.InternalMove)
        self.setDefaultDropAction(Qt.MoveAction)
        self.setSelectionMode(QListWidget.SingleSelection)
        
    def dropEvent(self, event):
        """Handle drop events and emit reordered signal."""
        super(DraggableListWidget, self).dropEvent(event)
        self.items_reordered.emit()


class CameraViewItem(QListWidgetItem):
    """
    Custom list widget item for storing camera view data.
    """
    
    def __init__(self, camera_name, custom_name, bookmark_name):
        super(CameraViewItem, self).__init__()
        self.camera_name = camera_name
        self.custom_name = custom_name
        self.bookmark_name = bookmark_name
        self.update_display()
        
    def update_display(self):
        """Update the display text of the item."""
        display_text = f"{self.custom_name} ({self.camera_name})"
        self.setText(display_text)
        self.setToolTip(f"Camera: {self.camera_name}\nCustom Name: {self.custom_name}\nBookmark: {self.bookmark_name}")


class CameraViewManager(QMainWindow):
    """
    Main window for the Camera View Manager tool.
    
    This tool allows users to store camera views with custom names and reorder them
    using a drag-and-drop interface similar to a timeline.
    """
    
    WINDOW_TITLE = "Camera View Manager"
    OPTION_VAR_NAME = "cameraViewManagerData"
    
    def __init__(self, parent=maya_main_window()):
        super(CameraViewManager, self).__init__(parent)
        
        self.setWindowTitle(self.WINDOW_TITLE)
        self.setMinimumSize(400, 300)
        self.setWindowFlags(self.windowFlags() | Qt.Tool)
        
        self.stored_views = []
        self.setup_ui()
        self.load_data()
        
        # Connect signals
        self.view_list.items_reordered.connect(self.save_data)
        self.view_list.items_reordered.connect(self.update_timeline_slider)
        self.view_list.itemSelectionChanged.connect(self.on_selection_changed)
        self.view_list.itemClicked.connect(self.go_to_clicked_view)  # Click to go to view
        
    def setup_ui(self):
        """Create and setup the user interface."""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        main_layout = QVBoxLayout(central_widget)
        
        # Current camera info
        camera_layout = QHBoxLayout()
        camera_layout.addWidget(QLabel("Current Camera:"))
        self.camera_label = QLabel("None")
        self.camera_label.setStyleSheet("font-weight: bold; color: #0066cc;")
        camera_layout.addWidget(self.camera_label)
        camera_layout.addStretch()
        main_layout.addLayout(camera_layout)
        
        # Control buttons layout
        controls_layout = QHBoxLayout()
        
        # Store current view button
        self.store_btn = QPushButton("Store Current View")
        self.store_btn.clicked.connect(self.store_current_view)
        controls_layout.addWidget(self.store_btn)
        
        # Custom name input
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Enter custom name...")
        self.name_input.returnPressed.connect(self.store_current_view)
        controls_layout.addWidget(self.name_input)
        
        main_layout.addLayout(controls_layout)
        
        # Timeline-like view list
        list_layout = QVBoxLayout()
        list_layout.addWidget(QLabel("Stored Views (click to go, drag to reorder):"))
        
        self.view_list = DraggableListWidget()
        self.view_list.setAlternatingRowColors(True)
        self.view_list.setMinimumHeight(150)
        list_layout.addWidget(self.view_list)
        
        # Timeline slider
        timeline_layout = QVBoxLayout()
        timeline_layout.addWidget(QLabel("Timeline Slider:"))
        
        slider_layout = QHBoxLayout()
        slider_layout.addWidget(QLabel("◀"))
        
        self.timeline_slider = QSlider(Qt.Horizontal)
        self.timeline_slider.setMinimum(0)
        self.timeline_slider.setMaximum(0)
        self.timeline_slider.setEnabled(False)
        self.timeline_slider.valueChanged.connect(self.on_timeline_slider_changed)
        slider_layout.addWidget(self.timeline_slider)
        
        slider_layout.addWidget(QLabel("▶"))
        
        # Slider position label
        self.slider_position_label = QLabel("0 / 0")
        slider_layout.addWidget(self.slider_position_label)
        
        timeline_layout.addLayout(slider_layout)
        list_layout.addLayout(timeline_layout)
        
        # View control buttons
        view_controls_layout = QHBoxLayout()
        
        self.rename_btn = QPushButton("Rename")
        self.rename_btn.clicked.connect(self.rename_selected_view)
        view_controls_layout.addWidget(self.rename_btn)
        
        self.remove_btn = QPushButton("Remove")
        self.remove_btn.clicked.connect(self.remove_selected_view)
        self.remove_btn.setStyleSheet("background-color: #f44336; color: white;")
        view_controls_layout.addWidget(self.remove_btn)
        
        view_controls_layout.addStretch()
        list_layout.addLayout(view_controls_layout)
        main_layout.addLayout(list_layout)
        
        # Help section (collapsible)
        self.setup_help_section(main_layout)
        
        # Update current camera display
        self.update_current_camera()
        
        # Enable/disable buttons based on selection
        self.on_selection_changed()
        
    def setup_help_section(self, parent_layout):
        """Setup the collapsible help section."""
        help_group = QCollapsibleGroupBox("Help")
        
        help_layout = QVBoxLayout()
        
        help_text = QTextEdit()
        help_text.setReadOnly(True)
        help_text.setMaximumHeight(120)
        help_content = """
<b>What this script does:</b><br>
Stores camera views with custom names and allows easy switching between them using a timeline-like interface.

<b>How it works:</b><br>
1. Look through the camera you want to store<br>
2. Enter a custom name (or leave empty for auto-naming like "persp_view_0001")<br>
3. Click "Store Current View" to save the camera position<br>
4. <b>Click directly on any view name</b> to go to that position<br>
5. Use the <b>timeline slider</b> to smoothly navigate through all views in order<br>
6. Drag and drop items in the list to reorder them

<b>Created by ameneu and AI</b> - July 2025 - Version v01_001
        """
        help_text.setHtml(help_content)
        help_layout.addWidget(help_text)
        
        help_group.setContentLayout(help_layout)
        parent_layout.addWidget(help_group)
        
    def update_current_camera(self):
        """Update the current camera display."""
        try:
            current_camera = cmds.lookThru(query=True)
            if current_camera:
                # Get the transform node if it's a shape
                if cmds.nodeType(current_camera) == 'camera':
                    transform = cmds.listRelatives(current_camera, parent=True)[0]
                    self.camera_label.setText(transform)
                else:
                    self.camera_label.setText(current_camera)
            else:
                self.camera_label.setText("None")
        except:
            self.camera_label.setText("Unknown")
            
    def get_current_camera(self):
        """
        Get the current camera transform node.
        
        :return: Camera transform name or None
        :rtype: str or None
        """
        try:
            current_camera = cmds.lookThru(query=True)
            if current_camera and cmds.objExists(current_camera):
                if cmds.nodeType(current_camera) == 'camera':
                    # It's a shape node, get the transform
                    transform = cmds.listRelatives(current_camera, parent=True)
                    return transform[0] if transform else None
                else:
                    # It's already a transform
                    return current_camera
        except:
            pass
        return None
        
    def get_auto_view_name(self, camera_name):
        """
        Generate an automatic view name based on camera and existing views.
        
        :param camera_name: Name of the camera
        :type camera_name: str
        :return: Auto-generated view name
        :rtype: str
        """
        # Count existing views for this camera
        camera_view_count = 0
        for i in range(self.view_list.count()):
            item = self.view_list.item(i)
            if isinstance(item, CameraViewItem) and item.camera_name == camera_name:
                camera_view_count += 1
        
        return f"{camera_name}_view_{camera_view_count + 1:04d}"
        
    def store_current_view(self):
        """Store the current camera view with a custom name."""
        camera = self.get_current_camera()
        if not camera:
            QMessageBox.warning(self, "Warning", "No camera is currently active in the viewport.")
            return
            
        custom_name = self.name_input.text().strip()
        if not custom_name:
            custom_name = self.get_auto_view_name(camera)
            
        # Create unique bookmark name using total count of all views
        total_view_count = self.view_list.count()
        bookmark_name = f"cvmgr_{camera}_{total_view_count:03d}_{hash(custom_name) % 1000:03d}"
        
        try:
            # Store the camera view using Maya's cameraView command
            cmds.cameraView(camera=camera, name=bookmark_name, addBookmark=True)
            
            # Create list item
            item = CameraViewItem(camera, custom_name, bookmark_name)
            self.view_list.addItem(item)
            
            # Clear the input field
            self.name_input.clear()
            
            # Update timeline slider
            self.update_timeline_slider()
            
            # Save data
            self.save_data()
            
            # Show success message
            self.statusBar().showMessage(f"Stored view '{custom_name}' for camera '{camera}'", 3000)
            
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to store camera view: {str(e)}")
            
    def go_to_clicked_view(self, item):
        """Apply the clicked camera view."""
        if isinstance(item, CameraViewItem):
            self.apply_camera_view(item)
            
    def apply_camera_view(self, camera_view_item):
        """
        Apply a camera view item.
        
        :param camera_view_item: The camera view item to apply
        :type camera_view_item: CameraViewItem
        """
        try:
            # Check if the camera still exists
            if not cmds.objExists(camera_view_item.camera_name):
                QMessageBox.warning(self, "Warning", 
                                  f"Camera '{camera_view_item.camera_name}' no longer exists.")
                return
                
            # Look through the camera first
            cmds.lookThru(camera_view_item.camera_name)
            
            # Apply the stored view
            cmds.cameraView(camera_view_item.bookmark_name, edit=True, 
                          camera=camera_view_item.camera_name, setCamera=True)
            
            # Update current camera display
            self.update_current_camera()
            
            self.statusBar().showMessage(
                f"Applied view '{camera_view_item.custom_name}' to camera '{camera_view_item.camera_name}'", 3000)
                
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to apply camera view: {str(e)}")
            
    def update_timeline_slider(self):
        """Update the timeline slider based on current views."""
        count = self.view_list.count()
        self.timeline_slider.setMaximum(max(0, count - 1))
        self.timeline_slider.setEnabled(count > 0)
        self.update_slider_position_label()
        
    def update_slider_position_label(self):
        """Update the slider position label."""
        current = self.timeline_slider.value() + 1 if self.timeline_slider.maximum() >= 0 else 0
        total = self.timeline_slider.maximum() + 1 if self.timeline_slider.maximum() >= 0 else 0
        self.slider_position_label.setText(f"{current} / {total}")
        
    def on_timeline_slider_changed(self, value):
        """Handle timeline slider value changes."""
        if 0 <= value < self.view_list.count():
            item = self.view_list.item(value)
            if isinstance(item, CameraViewItem):
                # Set selection to match slider
                self.view_list.setCurrentRow(value)
                # Apply the view
                self.apply_camera_view(item)
        self.update_slider_position_label()
            
    def rename_selected_view(self):
        """Rename the selected view."""
        current_item = self.view_list.currentItem()
        if not isinstance(current_item, CameraViewItem):
            return
            
        new_name, ok = QInputDialog.getText(
            self, "Rename View", "Enter new name:", text=current_item.custom_name)
            
        if ok and new_name.strip():
            current_item.custom_name = new_name.strip()
            current_item.update_display()
            self.save_data()
            
    def remove_selected_view(self):
        """Remove the selected view."""
        current_item = self.view_list.currentItem()
        if not isinstance(current_item, CameraViewItem):
            return
            
        reply = QMessageBox.question(
            self, "Confirm Remove", 
            f"Remove view '{current_item.custom_name}'?",
            QMessageBox.Yes | QMessageBox.No)
            
        if reply == QMessageBox.Yes:
            try:
                # Remove the Maya bookmark
                if cmds.cameraView(current_item.bookmark_name, query=True, exists=True):
                    cmds.cameraView(current_item.bookmark_name, removeBookmark=True)
            except:
                pass  # Bookmark may not exist anymore
                
            # Remove from list
            row = self.view_list.row(current_item)
            self.view_list.takeItem(row)
            
            # Update timeline slider
            self.update_timeline_slider()
            
            self.save_data()
            
    def on_selection_changed(self):
        """Handle selection changes in the view list."""
        has_selection = bool(self.view_list.currentItem())
        self.rename_btn.setEnabled(has_selection)
        self.remove_btn.setEnabled(has_selection)
        
        # Update timeline slider to match selection
        if has_selection:
            current_row = self.view_list.currentRow()
            if current_row != self.timeline_slider.value():
                self.timeline_slider.setValue(current_row)
        
    def save_data(self):
        """Save the current view data to Maya's option variables."""
        data = []
        for i in range(self.view_list.count()):
            item = self.view_list.item(i)
            if isinstance(item, CameraViewItem):
                data.append({
                    'camera_name': item.camera_name,
                    'custom_name': item.custom_name,
                    'bookmark_name': item.bookmark_name
                })
                
        json_data = json.dumps(data)
        cmds.optionVar(stringValue=(self.OPTION_VAR_NAME, json_data))
        
    def load_data(self):
        """Load view data from Maya's option variables."""
        if cmds.optionVar(exists=self.OPTION_VAR_NAME):
            try:
                json_data = cmds.optionVar(query=self.OPTION_VAR_NAME)
                data = json.loads(json_data)
                
                for view_data in data:
                    # Verify the bookmark still exists
                    bookmark_name = view_data.get('bookmark_name', '')
                    if bookmark_name and cmds.cameraView(bookmark_name, query=True, exists=True):
                        item = CameraViewItem(
                            view_data.get('camera_name', ''),
                            view_data.get('custom_name', ''),
                            bookmark_name
                        )
                        self.view_list.addItem(item)
                        
                # Update timeline slider after loading
                self.update_timeline_slider()
                        
            except Exception as e:
                print(f"Error loading camera view data: {e}")
                
    def closeEvent(self, event):
        """Handle window close event."""
        self.save_data()
        super(CameraViewManager, self).closeEvent(event)


def show_camera_view_manager():
    """
    Show the Camera View Manager window.
    
    :return: The camera view manager instance
    :rtype: CameraViewManager
    """
    # Close existing window if it exists
    for widget in QtWidgets.QApplication.allWidgets():
        if isinstance(widget, CameraViewManager):
            widget.close()
            
    # Create and show new window
    window = CameraViewManager()
    window.show()
    return window


# Auto-executable line
if __name__ == "__main__":
    show_camera_view_manager()


# ── Callable entry point ──────────────────────────────────────────────────
show = show_camera_view_manager  # alias
