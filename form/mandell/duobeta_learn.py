#!/usr/bin/env python3
"""DBEL-I: DuoBeta Evidence Learning (NBD-Ω-007).

Connects verified execution evidence (Outcome V1) to DuoBeta's
learning/growth mechanisms WITHOUT autonomous code mutation, truth
promotion, or authority bypass.

Law:
  OBSERVED EXPERIENCE > EVIDENCE EXTRACTION > PROPOSAL > GATE >
  ACCEPT/REJECT > DURABLE LEARNING STATE > FUTURE SELECTION INFLUENCE

NOT: outcome > rewrite code. NOT: outcome > declare truth.
NOT: outcome > silently mutate canonical knowledge.

AUTONOMY=NO: this module observes, proposes, gates, records, and
applies explicitly authorized metadata updates. It never rewrites
runtime code, invents execution semantics, merges PRs, changes
authority laws, promotes knowledge to truth, or executes directives.

Learned state lives in the EXISTING DuoBeta ledger (program.duo.ledger)
as GrowthEntries with structured `meta` (kind=learn). No parallel ledger.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from form.utc_time import utc_now_str

MIN_EVIDENCE = 3
# Tranche 5 (audit D12-04): an ACCEPTED gate verdict is not a standing
# authorization. It expires; applying after expiry requires a fresh
# gate against current evidence. Seven days bounds staleness while
# leaving a human ample time to review and confirm.
ACCEPTED_TTL_DAYS = 7
ALLOWED_KINDS = ("preference", "avoidance", "blocked_association")
KIND_RESULT = {"preference": "completed", "avoidance": "failed",
               "blocked_association": "blocked"}

# ASI-I (NBD-Ω-008): bound on the learned score's production influence.
# The score is a LINEAR count (success − failure − blocked); the bound
# limits its contribution to selection ordering. Minimum safeguard
# against reinforcement runaway; no decay math, no stochasticity.
#
# AEC-I (NBD-Ω-018): replaced destructive hard clamp (ASI_LEARNED_CAP=5)
# with bounded monotonic saturation. Raw evidence ordering is preserved:
# 6 < 10 raw MUST remain 6-equiv < 10-equiv after bounding.
#
# Transform: f(raw) = (raw * SATURATION_SCALE) / (SATURATION_SCALE + |raw|)
#   - Bounded: |f(raw)| < SATURATION_SCALE (never reached, asymptotically approached)
#   - Strictly monotonic: raw A < raw B ⟹ f(A) < f(B) (no false ties)
#   - Sign-preserving: f(0)=0, sign(f(x))=sign(x)
#   - Deterministic: pure float ops (IEEE 754), no randomness
#
# SATURATION_SCALE justification:
#   MIN_EVIDENCE = 3 (minimum meaningful learning signal).
#   SATURATION_SCALE = 100 = 33× MIN_EVIDENCE.
#   - Realistic strong preference (10-30) experiences <10% compression.
#   - At raw=100, f=50 (50% compression, still distinct and ordered).
#   - Beyond 100, asymptotic compression prevents runaway domination.
#   - Bound (100) is never reached, only approached; no hard threshold collapse.
#
# This is NOT a bigger clamp. It is a different representation: continuous
# saturation vs destructive clipping. The scale is justified by evidence
# semantics, not chosen arbitrarily.
SATURATION_SCALE = 100.0

# DEPRECATED: ASI_LEARNED_CAP removed by AEC-I. Retained as alias for
# backward compatibility with tests/diagnostics that reference it.
# New code should use SATURATION_SCALE and saturate_learned_score().
ASI_LEARNED_CAP = 5


def saturate_learned_score(raw: int) -> float:
    """AEC-I (NBD-Ω-018): bounded saturation of learned evidence.

    Transforms raw evidence count (success − failure − blocked) into a
    bounded advisory score.

    Contract:
      - BOUNDED: |result| < SATURATION_SCALE (100.0)
      - SIGN-PRESERVING: sign(result) == sign(raw); f(0) == 0.0
      - DETERMINISTIC: pure function, no state, no randomness
      - PURE/READ-ONLY: does not modify inputs or global state

    WO-5.4 / D20-P #15 ADMISSION (corrected 2026-10-05):
    Strict monotonicity is NOT guaranteed. Counterexample (Director):
      f(1,000,000,000) = 99.999990000001
      f(1,000,000,001) = 99.999990000001
    These are equal due to IEEE 754 double-precision limits. An earlier
    claim of a strict-order domain (|raw| < 6255496814851557) was FALSE
    and is WITHDRAWN. No threshold is claimed.

    This does not affect ordering: the production selector
    (suggest_preferred) uses raw integer scores, not saturated floats.
    Raw integers have perfect strict ordering. The saturated score is
    for bounded display/influence only.

    Deterministic tie-breaking: where saturated scores collide, selectors
    must use raw integer scores first, then stable ID ordering.
    See suggest_preferred.

    Float determinism: uses only multiplication, division, abs — all
    IEEE 754 deterministic.

    This bounds INFLUENCE, not raw evidence. The underlying ledger
    (success/failure/blocked counts) is preserved exactly as integers.
    """
    if raw == 0:
        return 0.0
    # f(x) = (x * S) / (S + |x|)
    # Strictly increasing, bounded by S, sign-preserving.
    return (raw * SATURATION_SCALE) / (SATURATION_SCALE + abs(raw))


def _distinct_ids(ids: Any) -> List[Any]:
    """Order-preserving distinct view of an outcome-ID list.

    Critic Finding 8 (Director disposition 7180713277): one outcome is
    one observation no matter how many times it is listed. Every
    evidence count in this module — the gate and every reported total
    derived from it — counts DISTINCT outcome IDs only.
    """
    out: List[Any] = []
    for oid in ids or []:
        if oid not in out:
            out.append(oid)
    return out


def _ts() -> str:
    return utc_now_str()


def _learn_entries(program: Any) -> List[Any]:
    duo = getattr(program, "duo", None)
    ledger = getattr(duo, "ledger", None) or []
    return [e for e in ledger
            if isinstance(getattr(e, "meta", None), dict)
            and (e.meta or {}).get("kind") == "learn"]


def _append_learn_entry(program: Any, detail: str, meta: Dict[str, Any]) -> Any:
    """Append a learning entry to the DuoBeta ledger (durable via duo_ledger).

    WO-5.4: If program.learning_record is False, returns None without
    recording. The ledger is unchanged.
    """
    # WO-5.4: Recording OFF → do not record.
    if not getattr(program, "learning_record", True):
        return None
    from form.duobeta.growth import GrowthEntry
    duo = program.duo
    duo.generation += 1
    # R26 (Director ruling 6974763716): detail is stored WHOLE; the
    # former [:120] cut silently destroyed learning-record text.
    entry = GrowthEntry(gen=duo.generation, detail=str(detail),
                        ts=_ts(), meta=dict(meta))
    duo.ledger.append(entry)
    return entry


# ── E: evidence extraction ────────────────────────────────────────────
def extract_evidence(program: Any, outcome_id: str) -> Dict[str, Any]:
    """Extract consumable evidence from an Outcome V1 record.

    Every field carries source/meaning/scope. Knowledge provenance is
    included ONLY when actually present (never invented).
    """
    from .outcome_ledger import get_outcome
    rec = get_outcome(program, str(outcome_id or ""))
    if not rec:
        return {"ok": False, "status": "not_recorded",
                "detail": f"no outcome {outcome_id}"}
    knowledge = [k.get("id") for k in (rec.get("knowledge") or [])
                 if isinstance(k, dict) and k.get("id")]
    return {
        "ok": True,
        "outcome_id": rec.get("outcome_id"),
        "fields": {
            "result": {"value": rec.get("result"), "source": "Outcome V1",
                       "meaning": "execution outcome (not truth)",
                       "scope": "single execution"},
            "dell": {"value": rec.get("dell"), "source": "Outcome V1",
                     "meaning": "operator identity", "scope": "single execution"},
            "operation": {"value": rec.get("operation"), "source": "Outcome V1",
                          "meaning": "semantic operation", "scope": "single execution"},
            "knowledge_ids": {"value": knowledge, "source": "Outcome V1.knowledge",
                              "meaning": "involved knowledge (only when provenanced)",
                              "scope": "only when present; empty stays empty"},
            "generation_id": {"value": rec.get("generation_id"), "source": "Outcome V1",
                              "meaning": "temporal scope", "scope": "single execution"},
        },
    }


# ── F: proposal stage ─────────────────────────────────────────────────
def propose(program: Any, kind: str, dell: Any,
            knowledge_id: Optional[str] = None,
            evidence_outcome_ids: Optional[List[str]] = None) -> Dict[str, Any]:
    """Stage a learning proposal (inspectable before application).

    Returns the proposal dict. The proposal is recorded in the DuoBeta
    ledger as PROPOSED. Forbidden targets (code, truth, conflicts) cannot
    be expressed: the schema has no such fields.
    """
    try:
        dell_n = int(dell)
    except (TypeError, ValueError):
        dell_n = None
    oids = list(evidence_outcome_ids or [])
    kid = str(knowledge_id) if knowledge_id else None
    entry = _append_learn_entry(
        program,
        f"LEARN PROPOSED {kind} dell={dell_n} knowledge={kid}",
        {"kind": "learn", "proposal_kind": str(kind), "dell": dell_n,
         "knowledge_id": kid, "status": "PROPOSED",
         "evidence": {"outcome_ids": oids}, "gate": None,
         "reason": "", "proposed_ts": _ts()})
    # WO-5.4: If recording is OFF, _append_learn_entry returns None.
    if entry is None:
        return {"ok": False, "reason": "learning_record_disabled",
                "detail": "Recording is OFF; proposal not staged."}
    return {"ok": True, "proposal_id": entry.gen, "kind": kind,
            "dell": dell_n, "knowledge_id": kid,
            "evidence_outcome_ids": oids, "status": "PROPOSED"}


def get_proposal(program: Any, proposal_id: Any) -> Optional[Dict[str, Any]]:
    """Inspect a staged proposal (read-only)."""
    try:
        pid = int(proposal_id)
    except (TypeError, ValueError):
        return None
    for e in _learn_entries(program):
        if e.gen == pid:
            m = e.meta or {}
            return {"proposal_id": e.gen, "kind": m.get("proposal_kind"),
                    "dell": m.get("dell"), "knowledge_id": m.get("knowledge_id"),
                    "status": m.get("status"),
                    "evidence_outcome_ids": (m.get("evidence") or {}).get("outcome_ids", []),
                    "gate": m.get("gate"), "reason": m.get("reason", ""),
                    "applied_by": m.get("applied_by"),
                    "detail": e.detail, "ts": e.ts}
    return None


# ── G: gate ───────────────────────────────────────────────────────────
def _kid_bearing(rec: Dict[str, Any], kid: str) -> bool:
    """True only when this outcome positively proves the kid was USED.

    Tranche 5 (audit F1/F2, D12-03): the kid must be in the outcome's
    knowledge list, must NOT be quarantined in that outcome, and —
    when the outcome captured a routable set — must be in it.
    Selected-but-quarantined knowledge is never learnable, including
    from legacy outcomes recorded before the snapshot repair.
    """
    kids = {str(k["id"]) for k in (rec.get("knowledge") or [])
            if isinstance(k, dict) and k.get("id")}
    if kid not in kids:
        return False
    if kid in {str(x) for x in (rec.get("quarantined_ids") or [])}:
        return False
    routable = rec.get("routable_ids")
    if isinstance(routable, list) and kid not in {str(x) for x in routable}:
        return False
    return True


def _gate_expired(meta: Dict[str, Any]) -> bool:
    """ACCEPTED verdicts expire (D12-04). Missing/unparseable gate
    timestamp = freshness unproven = expired (fail-closed). Age is
    bounded to [0, TTL]: a future-dated gate ts (clock skew or
    tampered meta) is expired too, never fresh-forever."""
    from datetime import timedelta
    ts = (meta.get("gate") or {}).get("ts")
    try:
        gated = datetime.strptime(str(ts), "%Y-%m-%dT%H:%M:%SZ").replace(
            tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return True
    age = datetime.now(timezone.utc) - gated
    return age < timedelta(0) or age > timedelta(days=ACCEPTED_TTL_DAYS)


def _ledger_counter_evidence(program: Any, dell: int,
                             kid: Optional[str], want_result: str,
                             seen: Any = ()) -> List[Tuple[Any, str]]:
    """Counter-evidence from the outcome ledger ITSELF.

    Checker HOLD repair (former-repo PR 569): tallying only proposer-listed
    outcomes let a proposer cherry-pick — 3 completed listed, 50
    failed (same dell/kid) omitted, gate ACCEPTED with counter=0.
    The gate therefore scans every recorded outcome for opposing
    evidence under the SAME rules as listed counter-evidence:
    dell-matched, kid-bearing when a kid is claimed (which includes
    never-quarantined), result != the kind's supporting result.
    Distinct outcome IDs only; ``seen`` IDs (already tallied from
    the proposer's list, by listed ID and by record outcome_id)
    are not double-counted. Deterministic order: outcome_seq, ID.
    Supporting evidence stays proposer-listed — the asymmetry is
    deliberate: cited support must beat ALL known opposition.
    """
    records = getattr(program, "outcome_records", None) or {}
    if not isinstance(records, dict):
        return []
    seen_ids = {str(x) for x in seen or []}
    found: List[Tuple[int, str, Any, str]] = []
    for key, rec in records.items():
        if not isinstance(rec, dict):
            continue
        if rec.get("dell") != dell:
            continue
        if kid and not _kid_bearing(rec, str(kid)):
            continue
        result = str(rec.get("result"))
        if result == want_result:
            continue
        oid = rec.get("outcome_id") or key
        if str(oid) in seen_ids or str(key) in seen_ids:
            continue
        seen_ids.add(str(oid))
        seen_ids.add(str(key))
        try:
            seq = int(rec.get("outcome_seq") or 0)
        except (TypeError, ValueError):
            seq = 0
        found.append((seq, str(oid), oid, result))
    found.sort(key=lambda t: (t[0], t[1]))
    return [(oid, result) for _, _, oid, result in found]


def gate_proposal(program: Any, proposal_id: Any) -> Dict[str, Any]:
    """Deterministic gate. Ordered rules; REJECTED persists with reason.

    Rules:
      1. kind allowed else REJECTED(forbidden_kind)
      2. 1<=dell<=99 else REJECTED(out_of_scope)
      3. >=MIN_EVIDENCE DISTINCT supporting outcomes (distinct by
         record outcome_id, not listed ID) else REJECTED(insufficient_evidence)
      4. DISTINCT supporting results match kind else REJECTED(evidence_mismatch)
      5. knowledge_id claimed: >=MIN_EVIDENCE DISTINCT supporting
         outcomes must each positively prove that kid USED
         (kid-bearing, never quarantined) else REJECTED(evidence_mismatch)
      6. counter-evidence (distinct dell-matched outcomes with an
         opposing result, kid-bearing when a kid is claimed) must be
         strictly less than supporting else REJECTED(counter_evidence).
         The tally is NOT proposer-curated: the gate scans the whole
         outcome ledger itself (see _ledger_counter_evidence), so
         omitting failures from the evidence list cannot bypass it.
         The receipt (return value, stored gate, stored evidence)
         always shows the true counter tally.
      7. not already APPLIED for (kind,dell,knowledge_id) else REJECTED(duplicate)

    An ACCEPTED proposal whose verdict has expired may be re-gated
    against current evidence (the recovery path for gate_expired).
    """
    from .outcome_ledger import get_outcome
    try:
        pid = int(proposal_id)
    except (TypeError, ValueError):
        return {"ok": False, "accepted": False, "reason": "unknown_proposal"}
    target = None
    for e in _learn_entries(program):
        if e.gen == pid:
            target = e
            break
    if target is None:
        return {"ok": False, "accepted": False, "reason": "unknown_proposal"}
    m = target.meta or {}
    if m.get("status") == "ACCEPTED" and _gate_expired(m):
        m["status"] = "PROPOSED"  # expired verdict: re-gate from scratch
    if m.get("status") != "PROPOSED":
        return {"ok": False, "accepted": False,
                "reason": f"not_proposed (status={m.get('status')})"}

    supporting: List[Any] = []
    counter: List[Any] = []
    counter_results: List[str] = []

    def reject(reason: str) -> Dict[str, Any]:
        m["status"] = "REJECTED"
        m["gate"] = {"accepted": False, "reason": reason, "ts": _ts(),
                     "supporting": list(supporting),
                     "counter": list(counter)}
        # Receipt truth is durable, not only in the return value:
        # the stored evidence carries the true tallies beside the
        # proposer's original list.
        ev = dict(m.get("evidence") or {})
        ev["supporting"] = list(supporting)
        ev["counter"] = list(counter)
        ev["counter_results"] = list(counter_results)
        m["evidence"] = ev
        m["reason"] = reason
        return {"ok": True, "accepted": False, "reason": reason,
                "proposal_id": pid, "supporting": list(supporting),
                "counter": list(counter)}

    kind = m.get("proposal_kind")
    if kind not in ALLOWED_KINDS:
        return reject("forbidden_kind")
    dell = m.get("dell")
    if not isinstance(dell, int) or not (1 <= dell <= 99):
        return reject("out_of_scope")

    want_result = KIND_RESULT[kind]
    kid = m.get("knowledge_id")
    oids = (m.get("evidence") or {}).get("outcome_ids") or []
    dell_matched = []
    seen_ids: List[Any] = []
    counted: set = set()
    # Finding 8: iterate DISTINCT outcome IDs only — a repeated listing
    # of the same outcome is not independent evidence and must count
    # once toward every leg (supporting and counter alike).
    # Tranche 24 (former-repo PR 569 HOLD, secondary): distinctness is by the
    # record's outcome_id, not the listed ID — one outcome aliased
    # under several ledger keys is still one observation.
    for oid in _distinct_ids(oids):
        rec = get_outcome(program, oid)
        if not rec:
            continue
        # Track both the listed ID and the record's own outcome_id so
        # the ledger scan below never double-counts this outcome.
        seen_ids.append(oid)
        if rec.get("outcome_id"):
            seen_ids.append(rec.get("outcome_id"))
        identity = str(rec.get("outcome_id") or oid)
        if identity in counted:
            continue
        counted.add(identity)
        if rec.get("dell") != dell:
            continue
        dell_matched.append(oid)
        # Tranche 5: when a kid is claimed, only kid-bearing outcomes
        # count on either side — co-occurring knowledge earns no
        # credit (D12-03) and quarantined knowledge is never
        # learnable (F1). Counter-evidence is tallied, never ignored
        # (D12-02): 3 completed + 50 failed is not a preference.
        if kid and not _kid_bearing(rec, str(kid)):
            continue
        if str(rec.get("result")) == want_result:
            supporting.append(oid)
        else:
            counter.append(oid)
            counter_results.append(str(rec.get("result")))
    # HOLD repair: counter-evidence is gathered from the ledger, not
    # trusted to the proposer's list. Unlisted opposing outcomes
    # (same dell, kid-bearing when claimed, never quarantined) join
    # the tally before any verdict, so every receipt shows truth.
    for oid, result in _ledger_counter_evidence(
            program, dell, kid, want_result, seen=seen_ids):
        counter.append(oid)
        counter_results.append(result)
    if len(dell_matched) < MIN_EVIDENCE:
        return reject("insufficient_evidence")
    if len(supporting) < MIN_EVIDENCE:
        return reject("evidence_mismatch")
    if len(counter) >= len(supporting):
        return reject("counter_evidence")

    for e in _learn_entries(program):
        em = e.meta or {}
        if (em.get("status") == "APPLIED"
                and em.get("proposal_kind") == kind
                and em.get("dell") == dell
                and em.get("knowledge_id") == kid):
            return reject("duplicate")

    m["status"] = "ACCEPTED"
    m["gate"] = {"accepted": True, "reason": "all_rules_pass",
                 "supporting": supporting, "counter": counter,
                 "ts": _ts()}
    m["evidence"] = {"outcome_ids": oids, "supporting": supporting,
                     "counter": counter,
                     "counter_results": counter_results}
    m["reason"] = ""
    return {"ok": True, "accepted": True, "reason": "all_rules_pass",
            "proposal_id": pid, "supporting": supporting,
            "counter": counter}


# ── Apply (I: application boundary) ───────────────────────────────────
def apply_proposal(program: Any, proposal_id: Any,
                   actor: Optional[str] = None) -> Dict[str, Any]:
    """Apply an ACCEPTED proposal. Modifies ONLY the DuoBeta ledger entry
    (status → APPLIED). The preference index is derived, never separately
    persisted. Never touches code/registry/semantics/outcomes/truth/
    conflicts/persistence/generation architecture.

    Tranche 5 (audit D12-04): authorization is bound at THIS boundary,
    not only at a surface. ``actor`` (who authorized application) is
    required and recorded; an ACCEPTED verdict older than
    ACCEPTED_TTL_DAYS (or future-dated) is expired and must be
    re-gated; supporting evidence that has vanished since the gate
    refuses application and returns the proposal to PROPOSED for
    re-gating. Counter-evidence is re-scanned from the ledger at
    apply time too: opposition that arrived after the gate and now
    matches or beats the supporting tally refuses application the
    same way — an ACCEPTED receipt never outruns current truth.

    Tranche 24 (former-repo PR 569 HOLD): the re-derived supporting tally is
    also floored at MIN_EVIDENCE at apply. Re-deriving without
    flooring let a legacy ACCEPTED proposal (kid bearing in 1 of 3
    supporting outcomes, or quarantined in all 3, counter=0) apply
    and credit the stored list length. Now support below the floor
    refuses and returns to PROPOSED for re-gating, distinctness is
    by record outcome_id, and the stored receipt carries the
    re-derived supporting set the preference index credits.
    """
    try:
        pid = int(proposal_id)
    except (TypeError, ValueError):
        return {"ok": False, "applied": False, "reason": "unknown_proposal"}
    actor_name = str(actor).strip() if actor is not None else ""
    if not actor_name:
        return {"ok": False, "applied": False, "reason": "actor_required"}
    for e in _learn_entries(program):
        if e.gen == pid:
            m = e.meta or {}
            if m.get("status") != "ACCEPTED":
                return {"ok": False, "applied": False,
                        "reason": f"not_accepted (status={m.get('status')})"}
            if _gate_expired(m):
                return {"ok": False, "applied": False,
                        "reason": "gate_expired",
                        "detail": "ACCEPTED verdict expired; re-run "
                                  "learn gate against current evidence"}
            from .outcome_ledger import get_outcome
            supporting = ((m.get("evidence") or {}).get("supporting")
                          or (m.get("evidence") or {}).get("outcome_ids")
                          or [])
            if any(get_outcome(program, oid) is None
                   for oid in _distinct_ids(supporting)):
                m["status"] = "PROPOSED"
                m["reason"] = "evidence_vanished"
                return {"ok": False, "applied": False,
                        "reason": "evidence_vanished",
                        "detail": "supporting outcome(s) no longer "
                                  "exist; proposal returned to PROPOSED "
                                  "for re-gating"}
            kind = m.get("proposal_kind")
            dell = m.get("dell")
            if kind not in KIND_RESULT or not isinstance(dell, int):
                # Support cannot be re-derived for an unrecognised
                # kind/dell (legacy or tampered ACCEPTED): the floor
                # below is unproven, so application refuses rather
                # than falling through to APPLIED unchecked.
                m["status"] = "PROPOSED"
                m["reason"] = "evidence_mismatch"
                return {"ok": False, "applied": False,
                        "reason": "evidence_mismatch",
                        "detail": "proposal kind/dell cannot be "
                                  "re-derived against current "
                                  "evidence; proposal returned to "
                                  "PROPOSED for re-gating"}
            kid = m.get("knowledge_id")
            want = KIND_RESULT[kind]
            # Supporting set re-derived from the records, so a legacy
            # evidence list carrying counter IDs (or one outcome
            # aliased under several keys) cannot inflate it.
            # Distinctness is by record outcome_id (Tranche 24).
            support_now: List[Any] = []
            counted: set = set()
            for oid in _distinct_ids(supporting):
                rec = get_outcome(program, oid)
                if not (rec and rec.get("dell") == dell
                        and str(rec.get("result")) == want
                        and (not kid
                             or _kid_bearing(rec, str(kid)))):
                    continue
                identity = str(rec.get("outcome_id") or oid)
                if identity in counted:
                    continue
                counted.add(identity)
                support_now.append(oid)
            n_support = len(support_now)
            counter_now = _ledger_counter_evidence(
                program, dell, kid, want)
            # Refresh the stored receipt to current truth either
            # way, so the preference index credits the re-derived
            # supporting set and the counter that actually stand
            # at apply time, never the stored list length.
            ev = dict(m.get("evidence") or {})
            ev["supporting"] = support_now
            ev["counter"] = [oid for oid, _ in counter_now]
            ev["counter_results"] = [r for _, r in counter_now]
            m["evidence"] = ev
            # Tranche 24 (former-repo PR 569 HOLD): re-derived support is FLOORED
            # at MIN_EVIDENCE. A legacy ACCEPTED verdict (gated under
            # pre-#569 rules inside its TTL) whose kid is bearing in
            # only 1 of 3 supporting outcomes — or quarantined in
            # all 3 — must not apply on counter=0; selected-but-
            # quarantined knowledge never becomes LEARNED.
            if n_support < MIN_EVIDENCE:
                m["status"] = "PROPOSED"
                m["reason"] = "evidence_mismatch"
                return {"ok": False, "applied": False,
                        "reason": "evidence_mismatch",
                        "supporting": support_now,
                        "counter": ev["counter"],
                        "detail": "re-derived supporting evidence "
                                  f"({n_support}) is below "
                                  f"MIN_EVIDENCE ({MIN_EVIDENCE}); "
                                  "proposal returned to PROPOSED "
                                  "for re-gating"}
            if len(counter_now) >= n_support:
                m["status"] = "PROPOSED"
                m["reason"] = "counter_evidence"
                return {"ok": False, "applied": False,
                        "reason": "counter_evidence",
                        "counter": ev["counter"],
                        "detail": "counter-evidence in the outcome "
                                  "ledger now matches or beats the "
                                  "supporting tally; proposal "
                                  "returned to PROPOSED for re-gating"}
            m["status"] = "APPLIED"
            m["applied_ts"] = _ts()
            m["applied_by"] = actor_name
            return {"ok": True, "applied": True, "proposal_id": pid,
                    "applied_by": actor_name}
    return {"ok": False, "applied": False, "reason": "unknown_proposal"}


# ── Preference index (M: heat honesty — separable, never collapsed) ───
def _applied_validation(program: Any, m: Dict[str, Any]):
    """D12-05: validate a restored/hand-written APPLIED entry at read
    time with the same law apply_proposal enforces at apply time.
    Returns (ok, reason, n_distinct_support). An APPLIED status alone
    is not proof: actor, parseable applied_ts, gate-scope kind/dell,
    and >=MIN_EVIDENCE distinct supporting outcomes that still exist
    and match dell/result (kid-bearing when a kid is claimed) must
    all stand, or the entry earns no credit."""
    kind = m.get("proposal_kind")
    if kind not in KIND_RESULT:
        return False, f"proposal_kind {kind!r} not in gate scope", 0
    dell = m.get("dell")
    if isinstance(dell, bool) or not isinstance(dell, int) \
            or not (1 <= dell <= 99):
        return False, f"dell {dell!r} not in gate scope 1..99", 0
    actor = m.get("applied_by")
    if not isinstance(actor, str) or not actor.strip():
        return False, "applied_by missing (no actor authorized application)", 0
    try:
        datetime.strptime(str(m.get("applied_ts")),
                          "%Y-%m-%dT%H:%M:%SZ")
    except (TypeError, ValueError):
        return False, "applied_ts missing/unparseable", 0
    kid = m.get("knowledge_id")
    want = KIND_RESULT[kind]
    records = getattr(program, "outcome_records", None) or {}
    if not isinstance(records, dict):
        records = {}
    identities: set = set()
    for oid in _distinct_ids(
            (m.get("evidence") or {}).get("supporting", [])
            or (m.get("evidence") or {}).get("outcome_ids", [])):
        rec = records.get(str(oid))
        if not isinstance(rec, dict):
            return False, f"supporting outcome {oid!r} does not exist", 0
        if rec.get("dell") != dell or str(rec.get("result")) != want:
            return False, (f"supporting outcome {oid!r} does not match "
                           f"dell/result for {kind}"), 0
        if kid and not _kid_bearing(rec, str(kid)):
            return False, (f"supporting outcome {oid!r} does not prove "
                           f"knowledge {kid!r} used"), 0
        identities.add(str(rec.get("outcome_id") or oid))
    if len(identities) < MIN_EVIDENCE:
        return False, (f"distinct supporting evidence {len(identities)} "
                       f"below MIN_EVIDENCE ({MIN_EVIDENCE})"), 0
    return True, "", len(identities)


def applied_quarantine(program: Any) -> List[Dict[str, Any]]:
    """D12-05 receipt: APPLIED entries that earn NO credit because
    validation fails, each named with its reason. Read-only; the
    ledger entry itself is never rewritten by a read."""
    out = []
    for e in _learn_entries(program):
        m = e.meta or {}
        if m.get("kind") != "learn" or m.get("status") != "APPLIED":
            continue
        ok, reason, _ = _applied_validation(program, m)
        if not ok:
            out.append({"proposal_id": e.gen,
                        "kind": m.get("proposal_kind"),
                        "dell": m.get("dell"),
                        "knowledge_id": m.get("knowledge_id"),
                        "reason": reason})
    return out


def preference_index(program: Any) -> Dict[Tuple[Any, Any], Dict[str, Any]]:
    """Derived from VALIDATED APPLIED ledger entries (D12-05).
    Separable counters: success / failure / blocked / last_seen.
    No collapsed score, no truth. Invalid APPLIED entries are
    quarantined non-crediting (see applied_quarantine)."""
    idx: Dict[Tuple[Any, Any], Dict[str, Any]] = {}
    for e in _learn_entries(program):
        m = e.meta or {}
        if m.get("kind") != "learn" or m.get("status") != "APPLIED":
            continue
        ok, _reason, n = _applied_validation(program, m)
        if not ok:
            continue
        key = (m.get("dell"), m.get("knowledge_id"))
        cell = idx.setdefault(key, {"success": 0, "failure": 0,
                                    "blocked": 0, "last_seen": ""})
        pk = m.get("proposal_kind")
        if pk == "preference":
            cell["success"] += n
        elif pk == "avoidance":
            cell["failure"] += n
        elif pk == "blocked_association":
            cell["blocked"] += n
        # Tranche 5 (D12-02): counter-evidence tallied at the gate is
        # credited to its own separable counter by actual result —
        # applied learning never reports support without its opposition.
        for result in (m.get("evidence") or {}).get("counter_results") or []:
            if result == "completed":
                cell["success"] += 1
            elif result == "failed":
                cell["failure"] += 1
            elif result == "blocked":
                cell["blocked"] += 1
        if m.get("applied_ts"):
            cell["last_seen"] = m["applied_ts"]
    return idx


def suggest_preferred(program: Any, dell: Any,
                      knowledge_ids: List[str]) -> List[str]:
    """Rank knowledge candidates by learned preference (transparent).

    Score = success − failure − blocked (documented, separable).
    No learning → original order. Ties → original order (stable).
    This is the bounded 'future selection' DBEL-I influences.
    The certified 37 selector is untouched.

    WO-5.4: If program.learning_influence is False, returns baseline
    order (identical inputs → identical outputs, no learning effect).
    """
    try:
        dell_n = int(dell)
    except (TypeError, ValueError):
        return list(knowledge_ids)
    # WO-5.4: Learning influence OFF → baseline order.
    if not getattr(program, "learning_influence", True):
        return list(knowledge_ids)
    idx = preference_index(program)

    def score(kid: str) -> int:
        c = idx.get((dell_n, kid), {})
        return int(c.get("success", 0)) - int(c.get("failure", 0)) - int(c.get("blocked", 0))

    order = {kid: i for i, kid in enumerate(knowledge_ids)}
    return sorted(knowledge_ids, key=lambda k: (-score(k), order.get(k, 0)))


def bounded_learned_score(program: Any, dell: Any,
                          knowledge_id: str) -> float:
    """ASI-I (NBD-Ω-008) / AEC-I (NBD-Ω-018): bounded learned preference score.

    Score = saturate(success − failure − blocked), derived from APPLIED
    DuoBeta learning entries only. Bounded, monotonic, sign-preserving;
    no collapsed "heat", no truth claim.

    AEC-I: replaced destructive hard clamp with monotonic saturation.
    Raw evidence ordering is preserved in the integer domain.

    WO-5.4 ADMISSION (corrected 2026-10-05): The saturated float does NOT
    guarantee strict ordering. Counterexample: f(1e9) == f(1e9+1).
    An earlier domain claim was FALSE and is WITHDRAWN.
    The suggest_preferred selector uses raw integers (not saturated floats)
    and is therefore unaffected. Ties are broken deterministically by
    raw score, then original order.

    This is an ADVISORY preference. It is NOT truth, eligibility,
    revision, dependency satisfaction, conflict resolution, disposition,
    permission, or execution authority. It may only reorder candidates
    that have already passed the hard eligibility laws; it can never
    add, remove, or resurrect a candidate.

    No learning → 0.0 (cold start: selection order exactly baseline).

    WO-5.4: If program.learning_influence is False, returns 0.0.
    """
    try:
        dell_n = int(dell)
    except (TypeError, ValueError):
        return 0.0
    # WO-5.4: Learning influence OFF → 0.0 (baseline).
    if not getattr(program, "learning_influence", True):
        return 0.0
    idx = preference_index(program)
    # Key must match preference_index exactly: (dell, knowledge_id as stored).
    # Do NOT stringify None (DBEL-I stores None for unassociated learning).
    key = (dell_n, knowledge_id)
    c = idx.get(key, {})
    raw = (int(c.get("success", 0)) - int(c.get("failure", 0))
           - int(c.get("blocked", 0)))
    return saturate_learned_score(raw)


def learning_ledger(program: Any) -> List[Dict[str, Any]]:
    """Read-only view of learning entries (for ROS-I inspection)."""
    out = []
    for e in _learn_entries(program):
        m = e.meta or {}
        row = {"proposal_id": e.gen, "kind": m.get("proposal_kind"),
               "dell": m.get("dell"), "knowledge_id": m.get("knowledge_id"),
               "status": m.get("status"), "reason": m.get("reason", ""),
               "applied_by": m.get("applied_by"),
               "detail": e.detail, "ts": e.ts}
        if m.get("status") == "APPLIED":
            ok, reason, _ = _applied_validation(program, m)
            row["applied_valid"] = ok
            if not ok:
                row["quarantine_reason"] = reason
        out.append(row)
    return out
