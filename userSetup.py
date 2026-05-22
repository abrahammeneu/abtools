#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
userSetup.py  — AB Maya Scripts auto-setup
==========================================
Place this file in your Maya scripts folder so it runs on every Maya startup:
  Windows : C:/Users/<you>/Documents/maya/scripts/userSetup.py
  Linux   : ~/maya/scripts/userSetup.py

What it does:
  1. Adds the ab_scripts_new_2026 folder to sys.path so you can import
     any ab_ tool directly:
         import ab_arnoldStudio_v02; ab_arnoldStudio_v02.show()
  2. Defines a global helper  show_tool("arnoldStudio")  that fuzzy-matches
     the tool name and launches it.
  3. (Optional) prints a welcome line listing available tools.
"""

import os
import sys
import maya.utils


def _setup_ab_tools():
    """Called once after Maya's UI is ready."""

    # ── 1. Locate the scripts folder ─────────────────────────────────────────
    # Default: same directory as this userSetup.py
    _THIS_DIR = os.path.dirname(os.path.abspath(__file__))

    # If you keep the scripts in a different folder, set AB_SCRIPTS_PATH:
    _SCRIPTS_DIR = os.environ.get("AB_SCRIPTS_PATH", _THIS_DIR)

    if _SCRIPTS_DIR not in sys.path:
        sys.path.insert(0, _SCRIPTS_DIR)

    # ── 2. Build the tool registry ───────────────────────────────────────────
    import glob
    _tools = {}
    for _fpath in sorted(glob.glob(os.path.join(_SCRIPTS_DIR, "ab_*.py"))):
        _mod = os.path.splitext(os.path.basename(_fpath))[0]
        # key = short name without "ab_" prefix and version suffix
        # e.g.  ab_arnoldStudio_v02  →  "arnoldstudio"
        _key = _mod.replace("ab_", "").lower()
        _key = __import__("re").sub(r"_v\d+$", "", _key)
        _tools[_key] = _mod
        _tools[_mod] = _mod   # also register full name

    # ── 3. Global launcher function ──────────────────────────────────────────
    def show_tool(name):
        """
        Launch any AB Maya tool by short name.

        Examples
        --------
        show_tool("arnoldStudio")   # case-insensitive
        show_tool("gifItPro")
        show_tool("creaseMaster")
        show_tool("ikeaBrowser")
        """
        import re as _re
        _key = _re.sub(r"_v\d+$", "", name.replace("ab_", "")).lower()

        mod_name = _tools.get(_key)
        if mod_name is None:
            # fuzzy: find first key that contains the search string
            for k, v in _tools.items():
                if _key in k:
                    mod_name = v
                    break

        if mod_name is None:
            _available = sorted(set(_tools.values()))
            raise ValueError(
                "Tool '{}' not found.\nAvailable: {}".format(
                    name, ", ".join(_available)))

        import importlib
        mod = importlib.import_module(mod_name)
        importlib.reload(mod)
        mod.show()

    # ── 4. Expose globally ───────────────────────────────────────────────────
    import builtins
    builtins.show_tool = show_tool
    builtins._ab_tools = _tools

    print("[AB tools] {} scripts ready — call show_tool('toolName') or "
          "import ab_launcher; ab_launcher.show()".format(len(set(_tools.values()))))


# Defer until Maya UI is fully initialised
maya.utils.executeDeferred(_setup_ab_tools)
