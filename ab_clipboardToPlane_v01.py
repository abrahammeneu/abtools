#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_clipboardToPlane_v01.py  (was ab_ClipboardToPlane)
"""
Clipboard Image to Plane
=========================

Creates a large polygon plane with clipboard image as texture in front view.

Simply run this script to:
1. Get image from clipboard (with robust error handling)
2. Create a large polygon plane (100 units wide) with correct aspect ratio
3. Apply the clipboard image as a texture
4. Set color space to sRGB
5. Position at Z=-20 with bottom edge on grid
6. Enable texture display in viewport (like pressing "6")

Usage:
    Copy an image to clipboard, then run:
    
    import clipboard_image_plane
    clipboard_image_plane.create()

Requirements:
    * Maya 2017+
    * PIL/Pillow (install: pip install pillow)

Examples:
    .. code-block:: python
        
        import clipboard_image_plane
        clipboard_image_plane.create()

Notes:
    Script created by ameneu and Claude Sonnet 4.5
    Date: 2025-11-21
    Version: n01_006
    
    IMPORTANT: v006 includes clipboard timeout protection to prevent Maya hangs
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
import os
import tempfile
import datetime


def show_message(message):
    """
    Show message in Maya viewport.
    
    Args:
        message (str): Message to display
    """
    try:
        cmds.inViewMessage(amg=message, pos='botCenter', fade=True, fst=3000, fontSize=16)
    except:
        print(f"Clipboard Image Plane: {message}")


def create():
    """
    Create a polygon plane with clipboard image as texture.
    
    This function:
    1. Gets image from system clipboard with robust error handling
    2. Saves it to a temporary file
    3. Creates a large polygon plane (100 units wide) with correct aspect ratio
    4. Creates and applies a material with the image
    5. Sets color space to sRGB
    6. Positions plane at Z=-20 with bottom edge on grid (Y=height/2)
    7. Enables texture display in viewport (like pressing "6")
    
    Returns:
        tuple: (plane_transform, material) or (None, None) if failed
    """
    try:
        # Import PIL first before any Maya operations
        print("Checking for PIL/Pillow...")
        try:
            from PIL import ImageGrab, Image
        except ImportError:
            show_message("ERROR: PIL/Pillow not installed. Install with: pip install pillow")
            print("\nERROR: PIL/Pillow is required for clipboard access.")
            print("Install it by running this command in Maya's Python:")
            print("  mayapy -m pip install pillow")
            print("\nSee Maya documentation for mayapy location on your OS.\n")
            return None, None
        
        print("Accessing clipboard...")
        
        # Get image from clipboard with timeout protection
        # Use a simpler approach to avoid hangs
        try:
            # Quick clipboard check - this should be fast
            import threading
            clipboard_result = [None]
            clipboard_error = [None]
            
            def grab_clipboard():
                try:
                    clipboard_result[0] = ImageGrab.grabclipboard()
                except Exception as e:
                    clipboard_error[0] = e
            
            # Run clipboard grab in thread with timeout
            thread = threading.Thread(target=grab_clipboard)
            thread.daemon = True
            thread.start()
            thread.join(timeout=5.0)  # 5 second timeout
            
            if thread.is_alive():
                show_message("ERROR: Clipboard access timed out")
                print("Clipboard access is taking too long (>5 seconds).")
                print("This might indicate a system clipboard issue.")
                print("Try:")
                print("  1. Clear your clipboard by copying some text")
                print("  2. Copy a simple screenshot")
                print("  3. Try again")
                return None, None
            
            if clipboard_error[0]:
                raise clipboard_error[0]
            
            img = clipboard_result[0]
            
        except Exception as e:
            show_message("ERROR: Failed to access clipboard")
            print(f"Error accessing clipboard: {str(e)}")
            print("The clipboard might contain incompatible data.")
            return None, None
        
        if img is None:
            show_message("No Image on Clipboard")
            print("No image found in clipboard. Copy an image first.")
            return None, None
        
        # Check if it's an image object
        if not isinstance(img, Image.Image):
            # Sometimes clipboard contains file paths instead of image data
            if isinstance(img, list):
                show_message("ERROR: Clipboard contains file paths, not image")
                print("Clipboard contains file paths. Right-click and 'Copy Image' instead of copying the file.")
            else:
                show_message("ERROR: Clipboard content is not an image")
                print(f"Clipboard contains non-image data: {type(img)}")
            return None, None
        
        # Get image dimensions with error handling
        try:
            width, height = img.size
            aspect_ratio = width / float(height)
        except Exception as e:
            show_message("ERROR: Invalid image data")
            print(f"Failed to read image dimensions: {str(e)}")
            return None, None
        
        print(f"Clipboard image size: {width}x{height}, aspect ratio: {aspect_ratio:.3f}")
        
        # Generate unique filename with timestamp
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        temp_filename = f"maya_clipboard_ref_{timestamp}.png"
        temp_dir = tempfile.gettempdir()
        temp_filepath = os.path.join(temp_dir, temp_filename)
        
        # Save image to temp file with error handling
        try:
            img.save(temp_filepath, 'PNG')
            print(f"Saved clipboard image to: {temp_filepath}")
        except Exception as e:
            show_message("ERROR: Failed to save clipboard image")
            print(f"Failed to save image to temp file: {str(e)}")
            print(f"Attempted path: {temp_filepath}")
            return None, None
        
        # Create polygon plane with proper aspect ratio
        # Plane is 100 units wide for excellent visibility
        plane_width = 100.0
        plane_height = plane_width / aspect_ratio
        
        plane = cmds.polyPlane(
            width=plane_width,
            height=plane_height,
            subdivisionsX=1,
            subdivisionsY=1,
            axis=[0, 0, 1],  # Face towards camera (front view)
            name="AB_clipImage_#"
        )
        
        plane_transform = plane[0]
        plane_shape = plane[1]
        
        print(f"Created plane: {plane_transform}")
        
        # Position plane in front view (Z-axis forward in Maya front view is -Z)
        # Place it at Z=-20, and adjust Y so bottom edge sits on grid
        cmds.setAttr(f"{plane_transform}.translateZ", -20)
        
        # Adjust Y translation so lower edge sits on grid (Y=0)
        # Since plane is centered, we need to move it up by half its height
        cmds.setAttr(f"{plane_transform}.translateY", plane_height / 2.0)
        
        # Create shader network
        
        # Create lambert shader
        shader = cmds.shadingNode('lambert', asShader=True, name=f"{plane_transform}_mat")
        
        # Create shading group
        shading_group = cmds.sets(
            renderable=True,
            noSurfaceShader=True,
            empty=True,
            name=f"{shader}SG"
        )
        
        # Connect shader to shading group
        cmds.connectAttr(f"{shader}.outColor", f"{shading_group}.surfaceShader", force=True)
        
        # Create file texture node
        file_node = cmds.shadingNode('file', asTexture=True, name=f"{plane_transform}_file")
        
        # Set the image path
        cmds.setAttr(f"{file_node}.fileTextureName", temp_filepath, type="string")
        
        # Set color space to sRGB
        if cmds.attributeQuery('colorSpace', node=file_node, exists=True):
            cmds.setAttr(f"{file_node}.colorSpace", "sRGB", type="string")
        
        # Disable color management override if it exists (use scene's color management)
        if cmds.attributeQuery('ignoreColorSpaceFileRules', node=file_node, exists=True):
            cmds.setAttr(f"{file_node}.ignoreColorSpaceFileRules", 1)
        
        # Create place2dTexture node for UV control
        place2d = cmds.shadingNode('place2dTexture', asUtility=True, name=f"{plane_transform}_place2d")
        
        # Connect place2dTexture to file node
        connections = [
            ('coverage', 'coverage'),
            ('translateFrame', 'translateFrame'),
            ('rotateFrame', 'rotateFrame'),
            ('mirrorU', 'mirrorU'),
            ('mirrorV', 'mirrorV'),
            ('stagger', 'stagger'),
            ('wrapU', 'wrapU'),
            ('wrapV', 'wrapV'),
            ('repeatUV', 'repeatUV'),
            ('offset', 'offset'),
            ('rotateUV', 'rotateUV'),
            ('noiseUV', 'noiseUV'),
            ('vertexUvOne', 'vertexUvOne'),
            ('vertexUvTwo', 'vertexUvTwo'),
            ('vertexUvThree', 'vertexUvThree'),
            ('vertexCameraOne', 'vertexCameraOne'),
            ('outUV', 'uv'),
            ('outUvFilterSize', 'uvFilterSize'),
        ]
        
        for src, dst in connections:
            try:
                cmds.connectAttr(f"{place2d}.{src}", f"{file_node}.{dst}", force=True)
            except:
                pass  # Some connections might not exist in all Maya versions
        
        # Connect file texture to shader color
        cmds.connectAttr(f"{file_node}.outColor", f"{shader}.color", force=True)
        
        # Assign shader to plane
        cmds.sets(plane_transform, edit=True, forceElement=shading_group)
        
        # Select the plane
        cmds.select(plane_transform, replace=True)
        
        # Enable texture display in viewport (equivalent to pressing "6")
        try:
            panel = cmds.getPanel(withFocus=True)
            if cmds.getPanel(typeOf=panel) == 'modelPanel':
                cmds.modelEditor(panel, edit=True, displayTextures=True, displayAppearance='smoothShaded')
        except:
            # If we can't get the focused panel, try all model panels
            try:
                panels = cmds.getPanel(type='modelPanel')
                if panels:
                    for panel in panels:
                        cmds.modelEditor(panel, edit=True, displayTextures=True, displayAppearance='smoothShaded')
            except:
                pass  # Silently fail if viewport update doesn't work
        
        # Success message - display for 10 seconds in yellow
        success_msg = f"Clipboard image size: {width}x{height}, aspect ratio: {aspect_ratio:.3f}\n"
        success_msg += f"Saved clipboard image to: {temp_filepath}\n"
        success_msg += f"Created plane: {plane_transform}"
        
        try:
            # Display in viewport for 10 seconds with yellow background
            cmds.inViewMessage(
                amg=success_msg, 
                pos='botCenter', 
                fade=True, 
                fst=10000,  # 10 seconds
                fontSize=14,
                backColor=0xFFFF00FF  # Yellow background (RRGGBBAA)
            )
        except:
            # Fallback: use warning which shows in yellow in script editor
            cmds.warning(success_msg)
            print(success_msg)
        
        print("\n" + "="*60)
        print("SUCCESS!")
        print(f"Plane: {plane_transform}")
        print(f"Material: {shader}")
        print(f"Texture: {temp_filepath}")
        print(f"Color Space: sRGB")
        print(f"Position: Y={plane_height/2.0:.3f} (bottom on grid), Z=-20")
        print("="*60 + "\n")
        
        return plane_transform, shader
        
    except Exception as e:
        error_msg = f"ERROR: {str(e)}"
        show_message(error_msg)
        print(f"\n{error_msg}\n")
        import traceback
        traceback.print_exc()
        return None, None


def create_in_front_view():
    """
    Create clipboard image plane (alias for create()).
    
    This is a convenience function for backward compatibility.
    Note: Does not switch camera view to avoid errors with custom camera rigs.
    
    Returns:
        tuple: (plane_transform, material) or (None, None) if failed
    """
    # Just create the plane - no camera switching to avoid errors
    return create()


# Auto-executable - runs when script is executed
if __name__ == "__main__":
    print("\n" + "="*60)
    print("CLIPBOARD IMAGE TO PLANE")
    print("="*60)
    print("Creating textured plane from clipboard image...")
    print()
    
    create_in_front_view()

# ── Callable entry point ──────────────────────────────────────────────────
show = show_message  # alias
