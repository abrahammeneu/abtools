#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_arnoldStudio_v02.py  (was ab_ArnoldStudio2)
"""
Arnold Studio Setup
===================

Complete Arnold studio setup tool with HDRI, backdrop, camera, and animation.

This comprehensive tool provides:
- HDRI browsing from Poly Haven (free CC0 library)
- Local HDRI file browser with combined interface
- Arnold backdrop/cyclorama generator
- Camera options (Match View, 35mm, Portrait)
- Turntable animation setup
- Complete scene organization with groups and layers

Features:
- One-click complete studio setup
- Organized scene structure with "ab_" prefix
- Customizable turntable animation (CW/CCW, frame range)
- Shadow matte backdrop for product photography
- Clean removal of all created elements
- Automatic viewport switching to created camera

Usage:
    Run the script in Maya's Script Editor or save as .py file and import.

Requirements:
    * Maya 2017+ (for PySide2 support)
    * Arnold renderer (MtoA)
    * Internet connection for Poly Haven downloads

Examples:
    .. code-block:: python
        
        import arnold_studio_setup_v02
        arnold_studio_setup_v02.show_ui()

Notes:
    Script created by ameneu and Claude Sonnet 4.5
    Date: 2025-11-30
    Version: n02_005
    
    HDRIs from Poly Haven (polyhaven.com) under CC0 license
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
import json
import ssl
import urllib.request
import urllib.error
import shutil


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


class PolyHavenAPI:
    """Wrapper for Poly Haven API interactions."""
    
    BASE_URL = "https://api.polyhaven.com"
    USER_AGENT = "ArnoldStudioSetup/2.0"
    
    @staticmethod
    def _make_request(endpoint):
        """Make HTTP request to Poly Haven API with SSL bypass for Linux."""
        url = f"{PolyHavenAPI.BASE_URL}/{endpoint}"
        req = urllib.request.Request(url)
        req.add_header('User-Agent', PolyHavenAPI.USER_AGENT)
        
        try:
            # Create unverified SSL context (needed for Linux/Maya SSL issues)
            ssl_context = ssl._create_unverified_context()
            
            with urllib.request.urlopen(req, timeout=10, context=ssl_context) as response:
                return json.loads(response.read().decode())
        except Exception as e:
            print(f"API Error: {e}")
            return None
    
    @staticmethod
    def get_hdri_list(category=None):
        """Get list of available HDRIs."""
        endpoint = "assets?t=hdris"
        if category and category != "all":
            endpoint += f"&c={category}"
        return PolyHavenAPI._make_request(endpoint)
    
    @staticmethod
    def get_hdri_files(hdri_id):
        """Get download URLs for a specific HDRI."""
        return PolyHavenAPI._make_request(f"files/{hdri_id}")
    
    @staticmethod
    def download_hdri(url, filepath, progress_callback=None):
        """Download HDRI file with SSL bypass for Linux."""
        try:
            req = urllib.request.Request(url)
            req.add_header('User-Agent', PolyHavenAPI.USER_AGENT)
            
            # Create unverified SSL context (needed for Linux/Maya SSL issues)
            ssl_context = ssl._create_unverified_context()
            
            with urllib.request.urlopen(req, timeout=30, context=ssl_context) as response:
                total_size = int(response.headers.get('Content-Length', 0))
                downloaded = 0
                chunk_size = 8192
                
                with open(filepath, 'wb') as f:
                    while True:
                        chunk = response.read(chunk_size)
                        if not chunk:
                            break
                        f.write(chunk)
                        downloaded += len(chunk)
                        
                        if progress_callback and total_size > 0:
                            progress = int((downloaded / total_size) * 100)
                            progress_callback(progress)
            
            return True
        except Exception as e:
            print(f"Download error: {e}")
            return False


class StudioSetup:
    """Handles complete Arnold studio setup creation."""
    
    PREFIX = "ab_"
    
    @staticmethod
    def create_camera_from_view():
        """
        Create camera from current viewport.
        
        Returns:
            tuple: (camera_transform, camera_shape) or None
        """
        try:
            # Get active panel
            panel = cmds.getPanel(withFocus=True)
            
            # Check if it's a model panel
            if cmds.getPanel(typeOf=panel) != 'modelPanel':
                # Try to get the active model panel
                panel = cmds.getPanel(withLabel='Persp View')
                if not panel:
                    panels = cmds.getPanel(type='modelPanel')
                    if panels:
                        panel = panels[0]
                    else:
                        show_viewport_message("No viewport found!", 3000)
                        return None
            
            # Get camera from panel
            current_cam = cmds.modelPanel(panel, query=True, camera=True)
            
            # Create new camera
            new_cam, new_cam_shape = cmds.camera(name=f"{StudioSetup.PREFIX}RENDER_cam")
            
            # Match transformation
            parent = cmds.listRelatives(current_cam, parent=True)
            if parent:
                current_cam = parent[0]
            
            # Match translate, rotate, scale
            for attr in ['translateX', 'translateY', 'translateZ', 
                        'rotateX', 'rotateY', 'rotateZ',
                        'scaleX', 'scaleY', 'scaleZ']:
                value = cmds.getAttr(f"{current_cam}.{attr}")
                cmds.setAttr(f"{new_cam}.{attr}", value)
            
            # Match camera attributes
            for attr in ['focalLength', 'horizontalFilmAperture', 'verticalFilmAperture',
                        'lensSqueezeRatio', 'fStop', 'focusDistance', 'shutterAngle',
                        'nearClipPlane', 'farClipPlane']:
                try:
                    value = cmds.getAttr(f"{current_cam}.{attr}")
                    cmds.setAttr(f"{new_cam_shape}.{attr}", value)
                except:
                    pass
            
            show_viewport_message(f"Camera created: {new_cam}")
            return new_cam, new_cam_shape
            
        except Exception as e:
            print(f"Camera creation error: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    @staticmethod
    def create_camera_35mm():
        """
        Create camera with standard 35mm movie settings.
        
        Returns:
            tuple: (camera_transform, camera_shape) or None
        """
        try:
            # Create camera
            cam, cam_shape = cmds.camera(name=f"{StudioSetup.PREFIX}RENDER_cam")
            
            # Set 35mm movie attributes
            cmds.setAttr(f"{cam_shape}.focalLength", 35)  # 35mm focal length
            cmds.setAttr(f"{cam_shape}.horizontalFilmAperture", 1.417)  # 36mm / 25.4
            cmds.setAttr(f"{cam_shape}.verticalFilmAperture", 0.945)    # 24mm / 25.4
            
            # Position at typical studio angle
            cmds.setAttr(f"{cam}.translateX", 15)
            cmds.setAttr(f"{cam}.translateY", 10)
            cmds.setAttr(f"{cam}.translateZ", 15)
            cmds.setAttr(f"{cam}.rotateX", -20)
            cmds.setAttr(f"{cam}.rotateY", 45)
            
            show_viewport_message(f"35mm camera created: {cam}")
            return cam, cam_shape
            
        except Exception as e:
            print(f"Camera creation error: {e}")
            return None
    
    @staticmethod
    def create_camera_portrait():
        """
        Create camera with portrait photography settings.
        
        Returns:
            tuple: (camera_transform, camera_shape) or None
        """
        try:
            # Create camera
            cam, cam_shape = cmds.camera(name=f"{StudioSetup.PREFIX}RENDER_cam")
            
            # Set portrait attributes (85mm on full frame)
            cmds.setAttr(f"{cam_shape}.focalLength", 85)  # Classic portrait focal length
            cmds.setAttr(f"{cam_shape}.horizontalFilmAperture", 1.417)  # 36mm / 25.4
            cmds.setAttr(f"{cam_shape}.verticalFilmAperture", 0.945)    # 24mm / 25.4
            
            # Position farther away for portrait (longer lens needs distance)
            cmds.setAttr(f"{cam}.translateX", 20)
            cmds.setAttr(f"{cam}.translateY", 8)
            cmds.setAttr(f"{cam}.translateZ", 20)
            cmds.setAttr(f"{cam}.rotateX", -10)
            cmds.setAttr(f"{cam}.rotateY", 45)
            
            show_viewport_message(f"Portrait camera created: {cam}")
            return cam, cam_shape
            
        except Exception as e:
            print(f"Camera creation error: {e}")
            return None
    
    @staticmethod
    def switch_to_camera(camera_transform):
        """
        Switch active viewport to the created camera.
        
        Args:
            camera_transform (str): Camera transform node name
        """
        try:
            # Get active panel
            panel = cmds.getPanel(withFocus=True)
            
            # Check if it's a model panel
            if cmds.getPanel(typeOf=panel) != 'modelPanel':
                panels = cmds.getPanel(type='modelPanel')
                if panels:
                    panel = panels[0]
                else:
                    return
            
            # Look through camera
            cmds.lookThru(panel, camera_transform)
            show_viewport_message(f"Viewport switched to {camera_transform}")
            
        except Exception as e:
            print(f"Camera switch error: {e}")
    
    @staticmethod
    def create_skydome(hdri_path, show_background=False):
        """
        Create Arnold aiSkyDomeLight with HDRI.
        
        Returns:
            tuple: (transform, shape, file_node) or None
        """
        try:
            # Check Arnold
            if not cmds.pluginInfo('mtoa', query=True, loaded=True):
                try:
                    cmds.loadPlugin('mtoa')
                except:
                    show_viewport_message("Arnold plugin not found!", 4000)
                    return None
            
            # Create SkyDome using Arnold's method
            import mtoa.utils as mutils
            skydome_light = mutils.createLocator('aiSkyDomeLight', asLight=True)
            
            # Get the transform node (might be shape or transform depending on Arnold version)
            if cmds.nodeType(skydome_light) == 'transform':
                skydome = skydome_light
            else:
                # It's a shape, get parent transform
                parents = cmds.listRelatives(skydome_light, parent=True, fullPath=False)
                if parents:
                    skydome = parents[0]
                else:
                    skydome = skydome_light
            
            # Rename transform
            skydome = cmds.rename(skydome, f"{StudioSetup.PREFIX}skydome")
            
            # Get shape node
            shapes = cmds.listRelatives(skydome, shapes=True, fullPath=False)
            if not shapes:
                print("ERROR: No shape found for skydome!")
                return None
            skydome_shape = shapes[0]
            
            print(f"=== Skydome Creation ===")
            print(f"Transform: {skydome}")
            print(f"Shape: {skydome_shape}")
            
            # Create file node for HDRI
            file_node = cmds.shadingNode('file', asTexture=True, 
                                        name=f"{StudioSetup.PREFIX}hdri_file")
            
            # CRITICAL: Set file path with forward slashes
            hdri_path_normalized = hdri_path.replace('\\', '/')
            print(f"HDRI path (normalized): {hdri_path_normalized}")
            
            # Set the file path
            cmds.setAttr(f"{file_node}.fileTextureName", hdri_path_normalized, type="string")
            
            # Verify path was set
            set_path = cmds.getAttr(f"{file_node}.fileTextureName")
            print(f"Path set in file node: {set_path}")
            
            # Set color space to Raw (critical for HDRIs)
            try:
                cmds.setAttr(f"{file_node}.colorSpace", "Raw", type="string")
                cmds.setAttr(f"{file_node}.ignoreColorSpaceFileRules", 1)
                print("Color space set to Raw")
            except:
                print("Warning: Could not set color space (older Maya version?)")
            
            # Break any existing connections to skydome.color
            existing_connections = cmds.listConnections(f"{skydome_shape}.color", 
                                                       source=True, 
                                                       destination=False, 
                                                       plugs=True)
            if existing_connections:
                for conn in existing_connections:
                    try:
                        cmds.disconnectAttr(conn, f"{skydome_shape}.color")
                        print(f"Disconnected: {conn}")
                    except:
                        pass
            
            # Connect file.outColor to skydome.color
            cmds.connectAttr(f"{file_node}.outColor", 
                           f"{skydome_shape}.color", 
                           force=True)
            
            # Verify connection
            connections = cmds.listConnections(f"{skydome_shape}.color", 
                                             source=True, 
                                             destination=False)
            print(f"Color input connected to: {connections}")
            
            # Set background visibility (0 = hidden in camera/render)
            cmds.setAttr(f"{skydome_shape}.camera", 1 if show_background else 0)
            print(f"Background visible in camera: {show_background}")
            
            print(f"=== Skydome Complete ===\n")
            
            return skydome, skydome_shape, file_node
            
        except Exception as e:
            print(f"SkyDome error: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    @staticmethod
    def create_backdrop(size=50.0, subdivisions=5, smooth_level=1,
                       shadow_matte=True, no_cast_shadows=True):
        """
        Create Arnold backdrop/cyclorama (floor + back wall only).
        Width is 2x size for wider coverage.
        
        Returns:
            str: Backdrop mesh name or None
        """
        try:
            # Create cube - width is 2x for wider backdrop
            width = size * 2
            cube = cmds.polyCube(
                w=width, h=size, d=size,
                sx=subdivisions * 2, sy=subdivisions, sz=subdivisions,
                ax=[0, 1, 0], cuv=4, ch=1,
                name=f"{StudioSetup.PREFIX}backdrop"
            )[0]
            
            # Position floor on grid
            cmds.setAttr(f"{cube}.translateY", size/2)
            
            # Delete top, front, left and right faces (keep only floor and back wall)
            all_faces = cmds.ls(f"{cube}.f[*]", flatten=True)
            faces_to_delete = []
            
            for face in all_faces:
                face_info = cmds.polyInfo(face, fn=True)[0]
                parts = face_info.split()
                nx, ny, nz = float(parts[-3]), float(parts[-2]), float(parts[-1])
                
                # Delete if normal points: up (Y+), forward (Z+), left (X-), or right (X+)
                if ny > 0.5 or nz > 0.5 or abs(nx) > 0.5:
                    faces_to_delete.append(face)
            
            if faces_to_delete:
                cmds.delete(faces_to_delete)
            
            # Reverse normals
            cmds.polyNormal(cube, normalMode=0, userNormalMode=0, ch=1)
            cmds.polyNormalPerVertex(cube, ufn=True)
            cmds.polySoftEdge(cube, angle=180, ch=1)
            
            # Smooth
            if smooth_level > 0:
                cmds.polySmooth(cube, mth=0, sdt=2, ovb=1, ofb=3, ofc=0,
                              dv=smooth_level, bnr=1, c=1, kb=1, ksb=1, 
                              suv=1, ch=1)
            
            # Freeze and clean
            cmds.makeIdentity(cube, apply=True, t=1, r=1, s=1, n=0)
            cmds.delete(cube, ch=True)
            
            # Set pivot to world center (0, 0, 0)
            cmds.xform(cube, pivots=[0, 0, 0], worldSpace=True)
            print(f"Backdrop pivot set to world center")
            
            # Shadow matte material
            if shadow_matte:
                try:
                    shadow_mat = cmds.shadingNode('aiShadowMatte', asShader=True,
                                                  name=f'{StudioSetup.PREFIX}shadowMatte')
                    sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True,
                                  name=f'{StudioSetup.PREFIX}shadowMatteSG')
                    cmds.connectAttr(f"{shadow_mat}.outColor", 
                                   f"{sg}.surfaceShader", force=True)
                    cmds.sets(cube, edit=True, forceElement=sg)
                except Exception as e:
                    print(f"Shadow matte error: {e}")
            
            # Disable shadow casting if requested
            if no_cast_shadows:
                shapes = cmds.listRelatives(cube, shapes=True, fullPath=True)
                if shapes:
                    # no_cast_shadows=True means DON'T cast shadows (value=0)
                    # no_cast_shadows=False means DO cast shadows (value=1)
                    cmds.setAttr(f"{shapes[0]}.castsShadows", 0)
                    print(f"Backdrop shadow casting: DISABLED")
            else:
                print(f"Backdrop shadow casting: ENABLED")
            
            return cube
            
        except Exception as e:
            print(f"Backdrop error: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    @staticmethod
    def create_turntable_animation(group_name, end_frame=120, direction="CCW"):
        """
        Create turntable animation on group.
        
        Args:
            group_name (str): Group to animate
            end_frame (int): End frame
            direction (str): "CW" or "CCW"
        """
        try:
            rotation_value = -360 if direction == "CW" else 360
            
            # Set initial rotation
            cmds.currentTime(1)
            cmds.setAttr(f"{group_name}.rotateY", 0)
            cmds.setKeyframe(group_name, attribute='rotateY', time=1)
            
            # Set end rotation
            cmds.currentTime(end_frame)
            cmds.setAttr(f"{group_name}.rotateY", rotation_value)
            cmds.setKeyframe(group_name, attribute='rotateY', time=end_frame)
            
            # Set linear interpolation
            cmds.keyTangent(group_name, attribute='rotateY', 
                          inTangentType='linear', outTangentType='linear')
            
            # Set infinity
            cmds.setInfinity(group_name, attribute='rotateY',
                           preInfinite='cycle', postInfinite='cycle')
            
            # Set playback range
            cmds.playbackOptions(minTime=1, maxTime=end_frame)
            
            show_viewport_message(f"Animation created: {end_frame} frames, {direction}")
            
        except Exception as e:
            print(f"Animation error: {e}")
    
    @staticmethod
    def setup_complete_studio(hdri_path, show_bg=False, backdrop_size=10.0,
                             backdrop_subdiv=5, backdrop_smooth=1,
                             shadow_matte=True, no_shadows=True,
                             anim_frames=120, anim_direction="CCW",
                             camera_mode="match"):
        """
        Create complete studio setup.
        
        Args:
            camera_mode (str): "match", "35mm", or "portrait"
        
        Returns:
            dict: Created elements
        """
        try:
            elements = {}
            
            # Create camera based on mode
            if camera_mode == "35mm":
                cam_result = StudioSetup.create_camera_35mm()
            elif camera_mode == "portrait":
                cam_result = StudioSetup.create_camera_portrait()
            else:  # match
                cam_result = StudioSetup.create_camera_from_view()
            
            if cam_result:
                elements['camera'] = cam_result[0]
                print(f"Camera created: {cam_result[0]}")
            
            # Create skydome
            dome_result = StudioSetup.create_skydome(hdri_path, show_bg)
            if dome_result:
                elements['skydome'] = dome_result[0]
                elements['file_node'] = dome_result[2]
                print(f"Skydome created: {dome_result[0]}")
            
            # Create backdrop
            backdrop = StudioSetup.create_backdrop(
                size=backdrop_size,
                subdivisions=backdrop_subdiv,
                smooth_level=backdrop_smooth,
                shadow_matte=shadow_matte,
                no_cast_shadows=no_shadows
            )
            if backdrop:
                elements['backdrop'] = backdrop
                print(f"Backdrop created: {backdrop}")
            
            # Create group - include camera, skydome, and backdrop
            group_members = []
            
            print("\n=== Creating Group ===")
            
            if 'camera' in elements and cmds.objExists(elements['camera']):
                group_members.append(elements['camera'])
                print(f"✓ Camera added: {elements['camera']}")
            else:
                print("✗ Camera not found")
            
            if 'skydome' in elements and cmds.objExists(elements['skydome']):
                group_members.append(elements['skydome'])
                print(f"✓ Skydome added: {elements['skydome']}")
            else:
                print("✗ Skydome not found")
            
            if 'backdrop' in elements and cmds.objExists(elements['backdrop']):
                group_members.append(elements['backdrop'])
                print(f"✓ Backdrop added: {elements['backdrop']}")
            else:
                print("✗ Backdrop not found")
            
            print(f"Total group members: {len(group_members)}")
            print(f"Members list: {group_members}")
            
            if group_members:
                # Create the group
                group = cmds.group(group_members, name=f"{StudioSetup.PREFIX}lighting_set")
                elements['group'] = group
                print(f"✓ Group created: {group}")
                
                # Verify group contents
                group_children = cmds.listRelatives(group, children=True) or []
                print(f"Group children: {group_children}")
                
                # CRITICAL: Set group pivot to world center BEFORE animation
                cmds.xform(group, pivots=[0, 0, 0], worldSpace=True)
                print(f"✓ Group pivot set to world center (0, 0, 0)")
                
                # Create animation
                StudioSetup.create_turntable_animation(group, anim_frames, anim_direction)
            else:
                print("ERROR: No group members found!")
            
            print("=== Group Creation Complete ===\n")
            
            # Create layer
            if cmds.objExists(f"{StudioSetup.PREFIX}lighting__SET"):
                cmds.delete(f"{StudioSetup.PREFIX}lighting__SET")
            
            layer = cmds.createDisplayLayer(
                name=f"{StudioSetup.PREFIX}lighting__SET",
                number=1,
                empty=True
            )
            
            if 'group' in elements:
                cmds.editDisplayLayerMembers(layer, elements['group'], noRecurse=True)
            
            elements['layer'] = layer
            
            # Switch viewport to camera AFTER everything is created
            if 'camera' in elements:
                StudioSetup.switch_to_camera(elements['camera'])
            
            show_viewport_message("Studio setup complete!")
            return elements
            
        except Exception as e:
            print(f"Setup error: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    @staticmethod
    def remove_all_setup():
        """Remove all created studio setup elements."""
        try:
            deleted = []
            
            # Delete layer
            if cmds.objExists(f"{StudioSetup.PREFIX}lighting__SET"):
                cmds.delete(f"{StudioSetup.PREFIX}lighting__SET")
                deleted.append("layer")
            
            # Delete group (will delete children)
            if cmds.objExists(f"{StudioSetup.PREFIX}lighting_set"):
                cmds.delete(f"{StudioSetup.PREFIX}lighting_set")
                deleted.append("lighting_set group")
            
            # Delete any remaining ab_ objects
            all_objects = cmds.ls(f"{StudioSetup.PREFIX}*")
            if all_objects:
                cmds.delete(all_objects)
                deleted.extend(all_objects)
            
            if deleted:
                show_viewport_message(f"Removed: {len(deleted)} items")
            else:
                show_viewport_message("Nothing to remove")
            
        except Exception as e:
            print(f"Removal error: {e}")


class HDRIThumbnailWidget(_AbClickAway, QtWidgets.QWidget):
    """Widget for displaying HDRI thumbnail."""
    
    clicked = QtCore.Signal(str)
    
    def __init__(self, hdri_id, hdri_name, thumbnail_url, parent=None):
        super(HDRIThumbnailWidget, self).__init__(parent)
        
        self.hdri_id = hdri_id
        self.hdri_name = hdri_name
        self.thumbnail_url = thumbnail_url
        self.selected = False
        
        self.setFixedSize(120, 140)
        self.setCursor(QtCore.Qt.PointingHandCursor)
        
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)
        
        # Thumbnail
        self.thumbnail_label = QtWidgets.QLabel()
        self.thumbnail_label.setFixedSize(112, 112)
        self.thumbnail_label.setAlignment(QtCore.Qt.AlignCenter)
        self.thumbnail_label.setStyleSheet("""
            QLabel {
                background-color: #2A2A2A;
                border: 2px solid #3A3A3A;
                border-radius: 4px;
            }
        """)
        
        # Name
        name_label = QtWidgets.QLabel(hdri_name)
        name_label.setWordWrap(True)
        name_label.setAlignment(QtCore.Qt.AlignCenter)
        name_label.setStyleSheet("font-size: 10px; color: #CCCCCC;")
        name_label.setMaximumHeight(24)
        
        layout.addWidget(self.thumbnail_label)
        layout.addWidget(name_label)
        
        self.thumbnail_label.setText("Loading...")
        self.load_thumbnail()
    
    def load_thumbnail(self):
        """Load thumbnail image with SSL bypass for Linux."""
        try:
            req = urllib.request.Request(self.thumbnail_url)
            req.add_header('User-Agent', PolyHavenAPI.USER_AGENT)
            
            # Create unverified SSL context (needed for Linux/Maya SSL issues)
            ssl_context = ssl._create_unverified_context()
            
            with urllib.request.urlopen(req, timeout=5, context=ssl_context) as response:
                image_data = response.read()
            
            pixmap = QtGui.QPixmap()
            pixmap.loadFromData(image_data)
            
            if not pixmap.isNull():
                scaled = pixmap.scaled(108, 108, QtCore.Qt.KeepAspectRatio,
                                      QtCore.Qt.SmoothTransformation)
                self.thumbnail_label.setPixmap(scaled)
            else:
                self.thumbnail_label.setText("No Image")
        except Exception as e:
            self.thumbnail_label.setText("Error")
            print(f"Thumbnail load error: {e}")
    
    def mousePressEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton:
            self.clicked.emit(self.hdri_id)
    
    def set_selected(self, selected):
        self.selected = selected
        if selected:
            self.thumbnail_label.setStyleSheet("""
                QLabel {
                    background-color: #2A2A2A;
                    border: 2px solid #5A9FD4;
                    border-radius: 4px;
                }
            """)
        else:
            self.thumbnail_label.setStyleSheet("""
                QLabel {
                    background-color: #2A2A2A;
                    border: 2px solid #3A3A3A;
                    border-radius: 4px;
                }
            """)


class ArnoldStudioSetupTool(QtWidgets.QWidget):
    """Main Arnold Studio Setup tool UI."""
    
    # Arnold render stats attributes (attribute_name, display_label)
    ARNOLD_STATS = [
        ('aiOpaque', 'Opaque'),
        ('aiMatte', 'Matte'),
        ('primaryVisibility', 'Primary Visibility'),
        ('castsShadows', 'Casts Shadows'),
        ('aiVisibleInDiffuseReflection', 'Diffuse Reflection'),
        ('aiVisibleInSpecularReflection', 'Specular Reflection'),
        ('aiVisibleInDiffuseTransmission', 'Diffuse Transmission'),
        ('aiVisibleInSpecularTransmission', 'Specular Transmission'),
        ('aiVisibleInVolume', 'Volume'),
        ('aiSelfShadows', 'Self Shadows')
    ]
    
    # Subdivision types mapping
    SUBDIV_TYPES = {
        'none': 0,
        'catclark': 1,
        'linear': 2
    }
    SUBDIV_TYPE_NAMES = ['none', 'catclark', 'linear']
    
    def __init__(self, parent=None):
        super(ArnoldStudioSetupTool, self).__init__(parent or maya_main_window())
        
        self.window_title = "Arnold Studio Setup"
        self.setWindowTitle(self.window_title)
        self.setWindowFlags(QtCore.Qt.FramelessWindowHint | QtCore.Qt.Window)
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        
        self._drag_pos = None
        self.setFixedSize(600, 680)
        
        # Colors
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
        
        self.base_font_size = 13
        
        # Data
        self.hdri_data = {}
        self.selected_hdri_online = None
        self.selected_hdri_path = None
        self.thumbnail_widgets = []
        
        # Render stats controls
        self.stat_checkboxes = {}
        self.subdiv_type_combo = None
        self.subdiv_iterations_spin = None
        self.selection_callback = None
        
        self.build_ui()
        self._setup_selection_callback()
    
    def build_ui(self):
        """Create UI."""
        self._update_styles()
        
        main_layout = QtWidgets.QVBoxLayout(self)
        main_layout.setContentsMargins(6, 6, 6, 6)
        main_layout.setSpacing(6)
        
        self._create_header(main_layout)
        
        # Tab widget for different HDRI sources
        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setStyleSheet(f"""
            QTabWidget::pane {{
                border: 1px solid {self.colors['bg_secondary']};
                background: {self.colors['bg_secondary']};
                border-radius: 4px;
            }}
            QTabBar::tab {{
                background: {self.colors['bg_primary']};
                color: {self.colors['text']};
                padding: 6px 12px;
                border: 1px solid {self.colors['bg_secondary']};
            }}
            QTabBar::tab:selected {{
                background: {self.colors['bg_secondary']};
                border-bottom-color: {self.colors['bg_secondary']};
            }}
        """)
        
        # Create tabs
        self._create_online_tab()
        self._create_local_combined_tab()
        self._create_render_stats_tab()  # NEW: Arnold render stats
        
        main_layout.addWidget(self.tabs)
        
        # Camera mode selection
        self._create_camera_section(main_layout)
        
        # Settings section
        self._create_settings_section(main_layout)
        
        # Action buttons
        self._create_action_buttons(main_layout)
    
    def _update_styles(self):
        """Update stylesheet."""
        self.setStyleSheet(f"""
            QWidget {{
                background-color: {self.colors['bg_primary']};
                border-radius: 8px;
                color: {self.colors['text']};
                font-family: 'Segoe UI', Arial, sans-serif;
                font-size: {self.base_font_size}px;
            }}
            QPushButton {{
                background-color: {self.colors['bg_secondary']};
                color: {self.colors['text']};
                border-radius: 4px;
                padding: 6px 10px;
                font-weight: bold;
                border: 1px solid {self.colors['bg_secondary']};
            }}
            QPushButton:hover {{
                border: 1px solid {self.colors['accent']};
            }}
            QComboBox {{
                background-color: {self.colors['bg_secondary']};
                border: 1px solid {self.colors['bg_secondary']};
                border-radius: 3px;
                padding: 4px 6px;
            }}
            QSpinBox, QDoubleSpinBox {{
                background-color: {self.colors['bg_secondary']};
                border: 1px solid {self.colors['bg_secondary']};
                border-radius: 3px;
                padding: 3px 4px;
            }}
            QCheckBox {{
                spacing: 6px;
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
            QCheckBox::indicator:indeterminate {{
                background-color: {self.colors['warning']};
                border: 2px solid {self.colors['warning']};
            }}
            QRadioButton {{
                spacing: 6px;
            }}
            QRadioButton::indicator {{
                width: 16px;
                height: 16px;
                border-radius: 8px;
                border: 2px solid {self.colors['accent']};
                background-color: {self.colors['bg_primary']};
            }}
            QRadioButton::indicator:checked {{
                background-color: {self.colors['accent']};
                border: 2px solid {self.colors['accent']};
            }}
            QListWidget {{
                background-color: {self.colors['bg_primary']};
                border: 1px solid {self.colors['bg_secondary']};
                border-radius: 4px;
            }}
            QListWidget::item {{
                padding: 4px;
            }}
            QListWidget::item:selected {{
                background-color: {self.colors['accent']};
            }}
            QProgressBar {{
                border: 1px solid {self.colors['bg_secondary']};
                border-radius: 3px;
                text-align: center;
            }}
            QProgressBar::chunk {{
                background-color: {self.colors['accent']};
            }}
        """)
    
    def _create_header(self, parent_layout):
        """Create header."""
        header_layout = QtWidgets.QHBoxLayout()
        
        title = QtWidgets.QLabel(self.window_title)
        title.setStyleSheet(f"font-size: {self.base_font_size + 2}px; font-weight: bold;")
        
        help_btn = QtWidgets.QPushButton("?")
        help_btn.setFixedSize(24, 24)
        help_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['accent']};
                color: white;
                border-radius: 12px;
                padding: 0px;
            }}
        """)
        help_btn.clicked.connect(self._show_help)
        
        close_btn = QtWidgets.QPushButton("×")
        close_btn.setFixedSize(24, 24)
        close_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['danger']};
                color: white;
                border-radius: 12px;
                padding: 0px;
                font-size: {self.base_font_size + 2}px;
            }}
        """)
        close_btn.clicked.connect(self.close)
        
        header_layout.addWidget(title)
        header_layout.addStretch()
        header_layout.addWidget(help_btn)
        header_layout.addWidget(close_btn)
        
        parent_layout.addLayout(header_layout)
    
    def _create_online_tab(self):
        """Create Poly Haven online browser tab."""
        tab = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(tab)
        layout.setContentsMargins(6, 6, 6, 6)
        
        # Controls
        controls = QtWidgets.QHBoxLayout()
        
        self.category_combo = QtWidgets.QComboBox()
        self.category_combo.addItems([
            "all", "outdoor", "indoor", "studio", "skies",
            "sunrise/sunset", "night", "nature", "urban"
        ])
        
        load_btn = QtWidgets.QPushButton("Load HDRIs")
        load_btn.clicked.connect(self._load_online_hdris)
        
        self.resolution_combo = QtWidgets.QComboBox()
        self.resolution_combo.addItems(["2k", "4k", "8k", "16k"])
        self.resolution_combo.setCurrentText("4k")
        
        controls.addWidget(QtWidgets.QLabel("Category:"))
        controls.addWidget(self.category_combo)
        controls.addWidget(load_btn)
        controls.addWidget(QtWidgets.QLabel("Resolution:"))
        controls.addWidget(self.resolution_combo)
        
        self.online_status = QtWidgets.QLabel("Click 'Load HDRIs' to browse Poly Haven")
        self.online_status.setStyleSheet(f"color: {self.colors['text_muted']}; font-size: 11px;")
        
        # Scroll area
        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFixedHeight(280)
        
        self.thumbnails_container = QtWidgets.QWidget()
        self.thumbnails_layout = QtWidgets.QGridLayout(self.thumbnails_container)
        self.thumbnails_layout.setSpacing(8)
        self.thumbnails_layout.setAlignment(QtCore.Qt.AlignTop | QtCore.Qt.AlignLeft)
        
        scroll.setWidget(self.thumbnails_container)
        
        layout.addLayout(controls)
        layout.addWidget(self.online_status)
        layout.addWidget(scroll)
        
        self.tabs.addTab(tab, "Poly Haven (Free)")
    
    def _create_local_combined_tab(self):
        """Create combined local/browse tab with list."""
        tab = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(tab)
        layout.setContentsMargins(6, 6, 6, 6)
        
        info = QtWidgets.QLabel(
            "Browse HDRIs from project folder, computer, or any custom folder.\n"
            "Supported formats: .hdr, .exr, .hdri"
        )
        info.setWordWrap(True)
        info.setStyleSheet(f"color: {self.colors['text_muted']}; font-size: 11px;")
        
        # Browse buttons row
        buttons = QtWidgets.QHBoxLayout()
        
        scan_project_btn = QtWidgets.QPushButton("Scan Project")
        scan_project_btn.clicked.connect(self._scan_project)
        scan_project_btn.setToolTip("Scan project/sourceimages/hdris")
        
        browse_file_btn = QtWidgets.QPushButton("Browse File")
        browse_file_btn.clicked.connect(self._browse_file)
        browse_file_btn.setToolTip("Select any HDRI file")
        
        browse_folder_btn = QtWidgets.QPushButton("Browse Folder")
        browse_folder_btn.clicked.connect(self._browse_folder)
        browse_folder_btn.setToolTip("Scan any folder for HDRIs")
        
        buttons.addWidget(scan_project_btn)
        buttons.addWidget(browse_file_btn)
        buttons.addWidget(browse_folder_btn)
        
        # File list
        self.file_list = QtWidgets.QListWidget()
        self.file_list.setFixedHeight(280)
        self.file_list.itemClicked.connect(self._on_file_selected)
        
        self.local_status = QtWidgets.QLabel("Use buttons above to browse for HDRIs")
        self.local_status.setStyleSheet(f"color: {self.colors['text_muted']}; font-size: 11px;")
        
        layout.addWidget(info)
        layout.addLayout(buttons)
        layout.addWidget(self.local_status)
        layout.addWidget(self.file_list)
        
        self.tabs.addTab(tab, "Local & Custom Files")
    
    def _create_render_stats_tab(self):
        """Create the Arnold Render Stats tab."""
        tab = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(tab)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)
        
        # Info label
        info_label = QtWidgets.QLabel(
            "Batch-edit Arnold render stats and subdivision for selected objects"
        )
        info_label.setWordWrap(True)
        info_label.setStyleSheet(f"""
            font-size: {self.base_font_size - 1}px;
            color: {self.colors['text_muted']};
            padding: 4px;
        """)
        layout.addWidget(info_label)
        
        # Create scrollable content for render stats
        scroll_area = QtWidgets.QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        scroll_area.setStyleSheet(f"""
            QScrollArea {{
                border: none;
                background-color: transparent;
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
                background-color: #555555;
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0px;
            }}
        """)
        
        # Content widget inside scroll area
        content_widget = QtWidgets.QWidget()
        content_layout = QtWidgets.QVBoxLayout(content_widget)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(6)
        
        # Render stats section
        self._create_render_stats_section(content_layout)
        
        # Separator
        separator = QtWidgets.QFrame()
        separator.setFrameShape(QtWidgets.QFrame.HLine)
        separator.setStyleSheet(f"background-color: {self.colors['bg_secondary']}; margin: 4px 0px;")
        separator.setFixedHeight(2)
        content_layout.addWidget(separator)
        
        # Subdivision section
        self._create_subdivision_section(content_layout)
        
        # Add stretch
        content_layout.addStretch()
        
        scroll_area.setWidget(content_widget)
        layout.addWidget(scroll_area)
        
        # Bottom buttons
        self._create_render_stats_buttons(layout)
        
        self.tabs.addTab(tab, "Render Stats")
    
    def _create_render_stats_section(self, parent_layout):
        """Create the render stats controls section."""
        # Section label
        section_label = QtWidgets.QLabel("Arnold Visibility & Render Stats")
        section_label.setStyleSheet(f"""
            font-weight: bold;
            font-size: {self.base_font_size}px;
            color: {self.colors['text']};
            padding: 4px 0px;
        """)
        parent_layout.addWidget(section_label)
        
        # Create checkbox for each stat
        for attr, label in self.ARNOLD_STATS:
            self._create_stat_control(parent_layout, attr, label)
    
    def _create_stat_control(self, parent_layout, attr, label):
        """
        Create a control row for a single render stat.
        
        Args:
            parent_layout (QVBoxLayout): Parent layout
            attr (str): Attribute name
            label (str): Display label
        """
        # Container frame
        row_frame = QtWidgets.QFrame()
        row_frame.setStyleSheet(f"""
            QFrame {{
                background-color: {self.colors['bg_secondary']};
                border-radius: 4px;
                padding: 2px;
            }}
        """)
        
        row_layout = QtWidgets.QHBoxLayout(row_frame)
        row_layout.setContentsMargins(6, 4, 6, 4)
        row_layout.setSpacing(6)
        
        # Checkbox
        checkbox = QtWidgets.QCheckBox(label)
        checkbox.setTristate(True)  # Allow indeterminate state
        checkbox.stateChanged.connect(
            lambda state, a=attr: self._on_stat_changed(a, state)
        )
        
        # Store reference
        self.stat_checkboxes[attr] = checkbox
        
        row_layout.addWidget(checkbox)
        row_layout.addStretch()
        
        parent_layout.addWidget(row_frame)
    
    def _create_subdivision_section(self, parent_layout):
        """Create the subdivision controls section."""
        # Section label
        section_label = QtWidgets.QLabel("Subdivision")
        section_label.setStyleSheet(f"""
            font-weight: bold;
            font-size: {self.base_font_size}px;
            color: {self.colors['text']};
            padding: 4px 0px;
        """)
        parent_layout.addWidget(section_label)
        
        # Container frame for subdivision controls
        subdiv_frame = QtWidgets.QFrame()
        subdiv_frame.setStyleSheet(f"""
            QFrame {{
                background-color: {self.colors['bg_secondary']};
                border-radius: 4px;
                padding: 6px;
            }}
        """)
        
        subdiv_layout = QtWidgets.QVBoxLayout(subdiv_frame)
        subdiv_layout.setContentsMargins(6, 6, 6, 6)
        subdiv_layout.setSpacing(8)
        
        # Subdivision Type row
        type_row = QtWidgets.QHBoxLayout()
        type_row.setSpacing(8)
        
        type_label = QtWidgets.QLabel("Type:")
        type_label.setFixedWidth(80)
        type_label.setStyleSheet(f"font-size: {self.base_font_size - 1}px;")
        
        self.subdiv_type_combo = QtWidgets.QComboBox()
        self.subdiv_type_combo.addItems(['none', 'catclark', 'linear'])
        self.subdiv_type_combo.setFixedHeight(26)
        self.subdiv_type_combo.currentTextChanged.connect(self._on_subdiv_type_changed)
        
        type_row.addWidget(type_label)
        type_row.addWidget(self.subdiv_type_combo)
        
        # Subdivision Iterations row
        iterations_row = QtWidgets.QHBoxLayout()
        iterations_row.setSpacing(8)
        
        iterations_label = QtWidgets.QLabel("Iterations:")
        iterations_label.setFixedWidth(80)
        iterations_label.setStyleSheet(f"font-size: {self.base_font_size - 1}px;")
        
        self.subdiv_iterations_spin = QtWidgets.QSpinBox()
        self.subdiv_iterations_spin.setMinimum(0)
        self.subdiv_iterations_spin.setMaximum(10)
        self.subdiv_iterations_spin.setValue(0)
        self.subdiv_iterations_spin.setFixedHeight(26)
        self.subdiv_iterations_spin.valueChanged.connect(self._on_subdiv_iterations_changed)
        
        iterations_row.addWidget(iterations_label)
        iterations_row.addWidget(self.subdiv_iterations_spin)
        
        subdiv_layout.addLayout(type_row)
        subdiv_layout.addLayout(iterations_row)
        
        parent_layout.addWidget(subdiv_frame)
    
    def _create_render_stats_buttons(self, parent_layout):
        """Create bottom action buttons for render stats."""
        button_layout = QtWidgets.QHBoxLayout()
        button_layout.setSpacing(6)
        
        # Enable All button
        enable_all_btn = QtWidgets.QPushButton("Enable All")
        enable_all_btn.setFixedHeight(32)
        enable_all_btn.setStyleSheet(f"""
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
        enable_all_btn.clicked.connect(lambda: self._set_all_stats(True))
        
        # Disable All button
        disable_all_btn = QtWidgets.QPushButton("Disable All")
        disable_all_btn.setFixedHeight(32)
        disable_all_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['danger']};
                color: white;
                font-size: {self.base_font_size}px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: #E65959;
            }}
        """)
        disable_all_btn.clicked.connect(lambda: self._set_all_stats(False))
        
        # Refresh button
        refresh_btn = QtWidgets.QPushButton("↻")
        refresh_btn.setFixedSize(32, 32)
        refresh_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['accent']};
                color: white;
                font-size: 16px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {self.colors['accent_hover']};
            }}
        """)
        refresh_btn.clicked.connect(self._update_ui_from_selection)
        refresh_btn.setToolTip("Refresh from selection")
        
        button_layout.addWidget(enable_all_btn)
        button_layout.addWidget(disable_all_btn)
        button_layout.addWidget(refresh_btn)
        
        parent_layout.addLayout(button_layout)
    
    def _create_camera_section(self, parent_layout):
        """Create camera mode selection."""
        frame = QtWidgets.QFrame()
        frame.setStyleSheet(f"background-color: {self.colors['bg_secondary']}; border-radius: 6px;")
        
        layout = QtWidgets.QVBoxLayout(frame)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)
        
        label = QtWidgets.QLabel("Camera Options:")
        label.setStyleSheet("font-weight: bold;")
        
        camera_row = QtWidgets.QHBoxLayout()
        
        self.cam_match_rb = QtWidgets.QRadioButton("Match Current View")
        self.cam_35mm_rb = QtWidgets.QRadioButton("35mm Movie")
        self.cam_portrait_rb = QtWidgets.QRadioButton("Portrait (85mm)")
        
        self.cam_match_rb.setChecked(True)
        
        self.cam_match_rb.setToolTip("Create camera matching current viewport")
        self.cam_35mm_rb.setToolTip("35mm focal length, full frame, wide angle")
        self.cam_portrait_rb.setToolTip("85mm focal length, full frame, portrait")
        
        camera_row.addWidget(self.cam_match_rb)
        camera_row.addWidget(self.cam_35mm_rb)
        camera_row.addWidget(self.cam_portrait_rb)
        camera_row.addStretch()
        
        layout.addWidget(label)
        layout.addLayout(camera_row)
        
        parent_layout.addWidget(frame)
    
    def _create_settings_section(self, parent_layout):
        """Create settings."""
        frame = QtWidgets.QFrame()
        frame.setStyleSheet(f"background-color: {self.colors['bg_secondary']}; border-radius: 6px;")
        
        layout = QtWidgets.QVBoxLayout(frame)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)
        
        # Backdrop settings
        backdrop_row = QtWidgets.QHBoxLayout()
        backdrop_row.addWidget(QtWidgets.QLabel("Backdrop Size:"))
        self.backdrop_size = QtWidgets.QDoubleSpinBox()
        self.backdrop_size.setRange(10, 200)
        self.backdrop_size.setValue(50)
        backdrop_row.addWidget(self.backdrop_size)
        
        backdrop_row.addWidget(QtWidgets.QLabel("Subdiv:"))
        self.backdrop_subdiv = QtWidgets.QSpinBox()
        self.backdrop_subdiv.setRange(2, 20)
        self.backdrop_subdiv.setValue(5)
        backdrop_row.addWidget(self.backdrop_subdiv)
        
        backdrop_row.addWidget(QtWidgets.QLabel("Smooth:"))
        self.backdrop_smooth = QtWidgets.QSpinBox()
        self.backdrop_smooth.setRange(0, 3)
        self.backdrop_smooth.setValue(1)
        backdrop_row.addWidget(self.backdrop_smooth)
        
        # Animation settings
        anim_label = QtWidgets.QLabel("Animation Frames:")
        anim_label.setStyleSheet("font-weight: bold;")
        layout.addWidget(anim_label)
        
        # Frame radio buttons
        frames_layout = QtWidgets.QHBoxLayout()
        self.frames_120_rb = QtWidgets.QRadioButton("120")
        self.frames_240_rb = QtWidgets.QRadioButton("240")
        self.frames_custom_rb = QtWidgets.QRadioButton("Custom:")
        self.frames_120_rb.setChecked(True)
        
        self.frames_custom_spin = QtWidgets.QSpinBox()
        self.frames_custom_spin.setRange(24, 1000)
        self.frames_custom_spin.setValue(360)
        self.frames_custom_spin.setEnabled(False)
        
        self.frames_custom_rb.toggled.connect(
            lambda checked: self.frames_custom_spin.setEnabled(checked)
        )
        
        frames_layout.addWidget(self.frames_120_rb)
        frames_layout.addWidget(self.frames_240_rb)
        frames_layout.addWidget(self.frames_custom_rb)
        frames_layout.addWidget(self.frames_custom_spin)
        frames_layout.addStretch()
        
        # Direction row
        direction_row = QtWidgets.QHBoxLayout()
        direction_row.addWidget(QtWidgets.QLabel("Direction:"))
        self.anim_direction = QtWidgets.QComboBox()
        self.anim_direction.addItems(["CCW (360°)", "CW (-360°)"])
        direction_row.addWidget(self.anim_direction)
        direction_row.addStretch()
        
        # Checkboxes
        cb_row = QtWidgets.QHBoxLayout()
        self.show_bg_cb = QtWidgets.QCheckBox("Show HDRI Background")
        self.show_bg_cb.setChecked(False)  # Default OFF
        self.shadow_matte_cb = QtWidgets.QCheckBox("Shadow Matte")
        self.shadow_matte_cb.setChecked(True)
        self.cast_shadows_cb = QtWidgets.QCheckBox("Cast Shadows")
        self.cast_shadows_cb.setChecked(True)  # Cast shadows by default
        
        cb_row.addWidget(self.show_bg_cb)
        cb_row.addWidget(self.shadow_matte_cb)
        cb_row.addWidget(self.cast_shadows_cb)
        
        # Progress
        self.progress = QtWidgets.QProgressBar()
        self.progress.setVisible(False)
        
        layout.addLayout(backdrop_row)
        layout.addLayout(frames_layout)
        layout.addLayout(direction_row)
        layout.addLayout(cb_row)
        layout.addWidget(self.progress)
        
        parent_layout.addWidget(frame)
    
    def _create_action_buttons(self, parent_layout):
        """Create action buttons."""
        layout = QtWidgets.QHBoxLayout()
        
        self.setup_btn = QtWidgets.QPushButton("CREATE COMPLETE STUDIO")
        self.setup_btn.setFixedHeight(50)
        self.setup_btn.setStyleSheet(f"""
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
        self.setup_btn.clicked.connect(self._create_studio)
        
        self.update_btn = QtWidgets.QPushButton("UPDATE")
        self.update_btn.setFixedHeight(50)
        self.update_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['warning']};
                color: white;
                font-size: {self.base_font_size + 1}px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: #F2B860;
            }}
        """)
        self.update_btn.clicked.connect(self._update_studio)
        
        remove_btn = QtWidgets.QPushButton("Remove All")
        remove_btn.setFixedHeight(50)
        remove_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['danger']};
                color: white;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: #E65959;
            }}
        """)
        remove_btn.clicked.connect(StudioSetup.remove_all_setup)
        
        layout.addWidget(self.setup_btn, 2)
        layout.addWidget(self.update_btn, 1)
        layout.addWidget(remove_btn, 1)
        
        parent_layout.addLayout(layout)
    
    def _load_online_hdris(self):
        """Load HDRIs from Poly Haven."""
        self.online_status.setText("Loading...")
        QtCore.QCoreApplication.processEvents()
        
        for widget in self.thumbnail_widgets:
            widget.deleteLater()
        self.thumbnail_widgets.clear()
        
        category = self.category_combo.currentText()
        self.hdri_data = PolyHavenAPI.get_hdri_list(category)
        
        if not self.hdri_data:
            self.online_status.setText("Failed to load. Check connection.")
            return
        
        count = 0
        for hdri_id, info in list(self.hdri_data.items())[:20]:
            thumb_url = info.get('thumbnail_url') or info.get('thumbnail')
            if thumb_url:
                widget = HDRIThumbnailWidget(hdri_id, hdri_id, thumb_url, 
                                            self.thumbnails_container)
                widget.clicked.connect(self._on_online_selected)
                
                row = count // 4
                col = count % 4
                self.thumbnails_layout.addWidget(widget, row, col)
                self.thumbnail_widgets.append(widget)
                count += 1
        
        self.online_status.setText(f"Loaded {count} HDRIs (CC0 License)")
    
    def _on_online_selected(self, hdri_id):
        """Handle online HDRI selection."""
        self.selected_hdri_online = hdri_id
        self.selected_hdri_path = None
        
        for widget in self.thumbnail_widgets:
            widget.set_selected(widget.hdri_id == hdri_id)
        
        self.online_status.setText(f"Selected: {hdri_id}")
    
    def _scan_project(self):
        """Scan project folder for HDRIs."""
        self.file_list.clear()
        
        workspace = cmds.workspace(query=True, rootDirectory=True)
        hdri_folder = os.path.join(workspace, "sourceimages", "hdris")
        
        if not os.path.exists(hdri_folder):
            self.local_status.setText("No hdris folder in project")
            return
        
        files = []
        for f in os.listdir(hdri_folder):
            if f.lower().endswith(('.hdr', '.exr', '.hdri')):
                filepath = os.path.join(hdri_folder, f)
                files.append(filepath)
        
        if not files:
            self.local_status.setText("No HDRI files found")
            return
        
        for filepath in sorted(files):
            item = QtWidgets.QListWidgetItem(os.path.basename(filepath))
            item.setData(QtCore.Qt.UserRole, filepath)
            self.file_list.addItem(item)
        
        self.local_status.setText(f"Found {len(files)} HDRIs in project")
    
    def _browse_file(self):
        """Browse for single HDRI file."""
        file_path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self,
            "Select HDRI File",
            "",
            "HDRI Files (*.hdr *.exr *.hdri);;All Files (*.*)"
        )
        
        if file_path:
            self.file_list.clear()
            item = QtWidgets.QListWidgetItem(os.path.basename(file_path))
            item.setData(QtCore.Qt.UserRole, file_path)
            self.file_list.addItem(item)
            self.file_list.setCurrentItem(item)
            self.selected_hdri_path = file_path
            self.selected_hdri_online = None
            self.local_status.setText(f"Selected: {os.path.basename(file_path)}")
    
    def _browse_folder(self):
        """Browse folder for HDRIs."""
        folder_path = QtWidgets.QFileDialog.getExistingDirectory(
            self,
            "Select Folder to Scan for HDRIs",
            "",
            QtWidgets.QFileDialog.ShowDirsOnly
        )
        
        if not folder_path:
            return
        
        self.file_list.clear()
        
        # Scan folder and subdirectories
        hdri_files = []
        for root, dirs, files in os.walk(folder_path):
            for f in files:
                if f.lower().endswith(('.hdr', '.exr', '.hdri')):
                    filepath = os.path.join(root, f)
                    hdri_files.append(filepath)
        
        if not hdri_files:
            self.local_status.setText("No HDRI files found in folder")
            return
        
        for filepath in sorted(hdri_files):
            item = QtWidgets.QListWidgetItem(os.path.basename(filepath))
            item.setData(QtCore.Qt.UserRole, filepath)
            item.setToolTip(filepath)
            self.file_list.addItem(item)
        
        self.local_status.setText(f"Found {len(hdri_files)} HDRIs in folder")
    
    def _on_file_selected(self, item):
        """Handle file list selection."""
        filepath = item.data(QtCore.Qt.UserRole)
        self.selected_hdri_path = filepath
        self.selected_hdri_online = None
        self.local_status.setText(f"Selected: {os.path.basename(filepath)}")
    
    def _create_studio(self):
        """Create complete studio setup."""
        # Determine HDRI source
        hdri_path = None
        
        if self.tabs.currentIndex() == 0:  # Online
            if not self.selected_hdri_online:
                show_viewport_message("Please select an HDRI first!", 3000)
                return
            
            # Download
            self.progress.setVisible(True)
            self.progress.setValue(0)
            QtCore.QCoreApplication.processEvents()
            
            files_data = PolyHavenAPI.get_hdri_files(self.selected_hdri_online)
            if not files_data:
                show_viewport_message("Failed to get download info!", 3000)
                self.progress.setVisible(False)
                return
            
            resolution = self.resolution_combo.currentText()
            hdr_url = None
            
            if 'hdri' in files_data:
                hdri_files = files_data['hdri']
                if resolution in hdri_files:
                    if 'hdr' in hdri_files[resolution]:
                        hdr_url = hdri_files[resolution]['hdr']['url']
            
            if not hdr_url:
                show_viewport_message(f"No HDR for {resolution}!", 3000)
                self.progress.setVisible(False)
                return
            
            workspace = cmds.workspace(query=True, rootDirectory=True)
            hdri_folder = os.path.join(workspace, "sourceimages", "hdris")
            
            if not os.path.exists(hdri_folder):
                os.makedirs(hdri_folder)
            
            filename = f"{self.selected_hdri_online}_{resolution}.hdr"
            hdri_path = os.path.join(hdri_folder, filename)
            
            if not os.path.exists(hdri_path):
                def progress_cb(percent):
                    self.progress.setValue(percent)
                    QtCore.QCoreApplication.processEvents()
                
                success = PolyHavenAPI.download_hdri(hdr_url, hdri_path, progress_cb)
                
                if not success:
                    show_viewport_message("Download failed!", 3000)
                    self.progress.setVisible(False)
                    return
            
            self.progress.setVisible(False)
            
        else:  # Local/Custom
            if not self.selected_hdri_path:
                show_viewport_message("Please select an HDRI!", 3000)
                return
            hdri_path = self.selected_hdri_path
        
        if not hdri_path:
            show_viewport_message("No HDRI selected!", 3000)
            return
        
        # Get camera mode
        if self.cam_35mm_rb.isChecked():
            camera_mode = "35mm"
        elif self.cam_portrait_rb.isChecked():
            camera_mode = "portrait"
        else:
            camera_mode = "match"
        
        # Create setup
        direction = "CCW" if "CCW" in self.anim_direction.currentText() else "CW"
        
        # Get frame count from radio buttons
        if self.frames_120_rb.isChecked():
            frames = 120
        elif self.frames_240_rb.isChecked():
            frames = 240
        else:
            frames = self.frames_custom_spin.value()
        
        StudioSetup.setup_complete_studio(
            hdri_path=hdri_path,
            show_bg=self.show_bg_cb.isChecked(),
            backdrop_size=self.backdrop_size.value(),
            backdrop_subdiv=self.backdrop_subdiv.value(),
            backdrop_smooth=self.backdrop_smooth.value(),
            shadow_matte=self.shadow_matte_cb.isChecked(),
            no_shadows=not self.cast_shadows_cb.isChecked(),  # Invert: if cast shadows is ON, no_shadows is FALSE
            anim_frames=frames,
            anim_direction=direction,
            camera_mode=camera_mode
        )
    
    def _update_studio(self):
        """Update existing studio setup with new values."""
        # Check if setup exists
        skydome = f"{StudioSetup.PREFIX}skydome"
        file_node = f"{StudioSetup.PREFIX}hdri_file"
        backdrop = f"{StudioSetup.PREFIX}backdrop"
        group = f"{StudioSetup.PREFIX}lighting_set"
        
        if not cmds.objExists(skydome):
            show_viewport_message("No studio setup found! Create one first.", 4000)
            return
        
        print("\n=== UPDATING STUDIO SETUP ===")
        
        # Determine new HDRI path
        hdri_path = None
        
        if self.tabs.currentIndex() == 0:  # Online
            if not self.selected_hdri_online:
                show_viewport_message("Please select an HDRI first!", 3000)
                return
            
            # Download if needed
            self.progress.setVisible(True)
            self.progress.setValue(0)
            QtCore.QCoreApplication.processEvents()
            
            files_data = PolyHavenAPI.get_hdri_files(self.selected_hdri_online)
            if not files_data:
                show_viewport_message("Failed to get download info!", 3000)
                self.progress.setVisible(False)
                return
            
            resolution = self.resolution_combo.currentText()
            hdr_url = None
            
            if 'hdri' in files_data:
                hdri_files = files_data['hdri']
                if resolution in hdri_files:
                    if 'hdr' in hdri_files[resolution]:
                        hdr_url = hdri_files[resolution]['hdr']['url']
            
            if not hdr_url:
                show_viewport_message(f"No HDR for {resolution}!", 3000)
                self.progress.setVisible(False)
                return
            
            workspace = cmds.workspace(query=True, rootDirectory=True)
            hdri_folder = os.path.join(workspace, "sourceimages", "hdris")
            
            if not os.path.exists(hdri_folder):
                os.makedirs(hdri_folder)
            
            filename = f"{self.selected_hdri_online}_{resolution}.hdr"
            hdri_path = os.path.join(hdri_folder, filename)
            
            if not os.path.exists(hdri_path):
                def progress_cb(percent):
                    self.progress.setValue(percent)
                    QtCore.QCoreApplication.processEvents()
                
                success = PolyHavenAPI.download_hdri(hdr_url, hdri_path, progress_cb)
                
                if not success:
                    show_viewport_message("Download failed!", 3000)
                    self.progress.setVisible(False)
                    return
            
            self.progress.setVisible(False)
            
        else:  # Local/Custom
            if not self.selected_hdri_path:
                show_viewport_message("Please select an HDRI!", 3000)
                return
            hdri_path = self.selected_hdri_path
        
        # Update HDRI texture
        if hdri_path and cmds.objExists(file_node):
            hdri_path_normalized = hdri_path.replace('\\', '/')
            cmds.setAttr(f"{file_node}.fileTextureName", hdri_path_normalized, type="string")
            print(f"✓ HDRI updated: {hdri_path_normalized}")
            
            # Update background visibility
            skydome_shape = cmds.listRelatives(skydome, shapes=True)[0]
            cmds.setAttr(f"{skydome_shape}.camera", 1 if self.show_bg_cb.isChecked() else 0)
            print(f"✓ Background visibility: {self.show_bg_cb.isChecked()}")
        
        # Update backdrop if it exists
        if cmds.objExists(backdrop):
            # Get current position
            current_pos = cmds.xform(backdrop, query=True, translation=True, worldSpace=True)
            
            # Delete and recreate with new settings
            cmds.delete(backdrop)
            
            new_backdrop = StudioSetup.create_backdrop(
                size=self.backdrop_size.value(),
                subdivisions=self.backdrop_subdiv.value(),
                smooth_level=self.backdrop_smooth.value(),
                shadow_matte=self.shadow_matte_cb.isChecked(),
                no_cast_shadows=not self.cast_shadows_cb.isChecked()
            )
            
            if new_backdrop:
                # Restore position
                cmds.xform(new_backdrop, translation=current_pos, worldSpace=True)
                
                # Re-parent to group
                if cmds.objExists(group):
                    try:
                        cmds.parent(new_backdrop, group)
                        print(f"✓ Backdrop updated and re-parented to group")
                    except:
                        print("Warning: Could not parent backdrop to group")
        
        # Update animation
        if cmds.objExists(group):
            direction = "CCW" if "CCW" in self.anim_direction.currentText() else "CW"
            
            if self.frames_120_rb.isChecked():
                frames = 120
            elif self.frames_240_rb.isChecked():
                frames = 240
            else:
                frames = self.frames_custom_spin.value()
            
            # Delete old animation
            anim_curves = cmds.listConnections(group, type='animCurve') or []
            if anim_curves:
                cmds.delete(anim_curves)
            
            # Create new animation
            StudioSetup.create_turntable_animation(group, frames, direction)
            print(f"✓ Animation updated: {frames} frames, {direction}")
        
        show_viewport_message("Studio setup updated!", 3000)
        print("=== UPDATE COMPLETE ===\n")
    
    def _setup_selection_callback(self):
        """Setup Maya selection changed callback."""
        try:
            import maya.OpenMaya as om
            self.selection_callback = om.MEventMessage.addEventCallback(
                'SelectionChanged', 
                lambda *args: self._update_ui_from_selection()
            )
        except Exception as e:
            print(f"Could not setup selection callback: {e}")
    
    def _update_ui_from_selection(self):
        """Update render stats UI based on current selection."""
        selection = cmds.ls(selection=True, long=True)
        
        if not selection:
            # No selection - set all to unchecked/default
            for checkbox in self.stat_checkboxes.values():
                checkbox.blockSignals(True)
                checkbox.setCheckState(QtCore.Qt.Unchecked)
                checkbox.blockSignals(False)
            
            # Reset subdivision controls if they exist
            if self.subdiv_type_combo:
                self.subdiv_type_combo.blockSignals(True)
                self.subdiv_type_combo.setCurrentText('none')
                self.subdiv_type_combo.setStyleSheet("")
                self.subdiv_type_combo.blockSignals(False)
            
            if self.subdiv_iterations_spin:
                self.subdiv_iterations_spin.blockSignals(True)
                self.subdiv_iterations_spin.setValue(0)
                self.subdiv_iterations_spin.setStyleSheet("")
                self.subdiv_iterations_spin.blockSignals(False)
            return
        
        # Check each attribute across all selected objects
        for attr, checkbox in self.stat_checkboxes.items():
            states = []
            
            for obj in selection:
                # Get shape node if transform
                shapes = cmds.listRelatives(obj, shapes=True, fullPath=True) or []
                target = shapes[0] if shapes else obj
                
                # Check if attribute exists
                if cmds.attributeQuery(attr, node=target, exists=True):
                    try:
                        value = cmds.getAttr(f"{target}.{attr}")
                        states.append(bool(value))
                    except:
                        pass
            
            # Determine checkbox state
            checkbox.blockSignals(True)
            
            if not states:
                # No valid attributes found
                checkbox.setCheckState(QtCore.Qt.Unchecked)
            elif all(states):
                # All enabled
                checkbox.setCheckState(QtCore.Qt.Checked)
            elif any(states):
                # Mixed state
                checkbox.setCheckState(QtCore.Qt.PartiallyChecked)
            else:
                # All disabled
                checkbox.setCheckState(QtCore.Qt.Unchecked)
            
            checkbox.blockSignals(False)
        
        # Update subdivision controls
        if self.subdiv_type_combo and self.subdiv_iterations_spin:
            self._update_subdivision_controls(selection)
    
    def _on_stat_changed(self, attr, state):
        """
        Handle checkbox state change.
        
        Args:
            attr (str): Attribute name
            state (int): Qt.CheckState value
        """
        selection = cmds.ls(selection=True, long=True)
        
        if not selection:
            show_viewport_message("No objects selected")
            return
        
        # Convert Qt state to boolean
        if state == QtCore.Qt.PartiallyChecked:
            # If clicking on mixed state, enable all
            value = True
        else:
            value = (state == QtCore.Qt.Checked)
        
        # Apply to all selected objects
        applied_count = 0
        for obj in selection:
            # Get shape node if transform
            shapes = cmds.listRelatives(obj, shapes=True, fullPath=True) or []
            target = shapes[0] if shapes else obj
            
            # Set attribute if it exists
            if cmds.attributeQuery(attr, node=target, exists=True):
                try:
                    cmds.setAttr(f"{target}.{attr}", value)
                    applied_count += 1
                except Exception as e:
                    print(f"Could not set {attr} on {target}: {e}")
        
        if applied_count > 0:
            state_text = "enabled" if value else "disabled"
            attr_label = dict(self.ARNOLD_STATS).get(attr, attr)
            show_viewport_message(f"{attr_label} {state_text} on {applied_count} object(s)")
    
    def _update_subdivision_controls(self, selection):
        """
        Update subdivision controls based on selection.
        
        Args:
            selection (list): List of selected objects
        """
        subdiv_types = []
        subdiv_iterations = []
        
        for obj in selection:
            # Get shape node if transform
            shapes = cmds.listRelatives(obj, shapes=True, fullPath=True) or []
            target = shapes[0] if shapes else obj
            
            # Get subdivision type
            if cmds.attributeQuery('aiSubdivType', node=target, exists=True):
                try:
                    type_value = cmds.getAttr(f"{target}.aiSubdivType")
                    subdiv_types.append(type_value)
                except:
                    pass
            
            # Get subdivision iterations
            if cmds.attributeQuery('aiSubdivIterations', node=target, exists=True):
                try:
                    iterations_value = cmds.getAttr(f"{target}.aiSubdivIterations")
                    subdiv_iterations.append(iterations_value)
                except:
                    pass
        
        # Update subdivision type combo
        self.subdiv_type_combo.blockSignals(True)
        if subdiv_types:
            # Get most common type
            most_common_type = max(set(subdiv_types), key=subdiv_types.count)
            type_name = self.SUBDIV_TYPE_NAMES[most_common_type]
            self.subdiv_type_combo.setCurrentText(type_name)
            
            # Visual feedback for mixed types
            if len(set(subdiv_types)) > 1:
                self.subdiv_type_combo.setStyleSheet(f"""
                    QComboBox {{
                        background-color: {self.colors['warning']};
                        border: 1px solid {self.colors['warning']};
                    }}
                """)
            else:
                self.subdiv_type_combo.setStyleSheet("")
        else:
            self.subdiv_type_combo.setCurrentText('none')
            self.subdiv_type_combo.setStyleSheet("")
        self.subdiv_type_combo.blockSignals(False)
        
        # Update subdivision iterations spin
        self.subdiv_iterations_spin.blockSignals(True)
        if subdiv_iterations:
            # Get most common iteration value
            most_common_iterations = max(set(subdiv_iterations), key=subdiv_iterations.count)
            self.subdiv_iterations_spin.setValue(most_common_iterations)
            
            # Visual feedback for mixed iterations
            if len(set(subdiv_iterations)) > 1:
                self.subdiv_iterations_spin.setStyleSheet(f"""
                    QSpinBox {{
                        background-color: {self.colors['warning']};
                        border: 1px solid {self.colors['warning']};
                    }}
                """)
            else:
                self.subdiv_iterations_spin.setStyleSheet("")
        else:
            self.subdiv_iterations_spin.setValue(0)
            self.subdiv_iterations_spin.setStyleSheet("")
        self.subdiv_iterations_spin.blockSignals(False)
    
    def _on_subdiv_type_changed(self, type_name):
        """
        Handle subdivision type change.
        
        Args:
            type_name (str): Subdivision type name ('none', 'catclark', 'linear')
        """
        selection = cmds.ls(selection=True, long=True)
        
        if not selection:
            show_viewport_message("No objects selected")
            return
        
        type_value = self.SUBDIV_TYPES.get(type_name, 0)
        applied_count = 0
        
        for obj in selection:
            # Get shape node if transform
            shapes = cmds.listRelatives(obj, shapes=True, fullPath=True) or []
            target = shapes[0] if shapes else obj
            
            # Set subdivision type
            if cmds.attributeQuery('aiSubdivType', node=target, exists=True):
                try:
                    cmds.setAttr(f"{target}.aiSubdivType", type_value)
                    applied_count += 1
                except Exception as e:
                    print(f"Could not set aiSubdivType on {target}: {e}")
        
        if applied_count > 0:
            show_viewport_message(f"Subdivision type set to '{type_name}' on {applied_count} object(s)")
            # Clear mixed state styling
            self.subdiv_type_combo.setStyleSheet("")
    
    def _on_subdiv_iterations_changed(self, iterations):
        """
        Handle subdivision iterations change.
        
        Args:
            iterations (int): Number of subdivision iterations
        """
        selection = cmds.ls(selection=True, long=True)
        
        if not selection:
            show_viewport_message("No objects selected")
            return
        
        applied_count = 0
        
        for obj in selection:
            # Get shape node if transform
            shapes = cmds.listRelatives(obj, shapes=True, fullPath=True) or []
            target = shapes[0] if shapes else obj
            
            # Set subdivision iterations
            if cmds.attributeQuery('aiSubdivIterations', node=target, exists=True):
                try:
                    cmds.setAttr(f"{target}.aiSubdivIterations", iterations)
                    applied_count += 1
                except Exception as e:
                    print(f"Could not set aiSubdivIterations on {target}: {e}")
        
        if applied_count > 0:
            show_viewport_message(f"Subdivision iterations set to {iterations} on {applied_count} object(s)")
            # Clear mixed state styling
            self.subdiv_iterations_spin.setStyleSheet("")
    
    def _set_all_stats(self, value):
        """
        Set all render stats to the same value.
        
        Args:
            value (bool): True to enable, False to disable
        """
        selection = cmds.ls(selection=True, long=True)
        
        if not selection:
            show_viewport_message("No objects selected")
            return
        
        applied_count = 0
        
        for obj in selection:
            # Get shape node if transform
            shapes = cmds.listRelatives(obj, shapes=True, fullPath=True) or []
            target = shapes[0] if shapes else obj
            
            # Set all attributes
            for attr, _ in self.ARNOLD_STATS:
                if cmds.attributeQuery(attr, node=target, exists=True):
                    try:
                        cmds.setAttr(f"{target}.{attr}", value)
                    except Exception as e:
                        print(f"Could not set {attr} on {target}: {e}")
            
            applied_count += 1
        
        # Update UI
        self._update_ui_from_selection()
        
        state_text = "enabled" if value else "disabled"
        show_viewport_message(f"All render stats {state_text} on {applied_count} object(s)")
    
    def _show_help(self):
        """Show help."""
        help_dialog = QtWidgets.QDialog(self)
        help_dialog.setWindowTitle("Help")
        help_dialog.setFixedSize(500, 520)
        help_dialog.setStyleSheet(f"background-color: {self.colors['bg_primary']}; color: {self.colors['text']};")
        
        layout = QtWidgets.QVBoxLayout(help_dialog)
        layout.setContentsMargins(20, 20, 20, 20)
        
        help_text = QtWidgets.QLabel("""
<b>Arnold Studio Setup - Complete Tool v2.005</b><br><br>
<b>What this does:</b><br>
Creates a complete Arnold studio setup with HDRI lighting, backdrop, 
camera, and turntable animation - all organized and ready to render.<br>
PLUS batch-edit Arnold render stats and subdivision for selected objects!<br><br>
<b>Features:</b><br>
• Browse Poly Haven's free HDRI library (CC0 license) with thumbnails<br>
• Local file browser with simple list interface<br>
• Automatic viewport switching to created camera<br>
• Three camera modes: Match View, 35mm, Portrait<br>
• Professional studio backdrop (floor + back wall only)<br>
• Turntable animation with frame presets<br>
• HDRI background hidden by default (optional show)<br>
• UPDATE button to refresh existing setups<br>
• <b>NEW: Render Stats tab for batch-editing Arnold attributes!</b><br>
• Everything organized in "ab_lighting_set" group and layer<br><br>
<b>Tabs:</b><br>
• <b>Poly Haven:</b> Download free HDRIs (2k/4k/8k/16k) with thumbnails<br>
• <b>Local & Custom:</b> Scan project, browse files, or scan folders<br>
• <b>Render Stats:</b> Batch-edit visibility, render stats, subdivision<br><br>
<b>Render Stats Tab:</b><br>
• Select objects and edit Arnold render stats for all at once<br>
• Control visibility (opaque, matte, primary, reflections, shadows, etc.)<br>
• Set subdivision type (none/catclark/linear) and iterations<br>
• Enable All / Disable All buttons for quick setup<br>
• Orange/yellow indicates mixed states across selection<br>
• UI auto-updates when selection changes<br><br>
<b>Camera Options:</b><br>
• <b>Match Current View:</b> Creates camera from your viewport<br>
• <b>35mm Movie:</b> Standard 35mm focal length, wide angle<br>
• <b>Portrait (85mm):</b> Classic portrait focal length<br><br>
<b>Backdrop:</b><br>
• Large size with 2x width for extra coverage<br>
• Only floor and back wall (no side walls)<br>
• Shadow matte material (catches shadows, invisible)<br>
• Optional shadow casting control<br><br>
<b>Animation:</b><br>
• 120 frames (5 seconds @ 24fps)<br>
• 240 frames (10 seconds @ 24fps)<br>
• Custom: set your own frame count<br>
• CCW or CW rotation<br><br>
<b>What gets created:</b><br>
• ab_RENDER_cam (matched to your settings)<br>
• ab_skydome (Arnold HDRI light, inside group)<br>
• ab_backdrop (floor + back wall)<br>
• ab_lighting_set (animated group)<br>
• ab_lighting__SET (display layer)<br><br>
<i>Created by ameneu and Claude Sonnet 4.5<br>
November 2025 - v.n02_005</i>
        """)
        help_text.setWordWrap(True)
        
        close_btn = QtWidgets.QPushButton("Close")
        close_btn.clicked.connect(help_dialog.close)
        
        layout.addWidget(help_text)
        layout.addWidget(close_btn)
        
        help_dialog.exec_()
    
    def mousePressEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton:
            self._drag_pos = event.globalPos() - self.frameGeometry().topLeft()
    
    def mouseMoveEvent(self, event):
        if self._drag_pos and event.buttons() == QtCore.Qt.LeftButton:
            self.move(event.globalPos() - self._drag_pos)
    
    def mouseReleaseEvent(self, event):
        self._drag_pos = None
    
    def closeEvent(self, event):
        """Clean up callback when closing."""
        if self.selection_callback:
            try:
                import maya.OpenMaya as om
                om.MMessage.removeCallback(self.selection_callback)
            except:
                pass
        event.accept()


def show_ui():
    """Show the Arnold Studio Setup tool."""
    global arnold_studio_setup_tool
    try:
        arnold_studio_setup_tool.close()
    except:
        pass
    
    arnold_studio_setup_tool = ArnoldStudioSetupTool()
    arnold_studio_setup_tool.move(520, 226)
    arnold_studio_setup_tool.show()
    return arnold_studio_setup_tool


# Auto-executable line
if __name__ == "__main__":
    show_ui()

# ── Callable entry point ──────────────────────────────────────────────────
show = show_ui  # alias — call: import ab_arnoldStudio_v02; ab_arnoldStudio_v02.show()
