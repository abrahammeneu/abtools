#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_edgeNavigator_v01.py  (was ab_EdgeNavigator)
"""
Edge Navigator
==============

Navigate along edge loops and rings with directional control.

This tool allows you to move, grow, shrink, and add to edge selections
along loops (vertex-connected paths) and rings (face-connected paths).

Usage:
    Run the script in Maya's Script Editor or save as .py file and import.

Requirements:
    * Maya 2017+ (for PySide2 support)
    * PySide2 (included with Maya)

Examples:
    .. code-block:: python
        
        import edge_navigator
        edge_navigator.show_ui()

Notes:
    Script created by ameneu and Claude Opus 4.5
    Date: 2025-12-31
    Version: n02_001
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
import maya.api.OpenMaya as om
from maya import mel
import re


def maya_main_window():
    """
    Returns the Maya main window as a QtWidgets.QWidget.
    
    Returns:
        QtWidgets.QWidget: Maya main window widget
    """
    ptr = omui.MQtUtil.mainWindow()
    return wrapInstance(int(ptr), QtWidgets.QWidget)


def show_viewport_message(message, duration=2000):
    """
    Show temporary message in Maya viewport at bottom.
    
    Args:
        message (str): Message to display
        duration (int): Duration in milliseconds (default: 2000)
    """
    try:
        cmds.inViewMessage(amg=message, pos='botCenter', fade=True, fst=duration, fontSize=14)
    except:
        print(f"Edge Navigator: {message}")


class EdgeNavigatorCore:
    """
    Core functionality for edge navigation operations.
    
    This class handles the topology-aware navigation along edge loops and rings.
    """
    
    @staticmethod
    def get_selected_edges():
        """
        Get currently selected edges.
        
        Returns:
            list: List of edge components in format ['mesh.e[idx]', ...]
        """
        sel = cmds.ls(selection=True, flatten=True)
        if not sel:
            return []
        
        # Convert selection to edges
        edges = cmds.filterExpand(sel, selectionMask=32, expand=True)
        return edges if edges else []
    
    @staticmethod
    def parse_edge_component(edge_str):
        """
        Parse edge component string to get mesh name and edge index.
        
        Args:
            edge_str (str): Edge component string like 'pCube1.e[5]'
            
        Returns:
            tuple: (mesh_name, edge_index) or (None, None) if invalid
        """
        match = re.match(r'(.+)\.e\[(\d+)\]', edge_str)
        if match:
            return match.group(1), int(match.group(2))
        return None, None
    
    @staticmethod
    def get_edge_vertices(mesh, edge_idx):
        """
        Get vertex indices for an edge.
        
        Args:
            mesh (str): Mesh name
            edge_idx (int): Edge index
            
        Returns:
            tuple: (vtx1_idx, vtx2_idx)
        """
        edge_info = cmds.polyInfo(f'{mesh}.e[{edge_idx}]', edgeToVertex=True)
        if edge_info:
            parts = edge_info[0].split()
            return int(parts[2]), int(parts[3])
        return None, None
    
    @staticmethod
    def get_edge_faces(mesh, edge_idx):
        """
        Get face indices connected to an edge.
        
        Args:
            mesh (str): Mesh name
            edge_idx (int): Edge index
            
        Returns:
            list: List of face indices
        """
        edge_info = cmds.polyInfo(f'{mesh}.e[{edge_idx}]', edgeToFace=True)
        if edge_info:
            parts = edge_info[0].split()
            faces = []
            for i in range(2, len(parts)):
                try:
                    faces.append(int(parts[i]))
                except ValueError:
                    pass
            return faces
        return []
    
    @staticmethod
    def get_vertex_edges(mesh, vtx_idx):
        """
        Get edges connected to a vertex.
        
        Args:
            mesh (str): Mesh name
            vtx_idx (int): Vertex index
            
        Returns:
            list: List of edge indices
        """
        vtx_info = cmds.polyInfo(f'{mesh}.vtx[{vtx_idx}]', vertexToEdge=True)
        if vtx_info:
            parts = vtx_info[0].split()
            edges = []
            for i in range(2, len(parts)):
                try:
                    edges.append(int(parts[i]))
                except ValueError:
                    pass
            return edges
        return []
    
    @staticmethod
    def get_face_edges(mesh, face_idx):
        """
        Get edges of a face.
        
        Args:
            mesh (str): Mesh name
            face_idx (int): Face index
            
        Returns:
            list: List of edge indices
        """
        face_info = cmds.polyInfo(f'{mesh}.f[{face_idx}]', faceToEdge=True)
        if face_info:
            parts = face_info[0].split()
            edges = []
            for i in range(2, len(parts)):
                try:
                    edges.append(int(parts[i]))
                except ValueError:
                    pass
            return edges
        return []
    
    @classmethod
    def find_next_loop_edges(cls, mesh, edge_idx, direction="next"):
        """
        Find the next edge(s) in an edge loop.
        
        Edge loops follow edges connected by vertices with valency 4.
        The next edge in loop is the one "opposite" across each vertex.
        
        Args:
            mesh (str): Mesh name
            edge_idx (int): Current edge index
            direction (str): 'next' or 'prev' for direction
            
        Returns:
            list: List of candidate next edge indices
        """
        vtx1, vtx2 = cls.get_edge_vertices(mesh, edge_idx)
        if vtx1 is None:
            return []
        
        candidates = []
        
        # For each vertex of the current edge
        vertices = [vtx2, vtx1] if direction == "next" else [vtx1, vtx2]
        
        for vtx in vertices:
            vtx_edges = cls.get_vertex_edges(mesh, vtx)
            
            # Only valid for vertices with valency 4 (loop-compatible)
            if len(vtx_edges) == 4:
                # Find the opposite edge (index + 2 in the cyclic order)
                try:
                    current_pos = vtx_edges.index(edge_idx)
                    opposite_pos = (current_pos + 2) % 4
                    opposite_edge = vtx_edges[opposite_pos]
                    if opposite_edge != edge_idx:
                        candidates.append(opposite_edge)
                        break  # Take first valid candidate
                except (ValueError, IndexError):
                    pass
            else:
                # For non-4-valency vertices, try to find continuing edge
                # by checking edge alignment
                for other_edge in vtx_edges:
                    if other_edge != edge_idx:
                        # Get the other vertex of this edge
                        ov1, ov2 = cls.get_edge_vertices(mesh, other_edge)
                        if ov1 is None:
                            continue
                        other_vtx = ov2 if ov1 == vtx else ov1
                        
                        # Check if this edge shares no faces with current edge
                        # (characteristic of loop continuation at boundary)
                        curr_faces = set(cls.get_edge_faces(mesh, edge_idx))
                        other_faces = set(cls.get_edge_faces(mesh, other_edge))
                        
                        if not curr_faces.intersection(other_faces):
                            candidates.append(other_edge)
                            break
        
        return candidates
    
    @classmethod
    def find_next_ring_edges(cls, mesh, edge_idx, direction="next"):
        """
        Find the next edge(s) in an edge ring.
        
        Edge rings follow edges across quad faces - the opposite edge
        of each connected quad face.
        
        Args:
            mesh (str): Mesh name
            edge_idx (int): Current edge index
            direction (str): 'next' or 'prev' for direction
            
        Returns:
            list: List of candidate next edge indices
        """
        faces = cls.get_edge_faces(mesh, edge_idx)
        if not faces:
            return []
        
        vtx1, vtx2 = cls.get_edge_vertices(mesh, edge_idx)
        if vtx1 is None:
            return []
        
        current_verts = {vtx1, vtx2}
        candidates = []
        
        # For each face, find the opposite edge (for quads)
        for face_idx in faces:
            face_edges = cls.get_face_edges(mesh, face_idx)
            
            # Only works reliably on quads
            if len(face_edges) == 4:
                # Find opposite edge (one that shares no vertices)
                for fe in face_edges:
                    if fe == edge_idx:
                        continue
                    fe_v1, fe_v2 = cls.get_edge_vertices(mesh, fe)
                    if fe_v1 is None:
                        continue
                    fe_verts = {fe_v1, fe_v2}
                    
                    # Opposite edge shares no vertices
                    if not current_verts.intersection(fe_verts):
                        candidates.append(fe)
                        break
        
        # Return based on direction - use position heuristic
        if len(candidates) == 2 and direction in ["next", "prev"]:
            # Use edge center X position to determine direction
            centers = []
            for c in candidates:
                cv1, cv2 = cls.get_edge_vertices(mesh, c)
                p1 = cmds.xform(f'{mesh}.vtx[{cv1}]', q=True, t=True, ws=True)
                p2 = cmds.xform(f'{mesh}.vtx[{cv2}]', q=True, t=True, ws=True)
                center = [(p1[i] + p2[i]) / 2.0 for i in range(3)]
                centers.append(center)
            
            # Sort by X, then Y, then Z
            if centers[0][0] > centers[1][0]:
                return [candidates[0]] if direction == "next" else [candidates[1]]
            elif centers[0][0] < centers[1][0]:
                return [candidates[1]] if direction == "next" else [candidates[0]]
            elif centers[0][1] > centers[1][1]:
                return [candidates[0]] if direction == "next" else [candidates[1]]
            else:
                return [candidates[1]] if direction == "next" else [candidates[0]]
        
        return candidates[:1] if candidates else []
    
    @classmethod
    def navigate_loop(cls, direction="next"):
        """
        Navigate selection along edge loop.
        
        Args:
            direction (str): 'next' or 'prev'
        """
        edges = cls.get_selected_edges()
        if not edges:
            show_viewport_message("Select edges first")
            return
        
        new_selection = []
        
        for edge in edges:
            mesh, edge_idx = cls.parse_edge_component(edge)
            if mesh is None:
                continue
            
            next_edges = cls.find_next_loop_edges(mesh, edge_idx, direction)
            for ne in next_edges:
                new_selection.append(f'{mesh}.e[{ne}]')
        
        if new_selection:
            cmds.select(new_selection, replace=True)
            show_viewport_message(f"Moved {direction} in loop")
        else:
            show_viewport_message("End of loop reached")
    
    @classmethod
    def navigate_ring(cls, direction="next"):
        """
        Navigate selection along edge ring.
        
        Args:
            direction (str): 'next' or 'prev'
        """
        edges = cls.get_selected_edges()
        if not edges:
            show_viewport_message("Select edges first")
            return
        
        new_selection = []
        
        for edge in edges:
            mesh, edge_idx = cls.parse_edge_component(edge)
            if mesh is None:
                continue
            
            next_edges = cls.find_next_ring_edges(mesh, edge_idx, direction)
            for ne in next_edges:
                new_selection.append(f'{mesh}.e[{ne}]')
        
        if new_selection:
            cmds.select(new_selection, replace=True)
            show_viewport_message(f"Moved {direction} in ring")
        else:
            show_viewport_message("End of ring reached")
    
    @classmethod
    def add_loop(cls, direction="next"):
        """
        Add next edge in loop to selection.
        
        Args:
            direction (str): 'next' or 'prev'
        """
        edges = cls.get_selected_edges()
        if not edges:
            show_viewport_message("Select edges first")
            return
        
        # Find edges to add
        to_add = []
        
        for edge in edges:
            mesh, edge_idx = cls.parse_edge_component(edge)
            if mesh is None:
                continue
            
            next_edges = cls.find_next_loop_edges(mesh, edge_idx, direction)
            for ne in next_edges:
                edge_str = f'{mesh}.e[{ne}]'
                if edge_str not in edges and edge_str not in to_add:
                    to_add.append(edge_str)
        
        if to_add:
            cmds.select(to_add, add=True)
            show_viewport_message(f"Added {len(to_add)} edge(s) to loop")
        else:
            show_viewport_message("No edges to add")
    
    @classmethod
    def add_ring(cls, direction="next"):
        """
        Add next edge in ring to selection.
        
        Args:
            direction (str): 'next' or 'prev'
        """
        edges = cls.get_selected_edges()
        if not edges:
            show_viewport_message("Select edges first")
            return
        
        # Find edges to add
        to_add = []
        
        for edge in edges:
            mesh, edge_idx = cls.parse_edge_component(edge)
            if mesh is None:
                continue
            
            next_edges = cls.find_next_ring_edges(mesh, edge_idx, direction)
            for ne in next_edges:
                edge_str = f'{mesh}.e[{ne}]'
                if edge_str not in edges and edge_str not in to_add:
                    to_add.append(edge_str)
        
        if to_add:
            cmds.select(to_add, add=True)
            show_viewport_message(f"Added {len(to_add)} edge(s) to ring")
        else:
            show_viewport_message("No edges to add")
    
    @classmethod
    def grow_loop(cls):
        """Grow selection along edge loop in both directions."""
        edges = cls.get_selected_edges()
        if not edges:
            show_viewport_message("Select edges first")
            return
        
        to_add = set()
        
        for edge in edges:
            mesh, edge_idx = cls.parse_edge_component(edge)
            if mesh is None:
                continue
            
            # Add edges in both directions
            for direction in ["next", "prev"]:
                next_edges = cls.find_next_loop_edges(mesh, edge_idx, direction)
                for ne in next_edges:
                    edge_str = f'{mesh}.e[{ne}]'
                    if edge_str not in edges:
                        to_add.add(edge_str)
        
        if to_add:
            cmds.select(list(to_add), add=True)
            show_viewport_message(f"Grew loop by {len(to_add)} edge(s)")
        else:
            show_viewport_message("Cannot grow further")
    
    @classmethod
    def shrink_loop(cls):
        """Shrink selection along edge loop from ends."""
        edges = cls.get_selected_edges()
        if not edges or len(edges) < 2:
            show_viewport_message("Need 2+ edges to shrink")
            return
        
        # Find end edges (edges that only connect to one other selected edge)
        edges_set = set(edges)
        to_remove = []
        
        for edge in edges:
            mesh, edge_idx = cls.parse_edge_component(edge)
            if mesh is None:
                continue
            
            connected_count = 0
            for direction in ["next", "prev"]:
                next_edges = cls.find_next_loop_edges(mesh, edge_idx, direction)
                for ne in next_edges:
                    if f'{mesh}.e[{ne}]' in edges_set:
                        connected_count += 1
            
            # End edge only connects to one other selected edge
            if connected_count <= 1:
                to_remove.append(edge)
        
        if to_remove and len(edges) - len(to_remove) >= 1:
            cmds.select(to_remove, deselect=True)
            show_viewport_message(f"Shrunk loop by {len(to_remove)} edge(s)")
        else:
            show_viewport_message("Cannot shrink further")
    
    @classmethod
    def grow_ring(cls):
        """Grow selection along edge ring in both directions."""
        edges = cls.get_selected_edges()
        if not edges:
            show_viewport_message("Select edges first")
            return
        
        to_add = set()
        
        for edge in edges:
            mesh, edge_idx = cls.parse_edge_component(edge)
            if mesh is None:
                continue
            
            # Add edges in both directions
            for direction in ["next", "prev"]:
                next_edges = cls.find_next_ring_edges(mesh, edge_idx, direction)
                for ne in next_edges:
                    edge_str = f'{mesh}.e[{ne}]'
                    if edge_str not in edges:
                        to_add.add(edge_str)
        
        if to_add:
            cmds.select(list(to_add), add=True)
            show_viewport_message(f"Grew ring by {len(to_add)} edge(s)")
        else:
            show_viewport_message("Cannot grow further")
    
    @classmethod
    def shrink_ring(cls):
        """Shrink selection along edge ring from ends."""
        edges = cls.get_selected_edges()
        if not edges or len(edges) < 2:
            show_viewport_message("Need 2+ edges to shrink")
            return
        
        # Find end edges (edges that only connect to one other selected edge in ring)
        edges_set = set(edges)
        to_remove = []
        
        for edge in edges:
            mesh, edge_idx = cls.parse_edge_component(edge)
            if mesh is None:
                continue
            
            connected_count = 0
            for direction in ["next", "prev"]:
                next_edges = cls.find_next_ring_edges(mesh, edge_idx, direction)
                for ne in next_edges:
                    if f'{mesh}.e[{ne}]' in edges_set:
                        connected_count += 1
            
            # End edge only connects to one other selected edge
            if connected_count <= 1:
                to_remove.append(edge)
        
        if to_remove and len(edges) - len(to_remove) >= 1:
            cmds.select(to_remove, deselect=True)
            show_viewport_message(f"Shrunk ring by {len(to_remove)} edge(s)")
        else:
            show_viewport_message("Cannot shrink further")
    
    @staticmethod
    def select_full_loop():
        """Select the full edge loop from current selection."""
        edges = EdgeNavigatorCore.get_selected_edges()
        if not edges:
            show_viewport_message("Select an edge first")
            return
        
        mesh, edge_idx = EdgeNavigatorCore.parse_edge_component(edges[0])
        if mesh:
            cmds.polySelect(mesh, edgeLoop=edge_idx, replace=True)
            show_viewport_message("Selected full loop")
    
    @staticmethod
    def is_boundary_edge(mesh, edge_idx):
        """Check if edge is on boundary (only 1 face)."""
        faces = EdgeNavigatorCore.get_edge_faces(mesh, edge_idx)
        return len(faces) == 1
    
    @classmethod
    def get_opposite_boundary_edge(cls, mesh, current_edge, vertex):
        """
        Get the opposite boundary edge at a vertex.
        Stops at corners (valence > 3 or same-quad edges).
        """
        vert_edges = cls.get_vertex_edges(mesh, vertex)
        valence = len(vert_edges)
        
        # Find all boundary edges at this vertex
        boundary_edges = [e for e in vert_edges if cls.is_boundary_edge(mesh, e)]
        
        # Need exactly 2 boundary edges to continue
        if len(boundary_edges) != 2:
            return -1
        
        # Corner check 1: Valence > 3 means junction
        if valence > 3:
            return -1
        
        # Get the other boundary edge
        other_edge = boundary_edges[0] if boundary_edges[1] == current_edge else boundary_edges[1]
        
        # Corner check 2: If both edges share a face, it's a 90° corner
        current_faces = set(cls.get_edge_faces(mesh, current_edge))
        other_faces = set(cls.get_edge_faces(mesh, other_edge))
        if current_faces.intersection(other_faces):
            return -1
        
        return other_edge
    
    @classmethod
    def walk_boundary_loop(cls, mesh, start_edge, start_vertex):
        """Walk boundary edge loop in one direction, stopping at corners."""
        edges = []
        current_edge = start_edge
        current_vertex = start_vertex
        visited = {start_edge}
        
        while True:
            next_edge = cls.get_opposite_boundary_edge(mesh, current_edge, current_vertex)
            
            if next_edge == -1 or next_edge in visited:
                break
            
            edges.append(next_edge)
            visited.add(next_edge)
            
            # Move to next vertex
            edge_verts = cls.get_edge_vertices(mesh, next_edge)
            if edge_verts[0] is None:
                break
            current_vertex = edge_verts[0] if edge_verts[1] == current_vertex else edge_verts[1]
            current_edge = next_edge
        
        return edges
    
    @classmethod
    def select_boundary_loop_with_corners(cls):
        """
        Select edge loop with corner detection for boundary edges.
        Stops at direction changes (corners) on boundary.
        Interior edges use Maya native full loop.
        Works with multiple selected edges.
        """
        edges = cls.get_selected_edges()
        if not edges:
            show_viewport_message("Select edge(s) first")
            return
        
        all_loop_edges = set()
        boundary_count = 0
        interior_count = 0
        
        # Group edges by mesh
        edges_by_mesh = {}
        for edge in edges:
            mesh, edge_idx = cls.parse_edge_component(edge)
            if mesh is not None:
                if mesh not in edges_by_mesh:
                    edges_by_mesh[mesh] = []
                edges_by_mesh[mesh].append(edge_idx)
        
        # Process each mesh
        for mesh, edge_indices in edges_by_mesh.items():
            for start_edge in edge_indices:
                is_boundary = cls.is_boundary_edge(mesh, start_edge)
                
                if not is_boundary:
                    # Use Maya native for interior edges - get loop edges
                    interior_count += 1
                    # Store current selection
                    cmds.polySelect(mesh, edgeLoop=start_edge, replace=True)
                    interior_edges = cmds.ls(selection=True, flatten=True) or []
                    all_loop_edges.update(interior_edges)
                else:
                    # Boundary edge - use corner-aware algorithm
                    boundary_count += 1
                    loop_edges = {start_edge}
                    vtx1, vtx2 = cls.get_edge_vertices(mesh, start_edge)
                    
                    if vtx1 is not None and vtx2 is not None:
                        # Walk in both directions
                        forward = cls.walk_boundary_loop(mesh, start_edge, vtx1)
                        backward = cls.walk_boundary_loop(mesh, start_edge, vtx2)
                        loop_edges.update(forward)
                        loop_edges.update(backward)
                    
                    # Convert to edge names
                    edge_names = [f"{mesh}.e[{e}]" for e in loop_edges]
                    all_loop_edges.update(edge_names)
        
        # Select all collected edges
        if all_loop_edges:
            cmds.select(list(all_loop_edges), replace=True)
            total = len(all_loop_edges)
            if boundary_count > 0 and interior_count > 0:
                show_viewport_message(f"Selected {total} edges ({boundary_count} boundary loops, {interior_count} interior loops)")
            elif boundary_count > 0:
                show_viewport_message(f"Selected boundary loop ({total} edges, stops at corners)")
            else:
                show_viewport_message(f"Selected full loop ({total} edges)")
        else:
            show_viewport_message("No valid edges found")
    
    @staticmethod
    def select_full_ring():
        """Select the full edge ring from current selection."""
        edges = EdgeNavigatorCore.get_selected_edges()
        if not edges:
            show_viewport_message("Select an edge first")
            return
        
        mesh, edge_idx = EdgeNavigatorCore.parse_edge_component(edges[0])
        if mesh:
            cmds.polySelect(mesh, edgeRing=edge_idx, replace=True)
            show_viewport_message("Selected full ring")


class EdgeNavigatorUI(_AbClickAway, QtWidgets.QWidget):
    """
    Edge Navigator UI - Navigate along edge loops and rings.
    
    This tool provides intuitive controls for navigating, growing,
    and shrinking edge selections along loops and rings.
    """
    
    def __init__(self, parent=None):
        """Initialize the Edge Navigator UI."""
        super(EdgeNavigatorUI, self).__init__(parent or maya_main_window())
        
        # Window properties
        self.window_title = "Edge Navigator"
        self.setWindowTitle(self.window_title)
        self.setWindowFlags(QtCore.Qt.FramelessWindowHint | QtCore.Qt.Window)
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        
        # Drag functionality
        self._drag_pos = None
        self.setFixedSize(280, 680)
        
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
            'text_muted': '#888888',
            'loop_color': '#4D99E6',      # Blue for loops
            'ring_color': '#E6994D'       # Orange for rings
        }
        
        # Font size
        self.base_font_size = 12
        
        # Size Matcher storage
        self.reference_length = None
        self.reference_area = None
        self.reference_type = None
        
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
                font-size: {self.base_font_size + 2}px; 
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
                font-size: {self.base_font_size + 2}px;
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
        """Create the main content with loop and ring controls."""
        # Info label
        info_label = QtWidgets.QLabel("Navigate edge loops and rings")
        info_label.setStyleSheet(f"""
            QLabel {{
                font-size: {self.base_font_size - 1}px;
                color: {self.colors['text_muted']};
            }}
        """)
        info_label.setAlignment(QtCore.Qt.AlignCenter)
        parent_layout.addWidget(info_label)
        
        # Main frame with two columns
        content_frame = QtWidgets.QFrame()
        content_layout = QtWidgets.QHBoxLayout(content_frame)
        content_layout.setContentsMargins(4, 4, 4, 4)
        content_layout.setSpacing(6)
        
        # Loops column (Blue)
        loops_widget = self._create_loops_column()
        content_layout.addWidget(loops_widget)
        
        # Rings column (Orange)
        rings_widget = self._create_rings_column()
        content_layout.addWidget(rings_widget)
        
        parent_layout.addWidget(content_frame)
        
        # Extra Tools section
        self._create_extra_tools_section(parent_layout)
        
        # Edges Display section
        self._create_edges_display_section(parent_layout)
        
        # Bottom buttons
        self._create_bottom_buttons(parent_layout)
    
    def _create_loops_column(self):
        """Create the Loops control column."""
        loops_frame = QtWidgets.QFrame()
        loops_frame.setStyleSheet(f"""
            QFrame {{
                background-color: {self.colors['bg_secondary']};
                border: 2px solid {self.colors['loop_color']};
                border-radius: 6px;
            }}
        """)
        
        loops_layout = QtWidgets.QVBoxLayout(loops_frame)
        loops_layout.setContentsMargins(6, 6, 6, 6)
        loops_layout.setSpacing(4)
        
        # Title
        title = QtWidgets.QLabel("LOOPS")
        title.setStyleSheet(f"""
            QLabel {{
                font-weight: bold;
                font-size: {self.base_font_size}px;
                color: {self.colors['loop_color']};
                padding: 2px;
            }}
        """)
        title.setAlignment(QtCore.Qt.AlignCenter)
        loops_layout.addWidget(title)
        
        # Move buttons
        move_layout = QtWidgets.QHBoxLayout()
        move_layout.setSpacing(2)
        
        move_prev = self._create_colored_button("◄", self.colors['loop_color'])
        move_prev.clicked.connect(lambda: EdgeNavigatorCore.navigate_loop("prev"))
        move_prev.setToolTip("Move to previous loop edge")
        
        move_next = self._create_colored_button("►", self.colors['loop_color'])
        move_next.clicked.connect(lambda: EdgeNavigatorCore.navigate_loop("next"))
        move_next.setToolTip("Move to next loop edge")
        
        move_layout.addWidget(move_prev)
        move_layout.addWidget(move_next)
        loops_layout.addLayout(move_layout)
        
        # Add buttons
        add_layout = QtWidgets.QHBoxLayout()
        add_layout.setSpacing(2)
        
        add_prev = self._create_colored_button("+◄", self.colors['loop_color'])
        add_prev.clicked.connect(lambda: EdgeNavigatorCore.add_loop("prev"))
        add_prev.setToolTip("Add previous loop edge to selection")
        
        add_next = self._create_colored_button("►+", self.colors['loop_color'])
        add_next.clicked.connect(lambda: EdgeNavigatorCore.add_loop("next"))
        add_next.setToolTip("Add next loop edge to selection")
        
        add_layout.addWidget(add_prev)
        add_layout.addWidget(add_next)
        loops_layout.addLayout(add_layout)
        
        # Grow/Shrink buttons
        gs_layout = QtWidgets.QHBoxLayout()
        gs_layout.setSpacing(2)
        
        grow = self._create_colored_button("Grow", self.colors['loop_color'])
        grow.clicked.connect(EdgeNavigatorCore.grow_loop)
        grow.setToolTip("Grow selection along loop")
        
        shrink = self._create_colored_button("Shrink", self.colors['loop_color'])
        shrink.clicked.connect(EdgeNavigatorCore.shrink_loop)
        shrink.setToolTip("Shrink selection along loop")
        
        gs_layout.addWidget(grow)
        gs_layout.addWidget(shrink)
        loops_layout.addLayout(gs_layout)
        
        # Select full loop
        select_full = self._create_colored_button("Select All", self.colors['loop_color'])
        select_full.clicked.connect(EdgeNavigatorCore.select_full_loop)
        select_full.setToolTip("Select entire edge loop")
        loops_layout.addWidget(select_full)
        
        return loops_frame
    
    def _create_rings_column(self):
        """Create the Rings control column."""
        rings_frame = QtWidgets.QFrame()
        rings_frame.setStyleSheet(f"""
            QFrame {{
                background-color: {self.colors['bg_secondary']};
                border: 2px solid {self.colors['ring_color']};
                border-radius: 6px;
            }}
        """)
        
        rings_layout = QtWidgets.QVBoxLayout(rings_frame)
        rings_layout.setContentsMargins(6, 6, 6, 6)
        rings_layout.setSpacing(4)
        
        # Title
        title = QtWidgets.QLabel("RINGS")
        title.setStyleSheet(f"""
            QLabel {{
                font-weight: bold;
                font-size: {self.base_font_size}px;
                color: {self.colors['ring_color']};
                padding: 2px;
            }}
        """)
        title.setAlignment(QtCore.Qt.AlignCenter)
        rings_layout.addWidget(title)
        
        # Move buttons
        move_layout = QtWidgets.QHBoxLayout()
        move_layout.setSpacing(2)
        
        move_prev = self._create_colored_button("◄", self.colors['ring_color'])
        move_prev.clicked.connect(lambda: EdgeNavigatorCore.navigate_ring("prev"))
        move_prev.setToolTip("Move to previous ring edge")
        
        move_next = self._create_colored_button("►", self.colors['ring_color'])
        move_next.clicked.connect(lambda: EdgeNavigatorCore.navigate_ring("next"))
        move_next.setToolTip("Move to next ring edge")
        
        move_layout.addWidget(move_prev)
        move_layout.addWidget(move_next)
        rings_layout.addLayout(move_layout)
        
        # Add buttons
        add_layout = QtWidgets.QHBoxLayout()
        add_layout.setSpacing(2)
        
        add_prev = self._create_colored_button("+◄", self.colors['ring_color'])
        add_prev.clicked.connect(lambda: EdgeNavigatorCore.add_ring("prev"))
        add_prev.setToolTip("Add previous ring edge to selection")
        
        add_next = self._create_colored_button("►+", self.colors['ring_color'])
        add_next.clicked.connect(lambda: EdgeNavigatorCore.add_ring("next"))
        add_next.setToolTip("Add next ring edge to selection")
        
        add_layout.addWidget(add_prev)
        add_layout.addWidget(add_next)
        rings_layout.addLayout(add_layout)
        
        # Grow/Shrink buttons
        gs_layout = QtWidgets.QHBoxLayout()
        gs_layout.setSpacing(2)
        
        grow = self._create_colored_button("Grow", self.colors['ring_color'])
        grow.clicked.connect(EdgeNavigatorCore.grow_ring)
        grow.setToolTip("Grow selection along ring")
        
        shrink = self._create_colored_button("Shrink", self.colors['ring_color'])
        shrink.clicked.connect(EdgeNavigatorCore.shrink_ring)
        shrink.setToolTip("Shrink selection along ring")
        
        gs_layout.addWidget(grow)
        gs_layout.addWidget(shrink)
        rings_layout.addLayout(gs_layout)
        
        # Select full ring
        select_full = self._create_colored_button("Select All", self.colors['ring_color'])
        select_full.clicked.connect(EdgeNavigatorCore.select_full_ring)
        select_full.setToolTip("Select entire edge ring")
        rings_layout.addWidget(select_full)
        
        return rings_frame
    
    def _create_extra_tools_section(self, parent_layout):
        """Create the Extra Tools section with Boundary Loop and Size Matcher."""
        # Section frame
        extra_frame = QtWidgets.QFrame()
        extra_frame.setStyleSheet(f"""
            QFrame {{
                background-color: {self.colors['bg_secondary']};
                border: 2px solid {self.colors['success']};
                border-radius: 6px;
            }}
        """)
        
        extra_layout = QtWidgets.QVBoxLayout(extra_frame)
        extra_layout.setContentsMargins(6, 6, 6, 6)
        extra_layout.setSpacing(4)
        
        # Title
        title = QtWidgets.QLabel("EXTRA TOOLS")
        title.setStyleSheet(f"""
            QLabel {{
                font-weight: bold;
                font-size: {self.base_font_size}px;
                color: {self.colors['success']};
                padding: 2px;
            }}
        """)
        title.setAlignment(QtCore.Qt.AlignCenter)
        extra_layout.addWidget(title)
        
        # Boundary loop button
        boundary_btn = self._create_colored_button("Boundary Loop (Stops at Corners)", self.colors['success'])
        boundary_btn.clicked.connect(EdgeNavigatorCore.select_boundary_loop_with_corners)
        boundary_btn.setToolTip("Select boundary edges until direction changes")
        extra_layout.addWidget(boundary_btn)
        
        # Separator
        sep = QtWidgets.QFrame()
        sep.setFrameShape(QtWidgets.QFrame.HLine)
        sep.setStyleSheet(f"background-color: {self.colors['text_muted']};")
        sep.setFixedHeight(1)
        extra_layout.addWidget(sep)
        
        # Size Matcher subtitle
        size_title = QtWidgets.QLabel("Size Matcher")
        size_title.setStyleSheet(f"""
            QLabel {{
                font-weight: bold;
                font-size: {self.base_font_size - 1}px;
                color: {self.colors['text']};
                padding: 2px;
            }}
        """)
        extra_layout.addWidget(size_title)
        
        # Reference display
        self.size_ref_label = QtWidgets.QLabel("No Reference")
        self.size_ref_label.setAlignment(QtCore.Qt.AlignCenter)
        self.size_ref_label.setStyleSheet(f"""
            QLabel {{
                background-color: {self.colors['bg_primary']};
                border-radius: 3px;
                padding: 3px;
                font-size: {self.base_font_size - 1}px;
                color: {self.colors['text_muted']};
            }}
        """)
        extra_layout.addWidget(self.size_ref_label)
        
        # GET/SET buttons row
        size_btn_row = QtWidgets.QHBoxLayout()
        size_btn_row.setSpacing(4)
        
        get_btn = QtWidgets.QPushButton("GET")
        get_btn.setFixedHeight(24)
        get_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['accent']};
                color: white;
                border-radius: 4px;
                font-weight: bold;
                font-size: {self.base_font_size - 1}px;
            }}
            QPushButton:hover {{
                background-color: {self.colors['accent_hover']};
            }}
        """)
        get_btn.setToolTip("Store size from selected edge or face")
        get_btn.clicked.connect(self._size_matcher_get)
        
        set_btn = QtWidgets.QPushButton("SET")
        set_btn.setFixedHeight(24)
        set_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['success']};
                color: white;
                border-radius: 4px;
                font-weight: bold;
                font-size: {self.base_font_size - 1}px;
            }}
            QPushButton:hover {{
                background-color: #3DBD73;
            }}
        """)
        set_btn.setToolTip("Apply reference size to selected edges or faces")
        set_btn.clicked.connect(self._size_matcher_set)
        
        clear_btn = QtWidgets.QPushButton("CLR")
        clear_btn.setFixedHeight(24)
        clear_btn.setFixedWidth(40)
        clear_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['warning']};
                color: white;
                border-radius: 4px;
                font-weight: bold;
                font-size: {self.base_font_size - 1}px;
            }}
            QPushButton:hover {{
                background-color: #F2B860;
            }}
        """)
        clear_btn.setToolTip("Clear stored reference")
        clear_btn.clicked.connect(self._size_matcher_clear)
        
        size_btn_row.addWidget(get_btn)
        size_btn_row.addWidget(set_btn)
        size_btn_row.addWidget(clear_btn)
        extra_layout.addLayout(size_btn_row)
        
        parent_layout.addWidget(extra_frame)
    
    def _create_edges_display_section(self, parent_layout):
        """Create the Edges Display section."""
        # Section frame with orange border
        display_frame = QtWidgets.QFrame()
        display_frame.setStyleSheet(f"""
            QFrame {{
                background-color: {self.colors['bg_secondary']};
                border: 2px solid {self.colors['warning']};
                border-radius: 6px;
            }}
        """)
        
        display_layout = QtWidgets.QVBoxLayout(display_frame)
        display_layout.setContentsMargins(6, 6, 6, 6)
        display_layout.setSpacing(4)
        
        # Title
        title = QtWidgets.QLabel("EDGES DISPLAY")
        title.setStyleSheet(f"""
            QLabel {{
                font-weight: bold;
                font-size: {self.base_font_size}px;
                color: {self.colors['warning']};
                padding: 2px;
            }}
        """)
        title.setAlignment(QtCore.Qt.AlignCenter)
        display_layout.addWidget(title)
        
        # Edges radio buttons - Single row with 3 options
        edges_row = QtWidgets.QHBoxLayout()
        edges_row.setSpacing(4)
        
        self.edge_standard = QtWidgets.QRadioButton("Standard")
        self.edge_standard.setChecked(True)
        self.edge_standard.toggled.connect(lambda checked: self._set_edge_display("standard") if checked else None)
        
        self.edge_softhard = QtWidgets.QRadioButton("Soft/Hard")
        self.edge_softhard.toggled.connect(lambda checked: self._set_edge_display("softhard") if checked else None)
        
        self.edge_hard = QtWidgets.QRadioButton("Hard")
        self.edge_hard.toggled.connect(lambda checked: self._set_edge_display("hard") if checked else None)
        
        edges_row.addWidget(self.edge_standard)
        edges_row.addWidget(self.edge_softhard)
        edges_row.addWidget(self.edge_hard)
        display_layout.addLayout(edges_row)
        
        # Highlight checkboxes - Row 1
        highlight_row1 = QtWidgets.QHBoxLayout()
        highlight_row1.setSpacing(4)
        
        self.border_edges_cb = QtWidgets.QCheckBox("Border edges")
        self.border_edges_cb.toggled.connect(self._toggle_border_edges)
        
        self.texture_borders_cb = QtWidgets.QCheckBox("Texture borders")
        self.texture_borders_cb.toggled.connect(self._toggle_texture_borders)
        
        highlight_row1.addWidget(self.border_edges_cb)
        highlight_row1.addWidget(self.texture_borders_cb)
        display_layout.addLayout(highlight_row1)
        
        # Highlight checkbox - Row 2
        highlight_row2 = QtWidgets.QHBoxLayout()
        highlight_row2.setSpacing(4)
        
        self.crease_edges_cb = QtWidgets.QCheckBox("Crease edges")
        self.crease_edges_cb.toggled.connect(self._toggle_crease_edges)
        
        highlight_row2.addWidget(self.crease_edges_cb)
        highlight_row2.addStretch()
        display_layout.addLayout(highlight_row2)
        
        # Edge width slider (viewport wireframe line thickness)
        width_layout = QtWidgets.QHBoxLayout()
        width_layout.setSpacing(4)
        
        width_label = QtWidgets.QLabel("Edge width:")
        width_label.setStyleSheet(f"font-size: {self.base_font_size - 1}px;")
        width_label.setToolTip("Viewport wireframe/edge line thickness")
        
        self.edge_width_slider = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self.edge_width_slider.setMinimum(1)
        self.edge_width_slider.setMaximum(10)
        self.edge_width_slider.setValue(1)
        self.edge_width_slider.setStyleSheet(f"""
            QSlider::groove:horizontal {{
                height: 4px;
                background: {self.colors['bg_primary']};
                border-radius: 2px;
            }}
            QSlider::handle:horizontal {{
                background: {self.colors['warning']};
                border: 1px solid {self.colors['bg_secondary']};
                width: 12px;
                height: 12px;
                margin: -4px 0;
                border-radius: 6px;
            }}
        """)
        self.edge_width_slider.valueChanged.connect(self._set_edge_width)
        
        self.edge_width_value = QtWidgets.QLabel("1")
        self.edge_width_value.setFixedWidth(20)
        self.edge_width_value.setStyleSheet(f"font-size: {self.base_font_size - 1}px;")
        
        width_layout.addWidget(width_label)
        width_layout.addWidget(self.edge_width_slider)
        width_layout.addWidget(self.edge_width_value)
        display_layout.addLayout(width_layout)
        
        # Border width slider (border/crease/texture border thickness)
        border_width_layout = QtWidgets.QHBoxLayout()
        border_width_layout.setSpacing(4)
        
        border_width_label = QtWidgets.QLabel("Border width:")
        border_width_label.setStyleSheet(f"font-size: {self.base_font_size - 1}px;")
        border_width_label.setToolTip("Border/Crease/Texture border highlight thickness")
        
        self.border_width_slider = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self.border_width_slider.setMinimum(1)
        self.border_width_slider.setMaximum(10)
        self.border_width_slider.setValue(2)
        self.border_width_slider.setStyleSheet(f"""
            QSlider::groove:horizontal {{
                height: 4px;
                background: {self.colors['bg_primary']};
                border-radius: 2px;
            }}
            QSlider::handle:horizontal {{
                background: {self.colors['warning']};
                border: 1px solid {self.colors['bg_secondary']};
                width: 12px;
                height: 12px;
                margin: -4px 0;
                border-radius: 6px;
            }}
        """)
        self.border_width_slider.valueChanged.connect(self._set_border_width)
        
        self.border_width_value = QtWidgets.QLabel("2")
        self.border_width_value.setFixedWidth(20)
        self.border_width_value.setStyleSheet(f"font-size: {self.base_font_size - 1}px;")
        
        border_width_layout.addWidget(border_width_label)
        border_width_layout.addWidget(self.border_width_slider)
        border_width_layout.addWidget(self.border_width_value)
        display_layout.addLayout(border_width_layout)
        
        parent_layout.addWidget(display_frame)
    
    def _set_edge_display(self, mode):
        """Set edge display mode."""
        try:
            if mode == "standard":
                # Reset to standard - no soft/hard edge display
                cmds.polyOptions(gl=True, allEdges=True, softEdge=False, hardEdge=False)
                show_viewport_message("Edge display: Standard")
            elif mode == "softhard":
                # Show soft edges as dotted, hard as solid
                cmds.polyOptions(gl=True, allEdges=False, softEdge=True, hardEdge=False)
                show_viewport_message("Edge display: Soft/Hard")
            elif mode == "hard":
                # Only hard edges visible
                cmds.polyOptions(gl=True, allEdges=False, softEdge=False, hardEdge=True)
                show_viewport_message("Edge display: Hard only")
        except Exception as e:
            show_viewport_message(f"Error: {str(e)}")
    
    def _toggle_border_edges(self, checked):
        """Toggle border edge highlighting in viewport and UV Editor."""
        try:
            # Viewport border display
            cmds.polyOptions(gl=True, displayBorder=checked)
            
            # UV Editor shell/texture borders
            uv_panels = cmds.getPanel(scriptType='polyTexturePlacementPanel') or []
            for panel in uv_panels:
                try:
                    # Toggle UV texture border display
                    cmds.textureWindow(panel, edit=True, displayTextureBorder=checked)
                except:
                    pass
            
            state = "ON" if checked else "OFF"
            show_viewport_message(f"Border edges: {state}")
        except Exception as e:
            show_viewport_message(f"Error: {str(e)}")
    
    def _toggle_texture_borders(self, checked):
        """Toggle texture border highlighting in UV Editor and viewport."""
        try:
            # Get UV Editor panels
            uv_panels = cmds.getPanel(scriptType='polyTexturePlacementPanel') or []
            
            if uv_panels:
                for panel in uv_panels:
                    try:
                        # Set texture border display directly
                        cmds.textureWindow(
                            panel, 
                            edit=True, 
                            displayTextureBorder=checked,
                            textureBorder3dView=checked
                        )
                    except:
                        pass
            
            # Also set viewport texture border display
            cmds.polyOptions(gl=True, displayMapBorder=checked)
            
            state = "ON" if checked else "OFF"
            show_viewport_message(f"Texture borders: {state}")
        except Exception as e:
            show_viewport_message(f"Error: {str(e)}")
    
    def _toggle_crease_edges(self, checked):
        """Toggle crease edge highlighting."""
        try:
            cmds.polyOptions(gl=True, displayCreaseEdge=checked)
            state = "ON" if checked else "OFF"
            show_viewport_message(f"Crease edges: {state}")
        except Exception as e:
            show_viewport_message(f"Error: {str(e)}")
    
    def _set_edge_width(self, value):
        """Set viewport edge/wireframe line width."""
        try:
            self.edge_width_value.setText(str(value))
            # Get all visible model panels and set lineWidth
            panels = cmds.getPanel(type='modelPanel') or []
            for panel in panels:
                cmds.modelEditor(panel, edit=True, lineWidth=float(value))
        except Exception as e:
            show_viewport_message(f"Error: {str(e)}")
    
    def _set_border_width(self, value):
        """Set border/crease/texture border edge thickness in viewport and UV Editor."""
        try:
            self.border_width_value.setText(str(value))
            
            # sizeBorder controls border/highlight edge thickness in viewport
            cmds.polyOptions(gl=True, sizeBorder=float(value))
            
            # Also set UV Editor border width using textureWindow command
            uv_panels = cmds.getPanel(scriptType='polyTexturePlacementPanel') or []
            for panel in uv_panels:
                try:
                    # Set texture border width and enable 3D view sync
                    cmds.textureWindow(
                        panel, 
                        edit=True, 
                        textureBorderWidth=int(value),
                        textureBorder3dView=True
                    )
                except:
                    pass
        except Exception as e:
            show_viewport_message(f"Error: {str(e)}")
    
    # ========================
    # Size Matcher Methods
    # ========================
    
    def _size_matcher_get(self):
        """Get reference size from selected edge or face."""
        import maya.api.OpenMaya as om2
        
        selection = cmds.ls(selection=True, flatten=True)
        if not selection:
            show_viewport_message("Select an edge or face first")
            return
        
        edges = cmds.filterExpand(selection, selectionMask=32) or []
        faces = cmds.filterExpand(selection, selectionMask=34) or []
        
        if len(edges) == 1 and not faces:
            # Get edge length
            self._get_edge_reference(edges[0])
        elif len(faces) == 1 and not edges:
            # Get face area
            self._get_face_reference(faces[0])
        elif edges and faces:
            show_viewport_message("Select edges OR faces, not both")
        elif len(edges) > 1:
            show_viewport_message(f"Select 1 edge (found {len(edges)})")
        elif len(faces) > 1:
            show_viewport_message(f"Select 1 face (found {len(faces)})")
        else:
            show_viewport_message("Select 1 edge or 1 face")
    
    def _get_edge_reference(self, edge):
        """Calculate and store edge length."""
        import math
        try:
            # Get edge vertices
            cmds.select(edge, replace=True)
            cmds.ConvertSelectionToVertices()
            vertices = cmds.ls(selection=True, flatten=True)
            cmds.select(edge, replace=True)  # Restore edge selection
            
            if len(vertices) != 2:
                show_viewport_message("Invalid edge")
                return
            
            # Calculate length
            pos1 = cmds.xform(vertices[0], query=True, translation=True, worldSpace=True)
            pos2 = cmds.xform(vertices[1], query=True, translation=True, worldSpace=True)
            
            length = math.sqrt(
                (pos2[0] - pos1[0])**2 + 
                (pos2[1] - pos1[1])**2 + 
                (pos2[2] - pos1[2])**2
            )
            
            if length <= 0:
                show_viewport_message("Invalid edge length")
                return
            
            # Store reference
            self.reference_length = length
            self.reference_area = None
            self.reference_type = 'edge'
            
            # Update display
            self.size_ref_label.setText(f"Edge: {length:.3f}")
            self.size_ref_label.setStyleSheet(f"""
                QLabel {{
                    background-color: {self.colors['accent']};
                    border-radius: 3px;
                    padding: 3px;
                    font-size: {self.base_font_size - 1}px;
                    color: white;
                    font-weight: bold;
                }}
            """)
            
            show_viewport_message(f"Reference edge: {length:.4f} units")
            
        except Exception as e:
            show_viewport_message(f"Error: {str(e)}")
    
    def _get_face_reference(self, face):
        """Calculate and store face area."""
        import maya.api.OpenMaya as om2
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
                self.size_ref_label.setText(f"Face: {area:.3f}")
                self.size_ref_label.setStyleSheet(f"""
                    QLabel {{
                        background-color: {self.colors['success']};
                        border-radius: 3px;
                        padding: 3px;
                        font-size: {self.base_font_size - 1}px;
                        color: white;
                        font-weight: bold;
                    }}
                """)
                
                show_viewport_message(f"Reference face: {area:.4f} sq units")
            else:
                show_viewport_message("Cannot access face")
                
        except Exception as e:
            show_viewport_message(f"Error: {str(e)}")
    
    def _size_matcher_set(self):
        """Apply reference size to selected components."""
        import math
        import maya.api.OpenMaya as om2
        
        if self.reference_type is None:
            show_viewport_message("No reference - click GET first")
            return
        
        selection = cmds.ls(selection=True, flatten=True)
        if not selection:
            show_viewport_message("Select targets to modify")
            return
        
        if self.reference_type == 'edge':
            edges = cmds.filterExpand(selection, selectionMask=32) or []
            if not edges:
                show_viewport_message("Reference is edge - select edges")
                return
            self._apply_edge_lengths(edges)
            
        elif self.reference_type == 'face':
            faces = cmds.filterExpand(selection, selectionMask=34) or []
            if not faces:
                show_viewport_message("Reference is face - select faces")
                return
            self._apply_face_areas(faces)
    
    def _apply_edge_lengths(self, edges):
        """Apply reference length to target edges."""
        import math
        success_count = 0
        original_selection = edges[:]
        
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
        
        # Restore selection
        if original_selection:
            cmds.select(original_selection, replace=True)
        
        if success_count > 0:
            show_viewport_message(f"Scaled {success_count} edge(s) to {self.reference_length:.3f}")
        else:
            show_viewport_message("Failed to scale edges")
    
    def _apply_face_areas(self, faces):
        """Apply reference area to target faces."""
        import math
        import maya.api.OpenMaya as om2
        
        success_count = 0
        original_selection = faces[:]
        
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
                continue
        
        # Restore selection
        if original_selection:
            cmds.select(original_selection, replace=True)
        
        if success_count > 0:
            show_viewport_message(f"Scaled {success_count} face(s) to {self.reference_area:.3f}")
        else:
            show_viewport_message("Failed to scale faces")
    
    def _size_matcher_clear(self):
        """Clear stored size reference."""
        self.reference_length = None
        self.reference_area = None
        self.reference_type = None
        
        self.size_ref_label.setText("No Reference")
        self.size_ref_label.setStyleSheet(f"""
            QLabel {{
                background-color: {self.colors['bg_primary']};
                border-radius: 3px;
                padding: 3px;
                font-size: {self.base_font_size - 1}px;
                color: {self.colors['text_muted']};
            }}
        """)
        
        show_viewport_message("Reference cleared")
    
    def _create_colored_button(self, text, color):
        """Create a button with a specific color."""
        btn = QtWidgets.QPushButton(text)
        btn.setFixedHeight(26)
        btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {color};
                color: white;
                font-size: {self.base_font_size}px;
                font-weight: bold;
                border: none;
                border-radius: 4px;
            }}
            QPushButton:hover {{
                background-color: {color};
                border: 2px solid white;
            }}
            QPushButton:pressed {{
                background-color: {self.colors['bg_primary']};
            }}
        """)
        return btn
    
    def _create_bottom_buttons(self, parent_layout):
        """Create bottom utility buttons."""
        bottom_layout = QtWidgets.QHBoxLayout()
        bottom_layout.setSpacing(4)
        
        # Clear selection button
        clear_btn = QtWidgets.QPushButton("Clear Selection")
        clear_btn.setFixedHeight(28)
        clear_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['danger']};
                color: white;
                font-size: {self.base_font_size}px;
            }}
            QPushButton:hover {{
                background-color: #E65959;
            }}
        """)
        clear_btn.clicked.connect(lambda: cmds.select(clear=True))
        clear_btn.setToolTip("Clear all selection")
        
        bottom_layout.addWidget(clear_btn)
        parent_layout.addLayout(bottom_layout)
    
    def _show_help(self):
        """Show help dialog."""
        help_dialog = QtWidgets.QDialog()
        help_dialog.setWindowTitle("Help")
        help_dialog.setFixedSize(400, 380)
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
<b>Edge Navigator</b><br><br>
<b>What this does:</b><br>
Navigate along edge loops and rings with directional control.
Quickly move, grow, shrink, or add edges to your selection.<br><br>
<b>How it works:</b><br>
• <span style="color: #4D99E6;">LOOPS</span> - Edges connected by vertices (blue)<br>
• <span style="color: #E6994D;">RINGS</span> - Edges connected across quad faces (orange)<br>
• <span style="color: #5CB85C;">EXTRA TOOLS</span> - Boundary &amp; Size Matcher (green)<br>
• <span style="color: #F0AD4E;">EDGES DISPLAY</span> - Edge visibility options (orange)<br><br>
<b>Controls:</b><br>
• <b>◄ / ►</b> - Move selection in direction<br>
• <b>+◄ / ►+</b> - Add edge to selection<br>
• <b>Grow/Shrink</b> - Expand or contract selection<br>
• <b>Select All</b> - Select entire loop/ring<br><br>
<b>Extra Tools:</b><br>
• <b>Boundary Loop</b> - Works with multiple edges<br>
• <b>Size Matcher</b> - GET/SET edge or face sizes<br><br>
<i>Created by ameneu and Claude Opus 4.5<br>
January 2025 - Version: n02_001</i>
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
    Convenience function to show the Edge Navigator UI.
    
    Returns:
        EdgeNavigatorUI: The UI instance
    """
    global edge_navigator_ui
    try:
        edge_navigator_ui.close()
    except:
        pass
    
    edge_navigator_ui = EdgeNavigatorUI()
    edge_navigator_ui.move(520, 226)  # Standard position
    edge_navigator_ui.show()
    return edge_navigator_ui


# Auto-executable line
if __name__ == "__main__":
    show_ui()

# ── Callable entry point ──────────────────────────────────────────────────
show = show_ui  # alias — call: import ab_edgeNavigator_v01; ab_edgeNavigator_v01.show()
