#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_annotator_v01.py  (was ab_Annotator)
"""
Maya Viewport Annotator
=======================

A tool for capturing Maya viewport screenshots and adding annotations.

Features
--------
* Capture the current viewport as an image (playblast still image)
* Temporarily turns **Viewport HUD** off during capture and restores it after (even on errors)
* Draw freehand annotations with adjustable pen size and colors
* Add arrows, rectangles and ellipses
* Erase with a soft square eraser (alpha-clear)
* Undo/redo drawing actions (Clear All is undoable, no prompts)
* Save annotated images to disk
* Copy annotated images to clipboard

Usage
-----
Run the script in Maya's Script Editor or save as a .py file and import::

    import viewport_annotator
    viewport_annotator.show_ui()

Notes
-----
- Script created by ameneu and ChatGPT
- Date: 2025-11-06
- Version: n02_008
"""
from __future__ import annotations

import os
import time
import math
import tempfile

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
import maya.mel as mel


# -----------------------------------------------------------------------------
# Maya/Qt helpers
# -----------------------------------------------------------------------------
def maya_main_window():
    """Return the Maya main window as a :class:`QtWidgets.QWidget`."""
    ptr = omui.MQtUtil.mainWindow()
    return wrapInstance(int(ptr), QtWidgets.QWidget)


def show_viewport_message(message, duration=3000):
    """Show a temporary in-viewport message.

    :param str message: Message to display
    :param int duration: Duration in milliseconds (default 3000)
    """
    try:
        cmds.inViewMessage(amg=message, pos='topCenter', fade=True, fst=duration, fontSize=14)
    except Exception:
        print("Viewport Annotator:", message)


def _focused_model_panel():
    """Best-effort fetch of the active model panel name.

    :returns: Panel name or ``None`` if not found
    :rtype: str or None
    """
    panel = cmds.getPanel(withFocus=True)
    if panel and cmds.getPanel(typeOf=panel) == 'modelPanel':
        return panel
    # fallback: first available modelPanel
    for p in cmds.getPanel(type='modelPanel') or []:
        try:
            if cmds.modelEditor(p, query=True, exists=True):
                return p
        except Exception:
            continue
    return None


def _viewport_bg_css():
    """Return the current viewport background as a CSS rgb() string.

    Tries gradient top/bottom; falls back to single background color.
    """
    qc = _viewport_bg_qcolor()
    return f"rgb({qc.red()},{qc.green()},{qc.blue()})"

def _viewport_bg_qcolor():
    """Return the current viewport background as a :class:`QtGui.QColor`."""
    try:
        try:
            grad = cmds.displayPref(q=True, displayGradient=True)
        except Exception:
            grad = False
        if grad:
            rt, gt, bt = cmds.displayRGBColor('backgroundTop', q=True)
            rb, gb, bb = cmds.displayRGBColor('backgroundBottom', q=True)
            r = (rt + rb) * 0.5
            g = (gt + gb) * 0.5
            b = (bt + bb) * 0.5
        else:
            r, g, b = cmds.displayRGBColor('background', q=True)
    except Exception:
        r, g, b = (0.24, 0.24, 0.24)
    R = int(max(0, min(255, round(r * 255.0))))
    G = int(max(0, min(255, round(g * 255.0))))
    B = int(max(0, min(255, round(b * 255.0))))
    return QtGui.QColor(R, G, B)


def _capture_viewport_png(hide_hud=True):
    """Capture current viewport to a temporary PNG using playblast.

    Temporarily disables **Viewport HUD** on the active model panel if
    ``hide_hud`` is True, then restores its previous value — even on errors.

    :param bool hide_hud: Whether to toggle HUD off during capture
    :returns: Absolute file path to the captured PNG or ``None`` on failure
    :rtype: str or None
    """
    # Prepare temp path
    temp_dir = tempfile.gettempdir()
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    temp_file = os.path.join(temp_dir, f"maya_viewport_capture_{timestamp}.jpg")

    current_frame = int(cmds.currentTime(query=True))

    # Manage HUD on the focused panel
    panel = _focused_model_panel()
    prev_hud = None
    if hide_hud and panel:
        try:
            prev_hud = cmds.modelEditor(panel, query=True, hud=True)
            if prev_hud:
                cmds.modelEditor(panel, edit=True, hud=False)
        except Exception:
            prev_hud = None

    try:
        # Capture still image via playblast
        result = cmds.playblast(
            completeFilename=temp_file,
            forceOverwrite=True,
            format='image',
            compression='jpg',
            quality=100,
            viewer=False,
            showOrnaments=True,  # HUD is off if we toggled it
            startTime=current_frame,
            endTime=current_frame,
            offScreen=False,
            percent=100
        )
        # Let OS flush
        time.sleep(0.3)
        if os.path.exists(temp_file) and os.path.getsize(temp_file) > 0:
            return temp_file
        show_viewport_message("Failed to capture viewport image")
        return None
    finally:
        # Restore HUD even if something failed
        if hide_hud and panel and prev_hud is not None:
            try:
                cmds.modelEditor(panel, edit=True, hud=prev_hud)
            except Exception:
                pass


# -----------------------------------------------------------------------------
# Drawing Canvas
# -----------------------------------------------------------------------------
class DrawingCanvas(QtWidgets.QLabel):
    """Canvas widget for drawing annotations on a captured image.

    Supports freehand pencil, arrow, rectangle, ellipse and eraser, with
    undo/redo stacks. Coordinates are one-to-one with the image.
    """

    def __init__(self, image_path, parent=None):
        super(DrawingCanvas, self).__init__(parent)

        # Load background image
        # Load background image and composite any alpha onto the viewport color
        qimg = QtGui.QImage(image_path)
        if qimg.isNull():
            # Fallback
            self.background_image = QtGui.QPixmap(image_path)
        else:
            if qimg.hasAlphaChannel():
                # Flatten transparent areas over the viewport bg color
                bg_col = _viewport_bg_qcolor()
                flat = QtGui.QImage(qimg.size(), QtGui.QImage.Format_RGB32)
                flat.fill(bg_col)
                p = QtGui.QPainter(flat)
                p.setRenderHint(QtGui.QPainter.Antialiasing)
                p.drawImage(0, 0, qimg)
                p.end()
                self.background_image = QtGui.QPixmap.fromImage(flat)
            else:
                self.background_image = QtGui.QPixmap.fromImage(qimg)

        # Drawing layer (transparent, same size)
        self.drawing_layer = QtGui.QPixmap(self.background_image.size())
        self.drawing_layer.fill(QtCore.Qt.transparent)

        # Ensure widget size maps 1:1 to image pixels
        self.setFixedSize(self.background_image.size())
        self.setPixmap(self.background_image)

        # Drawing state
        self.drawing = False
        self.last_point = QtCore.QPoint()
        self.start_point = QtCore.QPoint()

        # Config
        self.pen_color = QtGui.QColor(255, 0, 0)
        self.pen_width = 3
        self.current_tool = "pencil"  # pencil, arrow, rectangle, ellipse, eraser

        # Undo/redo
        self.undo_stack = []
        self.redo_stack = []
        self.max_undo_steps = 100

        # Shape preview
        self.preview_active = False
        self.temp_preview_state = None

        # Seed undo history
        self._save_state()

    # ---------------------------- state/utility ---------------------------- #
    def _save_state(self):
        """Push a copy of the current drawing layer onto the undo stack."""
        self.undo_stack.append(self.drawing_layer.copy())
        if len(self.undo_stack) > self.max_undo_steps:
            self.undo_stack.pop(0)
        self.redo_stack[:] = []

    def undo(self):
        """Undo the last action."""
        if len(self.undo_stack) > 1:
            self.redo_stack.append(self.undo_stack.pop())
            self.drawing_layer = self.undo_stack[-1].copy()
            self._update_display()
            return True
        return False

    def redo(self):
        """Redo the last undone action."""
        if self.redo_stack:
            state = self.redo_stack.pop()
            self.undo_stack.append(state)
            self.drawing_layer = state.copy()
            self._update_display()
            return True
        return False

    def clear_all(self, record_undo=True):
        """Clear all annotations (undoable by default)."""
        if record_undo:
            self._save_state()  # record pre-clear
        self.drawing_layer.fill(QtCore.Qt.transparent)
        if record_undo:
            self._save_state()  # record cleared state
        self.preview_active = False
        self.temp_preview_state = None
        self._update_display()

    def set_tool(self, tool):
        self.current_tool = tool

    def set_pen_color(self, color):
        self.pen_color = color

    def set_pen_width(self, width):
        self.pen_width = width

    def get_combined_image(self):
        combined = QtGui.QPixmap(self.background_image.size())
        painter = QtGui.QPainter(combined)
        painter.setRenderHint(QtGui.QPainter.Antialiasing)
        painter.drawPixmap(0, 0, self.background_image)
        painter.drawPixmap(0, 0, self.drawing_layer)
        painter.end()
        return combined

    def _update_display(self):
        self.setPixmap(self.get_combined_image())
        self.update()

    # ----------------------------- mouse events --------------------------- #
    def mousePressEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton:
            self.drawing = True
            self.last_point = event.pos()
            self.start_point = event.pos()
            self.preview_active = False
            self.temp_preview_state = None

    def mouseMoveEvent(self, event):
        if self.drawing and (event.buttons() & QtCore.Qt.LeftButton):
            if self.current_tool == "pencil":
                self._draw_line(self.last_point, event.pos())
                self.last_point = event.pos()
                self._update_display()
            elif self.current_tool == "eraser":
                self._erase_at(event.pos())
                self.last_point = event.pos()
                self._update_display()
            else:
                if not self.preview_active:
                    self.temp_preview_state = self.drawing_layer.copy()
                    self.preview_active = True
                else:
                    self.drawing_layer = self.temp_preview_state.copy()

                if self.start_point == event.pos():
                    return

                if self.current_tool == "arrow":
                    self._draw_arrow(self.start_point, event.pos())
                elif self.current_tool == "rectangle":
                    self._draw_rectangle(self.start_point, event.pos())
                elif self.current_tool == "ellipse":
                    self._draw_ellipse(self.start_point, event.pos())
                self._update_display()

    def mouseReleaseEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton and self.drawing:
            self.drawing = False
            if self.start_point == event.pos():
                return
            if self.current_tool in ("pencil", "eraser"):
                self._save_state()
            else:
                if not self.preview_active:
                    if self.current_tool == "arrow":
                        self._draw_arrow(self.start_point, event.pos())
                    elif self.current_tool == "rectangle":
                        self._draw_rectangle(self.start_point, event.pos())
                    elif self.current_tool == "ellipse":
                        self._draw_ellipse(self.start_point, event.pos())
                self._save_state()
                self.preview_active = False
                self.temp_preview_state = None

    # ------------------------------ drawing ops -------------------------- #
    def _painter_with_pen(self) -> QtGui.QPainter:
        p = QtGui.QPainter(self.drawing_layer)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        pen = QtGui.QPen(self.pen_color, self.pen_width, QtCore.Qt.SolidLine,
                         QtCore.Qt.RoundCap, QtCore.Qt.RoundJoin)
        p.setPen(pen)
        return p

    def _draw_line(self, start: QtCore.QPoint, end: QtCore.QPoint):
        p = self._painter_with_pen()
        p.drawLine(start, end)
        p.end()

    def _erase_at(self, pos: QtCore.QPoint):
        p = QtGui.QPainter(self.drawing_layer)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        p.setCompositionMode(QtGui.QPainter.CompositionMode_Clear)
        size = max(6, int(self.pen_width * 3))
        p.eraseRect(pos.x() - size // 2, pos.y() - size // 2, size, size)
        p.end()

    def _draw_arrow(self, start: QtCore.QPoint, end: QtCore.QPoint):
        if start == end:
            return
        p = self._painter_with_pen()
        # main shaft
        p.drawLine(start, end)

        # arrow head using robust trig
        sx, sy = start.x(), start.y()
        ex, ey = end.x(), end.y()
        angle = math.atan2(ey - sy, ex - sx)
        arrow_len = max(10.0, float(self.pen_width) * 5.0)
        spread = math.radians(30.0)

        left = QtCore.QPointF(
            ex - arrow_len * math.cos(angle - spread),
            ey - arrow_len * math.sin(angle - spread)
        )
        right = QtCore.QPointF(
            ex - arrow_len * math.cos(angle + spread),
            ey - arrow_len * math.sin(angle + spread)
        )
        poly = QtGui.QPolygonF([QtCore.QPointF(ex, ey), left, right])
        p.setBrush(QtGui.QBrush(self.pen_color))
        p.drawPolygon(poly)
        p.end()

    def _draw_rectangle(self, start: QtCore.QPoint, end: QtCore.QPoint):
        if start == end:
            return
        p = self._painter_with_pen()
        rect = QtCore.QRectF(start, end).normalized()
        p.drawRect(rect)
        p.end()

    def _draw_ellipse(self, start: QtCore.QPoint, end: QtCore.QPoint):
        if start == end:
            return
        p = self._painter_with_pen()
        rect = QtCore.QRectF(start, end).normalized()
        p.drawEllipse(rect)
        p.end()


# -----------------------------------------------------------------------------
# Main UI
# -----------------------------------------------------------------------------
class ViewportAnnotator(_AbClickAway, QtWidgets.QWidget):
    """Main window for the Viewport Annotator tool.

    Provides controls for capture, drawing tools, colors, save/copy,
    and a collapsible Help panel at the bottom.
    """

    def __init__(self, parent=None):
        super(ViewportAnnotator, self).__init__(parent or maya_main_window())

        self.window_title = "Viewport Annotator"
        self.setWindowTitle(self.window_title)
        self.setWindowFlags(QtCore.Qt.Tool)
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        self.move(520, 226)

        # Refs
        self.canvas = None
        self.canvas_window = None

        # Theme
        self.colors = {
            'bg_primary': '#393939',
            'bg_secondary': '#4A4A4A',
            'accent': '#5285A6',
            'accent_hover': '#6A9FBA',
            'success': '#6A9FBA',
            'warning': '#C9A961',
            'danger': '#A65252',
            'text': '#E5E5E5',
            'text_muted': '#999999'
        }
        self.base_font_size = 13

        # Current settings
        self.current_tool = 'pencil'
        self.pen_width = 3
        self.pen_color = QtGui.QColor(255, 0, 0)
        self.custom_color = QtGui.QColor(0, 0, 0)

        self._build_ui()

    # ------------------------------- UI build ----------------------------- #
    def _apply_styles(self):
        self.setStyleSheet(f"""
            QWidget {{
                background-color: {self.colors['bg_primary']};
                color: {self.colors['text']};
                font-family: 'Segoe UI', Arial, sans-serif;
                font-size: {self.base_font_size}px;
            }}
            QLabel {{ background: transparent; }}
            QFrame {{ background-color: {self.colors['bg_secondary']}; border: 1px solid {self.colors['bg_secondary']}; border-radius: 4px; }}
            QPushButton {{
                background-color: {self.colors['bg_secondary']};
                color: {self.colors['text']};
                border-radius: 4px;
                padding: 6px 8px;
                font-weight: bold;
                border: 1px solid {self.colors['bg_secondary']};
            }}
            QPushButton:hover {{ border: 1px solid {self.colors['accent']}; }}
            QPushButton:checked {{ border: 2px solid {self.colors['accent']}; background-color: {self.colors['accent_hover']}; }}
            QSlider::groove:horizontal {{ height: 6px; background: {self.colors['bg_secondary']}; border-radius: 3px; }}
            QSlider::handle:horizontal {{ background: {self.colors['accent']}; border: 2px solid {self.colors['bg_primary']}; width: 16px; height: 16px; margin: -6px 0; border-radius: 8px; }}
        """)

    def _build_ui(self):
        self.setFixedSize(300, 520)
        self._apply_styles()

        main = QtWidgets.QVBoxLayout(self)
        main.setContentsMargins(8, 8, 8, 8)
        main.setSpacing(6)

        # Header
        header = QtWidgets.QHBoxLayout()
        title = QtWidgets.QLabel(self.window_title)
        title.setStyleSheet(f"font-weight: bold; font-size: {self.base_font_size+1}px;")
        close_btn = QtWidgets.QPushButton("×")
        close_btn.setFixedSize(22, 22)
        close_btn.setStyleSheet(f"QPushButton {{ background-color: {self.colors['danger']}; color: white; border-radius: 11px; }}")
        close_btn.clicked.connect(self.close)
        header.addWidget(title)
        header.addStretch(1)
        header.addWidget(close_btn)
        main.addLayout(header)

        # Content
        wrap = QtWidgets.QFrame(); main.addWidget(wrap)
        content = QtWidgets.QVBoxLayout(wrap)
        content.setContentsMargins(8, 8, 8, 8)
        content.setSpacing(6)

        # Capture
        cap = QtWidgets.QPushButton("📸 Capture Viewport (HUD auto-off)")
        cap.setFixedHeight(36)
        cap.setStyleSheet(f"QPushButton {{ background-color: {self.colors['success']}; color: white; }}")
        cap.clicked.connect(self._capture_and_annotate)
        content.addWidget(cap)

        # Tools grid
        content.addWidget(self._hline())
        content.addWidget(self._label_bold("Drawing Tools:"))
        grid = QtWidgets.QGridLayout(); grid.setSpacing(4)
        self.tool_buttons = {}
        for (tid, text, r, c) in [
            ("pencil", "✏️ Pencil", 0, 0),
            ("arrow", "➔ Arrow", 0, 1),
            ("rectangle", "⬜ Rectangle", 1, 0),
            ("ellipse", "⭕ Ellipse", 1, 1),
            ("eraser", "🧹 Eraser", 2, 0),
        ]:
            b = QtWidgets.QPushButton(text); b.setCheckable(True)
            b.clicked.connect(lambda _=False, t=tid: self._set_tool(t))
            grid.addWidget(b, r, c); self.tool_buttons[tid] = b
        self.tool_buttons['pencil'].setChecked(True)
        content.addLayout(grid)

        # Width slider
        wrow = QtWidgets.QHBoxLayout()
        wrow.addWidget(QtWidgets.QLabel("Width:"))
        self.width_slider = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self.width_slider.setRange(1, 30); self.width_slider.setValue(3)
        self.width_slider.valueChanged.connect(self._on_width_changed)
        self.width_value = QtWidgets.QLabel("3"); self.width_value.setFixedWidth(24); self.width_value.setAlignment(QtCore.Qt.AlignRight)
        wrow.addWidget(self.width_slider, 1); wrow.addWidget(self.width_value)
        content.addLayout(wrow)

        # Colors
        content.addWidget(self._label_bold("Colors:"))
        cstrip = QtWidgets.QHBoxLayout(); cstrip.setSpacing(4)
        self.color_buttons = []
        for color, name in [
            (QtGui.QColor(255, 0, 0), "Red"),
            (QtGui.QColor(0, 255, 0), "Green"),
            (QtGui.QColor(255, 255, 0), "Yellow"),
            (QtGui.QColor(0, 0, 255), "Blue"),
            (QtGui.QColor(255, 255, 255), "White"),
        ]:
            btn = QtWidgets.QPushButton(); btn.setFixedSize(24, 24); btn.setCheckable(True)
            btn.setStyleSheet(f"background:{color.name()}; border:1px solid {self.colors['text_muted']}; border-radius:4px;")
            btn.color = color; btn.setToolTip(name)
            btn.clicked.connect(lambda _=False, b=btn: self._set_color(b.color))
            cstrip.addWidget(btn); self.color_buttons.append(btn)
        self.custom_btn = QtWidgets.QPushButton(); self.custom_btn.setFixedSize(24,24); self.custom_btn.setCheckable(True)
        self.custom_btn.color = self.custom_color
        self._update_custom_button()
        self.custom_btn.setToolTip("Custom")
        self.custom_btn.clicked.connect(self._choose_custom_color)
        cstrip.addWidget(self.custom_btn); self.color_buttons.append(self.custom_btn)
        self._update_color_checked()
        content.addLayout(cstrip)

        # Action buttons (appear after capture)
        self.action_frame = QtWidgets.QFrame(); self.action_frame.setVisible(False)
        al = QtWidgets.QVBoxLayout(self.action_frame); al.setContentsMargins(0,0,0,0); al.setSpacing(4)
        # Undo/Redo
        ur = QtWidgets.QHBoxLayout()
        ub = QtWidgets.QPushButton("↶ Undo"); ub.clicked.connect(self._undo)
        rb = QtWidgets.QPushButton("↷ Redo"); rb.clicked.connect(self._redo)
        ur.addWidget(ub); ur.addWidget(rb)
        al.addLayout(ur)
        # Clear (no warning)
        clr = QtWidgets.QPushButton("🗑️ Clear All")
        clr.setStyleSheet(f"QPushButton {{ background-color:{self.colors['danger']}; color:white; }}")
        clr.clicked.connect(self._clear_annotations)
        al.addWidget(clr)
        # Save/Copy
        sc = QtWidgets.QHBoxLayout()
        sv = QtWidgets.QPushButton("💾 Save Image"); sv.clicked.connect(self._save_image)
        cp = QtWidgets.QPushButton("📋 Copy to Clipboard"); cp.clicked.connect(self._copy_to_clipboard)
        sc.addWidget(sv); sc.addWidget(cp)
        al.addLayout(sc)
        content.addWidget(self.action_frame)

        # Collapsible Help (bottom)
        main.addWidget(self._collapsible_help())

    # --------------------------- small UI helpers ------------------------- #
    def _label_bold(self, text):
        l = QtWidgets.QLabel(text)
        l.setStyleSheet(f"font-weight:bold; font-size:{self.base_font_size}px;")
        return l

    def _hline(self):
        f = QtWidgets.QFrame(); f.setFrameShape(QtWidgets.QFrame.HLine)
        f.setStyleSheet(f"background:{self.colors['text_muted']}; height:1px;")
        return f

    def _collapsible_help(self):
        box = QtWidgets.QGroupBox()
        box.setTitle("Help")
        box.setCheckable(True)
        box.setChecked(False)
        box.toggled.connect(lambda s, b=box: b.setFixedHeight(60) if not s else b.setMaximumHeight(16777215))
        lay = QtWidgets.QVBoxLayout(box)
        help_lbl = QtWidgets.QLabel(
            """
<b>What this script does</b><br>
Captures your Maya viewport (with HUD auto-disabled) and lets you annotate the image with pencil, arrows, rectangles, ellipses, and an eraser. You can undo/redo, clear (undoable), copy to clipboard, or save.
<br><br>
<b>How it works</b><br>
1) Click <i>Capture Viewport</i>. The tool temporarily turns off the Viewport HUD on the active panel, playblasts a single PNG, then restores the HUD — even if an error occurs.<br>
2) Annotate in the canvas window. Choose a tool, set width/color, draw. Clear All instantly clears (and can be undone).<br>
3) Save or Copy when done.
<br><br>
<i>Created by ameneu and chatGPT — November 2025 — Version n02_007</i>
            """
        )
        help_lbl.setWordWrap(True)
        lay.addWidget(help_lbl)
        return box

    def _update_custom_button(self):
        self.custom_btn.setStyleSheet(f"background:{self.custom_color.name()}; border:1px solid {self.colors['text_muted']}; border-radius:4px;")

    # ------------------------------- actions ------------------------------ #
    def _set_tool(self, tool):
        self.current_tool = tool
        for tid, btn in self.tool_buttons.items():
            btn.setChecked(tid == tool)
        if self.canvas:
            self.canvas.set_tool(tool)

    def _on_width_changed(self, value):
        self.pen_width = value
        self.width_value.setText(str(value))
        if self.canvas:
            self.canvas.set_pen_width(value)

    def _set_color(self, color):
        self.pen_color = color
        if self.canvas:
            self.canvas.set_pen_color(color)
        self._update_color_checked()
        show_viewport_message(f"Pen color → {color.name()}")

    def _choose_custom_color(self):
        color = QtWidgets.QColorDialog.getColor(self.custom_color, self, "Choose Custom Color")
        if color.isValid():
            self.custom_color = color
            self.custom_btn.color = color
            self._update_custom_button()
            self._set_color(color)

    def _update_color_checked(self):
        for btn in self.color_buttons:
            btn.setChecked(getattr(btn, 'color', None) == self.pen_color)

    def _capture_and_annotate(self):
        show_viewport_message("Capturing viewport… (HUD off)")
        image_path = _capture_viewport_png(hide_hud=True)
        if image_path:
            self._open_canvas_window(image_path)
            show_viewport_message("Captured. Draw on the canvas window.")
        else:
            show_viewport_message("Failed to capture viewport.")

    def _open_canvas_window(self, image_path):
        if self.canvas_window:
            try:
                self.canvas_window.close()
            except Exception:
                pass
        self.canvas_window = QtWidgets.QWidget(None, QtCore.Qt.Window)
        self.canvas_window.setWindowTitle("Viewport Annotation Canvas")
        lay = QtWidgets.QVBoxLayout(self.canvas_window)
        lay.setContentsMargins(0,0,0,0)

        # Match the viewport background in the canvas window & scroll area
        css = _viewport_bg_css()
        self.canvas_window.setStyleSheet(f"background-color: {css};")

        scroll = QtWidgets.QScrollArea(); scroll.setWidgetResizable(False)
        scroll.viewport().setStyleSheet(f"background-color: {css};")

        self.canvas = DrawingCanvas(image_path)
        self.canvas.set_tool(self.current_tool)
        self.canvas.set_pen_width(self.pen_width)
        self.canvas.set_pen_color(self.pen_color)

        scroll.setWidget(self.canvas); lay.addWidget(scroll)
        self.action_frame.setVisible(True)
        self.canvas_window.show()

    def _undo(self):
        if self.canvas and self.canvas.undo():
            show_viewport_message("Undo")
        else:
            show_viewport_message("Nothing to undo")

    def _redo(self):
        if self.canvas and self.canvas.redo():
            show_viewport_message("Redo")
        else:
            show_viewport_message("Nothing to redo")

    def _clear_annotations(self):
        # No confirmation dialog per request
        if self.canvas:
            self.canvas.clear_all(record_undo=True)
            show_viewport_message("Cleared (undoable)")

    def _save_image(self):
        if not self.canvas:
            show_viewport_message("No image to save")
            return
        default_path = os.path.join(os.path.expanduser("~"), f"maya_annotated_{time.strftime('%Y%m%d_%H%M%S')}.png")
        file_path, _ = QtWidgets.QFileDialog.getSaveFileName(self, "Save Annotated Image", default_path, "PNG Images (*.png);;JPEG Images (*.jpg);;All Files (*.*)")
        if file_path:
            img = self.canvas.get_combined_image()
            if img.save(file_path):
                show_viewport_message(f"Saved → {file_path}")
            else:
                show_viewport_message("Save failed")

    def _copy_to_clipboard(self):
        if not self.canvas:
            show_viewport_message("No image to copy")
            return
        img = self.canvas.get_combined_image()
        QtWidgets.QApplication.clipboard().setPixmap(img)
        show_viewport_message("Copied to clipboard")

    # Drag the small window around easily
    def mousePressEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton:
            self._drag_pos = event.globalPos() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event):
        if hasattr(self, '_drag_pos') and event.buttons() == QtCore.Qt.LeftButton:
            self.move(event.globalPos() - self._drag_pos)

    def mouseReleaseEvent(self, event):
        self._drag_pos = None

    def closeEvent(self, event):
        if self.canvas_window:
            try:
                self.canvas_window.close()
            except Exception:
                pass
        event.accept()


# -----------------------------------------------------------------------------
# Public entry point
# -----------------------------------------------------------------------------

def show_ui():
    """Show the Viewport Annotator UI and return the instance."""
    global _viewport_annotator_ui
    try:
        _viewport_annotator_ui.close()
    except Exception:
        pass
    _viewport_annotator_ui = ViewportAnnotator()
    _viewport_annotator_ui.show()
    return _viewport_annotator_ui


# Auto-executable line
if __name__ == "__main__":
    show_ui()


# ── Callable entry point ──────────────────────────────────────────────────
show = show_ui  # alias — call: import ab_annotator_v01; ab_annotator_v01.show()
