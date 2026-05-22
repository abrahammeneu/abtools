# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_shadersCP_v01.py  (was ab_ShadersCP)
"""
AB Shader Copy Tool
===================

A small utility to copy and paste shaders between objects, with the option
to duplicate the entire shader network so each object gets a unique material.

Main features
-------------

- From-first-to-others (same shader):
  Copy the shader from the first selected object and assign the same shader
  to all the other selected objects.

- From-first-to-others (unique network):
  Copy the shader from the first selected object, duplicate its network
  for each target object (textures, etc.), and assign a unique shader
  to each.

- Shader clipboard:
  * Copy: Store the shader of the current selection (object, shader node, or
    shading engine) into a list.
  * Paste (same): Assign that stored shader to the currently selected objects.
  * Paste (unique): Duplicate the stored shader network (with ``_new`` suffix)
    and assign that unique shader to the selected objects.

- Selection helpers:
  * Select all shaders used by the currently selected objects.
  * Select all objects in the scene that use the same shader(s) as the current
    selection.

New in n01_005
--------------

- UI made larger and more comfortable to read (wider and taller).
- Layout spacing slightly increased so elements are not so compressed.
- All previous features kept: rename on double–click, flashing existing entries,
  selection helpers, etc.

Limitations
-----------

- For multi-material objects, selection helper looks at all shading engines
  connected to the shapes, but other tools still use the first material.
- Displacement/volume networks are not deeply cloned; the main surface
  shader network is duplicated.

"""

# ---------------------------------------------------------------------------
# Internal note
# ---------------------------------------------------------------------------
# Script created by ameneu and ChatGPT
# Date: 2025-12-03
# Version: n01_005
# ---------------------------------------------------------------------------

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

from maya import cmds
from maya import OpenMayaUI as omui



def get_maya_main_window():
    """
    Return Maya's main window as a QWidget.

    :returns: Maya main window
    :rtype: QtWidgets.QWidget
    """
    ptr = omui.MQtUtil.mainWindow()
    if ptr is None:
        return None
    return wrapInstance(int(ptr), QtWidgets.QWidget)


def is_surface_shader(node):
    """
    Check if a node is a surface shader using Maya's classification.

    :param str node: Node name
    :returns: ``True`` if node is a surface shader, ``False`` otherwise
    :rtype: bool
    """
    if not cmds.objExists(node):
        return False
    node_type = cmds.nodeType(node)
    try:
        classifications = cmds.getClassification(node_type)
    except Exception:
        return False

    if not classifications:
        return False

    for c in classifications:
        if "shader/surface" in c:
            return True
    return False


def get_shape_from_node(node):
    """
    Get the primary shape node from a transform or return the node itself
    if it is already a shape.

    :param str node: Transform or shape node
    :returns: Shape node or ``None``
    :rtype: str or None
    """
    if not cmds.objExists(node):
        return None

    if cmds.objectType(node, isType="transform"):
        shapes = cmds.listRelatives(
            node, shapes=True, noIntermediate=True, fullPath=True
        ) or []
        if shapes:
            return shapes[0]

    if cmds.objectType(node, isAType="shape"):
        return node

    return None


def get_material_and_sg_from_object(obj):
    """
    Given an object (transform or shape), return its first material and
    shading engine.

    :param str obj: Object name
    :returns: ``(material, shadingEngine)`` or ``(None, None)``
    :rtype: tuple
    """
    shape = get_shape_from_node(obj)
    if not shape:
        return None, None

    sgs = cmds.listConnections(shape, type="shadingEngine") or []
    filtered_sgs = [sg for sg in sgs if sg != "initialShadingGroup"]
    if filtered_sgs:
        sgs = filtered_sgs

    if not sgs:
        return None, None

    sg = sgs[0]
    mats = cmds.listConnections("{}.surfaceShader".format(sg), source=True) or []
    mat = mats[0] if mats else None

    return mat, sg


def get_material_and_sg_from_any(selection):
    """
    Resolve a material and shading engine from the first item in a selection.

    Supports:

    * Shader nodes
    * Shading engine nodes
    * Object transforms/shapes

    :param list selection: List of selected nodes
    :returns: ``(material, shadingEngine)`` or ``(None, None)``
    :rtype: tuple
    """
    if not selection:
        return None, None

    node = selection[0]

    if not cmds.objExists(node):
        return None, None

    node_type = cmds.nodeType(node)

    if node_type == "shadingEngine":
        mats = cmds.listConnections("{}.surfaceShader".format(node), source=True) or []
        mat = mats[0] if mats else None
        return mat, node

    if is_surface_shader(node):
        sgs = cmds.listConnections(node, type="shadingEngine") or []
        sg = None
        if sgs:
            filtered_sgs = [x for x in sgs if x != "initialShadingGroup"]
            sg = filtered_sgs[0] if filtered_sgs else sgs[0]
        return node, sg

    return get_material_and_sg_from_object(node)


def duplicate_shader_network(material, shading_engine=None):
    """
    Duplicate a material and its upstream network, then create a new shading
    engine.

    The new material name and shading engine name receive ``_new`` appended.

    :param str material: Material node to duplicate
    :param str shading_engine: Original shading engine (for naming), optional
    :returns: ``(newMaterial, newShadingEngine)``
    :rtype: tuple
    """
    if not material or not cmds.objExists(material):
        return None, None

    dup_nodes = cmds.duplicate(
        material,
        name="{}_new".format(material),
        upstreamNodes=True,
        inputConnections=True,
    ) or []

    new_material = dup_nodes[0]

    if shading_engine and cmds.objExists(shading_engine):
        new_sg_name = "{}_new".format(shading_engine)
    else:
        new_sg_name = "{}SG_new".format(new_material)

    new_sg = cmds.sets(
        renderable=True,
        noSurfaceShader=True,
        empty=True,
        name=new_sg_name
    )

    if cmds.attributeQuery("outColor", node=new_material, exists=True):
        cmds.connectAttr(
            "{}.outColor".format(new_material),
            "{}.surfaceShader".format(new_sg),
            force=True,
        )

    return new_material, new_sg


class ShaderCopyTool(_AbClickAway, QtWidgets.QDialog):
    """
    Main UI for the AB Shader Copy Tool.

    Provides selection-based and clipboard-based shader copy/paste tools.
    """

    WINDOW_TITLE = "AB Shader Copy Tool"

    def __init__(self, parent=None):
        super(ShaderCopyTool, self).__init__(parent or get_maya_main_window())
        self.setObjectName("AB_ShaderCopyTool")
        self.setWindowTitle(self.WINDOW_TITLE)

        flags = self.windowFlags()
        flags |= QtCore.Qt.Tool
        flags &= ~QtCore.Qt.WindowContextHelpButtonHint
        self.setWindowFlags(flags)

        # comfortable window size (bigger than n01_004, smaller than v1)
        self.setMinimumSize(340, 380)

        # data: list of dicts { 'material': str, 'shadingEngine': str }
        self.copied_shaders = []

        # flashing state (for "already in list" feedback)
        self._flash_timer = QtCore.QTimer(self)
        self._flash_timer.timeout.connect(self._on_flash_timer)
        self._flash_item_ref = None
        self._flash_count = 0
        self._flash_target = 0

        self._build_ui()
        self._apply_style()

    # ------------------------------------------------------------------ UI --

    def _build_ui(self):
        """
        Build all UI widgets and layout.
        """
        main_layout = QtWidgets.QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(10)

        title_label = QtWidgets.QLabel(self.WINDOW_TITLE)
        title_label.setAlignment(QtCore.Qt.AlignCenter)
        font = title_label.font()
        font.setPointSize(font.pointSize() + 2)
        font.setBold(True)
        title_label.setFont(font)
        main_layout.addWidget(title_label)

        # ---- Selection-based operations ----------------------------------
        sel_box = QtWidgets.QGroupBox("Selection Copy (First → Others)")
        sel_layout = QtWidgets.QVBoxLayout(sel_box)
        sel_layout.setContentsMargins(8, 8, 8, 8)
        sel_layout.setSpacing(6)

        sel_info = QtWidgets.QLabel(
            "Select multiple objects.\n"
            "First selected = source shader."
        )
        sel_info.setWordWrap(True)
        sel_layout.addWidget(sel_info)

        btn_row_sel = QtWidgets.QHBoxLayout()
        self.btn_same = QtWidgets.QPushButton("Same Shader")
        self.btn_same.setToolTip(
            "Assign the SAME shader from the first selected object\n"
            "to all other selected objects."
        )
        self.btn_unique = QtWidgets.QPushButton("Unique _new")
        self.btn_unique.setToolTip(
            "For each target object, duplicate the shader network\n"
            "from the first selected object and assign a UNIQUE shader."
        )
        btn_row_sel.addWidget(self.btn_same)
        btn_row_sel.addWidget(self.btn_unique)
        sel_layout.addLayout(btn_row_sel)

        main_layout.addWidget(sel_box)

        # ---- Selection helpers -------------------------------------------
        helper_box = QtWidgets.QGroupBox("Selection Helpers")
        helper_layout = QtWidgets.QVBoxLayout(helper_box)
        helper_layout.setContentsMargins(8, 8, 8, 8)
        helper_layout.setSpacing(6)

        helper_info = QtWidgets.QLabel(
            "Quick selection tools:"
            "<br>• Get all shaders used by selected objects."
            "<br>• Find all objects that share the same shader."
        )
        helper_info.setWordWrap(True)
        helper_info.setTextFormat(QtCore.Qt.RichText)
        helper_layout.addWidget(helper_info)

        helper_buttons = QtWidgets.QHBoxLayout()
        self.btn_sel_shaders_from_objs = QtWidgets.QPushButton("Shaders from Objs")
        self.btn_sel_shaders_from_objs.setToolTip(
            "Select all materials used by the currently selected objects."
        )
        self.btn_sel_objs_with_shader = QtWidgets.QPushButton("Objs with Shader")
        self.btn_sel_objs_with_shader.setToolTip(
            "Select all objects that use the same shader(s)\n"
            "as the current selection."
        )
        helper_buttons.addWidget(self.btn_sel_shaders_from_objs)
        helper_buttons.addWidget(self.btn_sel_objs_with_shader)
        helper_layout.addLayout(helper_buttons)

        main_layout.addWidget(helper_box)

        # ---- Clipboard operations ----------------------------------------
        clip_box = QtWidgets.QGroupBox("Shader Clipboard")
        clip_layout = QtWidgets.QVBoxLayout(clip_box)
        clip_layout.setContentsMargins(8, 8, 8, 8)
        clip_layout.setSpacing(6)

        clip_info = QtWidgets.QLabel(
            "Copy a shader from selection (object, shader node, or SG) "
            "and store it in the list. Then paste it at any time."
            "<br>Double–click an entry to rename its shader."
        )
        clip_info.setWordWrap(True)
        clip_info.setTextFormat(QtCore.Qt.RichText)
        clip_layout.addWidget(clip_info)

        btn_row_clip = QtWidgets.QHBoxLayout()
        self.btn_copy = QtWidgets.QPushButton("Copy")
        self.btn_copy.setToolTip(
            "Copy shader from current selection into the list.\n"
            "If it is already in the list, that entry will flash."
        )
        self.btn_paste_same = QtWidgets.QPushButton("Paste Same")
        self.btn_paste_same.setToolTip(
            "Assign the selected shader from the list as–is to the\n"
            "currently selected objects."
        )
        self.btn_paste_unique = QtWidgets.QPushButton("Paste Unique _new")
        self.btn_paste_unique.setToolTip(
            "Duplicate the selected shader network from the list and\n"
            "assign a UNIQUE shader to the selected objects."
        )

        btn_row_clip.addWidget(self.btn_copy)
        btn_row_clip.addWidget(self.btn_paste_same)
        btn_row_clip.addWidget(self.btn_paste_unique)
        clip_layout.addLayout(btn_row_clip)

        self.shader_list = QtWidgets.QListWidget()
        self.shader_list.setSelectionMode(QtWidgets.QAbstractItemView.SingleSelection)
        self.shader_list.setMinimumHeight(140)
        clip_layout.addWidget(self.shader_list)

        main_layout.addWidget(clip_box, stretch=1)

        # ---- Collapsible Help --------------------------------------------
        help_header_layout = QtWidgets.QHBoxLayout()
        self.help_button = QtWidgets.QToolButton()
        self.help_button.setText("Help")
        self.help_button.setCheckable(True)
        self.help_button.setChecked(False)
        self.help_button.setToolButtonStyle(QtCore.Qt.ToolButtonTextBesideIcon)
        self.help_button.setArrowType(QtCore.Qt.RightArrow)

        help_header_layout.addWidget(self.help_button)
        help_header_layout.addStretch()
        main_layout.addLayout(help_header_layout)

        self.help_frame = QtWidgets.QFrame()
        self.help_frame.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.help_frame.setFrameShadow(QtWidgets.QFrame.Sunken)
        self.help_frame.setVisible(False)

        help_layout = QtWidgets.QVBoxLayout(self.help_frame)
        help_layout.setContentsMargins(8, 8, 8, 8)
        help_label = QtWidgets.QLabel(
            "<b>What the script does</b><br>"
            "- Copies shaders from one object to others.<br>"
            "- Lets you store shaders in a list and paste them later.<br>"
            "- Can create unique duplicated shader networks with a "
            "<i>_new</i> suffix.<br>"
            "- Helps you select shaders from objects and objects by shader."
            "<br><br>"
            "<b>How it works</b><br>"
            "1. Use <b>Selection Copy</b> to copy the shader from the first<br>"
            "   selected object to the rest (same or unique copies).<br>"
            "2. Use <b>Selection Helpers</b> to find materials from objects<br>"
            "   or objects that share the same shader.<br>"
            "3. Use the <b>Shader Clipboard</b> to copy a shader from a<br>"
            "   selection (object, shader node, or shading group) and store<br>"
            "   it in the list. Double–click to rename it.<br>"
            "4. Select an item in the list and use <b>Paste Same</b> or<br>"
            "   <b>Paste Unique _new</b> on any selection of objects.<br>"
            "<br>"
            "<b>Credits</b><br>"
            "Created by <i>ameneu</i> and <i>ChatGPT</i> – December 2025<br>"
            "Current version: <b>n01_005</b>"
        )
        help_label.setWordWrap(True)
        help_layout.addWidget(help_label)

        main_layout.addWidget(self.help_frame)

        # connections
        self.btn_same.clicked.connect(self.on_same_shader_from_first)
        self.btn_unique.clicked.connect(self.on_unique_shader_from_first)
        self.btn_sel_shaders_from_objs.clicked.connect(self.on_select_shaders_from_objects)
        self.btn_sel_objs_with_shader.clicked.connect(self.on_select_objects_with_same_shader)
        self.btn_copy.clicked.connect(self.on_copy_shader)
        self.btn_paste_same.clicked.connect(self.on_paste_same)
        self.btn_paste_unique.clicked.connect(self.on_paste_unique)
        self.help_button.toggled.connect(self.on_help_toggled)
        self.shader_list.itemDoubleClicked.connect(self.on_rename_shader_item)

    def _apply_style(self):
        """
        Apply a high–contrast 'UI_white' inspired style.
        """
        self.setStyleSheet(
            """
            QDialog#AB_ShaderCopyTool {
                background-color: #e6e6e6;
                color: #111111;
                font-size: 10pt;
            }

            QGroupBox {
                background-color: #fdfdfd;
                border: 1px solid #b0b0b0;
                border-radius: 4px;
                margin-top: 6px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top left;
                padding: 2px 6px 0 6px;
                color: #111111;
                font-weight: bold;
            }

            QLabel {
                color: #111111;
            }

            QPushButton {
                background-color: #f7f7f7;
                color: #111111;
                border: 1px solid #888888;
                border-radius: 3px;
                padding: 4px 8px;
            }
            QPushButton:hover {
                background-color: #e0e0e0;
            }
            QPushButton:pressed {
                background-color: #d0d0d0;
            }

            QListWidget {
                background-color: #ffffff;
                color: #111111;
                border: 1px solid #b0b0b0;
            }

            QToolButton {
                border: none;
                color: #111111;
            }

            QFrame {
                background-color: #f5f5f5;
                border: 1px solid #c0c0c0;
                border-radius: 3px;
            }
            """
        )

    # ------------------------------------------------------------- Callbacks --

    def on_help_toggled(self, checked):
        """
        Expand or collapse the help frame.

        :param bool checked: Whether help is visible
        """
        self.help_frame.setVisible(checked)
        self.help_button.setArrowType(
            QtCore.Qt.DownArrow if checked else QtCore.Qt.RightArrow
        )

    # ---------- flashing logic (for existing shader feedback) ---------------

    def _flash_item(self, item, cycles=3, interval_ms=140):
        """
        Flash a list item by selecting/unselecting it several times.

        :param QtWidgets.QListWidgetItem item: Item to flash
        :param int cycles: Number of on/off cycles
        :param int interval_ms: Interval in milliseconds
        """
        if item is None:
            return

        self._flash_item_ref = item
        self._flash_count = 0
        self._flash_target = cycles * 2  # on + off per cycle
        self._flash_timer.start(interval_ms)

    def _on_flash_timer(self):
        """
        Internal timer callback to toggle selection of the flashing item.
        """
        if not self._flash_item_ref:
            self._flash_timer.stop()
            return

        lw = self.shader_list
        self._flash_count += 1

        if self._flash_count % 2 == 1:
            lw.setCurrentItem(self._flash_item_ref)
        else:
            self._flash_item_ref.setSelected(False)

        if self._flash_count >= self._flash_target:
            self._flash_timer.stop()
            lw.setCurrentItem(self._flash_item_ref)

    # ----------------------------------------------------------------- logic --

    def on_same_shader_from_first(self):
        """
        Assign the same shader from the first selected object to all others.
        """
        sel = cmds.ls(sl=True, long=True) or []
        if len(sel) < 2:
            cmds.warning("Select at least TWO objects (first is the source).")
            return

        material, sg = get_material_and_sg_from_object(sel[0])
        if not sg:
            cmds.warning("Could not find a valid shading engine on the first object.")
            return

        for obj in sel[1:]:
            if not cmds.objExists(obj):
                continue
            try:
                cmds.sets(obj, e=True, forceElement=sg)
            except Exception as exc:
                cmds.warning("Failed to assign shader to '{}': {}".format(obj, exc))

    def on_unique_shader_from_first(self):
        """
        Duplicate the shader network from the first selected object for each
        of the remaining objects.
        """
        sel = cmds.ls(sl=True, long=True) or []
        if len(sel) < 2:
            cmds.warning("Select at least TWO objects (first is the source).")
            return

        material, sg = get_material_and_sg_from_object(sel[0])
        if not material:
            cmds.warning("Could not find a valid material on the first object.")
            return

        for obj in sel[1:]:
            if not cmds.objExists(obj):
                continue

            new_mat, new_sg = duplicate_shader_network(material, sg)
            if not new_sg:
                cmds.warning("Failed to duplicate shader network for '{}'.".format(obj))
                continue

            try:
                cmds.sets(obj, e=True, forceElement=new_sg)
            except Exception as exc:
                cmds.warning("Failed to assign new shader to '{}': {}".format(obj, exc))

    def on_select_shaders_from_objects(self):
        """
        Select all materials used by the currently selected objects.

        This inspects all shading engines connected to the shapes of the
        selected objects and then selects the unique surface shader nodes.
        """
        sel = cmds.ls(sl=True, long=True) or []
        if not sel:
            cmds.warning("Select one or more objects first.")
            return

        mats = set()
        for obj in sel:
            shape = get_shape_from_node(obj)
            if not shape:
                continue
            sgs = cmds.listConnections(shape, type="shadingEngine") or []
            for sg in sgs:
                connected_mats = cmds.listConnections(
                    "{}.surfaceShader".format(sg), source=True
                ) or []
                for m in connected_mats:
                    if is_surface_shader(m):
                        mats.add(m)

        if not mats:
            cmds.warning("No shaders found on the selected objects.")
            return

        cmds.select(list(mats), r=True)

    def on_select_objects_with_same_shader(self):
        """
        Select all objects that use the same shader(s) as the current selection.

        The selection can contain objects, shader nodes, or shading engines.
        For each resolved shading engine, all member objects are added to
        the final selection.
        """
        sel = cmds.ls(sl=True, long=True) or []
        if not sel:
            cmds.warning(
                "Select an object, shader node, or shading engine first."
            )
            return

        sgs = set()
        for node in sel:
            if not cmds.objExists(node):
                continue
            node_type = cmds.nodeType(node)
            if node_type == "shadingEngine":
                sgs.add(node)
            elif is_surface_shader(node):
                sgs.update(cmds.listConnections(node, type="shadingEngine") or [])
            else:
                shape = get_shape_from_node(node)
                if shape:
                    sgs.update(cmds.listConnections(shape, type="shadingEngine") or [])

        if not sgs:
            cmds.warning("No shaders found on the current selection.")
            return

        objs = set()
        for sg in sgs:
            members = cmds.sets(sg, q=True) or []
            for m in members:
                base = m.split(".", 1)[0]
                if cmds.objectType(base, isType="transform"):
                    objs.add(base)
                elif cmds.objectType(base, isAType="shape"):
                    parents = cmds.listRelatives(
                        base, parent=True, fullPath=True
                    ) or [base]
                    objs.add(parents[0])
                else:
                    objs.add(base)

        if not objs:
            cmds.warning("No objects found using these shaders.")
            return

        cmds.select(list(objs), r=True)

    def on_copy_shader(self):
        """
        Copy shader/shading engine from current selection and store in the list.

        If the shader already exists in the list, the existing item will flash
        instead of creating a duplicate entry.
        """
        sel = cmds.ls(sl=True, long=True) or []
        if not sel:
            cmds.warning("Select an object, shader node, or shading engine to copy.")
            return

        material, sg = get_material_and_sg_from_any(sel)
        if not material and not sg:
            cmds.warning("Could not resolve a shader from the current selection.")
            return

        if material and not sg:
            sgs = cmds.listConnections(material, type="shadingEngine") or []
            filtered_sgs = [x for x in sgs if x != "initialShadingGroup"]
            sg = filtered_sgs[0] if filtered_sgs else (sgs[0] if sgs else None)

        # Check if already in list
        for idx, entry in enumerate(self.copied_shaders):
            if entry.get("material") == material and entry.get("shadingEngine") == sg:
                existing_item = self.shader_list.item(idx)
                self._flash_item(existing_item)
                return

        entry = {"material": material, "shadingEngine": sg}
        self.copied_shaders.append(entry)

        label_parts = []
        if material:
            label_parts.append("MAT: {}".format(material))
        if sg:
            label_parts.append("SG: {}".format(sg))
        item_label = " | ".join(label_parts) if label_parts else "<Unknown Shader>"

        item = QtWidgets.QListWidgetItem(item_label)
        item.setData(QtCore.Qt.UserRole, len(self.copied_shaders) - 1)
        self.shader_list.addItem(item)

    def _get_selected_clipboard_entry(self):
        """
        Return the currently selected clipboard entry.

        :returns: Clipboard entry or ``None``
        :rtype: dict or None
        """
        items = self.shader_list.selectedItems()
        if not items:
            cmds.warning("Select a shader in the list first.")
            return None

        item = items[0]
        index = item.data(QtCore.Qt.UserRole)
        if index is None or not (0 <= index < len(self.copied_shaders)):
            cmds.warning("Invalid selection in the shader list.")
            return None

        entry = self.copied_shaders[index]

        mat = entry.get("material")
        sg = entry.get("shadingEngine")
        if mat and not cmds.objExists(mat):
            cmds.warning("Stored material '{}' no longer exists.".format(mat))
            return None
        if sg and not cmds.objExists(sg):
            sg = None
            entry["shadingEngine"] = None

        return entry

    def on_paste_same(self):
        """
        Assign the same shader from the clipboard entry to the current selection.
        """
        entry = self._get_selected_clipboard_entry()
        if not entry:
            return

        mat = entry.get("material")
        sg = entry.get("shadingEngine")

        if not mat and not sg:
            cmds.warning("Clipboard entry has no valid shader.")
            return

        if mat and not sg:
            sgs = cmds.listConnections(mat, type="shadingEngine") or []
            filtered_sgs = [x for x in sgs if x != "initialShadingGroup"]
            sg = filtered_sgs[0] if filtered_sgs else (sgs[0] if sgs else None)
            entry["shadingEngine"] = sg

        if not sg:
            cmds.warning(
                "No valid shading engine found or created for this clipboard shader."
            )
            return

        sel = cmds.ls(sl=True, long=True) or []
        if not sel:
            cmds.warning("Select one or more objects to paste the shader onto.")
            return

        for obj in sel:
            if not cmds.objExists(obj):
                continue
            try:
                cmds.sets(obj, e=True, forceElement=sg)
            except Exception as exc:
                cmds.warning("Failed to assign shader to '{}': {}".format(obj, exc))

    def on_paste_unique(self):
        """
        Duplicate the clipboard shader network for each selected object and
        assign it.
        """
        entry = self._get_selected_clipboard_entry()
        if not entry:
            return

        mat = entry.get("material")
        sg = entry.get("shadingEngine")

        if not mat:
            cmds.warning("Clipboard entry has no valid material to duplicate.")
            return

        sel = cmds.ls(sl=True, long=True) or []
        if not sel:
            cmds.warning("Select one or more objects to paste the unique shader onto.")
            return

        for obj in sel:
            if not cmds.objExists(obj):
                continue

            new_mat, new_sg = duplicate_shader_network(mat, sg)
            if not new_sg:
                cmds.warning("Failed to duplicate shader network for '{}'.".format(obj))
                continue

            try:
                cmds.sets(obj, e=True, forceElement=new_sg)
            except Exception as exc:
                cmds.warning("Failed to assign new shader to '{}': {}".format(obj, exc))

    # ------------------------------ rename from double–click -----------------

    def on_rename_shader_item(self, item):
        """
        Rename the shader represented by a list item (material and its
        shading engine) when the user double–clicks it.

        :param QtWidgets.QListWidgetItem item: Item that was double–clicked
        """
        if not item:
            return

        index = item.data(QtCore.Qt.UserRole)
        if index is None or not (0 <= index < len(self.copied_shaders)):
            cmds.warning("Invalid item index for rename.")
            return

        entry = self.copied_shaders[index]
        mat = entry.get("material")
        sg = entry.get("shadingEngine")

        if not mat and not sg:
            cmds.warning("This entry has no shader to rename.")
            return

        default_name = mat or sg or ""
        new_name, ok = QtWidgets.QInputDialog.getText(
            self,
            "Rename Shader",
            "New shader name (base):",
            text=default_name
        )
        if not ok:
            return

        new_name = new_name.strip()
        if not new_name:
            return

        # Rename material
        new_mat = mat
        if mat and cmds.objExists(mat):
            try:
                new_mat = cmds.rename(mat, new_name)
            except Exception as exc:
                cmds.warning("Failed to rename material '{}': {}".format(mat, exc))
                new_mat = mat

        # Rename shading engine (keep link by using baseName + 'SG')
        new_sg = sg
        if sg and cmds.objExists(sg):
            try:
                sg_target_name = "{}SG".format(new_name)
                new_sg = cmds.rename(sg, sg_target_name)
            except Exception as exc:
                cmds.warning("Failed to rename shading group '{}': {}".format(sg, exc))
                new_sg = sg

        entry["material"] = new_mat
        entry["shadingEngine"] = new_sg

        # Update list item label
        label_parts = []
        if new_mat:
            label_parts.append("MAT: {}".format(new_mat))
        if new_sg:
            label_parts.append("SG: {}".format(new_sg))
        item.setText(" | ".join(label_parts) if label_parts else new_name)


# ---------------------------------------------------------------------------
# Entry point / auto-execute
# ---------------------------------------------------------------------------

_shader_copy_tool_instance = None


def show_shader_copy_tool():
    """
    Show (or create) the AB Shader Copy Tool UI.

    :returns: The UI instance
    :rtype: ShaderCopyTool
    """
    global _shader_copy_tool_instance

    if _shader_copy_tool_instance is not None:
        try:
            _shader_copy_tool_instance.close()
            _shader_copy_tool_instance.deleteLater()
        except Exception:
            pass
        _shader_copy_tool_instance = None

    _shader_copy_tool_instance = ShaderCopyTool()
    _shader_copy_tool_instance.show()
    _shader_copy_tool_instance.raise_()
    _shader_copy_tool_instance.resize(360, 420)
    return _shader_copy_tool_instance


# Auto-run: open the UI when the script is executed
if __name__ == "__main__":
    show_shader_copy_tool()
else:
    # When sourced from Maya's Script Editor, still show the UI automatically
    show_shader_copy_tool()


# ── Callable entry point ──────────────────────────────────────────────────
show = show_shader_copy_tool  # alias
