#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_arnoldBackdrop_v01.py  (was ab_ArnoldBackdrop)
"""
Arnold Backdrop Generator
==========================

Creates a professional studio backdrop/cyclorama for Arnold renders with one click.

This tool generates a smooth backdrop consisting of a floor and walls with
curved transitions, perfect for product photography and character renders.
The normals are automatically flipped to show the interior, and the backdrop
is positioned on the grid.

Usage:
    Run the script in Maya's Script Editor or save as .py file and import.

Requirements:
    * Maya 2017+ (for PySide2 support)
    * PySide2 (included with Maya)

Examples:
    .. code-block:: python
        
        import arnold_backdrop_generator
        arnold_backdrop_generator.show_ui()

Notes:
    Script created by ameneu and Claude Sonnet 4.5
    Date: 2025-01-17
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
        print(f"Tool: {message}")


class ArnoldBackdropGenerator(_AbClickAway, QtWidgets.QWidget):
    """
    Arnold backdrop generator with one-click creation.
    
    Creates a studio cyclorama/backdrop perfect for Arnold rendering
    with smooth floor-to-wall transitions and properly oriented normals.
    """
    
    def __init__(self, parent=None):
        """Initialize the backdrop generator tool."""
        super(ArnoldBackdropGenerator, self).__init__(parent or maya_main_window())
        
        # Window properties
        self.window_title = "Backdrop Generator"
        self.setWindowTitle(self.window_title)
        self.setWindowFlags(QtCore.Qt.FramelessWindowHint | QtCore.Qt.Window)
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        
        # Drag functionality
        self._drag_pos = None
        self.setFixedSize(250, 420)  # Increased height for Arnold settings
        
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
        
        self.build_ui()
    
    def build_ui(self):
        """Create the main user interface."""
        self._update_styles()
        
        main_layout = QtWidgets.QVBoxLayout(self)
        main_layout.setContentsMargins(6, 6, 6, 6)
        main_layout.setSpacing(4)
        
        # Create header
        self._create_header(main_layout)
        
        # Create main content area
        self._create_main_content(main_layout)
        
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
                padding: 4px 6px;
                font-weight: bold;
                border: 1px solid {self.colors['bg_secondary']};
                font-size: {self.base_font_size - 1}px;
            }}
            
            QPushButton:hover {{
                border: 1px solid {self.colors['accent']};
            }}
            
            QSpinBox {{
                background-color: {self.colors['bg_secondary']};
                border: 1px solid {self.colors['bg_secondary']};
                border-radius: 3px;
                padding: 3px 4px;
                font-size: {self.base_font_size - 1}px;
                color: {self.colors['text']};
            }}
            
            QSpinBox:focus {{
                border: 1px solid {self.colors['accent']};
            }}
            
            QDoubleSpinBox {{
                background-color: {self.colors['bg_secondary']};
                border: 1px solid {self.colors['bg_secondary']};
                border-radius: 3px;
                padding: 3px 4px;
                font-size: {self.base_font_size - 1}px;
                color: {self.colors['text']};
            }}
            
            QDoubleSpinBox:focus {{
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
        """)
    
    def _create_header(self, parent_layout):
        """Create compact header with title and control buttons."""
        header_layout = QtWidgets.QHBoxLayout()
        header_layout.setSpacing(3)
        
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
                font-size: {self.base_font_size - 1}px;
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
        
        parent_layout.addLayout(header_layout)
    
    def _create_main_content(self, parent_layout):
        """Create the main content area with backdrop controls."""
        # Settings frame
        settings_frame = QtWidgets.QFrame()
        settings_layout = QtWidgets.QVBoxLayout(settings_frame)
        settings_layout.setContentsMargins(6, 6, 6, 6)
        settings_layout.setSpacing(6)
        
        # Section title
        title_label = QtWidgets.QLabel("Backdrop Settings")
        title_label.setStyleSheet(f"font-size: {self.base_font_size}px; font-weight: bold;")
        settings_layout.addWidget(title_label)
        
        # Subdivisions
        subdiv_layout = QtWidgets.QHBoxLayout()
        subdiv_label = QtWidgets.QLabel("Subdivisions:")
        subdiv_label.setFixedWidth(90)
        subdiv_label.setToolTip("Higher values create smoother curves")
        self.subdiv_spin = QtWidgets.QSpinBox()
        self.subdiv_spin.setRange(2, 20)
        self.subdiv_spin.setValue(5)
        self.subdiv_spin.setFixedHeight(24)
        subdiv_layout.addWidget(subdiv_label)
        subdiv_layout.addWidget(self.subdiv_spin)
        settings_layout.addLayout(subdiv_layout)
        
        # Size
        size_layout = QtWidgets.QHBoxLayout()
        size_label = QtWidgets.QLabel("Size:")
        size_label.setFixedWidth(90)
        size_label.setToolTip("Overall backdrop size")
        self.size_spin = QtWidgets.QDoubleSpinBox()
        self.size_spin.setRange(1.0, 100.0)
        self.size_spin.setValue(10.0)
        self.size_spin.setSingleStep(1.0)
        self.size_spin.setFixedHeight(24)
        size_layout.addWidget(size_label)
        size_layout.addWidget(self.size_spin)
        settings_layout.addLayout(size_layout)
        
        # Smooth divisions
        smooth_layout = QtWidgets.QHBoxLayout()
        smooth_label = QtWidgets.QLabel("Smooth Level:")
        smooth_label.setFixedWidth(90)
        smooth_label.setToolTip("Smoothness of the curved transition")
        self.smooth_spin = QtWidgets.QSpinBox()
        self.smooth_spin.setRange(0, 3)
        self.smooth_spin.setValue(1)
        self.smooth_spin.setFixedHeight(24)
        smooth_layout.addWidget(smooth_label)
        smooth_layout.addWidget(self.smooth_spin)
        settings_layout.addLayout(smooth_layout)
        
        parent_layout.addWidget(settings_frame)
        
        # Arnold options frame
        arnold_frame = QtWidgets.QFrame()
        arnold_layout = QtWidgets.QVBoxLayout(arnold_frame)
        arnold_layout.setContentsMargins(6, 6, 6, 6)
        arnold_layout.setSpacing(4)
        
        # Section title
        arnold_title = QtWidgets.QLabel("Arnold Settings")
        arnold_title.setStyleSheet(f"font-size: {self.base_font_size}px; font-weight: bold;")
        arnold_layout.addWidget(arnold_title)
        
        # Shadow matte checkbox
        self.shadow_matte_cb = QtWidgets.QCheckBox("Shadow Matte Material")
        self.shadow_matte_cb.setChecked(True)
        self.shadow_matte_cb.setStyleSheet(f"""
            QCheckBox {{
                color: {self.colors['text']};
                font-size: {self.base_font_size - 1}px;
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
        self.shadow_matte_cb.setToolTip("Creates aiShadowMatte material (catches shadows only)")
        arnold_layout.addWidget(self.shadow_matte_cb)
        
        # No cast shadows checkbox
        self.no_cast_cb = QtWidgets.QCheckBox("Don't Cast Shadows")
        self.no_cast_cb.setChecked(True)
        self.no_cast_cb.setStyleSheet(f"""
            QCheckBox {{
                color: {self.colors['text']};
                font-size: {self.base_font_size - 1}px;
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
        self.no_cast_cb.setToolTip("Backdrop won't cast shadows on other objects")
        arnold_layout.addWidget(self.no_cast_cb)
        
        parent_layout.addWidget(arnold_frame)
        
        # Create backdrop button (BIG)
        create_btn = QtWidgets.QPushButton("Create Backdrop")
        create_btn.setFixedHeight(50)
        create_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['success']};
                color: white;
                font-size: {self.base_font_size + 2}px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: #3DBD73;
            }}
        """)
        create_btn.clicked.connect(self._create_backdrop)
        parent_layout.addWidget(create_btn)
        
        # Info label
        info_label = QtWidgets.QLabel(
            "Creates a studio backdrop with smooth floor-to-wall transition, "
            "perfect for Arnold renders."
        )
        info_label.setWordWrap(True)
        info_label.setStyleSheet(f"font-size: {self.base_font_size - 2}px; color: {self.colors['text_muted']};")
        parent_layout.addWidget(info_label)
    
    def _create_backdrop(self):
        """Create the Arnold backdrop with one click."""
        try:
            # Get settings
            subdiv = self.subdiv_spin.value()
            size = self.size_spin.value()
            smooth_level = self.smooth_spin.value()
            apply_shadow_matte = self.shadow_matte_cb.isChecked()
            no_cast_shadows = self.no_cast_cb.isChecked()
            
            # Step 1: Create subdivided cube
            cube = cmds.polyCube(
                w=size, h=size, d=size,
                sx=subdiv, sy=subdiv, sz=subdiv,
                ax=[0, 1, 0], cuv=4, ch=1,
                name="backdrop"
            )[0]
            
            # Step 2: Position cube so floor sits on grid
            cmds.setAttr(f"{cube}.translateY", size/2)
            
            # Step 3: Delete faces to create backdrop shape
            # Get all faces
            all_faces = cmds.ls(f"{cube}.f[*]", flatten=True)
            
            faces_to_delete = []
            
            # Check each face's normal direction and delete if pointing up or forward
            for face in all_faces:
                # Get face normal
                face_info = cmds.polyInfo(face, fn=True)[0]
                # Parse normal values from string like "FACE_NORMAL   123: 0.000000 1.000000 0.000000"
                parts = face_info.split()
                nx, ny, nz = float(parts[-3]), float(parts[-2]), float(parts[-1])
                
                # Delete if normal points up (Y+) or forward (Z+)
                # Using threshold to account for subdivided faces
                if ny > 0.5 or nz > 0.5:
                    faces_to_delete.append(face)
            
            # Delete the faces
            if faces_to_delete:
                cmds.delete(faces_to_delete)
            
            # Step 4: Reverse normals so we see the interior
            cmds.polyNormal(cube, normalMode=0, userNormalMode=0, ch=1)
            
            # Step 5: Unlock normals
            cmds.polyNormalPerVertex(cube, ufn=True)
            
            # Step 6: Soften edges for smooth appearance
            cmds.polySoftEdge(cube, angle=180, ch=1)
            
            # Step 7: Apply smooth subdivision if requested
            if smooth_level > 0:
                cmds.polySmooth(
                    cube,
                    mth=0,              # Method: exponential
                    sdt=2,              # Subdivision type: catmull-clark
                    ovb=1,              # Keep border
                    ofb=3,              # Keep map borders
                    ofc=0,              # Keep hard edges
                    dv=smooth_level,    # Divisions
                    bnr=1,              # Boundary rule
                    c=1,                # Continuity
                    kb=1,               # Keep border
                    ksb=1,              # Keep selection border
                    suv=1,              # Smooth UVs
                    ch=1                # Construction history
                )
            
            # Step 8: Freeze transformations
            cmds.makeIdentity(cube, apply=True, t=1, r=1, s=1, n=0)
            
            # Step 9: Delete history for clean mesh
            cmds.delete(cube, ch=True)
            
            # Step 10: Apply Arnold shadow matte material (if enabled)
            if apply_shadow_matte:
                try:
                    # Check if Arnold is loaded
                    if not cmds.pluginInfo('mtoa', query=True, loaded=True):
                        try:
                            cmds.loadPlugin('mtoa')
                        except:
                            cmds.warning("Arnold plugin (mtoa) not available - skipping material assignment")
                            apply_shadow_matte = False
                    
                    if apply_shadow_matte:
                        # Create aiShadowMatte shader
                        shadow_matte = cmds.shadingNode('aiShadowMatte', asShader=True, name='backdrop_shadowMatte')
                        shading_group = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name='backdrop_shadowMatteSG')
                        cmds.connectAttr(f"{shadow_matte}.outColor", f"{shading_group}.surfaceShader", force=True)
                        
                        # Assign to backdrop
                        cmds.sets(cube, edit=True, forceElement=shading_group)
                        
                        show_viewport_message("Shadow matte material applied")
                except Exception as e:
                    cmds.warning(f"Could not apply shadow matte material: {str(e)}")
            
            # Step 11: Disable shadow casting (if enabled)
            if no_cast_shadows:
                try:
                    # Get shape node
                    shapes = cmds.listRelatives(cube, shapes=True, fullPath=True)
                    if shapes:
                        shape = shapes[0]
                        # Set castsShadows to 0
                        cmds.setAttr(f"{shape}.castsShadows", 0)
                except Exception as e:
                    cmds.warning(f"Could not disable shadow casting: {str(e)}")
            
            # Select the final backdrop
            cmds.select(cube, r=True)
            
            show_viewport_message(f"Arnold backdrop created successfully!")
            
        except Exception as e:
            cmds.warning(f"Error creating backdrop: {str(e)}")
            import traceback
            traceback.print_exc()
    
    def _show_help(self):
        """Show help dialog."""
        help_dialog = QtWidgets.QDialog()
        help_dialog.setWindowTitle("Help")
        help_dialog.setFixedSize(400, 360)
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
<b>Arnold Backdrop Generator</b><br><br>
<b>What this script does:</b><br>
Creates a professional studio backdrop/cyclorama for Arnold renders
with one click. Perfect for product photography, character renders,
and any scene requiring a clean, infinite background.<br><br>
<b>How it works:</b><br>
1. Creates a subdivided cube<br>
2. Deletes top and front faces (keeping floor and walls)<br>
3. Reverses normals to show interior<br>
4. Applies smoothing for curved floor-to-wall transition<br>
5. Positions floor on the grid (Y=0)<br>
6. Applies Arnold shadow matte material (optional)<br>
7. Disables shadow casting (optional)<br>
8. Cleans up history for optimized mesh<br><br>
<b>Parameters:</b><br>
• <b>Subdivisions:</b> Higher values = smoother curves (5-10 recommended)<br>
• <b>Size:</b> Overall backdrop dimensions<br>
• <b>Smooth Level:</b> 0=hard edges, 1-3=curved transition<br><br>
<b>Arnold Settings:</b><br>
• <b>Shadow Matte Material:</b> Creates aiShadowMatte shader that only 
receives shadows (invisible but catches shadows from other objects)<br>
• <b>Don't Cast Shadows:</b> Prevents backdrop from casting shadows 
on other objects in your scene<br><br>
<b>Tip:</b> Use smooth level 1-2 with shadow matte enabled for 
professional product photography results. The backdrop will catch 
shadows while remaining invisible in renders.<br><br>
<i>Created by ameneu and AI<br>
January 2025 - v.n01_002</i>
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


def show_ui():
    """
    Convenience function to show the Arnold backdrop generator UI.
    
    Returns:
        ArnoldBackdropGenerator: The UI instance
    """
    global arnold_backdrop_generator
    try:
        arnold_backdrop_generator.close()
    except:
        pass
    
    arnold_backdrop_generator = ArnoldBackdropGenerator()
    arnold_backdrop_generator.move(520, 226)  # Standard position
    arnold_backdrop_generator.show()
    return arnold_backdrop_generator


# Auto-executable line
if __name__ == "__main__":
    show_ui()

# ── Callable entry point ──────────────────────────────────────────────────
show = show_ui  # alias — call: import ab_arnoldBackdrop_v01; ab_arnoldBackdrop_v01.show()
