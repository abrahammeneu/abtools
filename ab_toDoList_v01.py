# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_toDoList_v01.py  (was ab_ToDoList)
"""
To-Do List Window for Maya - Windows Version

:Description:
    Creates a dynamic to-do list window in Maya with persistent storage.
    Notes can be added, checked, renamed, reordered, and deleted.
    Font size, bold style, and background color can be toggled.
    Notes and settings are saved and restored between sessions.

:Author: Script created by ameneu and Claude Sonnet 4
:Date: 2025-06-24
:Version: n01_006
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
WINDOW_ID = "todoListWindowWin"
NOTES_COLUMN = "notesColumn"
COLLAPSE_BUTTON = "collapseButton"
EXPANDABLE_CONTENT = None
DEFAULT_WIDTH = 1000
DEFAULT_HEIGHT = 800
COLLAPSED_WIDTH = 120
COLLAPSED_HEIGHT = 32

# State
IS_COLLAPSED = False
DEFAULT_SPACING = 16
FONT_SIZE_STATE = 1  # 0 = Small, 1 = Normal, 2 = Big
FONT_SIZE = [10, 12, 16][FONT_SIZE_STATE]
FONT_STATE = "plainLabelFont"
COLOR_STATE = 0  # 0=Yellow, 1=White, 2=No Color
DRAGGED_ITEM = None
CLEAR_BACKUP = None

# Appearance
DEFAULT_NOTE_BG_COLOR = (241 / 255.0, 243 / 255.0, 194 / 255.0)
NO_COLOR = (1, 1, 1)
CUSTOM_NOTE_BG_COLOR = (68 / 255.0, 68 / 255.0, 68 / 255.0)

# Button Handles
FONT_BUTTON = None
BOLD_BUTTON = None
COLOR_BUTTON = None

# Windows-specific paths
if os.name == 'nt':  # Windows
    DATA_DIR = os.path.join(os.environ['USERPROFILE'], "Documents", "MayaToDoNotes")
else:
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
    """Set font properties for a note text field."""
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
            widget.setTextMargins(4, 2, 4, 2)
            # Ensure text is not elided (truncated)
            widget.setFrame(True)
    except Exception as e:
        print("Font error:", e)

def toggle_font_size(*args):
    """Toggle between small, normal, and big font sizes."""
    global FONT_SIZE_STATE, FONT_SIZE
    FONT_SIZE_STATE = (FONT_SIZE_STATE + 1) % 3
    FONT_SIZE = [10, 12, 16][FONT_SIZE_STATE]
    label = ["Font: Small", "Font: Normal", "Font: Big"][FONT_SIZE_STATE]
    cmds.button(FONT_BUTTON, edit=True, label=label)
    refresh_note_fonts()
    save_notes_to_file()

def toggle_bold(*args):
    """Toggle bold font style on/off."""
    global FONT_STATE
    FONT_STATE = "plainLabelFont" if FONT_STATE == "boldLabelFont" else "boldLabelFont"
    cmds.button(BOLD_BUTTON, edit=True, label="Bold On" if FONT_STATE == "plainLabelFont" else "Bold Off")
    refresh_note_fonts()
    save_notes_to_file()

def toggle_note_color(*args):
    """Cycle through yellow, white, and no background color."""
    global COLOR_STATE
    COLOR_STATE = (COLOR_STATE + 1) % 3
    label = ["Color: Yellow", "Color: White", "Color: No Color"][COLOR_STATE]
    cmds.button(COLOR_BUTTON, edit=True, label=label)
    refresh_note_backgrounds()
    save_notes_to_file()

def adjust_spacing_size(delta):
    """Adjust spacing between notes."""
    global SPACING_SIZE
    SPACING_SIZE = max(0, SPACING_SIZE + delta)
    refresh_note_fonts()
    save_notes_to_file()

def load_settings():
    """Load saved settings and notes from file."""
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

def save_notes_to_file():
    """Save current notes and settings to file."""
    global WINDOW_POSITION, WINDOW_WIDTH, WINDOW_HEIGHT
    if cmds.window(WINDOW_ID, exists=True):
        pos = cmds.window(WINDOW_ID, query=True, topLeftCorner=True)
        size = cmds.window(WINDOW_ID, query=True, widthHeight=True)
        WINDOW_POSITION = pos
        WINDOW_WIDTH, WINDOW_HEIGHT = size
    
    notes = []
    for row in cmds.columnLayout(NOTES_COLUMN, query=True, childArray=True) or []:
        children = cmds.rowLayout(row, query=True, childArray=True)
        if children and len(children) >= 3:
            checkbox_value = cmds.checkBox(children[0], query=True, value=True)
            text_value = cmds.textField(children[1], query=True, text=True)
            if text_value:
                notes.append({"text": text_value, "done": checkbox_value})
    
    data = {
        "settings": {
            "window_width": WINDOW_WIDTH,
            "window_height": WINDOW_HEIGHT,
            "window_position": WINDOW_POSITION,
            "font_size_state": FONT_SIZE_STATE,
            "font_state": FONT_STATE,
            "color_state": COLOR_STATE,
            "spacing_size": SPACING_SIZE
        },
        "notes": notes
    }
    
    # Ensure directory exists (Windows-safe)
    os.makedirs(DATA_DIR, exist_ok=True)
    
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=2)

def load_notes_from_file():
    """Load and display saved notes."""
    for note_data in NOTES_DATA:
        add_note_row(note_data["text"], note_data["done"])

def refresh_note_fonts():
    """Refresh font settings for all notes."""
    for row in cmds.columnLayout(NOTES_COLUMN, query=True, childArray=True) or []:
        children = cmds.rowLayout(row, query=True, childArray=True)
        if children and len(children) >= 3:
            checkbox = children[0]
            text_field = children[1]
            
            # Check if note is done
            is_done = cmds.checkBox(checkbox, query=True, value=True)
            
            if not is_done:
                # Only update font for non-completed items
                set_note_font(text_field, FONT_STATE, FONT_SIZE)
            else:
                # Re-apply completed appearance
                update_note_appearance(checkbox, text_field, row)
                
        cmds.rowLayout(row, edit=True, height=FONT_SIZE + SPACING_SIZE)

def refresh_note_backgrounds():
    """Refresh background colors for all notes."""
    for row in cmds.columnLayout(NOTES_COLUMN, query=True, childArray=True) or []:
        if COLOR_STATE == 0:  # Yellow
            cmds.rowLayout(row, edit=True, backgroundColor=DEFAULT_NOTE_BG_COLOR)
        elif COLOR_STATE == 1:  # White
            cmds.rowLayout(row, edit=True, backgroundColor=NO_COLOR)
        else:  # No Color
            cmds.rowLayout(row, edit=True, backgroundColor=CUSTOM_NOTE_BG_COLOR)

def update_note_appearance(checkbox, text_field, row, *args):
    """Update note appearance when checkbox state changes."""
    is_checked = cmds.checkBox(checkbox, query=True, value=True)
    
    # Update text field appearance
    try:
        ptr = omui.MQtUtil.findControl(text_field)
        if ptr:
            widget = wrapInstance(int(ptr), QtWidgets.QLineEdit)
            if is_checked:
                # Gray out and strike through for completed items
                widget.setStyleSheet("""
                    QLineEdit {
                        color: #666666;
                        background-color: rgba(100, 100, 100, 0.3);
                    }
                """)
                # Add strikethrough effect
                font = widget.font()
                font.setStrikeOut(True)
                widget.setFont(font)
            else:
                # Normal appearance
                widget.setStyleSheet("")
                font = widget.font()
                font.setStrikeOut(False)
                widget.setFont(font)
                # Re-apply normal font settings
                set_note_font(text_field, FONT_STATE, FONT_SIZE)
    except Exception as e:
        print("Appearance update error:", e)
    
    save_notes_to_file()

def add_note_row(text, done=False):
    """Add a new note row to the UI."""
    row = cmds.rowLayout(numberOfColumns=3, parent=NOTES_COLUMN, 
                        height=FONT_SIZE + SPACING_SIZE,
                        width=940,  # Increased width
                        columnWidth3=[30, 875, 35],  # Much wider text field
                        columnAttach3=['left', 'both', 'right'],
                        columnOffset3=[5, 0, 5])
    
    checkbox = cmds.checkBox(label="", value=done, parent=row, width=25)
    
    text_field = cmds.textField(text=text, parent=row, enterCommand=save_notes_to_file,
                              changeCommand=save_notes_to_file, width=875)
    
    # Set checkbox change command after creating text field
    cmds.checkBox(checkbox, edit=True, 
                  changeCommand=lambda *args: update_note_appearance(checkbox, text_field, row))
    
    cmds.popupMenu(parent=text_field)
    cmds.menuItem(label="Duplicate", command=lambda *args: duplicate_note(text_field))
    cmds.menuItem(label="Delete", command=lambda *args: delete_note(row))
    
    delete_btn = cmds.button(label="X", width=30, height=20, parent=row,
                           command=lambda *args: delete_note(row),
                           backgroundColor=(0.8, 0.2, 0.2))
    
    set_note_font(text_field, FONT_STATE, FONT_SIZE)
    
    # Apply initial appearance based on done state
    if done:
        update_note_appearance(checkbox, text_field, row)
    
    if COLOR_STATE == 0:
        cmds.rowLayout(row, edit=True, backgroundColor=DEFAULT_NOTE_BG_COLOR)
    elif COLOR_STATE == 1:
        cmds.rowLayout(row, edit=True, backgroundColor=NO_COLOR)
    else:
        cmds.rowLayout(row, edit=True, backgroundColor=CUSTOM_NOTE_BG_COLOR)

def prompt_multiple_notes(*args):
    """Prompt user to add multiple notes at once."""
    result = cmds.promptDialog(
        title="Add Multiple Notes",
        message="Enter notes (one per line):",
        button=["Add", "Cancel"],
        defaultButton="Add",
        cancelButton="Cancel",
        style="text"
    )
    
    if result == "Add":
        text = cmds.promptDialog(query=True, text=True)
        if text:
            lines = text.strip().split('\n')
            for line in lines:
                if line.strip():
                    add_note_row(line.strip())
            save_notes_to_file()

def duplicate_note(text_field):
    """Duplicate the selected note."""
    text = cmds.textField(text_field, query=True, text=True)
    add_note_row(text + " (copy)")
    save_notes_to_file()

def delete_note(row):
    """Delete a note row."""
    cmds.deleteUI(row)
    save_notes_to_file()

def clear_done_notes_with_backup(*args):
    """Clear all completed notes with backup capability."""
    global CLEAR_BACKUP
    CLEAR_BACKUP = []
    
    for row in cmds.columnLayout(NOTES_COLUMN, query=True, childArray=True) or []:
        children = cmds.rowLayout(row, query=True, childArray=True)
        if children and len(children) >= 3:
            if cmds.checkBox(children[0], query=True, value=True):
                text = cmds.textField(children[1], query=True, text=True)
                CLEAR_BACKUP.append({"text": text, "done": True})
                cmds.deleteUI(row)
    
    save_notes_to_file()

def clear_all_notes_with_backup(*args):
    """Clear all notes with backup capability."""
    global CLEAR_BACKUP
    CLEAR_BACKUP = []
    
    for row in cmds.columnLayout(NOTES_COLUMN, query=True, childArray=True) or []:
        children = cmds.rowLayout(row, query=True, childArray=True)
        if children and len(children) >= 3:
            checkbox_value = cmds.checkBox(children[0], query=True, value=True)
            text = cmds.textField(children[1], query=True, text=True)
            CLEAR_BACKUP.append({"text": text, "done": checkbox_value})
    
    cmds.deleteUI(cmds.columnLayout(NOTES_COLUMN, query=True, childArray=True) or [])
    save_notes_to_file()

def undo_clear_notes(*args):
    """Restore cleared notes from backup."""
    global CLEAR_BACKUP
    if CLEAR_BACKUP:
        for note_data in CLEAR_BACKUP:
            add_note_row(note_data["text"], note_data["done"])
        CLEAR_BACKUP = None
        save_notes_to_file()

def toggle_collapse(*args):
    """Toggle window collapse/expand state."""
    global IS_COLLAPSED, PREVIOUS_SIZE, POSITION_EXPANDED, POSITION_COLLAPSED
    
    if IS_COLLAPSED:
        # Expand
        cmds.window(WINDOW_ID, edit=True, widthHeight=PREVIOUS_SIZE)
        cmds.window(WINDOW_ID, edit=True, topLeftCorner=POSITION_EXPANDED)
        cmds.button(COLLAPSE_BUTTON, edit=True, label="< HIDE")
        IS_COLLAPSED = False
    else:
        # Collapse
        PREVIOUS_SIZE = cmds.window(WINDOW_ID, query=True, widthHeight=True)
        POSITION_EXPANDED = cmds.window(WINDOW_ID, query=True, topLeftCorner=True)
        cmds.window(WINDOW_ID, edit=True, widthHeight=(COLLAPSED_WIDTH, COLLAPSED_HEIGHT))
        cmds.button(COLLAPSE_BUTTON, edit=True, label="SHOW >")
        IS_COLLAPSED = True
    
    update_collapse_state(IS_COLLAPSED)
    save_notes_to_file()

def update_collapse_state(collapsed):
    """Update UI visibility based on collapse state."""
    cmds.columnLayout(EXPANDABLE_CONTENT, edit=True, visible=not collapsed)
    cmds.window(WINDOW_ID, edit=True, sizeable=not collapsed)

def show_help_info(*args):
    """Display help information about the script."""
    help_text = """<b>To-Do List for Maya - Windows Version</b><br><br>
    
    <b>What this script does:</b><br>
    Creates a persistent to-do list window in Maya that saves your notes between sessions.<br><br>
    
    <b>How it works:</b><br>
    • Click '+ Add Notes' to add new tasks (one per line)<br>
    • Check boxes to mark tasks as complete<br>
    • Right-click notes to duplicate or delete them<br>
    • Use 'Clear Done' to remove completed tasks<br>
    • Use 'Clear All' to remove all tasks<br>
    • 'Undo Clear' restores the last cleared items<br>
    • Adjust spacing, font size, bold, and colors<br>
    • Click '< HIDE' to collapse the window<br>
    • All settings and notes are automatically saved<br><br>
    
    <b>Notes are saved to:</b><br>
    %USERPROFILE%\\Documents\\MayaToDoNotes\\todo_data.json<br><br>
    
    Created by ameneu and AI<br>
    June 2025 - Version n01_006
    """
    
    cmds.confirmDialog(
        title="Help - To-Do List",
        message=help_text,
        button=["OK"],
        defaultButton="OK"
    )

def todo_list_ui():
    """Main function to create the To-Do List UI."""
    global NOTES_COLUMN, COLLAPSE_BUTTON, FONT_BUTTON, BOLD_BUTTON, COLOR_BUTTON, EXPANDABLE_CONTENT
    
    load_settings()
    
    if cmds.window(WINDOW_ID, exists=True):
        cmds.deleteUI(WINDOW_ID, window=True)

    # Ensure data directory exists (Windows-safe)
    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR)

    cmds.window(WINDOW_ID, title="To-Do List - Windows Version", sizeable=True, 
                widthHeight=(WINDOW_WIDTH, WINDOW_HEIGHT))
    
    # Main column with row weight to give more space to notes
    main_col = cmds.columnLayout(adjustableColumn=True, rowSpacing=5)

    # Top control row
    top_row = cmds.rowLayout(numberOfColumns=2, parent=main_col, 
                           columnWidth2=[490, 500])  # Increased second column width
    
    # First sub-row with main controls
    controls_row = cmds.rowLayout(numberOfColumns=5, width=490, parent=top_row,
                                columnWidth5=[100, 120, 90, 90, 90])
    COLLAPSE_BUTTON = cmds.button(label="< HIDE", width=100, height=26, command=toggle_collapse,
                                backgroundColor=(0.7, 0.7, 0.7), parent=controls_row, 
                                annotation="Collapse/Expand Window")
    cmds.button(label="+ Add Notes", width=120, height=26, command=prompt_multiple_notes,
                backgroundColor=(0, 0.588, 1), parent=controls_row)
    cmds.button(label="Clear Done", width=90, height=26, command=clear_done_notes_with_backup,
                backgroundColor=(0.9, 0.5, 0.0), parent=controls_row)
    cmds.button(label="Clear All", width=90, height=26, command=clear_all_notes_with_backup,
                backgroundColor=(204/255.0, 106/255.0, 85/255.0), parent=controls_row)
    cmds.button(label="Undo Clear", width=90, height=26, command=undo_clear_notes,
                backgroundColor=(0.7, 0.7, 0.7), parent=controls_row)
    
    # Second sub-row with formatting controls - separate row layouts to avoid columnWidth7 error
    format_row = cmds.rowLayout(numberOfColumns=2, parent=top_row)
    
    # Spacing controls
    spacing_sub = cmds.rowLayout(numberOfColumns=3, parent=format_row,
                               columnWidth3=[50, 25, 25])
    cmds.text(label="Space:", parent=spacing_sub, align='right')
    cmds.button(label="-", width=25, height=26, command=lambda *args: adjust_spacing_size(-1), parent=spacing_sub)
    cmds.button(label="+", width=25, height=26, command=lambda *args: adjust_spacing_size(1), parent=spacing_sub)
    
    # Font and color controls
    font_sub = cmds.rowLayout(numberOfColumns=4, parent=format_row,
                            columnWidth4=[90, 70, 110, 45])
    FONT_BUTTON = cmds.button(label=["Font: Small", "Font: Normal", "Font: Big"][FONT_SIZE_STATE],
                            width=90, height=26, command=toggle_font_size, parent=font_sub)
    BOLD_BUTTON = cmds.button(label="Bold On" if FONT_STATE == "plainLabelFont" else "Bold Off",
                            width=70, height=26, command=toggle_bold, parent=font_sub)
    COLOR_BUTTON = cmds.button(label=["Color: Yellow", "Color: White", "Color: No Color"][COLOR_STATE],
                             width=110, height=26, command=toggle_note_color, parent=font_sub)
    cmds.button(label="Help", width=45, height=26, command=show_help_info, parent=font_sub,
                backgroundColor=(0.5, 0.5, 0.5))

    # Expandable content area
    EXPANDABLE_CONTENT = cmds.columnLayout(adjustableColumn=True, parent=main_col)
    
    # Notes area with scrolling - both horizontal and vertical
    scroll_layout = cmds.scrollLayout(
        horizontalScrollBarThickness=16,  # Enable horizontal scrollbar
        verticalScrollBarThickness=16,
        parent=EXPANDABLE_CONTENT,
        childResizable=False,  # Prevent child from auto-resizing
        height=750  # Double the height for ~80 visible notes
    )
    # Fixed width column to ensure consistent note display
    NOTES_COLUMN = cmds.columnLayout(adjustableColumn=False, parent=scroll_layout,
                                   width=950)  # Increased width for longer notes
    cmds.setParent('..')

    cmds.showWindow(WINDOW_ID)
    cmds.window(WINDOW_ID, edit=True, topLeftCorner=WINDOW_POSITION)

    update_collapse_state(False)
    load_notes_from_file()

# Auto-execute
todo_list_ui()

# ── Callable entry point ──────────────────────────────────────────────────
show = show_help_info  # alias
