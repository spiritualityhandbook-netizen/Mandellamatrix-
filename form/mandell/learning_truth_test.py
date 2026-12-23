#!/usr/bin/env python3
"""Learning-loop D12-05/08/09 (audit dept 12; D12-06 packet-only G16,
D12-10/F4/D12-11 remainder UNKNOWN owner Delta via #612).

Contracts:
  D12-05 preference_index credits ONLY validated APPLIED entries:
    applied_by present, applied_ts parseable, proposal_kind/dell in
    gate scope, >=MIN_EVIDENCE DISTINCT supporting outcomes that
    still exist and match dell/result (kid-bearing when claimed).
    Invalid APPLIED is quarantined non-crediting with a named
    receipt (applied_quarantine); a valid neighbor still credits.
  D12-09 Inspire PreferenceLedger: inf/nan/bool/non-numeric affinity
    refused with no mutation; to_dict 128-weight truncation is
    named/counted (no silent loss, strongest weights kept);
    from_dict refuses inf/nan/bool weights and bool/negative/
    non-integer confirms/rejects (typed ValueError, which the
    persist stage-validator turns into a load refusal).
  D12-08 learning_influence/learning_record persist in ux:
    False/False round-trips save/load; legacy absent = True named;
    malformed non-bool restore defaults True with a named note.

Label: INTEGRATION (isolated-owner Program, synthetic outcome
records labeled synthetic, save/load via temp path).
"""
from __future__ import annotations
import math, os, pathlib, sys, tempfile
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, REPO)
from form.open import Program  # noqa: E402
from form.mandell import duobeta_learn as dl  # noqa: E402
from form.dell_matrix.inspire_pack import InspireState, PreferenceLedger  # noqa: E402

CHECKS = []; _OWNERS = []; _c = [0]; _seq = [0]
def check(n, c):
    CHECKS.append((n, bool(c)))
    if not c: print(f"  FAIL: {n}")
def fresh():
    _c[0] += 1
    owner = f"d12-learning-isolated-{os.getpid()}-{_c[0]}"
    p = Program(owner=owner); _OWNERS.append(owner)
    if p.nursery.proposals or dl.learning_ledger(p) or getattr(p, "outcome_records", None):
        raise AssertionError(f"isolation violated for {owner}")
    return p
def teardown():
    for o in _OWNERS:
        for f in pathlib.Path(REPO, "form", "state").glob(f"*{o}*"):
            try: f.unlink()
            except OSError: pass
def add_outcome(p, dell, result, kids=()):
    _seq[0] += 1; oid = f"d12-outcome-{_seq[0]}"
    p.outcome_records[oid] = {
        "outcome_id": oid, "outcome_seq": _seq[0], "dell": dell,
        "result": result, "operation": "grow_contextual",
        "knowledge": [{"id": k} for k in kids],
        "quarantined_ids": [], "routable_ids": list(kids)}
    return oid
def forge_applied(p, supporting, kid="k1", dell=37, kind="preference", **over):
    meta = {"kind": "learn", "proposal_kind": kind, "dell": dell,
            "knowledge_id": kid, "status": "APPLIED",
            "evidence": {"supporting": list(supporting),
                         "outcome_ids": list(supporting)},
            "gate": {"accepted": True, "reason": "all_rules_pass"},
            "reason": "", "applied_by": "d12-test",
            "applied_ts": "2026-12-22T00:00:00Z"}
    meta.update(over)
    return dl._append_learn_entry(p, "LEARN APPLIED (d12 test)", meta)

def test_d12_05():
    # valid neighbor credits exactly its distinct support
    p = fresh()
    oids = [add_outcome(p, 37, "completed", ["k1"]) for _ in range(3)]
    forge_applied(p, oids)
    check("05.valid_credits", dl.preference_index(p).get((37, "k1"), {}).get("success") == 3)
    check("05.valid_not_quarantined", dl.applied_quarantine(p) == [])
    # forged: no actor
    p = fresh(); oids = [add_outcome(p, 37, "completed", ["k1"]) for _ in range(3)]
    forge_applied(p, oids, applied_by=None)
    check("05.no_actor_no_credit", dl.preference_index(p) == {})
    q = dl.applied_quarantine(p)
    check("05.no_actor_receipt", len(q) == 1 and "applied_by" in q[0]["reason"])
    # forged: unparseable applied_ts
    p = fresh(); oids = [add_outcome(p, 37, "completed", ["k1"]) for _ in range(3)]
    forge_applied(p, oids, applied_ts="t")
    check("05.bad_ts_no_credit", dl.preference_index(p) == {})
    # forged: nonexistent evidence
    p = fresh(); forge_applied(p, ["nope1", "nope2", "nope3"])
    check("05.ghost_evidence_no_credit", dl.preference_index(p) == {})
    check("05.ghost_receipt", len(dl.applied_quarantine(p)) == 1)
    # below MIN_EVIDENCE distinct (duplicates do not inflate)
    p = fresh(); oids = [add_outcome(p, 37, "completed", ["k1"]) for _ in range(2)]
    forge_applied(p, oids + oids)
    check("05.below_min_no_credit", dl.preference_index(p) == {})
    # mismatched evidence: wrong result / wrong dell / kid not bearing
    for name, mk in [
        ("wrong_result", lambda p: [add_outcome(p, 37, "failed", ["k1"]) for _ in range(3)]),
        ("wrong_dell", lambda p: [add_outcome(p, 38, "completed", ["k1"]) for _ in range(3)]),
        ("kid_absent", lambda p: [add_outcome(p, 37, "completed", ["other"]) for _ in range(3)]),
    ]:
        p = fresh(); forge_applied(p, mk(p))
        check(f"05.{name}_no_credit", dl.preference_index(p) == {})
    # forged kind/dell out of gate scope
    p = fresh(); oids = [add_outcome(p, 37, "completed", ["k1"]) for _ in range(3)]
    forge_applied(p, oids, kind="truth_promotion")
    check("05.bad_kind_no_credit", dl.preference_index(p) == {})
    # valid + forged side by side: only valid credits, forged receipted
    p = fresh(); oids = [add_outcome(p, 37, "completed", ["k1"]) for _ in range(3)]
    forge_applied(p, oids); forge_applied(p, ["g1", "g2", "g3"], kid="k2")
    idx = dl.preference_index(p)
    check("05.mixed_only_valid", idx.get((37, "k1"), {}).get("success") == 3 and (37, "k2") not in idx)
    check("05.mixed_quarantine_1", len(dl.applied_quarantine(p)) == 1)
    # real gate->apply path still credits (neighbor law unchanged)
    p = fresh(); oids = [add_outcome(p, 37, "completed", ["k1"]) for _ in range(3)]
    prop = dl.propose(p, "preference", 37, "k1", oids)
    g = dl.gate_proposal(p, prop["proposal_id"])
    a = dl.apply_proposal(p, prop["proposal_id"], actor="d12-test")
    check("05.real_path_credits", g["accepted"] and a["applied"]
          and dl.preference_index(p).get((37, "k1"), {}).get("success") == 3)

def test_d12_09():
    led = PreferenceLedger()
    for bad in [math.inf, -math.inf, math.nan, True, "x", None]:
        before = (dict(led.weights), led.confirms)
        r = led.observe_confirm("growth seed", bad)
        check(f"09.affinity_refused_{bad!r}", r is False and (dict(led.weights), led.confirms) == before)
    check("09.valid_confirm", led.observe_confirm("growth seed", 0.9) is True and led.confirms == 1)
    check("09.valid_reject", led.observe_reject("noise") is True and led.rejects == 1)
    # truncation named/counted, strongest kept
    st = InspireState()
    for i in range(200):
        st.prefs.weights[f"tok{i}"] = float(i)  # tok199 strongest
    d = st.to_dict(); prefs = d["prefs"]
    check("09.truncation_counted", prefs.get("weights_total") == 200
          and prefs.get("weights_truncated") == 72
          and len(prefs["weights"]) == 128)
    check("09.truncation_named", len(prefs.get("weights_truncated_tokens") or []) == 72
          and "tok0" in prefs["weights_truncated_tokens"])
    check("09.strongest_kept", "tok199" in prefs["weights"] and "tok0" not in prefs["weights"])
    st2 = InspireState(); d2 = st2.to_dict()
    check("09.no_truncation_named_zero", d2["prefs"].get("weights_truncated") == 0)
    # from_dict refusals
    for name, prefs_in in [
        ("inf_weight", {"weights": {"a": math.inf}, "confirms": 0, "rejects": 0}),
        ("nan_weight", {"weights": {"a": math.nan}, "confirms": 0, "rejects": 0}),
        ("bool_weight", {"weights": {"a": True}, "confirms": 0, "rejects": 0}),
        ("neg_confirms", {"weights": {}, "confirms": -1, "rejects": 0}),
        ("bool_confirms", {"weights": {}, "confirms": True, "rejects": 0}),
        ("str_rejects", {"weights": {}, "confirms": 0, "rejects": "3"}),
        ("float_confirms", {"weights": {}, "confirms": 1.5, "rejects": 0}),
    ]:
        try:
            InspireState.from_dict({"prefs": prefs_in}); ok = False
        except ValueError:
            ok = True
        check(f"09.from_dict_refuses_{name}", ok)
    ok_st = InspireState.from_dict({"prefs": {"weights": {"a": 0.5}, "confirms": 2, "rejects": 1}})
    check("09.from_dict_valid", ok_st.prefs.weights == {"a": 0.5}
          and ok_st.prefs.confirms == 2 and ok_st.prefs.rejects == 1)

def test_d12_08():
    # False/False round-trips save/load
    p = fresh(); p.learning_influence = False; p.learning_record = False
    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "d12.dell"); p.save(path)
        p2 = Program.load(path=path)
    check("08.false_false_roundtrip", p2.learning_influence is False and p2.learning_record is False)
    # True/True round-trips (not stuck off)
    p = fresh()
    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "d12b.dell"); p.save(path)
        p2 = Program.load(path=path)
    check("08.true_true_roundtrip", p2.learning_influence is True and p2.learning_record is True)
    # legacy absent flags = default True, named in restore notes
    from form.persist import serialize
    from form import persist_rest
    p = fresh(); data = serialize(p)
    data["ux"].pop("learning_influence", None); data["ux"].pop("learning_record", None)
    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "legacy.json")
        import json; pathlib.Path(path).write_text(json.dumps(data))
        p2 = persist_rest.load(owner=p.owner, path=path)
    check("08.legacy_default_true", p2.learning_influence is True and p2.learning_record is True)
    notes = getattr(p2, "learning_flag_restore_notes", [])
    check("08.legacy_named", any("learning_influence" in n for n in notes)
          and any("learning_record" in n for n in notes))
    # malformed non-bool defaults True with named note, never truthy-coerced off/on
    data = serialize(p); data["ux"]["learning_influence"] = "false"; data["ux"]["learning_record"] = 0
    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "malformed.json")
        import json; pathlib.Path(path).write_text(json.dumps(data))
        p2 = persist_rest.load(owner=p.owner, path=path)
    check("08.malformed_defaults_true", p2.learning_influence is True and p2.learning_record is True)
    notes = getattr(p2, "learning_flag_restore_notes", [])
    check("08.malformed_named", len([n for n in notes if "malformed" in n]) == 2)

def main():
    try:
        test_d12_05(); test_d12_09(); test_d12_08()
    finally:
        teardown()
    passed = sum(1 for _, ok in CHECKS if ok)
    print(f"learning_truth: {passed}/{len(CHECKS)}")
    return 0 if passed == len(CHECKS) else 1
def smoke():
    CHECKS.clear()
    try: return main() == 0
    except Exception:
        import traceback; traceback.print_exc(); return False
if __name__ == "__main__":
    raise SystemExit(main())
