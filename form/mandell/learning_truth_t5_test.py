#!/usr/bin/env python3
"""Tranche 5 — Learning truth (studio audit depts 12/13: D12-01..04, F1/F2/F3).

Contracts proven:
  A  Outcome knowledge snapshot = frozen SELECTION (DCC-XX U6/V12:
     blocked outcomes keep their selection as provenance), with
     routable/quarantined recorded separately; a quarantined selected
     unit in a FRESH snapshot is still never USED and never learnable
     (USED is derived routable-only, never from selection alone).
  B  Historical USED=false for a quarantined unit even in a legacy
     outcome whose knowledge list still contains it.
  C  Gate counts counter-evidence: 3 completed + 50 failed (same
     dell/knowledge) is REJECTED, receipt tallies the counter-evidence.
  D  Knowledge credit is per-outcome: kid in 1 of 3 supporting outcomes
     does not pass MIN_EVIDENCE for that kid; kid-bearing count is what
     the preference index credits.
  E  Quarantined knowledge is never learnable: outcomes where the kid
     was quarantined (legacy knowledge list) contribute no support.
  F  Public REPL path carries knowledge_id: learn propose ... knowledge
     <kid> from ... -> gate -> apply confirm -> LEARNED reachable
     (bounded_learned_score > 0, preference index keyed (37, kid)).
  G  apply_proposal is actor-bound and ACCEPTED expires: no actor ->
     typed refusal; stale ACCEPTED -> typed refusal + re-gate path;
     actor recorded in meta; vanished evidence -> refusal.
  H  Counter-evidence is not proposer-curated (checker HOLD repair):
     the gate scans the outcome ledger itself for dell-matched
     (kid-bearing when a kid is claimed, never quarantined)
     counter-evidence, so omitting failures from the evidence list
     cannot cherry-pick an ACCEPTED verdict; receipt tallies truth.
  I  Future-dated gate ts is expired (age bounded to [0, TTL]), and
     counter-evidence arriving after the gate refuses apply.
  J  Apply floors RE-DERIVED support at MIN_EVIDENCE (former-repo PR 569 HOLD,
     Maren Kistner): a legacy ACCEPTED proposal whose kid is bearing
     in only 1 of 3 supporting outcomes, or quarantined in all 3,
     refuses apply and returns to PROPOSED even with counter=0; the
     preference index credits the re-derived supporting set, never
     the stored list length.
  K  Supporting distinctness is by record outcome_id, not listed ID:
     one outcome aliased under 3 ledger keys is one observation at
     the gate, at apply, and in the preference index.

Labels: INTEGRATION (synthetic outcome records in isolated Program;
build_outcome + gate + REPL handler exercised directly). Synthetic
outcome insertion is labeled, not dressed as real-user-path.
"""
from __future__ import annotations

import contextlib
import io
import os
import sys
from types import SimpleNamespace

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, REPO)

from form.open import Program  # noqa: E402
from form.mandell import duobeta_learn as dl  # noqa: E402
from form.mandell.outcome_ledger import build_outcome  # noqa: E402
from form.mandell.knowledge_influence import explain_influence  # noqa: E402

CHECKS = []
STATE_DIR = os.path.join(REPO, "form", "state")
_counter = [0]
_PID = os.getpid()
_OWNERS = []


def check(name, cond):
    CHECKS.append((name, bool(cond)))
    if not cond:
        print(f"  FAIL: {name}")


def fresh() -> Program:
    _counter[0] += 1
    owner = f"t5-learning-isolated-{_PID}-{_counter[0]}"
    p = Program(owner=owner)
    if len(p.nursery.proposals) != 0 or dl.learning_ledger(p):
        raise AssertionError(f"isolation violated for {owner}")
    if getattr(p, "outcome_records", None):
        raise AssertionError(f"isolation violated (outcomes) for {owner}")
    _OWNERS.append(owner)
    return p


def teardown():
    import pathlib
    for owner in _OWNERS:
        for f in pathlib.Path(STATE_DIR).glob(f"*{owner}*"):
            try:
                if f.is_file():
                    f.unlink()
            except OSError:
                pass


_seq = [0]


def add_outcome(p, dell, result, kids=(), quarantined=(), routable=None):
    """Insert a synthetic Outcome V1-shaped record (labeled synthetic)."""
    _seq[0] += 1
    oid = f"t5-outcome-{_seq[0]}"
    rec = {
        "outcome_id": oid, "outcome_seq": _seq[0], "dell": dell,
        "result": result, "operation": "grow_contextual",
        "knowledge": [{"id": k, "revision_number": 1,
                       "revision_root_id": k, "lifecycle_state": "active",
                       "content_fingerprint": ""} for k in kids],
        "quarantined_ids": list(quarantined),
    }
    if routable is not None:
        rec["routable_ids"] = list(routable)
    p.outcome_records[oid] = rec
    return oid


def test_a_snapshot_frozen_selection_not_used():
    p = fresh()
    p.last_nurture = {
        "action": "grow_contextual", "ok": True,
        "selected_details": [
            {"id": "k-routable", "revision_number": 1},
            {"id": "k-quar-1", "revision_number": 1},
            {"id": "k-quar-2", "revision_number": 1},
        ],
        "routable_selected_ids": ["k-routable"],
        "quarantined_ids": ["k-quar-1", "k-quar-2"],
        "conflict_dispositions": [],
    }
    receipt = SimpleNamespace(routed=True, ok=True, dell=37,
                              action="grow_contextual", mandell="",
                              semantic="", error="", messages=[],
                              input="", state_note="")
    rec = build_outcome(p, receipt, nurture_fresh=True)
    kids = [k["id"] for k in rec["knowledge"]]
    # DCC-XX: knowledge is the frozen selection, quarantined included.
    check("A.knowledge_frozen_selection",
          kids == ["k-routable", "k-quar-1", "k-quar-2"])
    check("A.quarantined_recorded_separately",
          rec["quarantined_ids"] == ["k-quar-1", "k-quar-2"])
    check("A.routable_recorded", rec["routable_ids"] == ["k-routable"])
    # F1 teeth on the FRESH record: selection is not use. Three copies
    # of this outcome must not make the quarantined kid USED/learnable,
    # while the routable kid remains both.
    oids = []
    for i in range(3):
        r = dict(rec)
        r["outcome_id"] = f"t5-a-fresh-{i}"
        r["outcome_seq"] = 100 + i
        p.outcome_records[r["outcome_id"]] = r
        oids.append(r["outcome_id"])
    used_q = explain_influence(p, "k-quar-1",
                               outcome_id=oids[0])["chain"]["USED"]
    check("A.fresh_quarantined_not_used", used_q.get("used") is False)
    used_r = explain_influence(p, "k-routable",
                               outcome_id=oids[0])["chain"]["USED"]
    check("A.fresh_routable_used", used_r.get("used") is True)
    prop_q = dl.propose(p, "preference", 37, "k-quar-1", oids)
    g_q = dl.gate_proposal(p, prop_q["proposal_id"])
    check("A.fresh_quarantined_not_learnable", g_q["accepted"] is False)
    prop_r = dl.propose(p, "preference", 37, "k-routable", oids)
    g_r = dl.gate_proposal(p, prop_r["proposal_id"])
    check("A.fresh_routable_learnable", g_r["accepted"] is True)


def test_b_historical_used_quarantined():
    p = fresh()
    oid = add_outcome(p, 37, "completed",
                      kids=["k-routable", "k-quar"],
                      quarantined=["k-quar"], routable=["k-routable"])
    used_q = explain_influence(p, "k-quar", outcome_id=oid)["chain"]["USED"]
    check("B.quarantined_not_used", used_q.get("used") is False)
    used_r = explain_influence(p, "k-routable", outcome_id=oid)["chain"]["USED"]
    check("B.routable_used", used_r.get("used") is True)


def test_c_counter_evidence():
    p = fresh()
    sup = [add_outcome(p, 37, "completed", kids=["k1"], routable=["k1"])
           for _ in range(3)]
    counter = [add_outcome(p, 37, "failed", kids=["k1"], routable=["k1"])
               for _ in range(50)]
    prop = dl.propose(p, "preference", 37, "k1", sup + counter)
    g = dl.gate_proposal(p, prop["proposal_id"])
    check("C.gate_rejects_3_vs_50", g["accepted"] is False)
    check("C.reason_counter_evidence", g["reason"] == "counter_evidence")
    check("C.receipt_tallies_counter", len(g.get("counter") or []) == 50)
    check("C.receipt_tallies_supporting", len(g.get("supporting") or []) == 3)
    # Net-positive still passes, counter recorded in index counters.
    p2 = fresh()
    sup2 = [add_outcome(p2, 37, "completed", kids=["k1"], routable=["k1"])
            for _ in range(4)]
    ctr2 = [add_outcome(p2, 37, "failed", kids=["k1"], routable=["k1"])
            for _ in range(1)]
    prop2 = dl.propose(p2, "preference", 37, "k1", sup2 + ctr2)
    g2 = dl.gate_proposal(p2, prop2["proposal_id"])
    check("C.net_positive_accepted", g2["accepted"] is True)
    a2 = dl.apply_proposal(p2, prop2["proposal_id"], actor="t5-test")
    check("C.net_positive_applied", a2.get("applied") is True)
    cell = dl.preference_index(p2).get((37, "k1"), {})
    check("C.index_success_4", cell.get("success") == 4)
    check("C.index_failure_counts_counter", cell.get("failure") == 1)


def test_d_kid_bearing_count():
    p = fresh()
    oids = [add_outcome(p, 37, "completed", kids=["k1"], routable=["k1"]),
            add_outcome(p, 37, "completed", kids=["k2"], routable=["k2"]),
            add_outcome(p, 37, "completed", kids=["k3"], routable=["k3"])]
    prop = dl.propose(p, "preference", 37, "k1", oids)
    g = dl.gate_proposal(p, prop["proposal_id"])
    check("D.kid_in_1_of_3_rejected", g["accepted"] is False)
    # 3 kid-bearing + 2 other-knowledge supporting: credit is 3, not 5.
    p2 = fresh()
    oids2 = [add_outcome(p2, 37, "completed", kids=["k1"], routable=["k1"])
             for _ in range(3)]
    oids2 += [add_outcome(p2, 37, "completed", kids=["k9"], routable=["k9"])
              for _ in range(2)]
    prop2 = dl.propose(p2, "preference", 37, "k1", oids2)
    g2 = dl.gate_proposal(p2, prop2["proposal_id"])
    check("D.kid_bearing_3_accepted", g2["accepted"] is True)
    check("D.supporting_is_kid_bearing", len(g2.get("supporting") or []) == 3)
    dl.apply_proposal(p2, prop2["proposal_id"], actor="t5-test")
    cell = dl.preference_index(p2).get((37, "k1"), {})
    check("D.index_credits_3_not_5", cell.get("success") == 3)


def test_e_quarantined_never_learnable():
    p = fresh()
    # Legacy records: quarantined kid still in knowledge list.
    oids = [add_outcome(p, 37, "completed",
                        kids=["kq", "kr"], quarantined=["kq"],
                        routable=["kr"]) for _ in range(3)]
    prop = dl.propose(p, "preference", 37, "kq", oids)
    g = dl.gate_proposal(p, prop["proposal_id"])
    check("E.quarantined_kid_rejected", g["accepted"] is False)
    check("E.no_learned_score", dl.bounded_learned_score(p, 37, "kq") == 0.0)


def _repl(p, line):
    from form.repl import _handle_learn_command
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        handled = _handle_learn_command(p, line)
    return handled, buf.getvalue()


def test_f_repl_knowledge_id():
    p = fresh()
    oids = [add_outcome(p, 37, "completed", kids=["k1"], routable=["k1"])
            for _ in range(3)]
    handled, out = _repl(
        p, f"learn propose preference 37 knowledge k1 from {' '.join(oids)}")
    check("F.repl_propose_handled", handled is True)
    check("F.repl_propose_carries_kid", "knowledge=k1" in out)
    entries = dl.learning_ledger(p)
    check("F.proposal_kid_stored",
          len(entries) == 1 and entries[0]["knowledge_id"] == "k1")
    pid = entries[0]["proposal_id"]
    _, out = _repl(p, f"learn gate {pid}")
    check("F.repl_gate_accepted", "GATE ACCEPTED" in out)
    _, out = _repl(p, f"learn apply {pid} confirm")
    check("F.repl_applied", "APPLIED" in out)
    check("F.learned_reachable", dl.bounded_learned_score(p, 37, "k1") > 0)
    check("F.index_keyed_kid", (37, "k1") in dl.preference_index(p))
    # Legacy syntax without knowledge still works (dell-level).
    handled, out = _repl(
        p, f"learn propose avoidance 86 from {' '.join(oids)}")
    check("F.legacy_syntax_ok", handled is True and "staged" in out)


def test_g_apply_actor_expiry():
    p = fresh()
    oids = [add_outcome(p, 37, "completed", kids=["k1"], routable=["k1"])
            for _ in range(3)]
    prop = dl.propose(p, "preference", 37, "k1", oids)
    pid = prop["proposal_id"]
    g = dl.gate_proposal(p, pid)
    check("G.gate_accepted", g["accepted"] is True)
    no_actor = dl.apply_proposal(p, pid)
    check("G.no_actor_refused",
          no_actor.get("applied") is False
          and no_actor.get("reason") == "actor_required")
    blank = dl.apply_proposal(p, pid, actor="  ")
    check("G.blank_actor_refused", blank.get("reason") == "actor_required")
    ok = dl.apply_proposal(p, pid, actor="ace-repl")
    check("G.actor_apply_ok", ok.get("applied") is True)
    meta = [e.meta for e in p.duo.ledger
            if isinstance(getattr(e, "meta", None), dict)
            and e.meta.get("kind") == "learn"][0]
    check("G.actor_recorded", meta.get("applied_by") == "ace-repl")

    # Expiry: backdate gate ts beyond TTL -> refusal, then re-gate works.
    p2 = fresh()
    oids2 = [add_outcome(p2, 37, "completed", kids=["k1"], routable=["k1"])
             for _ in range(3)]
    prop2 = dl.propose(p2, "preference", 37, "k1", oids2)
    pid2 = prop2["proposal_id"]
    dl.gate_proposal(p2, pid2)
    entry = [e for e in p2.duo.ledger
             if isinstance(getattr(e, "meta", None), dict)
             and e.meta.get("kind") == "learn"][0]
    entry.meta["gate"]["ts"] = "2020-01-01T00:00:00Z"
    stale = dl.apply_proposal(p2, pid2, actor="ace-repl")
    check("G.expired_refused",
          stale.get("applied") is False
          and stale.get("reason") == "gate_expired")
    g2 = dl.gate_proposal(p2, pid2)
    check("G.expired_regate_ok", g2.get("accepted") is True)
    ok2 = dl.apply_proposal(p2, pid2, actor="ace-repl")
    check("G.regated_apply_ok", ok2.get("applied") is True)

    # Vanished evidence: outcomes deleted after gate -> refusal.
    p3 = fresh()
    oids3 = [add_outcome(p3, 37, "completed", kids=["k1"], routable=["k1"])
             for _ in range(3)]
    prop3 = dl.propose(p3, "preference", 37, "k1", oids3)
    dl.gate_proposal(p3, prop3["proposal_id"])
    for oid in oids3:
        del p3.outcome_records[oid]
    vanished = dl.apply_proposal(p3, prop3["proposal_id"], actor="ace-repl")
    check("G.vanished_evidence_refused",
          vanished.get("applied") is False
          and vanished.get("reason") == "evidence_vanished")


def test_h_counter_omission():
    # The HOLD probe: 3 completed + 50 failed (same dell/kid, all
    # kid-bearing) in the ledger; proposer lists ONLY the 3 completed.
    p = fresh()
    sup = [add_outcome(p, 37, "completed", kids=["k1"], routable=["k1"])
           for _ in range(3)]
    for _ in range(50):
        add_outcome(p, 37, "failed", kids=["k1"], routable=["k1"])
    prop = dl.propose(p, "preference", 37, "k1", sup)
    g = dl.gate_proposal(p, prop["proposal_id"])
    check("H.omission_rejected", g["accepted"] is False)
    check("H.omission_reason", g["reason"] == "counter_evidence")
    check("H.receipt_true_counter_50", len(g.get("counter") or []) == 50)
    check("H.receipt_supporting_3", len(g.get("supporting") or []) == 3)
    stored = dl.get_proposal(p, prop["proposal_id"])
    check("H.stored_gate_counter_50",
          len((stored.get("gate") or {}).get("counter") or []) == 50)

    # Net-positive with omitted counter: accepted, counter tallied once
    # even when the same counter outcome is ALSO listed (dedupe), and
    # credited in the preference index.
    p2 = fresh()
    sup2 = [add_outcome(p2, 37, "completed", kids=["k1"], routable=["k1"])
            for _ in range(4)]
    ctr2 = add_outcome(p2, 37, "failed", kids=["k1"], routable=["k1"])
    prop2 = dl.propose(p2, "preference", 37, "k1", sup2 + [ctr2, ctr2])
    g2 = dl.gate_proposal(p2, prop2["proposal_id"])
    check("H.net_positive_omitted_accepted", g2["accepted"] is True)
    check("H.counter_deduped_listed_and_ledger",
          len(g2.get("counter") or []) == 1)
    dl.apply_proposal(p2, prop2["proposal_id"], actor="t5-test")
    cell = dl.preference_index(p2).get((37, "k1"), {})
    check("H.index_failure_1", cell.get("failure") == 1)
    check("H.index_success_4", cell.get("success") == 4)

    # Ledger scan preserves exclusions: other-dell, non-kid-bearing,
    # and quarantined-kid failures are NOT counter-evidence for k1.
    p3 = fresh()
    sup3 = [add_outcome(p3, 37, "completed", kids=["k1"], routable=["k1"])
            for _ in range(3)]
    for _ in range(5):
        add_outcome(p3, 86, "failed", kids=["k1"], routable=["k1"])
        add_outcome(p3, 37, "failed", kids=["k2"], routable=["k2"])
        add_outcome(p3, 37, "failed", kids=["k1", "kr"],
                    quarantined=["k1"], routable=["kr"])
    prop3 = dl.propose(p3, "preference", 37, "k1", sup3)
    g3 = dl.gate_proposal(p3, prop3["proposal_id"])
    check("H.exclusions_accepted", g3["accepted"] is True)
    check("H.exclusions_counter_0", len(g3.get("counter") or []) == 0)

    # No-kid (dell-level) proposal: unlisted dell-matched failures count.
    p4 = fresh()
    sup4 = [add_outcome(p4, 37, "completed") for _ in range(3)]
    for _ in range(3):
        add_outcome(p4, 37, "failed")
    prop4 = dl.propose(p4, "preference", 37, None, sup4)
    g4 = dl.gate_proposal(p4, prop4["proposal_id"])
    check("H.no_kid_omission_rejected",
          g4["accepted"] is False and g4["reason"] == "counter_evidence")
    check("H.no_kid_counter_3", len(g4.get("counter") or []) == 3)

    # Avoidance kind: unlisted completed outcomes are the counter.
    p5 = fresh()
    sup5 = [add_outcome(p5, 37, "failed", kids=["k1"], routable=["k1"])
            for _ in range(3)]
    for _ in range(3):
        add_outcome(p5, 37, "completed", kids=["k1"], routable=["k1"])
    prop5 = dl.propose(p5, "avoidance", 37, "k1", sup5)
    g5 = dl.gate_proposal(p5, prop5["proposal_id"])
    check("H.avoidance_omission_rejected",
          g5["accepted"] is False and g5["reason"] == "counter_evidence")


def test_i_future_gate_and_late_counter():
    from datetime import datetime, timedelta, timezone
    # Future-dated gate ts (tampered/skewed meta) is not fresh forever.
    p = fresh()
    oids = [add_outcome(p, 37, "completed", kids=["k1"], routable=["k1"])
            for _ in range(3)]
    prop = dl.propose(p, "preference", 37, "k1", oids)
    pid = prop["proposal_id"]
    dl.gate_proposal(p, pid)
    entry = [e for e in p.duo.ledger
             if isinstance(getattr(e, "meta", None), dict)
             and e.meta.get("kind") == "learn"][0]
    future = datetime.now(timezone.utc) + timedelta(days=365)
    entry.meta["gate"]["ts"] = future.strftime("%Y-%m-%dT%H:%M:%SZ")
    fut = dl.apply_proposal(p, pid, actor="ace-repl")
    check("I.future_gate_expired",
          fut.get("applied") is False
          and fut.get("reason") == "gate_expired")
    g2 = dl.gate_proposal(p, pid)
    check("I.future_regate_ok", g2.get("accepted") is True)
    check("I.future_regated_apply_ok",
          dl.apply_proposal(p, pid, actor="ace-repl").get("applied") is True)

    # Counter-evidence arriving AFTER the gate refuses apply and
    # returns the proposal to PROPOSED; re-gate then rejects on truth.
    p2 = fresh()
    oids2 = [add_outcome(p2, 37, "completed", kids=["k1"], routable=["k1"])
             for _ in range(3)]
    prop2 = dl.propose(p2, "preference", 37, "k1", oids2)
    pid2 = prop2["proposal_id"]
    check("I.late_counter_gate_accepted",
          dl.gate_proposal(p2, pid2).get("accepted") is True)
    for _ in range(3):
        add_outcome(p2, 37, "failed", kids=["k1"], routable=["k1"])
    late = dl.apply_proposal(p2, pid2, actor="ace-repl")
    check("I.late_counter_apply_refused",
          late.get("applied") is False
          and late.get("reason") == "counter_evidence")
    check("I.late_counter_back_to_proposed",
          dl.get_proposal(p2, pid2)["status"] == "PROPOSED")
    g3 = dl.gate_proposal(p2, pid2)
    check("I.late_counter_regate_rejected",
          g3["accepted"] is False and g3["reason"] == "counter_evidence"
          and len(g3.get("counter") or []) == 3)


def _legacy_accepted(p, oids, kid="k1"):
    """Stage a proposal then stamp it ACCEPTED with a fresh gate ts,
    as a pre-#569 gate verdict inside its TTL would stand. Synthetic
    legacy state, labeled: the current gate would not accept these."""
    from datetime import datetime, timezone
    prop = dl.propose(p, "preference", 37, kid, oids)
    pid = prop["proposal_id"]
    entry = [e for e in p.duo.ledger
             if isinstance(getattr(e, "meta", None), dict)
             and e.meta.get("kind") == "learn"
             and e.gen == pid][0]
    entry.meta["status"] = "ACCEPTED"
    entry.meta["gate"] = {
        "accepted": True, "reason": "all_rules_pass",
        "supporting": list(oids), "counter": [],
        "ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    entry.meta["evidence"] = {"outcome_ids": list(oids),
                              "supporting": list(oids),
                              "counter": [], "counter_results": []}
    return pid


def test_j_apply_evidence_floor():
    # J1: legacy ACCEPTED, kid-bearing in only 1 of 3, counter 0.
    p = fresh()
    oids = [add_outcome(p, 37, "completed", kids=["k1"], routable=["k1"])]
    oids += [add_outcome(p, 37, "completed", kids=["k2"], routable=["k2"])
             for _ in range(2)]
    pid = _legacy_accepted(p, oids)
    r = dl.apply_proposal(p, pid, actor="t5-test")
    check("J.one_of_three_refused",
          r.get("applied") is False
          and r.get("reason") == "evidence_mismatch")
    check("J.one_of_three_back_to_proposed",
          dl.get_proposal(p, pid)["status"] == "PROPOSED")
    check("J.one_of_three_nothing_learned",
          dl.preference_index(p).get((37, "k1"), {}).get("success", 0) == 0)

    # J2: legacy ACCEPTED, kid quarantined in ALL 3 supporting.
    p2 = fresh()
    oids2 = [add_outcome(p2, 37, "completed", kids=["k1"],
                         quarantined=["k1"], routable=[])
             for _ in range(3)]
    pid2 = _legacy_accepted(p2, oids2)
    r2 = dl.apply_proposal(p2, pid2, actor="t5-test")
    check("J.quarantined_all_refused",
          r2.get("applied") is False
          and r2.get("reason") == "evidence_mismatch")
    check("J.quarantined_all_back_to_proposed",
          dl.get_proposal(p2, pid2)["status"] == "PROPOSED")
    check("J.quarantined_all_nothing_learned",
          dl.preference_index(p2).get((37, "k1"), {}).get("success", 0) == 0)
    # Re-gate on current truth rejects (kid never USED).
    g2 = dl.gate_proposal(p2, pid2)
    check("J.quarantined_all_regate_rejected",
          g2.get("accepted") is False
          and g2.get("reason") == "evidence_mismatch")

    # J3: support decays AFTER a legitimate gate (kid quarantined in
    # all supporting post-gate) -> apply refuses the same way.
    p3 = fresh()
    oids3 = [add_outcome(p3, 37, "completed", kids=["k1"], routable=["k1"])
             for _ in range(3)]
    prop3 = dl.propose(p3, "preference", 37, "k1", oids3)
    check("J.decay_gate_accepted",
          dl.gate_proposal(p3, prop3["proposal_id"]).get("accepted") is True)
    for oid in oids3:
        p3.outcome_records[oid]["quarantined_ids"] = ["k1"]
        p3.outcome_records[oid]["routable_ids"] = []
    r3 = dl.apply_proposal(p3, prop3["proposal_id"], actor="t5-test")
    check("J.decay_apply_refused",
          r3.get("applied") is False
          and r3.get("reason") == "evidence_mismatch")
    check("J.decay_back_to_proposed",
          dl.get_proposal(p3, prop3["proposal_id"])["status"] == "PROPOSED")

    # J4: 2-of-3 bearing is still below the floor.
    p4 = fresh()
    oids4 = [add_outcome(p4, 37, "completed", kids=["k1"], routable=["k1"])
             for _ in range(2)]
    oids4.append(add_outcome(p4, 37, "completed", kids=["k2"],
                             routable=["k2"]))
    pid4 = _legacy_accepted(p4, oids4)
    check("J.two_of_three_refused",
          dl.apply_proposal(p4, pid4, actor="t5-test").get("applied")
          is False)

    # J5: index credits the RE-DERIVED set, not the stored list: a
    # stored supporting list padded with a counter-result outcome
    # applies on its 3 true support and credits success=3 (the
    # padded outcome lands in failure via the counter tally).
    p5 = fresh()
    sup5 = [add_outcome(p5, 37, "completed", kids=["k1"], routable=["k1"])
            for _ in range(3)]
    pad5 = add_outcome(p5, 37, "failed", kids=["k1"], routable=["k1"])
    pid5 = _legacy_accepted(p5, sup5 + [pad5])
    r5 = dl.apply_proposal(p5, pid5, actor="t5-test")
    check("J.padded_apply_ok", r5.get("applied") is True)
    cell5 = dl.preference_index(p5).get((37, "k1"), {})
    check("J.index_credits_rederived_3", cell5.get("success") == 3)
    check("J.index_counter_failure_1", cell5.get("failure") == 1)


def test_k_alias_dedupe_by_outcome_id():
    # K1: one outcome copied under 3 keys, same outcome_id, listed 3x
    # at the gate -> one observation, REJECTED insufficient_evidence.
    p = fresh()
    oid = add_outcome(p, 37, "completed", kids=["k1"], routable=["k1"])
    rec = dict(p.outcome_records[oid])
    p.outcome_records["alias-a"] = dict(rec)
    p.outcome_records["alias-b"] = dict(rec)
    prop = dl.propose(p, "preference", 37, "k1", [oid, "alias-a", "alias-b"])
    g = dl.gate_proposal(p, prop["proposal_id"])
    check("K.alias_gate_rejected",
          g["accepted"] is False and g["reason"] == "insufficient_evidence")
    check("K.alias_gate_supporting_1", len(g.get("supporting") or []) == 1)

    # K2: alias x3 + 2 genuinely distinct = 3 distinct support.
    p2 = fresh()
    a = add_outcome(p2, 37, "completed", kids=["k1"], routable=["k1"])
    rec2 = dict(p2.outcome_records[a])
    p2.outcome_records["alias-a"] = dict(rec2)
    p2.outcome_records["alias-b"] = dict(rec2)
    rest = [add_outcome(p2, 37, "completed", kids=["k1"], routable=["k1"])
            for _ in range(2)]
    prop2 = dl.propose(p2, "preference", 37, "k1",
                       [a, "alias-a", "alias-b"] + rest)
    g2 = dl.gate_proposal(p2, prop2["proposal_id"])
    check("K.alias_plus_two_accepted", g2["accepted"] is True)
    check("K.alias_plus_two_supporting_3",
          len(g2.get("supporting") or []) == 3)
    check("K.alias_plus_two_apply_ok",
          dl.apply_proposal(p2, prop2["proposal_id"],
                            actor="t5-test").get("applied") is True)
    check("K.alias_plus_two_index_3",
          dl.preference_index(p2).get((37, "k1"), {}).get("success") == 3)

    # K3: legacy ACCEPTED whose supporting is one outcome aliased x3
    # re-derives to n_support=1 at apply -> floor refusal.
    p3 = fresh()
    oid3 = add_outcome(p3, 37, "completed", kids=["k1"], routable=["k1"])
    rec3 = dict(p3.outcome_records[oid3])
    p3.outcome_records["alias-a"] = dict(rec3)
    p3.outcome_records["alias-b"] = dict(rec3)
    pid3 = _legacy_accepted(p3, [oid3, "alias-a", "alias-b"])
    r3 = dl.apply_proposal(p3, pid3, actor="t5-test")
    check("K.alias_apply_refused",
          r3.get("applied") is False
          and r3.get("reason") == "evidence_mismatch")
    check("K.alias_apply_back_to_proposed",
          dl.get_proposal(p3, pid3)["status"] == "PROPOSED")

    # K4: APPLIED entry with aliased supporting credits the index
    # once per outcome_id, not once per listed alias. D12-05: the
    # entry also stands on 2 more distinct outcomes + actor/ts, or
    # it would be quarantined below MIN_EVIDENCE.
    p4 = fresh()
    oid4 = add_outcome(p4, 37, "completed", kids=["k1"], routable=["k1"])
    rec4 = dict(p4.outcome_records[oid4])
    p4.outcome_records["alias-a"] = dict(rec4)
    p4.outcome_records["alias-b"] = dict(rec4)
    rest4 = [add_outcome(p4, 37, "completed", kids=["k1"], routable=["k1"])
             for _ in range(2)]
    pid4 = _legacy_accepted(p4, [oid4, "alias-a", "alias-b"] + rest4)
    entry4 = [e for e in p4.duo.ledger
              if isinstance(getattr(e, "meta", None), dict)
              and e.gen == pid4][0]
    entry4.meta["status"] = "APPLIED"
    entry4.meta["applied_by"] = "t5-test"
    entry4.meta["applied_ts"] = "2026-12-22T00:00:00Z"
    check("K.alias_index_credits_distinct_3",
          dl.preference_index(p4).get((37, "k1"), {}).get("success") == 3)


def main() -> int:
    try:
        test_a_snapshot_frozen_selection_not_used()
        test_b_historical_used_quarantined()
        test_c_counter_evidence()
        test_d_kid_bearing_count()
        test_e_quarantined_never_learnable()
        test_f_repl_knowledge_id()
        test_g_apply_actor_expiry()
        test_h_counter_omission()
        test_i_future_gate_and_late_counter()
        test_j_apply_evidence_floor()
        test_k_alias_dedupe_by_outcome_id()
    finally:
        teardown()
    passed = sum(1 for _, ok in CHECKS if ok)
    print(f"learning_truth_t5: {passed}/{len(CHECKS)}")
    return 0 if passed == len(CHECKS) else 1


def smoke() -> bool:
    CHECKS.clear()
    try:
        return main() == 0
    except Exception:
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    raise SystemExit(main())
