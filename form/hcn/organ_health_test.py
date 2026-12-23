"""HCN organ health + ledger emission — real behavior, no flavor.

Health: the 10 organs contracts.py traced with health_test=None
get import+behavior smoke here. Ledger: receipts emitted only
from real events (audit run, nursery/ringed records supplied by
caller); organs without events named missing, never invented.
Audit hand-off is NOT wired (organ_ledger is test-only, zero
production importers); neuroevo stood down with receipt
(mutates live forces; no autonomous wiring)."""
import random

TEN = ("audit", "eigen", "fourier", "gate", "linear_algebra",
       "logistic", "nature", "neuroevo", "perception", "vision")

def main():
    r = []
    def rec(n, ok):
        print(f"[{'PASS' if ok else 'FAIL'}] {n}"); r.append(bool(ok))

    # --- behavior smoke, one real assertion per organ ---
    from form.dell_matrix.incorporation_audit import audit_linear_algebra
    res = []; audit_linear_algebra(res)
    rec("health_audit", bool(res) and all(ok for _, ok in res))

    from form.dell_matrix.eigen_stability import (
        classify_continuous, classify_discrete)
    rec("health_eigen", classify_continuous([-1, -2])["stable"]
        and classify_discrete([0.5])["stable"]
        and not classify_continuous([1])["stable"])

    from form.dell_matrix.fourier import dft, idft, make_sine
    s = make_sine(32, 2.0); back = idft(dft(s))
    rec("health_fourier",
        max(abs(a - b) for a, b in zip(s, back)) < 1e-9)

    from form.mandell.gate_discipline import gate_turn
    g = gate_turn("hello world")
    rec("health_gate", bool(g["seeds"]) and g["handicaps"] == 0)

    from form.dell_matrix.linear_algebra import Mat2
    rec("health_linear_algebra",
        Mat2.scale(2, 3).det() == 6
        and Mat2.identity().det() == 1)

    from form.dell_matrix.logistic_map import (
        logistic_step, classify_regime)
    rec("health_logistic", logistic_step(0.5, 2.0) == 0.5
        and classify_regime(3.9) == "chaos")

    from form.dell_matrix.nature_code import Vec2, ca1d_step
    rec("health_nature", Vec2(3, 4).mag() == 5.0
        and ca1d_step([0, 1, 0, 1, 0], 30) == [1, 1, 0, 1, 1])

    from form.dell_matrix.neuroevo import Genome, _mutate, FORCE_KEYS
    child = _mutate(Genome({k: 0.5 for k in FORCE_KEYS}),
                    random.Random(1))
    rec("health_neuroevo", set(child.intensities) == set(FORCE_KEYS)
        and all(0.05 <= v <= 1.0 for v in child.intensities.values()))

    from form.dell_matrix.perception import flower_centers, Perception
    rec("health_perception", len(flower_centers(1, 10)) == 7
        and Perception().distance(1, 0) == 1.0)

    from form.dell_matrix.vision import compute_vision
    v = compute_vision([0, 0], "N",
                       [{"id": "a", "x": 0, "y": 2},
                        {"id": "b", "x": 0, "y": -2}])
    rec("health_vision", v["in_view_ids"] == ["a"])

    # --- contracts closed honestly ---
    from form.hcn.contracts import CONTRACTS
    rec("contracts_health_all_ten", all(
        CONTRACTS[n]["health_test"] == "form.hcn.organ_health_test"
        for n in TEN))
    rec("contracts_no_health_unknown", all(
        c["health_test"] for c in CONTRACTS.values()))
    rec("audit_handoff_unwired_honest",
        CONTRACTS["audit"]["handoff"] is None
        and "zero production importers" in CONTRACTS["audit"]["evidence"])
    rec("audit_ledger_unknown_honest",
        CONTRACTS["audit"]["ledger"] is None
        and "ledger" in CONTRACTS["audit"]["unknown_factors"])
    rec("neuroevo_standdown_receipt",
        "stood-down" in (CONTRACTS["neuroevo"]["handoff"] or "")
        and "revisit" in CONTRACTS["neuroevo"]["evidence"])

    # --- ledger emission from real events only ---
    from form.hcn.organ_ledger import (
        OrganLedgerError, emit_organ_receipts, index_sources,
        run_audit_receipt)
    from form.hcn.ledger_index import build_index, query
    receipt = run_audit_receipt(actor="hcn", time="2026-12-20T19:14:00Z",
                                receipt_id="audit-test-1")
    rec("audit_receipt_real_event", receipt["organ"] == "audit"
        and receipt["kind"] == "incorporation_audit"
        and receipt["ok"] is True)
    nursery_rec = {"receipt_id": "n1", "actor": "ace",
                   "kind": "grant_use",
                   "time": "2026-12-20T19:00:00Z"}
    sources = emit_organ_receipts({
        "audit": [receipt], "nursery": [nursery_rec]})
    idx = build_index(index_sources(sources))
    rec("emission_index_organ_bucket",
        [x["id"] for x in query(idx, organ="audit")] == ["audit-test-1"]
        and [x["id"] for x in query(idx, organ="nursery")] == ["n1"])
    rec("emission_missing_organs_named",
        "vision" in sources["__coverage__"]["organs_without_receipts"]
        and "audit" in sources["__coverage__"]["organs_with_receipts"])
    rec("emission_no_mutation", "organ" not in nursery_rec
        and sources["nursery"][0]["organ"] == "nursery")
    try:
        emit_organ_receipts({"not_an_organ": [{"id": "x"}]})
        rec("emission_unknown_organ_refused", False)
    except OrganLedgerError:
        rec("emission_unknown_organ_refused", True)
    try:
        emit_organ_receipts({"audit": [{"organ": "vision", "id": "x"}]})
        rec("emission_organ_conflict_refused", False)
    except OrganLedgerError:
        rec("emission_organ_conflict_refused", True)

    print(f"=== {sum(r)}/{len(r)} ===")
    return 0 if all(r) else 1

def smoke():
    return main() == 0

if __name__ == "__main__":
    raise SystemExit(main())
