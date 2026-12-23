#!/usr/bin/env python3
"""Shim: the suite moved to form/english_dock_test.py (2026-12-22)
so regress discovery + the coverage census (both form/-scoped)
register it; a gui.* LIST entry would read as phantom there.
This path stays runnable for old receipts/commands."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))

from form.english_dock_test import smoke  # noqa: E402,F401

if __name__ == "__main__":
    sys.exit(0 if smoke() else 1)
