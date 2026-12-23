#!/usr/bin/env python3
"""Wave4-repl-ux transcript tests: first-five-minutes UX.

Covers, through real REPL transcripts (subprocess, scripted stdin):
  - dirty quit autosaves and says so (never silently discards)
  - EOF with unsaved work autosaves
  - clean quit does not autosave; quit discard is explicit
  - plain-language receipt headline before the technical receipt
  - unified help: help / help more / help you / help words /
    help whoami / glossary agree; whoami/seat/signup syntax present
  - docs/GLOSSARY.md mirrors the in-REPL glossary terms
  - whoami/seat resolve a registered principal whose display
    name != handle (launch passes the display name as p.owner;
    regression for the Final-verification RED)

Standalone: python3 -m form.repl_ux_wave4_test
Uses unique owners and a temp principals dir; cleans its state files.
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

RESULTS = []


def rec(name, cond, detail=""):
    RESULTS.append((name, bool(cond), detail))
    if not cond:
        print(f"FAIL: {name} {detail[:300]}")


def run_repl(owner, lines, state_dir, load=False):
    env = dict(os.environ, MANDELLAMATRIX_STATE_DIR=state_dir)
    argv = [sys.executable, "-m", "form.repl", "--owner", owner]
    if load:
        argv.append("--load")
    proc = subprocess.run(
        argv, input="\n".join(lines) + "\n", capture_output=True,
        text=True, cwd=ROOT, env=env, timeout=120)
    return proc.returncode, proc.stdout + proc.stderr


def run_launch(args, lines, state_dir):
    env = dict(os.environ, MANDELLAMATRIX_STATE_DIR=state_dir)
    proc = subprocess.run(
        [sys.executable, os.path.join(ROOT, "launch.py")] + args,
        input="\n".join(lines) + "\n" if lines else "",
        capture_output=True, text=True, cwd=ROOT, env=env,
        timeout=120)
    return proc.returncode, proc.stdout + proc.stderr


def cleanup(owner):
    state = os.path.join(ROOT, "form", "state")
    if os.path.isdir(state):
        for name in os.listdir(state):
            if owner in name:
                try:
                    os.remove(os.path.join(state, name))
                except OSError:
                    pass


def main() -> int:
    from form import repl as repl_mod

    # --- unified help, one source ---
    for cat in repl_mod.HELP_CATEGORIES:
        rec(f"help short lists {cat}",
            f"help {cat}" in repl_mod.HELP_SHORT)
        rec(f"help more includes {cat}",
            repl_mod.HELP_CATEGORIES[cat].splitlines()[0]
            in repl_mod.HELP_MORE)
    for cmd in ("whoami", "signup <handle> <Display Name>",
                "seat list", "seat add <name> <provider/model>",
                "seat remove <name>"):
        rec(f"help you shows {cmd}", cmd in repl_mod.HELP_CATEGORIES["you"])
        rec(f"help more shows {cmd}", cmd in repl_mod.HELP_MORE)
    rec("help save explains autosave",
        "autosave" in repl_mod.HELP_CATEGORIES["save"]
        and "quit discard" in repl_mod.HELP_CATEGORIES["save"])
    rec("aliases whoami/seat/signup/glossary",
        repl_mod.HELP_ALIASES["whoami"] == "you"
        and repl_mod.HELP_ALIASES["seat"] == "you"
        and repl_mod.HELP_ALIASES["signup"] == "you"
        and repl_mod.HELP_ALIASES["glossary"] == "words")

    # glossary file mirrors in-REPL terms
    with open(os.path.join(ROOT, "docs", "GLOSSARY.md"),
              encoding="utf-8") as fh:
        glossary_file = fh.read()
    for term, meaning in repl_mod.GLOSSARY.items():
        rec(f"glossary mirrors {term}",
            term in glossary_file and meaning in glossary_file)
        rec(f"help words shows {term}",
            f"{term} — {meaning}" in repl_mod.HELP_CATEGORIES["words"])

    owners = []
    with tempfile.TemporaryDirectory() as state_dir:
        # --- help transcript ---
        owner = "wave4help"; owners.append(owner)
        rc, out = run_repl(owner, [
            "help", "help you", "help whoami", "help words",
            "glossary", "signup", "whoami", "quit"], state_dir)
        rec("help transcript rc", rc == 0, out[-300:])
        rec("help transcript you", "seat add <name>" in out)
        rec("help transcript words", "autosave — saving for you" in out)
        rec("bare signup shows usage",
            "Usage: signup <handle> <Display Name>" in out)
        rec("clean quit no autosave", "Autosaved" not in out)
        rec("clean quit goodbye", "Goodbye." in out)

        # --- dirty quit autosaves, work survives reload ---
        owner = "wave4dirty"; owners.append(owner)
        rc, out = run_repl(owner, [
            "create an idea called wave4kept", "quit"], state_dir)
        rec("dirty quit rc", rc == 0, out[-300:])
        rec("dirty quit autosaves aloud",
            "Autosaved your work" in out and "nothing was lost" in out)
        rc, out = run_repl(owner, ["status", "quit"], state_dir,
                           load=True)
        rec("autosaved work reloads", "wave4kept" in out, out[-300:])

        # --- EOF with unsaved work autosaves ---
        owner = "wave4eof"; owners.append(owner)
        rc, out = run_repl(owner, [
            "create an idea called wave4eofkept"], state_dir)
        rec("eof autosaves aloud",
            rc == 0 and "Autosaved your work" in out
            and "input closed" in out, out[-300:])

        # --- explicit discard does not save ---
        owner = "wave4discard"; owners.append(owner)
        rc, out = run_repl(owner, [
            "create an idea called wave4gone", "quit discard"],
            state_dir)
        rec("quit discard explicit",
            "WITHOUT saving, as you typed" in out
            and "Autosaved" not in out, out[-300:])
        rc, out = run_repl(owner, ["status", "quit"], state_dir,
                           load=True)
        rec("discarded work absent after reload",
            "wave4gone" not in out, out[-300:])

        # --- save then quit: no redundant autosave ---
        owner = "wave4saved"; owners.append(owner)
        rc, out = run_repl(owner, [
            "create an idea called wave4savedidea", "save", "quit"],
            state_dir)
        rec("saved quit no autosave",
            rc == 0 and "Autosaved" not in out, out[-300:])

        # --- plain receipt headline before technical details ---
        owner = "wave4receipt"; owners.append(owner)
        rc, out = run_repl(owner, ["grow ideas 1", "quit discard"],
                           state_dir)
        plain = out.find("Done — Grew new proposals")
        details = out.find("Details (technical receipt")
        tech = out.find("INPUT: grow ideas 1")
        rec("plain headline first",
            0 <= plain < details < tech, out[-500:])
        rec("receipt points at glossary", "help words" in out)
        rec("technical receipt kept", "RESULT: ok=True" in out)

    # --- whoami/seat: display name != handle (Final RED) ---
    # Signup owner fvowner / "FV Owner", launch by handle (owner
    # namespace becomes the display name), then REPL whoami and
    # seat list/add must recognize the registered principal.
    with tempfile.TemporaryDirectory() as state_dir:
        rc, out = run_launch(
            ["signup", "fvowner", "FV", "Owner", "--owner"], [],
            state_dir)
        rec("display!=handle signup rc", rc == 0, out[-300:])
        rec("display!=handle signup owner",
            "Signed up: FV Owner (fvowner)" in out, out[-300:])
        rc, out = run_launch(["fvowner"], [
            "whoami", "seat list",
            "seat add Muse anthropic/muse checker",
            "seat list", "whoami", "quit"], state_dir)
        rec("display!=handle launch rc", rc == 0, out[-300:])
        rec("display!=handle welcomed",
            "Welcome back, FV Owner (fvowner)" in out, out[-500:])
        rec("whoami resolves display name",
            "FV Owner (fvowner) [owner] — 0 AI seat(s)" in out
            and "not a registered principal" not in out, out[-500:])
        rec("seat list resolves display name",
            "No AI seats yet" in out
            and "Sign up first" not in out, out[-500:])
        rec("seat add resolves display name",
            "Seat added: Muse (anthropic/muse, checker)" in out
            and "seat Muse: anthropic/muse (checker)" in out,
            out[-500:])
        rec("whoami counts added seat",
            "FV Owner (fvowner) [owner] — 1 AI seat(s)" in out,
            out[-500:])
        # CLI front door resolves the display name too.
        rc, out = run_launch(["whoami", "FV Owner"], [], state_dir)
        rec("cli whoami by display name",
            rc == 0 and "FV Owner (fvowner) [owner]" in out,
            out[-300:])
        rc, out = run_launch(["seat", "list", "FV Owner"], [],
                             state_dir)
        rec("cli seat list by display name",
            rc == 0 and "seat Muse: anthropic/muse" in out,
            out[-300:])

    # --- tty prompt: cancel stays, no discards, yes saves ---
    import builtins
    answers = iter(["c", "n", "y"])
    saved = []
    old_input, old_stdin = builtins.input, sys.stdin
    old_autosave = repl_mod._autosave
    builtins.input = lambda prompt="": next(answers)
    sys.stdin = type("FakeTTY", (), {"isatty": lambda self: True})()
    def _fake_autosave(p, reason):
        saved.append(reason)
        return True
    repl_mod._autosave = _fake_autosave
    try:
        rec("prompt cancel stays",
            repl_mod._quit_guard(object(), True) is False)
        rec("prompt no discards by choice",
            repl_mod._quit_guard(object(), True) is True
            and not saved)
        rec("prompt yes saves then exits",
            repl_mod._quit_guard(object(), True) is True
            and len(saved) == 1)
        rec("clean quit never prompts",
            repl_mod._quit_guard(object(), False) is True)
    finally:
        builtins.input, sys.stdin = old_input, old_stdin
        repl_mod._autosave = old_autosave

    for owner in owners:
        cleanup(owner)

    total = len(RESULTS)
    failed = [r for r in RESULTS if not r[1]]
    print(f"\nREPL-UX-WAVE4: {total - len(failed)}/{total} "
          f"{'GREEN' if not failed else 'RED'}")
    return 1 if failed else 0



def smoke() -> bool:
    """Regress entry (form.regress): True iff every check passes."""
    RESULTS.clear()
    return main() == 0


if __name__ == "__main__":
    raise SystemExit(main())
