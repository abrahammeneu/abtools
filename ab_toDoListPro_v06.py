# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_toDoListPro_v06.py  (was ab_Notes)
"""
Creates a dynamic to-do list window in Maya with persistent storage.
Notes can be added, checked, renamed, reordered, and deleted.
Font size, bold style, and background color can be toggled.
Notes and settings are saved and restored between sessions.
Version: v06_002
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
import json
from maya import OpenMayaUI as omui

# Window Setup
WINDOW_ID = "todoListWindow"
NOTES_COLUMN = "notesColumn"
COLLAPSE_BUTTON = "collapseButton"
EXPANDABLE_CONTENT = None
DEFAULT_WIDTH = 650
DEFAULT_HEIGHT = 400
COLLAPSED_WIDTH = 80
COLLAPSED_HEIGHT = 26

# State
IS_COLLAPSED = False
DEFAULT_SPACING = 16
# Font settings: 0 = Small, 1 = Normal, 2 = Big
FONT_SIZE_STATE = 1  # Default is Normal
FONT_SIZE = [10, 12, 16][FONT_SIZE_STATE]
FONT_STATE = "plainLabelFont"
COLOR_STATE = 0  # 0=Yellow, 1=White, 2=No Color
DRAGGED_ITEM = None

# Backup for undo (for Clear All or Clear Done)
CLEAR_BACKUP = None

# Appearance
DEFAULT_NOTE_BG_COLOR = (241/255.0, 243/255.0, 194/255.0)  # Yellow
NO_COLOR = (1, 1, 1)  # White
CUSTOM_NOTE_BG_COLOR = (68/255.0, 68/255.0, 68/255.0)  # Dark gray for "No Color"

# Button Handles
FONT_BUTTON = None
BOLD_BUTTON = None
COLOR_BUTTON = None

# Paths
DATA_DIR = os.path.join(os.path.expanduser("~"), "Documents", "MayaToDoNotes")
DATA_FILE = os.path.join(DATA_DIR, "todo_data.json")

# Position and Size
DEFAULT_POSITION = (380, 515)
WINDOW_WIDTH = DEFAULT_WIDTH
WINDOW_HEIGHT = DEFAULT_HEIGHT
WINDOW_POSITION = DEFAULT_POSITION
PREVIOUS_SIZE = (DEFAULT_WIDTH, DEFAULT_HEIGHT)
POSITION_EXPANDED = DEFAULT_POSITION
POSITION_COLLAPSED = DEFAULT_POSITION
SPACING_SIZE = DEFAULT_SPACING
NOTES_DATA = []

def set_note_font(text_field_name, font_style, point_size):
    """Sets the font properties for a note's text field."""
    try:
        ptr = omui.MQtUtil.findControl(text_field_name)
        if ptr:
            widget = wrapInstance(int(ptr), QtWidgets.QLineEdit)
            font = widget.font()
            font.setFamily("Arial")
            font.setPointSize(point_size)
            font.setBold(font_style == "boldLabelFont")
            widget.setFont(font)
            widget.setCursorPosition(0)
            widget.setTextMargins(2, 2, 2, 2)
    except Exception as e:
        print("Font error:", e)

def toggle_font_size(*args):
    """Cycles through small, normal, and big font sizes."""
    global FONT_SIZE_STATE, FONT_SIZE
    FONT_SIZE_STATE = (FONT_SIZE_STATE + 1) % 3
    FONT_SIZE = [10, 12, 16][FONT_SIZE_STATE]
    label = ["Font: Small", "Font: Normal", "Font: Big"][FONT_SIZE_STATE]
    cmds.button(FONT_BUTTON, edit=True, label=label)
    refresh_note_fonts()
    save_notes_to_file()

def toggle_bold(*args):
    """Toggles bold font style on or off."""
    global FONT_STATE
    FONT_STATE = "plainLabelFont" if FONT_STATE == "boldLabelFont" else "boldLabelFont"
    cmds.button(BOLD_BUTTON, edit=True, label="Bold On" if FONT_STATE == "plainLabelFont" else "Bold Off")
    refresh_note_fonts()
    save_notes_to_file()

def toggle_note_color(*args):
    """Cycles through note background colors: Yellow, White, No Color."""
    global COLOR_STATE
    COLOR_STATE = (COLOR_STATE + 1) % 3
    label = ["Color: Yellow", "Color: White", "Color: No Color"][COLOR_STATE]
    cmds.button(COLOR_BUTTON, edit=True, label=label)
    refresh_note_backgrounds()
    save_notes_to_file()

def adjust_spacing_size(delta):
    """Adjusts the spacing size of notes. Minimum spacing can now go down to 0."""
    global SPACING_SIZE
    SPACING_SIZE = max(0, SPACING_SIZE + delta)
    refresh_note_fonts()
    save_notes_to_file()

def load_settings():
    """Loads settings and notes data from the JSON file."""
    global WINDOW_WIDTH, WINDOW_HEIGHT, WINDOW_POSITION, FONT_SIZE, FONT_STATE, COLOR_STATE, SPACING_SIZE, PREVIOUS_SIZE, POSITION_EXPANDED, NOTES_DATA, FONT_SIZE_STATE
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r") as f:
            try:
                data = json.load(f)
                settings = data.get("settings", {})
                WINDOW_WIDTH = settings.get("window_width", DEFAULT_WIDTH)
                WINDOW_HEIGHT = settings.get("window_height", DEFAULT_HEIGHT)
                WINDOW_POSITION = settings.get("window_position", DEFAULT_POSITION)
                FONT_SIZE_STATE = settings.get("font_size_state", 1)
                FONT_SIZE = [10, 12, 16][FONT_SIZE_STATE]
                FONT_STATE = settings.get("font_state", "plainLabelFont")
                COLOR_STATE = settings.get("color_state", 0)
                SPACING_SIZE = settings.get("spacing_size", DEFAULT_SPACING)
                PREVIOUS_SIZE = (WINDOW_WIDTH, WINDOW_HEIGHT)
                POSITION_EXPANDED = WINDOW_POSITION
                NOTES_DATA = data.get("notes", [])
            except Exception as e:
                print("Failed to load settings:", e)
                NOTES_DATA = []
    else:
        NOTES_DATA = []

def todo_list_ui():
    """Creates and displays the to-do list UI window."""
    global NOTES_COLUMN, COLLAPSE_BUTTON, FONT_BUTTON, BOLD_BUTTON, COLOR_BUTTON, EXPANDABLE_CONTENT
    load_settings()
    if cmds.window(WINDOW_ID, exists=True):
        cmds.deleteUI(WINDOW_ID, window=True)

    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR)

    cmds.window(WINDOW_ID, title="To-Do List", sizeable=True, widthHeight=(WINDOW_WIDTH, WINDOW_HEIGHT))
    main_col = cmds.columnLayout(adjustableColumn=True)
    
    # --- Top Fixed Buttons Area in a single row ---
    top_row = cmds.rowLayout(numberOfColumns=5, parent=main_col,
                              columnWidth5=[80, 150, 100, 100, 100])
    global COLLAPSE_BUTTON
    COLLAPSE_BUTTON = cmds.button(label="< HIDE", width=80, height=26, command=toggle_collapse,
                                  backgroundColor=(0.7, 0.7, 0.7), parent=top_row, annotation="Collapse")
    cmds.button(label="+ Add Notes", width=150, height=26, command=prompt_multiple_notes,
                backgroundColor=(0, 0.588, 1), parent=top_row)
    cmds.button(label="Clear Done", width=100, height=26, command=clear_done_notes_with_backup,
                backgroundColor=(0.9, 0.5, 0.0), parent=top_row)
    cmds.button(label="Clear All", width=100, height=26, command=clear_all_notes_with_backup,
                backgroundColor=(1, 0, 0), parent=top_row)
    cmds.button(label="Undo", width=100, height=26, command=undo_clear_notes,
                backgroundColor=(0.4, 0.8, 0.4), parent=top_row)

    # --- Expandable Content (notes and other controls) ---
    EXPANDABLE_CONTENT = cmds.columnLayout(adjustableColumn=True, parent=main_col)
    NOTES_COLUMN = cmds.columnLayout(adjustableColumn=True, parent=EXPANDABLE_CONTENT)
    cmds.separator(style='single', parent=EXPANDABLE_CONTENT)

    # Bottom row for spacing and font controls
    bottom_row = cmds.rowLayout(numberOfColumns=6, adjustableColumn=2, parent=EXPANDABLE_CONTENT)
    cmds.text(label="Spacing:", parent=bottom_row)
    cmds.button(label="-", width=30, command=lambda *args: adjust_spacing_size(-1), parent=bottom_row)
    cmds.button(label="+", width=30, command=lambda *args: adjust_spacing_size(1), parent=bottom_row)
    FONT_BUTTON = cmds.button(label=["Font: Small", "Font: Normal", "Font: Big"][FONT_SIZE_STATE],
                              width=90, command=toggle_font_size, parent=bottom_row)
    BOLD_BUTTON = cmds.button(label="Bold On" if FONT_STATE == "plainLabelFont" else "Bold Off",
                              width=70, command=toggle_bold, parent=bottom_row)
    COLOR_BUTTON = cmds.button(label=["Color: Yellow", "Color: White", "Color: No Color"][COLOR_STATE],
                               width=110, command=toggle_note_color, parent=bottom_row)

    cmds.showWindow(WINDOW_ID)
    cmds.window(WINDOW_ID, edit=True, topLeftCorner=WINDOW_POSITION)

    update_collapse_state(False)
    load_notes_from_file()

def refresh_note_fonts():
    """Refreshes the font settings for all notes."""
    children = cmds.layout(NOTES_COLUMN, query=True, childArray=True)
    for child in children or []:
        annotation = cmds.layout(child, query=True, annotation=True)
        if annotation:
            text_field = annotation.split("textField=")[1]
            cmds.textField(text_field, edit=True, height=SPACING_SIZE + 12)
            set_note_font(text_field, FONT_STATE, FONT_SIZE)

def refresh_note_backgrounds():
    """Refreshes the background colors for all notes."""
    children = cmds.layout(NOTES_COLUMN, query=True, childArray=True)
    for child in children or []:
        annotation = cmds.layout(child, query=True, annotation=True)
        checkbox = annotation.split("checkBox=")[1].split(",")[0]
        text_field = annotation.split("textField=")[1]
        is_checked = cmds.checkBox(checkbox, query=True, value=True)
        if is_checked:
            color = (0.5, 0.5, 0.5)
        else:
            color = [DEFAULT_NOTE_BG_COLOR, NO_COLOR, CUSTOM_NOTE_BG_COLOR][COLOR_STATE]
        cmds.textField(text_field, edit=True, backgroundColor=color)

def add_note_ui(note_text, completed=False):
    """Adds a new note to the UI."""
    note_layout = cmds.rowLayout(numberOfColumns=4, parent=NOTES_COLUMN, adjustableColumn=2)
    check_box = cmds.checkBox(label='', value=completed,
                              changeCommand=lambda x: toggle_note_completion(note_layout))
    text_field = cmds.textField(
        text=note_text,
        editable=False,
        width=200,
        height=SPACING_SIZE + 12,
        backgroundColor=(0.5, 0.5, 0.5) if completed else [DEFAULT_NOTE_BG_COLOR, NO_COLOR, CUSTOM_NOTE_BG_COLOR][COLOR_STATE],
        dragCallback=start_drag,
        dropCallback=drop
    )
    rename_button = cmds.button(label='R', width=25, command=lambda *args: rename_note(note_layout))
    delete_button = cmds.button(label='X', width=25, command=lambda *args: delete_note(note_layout))
    cmds.layout(note_layout, edit=True, annotation=f"checkBox={check_box}, textField={text_field}")
    set_note_font(text_field, FONT_STATE, FONT_SIZE)

def toggle_note_completion(note_layout):
    """Toggles the completion state of a note."""
    children = cmds.layout(note_layout, query=True, childArray=True)
    check_box, text_field = children[0], children[1]
    is_checked = cmds.checkBox(check_box, query=True, value=True)
    color = (0.5, 0.5, 0.5) if is_checked else [DEFAULT_NOTE_BG_COLOR, NO_COLOR, CUSTOM_NOTE_BG_COLOR][COLOR_STATE]
    cmds.textField(text_field, edit=True, backgroundColor=color)
    save_notes_to_file()

def rename_note(layout):
    """Renames an existing note."""
    children = cmds.layout(layout, query=True, childArray=True)
    text_field = children[1]
    current = cmds.textField(text_field, query=True, text=True)
    result = cmds.promptDialog(title="Rename Note", message="New name:",
                               button=["OK", "Cancel"], defaultButton="OK", cancelButton="Cancel",
                               dismissString="Cancel", text=current)
    if result == "OK":
        new_text = cmds.promptDialog(query=True, text=True)
        cmds.textField(text_field, edit=True, text=new_text)
        save_notes_to_file()

def delete_note(layout):
    """Deletes a note from the UI."""
    cmds.deleteUI(layout)
    save_notes_to_file()

def clear_all_notes():
    """Clears all notes from the UI."""
    for child in cmds.layout(NOTES_COLUMN, query=True, childArray=True) or []:
        cmds.deleteUI(child)
    save_notes_to_file()

def clear_all_notes_with_backup(*args):
    """Backs up all current notes and then clears them."""
    global CLEAR_BACKUP
    CLEAR_BACKUP = []
    for child in cmds.layout(NOTES_COLUMN, query=True, childArray=True) or []:
        annotation = cmds.layout(child, query=True, annotation=True)
        checkbox = annotation.split("checkBox=")[1].split(",")[0]
        text_field = annotation.split("textField=")[1]
        CLEAR_BACKUP.append({
            "text": cmds.textField(text_field, query=True, text=True),
            "checked": cmds.checkBox(checkbox, query=True, value=True)
        })
    clear_all_notes()

def clear_done_notes_with_backup(*args):
    """Backs up done notes and clears only those marked as completed."""
    global CLEAR_BACKUP
    CLEAR_BACKUP = []
    children = cmds.layout(NOTES_COLUMN, query=True, childArray=True) or []
    for child in children[:]:
        annotation = cmds.layout(child, query=True, annotation=True)
        checkbox = annotation.split("checkBox=")[1].split(",")[0]
        if cmds.checkBox(checkbox, query=True, value=True):
            text_field = annotation.split("textField=")[1]
            CLEAR_BACKUP.append({
                "text": cmds.textField(text_field, query=True, text=True),
                "checked": True
            })
            cmds.deleteUI(child)
    save_notes_to_file()

def undo_clear_notes(*args):
    """Restores the notes that were cleared (if available)."""
    global CLEAR_BACKUP
    if CLEAR_BACKUP:
        for note in CLEAR_BACKUP:
            add_note_ui(note["text"], completed=note.get("checked", False))
        CLEAR_BACKUP = None
        save_notes_to_file()

def start_drag(control, *_):
    """Initiates dragging a note."""
    global DRAGGED_ITEM
    DRAGGED_ITEM = cmds.layout(cmds.textField(control, query=True, parent=True), query=True, name=True)

def drop(control, dropControl, *_):
    """Handles dropping a note to reorder it."""
    global DRAGGED_ITEM
    drop_parent = cmds.layout(cmds.textField(dropControl, query=True, parent=True), query=True, name=True)
    if DRAGGED_ITEM != drop_parent:
        children = cmds.layout(NOTES_COLUMN, query=True, childArray=True)
        if DRAGGED_ITEM in children and drop_parent in children:
            drag_index = children.index(DRAGGED_ITEM)
            drop_index = children.index(drop_parent)
            if drag_index < drop_index:
                cmds.layout(DRAGGED_ITEM, edit=True, parent=NOTES_COLUMN, before=drop_parent)
            else:
                cmds.layout(DRAGGED_ITEM, edit=True, parent=NOTES_COLUMN, after=drop_parent)
    DRAGGED_ITEM = None
    save_notes_to_file()

def save_notes_to_file():
    """Saves all notes and settings to a JSON file."""
    notes = []
    for child in cmds.layout(NOTES_COLUMN, query=True, childArray=True) or []:
        annotation = cmds.layout(child, query=True, annotation=True)
        checkbox = annotation.split("checkBox=")[1].split(",")[0]
        text_field = annotation.split("textField=")[1]
        notes.append({
            "text": cmds.textField(text_field, query=True, text=True),
            "checked": cmds.checkBox(checkbox, query=True, value=True)
        })
    if IS_COLLAPSED:
        width, height = PREVIOUS_SIZE
        position = POSITION_EXPANDED
    else:
        width = cmds.window(WINDOW_ID, query=True, width=True)
        height = cmds.window(WINDOW_ID, query=True, height=True)
        position = cmds.window(WINDOW_ID, query=True, topLeftCorner=True)
    settings = {
        "window_width": width,
        "window_height": height,
        "window_position": position,
        "font_size_state": FONT_SIZE_STATE,
        "font_state": FONT_STATE,
        "color_state": COLOR_STATE,
        "spacing_size": SPACING_SIZE
    }
    with open(DATA_FILE, "w") as f:
        json.dump({"settings": settings, "notes": notes}, f, indent=2)

def load_notes_from_file():
    """Loads notes from the saved data into the UI."""
    for note in NOTES_DATA:
        add_note_ui(note["text"], completed=note.get("checked", False))

def prompt_multiple_notes(*args):
    """Opens a dialog to add multiple notes at once."""
    if cmds.window("multiNotePromptWindow", exists=True):
        cmds.deleteUI("multiNotePromptWindow", window=True)

    def add_and_clear():
        text = cmds.textField(note_text_field, query=True, text=True)
        for line in text.split("\n"):
            if line.strip():
                add_note_ui(line.strip(), completed=False)
        cmds.textField(note_text_field, edit=True, text="")
        cmds.setFocus(note_text_field)
        save_notes_to_file()

    cmds.window("multiNotePromptWindow", title="Enter Multiple Notes", sizeable=True)
    cmds.columnLayout(adjustableColumn=True)
    note_text_field = cmds.textField(width=300, height=100, enterCommand=lambda x: add_and_clear())
    cmds.button(label="Add Notes", command=lambda *args: add_and_clear())
    cmds.button(label="Close", command=lambda *args: cmds.deleteUI("multiNotePromptWindow", window=True))
    cmds.showWindow("multiNotePromptWindow")
    cmds.setFocus(note_text_field)

def toggle_collapse(*args):
    """Toggles the collapsed state of the window."""
    global IS_COLLAPSED, PREVIOUS_SIZE, POSITION_EXPANDED, POSITION_COLLAPSED
    if not IS_COLLAPSED:
        PREVIOUS_SIZE = (
            cmds.window(WINDOW_ID, query=True, width=True),
            cmds.window(WINDOW_ID, query=True, height=True)
        )
        POSITION_EXPANDED = cmds.window(WINDOW_ID, query=True, topLeftCorner=True)
    else:
        POSITION_COLLAPSED = cmds.window(WINDOW_ID, query=True, topLeftCorner=True)
    IS_COLLAPSED = not IS_COLLAPSED
    update_collapse_state(IS_COLLAPSED)

def update_collapse_state(collapse):
    """Updates the UI based on the collapsed state."""
    if collapse:
        cmds.window(WINDOW_ID, edit=True, widthHeight=(COLLAPSED_WIDTH, COLLAPSED_HEIGHT))
        cmds.window(WINDOW_ID, edit=True, topLeftCorner=POSITION_COLLAPSED)
        cmds.layout(EXPANDABLE_CONTENT, edit=True, visible=False, enable=False)
        cmds.button(COLLAPSE_BUTTON, edit=True, label="> SHOW", backgroundColor=(1, 0.819, 0))
    else:
        cmds.window(WINDOW_ID, edit=True, widthHeight=PREVIOUS_SIZE)
        cmds.window(WINDOW_ID, edit=True, topLeftCorner=POSITION_EXPANDED)
        cmds.layout(EXPANDABLE_CONTENT, edit=True, visible=True, enable=True)
        cmds.button(COLLAPSE_BUTTON, edit=True, label="< HIDE", backgroundColor=(0.7, 0.7, 0.7))
        refresh_note_fonts()
        refresh_note_backgrounds()

# Auto-execute
todo_list_ui()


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
