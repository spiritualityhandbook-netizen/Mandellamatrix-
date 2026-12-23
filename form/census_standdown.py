"""Stand-down receipt registry — minimal restoration (Wave1-tests).

The original census/standdown governance tree was excluded from this
staging snapshot, but shipped production code imports this module
(form.dell_matrix.matrix_body, form.hcn.contracts,
form.dock.psalm_standing) and stood-down modules' headers name it as
their receipt home. Excluding it therefore broke product runtime
imports, not just tests. This restoration carries ONLY receipts that
are evidenced by headers/comments in the shipped tree itself; it is
not the original census instrument and claims no census authority.
Modules with no receipt here read as "no-receipt" downstream, never
as participating.
"""
from __future__ import annotations

_RULING4 = "Census, Director ruling4 2026-12-19"
_REVISIT = "fresh disposition naming a production caller"

def _receipt(ruling, evidence, revisit=_REVISIT):
    return {"status": "stood-down", "ruling": ruling,
            "evidence": evidence, "revisit": revisit}

STANDDOWN_RECEIPTS = {
    # Header: form/dell_matrix/neuroevo.py (HCN completion 2026-12-20,
    # receipt reconciled 2026-12-21, CENSUS-06).
    "form.dell_matrix.neuroevo": _receipt(
        "HCN completion 2026-12-20 (CENSUS-06)",
        "preserved inert, no production caller; neuroevo_run mutates "
        "live program forces, autonomous wiring refused",
        "fresh disposition naming a proposal-only surface"),
    # Headers citing Census Director ruling4 2026-12-19, preserved
    # inert, no production caller.
    "form.mandell.nature_english": _receipt(_RULING4, "module header"),
    "form.dell_matrix.allwhere": _receipt(_RULING4, "module header"),
    "form.dell_matrix.dynamic_view_switch": _receipt(_RULING4, "module header"),
    "form.dell_matrix.organ_atlas": _receipt(_RULING4, "module header"),
    "form.dell_matrix.procedural_assets": _receipt(_RULING4, "module header"),
    "form.dell_matrix.visual_terminal": _receipt(_RULING4, "module header"),
    # HCN organ half: landed, test-proven, no production caller
    # (form/dock/psalm_standing.py PSALM-09; band numbers derived
    # with ace_confirmed=False, not wired into any decision path).
    "form.hcn.heartbeat": _receipt(
        "PSALM-09 stand-down", "no production caller; band numbers "
        "ace_confirmed=False", "Ace Q-R2.2 confirmation + named caller"),
    "form.hcn.anatomy": _receipt(
        "PSALM-09 stand-down", "no production caller",
        "named production caller"),
    "form.hcn.organ_ledger": _receipt(
        "PSALM-09 stand-down", "zero production importers (module header)",
        "named production caller"),
    "form.hcn.ledger_projection": _receipt(
        "PSALM-09 stand-down", "no production caller",
        "named production caller"),
}

# Class-level receipts from the excluded census tree were not
# restored: no shipped header evidences their contents, so this
# stays honestly empty rather than reconstructed.
CLASS_RECEIPTS = {}

# Modules proven participating-but-weak in the excluded census are
# likewise not reconstructed; absence reads as "no-receipt".
PARTICIPATING_WEAK = frozenset()


def is_stood_down(module: str) -> bool:
    receipt = STANDDOWN_RECEIPTS.get(module)
    return bool(receipt) and receipt.get("status") == "stood-down"


def smoke() -> bool:
    ok = all(
        isinstance(m, str) and m.startswith("form.")
        and r.get("status") == "stood-down"
        and r.get("ruling") and r.get("evidence") and r.get("revisit")
        for m, r in STANDDOWN_RECEIPTS.items())
    print(f"census_standdown receipts: {len(STANDDOWN_RECEIPTS)} "
          f"class={len(CLASS_RECEIPTS)} weak={len(PARTICIPATING_WEAK)}")
    return ok
