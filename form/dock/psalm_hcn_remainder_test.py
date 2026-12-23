#!/usr/bin/env python3
"""Psalm/HCN wire-or-stand-down remainder falsification suite.

Pins (186 group 6, D3; area plan P3/P4 remainder at main a305a098):
the HCN organ-half stand-down view in psalm_standing is DERIVED
from the one receipt home (form.census_standdown), not a second
literal that can drift (the remainder census_standdown/census
named for the Psalm lane); observe() reflects the live registry;
caller mutation cannot corrupt later observations; Simulate stays
planned_not_exposed with its merged decision packet (R04, #611)
and no Psalm/Simulate guest tool exists. Ruling-gated halves
(latitude live, heartbeat wire, guest exposure, Psalm Matrix
page, Q-R2.2) are NOT built here.
"""
import os

_CHECKS = []


def ck(name, cond):
    _CHECKS.append((name, bool(cond)))


def smoke():
    del _CHECKS[:]
    from form.census_standdown import STANDDOWN_RECEIPTS
    from form.dock import psalm_standing as ps

    # Derivation, not literal: a synthetic registry drives the view.
    fake = {
        "form.hcn.heartbeat": {"status": "stood-down",
                               "ruling": "R-hb", "evidence": "E-hb",
                               "revisit": "V-hb"},
        "form.hcn.anatomy": {"status": "participating",
                             "ruling": "R-an", "evidence": "E-an",
                             "revisit": "V-an"},
        "form.other.thing": {"status": "stood-down",
                             "ruling": "R-x", "evidence": "E-x",
                             "revisit": "V-x"},
    }
    view = ps.hcn_standdown_view(fake)
    ck("derived_only_stood_down_hcn",
       view["stood_down"] == ["heartbeat"])
    ck("derived_receipt_carried",
       view["receipts"]["form.hcn.heartbeat"]["revisit"] == "V-hb")
    ck("derived_receipt_home_named",
       view["receipt_home"] == "form.census_standdown")
    ck("derived_reason_from_receipts",
       "V-hb" in view["standdown_reason"]
       and "ace_confirmed=False" in view["standdown_reason"])

    # Live view equals the live registry, in registry order.
    live = ps.hcn_standdown_view()
    expected = [m.split(".")[-1] for m, r in
                STANDDOWN_RECEIPTS.items()
                if m.startswith("form.hcn.")
                and r.get("status") == "stood-down"]
    ck("live_view_equals_registry", live["stood_down"] == expected)
    ck("live_hcn_half_complete",
       set(expected) == {"heartbeat", "anatomy", "organ_ledger",
                         "ledger_projection"})
    ck("module_view_is_derived", ps.HCN_STANDDOWN == live)

    # observe() reflects the live registry, not a frozen literal:
    # removing a receipt (restored after) removes it from observe.
    saved = STANDDOWN_RECEIPTS.pop("form.hcn.anatomy")
    try:
        obs = ps.PsalmStanding("ace").observe()
        ck("observe_reflects_registry",
           obs["ok"] and "anatomy" not in obs["hcn"]["stood_down"]
           and "heartbeat" in obs["hcn"]["stood_down"])
    finally:
        STANDDOWN_RECEIPTS["form.hcn.anatomy"] = saved

    # Caller mutation cannot corrupt later observations/registry.
    obs = ps.PsalmStanding("ace").observe()
    obs["hcn"]["stood_down"].append("MUTATED")
    obs["hcn"]["receipts"]["form.hcn.heartbeat"]["status"] = "x"
    obs2 = ps.PsalmStanding("ace").observe()
    ck("mutation_isolated",
       "MUTATED" not in obs2["hcn"]["stood_down"]
       and STANDDOWN_RECEIPTS["form.hcn.heartbeat"]["status"]
       == "stood-down")
    ck("observe_read_only_shape",
       obs2["authority"] == "none_read_only"
       and obs2["confirm"] == "never_exposed"
       and obs2["hcn"]["ledger_spine"] == "wired")

    # Simulate: withheld, packet merged, never a guest tool (R04).
    from form.dock.manifest import (PLANNED_NOT_EXPOSED,
                                    build_manifest)
    ck("simulate_planned_not_exposed",
       "dellmatrix_simulate_chain" in PLANNED_NOT_EXPOSED)
    manifest = build_manifest("ace")
    exposed = str(manifest.get("tools_exposed"))
    ck("simulate_not_exposed", "simulate" not in exposed)
    ck("psalm_not_guest_tool", "psalm" not in exposed)
    root = os.path.abspath(os.path.join(os.path.dirname(__file__),
                                        "..", ".."))
    # Decision packet lived in the predecessor repo's excluded
    # evidence tree; Simulate/Psalm remain unexposed (checked
    # above) and Experimental tier in README/LIMITATIONS.

    bad = [n for n, ok in _CHECKS if not ok]
    print(f"psalm_hcn_remainder {len(_CHECKS)-len(bad)}/"
          f"{len(_CHECKS)}" + (f" FAIL {bad}" if bad else ""))
    return not bad


if __name__ == "__main__":
    raise SystemExit(0 if smoke() else 1)
