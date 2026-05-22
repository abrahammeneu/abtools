#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_zBridge_v02.py  (was ab_ZBridge_v2)
# -----------------------------------------------------------------------------
# Script created by ameneu and ChatGPT
# Date: 2026-01-10
# Version: n01_005
# -----------------------------------------------------------------------------
"""
AB ZBridge (Maya ↔ ZBrush)
==========================

A compact Maya ↔ ZBrush bridge tool that exports selected objects from Maya into a
shared "bridge folder" and imports sculpt exports from that folder back into Maya.
It also generates and installs a ZBrush ZScript plugin that adds a **ZPlugin**
menu called **AB_ZBridge** with one-click Import/Export actions.

Key Features
------------
- Persistent settings via Maya optionVar:
  - Bridge folder path
  - ZBrush executable/app path
  - File format (OBJ / FBX)
- One-click Maya export to: ``MayaExport.obj`` or ``MayaExport.fbx``
- One-click Maya import from:
  - ``ZBrushExport.obj`` / ``ZBrushExport.fbx``
  - or multiple OBJ parts: ``ZBrushExport__*.obj``
- Robust ZBrush plugin installer:
  - Writes AB_ZBridge.txt into ZPlugs64
  - Verifies file creation
  - Attempts to remove AB_ZBridge.zsc to force recompilation (when possible)
  - If blocked (Program Files permissions), tries user-writable locations
  - If still blocked, writes AB_ZBridge.txt to the Bridge Folder and gives manual steps
- Frameless, draggable AB_UI-style window (280x400) at (520, 226)
- Viewport messages for feedback (no blocking error dialogs)

ZBrush 2022 Compatibility Note
------------------------------
ZBrush 2022.0.7 can throw "Ambiguous input" if ZScript variable/routine names include
underscores. This version generates ZScript identifiers WITHOUT underscores.

Internal Note
-------------
Script created by ameneu and ChatGPT
Date: 2026-01-10
Version: n01_005
"""

from __future__ import annotations

import os
import traceback
from pathlib import Path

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


try:
    import maya.OpenMayaUI as omui
except Exception:
    omui = None
    wrapInstance = None


# -----------------------------------------------------------------------------
# Constants / OptionVars
# -----------------------------------------------------------------------------

VERSION = "n01_005"

OPT_PREFIX = "abzbridge_"
OPT_BRIDGE_FOLDER = OPT_PREFIX + "bridge_folder"
OPT_ZBRUSH_PATH = OPT_PREFIX + "zbrush_path"
OPT_FORMAT = OPT_PREFIX + "format"  # "OBJ" or "FBX"

DEFAULT_FORMAT = "OBJ"


# -----------------------------------------------------------------------------
# Helpers
# -----------------------------------------------------------------------------

def _maya_main_window():
    """Return Maya main window as QWidget."""
    if omui is None or wrapInstance is None:
        return None
    ptr = omui.MQtUtil.mainWindow()
    if ptr is None:
        return None
    return wrapInstance(int(ptr), QtWidgets.QWidget)


def _inview(message: str, error: bool = False, fade: int = 2200):
    """Show a Maya in-view message."""
    try:
        bg = "#8B2E2E" if error else "#2E6B3A"
        cmds.inViewMessage(
            amg=f'<span style="color:#FFFFFF;">{message}</span>',
            pos="topCenter",
            fade=True,
            fst=fade,
            bkc=bg
        )
    except Exception:
        print("[ABZBridge]", message)


def _norm_path_for_zbrush(p: Path) -> str:
    """Convert path to ZBrush-friendly forward-slashed string."""
    return p.as_posix()


def _ensure_plugin_loaded(plugin_name: str) -> bool:
    """Try to load a Maya plugin if not loaded."""
    try:
        if cmds.pluginInfo(plugin_name, q=True, loaded=True):
            return True
        cmds.loadPlugin(plugin_name)
        return cmds.pluginInfo(plugin_name, q=True, loaded=True)
    except Exception:
        return False


def _ensure_folder(path: Path) -> bool:
    """Ensure folder exists; create if possible."""
    try:
        path.mkdir(parents=True, exist_ok=True)
        return path.exists() and path.is_dir()
    except Exception:
        return False


def _unique_paths(paths: list[Path]) -> list[Path]:
    seen = set()
    out = []
    for p in paths:
        s = str(p)
        if s in seen:
            continue
        seen.add(s)
        out.append(p)
    return out


def _is_writable_dir(path: Path) -> bool:
    """
    Quick writability check: try create & delete a tiny temp file.
    """
    try:
        if not _ensure_folder(path):
            return False
        test = path / "_abzbridge_write_test.tmp"
        test.write_text("ok", encoding="utf-8")
        test.unlink(missing_ok=True)
        return True
    except Exception:
        return False


def _validate_plugin_file(path: Path) -> bool:
    """
    Validate plugin file exists and is not empty (basic sanity).
    """
    try:
        if not path.exists() or not path.is_file():
            return False
        if path.stat().st_size < 500:
            return False
        txt = path.read_text(encoding="utf-8", errors="ignore")
        return ("[ISubPalette, \"ZPlugin:AB_ZBridge\"]" in txt) and ("ZBrush 2022" in txt or "AB ZBridge" in txt)
    except Exception:
        return False


# -----------------------------------------------------------------------------
# Setup Dialog
# -----------------------------------------------------------------------------

class SetupDialog(_AbClickAway, QtWidgets.QDialog):
    """
    SetupDialog
    -----------

    Configure bridge folder and ZBrush executable/app path.

    Includes ZBrush plugin install/update with validation + fallback instructions.
    """

    def __init__(
        self,
        parent=None,
        current_bridge: str = "",
        current_zbrush: str = "",
        install_callback=None,
    ):
        super(SetupDialog, self).__init__(parent)
        self.setWindowTitle("AB ZBridge Settings")
        self.setWindowFlags(self.windowFlags() | QtCore.Qt.Tool)

        self._install_callback = install_callback
        self._build_ui(current_bridge, current_zbrush)

    def _build_ui(self, current_bridge: str, current_zbrush: str):
        self.setMinimumWidth(600)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        info = QtWidgets.QLabel(
            "Configure where Maya and ZBrush will exchange files.\n"
            "ZBrush 2022 note: this tool generates underscore-free ZScript identifiers.\n"
            "Installer verifies creation and will fall back if permissions block writing."
        )
        info.setWordWrap(True)
        info.setStyleSheet("color:#555;")
        root.addWidget(info)

        # Bridge folder
        bridge_row = QtWidgets.QHBoxLayout()
        bridge_lbl = QtWidgets.QLabel("Bridge Folder:")
        bridge_lbl.setMinimumWidth(110)
        self.bridge_le = QtWidgets.QLineEdit(current_bridge)
        self.bridge_le.setPlaceholderText("e.g. C:/AB_ZBridge or D:/Projects/AB_ZBridge")
        bridge_btn = QtWidgets.QPushButton("Browse…")
        bridge_btn.clicked.connect(self._browse_bridge)
        bridge_row.addWidget(bridge_lbl)
        bridge_row.addWidget(self.bridge_le, 1)
        bridge_row.addWidget(bridge_btn)
        root.addLayout(bridge_row)

        # ZBrush path
        zb_row = QtWidgets.QHBoxLayout()
        zb_lbl = QtWidgets.QLabel("ZBrush .exe:")
        zb_lbl.setMinimumWidth(110)
        self.zbrush_le = QtWidgets.QLineEdit(current_zbrush)
        self.zbrush_le.setPlaceholderText(r"C:\Program Files\...\ZBrush.exe")
        zb_btn = QtWidgets.QPushButton("Browse…")
        zb_btn.clicked.connect(self._browse_zbrush)
        zb_row.addWidget(zb_lbl)
        zb_row.addWidget(self.zbrush_le, 1)
        zb_row.addWidget(zb_btn)
        root.addLayout(zb_row)

        # Plugin install section
        plugin_frame = QtWidgets.QFrame()
        plugin_frame.setStyleSheet("QFrame{background:#f6f6f6;border:1px solid #ddd;border-radius:8px;}")
        pf = QtWidgets.QVBoxLayout(plugin_frame)
        pf.setContentsMargins(10, 8, 10, 10)
        pf.setSpacing(6)

        plugin_lbl = QtWidgets.QLabel("ZBrush Plugin")
        plugin_lbl.setStyleSheet("font-weight:700;color:#666;")
        pf.addWidget(plugin_lbl)

        self.install_btn = QtWidgets.QPushButton("Install / Update AB_ZBridge in ZPlugs64")
        self.install_btn.clicked.connect(self._do_install)
        pf.addWidget(self.install_btn)

        self.install_status = QtWidgets.QPlainTextEdit("")
        self.install_status.setReadOnly(True)
        self.install_status.setMinimumHeight(180)
        self.install_status.setStyleSheet("color:#333;background:#ffffff;border:1px solid #ddd;border-radius:6px;")
        pf.addWidget(self.install_status)

        root.addWidget(plugin_frame)

        # Buttons
        btns = QtWidgets.QHBoxLayout()
        btns.addStretch(1)
        cancel_btn = QtWidgets.QPushButton("Cancel")
        ok_btn = QtWidgets.QPushButton("Save")
        ok_btn.setDefault(True)
        cancel_btn.clicked.connect(self.reject)
        ok_btn.clicked.connect(self.accept)
        btns.addWidget(cancel_btn)
        btns.addWidget(ok_btn)
        root.addLayout(btns)

    def _browse_bridge(self):
        start = self.bridge_le.text().strip() or str(Path.home())
        folder = QtWidgets.QFileDialog.getExistingDirectory(self, "Choose Bridge Folder", start)
        if folder:
            self.bridge_le.setText(folder)

    def _browse_zbrush(self):
        start_dir = str(Path.home())
        current = self.zbrush_le.text().strip()
        if current:
            p = Path(current)
            if p.exists():
                start_dir = str(p.parent if p.is_file() else p)

        file_path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self,
            "Select ZBrush Executable",
            start_dir,
            "ZBrush (ZBrush.exe);;All Files (*)"
        )
        if file_path:
            self.zbrush_le.setText(file_path)

    def _do_install(self):
        if not self._install_callback:
            return
        bridge = self.bridge_le.text().strip()
        zbrush = self.zbrush_le.text().strip()
        result = self._install_callback(bridge, zbrush)
        self.install_status.setPlainText((result or {}).get("report", "Install failed (unexpected)."))

    def get_values(self) -> tuple[str, str]:
        return self.bridge_le.text().strip(), self.zbrush_le.text().strip()


# -----------------------------------------------------------------------------
# Main UI
# -----------------------------------------------------------------------------

class ABZBridge(QtWidgets.QWidget):
    """
    ABZBridge
    ---------

    Main QWidget UI for the Maya ↔ ZBrush bridge.
    """

    def __init__(self, parent=None):
        super(ABZBridge, self).__init__(parent)
        self.setObjectName("ABZBridgeRoot")

        self.setWindowFlags(QtCore.Qt.Tool | QtCore.Qt.FramelessWindowHint)
        self.setAttribute(QtCore.Qt.WA_TranslucentBackground, True)

        self._drag_active = False
        self._drag_pos = QtCore.QPoint(0, 0)

        self.bridge_folder = ""
        self.zbrush_path = ""
        self.file_format = DEFAULT_FORMAT

        self._load_settings()
        self._build_ui()
        self._apply_values_to_ui()

        self.resize(280, 400)
        self.move(520, 226)

    # --------------------------
    # UI
    # --------------------------

    def _build_ui(self):
        self.setStyleSheet(self._stylesheet())

        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(8, 8, 8, 8)
        outer.setSpacing(8)

        self.bg = QtWidgets.QFrame()
        self.bg.setObjectName("ABZBridgeBG")
        outer.addWidget(self.bg)

        root = QtWidgets.QVBoxLayout(self.bg)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        # Header
        header = QtWidgets.QFrame()
        header.setObjectName("ABZBridgeHeader")
        header_l = QtWidgets.QHBoxLayout(header)
        header_l.setContentsMargins(8, 6, 8, 6)
        header_l.setSpacing(6)

        self.title_lbl = QtWidgets.QLabel("AB ZBridge")
        self.title_lbl.setObjectName("ABZBridgeTitle")
        header_l.addWidget(self.title_lbl, 1)

        self.btn_settings = self._header_btn("⚙")
        self.btn_help = self._header_btn("?")
        self.btn_close = self._header_btn("×")

        self.btn_settings.clicked.connect(self._show_settings)
        self.btn_help.clicked.connect(self._show_help)
        self.btn_close.clicked.connect(self.close)

        header_l.addWidget(self.btn_settings)
        header_l.addWidget(self.btn_help)
        header_l.addWidget(self.btn_close)

        root.addWidget(header)

        content = QtWidgets.QVBoxLayout()
        content.setContentsMargins(0, 0, 0, 0)
        content.setSpacing(8)
        root.addLayout(content, 1)

        # Card: Format
        card_format = self._card("FORMAT")
        fmt_row = QtWidgets.QHBoxLayout()
        fmt_row.setSpacing(6)
        self.obj_btn = QtWidgets.QPushButton("OBJ")
        self.fbx_btn = QtWidgets.QPushButton("FBX")
        for b in (self.obj_btn, self.fbx_btn):
            b.setCheckable(True)
            b.setCursor(QtCore.Qt.PointingHandCursor)
            b.setMinimumHeight(26)
        self.obj_btn.clicked.connect(lambda: self._set_format("OBJ"))
        self.fbx_btn.clicked.connect(lambda: self._set_format("FBX"))
        fmt_row.addWidget(self.obj_btn)
        fmt_row.addWidget(self.fbx_btn)
        card_format["body"].addLayout(fmt_row)

        self.bridge_lbl = QtWidgets.QLabel("")
        self.bridge_lbl.setWordWrap(True)
        self.bridge_lbl.setStyleSheet("color:#666;")
        card_format["body"].addWidget(self.bridge_lbl)

        content.addWidget(card_format["frame"])

        # Card: Maya -> ZBrush
        card_m2z = self._card("MAYA → ZBRUSH")
        self.export_btn = QtWidgets.QPushButton("Export Selected to Bridge")
        self.export_btn.setObjectName("ABZBridgePrimaryBtn")
        self.export_btn.setCursor(QtCore.Qt.PointingHandCursor)
        self.export_btn.setMinimumHeight(30)
        self.export_btn.clicked.connect(self._export_to_zbrush)

        m2z_hint = QtWidgets.QLabel('Exports to: <span style="color:#666;"><b>MayaExport</b>.(obj/fbx)</span>')
        m2z_hint.setWordWrap(True)
        m2z_hint.setStyleSheet("color:#666;")

        card_m2z["body"].addWidget(self.export_btn)
        card_m2z["body"].addWidget(m2z_hint)
        content.addWidget(card_m2z["frame"])

        # Card: ZBrush -> Maya
        card_z2m = self._card("ZBRUSH → MAYA")
        self.import_btn = QtWidgets.QPushButton("Import from Bridge")
        self.import_btn.setCursor(QtCore.Qt.PointingHandCursor)
        self.import_btn.setMinimumHeight(30)
        self.import_btn.clicked.connect(self._import_from_zbrush)

        z2m_hint = QtWidgets.QLabel(
            'Imports: <span style="color:#666;"><b>ZBrushExport</b>.(obj/fbx)</span><br>'
            'Or multi-OBJ: <span style="color:#666;"><b>ZBrushExport__*.obj</b></span>'
        )
        z2m_hint.setWordWrap(True)
        z2m_hint.setStyleSheet("color:#666;")

        card_z2m["body"].addWidget(self.import_btn)
        card_z2m["body"].addWidget(z2m_hint)
        content.addWidget(card_z2m["frame"])

        # Collapsible Help at bottom (required)
        self.help_toggle = QtWidgets.QToolButton()
        self.help_toggle.setText("Help")
        self.help_toggle.setCheckable(True)
        self.help_toggle.setChecked(False)
        self.help_toggle.setToolButtonStyle(QtCore.Qt.ToolButtonTextBesideIcon)
        self.help_toggle.setArrowType(QtCore.Qt.RightArrow)
        self.help_toggle.setCursor(QtCore.Qt.PointingHandCursor)
        self.help_toggle.toggled.connect(self._toggle_help)

        self.help_content = QtWidgets.QLabel(self._help_compact_text())
        self.help_content.setWordWrap(True)
        self.help_content.setVisible(False)
        self.help_content.setStyleSheet("color:#555; padding:6px;")

        help_frame = QtWidgets.QFrame()
        help_frame.setObjectName("ABZBridgeHelpFrame")
        help_l = QtWidgets.QVBoxLayout(help_frame)
        help_l.setContentsMargins(8, 6, 8, 6)
        help_l.setSpacing(6)
        help_l.addWidget(self.help_toggle)
        help_l.addWidget(self.help_content)

        root.addWidget(help_frame)

    def _stylesheet(self) -> str:
        return """
        #ABZBridgeBG {
            background: rgba(245,245,245, 0.98);
            border: 1px solid rgba(0,0,0, 0.18);
            border-radius: 10px;
        }
        #ABZBridgeHeader {
            background: rgba(255,255,255, 0.9);
            border: 1px solid rgba(0,0,0, 0.10);
            border-radius: 8px;
        }
        #ABZBridgeTitle {
            font-size: 14px;
            font-weight: 600;
            color: #222;
        }
        QToolButton#ABZBridgeHeaderBtn {
            background: transparent;
            border: none;
            font-size: 14px;
            color: #333;
            padding: 2px 6px;
        }
        QToolButton#ABZBridgeHeaderBtn:hover {
            background: rgba(0,0,0, 0.06);
            border-radius: 6px;
        }
        QFrame#ABZBridgeCard {
            background: rgba(255,255,255, 0.92);
            border: 1px solid rgba(0,0,0, 0.10);
            border-radius: 8px;
        }
        QLabel#ABZBridgeCardLabel {
            font-size: 11px;
            font-weight: 700;
            color: #7A7A7A;
            letter-spacing: 0.2px;
        }
        QPushButton {
            background: rgba(255,255,255, 0.95);
            border: 1px solid rgba(0,0,0, 0.15);
            border-radius: 7px;
            padding: 6px 8px;
            color: #222;
        }
        QPushButton:hover {
            background: rgba(0,0,0, 0.04);
        }
        QPushButton:checked {
            background: rgba(46,107,58, 0.15);
            border: 1px solid rgba(46,107,58, 0.5);
        }
        QPushButton#ABZBridgePrimaryBtn {
            background: rgba(46,107,58, 0.95);
            color: white;
            border: 1px solid rgba(0,0,0, 0.12);
        }
        QPushButton#ABZBridgePrimaryBtn:hover {
            background: rgba(46,107,58, 0.85);
        }
        QFrame#ABZBridgeHelpFrame {
            background: rgba(255,255,255, 0.65);
            border: 1px solid rgba(0,0,0, 0.08);
            border-radius: 8px;
        }
        """

    def _header_btn(self, text: str) -> QtWidgets.QToolButton:
        b = QtWidgets.QToolButton()
        b.setObjectName("ABZBridgeHeaderBtn")
        b.setText(text)
        b.setAutoRaise(True)
        b.setCursor(QtCore.Qt.PointingHandCursor)
        return b

    def _card(self, label: str):
        frame = QtWidgets.QFrame()
        frame.setObjectName("ABZBridgeCard")
        l = QtWidgets.QVBoxLayout(frame)
        l.setContentsMargins(10, 8, 10, 10)
        l.setSpacing(6)

        lbl = QtWidgets.QLabel(label)
        lbl.setObjectName("ABZBridgeCardLabel")
        l.addWidget(lbl)

        body = QtWidgets.QVBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(6)
        l.addLayout(body)

        return {"frame": frame, "body": body}

    def _toggle_help(self, state: bool):
        self.help_toggle.setArrowType(QtCore.Qt.DownArrow if state else QtCore.Qt.RightArrow)
        self.help_content.setVisible(state)

    def _help_compact_text(self) -> str:
        return (
            "<b>What it does</b><br>"
            "• Exports selected Maya meshes to a bridge folder for ZBrush.<br>"
            "• Imports ZBrush exports back into Maya.<br>"
            "• Installs a ZBrush plugin (AB_ZBridge) with Import/Export buttons.<br><br>"
            "<b>How it works</b><br>"
            "• Maya Export writes <b>MayaExport</b>.obj/.fbx in the bridge folder.<br>"
            "• ZBrush plugin imports MayaExport, then exports <b>ZBrushExport</b> back.<br>"
            "• Maya Import reads ZBrushExport (or multiple ZBrushExport__*.obj files).<br><br>"
            f"<b>Credits</b><br>"
            f"Created by ameneu and chatGPT — January 2026 — {VERSION}"
        )

    # --------------------------
    # Frameless drag
    # --------------------------

    def mousePressEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton:
            self._drag_active = True
            self._drag_pos = event.globalPos() - self.frameGeometry().topLeft()
            event.accept()
        super(ABZBridge, self).mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_active and (event.buttons() & QtCore.Qt.LeftButton):
            self.move(event.globalPos() - self._drag_pos)
            event.accept()
        super(ABZBridge, self).mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_active = False
        super(ABZBridge, self).mouseReleaseEvent(event)

    # -----------------------------------------------------------------------------
    # Settings Persistence
    # -----------------------------------------------------------------------------

    def _load_settings(self):
        """Load saved settings from Maya optionVar."""
        try:
            if cmds.optionVar(exists=OPT_BRIDGE_FOLDER):
                self.bridge_folder = cmds.optionVar(q=OPT_BRIDGE_FOLDER) or ""
            if cmds.optionVar(exists=OPT_ZBRUSH_PATH):
                self.zbrush_path = cmds.optionVar(q=OPT_ZBRUSH_PATH) or ""
            if cmds.optionVar(exists=OPT_FORMAT):
                self.file_format = cmds.optionVar(q=OPT_FORMAT) or DEFAULT_FORMAT
        except Exception:
            self.bridge_folder = ""
            self.zbrush_path = ""
            self.file_format = DEFAULT_FORMAT

        if self.file_format not in ("OBJ", "FBX"):
            self.file_format = DEFAULT_FORMAT

    def _save_settings(self):
        """Save current settings to Maya optionVar."""
        try:
            cmds.optionVar(sv=(OPT_BRIDGE_FOLDER, self.bridge_folder))
            cmds.optionVar(sv=(OPT_ZBRUSH_PATH, self.zbrush_path))
            cmds.optionVar(sv=(OPT_FORMAT, self.file_format))
        except Exception:
            _inview("AB ZBridge: Failed to save settings.", error=True)

    def _apply_values_to_ui(self):
        self.obj_btn.setChecked(self.file_format == "OBJ")
        self.fbx_btn.setChecked(self.file_format == "FBX")

        if not self.bridge_folder:
            self.bridge_lbl.setText("Bridge folder not set. Click ⚙ to configure.")
        else:
            self.bridge_lbl.setText(f"Bridge: {self.bridge_folder}")

    def _set_format(self, fmt: str):
        fmt = fmt.upper().strip()
        if fmt not in ("OBJ", "FBX"):
            return
        self.file_format = fmt
        self.obj_btn.setChecked(fmt == "OBJ")
        self.fbx_btn.setChecked(fmt == "FBX")
        self._save_settings()
        _inview(f"AB ZBridge: Format set to {fmt}.")

    # -----------------------------------------------------------------------------
    # UI Actions
    # -----------------------------------------------------------------------------

    def _show_settings(self):
        """Open setup dialog for paths configuration (includes plugin install)."""
        dlg = SetupDialog(
            parent=_maya_main_window(),
            current_bridge=self.bridge_folder,
            current_zbrush=self.zbrush_path,
            install_callback=self._install_plugin_from_values
        )
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            bridge, zb = dlg.get_values()
            self.bridge_folder = bridge
            self.zbrush_path = zb
            self._save_settings()
            self._apply_values_to_ui()
            _inview("AB ZBridge: Settings saved.")

    def _show_help(self):
        """Display help documentation dialog."""
        dlg = QtWidgets.QDialog(_maya_main_window())
        dlg.setWindowTitle("AB ZBridge Help")
        dlg.setWindowFlags(dlg.windowFlags() | QtCore.Qt.Tool)
        dlg.resize(560, 620)

        layout = QtWidgets.QVBoxLayout(dlg)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        text = QtWidgets.QTextEdit()
        text.setReadOnly(True)
        text.setHtml(
            f"<h2>AB ZBridge Help</h2>"
            f"<p><b>ZBrush 2022.0.7 note:</b> this version avoids underscores in ZScript identifiers.</p>"
            f"<h3>Plugin update steps</h3>"
            f"<ol>"
            f"<li>Maya ⚙ → Install / Update</li>"
            f"<li>Delete <code>AB_ZBridge.zsc</code> (if present) in ZPlugs64</li>"
            f"<li>ZBrush → ZScript → Load → AB_ZBridge.txt (one time)</li>"
            f"<li>ZPlugin → AB_ZBridge</li>"
            f"</ol>"
            f"<hr><p>Created by ameneu and chatGPT — January 2026 — {VERSION}</p>"
        )
        layout.addWidget(text)

        close_btn = QtWidgets.QPushButton("Close")
        close_btn.clicked.connect(dlg.accept)
        layout.addWidget(close_btn, 0, QtCore.Qt.AlignRight)

        dlg.exec_()

    # -----------------------------------------------------------------------------
    # Bridge Functions
    # -----------------------------------------------------------------------------

    def _export_to_zbrush(self):
        """Export selected Maya objects to bridge folder as MayaExport.(obj/fbx)."""
        try:
            sel = cmds.ls(sl=True, long=True) or []
            if not sel:
                _inview("AB ZBridge: Select one or more objects to export.", error=True)
                return

            bridge = Path(self.bridge_folder) if self.bridge_folder else None
            if not bridge:
                _inview("AB ZBridge: Bridge folder not set (⚙).", error=True)
                return
            if not _ensure_folder(bridge):
                _inview("AB ZBridge: Bridge folder invalid or not writable.", error=True)
                return

            if self.file_format == "OBJ":
                if not _ensure_plugin_loaded("objExport"):
                    _inview("AB ZBridge: Could not load objExport plugin.", error=True)
                    return

                out_path = bridge / "MayaExport.obj"
                cmds.file(
                    str(out_path),
                    force=True,
                    options="groups=1;ptgroups=1;materials=0;smoothing=1;normals=1",
                    typ="OBJexport",
                    exportSelected=True
                )
                _inview("AB ZBridge: Exported MayaExport.obj")

            else:
                if not _ensure_plugin_loaded("fbxmaya"):
                    _inview("AB ZBridge: Could not load fbxmaya plugin.", error=True)
                    return

                out_path = bridge / "MayaExport.fbx"
                fbx_path = out_path.as_posix()

                mel.eval("FBXResetExport;")
                mel.eval("FBXExportSmoothingGroups -v true;")
                mel.eval("FBXExportSmoothMesh -v true;")
                mel.eval("FBXExportSkins -v false;")
                mel.eval("FBXExportShapes -v true;")
                mel.eval(f'FBXExport -f "{fbx_path}" -s;')
                _inview("AB ZBridge: Exported MayaExport.fbx")

        except Exception:
            _inview("AB ZBridge: Export failed. See Script Editor.", error=True)
            traceback.print_exc()

    def _import_from_zbrush(self):
        """Import ZBrush export(s) from bridge folder back into Maya."""
        try:
            bridge = Path(self.bridge_folder) if self.bridge_folder else None
            if not bridge or not bridge.exists():
                _inview("AB ZBridge: Bridge folder not set or missing (⚙).", error=True)
                return

            if self.file_format == "OBJ":
                single = bridge / "ZBrushExport.obj"
                multi = sorted(bridge.glob("ZBrushExport__*.obj"))

                if single.exists():
                    if not _ensure_plugin_loaded("objExport"):
                        _inview("AB ZBridge: Could not load objExport plugin.", error=True)
                        return
                    cmds.file(str(single), i=True, ignoreVersion=True, ra=True, mergeNamespacesOnClash=False, rnn=True, pr=True)
                    _inview("AB ZBridge: Imported ZBrushExport.obj")
                    return

                if multi:
                    if not _ensure_plugin_loaded("objExport"):
                        _inview("AB ZBridge: Could not load objExport plugin.", error=True)
                        return
                    for p in multi:
                        cmds.file(str(p), i=True, ignoreVersion=True, ra=True, mergeNamespacesOnClash=False, rnn=True, pr=True)
                    _inview(f"AB ZBridge: Imported {len(multi)} OBJ parts.")
                    return

                _inview("AB ZBridge: No ZBrushExport.obj or ZBrushExport__*.obj found.", error=True)
                return

            else:
                single = bridge / "ZBrushExport.fbx"
                if not single.exists():
                    _inview("AB ZBridge: No ZBrushExport.fbx found.", error=True)
                    return
                if not _ensure_plugin_loaded("fbxmaya"):
                    _inview("AB ZBridge: Could not load fbxmaya plugin.", error=True)
                    return

                fbx_path = single.as_posix()
                mel.eval("FBXResetImport;")
                mel.eval(f'FBXImport -f "{fbx_path}";')
                _inview("AB ZBridge: Imported ZBrushExport.fbx")

        except Exception:
            _inview("AB ZBridge: Import failed. See Script Editor.", error=True)
            traceback.print_exc()

    # -----------------------------------------------------------------------------
    # ZBrush Plugin Install (Robust + Verified + Fallback)
    # -----------------------------------------------------------------------------

    def _install_plugin_from_values(self, bridge_folder: str, zbrush_path: str) -> dict:
        prev_bridge = self.bridge_folder
        prev_zb = self.zbrush_path
        try:
            self.bridge_folder = bridge_folder.strip()
            self.zbrush_path = zbrush_path.strip()
            return self._install_plugin_verified()
        finally:
            self.bridge_folder = prev_bridge
            self.zbrush_path = prev_zb

    def _install_plugin_verified(self) -> dict:
        report_lines = []
        attempts = []
        success_path = None
        removed_zsc = False

        bridge = Path(self.bridge_folder) if self.bridge_folder else None
        if not bridge:
            msg = "AB ZBridge: Set Bridge Folder first (⚙)."
            _inview(msg, error=True)
            return {"success": False, "report": msg, "attempts": []}
        if not _ensure_folder(bridge):
            msg = "AB ZBridge: Bridge folder invalid or not writable."
            _inview(msg, error=True)
            return {"success": False, "report": msg, "attempts": []}

        zb_path_str = (self.zbrush_path or "").strip()
        if not zb_path_str:
            msg = "AB ZBridge: Set ZBrush.exe path first (⚙)."
            _inview(msg, error=True)
            return {"success": False, "report": msg, "attempts": []}

        zb_exe = Path(zb_path_str)
        if not zb_exe.exists():
            msg = "AB ZBridge: ZBrush.exe path does not exist."
            _inview(msg, error=True)
            return {"success": False, "report": msg, "attempts": []}

        plugin_code = self._get_zbrush_plugin_code()
        candidates = self._discover_zplugs64_locations_windows(zb_exe)

        report_lines.append("AB_ZBridge Installer (Verified)")
        report_lines.append("-" * 46)
        report_lines.append("ZBrush version note: ZBrush 2022 identifiers have NO underscores.")
        report_lines.append(f"ZBrush.exe: {zb_exe}")
        report_lines.append(f"Bridge Folder: {bridge}")
        report_lines.append("")
        report_lines.append("Attempting install into these ZPlugs64 locations (in order):")
        for c in candidates:
            report_lines.append(f"  - {c}")
        report_lines.append("")

        for zplugs64 in candidates:
            try:
                writable = _is_writable_dir(zplugs64)
                attempts.append((str(zplugs64), "writable" if writable else "not writable / cannot create"))
                if not writable:
                    continue

                plugin_file = zplugs64 / "AB_ZBridge.txt"
                plugin_file.write_text(plugin_code, encoding="utf-8")

                # Attempt remove compiled cache (best-effort)
                zsc = zplugs64 / "AB_ZBridge.zsc"
                try:
                    if zsc.exists():
                        zsc.unlink()
                        removed_zsc = True
                except Exception:
                    pass

                if _validate_plugin_file(plugin_file):
                    success_path = plugin_file
                    break

            except Exception as ex:
                attempts.append((str(zplugs64), f"exception: {ex.__class__.__name__}"))
                continue

        if success_path:
            _inview("AB ZBridge: Plugin installed and verified.", error=False)
            msg2 = "Delete AB_ZBridge.zsc if issues, then ZScript > Load AB_ZBridge.txt once."
            _inview(msg2, fade=3200)

            report_lines.append("✅ SUCCESS: Plugin installed and verified at:")
            report_lines.append(f"    {success_path}")
            report_lines.append("")
            report_lines.append("One-time ZBrush step:")
            report_lines.append("  1) ZBrush → ZScript → Load")
            report_lines.append("  2) Load AB_ZBridge.txt from the path above")
            report_lines.append("  3) Then find it at: ZPlugin → AB_ZBridge")
            report_lines.append("")
            report_lines.append(f"Compiled cache removal attempted: {'YES' if removed_zsc else 'NO/Not Found'}")
            report_lines.append("If you still see old behavior: manually delete AB_ZBridge.zsc and restart ZBrush.")
            return {"success": True, "report": "\n".join(report_lines), "attempts": attempts}

        # Fallback: write to bridge folder
        fallback_path = None
        try:
            fallback_path = bridge / "AB_ZBridge.txt"
            fallback_path.write_text(plugin_code, encoding="utf-8")
        except Exception:
            fallback_path = None

        _inview("AB ZBridge: Could not install into ZPlugs64. See Settings for manual steps.", error=True)

        report_lines.append("❌ FAILED: Could not write into any ZPlugs64 location.")
        report_lines.append("")
        report_lines.append("Attempt log:")
        for p, status in attempts:
            report_lines.append(f"  - {p}  ->  {status}")
        report_lines.append("")

        if fallback_path and fallback_path.exists():
            report_lines.append("✅ Fallback created in your Bridge Folder:")
            report_lines.append(f"    {fallback_path}")
            report_lines.append("")
            report_lines.append("Manual install:")
            report_lines.append("  1) Close ZBrush.")
            report_lines.append("  2) Copy AB_ZBridge.txt into your ZBrush plugin folder:")
            report_lines.append(r"     C:\Program Files\Maxon ZBrush 2022_work\ZStartup\ZPlugs64")
            report_lines.append("  3) Delete AB_ZBridge.zsc if it exists.")
            report_lines.append("  4) Open ZBrush → ZScript → Load → AB_ZBridge.txt (one time)")
            report_lines.append("  5) ZPlugin → AB_ZBridge")
        else:
            report_lines.append("Fallback creation also failed (unexpected). Try running Maya as Admin once.")

        return {"success": False, "report": "\n".join(report_lines), "attempts": attempts}

    def _discover_zplugs64_locations_windows(self, zbrush_exe: Path) -> list[Path]:
        cands: list[Path] = []

        appdata = os.environ.get("APPDATA", "")
        if appdata:
            maxon = Path(appdata) / "Maxon"
            if maxon.exists():
                for d in maxon.glob("ZBrush_*"):
                    cands.append(d / "ZStartUp" / "ZPlugs64")
                    cands.append(d / "ZStartup" / "ZPlugs64")

        public_root = Path(os.environ.get("PUBLIC", r"C:\Users\Public"))
        public_docs = public_root / "Documents"
        if public_docs.exists():
            for d in public_docs.glob("ZBrushData*"):
                cands.append(d / "ZStartup" / "ZPlugs64")
                cands.append(d / "ZStartUp" / "ZPlugs64")

        userprofile = Path(os.environ.get("USERPROFILE", str(Path.home())))
        user_docs = userprofile / "Documents"
        if user_docs.exists():
            for d in user_docs.glob("ZBrushData*"):
                cands.append(d / "ZStartup" / "ZPlugs64")
                cands.append(d / "ZStartUp" / "ZPlugs64")

        start = zbrush_exe.parent if zbrush_exe.is_file() else zbrush_exe
        parents = [start] + list(start.parents)[:6]
        for p in parents:
            cands.append(p / "ZStartup" / "ZPlugs64")
            cands.append(p / "ZStartUp" / "ZPlugs64")

        return _unique_paths(cands)

    def _get_zbrush_plugin_code(self) -> str:
        """
        Return complete ZScript plugin as string.

        ZBrush 2022-safe: NO underscores in identifiers.
        """
        bridge = Path(self.bridge_folder) if self.bridge_folder else Path.home() / "AB_ZBridge"
        bridge_z = _norm_path_for_zbrush(bridge)

        return f"""// ============================================================================
// AB_ZBridge ZPlugin (ZScript) — ZBrush 2022-safe identifiers (no underscores)
// ----------------------------------------------------------------------------
// Bridge Folder: {bridge_z}
// Script created by ameneu and ChatGPT
// Version: {VERSION}
// ZBrush 2022 compatibility: identifiers have NO underscores.
// ============================================================================

[VarDef, ABZBBridgePath, "{bridge_z}"]
[VarDef, ABZBUseFBX, 0]        // 0=OBJ, 1=FBX
[VarDef, ABZBLevelMode, 0]     // 0=Current, 1=CageON(6), 2=CageOFF(lowest)

[VarDef, ABZBTmpPath, ""]
[VarDef, ABZBPartPath, ""]
[VarDef, ABZBSDivPrev, 1]
[VarDef, ABZBSDivTarget, 1]
[VarDef, ABZBMaxSDiv, 1]
[VarDef, ABZBTotal, 0]
[VarDef, ABZBI, 0]

[ISubPalette, "ZPlugin:AB_ZBridge"]

// ---------------- Routines ----------------

[RoutineDef, ABZBSetFBX,
    [VarSet, ABZBUseFBX, 1]
]
[RoutineDef, ABZBSetOBJ,
    [VarSet, ABZBUseFBX, 0]
]
[RoutineDef, ABZBToggleFormat,
    // If ABZBUseFBX is non-zero -> switch to OBJ, else switch to FBX
    [If, ABZBUseFBX,
        [RoutineCall, ABZBSetOBJ]
    ,
        [RoutineCall, ABZBSetFBX]
    ]
]

[RoutineDef, ABZBGetImportPath,
    [If, ABZBUseFBX,
        [VarSet, ABZBTmpPath, [StrMerge, ABZBBridgePath, "/MayaExport.fbx"]]
    ,
        [VarSet, ABZBTmpPath, [StrMerge, ABZBBridgePath, "/MayaExport.obj"]]
    ]
]

[RoutineDef, ABZBGetExportPathSingle,
    [If, ABZBUseFBX,
        [VarSet, ABZBTmpPath, [StrMerge, ABZBBridgePath, "/ZBrushExport.fbx"]]
    ,
        [VarSet, ABZBTmpPath, [StrMerge, ABZBBridgePath, "/ZBrushExport.obj"]]
    ]
]

[RoutineDef, ABZBApplyExportLevel,
    [VarSet, ABZBSDivPrev, [IGet, "Tool:Geometry:SDiv"]]
    [VarSet, ABZBSDivTarget, ABZBSDivPrev]

    // Mode 0 = current -> do nothing
    [If, ABZBLevelMode,
        // If ABZBLevelMode - 1 is non-zero, mode is 2 (CageOFF lowest)
        [If, (ABZBLevelMode - 1),
            [VarSet, ABZBSDivTarget, 1]
        ,
            // mode 1 (CageON lvl6)
            [VarSet, ABZBMaxSDiv, [IGetMax, "Tool:Geometry:SDiv"]]
            [VarSet, ABZBSDivTarget, 6]
            [If, (ABZBMaxSDiv < 6),
                [VarSet, ABZBSDivTarget, ABZBMaxSDiv]
            ]
        ]
    ]

    [ISet, "Tool:Geometry:SDiv", ABZBSDivTarget]
]

[RoutineDef, ABZBRestoreLevel,
    [ISet, "Tool:Geometry:SDiv", ABZBSDivPrev]
]

[RoutineDef, ABZBImportFromMaya,
    [RoutineCall, ABZBGetImportPath]
    [FileNameSetNext, ABZBTmpPath]

    [If, ABZBUseFBX,
        [If, [IExists, "Zplugin:FBX ExportImport:Import"],
            [IPress, "Zplugin:FBX ExportImport:Import"]
        ,
            [MessageOK, "AB_ZBridge: FBX ExportImport plugin not found in ZBrush."]
        ]
    ,
        [IPress, "Tool:Import"]
    ]
]

[RoutineDef, ABZBExportSelected,
    [RoutineCall, ABZBGetExportPathSingle]
    [FileNameSetNext, ABZBTmpPath]
    [RoutineCall, ABZBApplyExportLevel]

    [If, ABZBUseFBX,
        [If, [IExists, "Zplugin:FBX ExportImport:Selected"], [IPress, "Zplugin:FBX ExportImport:Selected"]]
        [If, [IExists, "Zplugin:FBX ExportImport:Export"], [IPress, "Zplugin:FBX ExportImport:Export"]]
    ,
        [IPress, "Tool:Export"]
    ]

    [RoutineCall, ABZBRestoreLevel]
]

[RoutineDef, ABZBExportPartsAll,
    [VarSet, ABZBTotal, [SubToolGetCount]]
    [VarSet, ABZBI, 0]
    [Loop, ABZBTotal,
        [SubToolSelect, ABZBI]
        [VarSet, ABZBPartPath, [StrMerge, ABZBBridgePath, "/ZBrushExport__", [Val, ABZBI], ".obj"]]
        [FileNameSetNext, ABZBPartPath]
        [RoutineCall, ABZBApplyExportLevel]
        [IPress, "Tool:Export"]
        [RoutineCall, ABZBRestoreLevel]
        [VarSet, ABZBI, (ABZBI + 1)]
    ]
]

// ---------------- UI Buttons ----------------

[IButton, "ZPlugin:AB_ZBridge:Format (OBJ/FBX)", "Toggle OBJ ↔ FBX format.",
    [RoutineCall, ABZBToggleFormat]
]

[IButton, "ZPlugin:AB_ZBridge:Import from Maya", "Import MayaExport from bridge folder.",
    [RoutineCall, ABZBImportFromMaya]
]

[IButton, "ZPlugin:AB_ZBridge:Export Maya (Selected)", "Export current subtool.",
    [RoutineCall, ABZBExportSelected]
]

[IButton, "ZPlugin:AB_ZBridge:Export Maya (Visible)", "OBJ exports parts (Visible mode approximated as parts).",
    [If, ABZBUseFBX,
        [RoutineCall, ABZBExportSelected]
    ,
        [RoutineCall, ABZBExportPartsAll]
    ]
]

[IButton, "ZPlugin:AB_ZBridge:Export Maya (All)", "OBJ exports parts for all subtools.",
    [If, ABZBUseFBX,
        [RoutineCall, ABZBExportSelected]
    ,
        [RoutineCall, ABZBExportPartsAll]
    ]
]

[IButton, "ZPlugin:AB_ZBridge:Level: Current", "Export at current subdivision level.",
    [VarSet, ABZBLevelMode, 0]
]
[IButton, "ZPlugin:AB_ZBridge:Level: CageON (lvl 6)", "Export at subdivision level 6 (or highest).",
    [VarSet, ABZBLevelMode, 1]
]
[IButton, "ZPlugin:AB_ZBridge:Level: CageOFF (lowest)", "Export at lowest subdivision level.",
    [VarSet, ABZBLevelMode, 2]
]

[IButton, "ZPlugin:AB_ZBridge:Help", "Show help.",
    [MessageOK,
"AB_ZBridge Usage\\n\\n\
1) Maya: Export Selected -> MayaExport.obj/fbx\\n\
2) ZBrush: ZPlugin -> AB_ZBridge -> Import from Maya\\n\
3) Sculpt\\n\
4) Export back -> ZBrushExport.*\\n\
5) Maya: Import from Bridge\\n\\n\
If errors persist: delete AB_ZBridge.zsc and restart ZBrush.\\n\\n\
Created by ameneu and chatGPT — {VERSION}"]
]
"""

# -----------------------------------------------------------------------------
# Global show
# -----------------------------------------------------------------------------

_ABZBRIDGE_INSTANCE = None


def show_ab_zbridge():
    """
    Show AB ZBridge tool window (singleton).

    :returns: The ABZBridge instance.
    :rtype: ABZBridge
    """
    global _ABZBRIDGE_INSTANCE
    try:
        if _ABZBRIDGE_INSTANCE is not None:
            try:
                _ABZBRIDGE_INSTANCE.close()
            except Exception:
                pass
            _ABZBRIDGE_INSTANCE = None

        _ABZBRIDGE_INSTANCE = ABZBridge(parent=_maya_main_window())
        _ABZBRIDGE_INSTANCE.show()
        _ABZBRIDGE_INSTANCE.raise_()
        _ABZBRIDGE_INSTANCE.activateWindow()
        return _ABZBRIDGE_INSTANCE
    except Exception:
        _inview("AB ZBridge: Failed to open UI. See Script Editor.", error=True)
        traceback.print_exc()
        return None


# -----------------------------------------------------------------------------
# Auto-executable footer
# -----------------------------------------------------------------------------

if __name__ == "__main__":
    show_ab_zbridge()


# ── Callable entry point ──────────────────────────────────────────────────
show = show_ab_zbridge  # alias
