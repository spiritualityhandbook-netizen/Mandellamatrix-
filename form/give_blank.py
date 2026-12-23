#!/usr/bin/env python3
"""
Give a blank Mandellamatrix plane to someone.

08[Create] >> 50[Manifest] : 10[Keep] :: BlankGive

Creates a clean owner plane (welcome only or truly empty),
saves program_<owner>.json, writes a tiny START.txt next to state.

Usage:
  python -m form.give_blank --owner <registered-handle> --yes-reset
  python -m form.give_blank --guest --yes-reset

The recipient must be a registered principal (form.principals)
or explicit guest; a typed name alone is not an identity.
"""

from __future__ import annotations

import os
import sys

try:
    from form.open import open_program
    from form.dell_matrix.blank_cube import give, BlankCube
except ImportError:
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
    from form.open import open_program
    from form.dell_matrix.blank_cube import give, BlankCube


def give_blank(owner=None, empty: bool = False,
               confirm_reset: bool = False, guest: bool = False,
               actor=None) -> dict:
    # Whole-state reset guard: this overwrites the owner's saved
    # plane. Callers must opt in explicitly; the CLI asks first.
    # Identity guard: recipient is a registered principal or
    # explicit guest; when an actor is named, resetting a plane
    # is a human (merge-level) act — AI seats and guest refuse.
    from form.principals import require_permission, resolve_owner
    if owner is not None and (not isinstance(owner, str)
            or owner.startswith("-") or "/" in owner
            or "\\" in owner or ".." in owner):
        raise ValueError("invalid owner name: %r" % owner)
    identity = resolve_owner(owner, guest=guest)
    owner = identity["owner"]
    if actor is not None:
        require_permission(actor, "merge")
    if not confirm_reset:
        raise ValueError(
            "give_blank resets saved state for %r; pass "
            "confirm_reset=True (CLI: --yes-reset) to proceed" % owner)
    p = open_program(owner, guest=identity["is_guest"])
    if empty:
        p.cube.session.plane.units.clear()
        p.cube.session.plane.sandboxes.clear()
    # gates stay default OFF
    if p.enhance.on or p.sandbox.on or p.ambient.master_on:
        raise RuntimeError("gate defaults must be OFF for a blank give")

    # clean owner plane = explicit whole-state reset intent
    path = p.save(reset=True)
    pack_cube = BlankCube(owner=owner, clean=True)
    pack_cube.session = p.cube.session
    pack_path = pack_cube.write_pack()

    from form.state_paths import ensure_state_dir
    state_dir = ensure_state_dir()
    start = os.path.join(state_dir, f"START_{owner}.txt")
    with open(start, "w", encoding="utf-8") as f:
        f.write(
            f"""Mandellamatrix — blank for {owner}

1) Open Terminal in the Mandellamatrix folder (the one that contains form/)

2) Run:
   python -m form.repl --owner {owner} --load

3) Type:
   tutorial
   place my1 MyFirstIdea words about what matters to me
   show
   save

Defaults (safe):
  enhance OFF · sandbox OFF · ambient OFF

Your cube is yours. Floor is shared and locked.
"""
        )
    return {
        "owner": owner,
        "principal_handle": identity["principal_handle"],
        "is_guest": identity["is_guest"],
        "identity_status": identity["identity_status"],
        "save": path,
        "pack": pack_path,
        "start": start,
        "units": list(p.cube.session.plane.units.keys()),
        "enhance": p.enhance.on,
        "sandbox": p.sandbox.on,
    }


def main() -> None:
    if any(a in ("-h", "--help") for a in sys.argv[1:]):
        print("Usage: python3 -m form.give_blank "
              "(--owner HANDLE | --guest) [--actor HANDLE] "
              "[--empty] --yes-reset")
        print("Resets the recipient's saved plane to blank. "
              "Recipient must be a registered principal or "
              "explicit guest. --yes-reset is required; "
              "there is no undo.")
        return
    owner = None
    actor = None
    guest = "--guest" in sys.argv
    empty = "--empty" in sys.argv
    for i, a in enumerate(sys.argv):
        if a == "--owner" and i + 1 < len(sys.argv):
            owner = sys.argv[i + 1]
        if a == "--actor" and i + 1 < len(sys.argv):
            actor = sys.argv[i + 1]
    if owner is None and not guest:
        print("Refusing: name a registered principal "
              "(--owner HANDLE) or explicit --guest.")
        raise SystemExit(2)
    if "--yes-reset" not in sys.argv:
        print("Refusing: this resets saved state for %s."
              % (owner or "guest"))
        print("Re-run with --yes-reset if that is really intended.")
        raise SystemExit(2)
    from form.principals import RegistryError
    try:
        out = give_blank(owner, empty=empty, confirm_reset=True,
                         guest=guest, actor=actor)
    except (RegistryError, ValueError) as exc:
        print("Refused: %s" % exc, file=sys.stderr)
        raise SystemExit(1)
    owner = out["owner"]
    print("08[Create] >> 50[Manifest] :: BlankGive")
    print("English: Blank matrix ready.\n")
    for k, v in out.items():
        print(f"  {k}: {v}")
    print(f"\nOn their computer:\n  python -m form.repl --owner {owner} --load\n")


if __name__ == "__main__":
    main()
