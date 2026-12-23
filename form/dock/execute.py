#!/usr/bin/env python3
"""U3b — owner-only execute session + dellmatrix_execute_chain.

Director conditions (U3_DESIGN + ruling3 C1-C4):
- owner-only: guest == owner, host-established; grant handle is
  session-bound by the host, never a tool argument (authority wall
  rejects grant_id in guest input, unchanged);
- explicit Dell allowlist from the U3a grant store, checked whole
  before any atom runs; sovereign atoms refuse regardless;
- Program constructed lazily via persist_rest.load (all intent
  recoveries), never bare Program();
- state-dir honesty (T9): persist_rest binds the canonical
  form/state directory with no state-dir parameter. A session bound
  to any other directory refuses execute typed
  (state_dir_unbindable) rather than silently writing live state.
  This is the same root cause that keeps Simulate withheld;
- C1 single live execute session per owner: per-owner session
  lock from the pinned owner-state lock home
  (form.owner_state_lock.acquire_owner_session_lock) held for
  the session, second session's execute refuses typed;
- C2 execute persists Program only; nursery bytes measured across
  the execute+persist step and named in the receipt;
- C3 a sealed checkpoint generation is committed before the first
  mutation of the session; its id rides every receipt;
- C4 live-pair state named in receipts (coherent /
  hybrid_nursery_ahead / hybrid_program_ahead /
  diverged_from_seal / unsealed_unknown), captured before the C3
  seal so the seal cannot launder a hybrid into "coherent";
- caps refuse whole; receipts prove disposition, never truth;
  chain text stored as hash only, raw argument values never echoed.

Checkpoint/rollback tools are U3c; adapter side effects and
Commit-tier are not U3. Simulate remains withheld.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from .grants import GrantStore, grant_ref
from .manifest import (MAX_CHAIN_CHARS, build_manifest,
                       find_authority_fields)
from .common import SOVEREIGN_DELLS, dock_refusal as _refusal
from .session import GuestDock
from form.persist import _safe_owner

# SOVEREIGN_DELLS: single authority in .common (PSALM-10),
# imported above and re-exported under this name for callers.

# Indirect-execution grant law (EXEC-01/02, DOCK-01; ARGUS-06
# completed): a dock chain may only run Dells the grant allowlists
# and no sovereign Dell, including Dells reached indirectly.
# - Dell 42 Retry and Dell 48 Macro in replay form (term OR label,
#   mirroring executor_leaf's trigger exactly) replay history,
#   whose recorded seeds are truncated and whose exact replay set
#   depends on notes written by preceding atoms; that set cannot
#   be proven before execution, so replay refuses whole.
# - Dell 99 Compose bodies are exact text (inline, or stored via
#   97 Define / 98 Alias / a prior 99 publication), so they are
#   expanded recursively -- including same-chain bindings, which
#   are simulated in atom order with every body a name could
#   resolve to (conditional publication/aliasing unions, never
#   narrows) -- and every expanded atom is rechecked against the
#   allowlist + sovereign set before any atom runs. Anything
#   unprovable (unresolved name, cycle, malformed body, budget)
#   refuses whole, typed indirect_execution, zero mutation.
_EXPANSION_BUDGET = 1024
_EXPANSION_DEPTH = 16


def _eff_label(atom: Any, seed: Any) -> str:
    return (getattr(atom, "label", "") or "") or (
        getattr(seed, "label", "") or "")


def _is_replay_atom(dell: int, term: str, label: str) -> bool:
    return dell == 48 and (
        (term or "").lower() == "replay"
        or "replay" in (label or "").lower())


def _seed_atoms(seed: Any):
    return [(int(a.dell), a.term or "", _eff_label(a, seed))
            for a in seed.atoms]


def _resolve_bodies(env: Dict[str, Any], name: str):
    """Every stored body `name` could resolve to through alias
    possibilities, compositions, and defs (union, fail-closed)."""
    bodies = set()
    seen, frontier = set(), [name]
    while frontier:
        cur = frontier.pop()
        if cur in seen:
            continue
        seen.add(cur)
        bodies |= env["compositions"].get(cur, set())
        bodies |= env["defs"].get(cur, set())
        frontier.extend(env["aliases"].get(cur, set()))
    return bodies


def _expand_body(body: str, env, allow, violations, counter,
                 stack, depth) -> None:
    if depth > _EXPANSION_DEPTH:
        violations.append((99, "expansion_depth"))
        return
    raw = (body or "").strip()
    if not raw:
        violations.append((99, "malformed_body"))
        return
    if "[" in raw:
        from form.mandell.seed import parse_seed
        seed = parse_seed(raw)
        if not seed.ok:
            violations.append((99, "malformed_body"))
            return
        _walk_atoms(_seed_atoms(seed), env, allow, violations,
                    counter, check_direct=True, conditional=True,
                    stack=stack, depth=depth)
        return
    for part in [p.strip() for p in
                 raw.replace(",", ">").split(">") if p.strip()]:
        if part.isdigit():
            _walk_atoms([(int(part), "ComposeStep", "")], env,
                        allow, violations, counter,
                        check_direct=True, conditional=True,
                        stack=stack, depth=depth)
            continue
        if part in stack:
            violations.append((99, "compose_cycle"))
            continue
        if env.get("invalidated"):
            violations.append((99, "bindings_invalidated"))
            continue
        bodies = _resolve_bodies(env, part)
        if not bodies:
            violations.append((99, "unresolved_name"))
            continue
        for inner in sorted(bodies):
            _expand_body(inner, env, allow, violations, counter,
                         stack | {part}, depth + 1)


def _walk_atoms(atoms, env, allow, violations, counter, *,
                check_direct, conditional, stack, depth) -> None:
    for dell, term, label in atoms:
        if check_direct:
            counter[0] += 1
            if counter[0] > _EXPANSION_BUDGET:
                violations.append((dell, "expansion_budget"))
                return
            if dell in SOVEREIGN_DELLS:
                violations.append((dell, "sovereign_indirect"))
                continue
            if dell not in allow:
                violations.append((dell, "not_allowlisted_indirect"))
                continue
        if dell == 96:
            # Revert restores defs/aliases/compositions from a
            # snapshot/tx checkpoint: stored bindings after it
            # are unprovable from pre-chain state.
            env["invalidated"] = True
        elif dell == 42:
            violations.append((42, "retry_replay"))
        elif _is_replay_atom(dell, term, label):
            violations.append((48, "macro_replay"))
        elif dell == 97:
            name, _, meaning = (label or "").partition("=")
            name = (name or "def").strip()
            bound = {meaning or label or ""}
            if conditional:
                env["defs"].setdefault(name, set()).update(bound)
            else:
                env["defs"][name] = bound
        elif dell == 98:
            name, _, target = (label or "").partition("=")
            name, target = (name or "alias").strip(), target.strip()
            if target:
                env["aliases"].setdefault(name, set()).add(target)
        elif dell == 99:
            name, _, body = (label or "").partition("=")
            name, body = (name or "compose").strip(), body.strip()
            if body:
                _expand_body(body, env, allow, violations, counter,
                             stack | {name}, depth + 1)
                # Publication is conditional on the define-run
                # succeeding; union with any prior body.
                env["compositions"].setdefault(name, set()).add(body)
            elif env.get("invalidated"):
                violations.append((99, "bindings_invalidated"))
            else:
                bodies = _resolve_bodies(env, name)
                if not bodies:
                    violations.append((99, "unresolved_name"))
                for inner in sorted(bodies):
                    _expand_body(inner, env, allow, violations,
                                 counter, stack | {name}, depth + 1)


def _indirect_check(seed: Any, allowlist, program: Any):
    """(violations, expanded_atom_count) for a parsed dock chain.
    Bindings seed from the program's stored defs/aliases/
    compositions; same-chain bindings simulate in atom order."""
    st = getattr(program, "core_ii", None)
    env = {
        "defs": {k: {v} for k, v in
                 (getattr(st, "defs", None) or {}).items()},
        "aliases": {k: {v} for k, v in
                    (getattr(st, "aliases", None) or {}).items()},
        "compositions": {k: {v} for k, v in
                         (getattr(st, "compositions", None)
                          or {}).items()},
    }
    violations: List[Any] = []
    counter = [0]
    # conditional=True even at top level: a control frame or flow
    # gate may lawfully skip a binding atom, so same-chain
    # bindings union with prior bodies, never narrow them.
    _walk_atoms(_seed_atoms(seed), env, set(allowlist), violations,
                counter, check_direct=False, conditional=True,
                stack=set(), depth=0)
    return violations, counter[0]

def _safe_detail(text):
    """Dock-boundary diagnostic redaction (ARGUS 08): raw argument
    values never enter receipts/results, whatever executor said."""
    from form.mandell.redaction import sanitize_text
    out = sanitize_text(str(text or ""))
    out = re.sub(r"(\b\w+)\s*=\s*[^\s,\]\)]+", r"\1=[REDACTED]", out)
    out = re.sub(r"'[^']*'|\"[^\"]*\"", "[REDACTED]", out)
    return out

EXECUTE_TOOL = "dellmatrix_execute_chain"
CHECKPOINT_TOOL = "dellmatrix_checkpoint"
ROLLBACK_TOOL = "dellmatrix_rollback"
# Grant-scope tool name -> dock tool name.
SCOPE_TOOLS = {"execute_chain": EXECUTE_TOOL,
               "checkpoint": CHECKPOINT_TOOL,
               "rollback": ROLLBACK_TOOL}
POINTER_HONESTY = (
    "pointer-boundary: the CURRENT pointer swap is the commit "
    "boundary; readers honoring the pointer see the sealed "
    "generation, raw live-file readers bypass it — no cross-file "
    "atomicity beyond the checkpoint authority is claimed")
RECEIPT_SCHEMA = "dellmatrix.execute-receipt/1"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _file_hash(path: str) -> Optional[str]:
    if not os.path.exists(path):
        return None
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def _canonical_state_dir() -> str:
    from form.persist import _STATE_DIR
    return os.path.abspath(_STATE_DIR)


class OwnerExecuteDock(GuestDock):
    """GuestDock + grant-bound execute_chain. Host constructs with
    guest == owner and a grant handle from the trusted issuance
    path; the handle never enters tool arguments, results, or
    receipts (hash ref only)."""

    def __init__(self, owner: str, guest: str,
                 state_dir: Optional[str] = None,
                 adapter_registry: Any = None,
                 grant_id: Optional[str] = None):
        if guest != owner:
            raise ValueError(
                "U3 execute sessions are owner-only: guest must "
                "equal the bound owner (host-established)")
        super().__init__(owner, guest, state_dir,
                         adapter_registry=adapter_registry)
        self._grant_id = grant_id
        self._store = GrantStore(owner, self.state_dir)
        self._program: Any = None
        self._chains_used = 0
        self._seal_generation: Optional[str] = None
        self._sealed = False  # ARGUS-10: seal tracked apart from cache
        self._live_pair: Optional[str] = None
        self._session_lock: Any = None
        self._policy_decision: Optional[Dict[str, Any]] = None
        if grant_id:
            from form.dell_matrix.acceptance_policy import (
                AcceptancePolicy)
            self._policy = AcceptancePolicy()
            self._policy_decision = self._store.present_to_policy(
                self._policy, grant_id)
            # C1: the lock is held from construction, so a second
            # live session is refused even before the first
            # session's first chain. Acquisition failure is
            # recorded and refuses at the execute boundary.
            self._lock_refusal = None
            if self.execute_bound \
                    and self.state_dir == _canonical_state_dir():
                self._lock_refusal = self._acquire_lock()
        else:
            self._lock_refusal = None

    @property
    def execute_bound(self) -> bool:
        return bool(self._grant_id) and bool(
            (self._policy_decision or {}).get("ok"))

    # -- C1 session lock ---------------------------------------------------
    def _acquire_lock(self) -> Optional[Dict[str, Any]]:
        if self._session_lock is not None:
            return None
        # The session lock lives in the pinned owner-state lock
        # home (form/owner_state_lock.py) — no new kernel-lock
        # home. Only acquired when state_dir is canonical
        # (construction + boundary checks), so its canonical
        # .locks/ path is this session's state dir.
        from form.owner_state_lock import (
            OwnerLockBusy, OwnerLockUnavailable,
            acquire_owner_session_lock)
        try:
            self._session_lock = acquire_owner_session_lock(
                self.owner)
        except OwnerLockBusy:
            return _refusal(
                "execute_lock_held",
                "another live execute session holds this owner "
                "(C1 single-instance); refused, zero mutation")
        except OwnerLockUnavailable:
            return _refusal(
                "execute_lock_unavailable",
                "no kernel lock mechanism; refusing to execute "
                "unlocked (fail closed)")
        return None

    def _release_lock(self) -> None:
        if self._session_lock is not None:
            self._session_lock.release()
            self._session_lock = None

    # -- C4 live-pair naming ------------------------------------------------
    def _classify_live_pair(self) -> str:
        """Compare live pair bytes to the current sealed generation
        members. No seal = unsealed_unknown, never 'coherent'."""
        try:
            from form import pair_state as _pair
            _cls = _pair.classify_live_pair(self.owner)
            if _cls != "unsealed_unknown":
                return _cls
        except Exception:
            pass
        try:
            from form.mandell.checkpoint_generation import (
                _read_manifest, current_generation_id)
            gen_id = current_generation_id(self.owner)
            if not gen_id:
                return "unsealed_unknown"
            members = _read_manifest(self.owner, gen_id).get(
                "members") or {}
        except Exception:
            return "unsealed_unknown"
        live = {
            "program": _file_hash(os.path.join(
                self.state_dir, f"program_{_safe_owner(self.owner)}.json")),
            "nursery": _file_hash(os.path.join(
                self.state_dir, f"nursery_{_safe_owner(self.owner)}.json")),
        }
        sealed = {}
        for kind in ("program", "nursery"):
            member = members.get(kind) or {}
            sealed[kind] = member.get("sha256")
        prog_same = live["program"] == sealed["program"]
        nurs_same = live["nursery"] == sealed["nursery"]
        if prog_same and nurs_same:
            return "coherent"
        if prog_same and not nurs_same:
            return "hybrid_nursery_ahead"
        if nurs_same and not prog_same:
            return "hybrid_program_ahead"
        # Both moved since the seal: the program legitimately
        # advances by persisted execute. If the live program is
        # exactly the last execute receipt's persisted hash and
        # only the nursery moved since, that is nursery-ahead.
        last = self._last_execute_receipt()
        if last and live["program"] == last.get(
                "program_hash_after"):
            return "hybrid_nursery_ahead"
        return "diverged_from_seal"

    def _last_execute_receipt(self) -> Optional[Dict[str, Any]]:
        path = os.path.join(
            self.state_dir, f"execute_receipts_{_safe_owner(self.owner)}.jsonl")
        try:
            lines = open(path, encoding="utf-8").read().splitlines()
            for line in reversed(lines):
                row = json.loads(line)
                if row.get("program_hash_after"):
                    return row
        except Exception:
            return None
        return None

    # -- receipts -------------------------------------------------------------
    def _receipt(self, *, outcome: str, chain_hash: Optional[str],
                 atoms: List[Dict[str, Any]], persisted: Any,
                 nursery_changed: Optional[bool],
                 detail: str = "", tool: str = "execute_chain",
                 generation_id: Optional[str] = None
                 ) -> Dict[str, Any]:
        receipt = {
            "schema": RECEIPT_SCHEMA,
            "receipt_id": uuid.uuid4().hex[:16],
            "ts": _now_iso(),
            "session_id": self.session_id,
            "owner_binding": self.owner,
            "grant_ref": (grant_ref(self._grant_id)
                          if self._grant_id else None),
            "tool": tool,
            "generation_id": generation_id,
            "pointer_honesty": POINTER_HONESTY,
            "outcome": outcome,
            "chain_hash": chain_hash,
            "atoms": atoms,
            "caps_after": {"chains_used": self._chains_used},
            "persisted": persisted,
            "nursery_bytes_changed": nursery_changed,
            "live_pair": self._live_pair,
            "seal_generation": self._seal_generation,
            "unwind": "checkpoint_only",
            "program_hash_after": _file_hash(os.path.join(
                self.state_dir, f"program_{_safe_owner(self.owner)}.json")),
            "detail": _safe_detail(detail)[:300],
            "detail_truncated": len(_safe_detail(detail)) > 300,
            "detail_original_chars": len(_safe_detail(detail)),
            "detail_retained_chars": min(
                300, len(_safe_detail(detail))),
            "note": "Receipt proves disposition, never truth. "
                    "Chain stored as hash; raw arguments never "
                    "echoed; grant handle never recorded.",
        }
        os.makedirs(self.state_dir, exist_ok=True)
        path = os.path.join(
            self.state_dir, f"execute_receipts_{_safe_owner(self.owner)}.jsonl")
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(receipt, sort_keys=True) + "\n")
        return receipt

    # -- shared boundary (U3c: same law as execute_chain) -------------------
    def _grant_tools(self) -> List[str]:
        if not self.execute_bound:
            return []
        for tool in SCOPE_TOOLS:
            decision = self._store.check(self._grant_id, tool=tool)
            if decision.get("ok"):
                return list(decision["scope"]["tools"])
        return []

    def _boundary(self, tool: str):
        """(scope, None) or (None, refusal). Docked, grant live at
        call time, tool in scope, canonical state, C1 lock."""
        if not self.docked:
            return None, _refusal(
                "undocked",
                "Session is undocked: refused, zero writes.")
        if not self._grant_id:
            return None, _refusal(
                "grant_absent",
                "no grant bound to this session; refused")
        if self.state_dir != _canonical_state_dir():
            return None, _refusal(
                "state_dir_unbindable",
                "persist_rest binds the canonical state directory; "
                "refused rather than silently writing live state "
                "(T9)")
        decision = self._store.check(self._grant_id, tool=tool)
        if not decision.get("ok"):
            return None, decision
        if self._lock_refusal is not None:
            return None, self._lock_refusal
        lock_refusal = self._acquire_lock()
        if lock_refusal is not None:
            return None, lock_refusal
        return decision["scope"], None

    def _refresh_nursery(self):
        """ARGUS-13: propose writes nursery via separate instance;
        reload disk truth into cached Program before recovery/seal."""
        if self._program is None:
            return None
        try:
            from form.dell_matrix.nursery import Nursery, owner_nursery_path
            fresh = Nursery.load(owner_nursery_path(self.owner),
                                 owner=self.owner)
        except Exception as exc:
            return _refusal("state_unreadable",
                            "nursery refresh refused; zero mutation",
                            detail=f"{type(exc).__name__}: {exc}")
        self._program.nursery = fresh
        growth = getattr(self._program, "growth", None)
        if growth is not None:
            growth.nursery = fresh
        return None

    def _ensure_program(self, seal: bool):
        """Lazy persist_rest.load; C4 classify before any C3 seal.
        ARGUS-10: cached-but-unsealed still seals before mutation."""
        if self._program is not None:
            refusal = self._refresh_nursery()
            if refusal is not None:
                return refusal
            if seal and not self._sealed:
                try:
                    from form.mandell.checkpoint_generation import (
                        commit_checkpoint)
                    sealed = commit_checkpoint(self._program)
                    self._seal_generation = sealed["generation_id"]
                    self._sealed = True
                except Exception as exc:
                    return _refusal(
                        "seal_failed",
                        "checkpoint seal before traffic failed; refused",
                        detail=f"{type(exc).__name__}: {exc}")
            return None
        self._live_pair = self._classify_live_pair()
        try:
            from form import persist_rest
            self._program = persist_rest.load(self.owner)
        except Exception as exc:
            return _refusal(
                "state_unreadable",
                "persist_rest.load refused; aborted before mutation",
                detail=f"{type(exc).__name__}: {exc}")
        if seal:
            try:
                from form.mandell.checkpoint_generation import (
                    commit_checkpoint)
                sealed = commit_checkpoint(self._program)
                self._seal_generation = sealed["generation_id"]
                self._sealed = True
            except Exception as exc:
                self._program = None
                self._sealed = False
                return _refusal(
                    "seal_failed",
                    "checkpoint seal before traffic failed; refused",
                    detail=f"{type(exc).__name__}: {exc}")
        return None

    def checkpoint(self) -> Dict[str, Any]:
        scope, refusal = self._boundary("checkpoint")
        if refusal is not None:
            return refusal
        refusal = self._ensure_program(seal=False)
        if refusal is not None:
            return refusal
        nursery_path = os.path.join(
            self.state_dir, f"nursery_{_safe_owner(self.owner)}.json")
        nursery_before = _file_hash(nursery_path)
        try:
            from form.mandell.checkpoint_generation import (
                commit_checkpoint)
            sealed = commit_checkpoint(self._program)
        except Exception as exc:
            receipt = self._receipt(
                outcome="seal_failed", chain_hash=None, atoms=[],
                persisted="unknown", tool="checkpoint",
                nursery_changed=(
                    _file_hash(nursery_path) != nursery_before),
                detail=f"{type(exc).__name__}: {exc}")
            return _refusal("seal_failed",
                            "checkpoint seal refused/failed",
                            receipt=receipt)
        self._seal_generation = sealed["generation_id"]
        self._sealed = True
        receipt = self._receipt(
            outcome="sealed", chain_hash=None, atoms=[],
            persisted=True, tool="checkpoint",
            generation_id=sealed["generation_id"],
            nursery_changed=(
                _file_hash(nursery_path) != nursery_before),
            detail=POINTER_HONESTY)
        if scope.get("single_use"):
            self._store.revoke(self._grant_id,
                               "single_use consumed by checkpoint")
        return {"ok": True, "disposition": "sealed",
                "generation_id": sealed["generation_id"],
                "previous_generation_id":
                    sealed.get("previous_generation_id"),
                "pointer_honesty": POINTER_HONESTY,
                "owner_binding": self.owner,
                "session_id": self.session_id,
                "grant_ref": grant_ref(self._grant_id),
                "receipt": receipt}

    def rollback(self, generation: Any = None) -> Dict[str, Any]:
        """Scope-gated rollback via the existing authority only:
        freeze target, AcceptancePolicy checkpoint.rollback grant
        issued host-side (issuer=subject=owner), mediated
        confirm_rollback. No second checker; dock grant alone
        never rolls back without the policy operation."""
        if generation is not None and (
                not isinstance(generation, str)
                or not generation.strip()
                or len(generation) > 128
                or "/" in generation or "\\" in generation):
            return _refusal(
                "invalid_generation",
                "generation must be a sealed generation id or "
                "absent (CURRENT); paths are not accepted")
        scope, refusal = self._boundary("rollback")
        if refusal is not None:
            return refusal
        refusal = self._ensure_program(seal=False)
        if refusal is not None:
            return refusal
        nursery_path = os.path.join(
            self.state_dir, f"nursery_{_safe_owner(self.owner)}.json")
        nursery_before = _file_hash(nursery_path)
        from form.dell_matrix import rollback_authority as ra
        try:
            frozen = ra.freeze_rollback_target(
                self.owner, generation)
        except Exception as exc:
            receipt = self._receipt(
                outcome="rollback_target_invalid", chain_hash=None,
                atoms=[], persisted=False, tool="rollback",
                generation_id=generation,
                nursery_changed=False,
                detail=f"{type(exc).__name__}: {exc}")
            return _refusal(
                "rollback_target_invalid",
                "unsealed/foreign/corrupt generation refused; "
                "zero mutation", receipt=receipt)
        try:
            issued = ra.issue_rollback_grant(
                self._program, issuer=self.owner,
                subject=self.owner, frozen_target=frozen,
                note="U3c dock rollback, dock-grant scope checked")
            outcome = ra.agent_rollback(
                self._program, frozen["generation_id"],
                issued["grant_id"], self.owner)
        except Exception as exc:
            receipt = self._receipt(
                outcome="rollback_error", chain_hash=None, atoms=[],
                persisted="unknown", tool="rollback",
                generation_id=frozen["generation_id"],
                nursery_changed=(
                    _file_hash(nursery_path) != nursery_before),
                detail=f"{type(exc).__name__}: {exc}")
            return _refusal("rollback_error",
                            "rollback authority raised; state "
                            "UNKNOWN, never success", receipt=receipt)
        if not outcome.get("ok"):
            receipt = self._receipt(
                outcome="rollback_refused", chain_hash=None,
                atoms=[], persisted=False, tool="rollback",
                generation_id=frozen["generation_id"],
                nursery_changed=(
                    _file_hash(nursery_path) != nursery_before),
                detail=str(outcome.get("detail")
                           or outcome.get("reason") or ""))
            return _refusal(
                str(outcome.get("reason") or "rollback_refused"),
                "rollback refused by checkpoint authority",
                receipt=receipt)
        # Session program is stale after rollback; discard it so
        # the next act reloads the restored pair.
        self._program = None
        self._sealed = True
        self._seal_generation = frozen["generation_id"]
        receipt = self._receipt(
            outcome="rolled_back", chain_hash=None, atoms=[],
            persisted=True, tool="rollback",
            generation_id=frozen["generation_id"],
            nursery_changed=(
                _file_hash(nursery_path) != nursery_before),
            detail=POINTER_HONESTY)
        if scope.get("single_use"):
            self._store.revoke(self._grant_id,
                               "single_use consumed by rollback")
        return {"ok": True, "disposition": "rolled_back",
                "generation_id": frozen["generation_id"],
                "compensating_generation_id":
                    outcome.get("compensating_generation_id"),
                "pointer_honesty": POINTER_HONESTY,
                "owner_binding": self.owner,
                "session_id": self.session_id,
                "grant_ref": grant_ref(self._grant_id),
                "receipt": receipt}

    # -- execute core ---------------------------------------------------------
    def execute_chain(self, text: Any) -> Dict[str, Any]:
        if not self.docked:
            return _refusal(
                "undocked",
                "Session is undocked: execute refused, zero writes. "
                "Re-docking is a new host-established session.")
        # DOCK-14 input bound first: pure text size, checked
        # before grant/state work so an oversize payload costs
        # nothing and discloses nothing about bindings.
        if not isinstance(text, str) or not text.strip():
            return _refusal("empty_chain", "chain text is empty")
        if len(text) > MAX_CHAIN_CHARS:
            # DOCK-14: same char bound the parse tier enforces,
            # before hash/parse/grant work — max_atoms does not
            # bound per-atom label/argument payload.
            return _refusal(
                "bound_exceeded",
                f"chain text is {len(text)} chars, bound is "
                f"{MAX_CHAIN_CHARS}; refused whole, never "
                "truncated, zero mutation",
                field="text", chars=len(text),
                bound=MAX_CHAIN_CHARS)
        if not self._grant_id:
            return _refusal(
                "grant_absent",
                "no grant bound to this session; execute refuses")
        if self.state_dir != _canonical_state_dir():
            return _refusal(
                "state_dir_unbindable",
                "persist_rest binds the canonical state directory; "
                "this session is bound elsewhere, so execute "
                "refuses rather than silently writing live state "
                "(T9, same root cause as Simulate withheld)")
        chain_hash = hashlib.sha256(
            text.encode("utf-8")).hexdigest()

        # Boundary: grant live at call time (revocation/expiry).
        decision = self._store.check(self._grant_id,
                                     tool="execute_chain")
        if not decision.get("ok"):
            return decision
        scope = decision["scope"]

        # Parse + whole-chain pre-check before any atom runs.
        from form.mandell.seed import parse_seed
        seed = parse_seed(text)
        if not seed.ok:
            receipt = self._receipt(
                outcome="parse_refusal", chain_hash=chain_hash,
                atoms=[], persisted=False, nursery_changed=False,
                detail=str(seed.error))
            return _refusal("parse_refusal", str(seed.error),
                            receipt=receipt)
        dells = [int(a.dell) for a in seed.atoms]
        sovereign = sorted(set(dells) & SOVEREIGN_DELLS)
        if sovereign:
            receipt = self._receipt(
                outcome="sovereign_atom_refusal",
                chain_hash=chain_hash,
                atoms=[{"dell": d} for d in dells],
                persisted=False, nursery_changed=False,
                detail=f"sovereign atoms {sovereign}")
            return _refusal(
                "sovereign_atom",
                "chain names sovereign atoms that never run "
                "through a dock execute chain; refused whole, "
                "zero mutation", sovereign=sovereign,
                receipt=receipt)
        # Replay forms refuse whole before any state load: Dell 42
        # always, Dell 48 when term or effective label spells
        # replay (executor_leaf's exact trigger). Compose 99 is
        # expanded and rechecked below, once the grant scope and
        # stored bindings are known.
        indirect = [int(a.dell) for a in seed.atoms
                    if int(a.dell) == 42 or _is_replay_atom(
                        int(a.dell), a.term or "",
                        _eff_label(a, seed))]
        if indirect:
            receipt = self._receipt(
                outcome="indirect_execution_refusal",
                chain_hash=chain_hash,
                atoms=[{"dell": d} for d in dells],
                persisted=False, nursery_changed=False,
                detail=f"indirect replay atoms {sorted(set(indirect))}")
            return _refusal(
                "indirect_execution",
                "Retry/Macro replay executes history outside the "
                "grant allowlist and sovereign checks; refused "
                "whole on the dock surface, zero mutation",
                receipt=receipt)
        decision = self._store.check(self._grant_id,
                                     tool="execute_chain",
                                     dell_numbers=dells)
        if not decision.get("ok"):
            return decision
        if len(dells) > scope["max_atoms_per_chain"]:
            return _refusal(
                "cap_exceeded",
                f"chain has {len(dells)} atoms, grant cap is "
                f"{scope['max_atoms_per_chain']}; refused whole, "
                "never truncated")
        if self._chains_used >= scope["max_chains_per_session"]:
            return _refusal(
                "cap_exceeded",
                "session chain cap reached; refused, zero mutation")

        # C1: one live execute session per owner. The lock is
        # taken before the Compose expansion check so stored
        # bindings cannot change between check and execution.
        if self._lock_refusal is not None:
            return self._lock_refusal
        lock_refusal = self._acquire_lock()
        if lock_refusal is not None:
            return lock_refusal

        if 99 in dells:
            # Load (never seal) so Define/Alias/composition-stored
            # bodies recheck against this grant before any atom
            # runs; refusal here is zero program/nursery mutation.
            refusal = self._ensure_program(seal=False)
            if refusal is not None:
                return refusal
            violations, expanded = _indirect_check(
                seed, scope["dell_allowlist"], self._program)
            if violations:
                receipt = self._receipt(
                    outcome="indirect_execution_refusal",
                    chain_hash=chain_hash,
                    atoms=[{"dell": d} for d in dells],
                    persisted=False, nursery_changed=False,
                    detail="indirect atoms "
                           f"{sorted({d for d, _ in violations})} "
                           f"{sorted({r for _, r in violations})}")
                return _refusal(
                    "indirect_execution",
                    "Compose body reaches Dells outside the grant "
                    "allowlist, sovereign Dells, or replay forms; "
                    "refused whole before any atom runs, zero "
                    "mutation", receipt=receipt)
            if len(dells) + expanded > scope["max_atoms_per_chain"]:
                return _refusal(
                    "cap_exceeded",
                    f"chain expands to {len(dells) + expanded} "
                    f"atoms, grant cap is "
                    f"{scope['max_atoms_per_chain']}; refused "
                    "whole, never truncated")

        refusal = self._ensure_program(seal=True)
        if refusal is not None:
            return refusal

        nursery_path = os.path.join(
            self.state_dir, f"nursery_{_safe_owner(self.owner)}.json")
        nursery_before = _file_hash(nursery_path)

        from form.mandell.executor import execute_seed
        try:
            outcome = execute_seed(self._program, text)
        except Exception as exc:
            self._chains_used += 1
            self._program = None
            if scope.get("single_use"):
                self._store.revoke(self._grant_id,
                                   "single_use consumed by failed execute")
            receipt = self._receipt(
                outcome="executor_error", chain_hash=chain_hash,
                atoms=[{"dell": d} for d in dells],
                persisted="unknown",
                nursery_changed=(
                    _file_hash(nursery_path) != nursery_before),
                detail=f"{type(exc).__name__}: {exc}")
            return _refusal(
                "executor_error",
                "executor raised; persisted state UNKNOWN, never "
                "reported as success", receipt=receipt)

        atom_results = outcome.get("atom_results") or []
        if atom_results:
            atoms = [{
                "dell": r.get("dell"),
                "disposition": (
                    "skipped" if r.get("skipped")
                    else "executed" if r.get("ok")
                    else "refused"),
                "reason": _safe_detail(r.get("reason")
                              or r.get("error") or "")[:200],
            } for r in atom_results if isinstance(r, dict)]
        else:
            atoms = [{
                "dell": d,
                "disposition": ("executed" if outcome.get("ok")
                                else "refused"),
                "reason": _safe_detail(outcome.get("error") or "")[:200],
            } for d in dells]

        # Persist Program only (C2). Save refusal = UNKNOWN.
        try:
            from form import persist_rest
            persist_rest.save(self._program)
            persisted: Any = True
        except Exception as exc:
            self._chains_used += 1
            self._program = None
            if scope.get("single_use"):
                self._store.revoke(self._grant_id,
                                   "single_use consumed by failed persist")
            receipt = self._receipt(
                outcome="executed_not_persisted",
                chain_hash=chain_hash, atoms=atoms,
                persisted="unknown",
                nursery_changed=(
                    _file_hash(nursery_path) != nursery_before),
                detail=f"{type(exc).__name__}: {exc}")
            return _refusal(
                "save_failed_unknown",
                "chain executed in memory; persist refused, so "
                "durable state is UNKNOWN — never reported as "
                "success", receipt=receipt)

        self._chains_used += 1
        nursery_changed = _file_hash(nursery_path) != nursery_before
        receipt = self._receipt(
            outcome="executed" if outcome.get("ok") else "refused",
            chain_hash=chain_hash, atoms=atoms, persisted=persisted,
            nursery_changed=nursery_changed,
            detail=str(outcome.get("error") or ""))
        if scope.get("single_use"):
            self._store.revoke(self._grant_id,
                               "single_use consumed by execute")
        return {
            "ok": bool(outcome.get("ok")),
            "disposition": ("executed" if outcome.get("ok")
                            else "refused"),
            "atoms": atoms,
            "persisted": persisted,
            "owner_binding": self.owner,
            "session_id": self.session_id,
            "grant_ref": grant_ref(self._grant_id),
            "receipt": receipt,
            "note": "Disposition only, never truth/eligibility/"
                    "learning. Dell 62 is sequential with failure "
                    "isolation, not atomicity; unwind is "
                    "checkpoint_only.",
        }

    # -- dispatch -------------------------------------------------------------
    def call_tool(self, name: Any, arguments: Any) -> Dict[str, Any]:
        # DOCK-02: undock closes execute/checkpoint/rollback and
        # manifest too, not only the propose/read surface.
        if not self.docked and name != "dellmatrix_undock":
            return self._undocked_refusal()
        if name == EXECUTE_TOOL:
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
                    "fields; the grant is session-bound by the "
                    "host, never a tool argument.", fields=hits)
            unknown = sorted(set(arguments.keys()) - {"text"})
            if unknown:
                return _refusal(
                    "unknown_argument",
                    f"closed schema; unknown arguments: {unknown}")
            if "text" not in arguments:
                return _refusal("missing_argument",
                                "required: ['text']")
            return self.execute_chain(arguments["text"])
        if name in (CHECKPOINT_TOOL, ROLLBACK_TOOL):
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
                    "fields; the grant is session-bound by the "
                    "host, never a tool argument.", fields=hits)
            allowed = set() if name == CHECKPOINT_TOOL \
                else {"generation"}
            unknown = sorted(set(arguments.keys()) - allowed)
            if unknown:
                return _refusal(
                    "unknown_argument",
                    f"closed schema; unknown arguments: {unknown}")
            if name == CHECKPOINT_TOOL:
                return self.checkpoint()
            return self.rollback(arguments.get("generation"))
        if name == "dellmatrix_undock":
            out = super().call_tool(name, arguments)
            self._program = None
            self._release_lock()
            return out
        if name == "dellmatrix_manifest":
            return {"ok": True, **build_manifest(
                self.owner, propose_exposed=True, guest=self.guest,
                session_id=self.session_id,
                adapters=self._manifest_adapters(),
                execute_exposed=self.execute_bound,
                execute_tools=[SCOPE_TOOLS[t]
                               for t in self._grant_tools()])}
        return super().call_tool(name, arguments)

    def tools_list(self) -> List[Dict[str, Any]]:
        if not self.docked:
            return []
        tools = super().tools_list()
        granted = self._grant_tools()
        if "execute_chain" in granted:
            tools.append({
                "name": EXECUTE_TOOL,
                "description": (
                    "Execute one Mandell chain under the "
                    "session-bound owner grant (explicit Dell "
                    "allowlist, sovereign atoms excluded, caps "
                    "refuse whole). Receipt proves disposition, "
                    "never truth. Dell 62 sequential, not atomic; "
                    "unwind is checkpoint_only."),
                "inputSchema": {
                    "type": "object",
                    "properties": {"text": {"type": "string"}},
                    "required": ["text"],
                    "additionalProperties": False},
                "annotations": {"tier": "execute",
                                "readOnlyHint": False},
            })
        if "checkpoint" in granted:
            tools.append({
                "name": CHECKPOINT_TOOL,
                "description": (
                    "Seal a checkpoint generation under the "
                    "session-bound owner grant. " + POINTER_HONESTY),
                "inputSchema": {"type": "object", "properties": {},
                                "required": [],
                                "additionalProperties": False},
                "annotations": {"tier": "execute",
                                "readOnlyHint": False},
            })
        if "rollback" in granted:
            tools.append({
                "name": ROLLBACK_TOOL,
                "description": (
                    "Roll back to a sealed generation (absent = "
                    "CURRENT) via AcceptancePolicy "
                    "checkpoint.rollback. " + POINTER_HONESTY),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "generation": {"type": "string"}},
                    "required": [],
                    "additionalProperties": False},
                "annotations": {"tier": "execute",
                                "readOnlyHint": False},
            })
        return tools
