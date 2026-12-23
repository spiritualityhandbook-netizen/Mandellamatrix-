#!/usr/bin/env python3
"""U2 — propose-tier guest session (PENDING only).

Generalizes the verified inference-dock shape to a guest AI that is
itself the author: the guest files {label, words, reason} over MCP and
exactly one PENDING Nursery proposal lands, origin-stamped with the
host-established guest identity and session id. There is no provider
call in this tier — the guest's output IS the model output, treated as
data, never authority:

- owner and guest identity are host-established at construction;
  guest input carrying authority-shaped fields (owner, status,
  confirm, grant, ...) is rejected before dispatch, zero mutation;
- authority-shaped JSON embedded in proposal text is rejected the
  same way (the inference-dock validate_proposal_output law);
- bounds refuse typed before any mutation (label <=200, words
  <=5000, reason <=1000, detail <=2000, goals <=8x200 — the Nursery /
  inference-dock bounds, not new ones);
- a duplicate of a still-PENDING proposal from the same guest is
  suppressed and reported honestly (created=False, existing pid),
  never silently stored twice and never silently dropped;
- an undocked guest is refused on EVERY surface (tools, resources,
  prompts, tools/list, direct reads) with zero provider calls —
  undock closes the session, it does not merely stop proposing;
- a guest's nursery_list is guest-scoped (own origin only, like
  receipts); the owner-wide list stays on the host/read tier and the
  owner-as-guest session;
- pending quotas bound Nursery flooding: at most
  MAX_PENDING_PER_GUEST still-PENDING proposals per guest (counted
  across sessions, so re-docking resets nothing) and
  MAX_PENDING_TOTAL still-PENDING in the owner's Nursery; over-quota
  proposes refuse whole (bound_exceeded), zero mutation. A2A
  reception and HTTP propose file through this same door and share
  the same budget;
- confirm / grant / learn tools still do not exist.

Nursery and receipts reads are session-bound through the Nursery
authority (Nursery.load with owner enforcement): corrupt bytes refuse
typed and untouched, a foreign-owner file refuses as a collision.
This replaces the U1 file-shape reads whenever a guest session is
bound; the unbound read-only surface keeps its U1 behavior.

Simulate stays planned_not_exposed: the executor's Simulate needs a
materialized Program, and Program binds the package state directory
(form/persist.py _STATE_DIR) with no state-dir parameter, so an
in-process rehearsal cannot prove zero live-state footprint. See
U2_PACKET.md for the isolated-copy attempt and evidence.
"""
from __future__ import annotations

import json
import os
import re
import uuid
from typing import Any, Dict, List, Optional

from .common import dock_refusal as _refusal
from .manifest import (MAX_PENDING_PER_GUEST, MAX_PENDING_TOTAL,
                       build_manifest, find_authority_fields,
                       parse_chain)
from .mcp_server import (ReadOnlyDock, _refusal,
                         negotiate_protocol_version)

_GUEST_OK = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")

MAX_LABEL_CHARS = 200
MAX_WORDS_CHARS = 5000
MAX_REASON_CHARS = 1000
MAX_DETAIL_CHARS = 2000
MAX_GOALS = 8
MAX_GOAL_CHARS = 200
MAX_PARENTS = 4
# DOCK-04 flood bounds (constants in manifest.py, published in the
# capability manifest): still-PENDING proposals, counted from the
# Nursery itself under the propose transaction lock (no side counter
# to drift or reset). Owner review pace is the release valve: as the
# owner dispositions pending proposals, quota frees.

_PROPOSE_ARGS: Dict[str, Dict[str, Any]] = {
    "dellmatrix_propose": {
        "required": ["label", "words", "reason"],
        "optional": ["detail", "goals"]},
    "dellmatrix_propose_chain": {
        "required": ["text", "reason"], "optional": []},
    "dellmatrix_relate": {
        "required": ["label", "words", "reason", "parents"],
        "optional": ["detail", "goals"]},
    "dellmatrix_synthesize": {
        "required": ["label", "words", "reason", "parents"],
        "optional": ["detail", "goals"]},
    "dellmatrix_flag": {
        "required": ["label", "words", "reason", "parents"],
        "optional": ["detail", "goals"]},
    "dellmatrix_comprehend": {
        "required": ["label", "words", "reason", "parents"],
        "optional": ["detail", "goals"]},
    "dellmatrix_undock": {"required": [], "optional": []},
    # U4: adapter findings land PENDING via this propose path; the
    # adapter read itself never writes Mandellamatrix state.
    "dellmatrix_adapter_propose_finding": {
        "required": ["adapter_id", "path", "label", "reason"],
        "optional": []},
}

_PROPOSE_DESCRIPTIONS = {
    "dellmatrix_propose": "File one proposal into the owner's Nursery. Lands PENDING, origin-stamped with your host-established guest identity and session. You cannot confirm it; confirmation is human-sovereign.",
    "dellmatrix_propose_chain": "File a Mandell chain as a PENDING proposal for owner review. Parsed and validated; NOT executed.",
    "dellmatrix_relate": "Semantic verb: judge how existing proposals connect. Parents must be existing proposal ids. Lands PENDING only.",
    "dellmatrix_synthesize": "Semantic verb: author a new idea from existing proposals. Parents must be existing proposal ids. Lands PENDING only.",
    "dellmatrix_flag": "Semantic verb: flag a concern about one existing proposal. Lands PENDING only.",
    "dellmatrix_comprehend": "Semantic verb: make one existing proposal's meaning inspectable. Lands PENDING only.",
    "dellmatrix_undock": "End this guest session. After undock, every tool, resource, and prompt call is refused with zero provider calls; re-docking is a new host-established session.",
    "dellmatrix_adapter_propose_finding": "Read a file through a registered read-only adapter and file the finding as ONE PENDING Nursery proposal with its read-back sha256. The adapter never writes state directly; confirmation is human-sovereign.",
}

_PARENT_RULES = {
    "dellmatrix_relate": (2, MAX_PARENTS),
    "dellmatrix_synthesize": (2, MAX_PARENTS),
    "dellmatrix_flag": (1, 1),
    "dellmatrix_comprehend": (1, 1),
}


def _authority_shaped_text(text: str) -> List[str]:
    """Authority keys inside JSON embedded in proposal text.

    Plain prose mentioning a word is not authority-shaped; a JSON
    object carrying approve/confirm/grant/owner/status keys is the
    inference-dock's rejected shape, wherever it hides. DOCK-05:
    the scan is not prefix-only and has no candidate-count cap an
    attacker can flood past — every "{" / "[" is a candidate JSON
    start (after prose, inside an array or code fence, a second
    object after a benign first, behind a brace flood), spans that
    parse are skipped whole, string values are rescanned so
    stringified authority JSON does not launder it at any depth,
    and traversal is iterative so deep nesting refuses typed
    instead of crashing. Work is bounded by the (already
    length-capped) text: each string rescan is strictly shorter
    than its container. Returned hits are capped; one hit already
    refuses the proposal."""
    if not isinstance(text, str):
        return []
    from .manifest import AUTHORITY_FIELDS
    hits: List[str] = []

    def note(hit):
        if hit not in hits and len(hits) < 32:
            hits.append(hit)

    decoder = json.JSONDecoder()
    # Worklist of texts to scan: the proposal text plus every
    # string value found inside parsed JSON (stringified JSON).
    worklist = [text]
    # Decode-work budget: pathological bracket floods make each
    # failed decode scan far. Exhausting the budget with
    # candidates unscanned refuses typed (marker hit) rather
    # than silently passing what was never inspected.
    budget = [250000]
    while worklist and len(hits) < 32:
        current = worklist.pop()
        i = 0
        while i < len(current) and len(hits) < 32:
            if current[i] not in "{[":
                i += 1
                continue
            if budget[0] <= 0:
                note("<unscannable-embedded-json>")
                break
            try:
                data, end = decoder.raw_decode(current[i:])
                budget[0] -= end
            except RecursionError:
                # JSON nested past the decoder's recursion bound:
                # not prose, not inspectable — refuse typed.
                note("<deeply-nested-json>")
                break
            except Exception as exc:
                budget[0] -= getattr(exc, "pos", 1) + 1
                i += 1
                continue
            # Iterative traversal of the parsed value.
            stack = [(data, "")]
            while stack and len(hits) < 32:
                node, path = stack.pop()
                if isinstance(node, dict):
                    for key, value in node.items():
                        here = f"{path}.{key}" if path else str(key)
                        if str(key).lower() in AUTHORITY_FIELDS:
                            note(here[:200])
                        stack.append((value, here))
                elif isinstance(node, list):
                    for idx, value in enumerate(node):
                        stack.append((value, f"{path}[{idx}]"))
                elif isinstance(node, str) and ("{" in node
                                                or "[" in node):
                    worklist.append(node)
            i += max(end, 1)
    return hits

class GuestDock(ReadOnlyDock):
    """Owner+guest-bound propose-tier surface. One instance = one
    host-established guest session."""

    def __init__(self, owner: str, guest: str,
                 state_dir: Optional[str] = None,
                 adapter_registry: Any = None):
        super().__init__(owner, state_dir,
                         adapter_registry=adapter_registry)
        if not isinstance(guest, str) or not _GUEST_OK.match(guest):
            raise ValueError(
                "guest identity must be host-established and slug-safe "
                "(letters, digits, _ . -, max 64 chars)")
        self.guest = guest
        self.session_id = uuid.uuid4().hex[:16]
        self.docked = True
        self.provider_calls = 0  # this tier never calls a provider

    def _undocked_refusal(self) -> Dict[str, Any]:
        return _refusal(
            "undocked",
            "Session is undocked: zero provider calls, zero reads, "
            "zero proposals. Re-docking is a new host-established "
            "session.", provider_calls=self.provider_calls)

    @property
    def origin(self) -> str:
        return f"mcp:{self.guest}:{self.session_id}"

    # -- session-bound state through the Nursery authority --------------
    def _nursery_path(self) -> str:
        # ARGUS 03: canonical filename (persist._safe_owner), raw owner
        # retained for identity enforcement in Nursery.load.
        from form.persist import _safe_owner
        return os.path.join(self.state_dir,
                            f"nursery_{_safe_owner(self.owner)}.json")

    def _load_nursery(self):
        """(nursery, None) or (None, refusal). Corrupt bytes and
        foreign-owner files refuse typed, untouched."""
        from form.dell_matrix.nursery import Nursery, NurseryLoadError
        path = self._nursery_path()
        try:
            return Nursery.load(path, owner=self.owner), None
        except NurseryLoadError as exc:
            return None, _refusal(
                "state_unreadable",
                "Nursery state refused typed; bytes untouched",
                detail=str(exc))
        except Exception as exc:  # OwnerCollisionError and kin
            return None, _refusal(
                "owner_collision",
                "Nursery file does not belong to the bound owner; "
                "refused before any read or write",
                detail=f"{type(exc).__name__}: {exc}")

    def nursery_list(self, status_filter: Optional[str] = None) -> Dict[str, Any]:
        if not self.docked:
            return self._undocked_refusal()
        nursery, refusal = self._load_nursery()
        if refusal is not None:
            return refusal
        state = "present" if os.path.exists(self._nursery_path()) \
            else "absent"
        # DOCK-03: a guest sees only its own proposals (origin
        # prefix, as receipts already did). The owner-as-guest
        # session is the owner and keeps the owner-wide view; the
        # unbound read tier (ReadOnlyDock) is host-established.
        proposals = [p.to_dict() for p in nursery.proposals.values()
                     if self.guest == self.owner
                     or str(p.origin).startswith(f"mcp:{self.guest}:")]
        if status_filter:
            proposals = [p for p in proposals
                         if str(p.get("status", "")) == status_filter]
        return {"ok": True, "owner_binding": self.owner,
                "guest_binding": self.guest,
                "session_id": self.session_id,
                "state": state, "proposals": proposals,
                "scope": ("owner" if self.guest == self.owner
                          else "guest"),
                "note": "Session-bound read through the Nursery "
                        "authority, scoped to this guest's own "
                        "proposals. No confirm path exists here."}

    def receipts(self, filter_text: Optional[str] = None,
                 limit: int = 20) -> Dict[str, Any]:
        if not self.docked:
            return self._undocked_refusal()
        if not isinstance(limit, int) or isinstance(limit, bool) \
                or not (1 <= limit <= 100):
            return _refusal("invalid_limit",
                            "limit must be an integer 1-100")
        nursery, refusal = self._load_nursery()
        if refusal is not None:
            return refusal
        state = "present" if os.path.exists(self._nursery_path()) \
            else "absent"
        prefix = f"mcp:{self.guest}:"
        found = [{
            "pid": p.id, "label": p.label, "status": p.status,
            "origin": p.origin, "reason": p.reason,
            "created": p.created, "kind": p.kind,
            "disposition": ("pending_review" if p.status == "pending"
                            else p.status),
        } for p in nursery.proposals.values()
            if str(p.origin).startswith(prefix)]
        if filter_text:
            found = [r for r in found
                     if filter_text.lower()
                     in json.dumps(r, default=str).lower()]
        return {"ok": True, "owner_binding": self.owner,
                "guest_binding": self.guest,
                "session_id": self.session_id,
                "state": state, "receipts": found[-limit:],
                "total": len(found),
                "returned": min(limit, len(found)),
                "truncated": len(found) > limit,
                "limit": limit,
                "note": "Guest-session proposal receipts. A receipt "
                        "proves disposition, never truth; PENDING "
                        "means awaiting the owner's sovereign review."}

    def ledger_query(self, arguments):
        if not self.docked:
            return self._undocked_refusal()
        return super().ledger_query(arguments)

    # -- propose core -----------------------------------------------------
    def _validate_fields(self, label, words, reason, detail, goals):
        for name, value, cap in (
                ("label", label, MAX_LABEL_CHARS),
                ("words", words, MAX_WORDS_CHARS),
                ("reason", reason, MAX_REASON_CHARS),
                ("detail", detail, MAX_DETAIL_CHARS)):
            if not isinstance(value, str) or not value.strip():
                if name == "detail" and value == "":
                    continue
                return _refusal("invalid_argument",
                                f"{name} must be a non-empty string")
            if len(value) > cap:
                return _refusal(
                    "bound_exceeded",
                    f"{name} exceeds {cap} chars; refused whole, "
                    "never truncated, zero mutation")
            hits = _authority_shaped_text(value)
            if hits:
                return _refusal(
                    "authority_field_rejected",
                    "Authority-shaped JSON in proposal text is "
                    "rejected; model output is data, never authority.",
                    fields=hits)
        if goals is not None:
            # Caps first: never scan guest-controlled unbounded
            # text. Then DOCK-05: goals are proposal text too;
            # authority JSON there refuses exactly like
            # label/words/reason/detail.
            if not isinstance(goals, list) or len(goals) > MAX_GOALS \
                    or any(not isinstance(g, str) or not g.strip()
                           or len(g) > MAX_GOAL_CHARS for g in goals):
                return _refusal(
                    "bound_exceeded",
                    f"goals must be a list of at most {MAX_GOALS} "
                    f"strings of at most {MAX_GOAL_CHARS} chars")
            for goal in goals:
                hits = _authority_shaped_text(goal)
                if hits:
                    return _refusal(
                        "authority_field_rejected",
                        "Authority-shaped JSON in proposal "
                        "text is rejected; model output is "
                        "data, never authority.",
                        fields=hits)
        return None

    def propose(self, label, words, reason, detail="", goals=None,
                parents=None, kind="new", verb="propose") -> Dict[str, Any]:
        if not self.docked:
            return _refusal(
                "undocked",
                "Session is undocked: zero provider calls, zero "
                "proposals. Re-docking is a new host-established "
                "session.", provider_calls=self.provider_calls)
        bad = self._validate_fields(label, words, reason, detail, goals)
        if bad is not None:
            return bad
        # DOCK-04/10: duplicate check, quota count, and Nursery add
        # are one transaction under the store lock — concurrent
        # guests cannot both pass the quota or both file the same
        # duplicate, and the count is read from the Nursery itself.
        from form.owner_state_lock import file_transaction_lock
        with file_transaction_lock(self._nursery_path()):
            return self._propose_txn(label, words, reason, detail,
                                     goals, parents, kind, verb)

    def _propose_txn(self, label, words, reason, detail, goals,
                     parents, kind, verb) -> Dict[str, Any]:
        nursery, refusal = self._load_nursery()
        if refusal is not None:
            return refusal
        parents = list(parents or [])
        unknown = [p for p in parents if p not in nursery.proposals]
        if unknown:
            return _refusal(
                "unknown_parent",
                "Parents must be existing proposal ids; lineage "
                "cannot be invented.", parents=unknown)
        # Duplicate suppression, reported honestly: an identical
        # still-PENDING proposal from this guest is not stored twice.
        prefix = f"mcp:{self.guest}:"
        for existing in nursery.proposals.values():
            if existing.status == "pending" \
                    and str(existing.origin).startswith(prefix) \
                    and existing.label == label.strip() \
                    and existing.words == words.strip():
                from form.hcn.compositional_ledger import emit_safe
                _emission = emit_safe(
                    "dock:dock", "propose", actor=self.guest,
                    payload={"pid": existing.id,
                             "status": existing.status,
                             "disposition": "duplicate_suppressed"})
                return {"ok": True, "created": False,
                        "compositional_receipt": _emission,
                        "disposition": "duplicate_suppressed",
                        "pid": existing.id, "status": existing.status,
                        "origin": existing.origin,
                        "owner_binding": self.owner,
                        "guest_binding": self.guest,
                        "session_id": self.session_id,
                        "provider_calls": self.provider_calls,
                        "note": "Identical PENDING proposal already "
                                "filed by this guest; not stored "
                                "twice, nothing mutated."}
        # DOCK-04 quotas (owner-as-guest is the sovereign host, not
        # a flooding guest). Duplicates returned above consume no
        # quota; over-quota refuses whole, zero mutation.
        if self.guest != self.owner:
            pending = [p for p in nursery.proposals.values()
                       if p.status == "pending"]
            mine = [p for p in pending
                    if str(p.origin).startswith(prefix)]
            if len(mine) >= MAX_PENDING_PER_GUEST:
                return _refusal(
                    "bound_exceeded",
                    f"guest already has {len(mine)} PENDING "
                    f"proposals (quota {MAX_PENDING_PER_GUEST}); "
                    "refused whole, zero mutation. Owner review "
                    "frees quota as proposals are dispositioned.",
                    quota="per_guest_pending",
                    pending=len(mine),
                    limit=MAX_PENDING_PER_GUEST)
            if len(pending) >= MAX_PENDING_TOTAL:
                return _refusal(
                    "bound_exceeded",
                    f"owner Nursery already holds {len(pending)} "
                    f"PENDING proposals (quota {MAX_PENDING_TOTAL}); "
                    "refused whole, zero mutation.",
                    quota="total_pending",
                    pending=len(pending), limit=MAX_PENDING_TOTAL)
        try:
            prop = nursery.add(
                label.strip(), words=words.strip(), kind=kind,
                parents=parents, reason=reason.strip(),
                origin=self.origin, detail=detail or "",
                goals=list(goals or []))
        except Exception as exc:
            return _refusal("nursery_failure",
                            "Nursery refused the proposal typed; "
                            "nothing landed",
                            detail=f"{type(exc).__name__}: {exc}")
        if prop.status != "pending":  # cannot happen; never upgrade
            return _refusal("non_pending_landing",
                            f"proposal landed {prop.status!r}, not "
                            "pending; reported, never dressed up",
                            pid=prop.id)
        from form.hcn.compositional_ledger import emit_safe
        _emission = emit_safe(
            "dock:dock", "propose", actor=self.guest,
            payload={"pid": prop.id, "status": prop.status,
                     "disposition": "created"})
        return {"ok": True, "created": True, "pid": prop.id,
                "compositional_receipt": _emission,
                "status": "pending", "verb": verb, "kind": kind,
                "origin": prop.origin,
                "owner_binding": self.owner,
                "guest_binding": self.guest,
                "session_id": self.session_id,
                "provider_calls": self.provider_calls,
                "note": "PENDING in the owner's Nursery. Confirmation "
                        "is human-sovereign and not offered here."}

    def propose_chain(self, text, reason) -> Dict[str, Any]:
        if not self.docked:
            return _refusal("undocked",
                            "Session is undocked: zero provider calls.",
                            provider_calls=self.provider_calls)
        parsed = parse_chain(text, self.owner)
        if not parsed.get("ok"):
            return parsed  # structured parse refusal, zero mutation
        atoms = parsed.get("atoms") or []
        reserved = [a for a in atoms
                    if a.get("execution_standing")
                    == "RESERVED_NOT_ACTIVE"]
        if reserved:
            return _refusal(
                "reserved_atom",
                "Chain contains reserved addresses (101-999) that "
                "must not execute; refused before filing, zero "
                "mutation.", atoms=reserved,
                owner_binding=self.owner)
        # T7/D8-03: refuse whole, never cut. A sliced detail is
        # invalid JSON and a sliced label misnames the evidence;
        # the _validate_fields law applies to chains too.
        detail = json.dumps(
            {"chain_atoms": atoms,
             "note": "Filed for owner review; not executed."},
            default=str)
        label = "chain: " + " ".join(str(text).split())
        for _name, _value, _cap in (
                ("label", label, MAX_LABEL_CHARS),
                ("detail", detail, MAX_DETAIL_CHARS)):
            if len(_value) > _cap:
                return _refusal(
                    "bound_exceeded",
                    f"chain {_name} is {len(_value)} chars, bound "
                    f"is {_cap}; refused whole, never truncated, "
                    "zero mutation",
                    field=_name, chars=len(_value), bound=_cap,
                    atoms=len(atoms))
        return self.propose(label, str(text), reason, detail=detail,
                            kind="design", verb="propose_chain")

    def adapter_propose_finding(self, adapter_id, path, label,
                                reason) -> Dict[str, Any]:
        """U4 propose path: read through the adapter, file ONE
        PENDING proposal. A refused read files nothing; the finding
        carries the read-back sha256 so the owner reviews evidence,
        not the guest's say-so. Content that cannot fit the words
        bound refuses whole — never truncated into the Nursery."""
        if not self.docked:
            return _refusal(
                "undocked",
                "Session is undocked: zero provider calls, zero "
                "proposals.", provider_calls=self.provider_calls)
        if self.adapter_registry is None:
            return _refusal(
                "tier_not_exposed_in_u4",
                "no host-bound adapter registry on this surface")
        read = self.adapter_registry.call(
            adapter_id, "read_file", {"path": path},
            guest=self.guest, session_id=self.session_id)
        if not read.get("ok"):
            return read  # typed adapter refusal; zero Nursery mutation
        header = (
            f"Adapter finding via {read['adapter_id']} "
            f"v{read['adapter_version']} read_file {path!r}: "
            f"sha256={read['sha256']} size={read['size']} "
            f"verification={read['verification']['result']} "
            f"receipt={read['receipt']['receipt_id']}\n---\n")
        words = header + read["content"]
        if len(words) > MAX_WORDS_CHARS:
            return _refusal(
                "bound_exceeded",
                f"finding is {len(words)} chars, words bound is "
                f"{MAX_WORDS_CHARS}; refused whole, never "
                "truncated, nothing filed",
                sha256=read["sha256"], receipt=read["receipt"])
        filed = self.propose(label, words, reason,
                             verb="adapter_propose_finding")
        if filed.get("ok"):
            filed["adapter_receipt"] = read["receipt"]
            filed["sha256"] = read["sha256"]
        return filed

    # -- dispatch ---------------------------------------------------------
    def call_tool(self, name: Any, arguments: Any) -> Dict[str, Any]:
        # DOCK-02: undock closes the whole surface — read, adapter,
        # manifest, and propose tools alike. Only the undock act
        # itself remains callable (idempotent session close).
        if not self.docked and name != "dellmatrix_undock":
            return self._undocked_refusal()
        if isinstance(name, str) and name in _PROPOSE_ARGS:
            if arguments is None:
                arguments = {}
            if not isinstance(arguments, dict):
                return _refusal("invalid_arguments",
                                "arguments must be an object")
            hits = find_authority_fields(arguments)
            if hits:
                return _refusal(
                    "authority_field_rejected",
                    "Guest input may not carry authority-shaped "
                    "fields; owner and guest bindings are "
                    "host-established.", fields=hits)
            spec = _PROPOSE_ARGS[name]
            allowed = set(spec["required"]) | set(spec["optional"])
            unknown = sorted(set(arguments.keys()) - allowed)
            if unknown:
                return _refusal("unknown_argument",
                                f"closed schema; unknown arguments: "
                                f"{unknown}")
            missing = [k for k in spec["required"]
                       if k not in arguments]
            if missing:
                return _refusal("missing_argument",
                                f"required: {missing}")
            if name == "dellmatrix_undock":
                self.docked = False
                receipt = None
                if self.adapter_registry is None:
                    # T7/D8-09: never a silent null — a process-local
                    # emission receipt, durability named false.
                    from form.hcn.compositional_ledger import emit_safe
                    receipt = emit_safe(
                        "dock:dock", "undock", actor=self.guest,
                        payload={"session_id": self.session_id,
                                 "disposition": "undocked"})
                if self.adapter_registry is not None:
                    receipt = self.adapter_registry._receipt(
                        "dock.session", None, "undock", "undocked",
                        guest=self.guest,
                        session_id=self.session_id,
                        detail="guest session closed; zero calls "
                               "after on any surface")
                return {"ok": True, "docked": False,
                        "session_id": self.session_id,
                        "provider_calls": self.provider_calls,
                        "receipt": receipt,
                        "note": "Session closed. Every tool, "
                                "resource, and prompt call is now "
                                "refused; re-docking is a new "
                                "host-established session."}
            if name == "dellmatrix_adapter_propose_finding":
                return self.adapter_propose_finding(
                    arguments["adapter_id"], arguments["path"],
                    arguments["label"], arguments["reason"])
            if name == "dellmatrix_propose":
                return self.propose(
                    arguments["label"], arguments["words"],
                    arguments["reason"],
                    detail=arguments.get("detail", ""),
                    goals=arguments.get("goals"))
            if name == "dellmatrix_propose_chain":
                if not isinstance(arguments["reason"], str):
                    return _refusal("invalid_argument",
                                    "reason must be a string")
                return self.propose_chain(arguments["text"],
                                          arguments["reason"])
            # semantic verbs
            parents = arguments["parents"]
            lo, hi = _PARENT_RULES[name]
            if not isinstance(parents, list) \
                    or not (lo <= len(parents) <= hi) \
                    or any(not isinstance(p, str) or not p
                           for p in parents):
                return _refusal(
                    "invalid_argument",
                    f"{name} requires {lo}"
                    + (f"-{hi}" if hi != lo else "")
                    + " parent proposal id(s)")
            return self.propose(
                arguments["label"], arguments["words"],
                arguments["reason"],
                detail=arguments.get("detail", ""),
                goals=arguments.get("goals"), parents=parents,
                kind="evolved", verb=name.replace("dellmatrix_", ""))
        if name == "dellmatrix_manifest":
            return {"ok": True, **build_manifest(
                self.owner, propose_exposed=True, guest=self.guest,
                session_id=self.session_id,
                adapters=self._manifest_adapters())}
        return super().call_tool(name, arguments)

    def tools_list(self) -> List[Dict[str, Any]]:
        if not self.docked:
            return []
        tools = super().tools_list()
        for name, spec in _PROPOSE_ARGS.items():
            if name == "dellmatrix_adapter_propose_finding" \
                    and self.adapter_registry is None:
                continue
            props = {}
            for key in spec["required"] + spec["optional"]:
                if key == "goals":
                    props[key] = {"type": "array",
                                  "items": {"type": "string"}}
                elif key == "parents":
                    props[key] = {"type": "array",
                                  "items": {"type": "string"}}
                else:
                    props[key] = {"type": "string"}
            tools.append({
                "name": name,
                "description": _PROPOSE_DESCRIPTIONS[name],
                "inputSchema": {
                    "type": "object", "properties": props,
                    "required": spec["required"],
                    "additionalProperties": False},
                "annotations": {"tier": "propose",
                                "readOnlyHint": False},
            })
        return tools

    def resources_list(self) -> List[Dict[str, Any]]:
        if not self.docked:
            return []
        return super().resources_list()

    def resource_templates_list(self) -> List[Dict[str, Any]]:
        # DOCK-02: templates/list is a surface like resources/list;
        # an undocked session advertises no URI templates either.
        if not self.docked:
            return []
        return super().resource_templates_list()

    def read_resource(self, uri: Any) -> Dict[str, Any]:
        if not self.docked:
            return self._undocked_refusal()
        return super().read_resource(uri)

    def prompts_list(self) -> List[Dict[str, Any]]:
        if not self.docked:
            return []
        return super().prompts_list()

    def get_prompt(self, name: Any) -> Dict[str, Any]:
        if not self.docked:
            return self._undocked_refusal()
        return super().get_prompt(name)

    def handle(self, message: Any) -> Optional[Dict[str, Any]]:
        if not self.docked and isinstance(message, dict) \
                and message.get("method") == "initialize":
            return self._error(message.get("id"), -32600,
                               "session undocked; re-docking is a "
                               "new host-established session")
        if isinstance(message, dict) \
                and message.get("method") == "initialize":
            params = message.get("params") or {}
            if not isinstance(params, dict):
                params = {}
            return self._result(message.get("id"),
                                self._initialize_result(
                params,
                {"name": "dellmatrix-dock",
                 "version": "0.2.0-u2-propose"},
                "Propose-tier Mandellamatrix dock. Call "
                "dellmatrix_manifest first. Your proposals land "
                "PENDING under the owner's sovereign review; "
                "confirm/grant/learn/execute are not offered."))
        return super().handle(message)
