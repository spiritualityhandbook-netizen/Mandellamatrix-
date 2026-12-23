#!/usr/bin/env python3
"""Shim: the suite moved to form/seats_panel_test.py
(Final-integration-B) so regress discovery + the coverage census
(both form/-scoped) register it; a gui.* LIST entry would read as
phantom there. This path stays runnable for old receipts/commands."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))

from form.seats_panel_test import main, smoke  # noqa: E402,F401

if __name__ == "__main__":
    sys.exit(main())
