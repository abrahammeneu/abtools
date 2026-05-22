#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_sizeMatcher_v01.py  (was ab_SizeMatcher)
"""
Compact Size Matcher Tool
=========================

A compact Maya tool for matching edge lengths and face areas between components.

This script provides a tiny, efficient interface for size matching operations
with reliable selection state preservation and top-center notifications.

Usage:
    1. Select a reference edge or face and click "GET"
    2. Select target edges or faces and click "SET"  
    3. Components will be scaled to match the reference size

Requirements:
    * Maya 2017+ (for component manipulation)
    * Valid polygon geometry

Examples:
    .. code-block:: python
        
        import size_matcher_tool
        size_matcher_tool.show_ui()

Notes:
    Script created by ameneu and Claude Sonnet 4
    Date: 2025-08-27
    Version: n01_004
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
import maya.api.OpenMaya as om2
import maya.mel as mel
import math


class CompactSizeMatcherTool(object):
    """
    Ultra-compact tool for matching edge lengths and face areas.
    
    Provides minimal interface with maximum functionality and reliable
    selection state preservation using Maya's built-in tools.
    """
    
    def __init__(self):
        """Initialize the compact Size Matcher Tool."""
        self.window_name = "compact_size_matcher_v4"
        self.window_title = "Size Matcher"
        
        # Ultra-compact dimensions
        self.window_width = 180
        self.window_height = 160
        
        # Storage for reference values
        self.reference_length = None
        self.reference_area = None
        self.reference_type = None
        
        # Compact color scheme
        self.colors = {
            'bg_primary': [0.2, 0.2, 0.25],
            'bg_secondary': [0.25, 0.25, 0.3],
            'accent': [0.3, 0.6, 0.9],
            'success': [0.2, 0.7, 0.4],
            'warning': [0.9, 0.6, 0.2],
            'text': [0.9, 0.9, 0.9],
            'text_muted': [0.6, 0.6, 0.6]
        }
    
    def create_ui(self):
        """Create the ultra-compact user interface."""
        # Close existing window
        if cmds.window(self.window_name, exists=True):
            cmds.deleteUI(self.window_name)
        
        # Create tiny window
        window = cmds.window(
            self.window_name,
            title=self.window_title,
            widthHeight=(self.window_width, self.window_height),
            resizeToFitChildren=False,
            sizeable=False,
            minimizeButton=True,
            maximizeButton=False,
            menuBar=False
        )
        
        # Main compact layout
        main_layout = cmds.columnLayout(
            adjustableColumn=True,
            rowSpacing=2,
            backgroundColor=self.colors['bg_primary']
        )
        
        self._create_tiny_header()
        self._create_reference_section()
        self._create_action_buttons()
        
        cmds.showWindow(window)
    
    def _create_tiny_header(self):
        """Create minimal header with help."""
        cmds.rowLayout(numberOfColumns=3, columnWidth3=(20, 120, 20))
        cmds.text(label="", backgroundColor=self.colors['bg_primary'])
        
        cmds.text(
            label=self.window_title,
            font="boldLabelFont",
            backgroundColor=self.colors['bg_primary'],
            align="center"
        )
        
        # Compact help tooltip
        help_text = (
            "Size Matcher Tool\n\n"
            "GET: Store reference size from selected edge/face\n"
            "SET: Apply reference size to selected components\n\n"
            "Edges: Scaled along direction\n"
            "Faces: Scaled from center preserving shape\n\n"
            "Selection mode preserved after operations\n"
            "Messages appear at top center and auto-fade\n\n"
            "Created by ameneu & AI - Aug 2025 - v.n01_004"
        )
        
        cmds.button(
            label="?",
            width=16,
            height=16,
            backgroundColor=self.colors['accent'],
            annotation=help_text
        )
        cmds.setParent('..')
    
    def _create_reference_section(self):
        """Create compact reference display."""
        # Reference status - very compact
        self.ref_text = cmds.text(
            label="No Reference Set",
            font="smallPlainLabelFont",
            backgroundColor=self.colors['text_muted'],
            height=18,
            align="center"
        )
        
        # GET button
        cmds.button(
            label="GET Size from Selection",
            height=22,
            backgroundColor=self.colors['accent'],
            command=self._get_reference_size
        )
    
    def _create_action_buttons(self):
        """Create compact action buttons."""
        # Action row - side by side
        cmds.rowLayout(numberOfColumns=2, columnWidth2=(88, 88), height=24)
        
        # SET button
        cmds.button(
            label="SET Size",
            height=22,
            backgroundColor=self.colors['success'],
            command=self._set_target_size
        )
        
        # CLEAR button  
        cmds.button(
            label="CLEAR",
            height=22,
            backgroundColor=self.colors['warning'],
            command=self._clear_reference
        )
        
        cmds.setParent('..')
    
    def _show_top_message(self, message, duration=2000):
        """Show message at top center of viewport."""
        cmds.inViewMessage(
            assistMessage=message,
            position="topCenter",
            fade=True,
            fadeInTime=150,
            fadeStayTime=duration,
            fadeOutTime=400
        )
    
    def _show_error_message(self, message):
        """Show error message at top center."""
        self._show_top_message(f"ERROR: {message}", 2500)
    
    def _store_and_restore_selection(self, operation_func, final_selection):
        """
        Reliable method to preserve selection state during operations.
        Uses Maya's built-in selection tools for better reliability.
        """
        try:
            # Store current selection and mode
            original_selection = cmds.ls(selection=True)
            
            # Check current selection mode using Maya's internal state
            is_object_mode = cmds.selectMode(query=True, object=True)
            is_component_mode = cmds.selectMode(query=True, component=True)
            
            # Check component types if in component mode
            is_vertex_mode = False
            is_edge_mode = False 
            is_face_mode = False
            
            if is_component_mode:
                is_vertex_mode = cmds.selectType(query=True, vertex=True)
                is_edge_mode = cmds.selectType(query=True, edge=True)
                is_face_mode = cmds.selectType(query=True, facet=True)
            
            print(f"Before operation - Object: {is_object_mode}, Component: {is_component_mode}")
            print(f"Component types - Vertex: {is_vertex_mode}, Edge: {is_edge_mode}, Face: {is_face_mode}")
            
            # Perform the operation
            result = operation_func()
            
            # Restore selection state using a more reliable method
            if final_selection:
                cmds.select(final_selection, replace=True)
            
            # Use MEL for more reliable mode restoration
            if is_object_mode:
                mel.eval("changeSelectMode -object;")
            elif is_component_mode:
                mel.eval("changeSelectMode -component;")
                
                # Restore component types using MEL
                if is_edge_mode and not is_vertex_mode and not is_face_mode:
                    mel.eval("selectType -edge true -vertex false -facet false;")
                    print("Restored to EDGE mode using MEL")
                elif is_face_mode and not is_vertex_mode and not is_edge_mode:
                    mel.eval("selectType -facet true -vertex false -edge false;")
                    print("Restored to FACE mode using MEL")
                elif is_vertex_mode and not is_edge_mode and not is_face_mode:
                    mel.eval("selectType -vertex true -edge false -facet false;")
                    print("Restored to VERTEX mode using MEL")
                else:
                    # Multiple types were active, restore all
                    mel.eval(f"selectType -vertex {is_vertex_mode} -edge {is_edge_mode} -facet {is_face_mode};")
                    print("Restored to MIXED component mode using MEL")
            
            return result
            
        except Exception as e:
            print(f"Error in selection restoration: {e}")
            # Fallback
            try:
                if final_selection:
                    cmds.select(final_selection, replace=True)
            except:
                pass
            return None
    
    def _get_reference_size(self, *args):
        """Get size from selected component."""
        selection = cmds.ls(selection=True, flatten=True)
        
        if not selection:
            self._show_error_message("Select edge or face first")
            return
        
        # Maya's filterExpand can return None, so we need to handle that
        try:
            edges = cmds.filterExpand(selection, selectionMask=32)
            faces = cmds.filterExpand(selection, selectionMask=34)
            
            # Handle None returns from filterExpand
            edges = edges if edges else []
            faces = faces if faces else []
            
            if len(edges) == 1 and not faces:
                # Process edge with selection preservation
                def edge_operation():
                    return self._calculate_edge_length(edges[0])
                
                self._store_and_restore_selection(edge_operation, edges)
                
            elif len(faces) == 1 and not edges:
                # Process face with selection preservation
                def face_operation():
                    return self._calculate_face_area(faces[0])
                
                self._store_and_restore_selection(face_operation, faces)
                
            elif edges and faces:
                self._show_error_message("Mixed selection - choose edges OR faces")
            elif len(edges) > 1:
                self._show_error_message(f"Select only 1 edge (selected {len(edges)})")
            elif len(faces) > 1:
                self._show_error_message(f"Select only 1 face (selected {len(faces)})")
            else:
                # Check what was actually selected
                selected_types = []
                for item in selection:
                    if '.e[' in item:
                        selected_types.append("edge")
                    elif '.f[' in item:
                        selected_types.append("face")
                    elif '.vtx[' in item:
                        selected_types.append("vertex")
                    else:
                        selected_types.append("object")
                
                self._show_error_message(f"Select 1 edge or 1 face (found: {', '.join(set(selected_types))})")
                
        except Exception as e:
            self._show_error_message(f"Selection error: {str(e)}")
            print(f"Full error: {e}")
    
    def _calculate_edge_length(self, edge):
        """Calculate edge length without affecting selection state."""
        try:
            print(f"Processing edge: {edge}")
            
            # Get edge vertices using temporary selection
            temp_sel = cmds.ls(selection=True)  # Store current
            cmds.select(edge, replace=True)
            cmds.ConvertSelectionToVertices()
            vertices = cmds.ls(selection=True, flatten=True)
            
            if len(vertices) != 2:
                raise ValueError(f"Edge should have 2 vertices, found {len(vertices)}")
            
            # Calculate length
            pos1 = cmds.xform(vertices[0], query=True, translation=True, worldSpace=True)
            pos2 = cmds.xform(vertices[1], query=True, translation=True, worldSpace=True)
            
            length = math.sqrt(
                (pos2[0] - pos1[0])**2 + 
                (pos2[1] - pos1[1])**2 + 
                (pos2[2] - pos1[2])**2
            )
            
            print(f"Calculated edge length: {length}")
            
            if length <= 0:
                raise ValueError(f"Invalid edge length: {length}")
            
            # Store reference
            self.reference_length = length
            self.reference_area = None
            self.reference_type = 'edge'
            
            # Update display
            cmds.text(
                self.ref_text,
                edit=True,
                label=f"Edge: {length:.3f} units",
                backgroundColor=self.colors['success']
            )
            
            self._show_top_message(f"Reference Edge: {length:.4f} units")
            return True
            
        except Exception as e:
            print(f"Error calculating edge length: {e}")
            self._show_error_message(f"Failed to get edge length: {str(e)}")
            return False
    
    def _calculate_face_area(self, face):
        """Calculate face area without affecting selection state."""
        try:
            # Use Maya API for accurate area
            selection_list = om2.MSelectionList()
            selection_list.add(face)
            dag_path, component = selection_list.getComponent(0)
            
            mesh_iter = om2.MItMeshPolygon(dag_path, component)
            
            if not mesh_iter.isDone():
                area = mesh_iter.getArea(om2.MSpace.kWorld)
                
                # Store reference
                self.reference_area = area
                self.reference_length = None
                self.reference_type = 'face'
                
                # Update display
                cmds.text(
                    self.ref_text,
                    edit=True,
                    label=f"Face: {area:.3f} sq",
                    backgroundColor=self.colors['success']
                )
                
                self._show_top_message(f"Reference Face: {area:.4f} sq units")
                return True
            else:
                raise ValueError("Cannot access face")
                
        except Exception as e:
            print(f"Error calculating face area: {e}")
            self._show_error_message("Failed to get face area")
            return False
    
    def _set_target_size(self, *args):
        """Apply reference size to selected targets."""
        if self.reference_type is None:
            self._show_error_message("No reference set - click GET first")
            return
        
        selection = cmds.ls(selection=True, flatten=True)
        if not selection:
            self._show_error_message("Select targets to modify")
            return
        
        try:
            if self.reference_type == 'edge':
                targets = cmds.filterExpand(selection, selectionMask=32)
                targets = targets if targets else []
                if targets:
                    def edge_scaling_operation():
                        return self._scale_edge_lengths(targets)
                    
                    self._store_and_restore_selection(edge_scaling_operation, targets)
                else:
                    self._show_error_message("Reference is edge - select edges to match")
            
            elif self.reference_type == 'face':
                targets = cmds.filterExpand(selection, selectionMask=34)
                targets = targets if targets else []
                if targets:
                    def face_scaling_operation():
                        return self._scale_face_areas(targets)
                    
                    self._store_and_restore_selection(face_scaling_operation, targets)
                else:
                    self._show_error_message("Reference is face - select faces to match")
                    
        except Exception as e:
            self._show_error_message(f"Target selection error: {str(e)}")
            print(f"Full error: {e}")
    
    def _scale_edge_lengths(self, edges):
        """Scale target edges to match reference length."""
        success_count = 0
        
        for edge in edges:
            try:
                # Get current edge data
                cmds.select(edge, replace=True)
                cmds.ConvertSelectionToVertices()
                vertices = cmds.ls(selection=True, flatten=True)
                
                if len(vertices) != 2:
                    continue
                
                # Calculate current length
                pos1 = cmds.xform(vertices[0], query=True, translation=True, worldSpace=True)
                pos2 = cmds.xform(vertices[1], query=True, translation=True, worldSpace=True)
                
                current_length = math.sqrt(
                    (pos2[0] - pos1[0])**2 + 
                    (pos2[1] - pos1[1])**2 + 
                    (pos2[2] - pos1[2])**2
                )
                
                if current_length > 0.0001:
                    # Scale edge
                    scale_factor = self.reference_length / current_length
                    cmds.select(edge, replace=True)
                    cmds.scale(1, scale_factor, 1, componentSpace=True, absolute=True)
                    success_count += 1
                
            except Exception:
                continue
        
        if success_count > 0:
            self._show_top_message(f"Scaled {success_count} edges to {self.reference_length:.3f}")
        else:
            self._show_error_message("Failed to scale edges")
        
        return success_count > 0
    
    def _scale_face_areas(self, faces):
        """Scale target faces to match reference area."""
        success_count = 0
        
        for face in faces:
            try:
                # Get current face data using API
                selection_list = om2.MSelectionList()
                selection_list.add(face)
                dag_path, component = selection_list.getComponent(0)
                
                mesh_iter = om2.MItMeshPolygon(dag_path, component)
                
                if not mesh_iter.isDone():
                    current_area = mesh_iter.getArea(om2.MSpace.kWorld)
                    
                    if current_area > 0.0001:
                        # Get face center for shape-preserving scaling
                        face_center = mesh_iter.center(om2.MSpace.kWorld)
                        
                        # Calculate scale factor (area scales with dimension squared)
                        area_ratio = self.reference_area / current_area
                        scale_factor = math.sqrt(area_ratio)
                        
                        # Scale vertices from face center to preserve shape
                        cmds.select(face, replace=True)
                        cmds.ConvertSelectionToVertices()
                        face_vertices = cmds.ls(selection=True, flatten=True)
                        
                        for vertex in face_vertices:
                            current_pos = cmds.xform(vertex, query=True, translation=True, worldSpace=True)
                            
                            # Vector from face center to vertex
                            center_to_vertex = [
                                current_pos[0] - face_center.x,
                                current_pos[1] - face_center.y,
                                current_pos[2] - face_center.z
                            ]
                            
                            # Scale vector and calculate new position
                            new_pos = [
                                face_center.x + center_to_vertex[0] * scale_factor,
                                face_center.y + center_to_vertex[1] * scale_factor,
                                face_center.z + center_to_vertex[2] * scale_factor
                            ]
                            
                            cmds.xform(vertex, translation=new_pos, worldSpace=True, absolute=True)
                        
                        success_count += 1
                
            except Exception:
                # Fallback to component scaling
                try:
                    cmds.select(face, replace=True)
                    area_ratio = self.reference_area / current_area
                    scale_factor = math.sqrt(area_ratio)
                    cmds.scale(scale_factor, scale_factor, scale_factor, componentSpace=True, absolute=True)
                    success_count += 1
                except:
                    continue
        
        if success_count > 0:
            self._show_top_message(f"Scaled {success_count} faces to {self.reference_area:.3f}")
        else:
            self._show_error_message("Failed to scale faces")
        
        return success_count > 0
    
    def _clear_reference(self, *args):
        """Clear stored reference."""
        self.reference_length = None
        self.reference_area = None
        self.reference_type = None
        
        cmds.text(
            self.ref_text,
            edit=True,
            label="No Reference Set",
            backgroundColor=self.colors['text_muted']
        )
        
        self._show_top_message("Reference cleared")
    
    def show(self):
        """Display the compact tool."""
        self.create_ui()


def show_ui():
    """
    Show the compact Size Matcher Tool.
    
    Returns:
        CompactSizeMatcherTool: The tool instance
    """
    global compact_size_matcher_v4
    try:
        compact_size_matcher_v4.show()
    except:
        compact_size_matcher_v4 = CompactSizeMatcherTool()
        compact_size_matcher_v4.show()
    
    return compact_size_matcher_v4


# Auto-executable line
if __name__ == "__main__":
    show_ui()

# ── Callable entry point ──────────────────────────────────────────────────
show = show_ui  # alias — call: import ab_sizeMatcher_v01; ab_sizeMatcher_v01.show()
