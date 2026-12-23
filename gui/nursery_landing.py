#!/usr/bin/env python3
"""Nursery PENDING landing for Studio English proposals.

Universal-dock law: a proposal lands PENDING in the owner's Nursery,
origin-stamped, before it is shown as runnable; confirmation is the
human's separate sovereign act and is never offered here. This module
closes the Studio divergence named in
director-reports/DOCKED_AI_STUDY_2026-12-21.md (gap 1 remainder):
the English box used to return a seed chain that lived only in the
browser, with no PENDING record, no origin stamp, no quota and no
proposal receipt.

Landing goes through the canonical propose door
(form.dock.session.GuestDock.propose) so the Studio inherits the
same law as every other guest surface, not a copy of it:

- exactly one PENDING proposal per accepted proposal act;
- origin ``mcp:<guest>:<session>`` where the guest identity is
  host-established by this server code (``studio-deterministic`` for
  the deterministic English compiler, ``studio-gemini-keeper`` for
  the docked AI seat) — never taken from request input;
- duplicate still-PENDING proposals from the same guest are
  suppressed and reported honestly (created=False);
- per-guest / total PENDING quotas refuse whole, zero mutation;
- bounds refuse whole, never truncated.

Before landing, the chain is re-validated here (real parser +
docked-AI allowlist + sovereign refusal via gui.ai_dock.check_proposal)
for BOTH sources: a deterministic translation is held to the same
execution policy as an AI proposal, so no English path can present a
sovereign or non-allowlist chain as runnable. A refused chain lands
nothing.

RUN PROPOSAL is bound to the landed record: verify_landed_proposal
re-reads the owner's Nursery and returns the seed stored on the
PENDING, origin-stamped proposal. The client-supplied seed is never
trusted for an ai_proposal execution; a mismatch, a non-PENDING
status, a foreign origin or an unknown pid refuses before any Dell
runs. Executing the chain does not confirm the proposal — it stays
PENDING for the owner's sovereign review.

Marker-is-not-auth (execute-door closure, 2026-12-22): the request
field origin="ai_proposal" is only a marker naming which door the
caller claims to use; it authorizes nothing. Authorization is the
pid-bound landed Nursery record itself — PENDING, Studio-origin-
stamped, detail seed/source/reading cross-checked against the
exact landed words shape (final line "Seed: <seed>"), kind and
chain still allowlisted and non-sovereign — with the executed
seed read back from that record. Label/reason/lifecycle_state are
display-only and not cross-checked. Any mismatch refuses whole,
zero Dells run.

Replay semantics (pinned, stamp-before-run gate fix 2026-12-22):
one execution commitment per pid. The durable executed_once stamp
is written BEFORE the chain runs (fail-closed): a pid is consumed
once execution is committed to, including executor-raise and
crash-after-stamp, so partial mutation can never be replayed.
If the stamp itself cannot be written, nothing runs and the pid
is NOT consumed (retry is legitimate; no Dell ran). Refusals
before the stamp do not consume the pid. Verify refuses a stamped
pid thereafter, including after a duplicate-suppressed re-landing
returns the same pid (the re-landing does not resurrect
runnability; saying the same English again after execution
therefore cannot re-run it — a genuinely new run, including
recovery for a consumed-but-unrun pid, needs a new proposal, e.g.
reworded English, or the owner's sovereign disposition of the
PENDING record).
"""
from __future__ import annotations

import json
import os

# Host-established guest identities (server code, never request
# input). Slug-safe per form.dock.session._GUEST_OK.
GUESTS = {
    "deterministic": "studio-deterministic",
    "gemini-keeper": "studio-gemini-keeper",
}
ORIGIN_PREFIXES = tuple("mcp:%s:" % g for g in GUESTS.values())

_REASON = ("Studio English box proposal. Lands PENDING for the "
           "owner's sovereign review; not executed by landing, "
           "not confirmed.")


def _refusal(error, kind="nursery_landing_refused"):
    return {"ok": False, "error": error, "refusal_kind": kind}


def _validate_chain(seed):
    """(parsed, '') or (None, refusal_reason). Parser + allowlist +
    sovereign refusal, identical for deterministic and AI chains."""
    if not isinstance(seed, str) or not seed.strip():
        return None, "proposal seed must be a non-empty string"
    from form.mandell.seed import parse_seed
    from gui.ai_dock import check_proposal, line_boundary_in
    # Checker HOLD H2b (2026-12-22): check the exact seed string,
    # not only the parsed form — the parser strips edge line
    # boundaries that would still ride into the landed words.
    _bad = line_boundary_in(seed)
    if _bad:
        return None, ("AI proposal refused: seed text carries a "
                      "line boundary (U+%04X); a proposal is one "
                      "reviewed line, never a forged Seed line."
                      % ord(_bad))
    parsed = parse_seed(seed)
    if not getattr(parsed, "ok", False):
        return None, ("proposal chain the parser refuses: %s"
                      % getattr(parsed, "error", seed))
    refusal = check_proposal(parsed)
    if refusal:
        return None, refusal
    return parsed, ""


def land_english_proposal(owner, english, result, source,
                          state_dir=None):
    """Land one English proposal PENDING, origin-stamped.

    Returns {"ok": True, "nursery": {pid, status, origin, created,
    disposition, guest}} or a refusal dict. On refusal nothing is
    landed and the caller must not present the chain as runnable.
    """
    if source not in GUESTS:
        return _refusal("unknown proposal source %r" % (source,),
                        "unknown_source")
    if not isinstance(english, str) or not english.strip():
        return _refusal("english must be a non-empty string")
    # Checker HOLD H2b (2026-12-22): the English rides into the
    # landed words ("English: <english>") exactly as the seed
    # does; a line boundary in it forges the displayed record
    # shape the same way. The English guard refuses these on
    # the server path — refuse at the landing door too, so no
    # caller can land a forged-shape record.
    from gui.ai_dock import line_boundary_in
    _bad = line_boundary_in(english)
    if _bad:
        return _refusal(
            "english carries a line boundary (U+%04X); the "
            "landed record is one English line and one Seed "
            "line, never a forged shape" % ord(_bad),
            "english_line_boundary_refused")
    if not isinstance(result, dict) or not result.get("ok"):
        return _refusal("only a successful translation can land")
    seed = result.get("seed")
    _parsed, refusal = _validate_chain(seed)
    if refusal:
        return _refusal(refusal, "chain_refused_before_landing")
    reading = str(result.get("reading") or "")
    # Label is a display name, not the evidence: the full English and
    # seed ride in words/detail below, refused whole over bound by
    # the propose door, never truncated.
    collapsed = " ".join(english.split())
    label = "english: " + collapsed
    if len(label) > 200:
        label = "english proposal: " + " ".join(reading.split())
    if len(label) > 200:
        label = "english proposal"
    words = "English: %s\nSeed: %s" % (english, seed)
    detail = json.dumps({"seed": seed, "reading": reading,
                         "source": source}, sort_keys=True)
    from form.dock.session import GuestDock
    try:
        dock = GuestDock(owner, GUESTS[source], state_dir=state_dir)
    except Exception as exc:
        return _refusal(
            "owner %r cannot bind a Nursery guest session: %s"
            % (owner, exc), "owner_binding_refused")
    filed = dock.propose(label, words, _REASON, detail=detail,
                         kind="design", verb="studio_english")
    if not filed.get("ok"):
        refusal = filed.get("refusal") or {}
        return _refusal(
            refusal.get("reason") or "Nursery landing refused",
            refusal.get("kind") or "nursery_landing_refused")
    if filed.get("status") != "pending":
        return _refusal(
            "proposal landed %r, not pending; reported, never "
            "dressed up" % (filed.get("status"),),
            "non_pending_landing")
    return {"ok": True, "nursery": {
        "pid": filed["pid"],
        "status": "pending",
        "origin": filed["origin"],
        "created": bool(filed.get("created")),
        "disposition": filed.get("disposition", "created"),
        "guest": GUESTS[source],
        "source": source,
    }}


def _nursery_path(owner, state_dir=None):
    if state_dir is None:
        from form.dell_matrix.nursery import owner_nursery_path
        return owner_nursery_path(owner)
    from form.persist import _safe_owner
    return os.path.join(state_dir,
                        "nursery_%s.json" % _safe_owner(owner))


def verify_landed_proposal(owner, pid, state_dir=None):
    """Resolve a RUN PROPOSAL pid to its landed seed, or refuse.

    The proposal must exist in the owner's Nursery, still be
    PENDING, carry a Studio English origin stamp, and its stored
    chain must still pass parser + allowlist + sovereign refusal.
    Returns {"ok": True, "seed":..., "pid":..., "origin":...}.
    """
    if not isinstance(pid, str) or not pid.strip():
        return _refusal("ai_proposal execution requires the landed "
                        "Nursery proposal id (pid)",
                        "pid_required")
    from form.dell_matrix.nursery import Nursery
    try:
        nursery = Nursery.load(_nursery_path(owner, state_dir),
                               owner=owner)
    except Exception as exc:
        return _refusal("Nursery state refused typed; nothing ran: "
                        "%s: %s" % (type(exc).__name__, exc),
                        "state_unreadable")
    prop = nursery.proposals.get(pid)
    if prop is None:
        return _refusal("no Nursery proposal %r for this owner; "
                        "nothing ran" % pid, "unknown_pid")
    if prop.status != "pending":
        return _refusal("Nursery proposal %r is %s, not PENDING; "
                        "nothing ran" % (pid, prop.status),
                        "non_pending_proposal")
    if not str(prop.origin).startswith(ORIGIN_PREFIXES):
        return _refusal("Nursery proposal %r origin %r is not a "
                        "Studio English proposal; nothing ran"
                        % (pid, prop.origin), "foreign_origin")
    # detail cross-checks: the landed record must be internally
    # consistent, so a tampered detail.seed (or a planted record
    # wearing a Studio origin) refuses instead of running.
    try:
        detail = json.loads(prop.detail or "{}")
    except ValueError:
        detail = None
    if not isinstance(detail, dict):
        return _refusal("Nursery proposal %r detail is not a JSON "
                        "object; nothing ran" % pid,
                        "detail_mismatch")
    if detail.get("executed_once"):
        return _refusal("Nursery proposal %r was already executed "
                        "once; replay refused, nothing ran" % pid,
                        "pid_already_executed")
    seed = detail.get("seed")
    source = detail.get("source")
    if source not in GUESTS:
        return _refusal("Nursery proposal %r detail source %r is "
                        "not a Studio English source; nothing ran"
                        % (pid, source), "detail_mismatch")
    if not str(prop.origin).startswith("mcp:%s:" % GUESTS[source]):
        return _refusal("Nursery proposal %r origin %r does not "
                        "match its detail source %r; nothing ran"
                        % (pid, prop.origin, source),
                        "detail_mismatch")
    if prop.kind != "design":
        return _refusal("Nursery proposal %r kind %r is not the "
                        "Studio English kind; nothing ran"
                        % (pid, prop.kind), "detail_mismatch")
    if not isinstance(detail.get("reading"), str):
        return _refusal("Nursery proposal %r detail reading is "
                        "not a string; nothing ran" % pid,
                        "detail_mismatch")
    # Exact landed shape, not substring: words is exactly
    # "English: <english>\nSeed: <seed>" (English with a newline
    # is refused at intake), so an English portion that merely
    # contains a forged "Seed: ..." line cannot pass while the
    # final Seed line differs.
    lines = (prop.words or "").split("\n")
    if not isinstance(seed, str) or len(lines) != 2 \
            or lines[-1] != "Seed: " + seed \
            or not lines[0].startswith("English: "):
        return _refusal("Nursery proposal %r detail seed does not "
                        "match its landed words; nothing ran" % pid,
                        "detail_mismatch")
    _parsed, refusal = _validate_chain(seed)
    if refusal:
        return _refusal(refusal, "landed_chain_refused")
    return {"ok": True, "seed": seed, "pid": pid,
            "origin": prop.origin, "status": prop.status,
            "source": source}


def mark_proposal_executed(owner, pid, state_dir=None):
    """Stamp executed_once into the landed record's detail (the
    durable half of the replay pin), BEFORE the chain runs
    (stamp-before-run, fail-closed). Returns '' on success or a
    refusal reason; on refusal the caller must not run anything
    and the pid stays unconsumed.

    The load-modify-save runs inside file_transaction_lock on the
    Nursery store — the same lock GuestDock.propose holds — so
    the stamp is atomic against a concurrent landing even for
    non-server callers (same-thread re-entrant when the server
    already holds it). Inside the lock the record is re-verified:
    still PENDING and not already executed_once, else refusal."""
    from form.dell_matrix.nursery import Nursery
    from form.owner_state_lock import file_transaction_lock
    path = _nursery_path(owner, state_dir)
    try:
        with file_transaction_lock(path):
            nursery = Nursery.load(path, owner=owner)
            prop = nursery.proposals.get(pid)
            if prop is None:
                return "executed marker: proposal %r not found" % pid
            if prop.status != "pending":
                return ("executed marker: proposal %r is %s, not "
                        "PENDING" % (pid, prop.status))
            detail = json.loads(prop.detail or "{}")
            if not isinstance(detail, dict):
                return "executed marker: detail not a JSON object"
            if detail.get("executed_once"):
                return ("executed marker: proposal %r already "
                        "executed once" % pid)
            detail["executed_once"] = True
            prop.detail = json.dumps(detail, sort_keys=True)
            nursery.save()
    except Exception as exc:
        return ("executed marker write refused: %s: %s"
                % (type(exc).__name__, exc))
    return ""


def refresh_cached_program(program, owner):
    """Reload disk Nursery truth into a cached Program after a
    landing wrote through a separate Nursery instance (the
    form.dock.execute._refresh_nursery precedent, ARGUS-13).
    Returns '' on success or a refusal reason; on refusal the
    cached program is left untouched."""
    if program is None:
        return ""
    from form.dell_matrix.nursery import Nursery, owner_nursery_path
    try:
        fresh = Nursery.load(owner_nursery_path(owner), owner=owner)
    except Exception as exc:
        return ("nursery refresh refused: %s: %s"
                % (type(exc).__name__, exc))
    program.nursery = fresh
    growth = getattr(program, "growth", None)
    if growth is not None:
        growth.nursery = fresh
    return ""
