#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Upgraded by ab_upgrade_tool — Maya 2024 / 2026 compatible
# New name: ab_smartSearch_v01.py  (was ab_SmartSearch)
"""
Smart Search Diagnostic Test
============================

Tests if DuckDuckGo API is working for Height Reference Smart Search feature.

Usage:
    Simply run this script in Maya's Script Editor - it will auto-execute
    and show detailed diagnostic information.

Notes:
    Script created by ameneu and Claude Sonnet 4.5
    Date: 2025-12-12
    Version: n01_001
"""

def test_smart_search(query="giraffe"):
    """Test the Smart Search functionality."""
    import re
    import ssl
    import json
    
    print("\n" + "="*60)
    print("Testing Smart Search for: '{}'".format(query))
    print("="*60)
    
    try:
        # Disable SSL verification
        try:
            _create_unverified_https_context = ssl._create_unverified_context
        except AttributeError:
            pass
        else:
            ssl._create_default_https_context = _create_unverified_https_context
        
        # Python 2/3 compatibility
        try:
            from urllib2 import urlopen, quote, Request
        except ImportError:
            from urllib.request import urlopen, Request
            from urllib.parse import quote
        
        # Build URL
        search_term = quote("{} height cm".format(query))
        url = "https://api.duckduckgo.com/?q={}&format=json".format(search_term)
        
        print("\n1. URL: {}".format(url))
        
        # Create request
        request = Request(url)
        request.add_header('User-Agent', 'Mozilla/5.0')
        
        print("2. Sending request...")
        
        # Open URL
        response = urlopen(request, timeout=10)
        
        print("3. Response received! Status: OK")
        
        # Parse JSON
        data = json.loads(response.read().decode('utf-8'))
        
        print("4. JSON parsed successfully")
        print("\n--- API Response Data ---")
        print("Abstract: {}".format(data.get('Abstract', 'None')))
        print("AbstractText: {}".format(data.get('AbstractText', 'None')))
        
        # Parse results
        text_to_search = data.get('Abstract', '') + ' ' + data.get('AbstractText', '')
        
        # Also check RelatedTopics
        print("\nRelatedTopics count: {}".format(len(data.get('RelatedTopics', []))))
        for i, topic in enumerate(data.get('RelatedTopics', [])[:3]):
            if isinstance(topic, dict):
                topic_text = topic.get('Text', '')
                text_to_search += ' ' + topic_text
                print("  Topic {}: {}".format(i+1, topic_text[:100]))
        
        print("\n--- Searching for measurements ---")
        
        # Look for cm
        cm_match = re.search(r'(\d+\.?\d*)\s*(?:cm|centimeter)', text_to_search, re.IGNORECASE)
        if cm_match:
            height_cm = float(cm_match.group(1))
            print("✓ Found CM: {:.1f}cm".format(height_cm))
            return height_cm
        
        # Look for meters
        m_match = re.search(r'(\d+\.?\d*)\s*(?:m|meter)(?:\s|,|\.|\))', text_to_search, re.IGNORECASE)
        if m_match:
            meters = float(m_match.group(1))
            if 0.1 <= meters <= 50:
                height_cm = meters * 100
                print("✓ Found METERS: {:.1f}m = {:.1f}cm".format(meters, height_cm))
                return height_cm
        
        # Look for feet/inches
        ft_match = re.search(r'(\d+)\s*(?:feet|ft|\')\s*(\d+)?\s*(?:inches|in|\")?', text_to_search, re.IGNORECASE)
        if ft_match:
            feet = float(ft_match.group(1))
            inches = float(ft_match.group(2)) if ft_match.group(2) else 0
            height_cm = (feet * 12 + inches) * 2.54
            print("✓ Found FEET/INCHES: {}'{}\" = {:.1f}cm".format(int(feet), int(inches), height_cm))
            return height_cm
        
        print("✗ No measurement found in response")
        print("\nFull text searched:")
        print(text_to_search[:500])
        return None
        
    except Exception as e:
        print("\n✗ ERROR: {}".format(str(e)))
        import traceback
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

        traceback.print_exc()
        return None

# Auto-run when executed
if __name__ == "__main__":
    print("\n" + "="*70)
    print("SMART SEARCH DIAGNOSTIC TEST")
    print("="*70)
    print("\nTesting common queries:")
    
    test_queries = ["giraffe", "boxer dog", "door", "basketball hoop", "elephant"]
    
    results = []
    for query in test_queries:
        result = test_smart_search(query)
        if result:
            print("\n✓ SUCCESS: Found {:.1f}cm for '{}'".format(result, query))
            results.append((query, result, True))
        else:
            print("\n✗ FAILED: No measurement for '{}'".format(query))
            results.append((query, None, False))
        print("-" * 70)
    
    # Summary
    print("\n" + "="*70)
    print("SUMMARY")
    print("="*70)
    successes = sum(1 for r in results if r[2])
    print("\nTests passed: {}/{}".format(successes, len(results)))
    
    if successes > 0:
        print("\n✓ Smart Search API is WORKING!")
        print("\nSuccessful queries:")
        for query, height, success in results:
            if success:
                print("  • '{}': {:.1f}cm".format(query, height))
    else:
        print("\n✗ Smart Search API is NOT WORKING")
        print("\nPossible issues:")
        print("  • Internet connection blocked")
        print("  • Firewall/antivirus blocking HTTPS")
        print("  • DuckDuckGo API unavailable")
        print("  • SSL certificate issues")
    
    print("\n" + "="*70)

======================================================================
SMART SEARCH DIAGNOSTIC TEST
======================================================================

Testing common queries:

============================================================
Testing Smart Search for: 'giraffe'
============================================================

1. URL: https://api.duckduckgo.com/?q=giraffe%20height%20cm&format=json
2. Sending request...
3. Response received! Status: OK
4. JSON parsed successfully

--- API Response Data ---
Abstract: 
AbstractText: 

RelatedTopics count: 0

--- Searching for measurements ---
✗ No measurement found in response

Full text searched:
 

✗ FAILED: No measurement for 'giraffe'
----------------------------------------------------------------------

============================================================
Testing Smart Search for: 'boxer dog'
============================================================

1. URL: https://api.duckduckgo.com/?q=boxer%20dog%20height%20cm&format=json
2. Sending request...
3. Response received! Status: OK
4. JSON parsed successfully

--- API Response Data ---
Abstract: 
AbstractText: 

RelatedTopics count: 0

--- Searching for measurements ---
✗ No measurement found in response

Full text searched:
 

✗ FAILED: No measurement for 'boxer dog'
----------------------------------------------------------------------

============================================================
Testing Smart Search for: 'door'
============================================================

1. URL: https://api.duckduckgo.com/?q=door%20height%20cm&format=json
2. Sending request...
3. Response received! Status: OK
4. JSON parsed successfully

--- API Response Data ---
Abstract: 
AbstractText: 

RelatedTopics count: 0

--- Searching for measurements ---
✗ No measurement found in response

Full text searched:
 

✗ FAILED: No measurement for 'door'
----------------------------------------------------------------------

============================================================
Testing Smart Search for: 'basketball hoop'
============================================================

1. URL: https://api.duckduckgo.com/?q=basketball%20hoop%20height%20cm&format=json
2. Sending request...
3. Response received! Status: OK
4. JSON parsed successfully

--- API Response Data ---
Abstract: 
AbstractText: 

RelatedTopics count: 0

--- Searching for measurements ---
✗ No measurement found in response

Full text searched:
 

✗ FAILED: No measurement for 'basketball hoop'
----------------------------------------------------------------------

============================================================
Testing Smart Search for: 'elephant'
============================================================

1. URL: https://api.duckduckgo.com/?q=elephant%20height%20cm&format=json
2. Sending request...
3. Response received! Status: OK
4. JSON parsed successfully

--- API Response Data ---
Abstract: 
AbstractText: 

RelatedTopics count: 0

--- Searching for measurements ---
✗ No measurement found in response

Full text searched:
 

✗ FAILED: No measurement for 'elephant'
----------------------------------------------------------------------

======================================================================
SUMMARY
======================================================================

Tests passed: 0/5

✗ Smart Search API is NOT WORKING

Possible issues:
  • Internet connection blocked
  • Firewall/antivirus blocking HTTPS
  • DuckDuckGo API unavailable
  • SSL certificate issues

======================================================================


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
