#!/usr/bin/env python3
"""Omega = Dell 100 standing-truth fence (Ace ruling 2026-12-21).

101 Dells (00 Nova–100 Omega), typed 37/101, 101–999 reserved.
Standing docs must say so; stale pre-ruling claims must not return.
Historical ledgers are evidence and are NOT fenced here.
Also pins morpheme floor senses to their single source,
floor.FLOOR_MEANINGS.
"""
from __future__ import annotations

import os

CHECKS = []
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))


def check(name, cond, detail=""):
    CHECKS.append((name, bool(cond), str(detail or "")))
    if not cond:
        print(f"FAIL {name} :: {detail}")


def _read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


def smoke() -> bool:
    CHECKS.clear()

    readme = _read("README.md")
    check("readme.101", "exactly 101 numbered operators" in readme
          and "exactly 100 numbered" not in readme)
    check("readme.omega_row", "| 100 | Omega |" in readme)
    check("readme.typed_37", "Thirty-seven of the 101" in readme)
    check("readme.pairwise_9900_qualified",
          "9,900 ordered pairs on the then-100-Dell registry" in readme
          and "has not been re-run for the 101-Dell" in readme
          and "Omega's pairwise coverage is not claimed" in readme)
    check("readme.glossary_101",
          "one of the 101 Mandell operators (00 Nova" in readme
          and "one of the 100 Mandell operators" not in readme)

    unified = _read("form/mandell/UNIFIED_RUNTIME.md")
    check("unified.100_row", "| 100 TERMINAL (Omega) |" in unified)
    check("unified.amended", "amended 2026-12-21 for Omega = Dell 100"
          in unified)

    check("origin.101",
          "100 Omega (101 Dells" in _read("form/mandell/MANDELL_ORIGIN.md"))
    check("runtime.00_100",
          "`executor.py` 00-100" in _read("form/mandell/MANDELL_RUNTIME.md"))
    check("core_ii_md.omega",
          "Dell 100 Omega" in _read("form/mandell/CORE_II.md"))

    docs_core = _read("docs/CORE_II.md")
    check("docs_core.terminal_row",
          "| 100 | TERMINAL | Omega" in docs_core
          and "| 101–999 | ADDRESS |" in docs_core
          and "| 100–999 | ADDRESS |" not in docs_core)

    matrix = _read("docs/LANGUAGE_COMPLETION_MATRIX.md")
    check("matrix.correction",
          "CORRECTION (2026-12-21, Ace ruling): Omega = Dell 100"
          in matrix)

    check("evidence_map.101",
          "TERMINAL 100 Omega — 101 Dells"
          in _read("docs/README_EVIDENCE_MAP.md"))

    from form.mandell.floor import FLOOR_MEANINGS
    from form.mandell.morpheme import PREFIXES, sense_of
    for word, stone in (("alpha", "Alpha"), ("delta", "Delta"),
                        ("omega", "Omega"), ("omni", "Omni")):
        check(f"morpheme.{word}_single_source",
              PREFIXES[word] == FLOOR_MEANINGS[stone]
              and sense_of(word) == FLOOR_MEANINGS[stone],
              PREFIXES.get(word))

    passed = sum(1 for _, ok, _ in CHECKS if ok)
    print(f"omega_standing_docs_test: {passed}/{len(CHECKS)}")
    return passed == len(CHECKS)


if __name__ == "__main__":
    raise SystemExit(0 if smoke() else 1)
