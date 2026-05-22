#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_meshTopologyAnalyzer_v01.py  (was ab_MeshTopologyAnalyzer)
"""
Mesh Topology Analyzer
======================

Extracts complete topology data from a selected mesh.
Outputs vertex positions, face indices, and connectivity
in a format that can be used to recreate the mesh.

Usage:
    1. Select a mesh in Maya
    2. Run this script
    3. Data will be printed and saved to a file

Notes:
    Script created by ameneu and Claude Sonnet 4
    Date: 2025-12-26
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
import json
import os


def analyze_mesh(save_to_file=True):
    """
    Analyze selected mesh and extract all topology data.
    
    Returns:
        dict: Complete mesh data including vertices, faces, UVs, normals
    """
    # Get selection
    selection = cmds.ls(selection=True, long=True)
    
    if not selection:
        cmds.warning("Please select a mesh to analyze!")
        return None
    
    mesh = selection[0]
    
    # Get shape node if transform selected
    shapes = cmds.listRelatives(mesh, shapes=True, fullPath=True) or []
    if shapes:
        shape = shapes[0]
    else:
        shape = mesh
    
    # Verify it's a mesh
    if cmds.nodeType(shape) != 'mesh':
        cmds.warning("Selected object is not a polygon mesh!")
        return None
    
    mesh_name = mesh.split('|')[-1]
    print(f"\n{'='*60}")
    print(f"ANALYZING MESH: {mesh_name}")
    print(f"{'='*60}\n")
    
    # Get counts
    num_verts = cmds.polyEvaluate(mesh, vertex=True)
    num_faces = cmds.polyEvaluate(mesh, face=True)
    num_edges = cmds.polyEvaluate(mesh, edge=True)
    
    print(f"Vertex Count: {num_verts}")
    print(f"Face Count: {num_faces}")
    print(f"Edge Count: {num_edges}")
    
    # =========================================================================
    # EXTRACT VERTEX POSITIONS
    # =========================================================================
    print(f"\n--- Extracting {num_verts} vertices ---")
    
    vertices = []
    for i in range(num_verts):
        pos = cmds.pointPosition(f"{mesh}.vtx[{i}]", world=True)
        vertices.append({
            'index': i,
            'position': [round(pos[0], 6), round(pos[1], 6), round(pos[2], 6)]
        })
    
    # =========================================================================
    # EXTRACT FACE DATA
    # =========================================================================
    print(f"--- Extracting {num_faces} faces ---")
    
    faces = []
    face_types = {'triangles': 0, 'quads': 0, 'ngons': 0}
    
    for i in range(num_faces):
        # Get vertices of this face
        face_verts = cmds.polyInfo(f"{mesh}.f[{i}]", faceToVertex=True)
        
        if face_verts:
            # Parse the output: "FACE      0:      0      1      5      4"
            parts = face_verts[0].split(':')[1].strip().split()
            vert_indices = [int(v) for v in parts]
            
            faces.append({
                'index': i,
                'vertices': vert_indices,
                'vertex_count': len(vert_indices)
            })
            
            # Count face types
            if len(vert_indices) == 3:
                face_types['triangles'] += 1
            elif len(vert_indices) == 4:
                face_types['quads'] += 1
            else:
                face_types['ngons'] += 1
    
    print(f"  Triangles: {face_types['triangles']}")
    print(f"  Quads: {face_types['quads']}")
    print(f"  N-gons: {face_types['ngons']}")
    
    # =========================================================================
    # EXTRACT EDGE DATA
    # =========================================================================
    print(f"--- Extracting {num_edges} edges ---")
    
    edges = []
    for i in range(num_edges):
        # Get vertices of this edge
        edge_verts = cmds.polyInfo(f"{mesh}.e[{i}]", edgeToVertex=True)
        
        if edge_verts:
            # Parse: "EDGE      0:      0      1"
            parts = edge_verts[0].split(':')[1].strip().split()
            vert_indices = [int(v) for v in parts]
            
            edges.append({
                'index': i,
                'vertices': vert_indices
            })
    
    # =========================================================================
    # BOUNDING BOX INFO
    # =========================================================================
    bbox = cmds.exactWorldBoundingBox(mesh)
    dimensions = {
        'min': [round(bbox[0], 4), round(bbox[1], 4), round(bbox[2], 4)],
        'max': [round(bbox[3], 4), round(bbox[4], 4), round(bbox[5], 4)],
        'width': round(bbox[3] - bbox[0], 4),
        'height': round(bbox[4] - bbox[1], 4),
        'depth': round(bbox[5] - bbox[2], 4)
    }
    
    print(f"\n--- Bounding Box ---")
    print(f"  Width (X): {dimensions['width']}")
    print(f"  Height (Y): {dimensions['height']}")
    print(f"  Depth (Z): {dimensions['depth']}")
    
    # =========================================================================
    # COMPILE ALL DATA
    # =========================================================================
    mesh_data = {
        'name': mesh_name,
        'stats': {
            'vertex_count': num_verts,
            'face_count': num_faces,
            'edge_count': num_edges,
            'face_types': face_types
        },
        'dimensions': dimensions,
        'vertices': vertices,
        'faces': faces,
        'edges': edges
    }
    
    # =========================================================================
    # SAVE TO FILE
    # =========================================================================
    if save_to_file:
        # Save to Maya's project directory or home
        try:
            project_dir = cmds.workspace(query=True, rootDirectory=True)
            output_dir = os.path.join(project_dir, 'data')
            if not os.path.exists(output_dir):
                os.makedirs(output_dir)
        except:
            output_dir = os.path.expanduser('~')
        
        filename = f"{mesh_name}_topology_data.json"
        filepath = os.path.join(output_dir, filename)
        
        with open(filepath, 'w') as f:
            json.dump(mesh_data, f, indent=2)
        
        print(f"\n{'='*60}")
        print(f"DATA SAVED TO: {filepath}")
        print(f"{'='*60}")
        
        # Also print a simplified Python format for easy copy/paste
        print(f"\n\n{'='*60}")
        print("PYTHON FORMAT (for recreation):")
        print(f"{'='*60}\n")
        
        # Print vertices as simple list
        print("# Vertex positions [x, y, z]")
        print("VERTICES = [")
        for v in vertices:
            print(f"    {v['position']},  # vtx[{v['index']}]")
        print("]\n")
        
        # Print faces as simple list
        print("# Face vertex indices")
        print("FACES = [")
        for f in faces:
            print(f"    {f['vertices']},  # face[{f['index']}]")
        print("]\n")
    
    # =========================================================================
    # PRINT SUMMARY FOR CLAUDE TO ANALYZE
    # =========================================================================
    print(f"\n{'='*60}")
    print("SUMMARY FOR ANALYSIS")
    print(f"{'='*60}")
    print(f"""
Mesh: {mesh_name}
Vertices: {num_verts}
Faces: {num_faces} (Tris: {face_types['triangles']}, Quads: {face_types['quads']}, N-gons: {face_types['ngons']})
Size: {dimensions['width']:.2f} x {dimensions['height']:.2f} x {dimensions['depth']:.2f}

To share this data with Claude:
1. Copy the JSON file content, OR
2. Copy the PYTHON FORMAT output above

The face vertex order shows the winding direction.
Consistent winding = consistent normals.
""")
    
    return mesh_data


def print_compact_data():
    """
    Print mesh data in a compact format optimized for sharing.
    """
    data = analyze_mesh(save_to_file=True)
    
    if not data:
        return
    
    print(f"\n{'='*60}")
    print("COMPACT FORMAT (copy everything below this line):")
    print(f"{'='*60}\n")
    
    # Vertices as compact list
    verts_compact = [v['position'] for v in data['vertices']]
    print(f"VERTS = {verts_compact}\n")
    
    # Faces as compact list  
    faces_compact = [f['vertices'] for f in data['faces']]
    print(f"FACES = {faces_compact}\n")


# Run on execution
if __name__ == "__main__":
    analyze_mesh(save_to_file=True)

============================================================
ANALYZING MESH: m_skin
============================================================

Vertex Count: 4200
Face Count: 4076
Edge Count: 8278

--- Extracting 4200 vertices ---
--- Extracting 4076 faces ---
  Triangles: 0
  Quads: 4076
  N-gons: 0
--- Extracting 8278 edges ---
# Error: ValueError: file <maya console> line 130: invalid literal for int() with base 10: 'Hard'


# ── Callable entry point ──────────────────────────────────────────────────
def show():
    """Launch this tool (called by the ab_launcher or shelf button)."""
    try:
        show_ui()
    except NameError:
        import importlib, sys
        mod = sys.modules[__name__]
        for name in dir(mod):
            if name.startswith("show"):
                getattr(mod, name)()
                return
