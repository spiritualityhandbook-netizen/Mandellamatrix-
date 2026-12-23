#!/usr/bin/env python3
"""Census unify (186 group 8; area plan C1-C6 bounded slice).

One census authority view (form.census) over the six-plus named
authorities; standings only where receipted/catalogued, UNKNOWN
named otherwise; disagreement detector fails on drift between
registry / ORGANS / contracts / catalog / psalm HCN receipt home.
"""
from __future__ import annotations

_RESULTS = []


def check(name, ok, detail=""):
    _RESULTS.append((name, bool(ok)))
    print(f"{'PASS' if ok else 'FAIL'} {name} {detail}".rstrip())


def smoke() -> bool:
    _RESULTS.clear()
    from form import census
    from form.census_standdown import is_stood_down
    from form.dell_matrix.matrix_body import ORGANS
    from form.hcn.contracts import DELL_HEALTH_TESTS
    from form.mandell.registry import DELLS

    report = census.census_report()
    check("authorities_named", len(report["authorities"]) >= 6,
          str(len(report["authorities"])))
    check("no_disagreements", report["disagreements"] == [],
          str(report["disagreements"])[:300])
    # HCN organ half absorbed into the one receipt home (C2)
    for mod in ("form.hcn.heartbeat", "form.hcn.anatomy",
                "form.hcn.organ_ledger", "form.hcn.ledger_projection"):
        check(f"hcn_receipt_{mod.rsplit('.', 1)[-1]}", is_stood_down(mod))
    # ORGANS standing derived from registry, never hand-presented (C3)
    check("neuroevo_standing_derived",
          ORGANS["neuroevo"].get("standing") == "stood-down")
    check("audit_standing_derived",
          ORGANS["audit"].get("standing") == "participating-weak")
    check("every_organ_has_standing",
          all("standing" in m for m in ORGANS.values()))
    # Catalog scope honesty (C4): 101 Dells + 23 organs + 6 families
    check("catalog_total_130", report["catalog"]["parts_total"] == 130,
          str(report["catalog"]))
    check("catalog_orphan_workspace",
          report["catalog"]["orphans"] == ["workspace:workspace"])
    check("dell_health_covers_registry",
          set(DELL_HEALTH_TESTS) == set(DELLS),
          f"{len(DELL_HEALTH_TESTS)} vs {len(DELLS)}")
    # Module accounting: every production module exactly one standing,
    # unreceipted/uncatalogued = UNKNOWN named, never invented (C1)
    mods = report["modules"]
    check("modules_accounted",
          mods["total"] == sum(mods["by_standing"].values())
          and mods["total"] > 200, str(mods["by_standing"]))
    check("unknown_named_not_invented",
          mods["by_standing"].get("unknown-uncatalogued", 0) > 0
          and len(mods["unknown"]) ==
          mods["by_standing"]["unknown-uncatalogued"])
    check("standing_lookup_receipted",
          census.module_standing("form.dell_matrix.neuroevo")
          == "stood-down")
    check("standing_lookup_unknown",
          census.module_standing("form.no_such_module_xyz")
          == "unknown-uncatalogued")
    # Falsification: detector catches a flipped standing (C6)
    fake = dict(ORGANS["neuroevo"], standing="participating")
    drift = census.disagreements(organs=dict(ORGANS, neuroevo=fake))
    check("detector_catches_organ_drift", len(drift) >= 1, str(drift)[:200])
    ok = all(v for _, v in _RESULTS)
    print(f"{sum(v for _, v in _RESULTS)}/{len(_RESULTS)}")
    return ok


if __name__ == "__main__":
    raise SystemExit(0 if smoke() else 1)
