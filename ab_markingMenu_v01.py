#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_markingMenu_v01.py  (was ab_MarkingMenu)
"""
ab_MarkingMenu
==============

A prototype PySide2 radial marking menu for Maya shelf buttons.

Provides a customisable radial pop-up that appears at the cursor position
when called from a shelf button (single left-click, no crash).

Supports up to 8 radial positions (N / NE / E / SE / S / SW / W / NW)
plus any number of linear *overflow* items listed below the ring.

To customise, edit the ``MENU_ITEMS`` dict at the top of the file.
Each radial entry needs a ``direction`` key (one of the 8 compass
strings), a ``label``, an optional ``icon`` (Maya icon name) and a
``command`` callable.  Overflow items omit ``direction``.

:notes:
    Script created by ameneu and Claude Sonnet 4.6
    Date: 2026-03-27
    Version: n01_001
"""

from __future__ import annotations

import math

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

# ---------------------------------------------------------------------------
# PySide2 / PySide6 compatibility shim (Maya 2025+)
# ---------------------------------------------------------------------------
try:
    _maya_ver = int(cmds.about(version=True).split()[0])
except Exception:
    _maya_ver = 2024

if _maya_ver >= 2025:
    try:
    except ImportError:
        pass


# ===========================================================================
# ▸  CUSTOMISE YOUR MENU ITEMS HERE
# ===========================================================================
# ``direction`` values: "N" | "NE" | "E" | "SE" | "S" | "SW" | "W" | "NW"
# Omit ``direction`` to place the item in the linear overflow list below the ring.
# ``color``  is optional; defaults to the theme accent blue.
# ===========================================================================
MENU_TITLE = "ab_ Tools"

MENU_ITEMS = [
    # ── Radial items ────────────────────────────────────────────────────────
    {
        "direction": "N",
        "label": "Smooth",
        "icon": "polySmooth.png",
        "color": "#4D99E6",
        "command": lambda: cmds.polySmooth(divisions=1),
    },
    {
        "direction": "NE",
        "label": "Bevel",
        "icon": "polyBevel.png",
        "color": "#4D99E6",
        "command": lambda: cmds.polyBevel(offset=0.1, segments=2),
    },
    {
        "direction": "E",
        "label": "Extrude",
        "icon": "polyExtrudeFace.png",
        "color": "#4D99E6",
        "command": lambda: cmds.polyExtrudeFacet(),
    },
    {
        "direction": "SE",
        "label": "Merge",
        "icon": "polyMerge.png",
        "color": "#4D99E6",
        "command": lambda: cmds.polyMergeVertex(distance=0.001),
    },
    {
        "direction": "S",
        "label": "Delete Hist",
        "icon": "deleteHistory.png",
        "color": "#E6994D",   # orange → destructive-ish
        "command": lambda: cmds.DeleteHistory(),
    },
    {
        "direction": "SW",
        "label": "Freeze",
        "icon": "makeIdentity.png",
        "color": "#E6994D",
        "command": lambda: cmds.makeIdentity(apply=True, t=1, r=1, s=1, n=0),
    },
    {
        "direction": "W",
        "label": "Center Piv",
        "icon": "centerPivot.png",
        "color": "#4D99E6",
        "command": lambda: cmds.xform(centerPivots=True),
    },
    {
        "direction": "NW",
        "label": "Combine",
        "icon": "polyUnite.png",
        "color": "#4D99E6",
        "command": lambda: cmds.polyUnite(constructionHistory=False),
    },
    # ── Linear overflow items (no direction key) ─────────────────────────
    {
        "label": "Triangulate",
        "icon": "polyTriangulate.png",
        "color": "#888888",
        "command": lambda: cmds.polyTriangulate(),
    },
    {
        "label": "Quad-ify",
        "icon": "polyQuad.png",
        "color": "#888888",
        "command": lambda: cmds.polyQuad(angle=30),
    },
]

# ===========================================================================
# Theme constants (AB_UI palette)
# ===========================================================================
_BG        = "#2B2B2B"
_BG2       = "#393939"
_BG3       = "#4A4A4A"
_ACCENT    = "#4D99E6"
_ORANGE    = "#E6994D"
_TEXT      = "#CCCCCC"
_TEXT_DIM  = "#777777"
_RING_CLR  = QtGui.QColor(77, 153, 230, 60)   # faint blue ring
_LINE_CLR  = QtGui.QColor(77, 153, 230, 40)   # connector lines
_FONT      = "Segoe UI"

# Radial layout
_RADIUS    = 100   # px from centre to button mid-point
_BTN_W     = 76
_BTN_H     = 26
_CX        = 160   # centre of window
_CY        = 160
_WIN_W     = _CX * 2
_WIN_H     = _CY * 2 + 60   # extra height for overflow strip at bottom

# Direction → angle in screen-space degrees (0 = East, CW positive)
_DIR_ANGLE = {
    "E":  0,   "SE": 45,  "S":  90,  "SW": 135,
    "W": 180,  "NW": 225, "N": 270,  "NE": 315,
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _maya_main_window() -> QtWidgets.QWidget:
    ptr = omui.MQtUtil.mainWindow()
    return wrapInstance(int(ptr), QtWidgets.QWidget)


def _show_message(msg: str, ms: int = 2500) -> None:
    try:
        cmds.inViewMessage(amg=msg, pos="botCenter", fade=True, fst=ms, fontSize=16)
    except Exception:
        print(msg)


# ---------------------------------------------------------------------------
# Radial button widget
# ---------------------------------------------------------------------------

class _RadialButton(QtWidgets.QPushButton):
    """
    Single button inside the radial ring.

    :param label: Text shown on the button.
    :param color: Hex colour string for the button background.
    :param parent: Parent widget.
    """

    def __init__(self, label: str, color: str = _ACCENT,
                 parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(label, parent)
        self.setFixedSize(_BTN_W, _BTN_H)
        self._color      = color
        self._color_hov  = self._lighten(color)
        self._apply_style(False)
        self.setCursor(QtGui.QCursor(QtCore.Qt.PointingHandCursor))

    # ------------------------------------------------------------------
    def _lighten(self, hex_col: str) -> str:
        c = QtGui.QColor(hex_col)
        h, s, v, a = c.getHsvF()
        return QtGui.QColor.fromHsvF(h, max(0, s - 0.1),
                                     min(1.0, v + 0.12), a).name()

    def _apply_style(self, hovered: bool) -> None:
        bg  = self._color_hov if hovered else self._color
        self.setStyleSheet(f"""
            QPushButton {{
                background-color: {bg};
                color: #FFFFFF;
                border-radius: 5px;
                font-family: '{_FONT}';
                font-size: 11px;
                font-weight: bold;
                border: 1px solid rgba(255,255,255,30);
                padding: 0px;
            }}
        """)

    def enterEvent(self, event):    # type: ignore[override]
        self._apply_style(True)
        super().enterEvent(event)

    def leaveEvent(self, event):    # type: ignore[override]
        self._apply_style(False)
        super().leaveEvent(event)


# ---------------------------------------------------------------------------
# Overflow (linear) button
# ---------------------------------------------------------------------------

class _OverflowButton(QtWidgets.QPushButton):
    """
    Compact linear button for overflow items below the ring.

    :param label: Button label.
    :param color: Hex accent colour.
    :param parent: Parent widget.
    """

    def __init__(self, label: str, color: str = _TEXT_DIM,
                 parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(label, parent)
        self.setFixedHeight(22)
        self.setCursor(QtGui.QCursor(QtCore.Qt.PointingHandCursor))
        self.setStyleSheet(f"""
            QPushButton {{
                background-color: {_BG3};
                color: {color};
                border-radius: 4px;
                font-family: '{_FONT}';
                font-size: 11px;
                border: 1px solid rgba(255,255,255,15);
                padding: 0 6px;
            }}
            QPushButton:hover {{
                background-color: #555555;
                color: #FFFFFF;
            }}
        """)


# ---------------------------------------------------------------------------
# Main marking-menu window
# ---------------------------------------------------------------------------

class MarkingMenuWidget(_AbClickAway, QtWidgets.QWidget):
    """
    Frameless radial marking-menu pop-up.

    Appears at the cursor position, closes when the user clicks outside
    (``Qt.Popup`` flag) or after an item is selected.

    :param items: List of item dicts (see ``MENU_ITEMS`` for schema).
    :param title: Centre hub label.
    :param parent: Maya main window.
    """

    def __init__(self, items: list[dict], title: str = "Menu",
                 parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent, QtCore.Qt.Popup | QtCore.Qt.FramelessWindowHint)
        self.setAttribute(QtCore.Qt.WA_TranslucentBackground)
        self.setFixedSize(_WIN_W, _WIN_H)

        self._items    = items
        self._title    = title
        self._radial   = [i for i in items if "direction" in i]
        self._overflow = [i for i in items if "direction" not in i]

        self._build_ui()

    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        # ── Background frame ─────────────────────────────────────────
        frame = QtWidgets.QFrame(self)
        frame.setGeometry(0, 0, _WIN_W, _WIN_H)
        frame.setStyleSheet(f"""
            QFrame {{
                background-color: {_BG};
                border-radius: 12px;
                border: 1px solid rgba(77,153,230,80);
            }}
        """)

        # ── Centre hub ──────────────────────────────────────────────
        hub = QtWidgets.QPushButton(self._title, self)
        hub.setFixedSize(70, 70)
        hub.move(_CX - 35, _CY - 35)
        hub.setStyleSheet(f"""
            QPushButton {{
                background-color: {_BG2};
                color: {_TEXT};
                border-radius: 35px;
                font-family: '{_FONT}';
                font-size: 10px;
                font-weight: bold;
                border: 2px solid {_ACCENT};
            }}
            QPushButton:hover {{
                background-color: {_BG3};
            }}
        """)
        hub.clicked.connect(self.close)
        hub.setCursor(QtGui.QCursor(QtCore.Qt.PointingHandCursor))

        # ── Radial buttons ───────────────────────────────────────────
        for item in self._radial:
            direction = item["direction"]
            angle_deg = _DIR_ANGLE.get(direction, 0)
            angle_rad = math.radians(angle_deg)

            bx = int(_CX + _RADIUS * math.cos(angle_rad) - _BTN_W / 2)
            by = int(_CY + _RADIUS * math.sin(angle_rad) - _BTN_H / 2)

            color = item.get("color", _ACCENT)
            btn   = _RadialButton(item["label"], color=color, parent=self)
            btn.move(bx, by)
            btn.setToolTip(f"[{direction}]  {item['label']}")
            cmd = item.get("command")
            if cmd:
                btn.clicked.connect(self._make_handler(cmd))

        # ── Overflow strip ──────────────────────────────────────────
        if self._overflow:
            strip_y   = _CY + _RADIUS + _BTN_H + 14
            item_w    = (_WIN_W - 16) // max(len(self._overflow), 1)
            item_w    = max(60, min(item_w, 120))
            total_w   = item_w * len(self._overflow)
            start_x   = _CX - total_w // 2

            sep = QtWidgets.QFrame(self)
            sep.setFrameShape(QtWidgets.QFrame.HLine)
            sep.setGeometry(12, strip_y - 6, _WIN_W - 24, 1)
            sep.setStyleSheet("background-color: rgba(255,255,255,20); border: none;")

            for idx, item in enumerate(self._overflow):
                color = item.get("color", _TEXT_DIM)
                btn   = _OverflowButton(item["label"], color=color, parent=self)
                btn.setFixedWidth(item_w - 4)
                btn.move(start_x + idx * item_w, strip_y)
                btn.setToolTip(item["label"])
                cmd = item.get("command")
                if cmd:
                    btn.clicked.connect(self._make_handler(cmd))

        # ── Direction labels (tiny compass hints) ────────────────────
        for direction, angle_deg in _DIR_ANGLE.items():
            angle_rad = math.radians(angle_deg)
            lx = int(_CX + 48 * math.cos(angle_rad) - 8)
            ly = int(_CY + 48 * math.sin(angle_rad) - 7)
            lbl = QtWidgets.QLabel(direction, self)
            lbl.setFixedSize(16, 14)
            lbl.move(lx, ly)
            lbl.setStyleSheet(f"""
                color: rgba(77,153,230,120);
                font-family: '{_FONT}';
                font-size: 8px;
                font-weight: bold;
                background: transparent;
            """)
            lbl.setAlignment(QtCore.Qt.AlignCenter)

    # ------------------------------------------------------------------
    def _make_handler(self, cmd):
        """
        Return a slot that executes *cmd* then closes the menu.

        :param cmd: Callable to execute.
        :returns: Slot function.
        :rtype: callable
        """
        def handler():
            self.close()
            try:
                cmd()
            except Exception as exc:
                _show_message(f"<span style='color:#E6994D;'>Error: {exc}</span>")
        return handler

    # ------------------------------------------------------------------
    def paintEvent(self, event: QtGui.QPaintEvent) -> None:
        """
        Draw the translucent ring and connector lines.

        :param event: Paint event.
        """
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.Antialiasing)

        # Outer ring (faint)
        painter.setPen(QtGui.QPen(_RING_CLR, 1.5, QtCore.Qt.DashLine))
        painter.setBrush(QtCore.Qt.NoBrush)
        painter.drawEllipse(
            QtCore.QPointF(_CX, _CY),
            float(_RADIUS),
            float(_RADIUS)
        )

        # Connector lines from centre to each occupied slot
        painter.setPen(QtGui.QPen(_LINE_CLR, 1, QtCore.Qt.SolidLine))
        for item in self._radial:
            angle_rad = math.radians(_DIR_ANGLE[item["direction"]])
            ex = _CX + _RADIUS * math.cos(angle_rad)
            ey = _CY + _RADIUS * math.sin(angle_rad)
            painter.drawLine(
                QtCore.QPointF(_CX, _CY),
                QtCore.QPointF(ex, ey)
            )

        painter.end()


# ---------------------------------------------------------------------------
# Help dialog
# ---------------------------------------------------------------------------

def _show_help() -> None:
    """
    Display the help pop-up for ab_MarkingMenu.
    """
    dlg = QtWidgets.QDialog(_maya_main_window())
    dlg.setWindowTitle("ab_MarkingMenu — Help")
    dlg.setFixedSize(400, 360)
    dlg.setStyleSheet(f"""
        QDialog {{
            background-color: {_BG};
            color: {_TEXT};
            font-family: '{_FONT}';
            font-size: 12px;
        }}
        QPushButton {{
            background-color: {_ACCENT};
            color: white;
            border-radius: 5px;
            padding: 6px 16px;
            font-weight: bold;
        }}
        QPushButton:hover {{ background-color: #5BADF0; }}
    """)

    lay = QtWidgets.QVBoxLayout(dlg)
    lay.setContentsMargins(20, 20, 20, 16)
    lay.setSpacing(10)

    title = QtWidgets.QLabel("<b>ab_MarkingMenu</b>")
    title.setStyleSheet(f"font-size: 15px; color: {_ACCENT};")
    lay.addWidget(title)

    body = QtWidgets.QLabel(
        "<b>What it does:</b><br>"
        "A radial marking-menu pop-up for Maya shelf buttons. "
        "One click opens a ring of tool shortcuts around the cursor — "
        "no right-click required, no Maya crash.<br><br>"

        "<b>How it works:</b><br>"
        "• Assign <code>ab_MarkingMenu.show_menu()</code> to a shelf button.<br>"
        "• The menu spawns at the cursor with up to 8 radial slots "
        "(N / NE / E / SE / S / SW / W / NW).<br>"
        "• Additional items appear as a linear strip below the ring.<br>"
        "• Click any item to execute its command.<br>"
        "• Click outside the menu or the centre hub to dismiss.<br><br>"

        "<b>Customise:</b><br>"
        "Edit <code>MENU_ITEMS</code> and <code>MENU_TITLE</code> at the "
        "top of <code>ab_MarkingMenu.py</code>.<br><br>"

        "<i>Created by ameneu and Claude Sonnet 4.6<br>"
        "March 2026 — Version n01_001</i>"
    )
    body.setWordWrap(True)
    body.setStyleSheet(f"color: {_TEXT}; font-size: 12px; line-height: 160%;")
    lay.addWidget(body)

    lay.addStretch()

    close_btn = QtWidgets.QPushButton("Close")
    close_btn.clicked.connect(dlg.close)
    lay.addWidget(close_btn, alignment=QtCore.Qt.AlignRight)

    dlg.exec_()


# ---------------------------------------------------------------------------
# Help launcher window (tiny shelf-style launcher with ? button)
# ---------------------------------------------------------------------------

class MarkingMenuLauncher(QtWidgets.QWidget):
    """
    Tiny persistent launcher widget.

    Shows a *Launch Menu* button and a *?* help button side-by-side.
    This is optional — ``show_menu()`` can be called directly from a
    shelf button without any launcher window.

    :param parent: Maya main window.
    """

    TOOL_ID = "ab_MarkingMenu"

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent or _maya_main_window())
        self.setWindowTitle("ab_MarkingMenu")
        self.setWindowFlags(
            QtCore.Qt.FramelessWindowHint | QtCore.Qt.Window | QtCore.Qt.Tool
        )
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        self.setFixedSize(200, 42)
        self._drag_pos = None
        self._build_ui()

    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        self.setStyleSheet(f"""
            QWidget {{
                background-color: {_BG2};
                border-radius: 8px;
                border: 1px solid rgba(77,153,230,60);
            }}
        """)

        lay = QtWidgets.QHBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(4)

        # Title label (doubles as drag handle)
        title = QtWidgets.QLabel("ab_MarkingMenu")
        title.setStyleSheet(f"""
            color: {_TEXT};
            font-family: '{_FONT}';
            font-size: 11px;
            font-weight: bold;
            background: transparent;
            border: none;
        """)
        lay.addWidget(title)
        lay.addStretch()

        # Help button
        help_btn = QtWidgets.QPushButton("?")
        help_btn.setFixedSize(20, 20)
        help_btn.setToolTip("Help")
        help_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {_ORANGE};
                color: white;
                border-radius: 10px;
                font-size: 11px;
                font-weight: bold;
                border: none;
            }}
            QPushButton:hover {{ background-color: #F2A659; }}
        """)
        help_btn.clicked.connect(_show_help)
        lay.addWidget(help_btn)

        # Launch button
        launch_btn = QtWidgets.QPushButton("▶  Launch")
        launch_btn.setFixedHeight(28)
        launch_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {_ACCENT};
                color: white;
                border-radius: 5px;
                font-family: '{_FONT}';
                font-size: 11px;
                font-weight: bold;
                padding: 0 10px;
                border: none;
            }}
            QPushButton:hover {{ background-color: #5BADF0; }}
        """)
        launch_btn.clicked.connect(show_menu)
        lay.addWidget(launch_btn)

        # Close button
        close_btn = QtWidgets.QPushButton("×")
        close_btn.setFixedSize(18, 18)
        close_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: rgba(255,255,255,15);
                color: {_TEXT};
                border-radius: 9px;
                font-size: 13px;
                border: none;
                padding: 0;
            }}
            QPushButton:hover {{ background-color: #C0392B; color: white; }}
        """)
        close_btn.clicked.connect(self.close)
        lay.addWidget(close_btn)

    # ------------------------------------------------------------------
    # Drag to move
    def mousePressEvent(self, event: QtGui.QMouseEvent) -> None:
        if event.button() == QtCore.Qt.LeftButton:
            self._drag_pos = event.globalPos() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event: QtGui.QMouseEvent) -> None:
        if self._drag_pos and event.buttons() == QtCore.Qt.LeftButton:
            self.move(event.globalPos() - self._drag_pos)

    def mouseReleaseEvent(self, event: QtGui.QMouseEvent) -> None:
        self._drag_pos = None

    def closeEvent(self, event: QtGui.QCloseEvent) -> None:
        pos = self.pos()
        cmds.optionVar(iv=(self.TOOL_ID + "_winX", pos.x()))
        cmds.optionVar(iv=(self.TOOL_ID + "_winY", pos.y()))
        super().closeEvent(event)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

_menu_instance: MarkingMenuWidget | None = None
_launcher_instance: MarkingMenuLauncher | None = None


def show_menu() -> None:
    """
    Spawn the radial marking menu at the current cursor position.

    Call this directly from a Maya shelf button::

        import ab_MarkingMenu; ab_MarkingMenu.show_menu()

    :returns: None
    """
    global _menu_instance

    try:
        if _menu_instance is not None:
            _menu_instance.close()
    except Exception:
        pass

    _menu_instance = MarkingMenuWidget(
        items=MENU_ITEMS,
        title=MENU_TITLE,
        parent=_maya_main_window(),
    )

    # Centre on cursor
    cursor = QtGui.QCursor.pos()
    _menu_instance.move(cursor.x() - _WIN_W // 2, cursor.y() - _CY)
    _menu_instance.show()
    _menu_instance.raise_()


def show_ui() -> MarkingMenuLauncher:
    """
    Show the optional persistent launcher widget.

    Restores last window position from ``optionVar``; defaults to (520, 226).

    :returns: The launcher instance.
    :rtype: MarkingMenuLauncher
    """
    global _launcher_instance

    try:
        _launcher_instance.close()
    except Exception:
        pass

    _launcher_instance = MarkingMenuLauncher()

    x = (cmds.optionVar(q="ab_MarkingMenu_winX")
         if cmds.optionVar(ex="ab_MarkingMenu_winX") else 520)
    y = (cmds.optionVar(q="ab_MarkingMenu_winY")
         if cmds.optionVar(ex="ab_MarkingMenu_winY") else 226)

    _launcher_instance.move(x, y)
    _launcher_instance.show()
    return _launcher_instance


# ---------------------------------------------------------------------------
# Auto-execute
# ---------------------------------------------------------------------------
show_ui()


# ── Callable entry point ──────────────────────────────────────────────────
show = show_ui  # alias — call: import ab_markingMenu_v01; ab_markingMenu_v01.show()
