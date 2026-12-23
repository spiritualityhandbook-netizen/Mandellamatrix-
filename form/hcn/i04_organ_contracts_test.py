"""HCN organ contracts: traced, UNKNOWN where not true."""
from form.hcn.contracts import CONTRACTS, contract_for
from form.hcn.anatomy import audit_organs
from form.dell_matrix.matrix_body import ORGANS

def main():
    r = []
    def rec(n, ok):
        print(f"[{'PASS' if ok else 'FAIL'}] {n}"); r.append(bool(ok))
    rec("contracts_all_23", set(CONTRACTS) == set(ORGANS) and len(CONTRACTS) == 23)
    rec("contracts_five_factors", all(
        set(c) >= {"name","job","handoff","health_test","ledger","evidence"}
        for c in CONTRACTS.values()))
    rec("job_from_registry", all(CONTRACTS[n]["job"] == ORGANS[n]["role"] for n in ORGANS))
    # UNKNOWN is explicit, never blank/invented
    rec("unknown_explicit", all(
        (v is None or (isinstance(v,str) and v)) for c in CONTRACTS.values()
        for v in (c["handoff"], c["health_test"], c["ledger"])))
    rec("audit_unwired_neuroevo_stood_down",
        CONTRACTS["audit"]["handoff"] is None
        and CONTRACTS["audit"]["ledger"] is None
        and "zero production importers" in CONTRACTS["audit"]["evidence"]
        and "stood-down" in CONTRACTS["neuroevo"]["handoff"])
    rec("nursery_complete_true", all(CONTRACTS["nursery"][k]
        for k in ("handoff","health_test","ledger")))
    a = audit_organs()
    rec("audit_uses_contracts", a["complete_organs"] == sorted(
        n for n,c in CONTRACTS.items()
        if c["handoff"] and c["health_test"] and c["ledger"]))
    rec("audit_unknown_named", all(
        o["zero_factors"] for o in a["organs"] if o["name"] not in a["complete_organs"]))
    rec("contract_for_unknown_organ", contract_for("nope") is None)
    # T12 census-authority truth (CENSUS-02/06/12): family probes
    # resolve to real modules; stale UNKNOWNs filled from real
    # wiring; neuroevo standing agrees across both registries.
    import importlib.util
    from form.hcn.contracts import COMPONENT_FAMILIES
    from form.census_standdown import (PARTICIPATING_WEAK,
                                       is_stood_down)
    rec("psalm_probe_real_module",
        COMPONENT_FAMILIES["psalm"]["module"]
            == "form.dock.psalm_roster"
        and importlib.util.find_spec(
            COMPONENT_FAMILIES["psalm"]["module"]) is not None
        and COMPONENT_FAMILIES["psalm"]["health_test"]
            == "form.dock.psalm_roster_test"
        and COMPONENT_FAMILIES["psalm"]["handoff"] is None
        and "landed-unwired" in COMPONENT_FAMILIES["psalm"]["job"]
        and COMPONENT_FAMILIES["psalm"]["standing"] == "landed-unwired"
        and COMPONENT_FAMILIES["workspace"]["standing"] == "absent-orphan")
    rec("adapter_ledger_real",
        bool(COMPONENT_FAMILIES["adapter"]["ledger"])
        and "adapter_receipts" in COMPONENT_FAMILIES["adapter"]["ledger"])
    rec("workspace_orphan_honest",
        importlib.util.find_spec(
            COMPONENT_FAMILIES["workspace"]["module"]) is None
        and "absent" in COMPONENT_FAMILIES["workspace"]["job"])
    rec("neuroevo_one_standing",
        is_stood_down("form.dell_matrix.neuroevo")
        and "form.dell_matrix.neuroevo" not in PARTICIPATING_WEAK
        and "stood-down" in CONTRACTS["neuroevo"]["handoff"])
    # Q10-04 health-pointer law: every non-None health_test must be a
    # registered regress suite that actually runs — never a fail-first
    # *_test_spec (excluded, never counted) or an unregistered module.
    # A never-run suite must not certify an organ/family/Dell.
    import os
    from form import regress
    from form.hcn.contracts import DELL_HEALTH_TESTS
    intended = {e.split(":")[0] for e in regress.intended_entries(
        os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))}
    pointers = {c["health_test"] for c in CONTRACTS.values()
                if c["health_test"]}
    pointers |= {f["health_test"] for f in COMPONENT_FAMILIES.values()
                 if f["health_test"]}
    pointers |= set(DELL_HEALTH_TESTS.values())
    bad = sorted(x for x in pointers
                 if x not in intended or x.endswith("_test_spec"))
    rec("health_pointers_registered_suites", not bad)
    if bad:
        print(f"  unregistered/spec health pointers: {bad}")
    print(f"=== {sum(r)}/{len(r)} ===")
    return 0 if all(r) else 1

def smoke():
    return main() == 0

if __name__ == "__main__":
    raise SystemExit(main())
