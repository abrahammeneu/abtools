#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AB Maya Scripts Upgrade Tool
=============================
Transforms all Maya Python scripts to:
  * Maya 2024 AND Maya 2026 (PySide2/PySide6) compatibility
  * Linux + Windows path compatibility
  * Close-on-click-away for all floating windows
  * Consistent show() entry point callable by name
  * New ab_lowerCamelCase_v## naming convention

Usage:  python3 upgrade_scripts.py
Output: /sessions/laughing-tender-keller/mnt/ab_scripts_new_2026/
"""

import os
import re
import shutil

SRC = "/sessions/laughing-tender-keller/mnt/ab_scripts"
DST = "/sessions/laughing-tender-keller/mnt/ab_scripts_new_2026"

# ------------------------------------------------------------------
# Rename mapping  (old stem → new stem)
# Keys that map to None are MEL dumps / duplicates → SKIP
# ------------------------------------------------------------------
NAME_MAP = {
    "ab_3PointLight":           "ab_3pointLight_v01",
    "ab_AIReferenceRig":        "ab_aiReferenceRig_v01",
    "ab_Annotator":             "ab_annotator_v01",
    "ab_ArnoldBackdrop":        "ab_arnoldBackdrop_v01",
    "ab_ArnoldLookDev":         "ab_arnoldLookDev_v01",
    "ab_ArnoldRenderStats":     "ab_arnoldRenderStats_v01",
    "ab_ArnoldStudio":          None,   # MEL dump
    "ab_ArnoldStudio2":         "ab_arnoldStudio_v02",
    "ab_ArnoldStudio_v3":       "ab_workWeekTracker_v04",  # misnamed — real content is WWTracker
    "ab_AutoTubeCenterline":    "ab_autoTubeCenterline_v01",
    "ab_CamRefArt":             "ab_camRefArt_v01",
    "ab_CamRefArt_compact":     "ab_camRefArtCompact_v01",
    "ab_ClipboardToPlane":      "ab_clipboardToPlane_v01",
    "ab_CollapsibleGroupBox":   "ab_cameraViewManager_v01",  # misnamed — real content is Camera View Mgr
    "ab_CreaseMaster":          "ab_creaseMaster_v01",
    "ab_DeleteHidden":          None,   # duplicate of ab_RubberBand
    "ab_DistributeX":           "ab_distributeX_v01",
    "ab_DynamicExtrusion":      "ab_dynamicExtrusion_v01",
    "ab_DynamicShell":          "ab_dynamicShell_v01",
    "ab_EdgeFlow":              None,   # MEL dump
    "ab_EdgeLoopToCorner":      "ab_edgeLoopToCorner_v01",
    "ab_EdgeNavigator":         "ab_edgeNavigator_v01",
    "ab_Flow_v05":              "ab_flow_v05",
    "ab_GifItPro_full":         None,   # 1700+ lines of MEL history, GifItPro_v10 is the real version
    "ab_GifItPro_v10":          "ab_gifItPro_v10",
    "ab_HDRI_PolyHaven":        None,   # MEL dump
    "ab_HightRef":              "ab_heightRef_v01",   # fix typo "Hight" → "Height"
    "ab_HullCutter":            "ab_hullCutter_v01",
    "ab_IkeaBrowser_n01_001":   "ab_ikeaBrowser_v01",
    "ab_MarkingMenu":           "ab_markingMenu_v01",
    "ab_MeshDiff":              "ab_meshDiff_v01",
    "ab_MeshTopologyAnalyzer":  "ab_meshTopologyAnalyzer_v01",
    "ab_MeshUnfolder":          "ab_meshUnfolder_v01",
    "ab_Notes":                 "ab_toDoListPro_v06",  # to-do list v06 (different from ab_ToDoList)
    "ab_RenameObject":          "ab_renameObject_v01",
    "ab_RopeCenterline":        "ab_ropeCenterline_v01",
    "ab_RopeEdgeRing":          "ab_ropeEdgeRing_v01",
    "ab_RopeSimpleUI":          "ab_ropeSimple_v01",
    "ab_RubberBand":            "ab_rubberBand_v01",
    "ab_SceneCleanup":          "ab_sceneCleanup_v01",
    "ab_ScriptCollector":       "ab_scriptCollector_v02",
    "ab_ScriptCollector_v2":    "ab_workWeekTracker_v05",
    "ab_ScriptCollector_v3":    "ab_workWeekTracker_v03",
    "ab_ScriptCollector_v4":    "ab_workWeekTracker_v06",
    "ab_ShaderTransfer":        None,   # duplicate of ab_CamRefArt
    "ab_ShadersCP":             "ab_shadersCP_v01",
    "ab_SizeMatcher":           "ab_sizeMatcher_v01",
    "ab_SmartSearch":           "ab_smartSearch_v01",
    "ab_SmartSearch_diag":      None,   # diagnostic/test only
    "ab_SmartSearch_test":      None,   # diagnostic/test only
    "ab_TexToVtxColor":         "ab_texToVtxColor_v01",
    "ab_ToDoList":              "ab_toDoList_v01",
    "ab_TopoDiff":              "ab_topoDiff_v01",
    "ab_UVFlattenBlendshape":   "ab_uvFlattenBlendshape_v01",
    "ab_UVtoMesh":              None,   # MEL dump
    "ab_ZBridge":               "ab_zBridge_v01",
    "ab_ZBridge_v2":            "ab_zBridge_v02",
    # util files are all Script Editor history dumps
    "ab_util_autoUpdate":       None,
    "ab_util_dagMenu":          None,
    "ab_util_fineBump":         None,
    "ab_util_history":          None,
    "ab_util_ls":               None,
    "ab_util_ls2":              None,
    "ab_util_ls3":              None,
    "ab_util_melResult":        None,
    "ab_util_select":           None,
}

# ------------------------------------------------------------------
# The PySide2 / PySide6 compatibility shim (injected into every script)
# ------------------------------------------------------------------
PYSIDE_SHIM = '''\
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
'''

# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------

def strip_mel_header(code):
    """Remove leading Script-Editor MEL output that precedes the Python code."""
    lines = code.splitlines(keepends=True)
    for i, line in enumerate(lines):
        stripped = line.lstrip()
        if (stripped.startswith('#') or
                stripped.startswith('"""') or
                stripped.startswith("'''") or
                stripped.startswith('import ') or
                stripped.startswith('from ')):
            if i > 0:
                return ''.join(lines[i:])
            return code
    return code


def remove_old_pyside_imports(code):
    """
    Remove existing PySide2/PySide6/shiboken import lines so the shim
    can replace them cleanly.  Also handles multi-line parenthesised imports.
    """
    # Match single-line and opening-paren multi-line import blocks
    out_lines = []
    skip_continuation = False
    for line in code.splitlines(keepends=True):
        stripped = line.strip()
        if skip_continuation:
            if ')' in line:
                skip_continuation = False
            continue
        is_pyside = bool(re.match(
            r'^(from\s+PySide[26]|import\s+PySide[26]|'
            r'from\s+shiboken[26]|import\s+shiboken[26])',
            stripped))
        if is_pyside:
            if '(' in line and ')' not in line:
                skip_continuation = True
            continue  # drop this line
        out_lines.append(line)
    return ''.join(out_lines)


def inject_shim(code):
    """
    Insert PYSIDE_SHIM at the right location:
    after the module docstring + standard-library imports,
    right before the first maya or UI usage.
    Falls back to inserting after the last contiguous import block.
    """
    lines = code.splitlines(keepends=True)

    # Find best insertion point: right before first "import maya" or
    # right after the last top-level import block
    insert_at = 0
    last_import = 0
    in_docstring = False
    docstring_char = None

    for i, line in enumerate(lines):
        s = line.strip()
        # Track docstring (skip its content)
        if not in_docstring:
            if s.startswith('"""') or s.startswith("'''"):
                docstring_char = s[:3]
                if s.count(docstring_char) >= 2:  # single-line docstring
                    last_import = i + 1
                    continue
                in_docstring = True
                continue
        else:
            if docstring_char and docstring_char in s:
                in_docstring = False
                last_import = i + 1
            continue

        if re.match(r'^(import|from)\s+', s):
            last_import = i + 1
            # Stop before the first maya import if we haven't placed shim
            if re.match(r'^(import\s+maya|from\s+maya)', s) and insert_at == 0:
                insert_at = i
                break

    if insert_at == 0:
        insert_at = last_import

    result = lines[:insert_at] + [PYSIDE_SHIM + '\n'] + lines[insert_at:]
    return ''.join(result)


def fix_shiboken_refs(code):
    """shiboken2.wrapInstance → wrapInstance (now provided by shim)."""
    code = re.sub(r'shiboken2\.wrapInstance\b', 'wrapInstance', code)
    code = re.sub(r'shiboken6\.wrapInstance\b', 'wrapInstance', code)
    return code


def inject_click_away_mixin(code, new_module_name):
    """
    For the PRIMARY tool window class (first QWidget/QDialog/QMainWindow that is
    NOT a helper widget), add _AbClickAway as the first base class.
    Skip if the script already has the mixin or if it's the IkeaBrowser
    (already up to date).
    """
    # Already used as a base class? Check for actual class declaration (not shim docstring)
    if re.search(r'^\s*class\s+\w+\(_AbClickAway\b', code, re.MULTILINE):
        return code

    # Skip IkeaBrowser (already fully written for Maya 2026)
    if 'ikeaBrowser' in new_module_name.lower():
        return code

    # Regex: class Foo(QtWidgets.QWidget): or QDialog or QMainWindow
    pattern = re.compile(
        r'^(class\s+\w+)\((QtWidgets\.(QWidget|QDialog|QMainWindow))\)',
        re.MULTILINE
    )

    # Helper / internal widget names to skip (don't make these close-on-deactivate)
    SKIP_NAMES = re.compile(
        r'class\s+(_|Help|Canvas|Handle|Thumbnail|Collapsible|Clickable|'
        r'Gallery|Image|Resiz|Preview|Overlay|Badge|Tag|Chip|Button|Field|'
        r'Compact|Popup|Header|Footer|Row|Cell|Item|Icon|Swatch|Dot)',
        re.IGNORECASE
    )

    first_match = None
    for m in pattern.finditer(code):
        line_start = code.rfind('\n', 0, m.start()) + 1
        line_text = code[line_start: code.find('\n', m.start())]
        if not SKIP_NAMES.match(line_text.lstrip()):
            first_match = m
            break

    if first_match is None:
        return code  # no suitable class found

    old = first_match.group(0)                        # e.g. "class Foo(QtWidgets.QWidget)"
    new = first_match.group(1) + '(_AbClickAway, ' + first_match.group(2) + ')'
    return code[:first_match.start()] + new + code[first_match.end():]


def ensure_show_function(code, new_module_name):
    """
    Ensure every script has a top-level show() function.
    If show_ui() exists but show() doesn't, add:  show = show_ui
    If neither exists, add a minimal show() that tries to call show_ui().
    """
    has_show    = bool(re.search(r'^def show\s*\(', code, re.MULTILINE))
    has_show_ui = bool(re.search(r'^def show_ui\s*\(', code, re.MULTILINE))

    if has_show:
        return code   # already good

    addition = '\n\n# ── Callable entry point ──────────────────────────────────────────────────\n'
    if has_show_ui:
        addition += 'show = show_ui  # alias — call: import {}; {}.show()\n'.format(
            new_module_name, new_module_name)
    else:
        # Find any show_* function name
        m = re.search(r'^def (show\w+)\s*\(', code, re.MULTILINE)
        if m:
            addition += 'show = {}  # alias\n'.format(m.group(1))
        else:
            addition += (
                'def show():\n'
                '    """Launch this tool (called by the ab_launcher or shelf button)."""\n'
                '    try:\n'
                '        show_ui()\n'
                '    except NameError:\n'
                '        import importlib, sys\n'
                '        mod = sys.modules[__name__]\n'
                '        for name in dir(mod):\n'
                '            if name.startswith("show"):\n'
                '                getattr(mod, name)()\n'
                '                return\n'
            )
    return code + addition


def fix_linux_paths(code):
    """
    Replace hard-coded Windows path separators and Documents paths with
    cross-platform equivalents.
    """
    # Replace "C:\\Users\\..." style paths with expanduser pattern
    code = re.sub(r'"C:\\\\Users\\\\[^"]*"', 'os.path.expanduser("~")', code)
    code = re.sub(r'"C:/Users/[^"]*"',       'os.path.expanduser("~")', code)

    # Replace os.path.join(..., "Documents") - leave as-is (already portable)
    # Replace backslash path separators in join calls with os.sep
    code = re.sub(r'os\.path\.join\(([^)]+)\\\\\)', r'os.path.join(\1)', code)

    # Maya's getenv-style Windows-only paths
    code = code.replace(
        'os.environ.get("USERPROFILE", os.path.expanduser("~"))',
        'os.path.expanduser("~")'
    )
    return code


def add_file_header(code, new_name, old_name):
    """Prepend a 2-line upgrade notice after the shebang/encoding lines."""
    notice = (
        '# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible\n'
        '# New name: {}.py  (was {})\n'.format(new_name, old_name)
    )
    # Insert after existing shebang / encoding lines
    lines = code.splitlines(keepends=True)
    insert = 0
    for i, line in enumerate(lines[:3]):
        if line.startswith('#!') or line.startswith('# -*-') or line.startswith('# coding'):
            insert = i + 1
    return ''.join(lines[:insert]) + notice + ''.join(lines[insert:])


# ------------------------------------------------------------------
# Main transform pipeline
# ------------------------------------------------------------------

def transform(src_path, old_stem, new_stem):
    """Read, transform, and return upgraded source code."""
    with open(src_path, 'r', encoding='utf-8', errors='replace') as f:
        code = f.read()

    # 1. Strip any leading MEL script-editor output
    code = strip_mel_header(code)

    # 2. Remove old PySide2 / shiboken imports
    code = remove_old_pyside_imports(code)

    # 3. Inject PySide compat shim + click-away mixin definition
    code = inject_shim(code)

    # 4. Fix leftover shiboken2.wrapInstance references
    code = fix_shiboken_refs(code)

    # 5. Inject _AbClickAway mixin into primary window class
    code = inject_click_away_mixin(code, new_stem)

    # 6. Add show() entry point
    code = ensure_show_function(code, new_stem)

    # 7. Cross-platform path fixes
    code = fix_linux_paths(code)

    # 8. Add upgrade header comment
    code = add_file_header(code, new_stem, old_stem)

    return code


# ------------------------------------------------------------------
# Run
# ------------------------------------------------------------------

def main():
    os.makedirs(DST, exist_ok=True)

    processed = []
    skipped   = []
    errors    = []

    for fname in sorted(os.listdir(SRC)):
        if not fname.endswith('.py'):
            continue
        if fname.startswith('_dup_') or fname.startswith('ab_unknown_'):
            continue

        stem = fname[:-3]   # strip .py

        if stem not in NAME_MAP:
            skipped.append((fname, 'not in name map'))
            continue

        new_stem = NAME_MAP[stem]
        if new_stem is None:
            skipped.append((fname, 'MEL dump / duplicate — intentionally excluded'))
            continue

        src_path = os.path.join(SRC, fname)
        dst_path = os.path.join(DST, new_stem + '.py')

        try:
            upgraded = transform(src_path, stem, new_stem)
            with open(dst_path, 'w', encoding='utf-8') as f:
                f.write(upgraded)
            processed.append((fname, new_stem + '.py'))
        except Exception as e:
            errors.append((fname, str(e)))

    # Summary
    print('\n{} scripts upgraded → {}'.format(len(processed), DST))
    print('\nSKIPPED ({})'.format(len(skipped)))
    for f, reason in skipped:
        print('  {} — {}'.format(f, reason))
    if errors:
        print('\nERRORS ({})'.format(len(errors)))
        for f, e in errors:
            print('  {} — {}'.format(f, e))
    print('\nDONE.\n')
    for old, new in processed:
        print("  {} -> {}".format(old, new))


if __name__ == "__main__":
    main()
