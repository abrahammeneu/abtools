#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
ab_launcher.py
==============
A floating Maya palette that lists every ab_ tool.
Type to filter, click to launch.

Usage
-----
    import ab_launcher; ab_launcher.show()

Or call show_tool("launcher") if userSetup.py is installed.
"""

# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible

import os
import sys
import glob
import importlib
import re

import maya.cmds as cmds
import maya.OpenMayaUI as omui

# ── Qt / PySide compatibility  (Maya 2024 = PySide2 | Maya 2025+ = PySide6) ──
try:
    import maya.cmds as _ab_mc_
    _AB_MAYA_VER = int(_ab_mc_.about(version=True))
except Exception:
    _AB_MAYA_VER = 2024

if _AB_MAYA_VER >= 2025:
    from PySide6 import QtWidgets, QtCore, QtGui
    from PySide6.QtCore import Qt, Signal, QTimer, QSortFilterProxyModel
    from PySide6.QtGui import QStandardItemModel, QStandardItem, QColor, QFont, QIcon
    from shiboken6 import wrapInstance
    _AB_PYSIDE_VER = 6
else:
    from PySide2 import QtWidgets, QtCore, QtGui
    from PySide2.QtCore import Qt, Signal, QTimer, QSortFilterProxyModel
    from PySide2.QtGui import QStandardItemModel, QStandardItem, QColor, QFont, QIcon
    from shiboken2 import wrapInstance
    _AB_PYSIDE_VER = 2
# ─────────────────────────────────────────────────────────────────────────────

TOOL_NAME   = "ab_Launcher"
TOOL_VER    = "v01"
WIN_TITLE   = "AB Tool Launcher  {}".format(TOOL_VER)
WIN_OBJ     = "ab_LauncherWindow"
WIN_W, WIN_H = 320, 480

# colour scheme
C_BG      = "#2b2b35"
C_PANEL   = "#333340"
C_ACCENT  = "#4d99e6"
C_TEXT    = "#e0e0e0"
C_DIM     = "#888899"
C_HOVER   = "#3a3a50"


def _maya_main_window():
    ptr = omui.MQtUtil.mainWindow()
    return wrapInstance(int(ptr), QtWidgets.QWidget)


def _scripts_dir():
    return os.path.dirname(os.path.abspath(__file__))


def _build_tool_list():
    """Return list of (display_label, module_name) sorted alphabetically."""
    sd = _scripts_dir()
    tools = []
    for fpath in sorted(glob.glob(os.path.join(sd, "ab_*.py"))):
        mod = os.path.splitext(os.path.basename(fpath))[0]
        if mod in ("ab_launcher",):
            continue
        # Pretty label: "ab_gifItPro_v10" → "gifItPro  v10"
        label = mod.replace("ab_", "")
        label = re.sub(r"_v(\d+)$", r"  v\1", label)
        tools.append((label, mod))
    return tools


class ToolListDelegate(QtWidgets.QStyledItemDelegate):
    """Custom row renderer — larger text, accent left-bar on hover."""

    def paint(self, painter, option, index):
        painter.save()
        is_selected = bool(option.state & QtWidgets.QStyle.State_Selected)
        is_hover    = bool(option.state & QtWidgets.QStyle.State_MouseOver)

        bg = C_HOVER if (is_selected or is_hover) else C_PANEL
        painter.fillRect(option.rect, QtGui.QColor(bg))

        # accent bar on left
        if is_selected or is_hover:
            bar = QtCore.QRect(option.rect.left(), option.rect.top(), 3, option.rect.height())
            painter.fillRect(bar, QtGui.QColor(C_ACCENT))

        # text
        painter.setPen(QtGui.QColor(C_TEXT if (is_selected or is_hover) else C_DIM))
        fnt = painter.font()
        fnt.setPointSize(10)
        painter.setFont(fnt)
        text_rect = option.rect.adjusted(14, 0, -8, 0)
        painter.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeft,
                         index.data(Qt.DisplayRole))
        painter.restore()

    def sizeHint(self, option, index):
        return QtCore.QSize(WIN_W, 30)


class ABLauncherUI(QtWidgets.QWidget):
    """Floating AB tool launcher palette."""

    def __init__(self, parent=None):
        super().__init__(parent or _maya_main_window())

        self.setObjectName(WIN_OBJ)
        self.setWindowTitle(WIN_TITLE)
        self.setWindowFlags(Qt.Tool | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFixedWidth(WIN_W)
        self.resize(WIN_W, WIN_H)

        self._drag_pos = None
        self._tools = _build_tool_list()
        self._build_ui()
        self._populate()

    # ── Build UI ─────────────────────────────────────────────────────────────

    def _build_ui(self):
        main = QtWidgets.QVBoxLayout(self)
        main.setContentsMargins(0, 0, 0, 0)
        main.setSpacing(0)

        # Title bar
        title_bar = QtWidgets.QFrame()
        title_bar.setFixedHeight(36)
        title_bar.setStyleSheet("background:{};".format(C_BG))
        tb_lay = QtWidgets.QHBoxLayout(title_bar)
        tb_lay.setContentsMargins(10, 0, 6, 0)

        lbl = QtWidgets.QLabel(WIN_TITLE)
        lbl.setStyleSheet("color:{};font-weight:bold;font-size:11px;".format(C_ACCENT))
        tb_lay.addWidget(lbl)
        tb_lay.addStretch()

        close_btn = QtWidgets.QPushButton("✕")
        close_btn.setFixedSize(24, 24)
        close_btn.setStyleSheet(
            "QPushButton{{color:{};background:transparent;border:none;font-size:13px;}}"
            "QPushButton:hover{{color:#ff6060;}}".format(C_DIM))
        close_btn.clicked.connect(self.close)
        tb_lay.addWidget(close_btn)
        main.addWidget(title_bar)

        # Search box
        search_frame = QtWidgets.QFrame()
        search_frame.setStyleSheet("background:{};padding:4px 8px;".format(C_BG))
        sf_lay = QtWidgets.QHBoxLayout(search_frame)
        sf_lay.setContentsMargins(8, 4, 8, 4)

        self._search = QtWidgets.QLineEdit()
        self._search.setPlaceholderText("Search tools…")
        self._search.setStyleSheet(
            "QLineEdit{{background:{};color:{};border:1px solid #444455;"
            "border-radius:4px;padding:4px 8px;font-size:11px;}}"
            "QLineEdit:focus{{border:1px solid {};}}"
            .format(C_PANEL, C_TEXT, C_ACCENT))
        self._search.textChanged.connect(self._filter)
        sf_lay.addWidget(self._search)
        main.addWidget(search_frame)

        # Tool count label
        self._count_lbl = QtWidgets.QLabel()
        self._count_lbl.setAlignment(Qt.AlignRight)
        self._count_lbl.setStyleSheet(
            "color:{};font-size:9px;padding:0 10px;background:{};".format(C_DIM, C_BG))
        main.addWidget(self._count_lbl)

        # List
        self._list = QtWidgets.QListView()
        self._list.setStyleSheet(
            "QListView{{background:{};border:none;outline:none;}}"
            "QListView::item{{border-bottom:1px solid #22222e;}}".format(C_PANEL))
        self._list.setItemDelegate(ToolListDelegate(self._list))
        self._list.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self._list.setMouseTracking(True)
        self._list.doubleClicked.connect(self._launch_selected)
        main.addWidget(self._list)

        # Launch button
        launch_btn = QtWidgets.QPushButton("▶  Launch")
        launch_btn.setFixedHeight(38)
        launch_btn.setStyleSheet(
            "QPushButton{{background:{};color:#fff;border:none;"
            "font-size:12px;font-weight:bold;}}"
            "QPushButton:hover{{background:#5aaaff;}}".format(C_ACCENT))
        launch_btn.clicked.connect(self._launch_selected)
        main.addWidget(launch_btn)

        # Hint
        hint = QtWidgets.QLabel("Double-click or Enter to launch  •  Drag title to move")
        hint.setAlignment(Qt.AlignCenter)
        hint.setStyleSheet("color:{};font-size:9px;padding:4px;background:{};".format(C_DIM, C_BG))
        main.addWidget(hint)

        self.setStyleSheet("background:{};".format(C_BG))

    # ── Model ─────────────────────────────────────────────────────────────────

    def _populate(self):
        self._model = QStandardItemModel()
        for label, mod in self._tools:
            item = QStandardItem(label)
            item.setData(mod, Qt.UserRole)
            item.setEditable(False)
            self._model.appendRow(item)

        self._proxy = QSortFilterProxyModel()
        self._proxy.setSourceModel(self._model)
        self._proxy.setFilterCaseSensitivity(Qt.CaseInsensitive)
        self._proxy.setFilterKeyColumn(0)
        self._list.setModel(self._proxy)
        self._update_count()

    def _filter(self, text):
        self._proxy.setFilterFixedString(text)
        self._update_count()

    def _update_count(self):
        n = self._proxy.rowCount()
        self._count_lbl.setText("{} tools".format(n))

    # ── Launch ────────────────────────────────────────────────────────────────

    def _launch_selected(self, *_):
        idx = self._list.currentIndex()
        if not idx.isValid():
            if self._proxy.rowCount() == 1:
                idx = self._proxy.index(0, 0)
            else:
                return
        src_idx  = self._proxy.mapToSource(idx)
        mod_name = self._model.item(src_idx.row()).data(Qt.UserRole)
        self._run_tool(mod_name)

    def _run_tool(self, mod_name):
        sd = _scripts_dir()
        if sd not in sys.path:
            sys.path.insert(0, sd)
        try:
            mod = importlib.import_module(mod_name)
            importlib.reload(mod)
            mod.show()
        except Exception as e:
            cmds.warning("[ab_launcher] Could not launch {}: {}".format(mod_name, e))

    # ── Drag to move ──────────────────────────────────────────────────────────

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPos() - self.frameGeometry().topLeft()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_pos and event.buttons() == Qt.LeftButton:
            self.move(event.globalPos() - self._drag_pos)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_pos = None
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            self._launch_selected()
        elif event.key() == Qt.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)


# ── Entry point ───────────────────────────────────────────────────────────────

_launcher_instance = None


def show():
    """Launch the AB Tool Launcher palette."""
    global _launcher_instance
    try:
        _launcher_instance.close()
        _launcher_instance.deleteLater()
    except Exception:
        pass
    _launcher_instance = ABLauncherUI()
    _launcher_instance.show()
    _launcher_instance.raise_()
    _launcher_instance._search.setFocus()
    return _launcher_instance


show_ui = show   # alias
