# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_dynamicShell_v01.py  (was ab_DynamicShell)
# Dynamic Shell Tool v03
# Created by ameneu and AI, 2025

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

# Global variables
original_object = None
shell_object = None
extrusion_node = None
control_group = None
ui_elements = {}
normal_state = "reversed"  # Start with reversed normals
last_thickness_value = -0.1
shell_smooth_state = False  # Shell smooth off by default
transparent_state = False  # See-through (X-ray) off by default

def apply_dynamic_shell():
    """Apply the shell modifier to selected object or work with existing shell"""
    global original_object, shell_object, extrusion_node, control_group, normal_state, last_thickness_value, shell_smooth_state
    
    selection = cmds.ls(selection=True)
    
    if selection:
        selected_object = selection[0]
        
        # Check if selected object is a shell
        if selected_object.endswith("_shell"):
            original_name = selected_object.replace("_shell", "")
            if cmds.objExists(original_name):
                original_object = original_name
                shell_object = selected_object
                control_group = f"{original_object}_shellControl"
                if cmds.objExists(control_group):
                    create_shell_ui()
                    return
                else:
                    cmds.warning("Control group not found for existing shell.")
                    return
            else:
                cmds.warning("Original object not found for the selected shell.")
                return
        else:
            # Check if a shell exists for the selected object
            potential_shell = f"{selected_object}_shell"
            if cmds.objExists(potential_shell):
                original_object = selected_object
                shell_object = potential_shell
                control_group = f"{original_object}_shellControl"
                if cmds.objExists(control_group):
                    create_shell_ui()
                    return
                else:
                    cmds.warning("Control group not found for existing shell.")
                    return
            else:
                # Create a new shell
                original_object = selected_object
                
                # Verify it's a polygon object
                original_shapes = cmds.listRelatives(original_object, shapes=True, fullPath=True)
                if not original_shapes or not cmds.objectType(original_shapes[0], isType="mesh"):
                    cmds.warning("Selected object must be a polygon mesh.")
                    return
                
                # Use the first shape
                original_shape = original_shapes[0]
                
                # Create display layers
                if not cmds.objExists("shell_Original"):
                    cmds.createDisplayLayer(name="shell_Original")
                cmds.editDisplayLayerMembers("shell_Original", original_object)
                
                # Duplicate to create shell
                shell_object = cmds.duplicate(original_object, n=f"{original_object}_shell")[0]
                
                # Get shape nodes
                original_shape = cmds.listRelatives(original_object, shapes=True, fullPath=True)[0]
                shell_shape = cmds.listRelatives(shell_object, shapes=True, fullPath=True)[0]
                
                # Copy shaders
                copy_shaders(original_object, shell_object)
                
                # Connect meshes
                cmds.connectAttr(f"{original_shape}.outMesh", f"{shell_shape}.inMesh", force=True)
                
                # Create control group
                control_group = cmds.group(empty=True, name=f"{original_object}_shellControl")
                cmds.addAttr(control_group, longName="thickness", attributeType="float", defaultValue=-0.1, minValue=-5.0, maxValue=5.0, keyable=True)
                cmds.addAttr(control_group, longName="divisions", attributeType="short", defaultValue=1, minValue=1, maxValue=10, keyable=True)
                cmds.addAttr(control_group, longName="offset", attributeType="float", defaultValue=0.0, minValue=-5.0, maxValue=5.0, keyable=True)
                
                # Apply extrusion
                extrusion_node = cmds.polyExtrudeFacet(shell_object, ltz=-0.1, constructionHistory=True, keepFacesTogether=True)[0]
                cmds.polyNormal(shell_object, normalMode=0, userNormalMode=0, constructionHistory=True)
                unlock_shell_normals()
                
                # Connect attributes
                cmds.connectAttr(f"{control_group}.thickness", f"{extrusion_node}.localTranslateZ", force=True)
                cmds.connectAttr(f"{control_group}.divisions", f"{extrusion_node}.divisions", force=True)
                cmds.connectAttr(f"{control_group}.offset", f"{extrusion_node}.offset", force=True)
                
                # Create shell layer
                if not cmds.objExists("shell_Shell"):
                    cmds.createDisplayLayer(name="shell_Shell")
                cmds.editDisplayLayerMembers("shell_Shell", shell_object)
                cmds.setAttr("shell_Shell.displayType", 2)  # Reference mode
                
                # Select shell and create UI
                cmds.select(shell_object)
                create_shell_ui()
                return
    else:
        shells = [obj for obj in cmds.ls() if obj.endswith("_shell")]
        if not shells:
            cmds.warning("Please select a single-sided mesh")
        else:
            cmds.warning("Please select the original or shell object to work with.")

def unlock_shell_normals():
    """Unlock normals on the shell object"""
    global shell_object
    if shell_object and cmds.objExists(shell_object):
        cmds.polyNormalPerVertex(shell_object, unFreezeNormal=True)
        cmds.inViewMessage(assistMessage="Shell normals unlocked", position="topCenter", fade=True)

def copy_shaders(source, target):
    """Copy shaders from source to target object"""
    source_shapes = cmds.listRelatives(source, shapes=True, fullPath=True) or []
    target_shapes = cmds.listRelatives(target, shapes=True, fullPath=True) or []
    for i, source_shape in enumerate(source_shapes):
        if i >= len(target_shapes):
            break
        shading_engines = cmds.listConnections(source_shape, type="shadingEngine") or []
        for sg in shading_engines:
            cmds.sets(target_shapes[i], edit=True, forceElement=sg)

def toggle_shell_subdivision(*args):
    """Toggle shell smooth preview"""
    global shell_object, shell_smooth_state, ui_elements
    if not shell_object or not cmds.objExists(shell_object):
        return
    shell_smooth_state = not shell_smooth_state
    cmds.displaySmoothness(shell_object, polygonObject=3 if shell_smooth_state else 0)
    update_toggle_button_state("subdivide_shell", shell_smooth_state)

def toggle_xray_on_object(obj):
    """Toggle X-ray mode on the given object"""
    if not cmds.objExists(obj):
        cmds.warning(f"Object {obj} does not exist.")
        return None
    shapes = cmds.listRelatives(obj, shapes=True, fullPath=True) or []
    for shape in shapes:
        if cmds.objectType(shape) in ["mesh", "nurbsSurface"]:
            current_xray = cmds.displaySurface(shape, q=True, xRay=True)[0]
            new_xray = not current_xray
            cmds.displaySurface(shape, xRay=new_xray)
            return new_xray
    cmds.warning(f"No mesh or NURBS shape found for {obj}")
    return None

def toggle_original_transparency(*args):
    """Toggle X-ray mode on the original object"""
    global transparent_state, original_object
    if not original_object or not cmds.objExists(original_object):
        cmds.warning("Original object not found.")
        return
    new_state = toggle_xray_on_object(original_object)
    if new_state is not None:
        transparent_state = new_state
        update_toggle_button_state("original_see_through", transparent_state)

def create_shell_ui():
    """Create UI for controlling the shell modifier"""
    global ui_elements
    if cmds.window("dynamicShellUI", exists=True):
        cmds.deleteUI("dynamicShellUI")
    
    ui_elements["window"] = cmds.window("dynamicShellUI", title="Dynamic Shell Modifier", widthHeight=(350, 400))
    main_layout = cmds.columnLayout(adjustableColumn=True, columnOffset=["both", 10])
    
    # Title with compatible bold font
    cmds.text(label="Dynamic Shell Modifier", font="boldLabelFont", height=30)
    cmds.separator(height=10)
    
    # Thickness controls
    cmds.text(label="Shell Thickness:", align="left")
    row = cmds.rowLayout(numberOfColumns=2, columnWidth2=(250, 80), adjustableColumn=1)
    ui_elements["thickness_slider"] = cmds.floatSlider(min=-5.0, max=5.0, value=-0.1, step=0.1,
                                                       dragCommand=update_thickness_from_slider,
                                                       changeCommand=update_thickness_from_slider)
    cmds.setParent(row)
    ui_elements["thickness_field"] = cmds.floatField(min=-100.0, max=100.0, value=-0.1, step=0.1, precision=2,
                                                     changeCommand=update_thickness_from_field)
    cmds.setParent(main_layout)
    cmds.separator(height=10)
    
    # Offset controls
    cmds.text(label="Shell Offset:", align="left")
    row_offset = cmds.rowLayout(numberOfColumns=2, columnWidth2=(250, 80), adjustableColumn=1)
    ui_elements["offset_slider"] = cmds.floatSlider(min=-5.0, max=5.0, value=0.0, step=0.1,
                                                    dragCommand=update_offset_from_slider,
                                                    changeCommand=update_offset_from_slider)
    cmds.setParent(row_offset)
    ui_elements["offset_field"] = cmds.floatField(min=-100.0, max=100.0, value=0.0, step=0.1, precision=2,
                                                  changeCommand=update_offset_from_field)
    cmds.setParent(main_layout)
    cmds.separator(height=10)
    
    # Divisions controls
    cmds.text(label="Extrusion Divisions:", align="left")
    row_div = cmds.rowLayout(numberOfColumns=2, columnWidth2=(250, 80), adjustableColumn=1)
    ui_elements["divisions_slider"] = cmds.intSlider(min=1, max=10, value=1, step=1,
                                                     dragCommand=update_divisions_from_slider,
                                                     changeCommand=update_divisions_from_slider)
    cmds.setParent(row_div)
    ui_elements["divisions_field"] = cmds.intField(min=1, max=20, value=1, step=1,
                                                   changeCommand=update_divisions_from_field)
    cmds.setParent(main_layout)
    cmds.separator(height=10)
    
    # Keep Faces Together checkbox
    ui_elements["keep_faces_together_checkbox"] = cmds.checkBox(label="Keep Faces Together", value=True,
                                                                  changeCommand=update_keep_faces_together)
    cmds.separator(height=10)
    
    # Original controls row with bold title
    cmds.text(label="Original Controls:", align="left", font="boldLabelFont")
    cmds.rowLayout(numberOfColumns=3, columnWidth3=(110, 110, 110), adjustableColumn=1)
    ui_elements["show_original"] = cmds.iconTextButton(
        style='iconAndTextHorizontal',
        image1='visible.png',  # Updated icon for Original Display
        label='Original Display',
        width=110, height=35,
        backgroundColor=[0.2, 0.6, 0.2],
        command=toggle_original_visibility
    )
    ui_elements["select_original"] = cmds.iconTextButton(
        style='iconAndTextHorizontal',
        image1='selectByObject.png',  # Updated icon for Select Original
        label='Select Original',
        width=110, height=35,
        command=select_original
    )
    ui_elements["original_see_through"] = cmds.iconTextButton(
        style='iconAndTextHorizontal',
        image1='XRayDown.png',
        label='See-through',
        width=110, height=35,
        backgroundColor=[0.5, 0.5, 0.5],
        command=toggle_original_transparency
    )
    cmds.setParent(main_layout)
    
    # Shell controls row with bold title
    cmds.text(label="Shell Controls:", align="left", font="boldLabelFont")
    cmds.rowLayout(numberOfColumns=3, columnWidth3=(110, 110, 110), adjustableColumn=1)
    ui_elements["show_shell"] = cmds.iconTextButton(
        style='iconAndTextHorizontal',
        image1='polyExtrudeFacet.png',
        label='Shell Display',
        width=110, height=35,
        backgroundColor=[0.2, 0.6, 0.2],
        command=toggle_shell_visibility
    )
    ui_elements["select_shell"] = cmds.iconTextButton(
        style='iconAndTextHorizontal',
        image1='selectModel.png',  # Updated icon for Select Shell
        label='Select Shell',
        width=110, height=35,
        command=select_shell
    )
    ui_elements["subdivide_shell"] = cmds.iconTextButton(
        style='iconAndTextHorizontal',
        image1='Smooth.png',
        label='Shell Smooth',
        width=110, height=35,
        backgroundColor=[0.5, 0.5, 0.5],
        command=toggle_shell_subdivision
    )
    cmds.setParent(main_layout)
    cmds.separator(height=15)
    
    # Action buttons
    button_row = cmds.rowLayout(numberOfColumns=2, columnWidth2=(175, 175), adjustableColumn=1)
    cmds.button(label="Bake Shell", command=bake_shell, width=165, height=35, backgroundColor=[0.2, 0.7, 0.2])
    cmds.button(label="Revert All", command=revert_shell, width=165, height=35, backgroundColor=[0.8, 0.4, 0.0])
    cmds.setParent(main_layout)
    
    # Remove original checkbox
    ui_elements["remove_original_checkbox"] = cmds.checkBox(label="Remove original", value=False)
    cmds.separator(height=10)
    
    # Help frame
    cmds.frameLayout(label="Help", collapsable=True, collapse=True)
    help_text = """
    Dynamic Shell Modifier creates an offset duplicate mesh 
    that maintains connection to the original.
    
    - Adjust thickness with slider or input field
      (negative values flip normals automatically)
    - Adjust divisions to add edge loops to the extrusion
    - Use toggle buttons to control display options:
      • Original Display: Toggle original visibility
      • Select Original: Select the original object
      • See-through: Toggle X-ray mode for the original object
      • Shell Display: Toggle shell visibility
      • Select Shell: Select the shell object
      • Shell Smooth: Toggle smooth preview
    - Click "Bake Shell" to finalize the result
      (Check "Remove original" to delete the original object)
    - Click "Revert All" to remove the shell and restore original
    
    Created by ameneu and AI, 2025 - v03
    """
    cmds.text(label=help_text, align="left")
    cmds.separator(height=10)
    cmds.button(label="Add to Maya Shelf", command=add_to_shelf, width=150)
    
    cmds.showWindow(ui_elements["window"])
    cmds.window(ui_elements["window"], edit=True, widthHeight=(350, 400))
    
    # Initialize toggle button states
    update_toggle_button_state("show_shell", True)
    update_toggle_button_state("show_original", True)
    update_toggle_button_state("subdivide_shell", shell_smooth_state)
    update_toggle_button_state("original_see_through", transparent_state)

def select_shell(*args):
    """Select the shell object"""
    global shell_object
    if shell_object and cmds.objExists(shell_object):
        cmds.select(shell_object)
    else:
        cmds.warning("Shell object not found.")

def select_original(*args):
    """Select the original object"""
    global original_object
    if original_object and cmds.objExists(original_object):
        cmds.select(original_object)
    else:
        cmds.warning("Original object not found.")

def update_thickness_from_slider(*args):
    """Update thickness from slider"""
    global control_group, ui_elements, normal_state, last_thickness_value
    thickness = cmds.floatSlider(ui_elements["thickness_slider"], query=True, value=True)
    cmds.floatField(ui_elements["thickness_field"], edit=True, value=thickness)
    if (last_thickness_value < 0 and thickness > 0) or (last_thickness_value > 0 and thickness < 0):
        flip_normals()
    cmds.setAttr(f"{control_group}.thickness", thickness)
    last_thickness_value = thickness

def update_thickness_from_field(*args):
    """Update thickness from field"""
    global control_group, ui_elements, normal_state, last_thickness_value
    thickness = cmds.floatField(ui_elements["thickness_field"], query=True, value=True)
    slider_value = max(min(thickness, 5.0), -5.0)
    cmds.floatSlider(ui_elements["thickness_slider"], edit=True, value=slider_value)
    if (last_thickness_value < 0 and thickness > 0) or (last_thickness_value > 0 and thickness < 0):
        flip_normals()
    cmds.setAttr(f"{control_group}.thickness", thickness)
    last_thickness_value = thickness

def update_offset_from_slider(*args):
    """Update offset from slider"""
    global control_group, ui_elements
    offset = cmds.floatSlider(ui_elements["offset_slider"], query=True, value=True)
    cmds.floatField(ui_elements["offset_field"], edit=True, value=offset)
    cmds.setAttr(f"{control_group}.offset", offset)

def update_offset_from_field(*args):
    """Update offset from field"""
    global control_group, ui_elements
    offset = cmds.floatField(ui_elements["offset_field"], query=True, value=True)
    slider_value = max(min(offset, 5.0), -5.0)
    cmds.floatSlider(ui_elements["offset_slider"], edit=True, value=slider_value)
    cmds.setAttr(f"{control_group}.offset", offset)

def update_divisions_from_slider(*args):
    """Update divisions from slider"""
    global control_group, ui_elements
    divisions = cmds.intSlider(ui_elements["divisions_slider"], query=True, value=True)
    cmds.intField(ui_elements["divisions_field"], edit=True, value=divisions)
    cmds.setAttr(f"{control_group}.divisions", divisions)

def update_divisions_from_field(*args):
    """Update divisions from field"""
    global control_group, ui_elements
    divisions = cmds.intField(ui_elements["divisions_field"], query=True, value=True)
    slider_value = max(min(divisions, 10), 1)
    cmds.intSlider(ui_elements["divisions_slider"], edit=True, value=slider_value)
    cmds.setAttr(f"{control_group}.divisions", divisions)

def update_keep_faces_together(*args):
    """Update Keep Faces Together"""
    global extrusion_node
    keep_faces = cmds.checkBox(ui_elements["keep_faces_together_checkbox"], query=True, value=True)
    cmds.setAttr(f"{extrusion_node}.keepFacesTogether", keep_faces)

def toggle_shell_visibility(*args):
    """Toggle shell visibility"""
    global shell_object, ui_elements
    if not shell_object or not cmds.objExists(shell_object):
        return
    current_state = cmds.getAttr("shell_Shell.visibility")
    new_state = not current_state
    cmds.setAttr("shell_Shell.visibility", new_state)
    update_toggle_button_state("show_shell", new_state)
    cmds.inViewMessage(assistMessage=f"Shell Visibility: {'ON' if new_state else 'OFF'}", position="topCenter", fade=True)

def toggle_original_visibility(*args):
    """Toggle original visibility"""
    global original_object, ui_elements
    if not original_object or not cmds.objExists(original_object):
        return
    current_state = cmds.getAttr("shell_Original.visibility")
    new_state = not current_state
    cmds.setAttr("shell_Original.visibility", new_state)
    update_toggle_button_state("show_original", new_state)
    cmds.inViewMessage(assistMessage=f"Original Visibility: {'ON' if new_state else 'OFF'}", position="topCenter", fade=True)

def flip_normals():
    """Flip shell normals"""
    global shell_object, normal_state
    if not shell_object or not cmds.objExists(shell_object):
        return
    if normal_state == "normal":
        cmds.polyNormal(shell_object, normalMode=0, userNormalMode=0, constructionHistory=True)
        normal_state = "reversed"
    else:
        cmds.polyNormal(shell_object, normalMode=0, userNormalMode=1, constructionHistory=True)
        normal_state = "normal"
    cmds.select(shell_object)
    cmds.inViewMessage(assistMessage=f"Shell Normals: {normal_state.capitalize()}", position="topCenter", fade=True)

def bake_shell(*args):
    """Bake the shell"""
    global shell_object, original_object, extrusion_node, control_group, last_thickness_value
    
    if not shell_object or not cmds.objExists(shell_object) or not original_object or not cmds.objExists(original_object):
        cmds.warning("Shell or original object not found.")
        return
    
    shell_shape = cmds.listRelatives(shell_object, shapes=True, fullPath=True)[0]
    original_shape = cmds.listRelatives(original_object, shapes=True, fullPath=True)[0]
    try:
        cmds.disconnectAttr(f"{original_shape}.outMesh", f"{shell_shape}.inMesh")
    except:
        pass
    
    if control_group and cmds.objExists(control_group):
        cmds.delete(control_group)
    
    if last_thickness_value < 0:
        if normal_state == "normal":
            cmds.polyNormal(shell_object, normalMode=0, userNormalMode=0)
        cmds.polyNormalPerVertex(shell_object, unFreezeNormal=True)
    else:
        if normal_state == "reversed":
            cmds.polyNormal(shell_object, normalMode=0, userNormalMode=1)
        cmds.polyNormalPerVertex(shell_object, unFreezeNormal=True)
    
    cmds.delete(shell_object, constructionHistory=True)
    
    if cmds.objExists("shell_Shell"):
        cmds.delete("shell_Shell")
    if cmds.objExists("shell_Original"):
        cmds.delete("shell_Original")
    
    remove_original = cmds.checkBox(ui_elements["remove_original_checkbox"], query=True, value=True)
    if remove_original and original_object and cmds.objExists(original_object):
        cmds.delete(original_object)
    else:
        obj_name_base = original_object[:8] if len(original_object) > 8 else original_object
        layer_name = f"{obj_name_base}_ORIGINAL"
        if not cmds.objExists(layer_name):
            cmds.createDisplayLayer(name=layer_name, number=1)
            cmds.setAttr(f"{layer_name}.color", 13)
            cmds.setAttr(f"{layer_name}.visibility", 0)
            cmds.editDisplayLayerMembers(layer_name, original_object)
    
    if cmds.window("dynamicShellUI", exists=True):
        cmds.deleteUI("dynamicShellUI")
    
    cmds.inViewMessage(assistMessage="Shell baked successfully!", position="topCenter", fade=True)
    
    if cmds.objExists(original_object):
        cmds.select(original_object)
        cmds.select(shell_object, add=True)
    else:
        cmds.select(shell_object)
    
    original_object = None
    shell_object = None
    extrusion_node = None
    control_group = None
    ui_elements.clear()

def revert_shell(*args):
    """Revert all changes"""
    global shell_object, original_object, control_group
    
    if not shell_object or not cmds.objExists(shell_object):
        cmds.warning("Shell object not found.")
        return
    
    if shell_object and cmds.objExists(shell_object):
        cmds.delete(shell_object)
    if control_group and cmds.objExists(control_group):
        cmds.delete(control_group)
    if cmds.objExists("shell_Shell"):
        cmds.delete("shell_Shell")
    if cmds.objExists("shell_Original"):
        cmds.delete("shell_Original")
    
    if cmds.window("dynamicShellUI", exists=True):
        cmds.deleteUI("dynamicShellUI")
    
    if original_object and cmds.objExists(original_object):
        cmds.select(original_object)
    
    cmds.inViewMessage(assistMessage="Shell removed. Original object restored.", position="topCenter", fade=True)
    
    original_object = None
    shell_object = None
    extrusion_node = None
    control_group = None
    ui_elements.clear()

def add_to_shelf(*args):
    """Add tool to Maya shelf"""
    current_shelf = mel.eval("$gShelfTopLevel=$gShelfTopLevel;")
    if not current_shelf:
        cmds.warning("Could not find the current shelf.")
        return
    
    current_shelf_tab = mel.eval("tabLayout -q -selectTab $gShelfTopLevel;")
    
    mel.eval(f"""
    shelfButton 
        -parent "{current_shelf_tab}"
        -command "import dynamic_shell_tool as dst; dst.apply_dynamic_shell()"
        -image1 "polyExtrudeFacet.png"
        -label "Dynamic Shell"
        -imageOverlayLabel "Shell"
        -annotation "Create a dynamic shell from selected object"
        -width 35
        -height 35
    """)
    
    cmds.inViewMessage(assistMessage=f"Dynamic Shell tool added to {current_shelf_tab} shelf!", position="topCenter", fade=True)
    cmds.confirmDialog(title='Dynamic Shell Tool Added', message="To save permanently, use File > Save Preferences.", button=['OK'])

def update_toggle_button_state(button_name, state):
    """Update toggle button appearance"""
    global ui_elements
    if button_name in ui_elements:
        button = ui_elements[button_name]
        bg_color = [0.2, 0.6, 0.2] if state else [0.5, 0.5, 0.5]
        cmds.iconTextButton(button, edit=True, backgroundColor=bg_color)

if __name__ == "__main__":
    apply_dynamic_shell()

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
