"""State-directory authority — user state lives OUTSIDE the package.

One place decides where Mandellamatrix keeps local state (program
files, nursery, principal registry, journals, visual output):

    $MANDELLAMATRIX_STATE_DIR          if set (explicit choice wins)
    ~/.mandellamatrix/state            otherwise

Importing this module creates nothing. Callers that are about to
read or write state call ensure_state_dir(), which creates the
directory and performs the one-time legacy migration:

Migration (copy-intact, never destructive): state used to live in
``form/state/`` inside the package tree, which breaks read-only
installs and mixes user data with code. On first ensure, files from
the legacy directory are copied into the new state directory;
existing files in the new directory are never overwritten, the
legacy directory is left untouched (delete it yourself once you
have verified the copy), and a marker file prevents re-copying
files you later delete from the new location. Migration only runs
when the default location is in use — an explicit
$MANDELLAMATRIX_STATE_DIR is taken as-is, no copying into it.
"""

from __future__ import annotations

import os
import shutil
from typing import Optional

ENV_VAR = "MANDELLAMATRIX_STATE_DIR"
_MARKER = ".migrated-from-legacy-form-state"


def state_dir() -> str:
    """Resolved state directory path. Pure: creates nothing."""
    env = os.environ.get(ENV_VAR)
    if env:
        return os.path.abspath(os.path.expanduser(env))
    return os.path.join(os.path.expanduser("~"), ".mandellamatrix",
                        "state")


def legacy_state_dir() -> str:
    """Pre-move location inside the package tree (migration source)."""
    return os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "state")


def _migrate_legacy(target: str) -> int:
    """Copy legacy form/state into target, copy-intact. Returns the
    number of files copied. Never overwrites, never deletes."""
    legacy = legacy_state_dir()
    if os.path.abspath(legacy) == os.path.abspath(target):
        return 0
    if not os.path.isdir(legacy):
        return 0
    marker = os.path.join(target, _MARKER)
    if os.path.exists(marker):
        return 0
    copied = 0
    for dirpath, dirnames, filenames in os.walk(legacy):
        # Do not follow symlinked directories out of the legacy tree.
        dirnames[:] = [d for d in dirnames
                       if not os.path.islink(os.path.join(dirpath, d))]
        rel = os.path.relpath(dirpath, legacy)
        dest_dir = target if rel == "." else os.path.join(target, rel)
        os.makedirs(dest_dir, exist_ok=True)
        for name in filenames:
            src = os.path.join(dirpath, name)
            dest = os.path.join(dest_dir, name)
            if os.path.islink(src) or os.path.exists(dest):
                continue
            shutil.copy2(src, dest)
            copied += 1
    with open(marker, "w", encoding="utf-8") as fh:
        fh.write("Legacy state copied from %s (%d file(s)). "
                 "The legacy directory was left untouched.\n"
                 % (legacy, copied))
    return copied


def ensure_state_dir() -> str:
    """Create the state directory (migrating legacy state once, when
    using the default location) and return its path."""
    target = state_dir()
    os.makedirs(target, exist_ok=True)
    if not os.environ.get(ENV_VAR):
        _migrate_legacy(target)
    return target


def state_path(*parts: str) -> str:
    """Path inside the state directory. Pure: creates nothing."""
    return os.path.join(state_dir(), *parts)
