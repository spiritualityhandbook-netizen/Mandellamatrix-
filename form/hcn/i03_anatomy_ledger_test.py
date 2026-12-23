"""HCN Anatomy Audit (R3 I-02 owed) + I-03 ledger projection."""
import copy
from form.hcn.anatomy import audit_organs, AnatomyError
from form.hcn.ledger_projection import (
    project_receipts, verify_projection, rebuild_projection, ProjectionError)

def main():
    r = []
    def rec(n, ok):
        print(f"[{'PASS' if ok else 'FAIL'}] {n}"); r.append(bool(ok))

    # --- Anatomy Audit over live matrix_body registry ---
    a = audit_organs()
    rec("anatomy_authority_none", a["authority"] == "none_audit_only" and a["mutations"] == 0)
    rec("anatomy_counts_registry", a["organ_count"] >= 20 and len(a["organs"]) == a["organ_count"])
    rec("anatomy_twelve_unknown", a["r3_twelve_member_for_member"] == "UNKNOWN"
        and "twelve" in a["r3_note"])
    # every organ scored on NAME/JOB/HAND-OFF/HEALTH/LEDGER, zero factors named
    rec("anatomy_five_factors", all(
        set(o["factors"]) == {"name", "job", "handoff", "health_test", "ledger"}
        for o in a["organs"]))
    rec("anatomy_zero_factors_named", all(
        o["zero_factors"] == [k for k, v in o["factors"].items() if not v]
        for o in a["organs"]) and any(o["zero_factors"] for o in a["organs"]))
    rec("anatomy_no_organ_complete_claimed", a["complete_organs"] == [
        o["name"] for o in a["organs"] if not o["zero_factors"]])
    rec("anatomy_modules_probed", all(o["module_present"] in (True, False)
        for o in a["organs"]) and a["missing_modules"] == [
        o["name"] for o in a["organs"] if not o["module_present"]])
    rec("anatomy_self_ref_named", set(a["self_referential"]) >=
        {"ear", "eye_cam", "screen", "content"})
    rec("anatomy_atlas_not_authority", a["catalog_authority"] == "matrix_body.ORGANS"
        and a["organ_atlas_authority"] is False)
    # synthetic complete organ passes all factors; malformed refuses whole
    full = {"x": {"role": "r", "module": "form.hcn.anatomy", "dell": 1,
                  "handoff": "y", "health_test": "t", "ledger": "trace"}}
    rec("anatomy_complete_possible", audit_organs(full)["complete_organs"] == ["x"])
    try:
        audit_organs({"x": "nope"}); rec("anatomy_malformed_refused", False)
    except AnatomyError:
        rec("anatomy_malformed_refused", True)
    reg = {"x": {"role": "r", "module": "form.hcn.anatomy", "dell": 1}}
    snap = copy.deepcopy(reg); audit_organs(reg)
    rec("anatomy_no_mutation", reg == snap)

    # --- I-03 ledger projection: derived, holds no truth ---
    src = {"trace": [{"id": "t1", "v": 1}, {"id": "t2", "v": 2}],
           "dock": [{"id": "d1", "v": 3}]}
    p = project_receipts(src)
    rec("proj_counts", p["counts"] == {"dock": 1, "trace": 2} and p["total"] == 3)
    rec("proj_authority_none", p["authority"] == "none_derived_projection"
        and p["holds_truth"] is False and p["mutations"] == 0)
    rec("proj_deterministic", project_receipts(copy.deepcopy(src)) == p)
    rec("proj_verify_clean", verify_projection(p, src)["verdict"] == "CONSERVED")
    # tamper ledger -> detected, named
    bad = copy.deepcopy(src); bad["trace"][0]["v"] = 99
    v = verify_projection(p, bad)
    rec("proj_tamper_ledger_named", v["verdict"] == "DIVERGED"
        and any("t1" in d for d in v["divergences"]))
    # corrupt projection -> rebuildable from sources, divergence named
    cp = copy.deepcopy(p); cp["rows"][0]["hash"] = "0" * 64
    v2 = verify_projection(cp, src)
    rec("proj_corrupt_named", v2["verdict"] == "DIVERGED" and bool(v2["divergences"]))
    rec("proj_rebuild_restores", rebuild_projection(src) == p)
    # omission + duplicate named, never silent
    dup = {"trace": [{"id": "t1", "v": 1}, {"id": "t1", "v": 1},
                     {"id": "t1", "v": 7}]}
    pd = project_receipts(dup)
    rec("proj_duplicates_named", len(pd["duplicates"]) == 1
        and len(pd["conflicts"]) == 1)
    v3 = verify_projection(p, {"trace": src["trace"]})
    rec("proj_omission_named", v3["verdict"] == "DIVERGED"
        and any("dock" in d for d in v3["divergences"]))
    try:
        project_receipts({"trace": ["nope"]}); rec("proj_malformed_refused", False)
    except ProjectionError:
        rec("proj_malformed_refused", True)
    snap = copy.deepcopy(src); project_receipts(src)
    rec("proj_no_mutation", src == snap)
    print(f"=== {sum(r)}/{len(r)} ===")
    return 0 if all(r) else 1

def smoke():
    return main() == 0

if __name__ == "__main__":
    raise SystemExit(main())
