#!/usr/bin/env python3
"""Manifest parity (186 group 9; area plan M1).

The tools a dock serves, the manifest it publishes, and the A2A
card skills derived from that manifest must be the same set.
Regression for the live break at 0a8c6088: tools_list served
dellmatrix_ledger_query while build_manifest omitted it, so the
A2A card omitted it too.
"""
from __future__ import annotations

_RESULTS = []


def check(name, ok, detail=""):
    _RESULTS.append((name, bool(ok)))
    print(f"{'PASS' if ok else 'FAIL'} {name} {detail}".rstrip())


def smoke() -> bool:
    _RESULTS.clear()
    from form.dock.a2a import build_agent_card
    from form.dock.manifest import READ_TOOLS, build_manifest
    from form.dock.mcp_server import ReadOnlyDock

    dock = ReadOnlyDock("ace")
    served = {t["name"] for t in dock.tools_list()}
    manifest = build_manifest("ace")
    exposed = {t["name"] for t in manifest["tools_exposed"]}
    check("ledger_query_in_read_tools",
          "dellmatrix_ledger_query" in READ_TOOLS)
    check("served_equals_manifest_read", served == exposed,
          f"served-only={sorted(served - exposed)} "
          f"manifest-only={sorted(exposed - served)}")
    card = build_agent_card(manifest)
    skills = {s["name"] for s in card["skills"]}
    check("a2a_skills_equal_manifest", skills == exposed,
          f"card-only={sorted(skills - exposed)} "
          f"manifest-only={sorted(exposed - skills)}")
    # Planned/never never leak into exposed, Simulate stays withheld
    planned = set(manifest["planned_not_exposed"])
    check("simulate_still_withheld",
          "dellmatrix_simulate_chain" in planned
          and "dellmatrix_simulate_chain" not in exposed
          and "dellmatrix_simulate_chain" not in served)
    check("planned_disjoint_exposed", not (planned & exposed))
    check("never_disjoint_exposed",
          not (set(manifest["never_offered"]) & exposed))
    # Propose tier parity: manifest grows exactly by propose tools
    prop = build_manifest("ace", propose_exposed=True, guest="g",
                          session_id="s")
    prop_exposed = {t["name"] for t in prop["tools_exposed"]}
    check("propose_tier_superset", exposed < prop_exposed
          and "dellmatrix_propose" in prop_exposed
          and "dellmatrix_propose" not in prop["planned_not_exposed"])
    ok = all(v for _, v in _RESULTS)
    print(f"{sum(v for _, v in _RESULTS)}/{len(_RESULTS)}")
    return ok


if __name__ == "__main__":
    raise SystemExit(0 if smoke() else 1)
