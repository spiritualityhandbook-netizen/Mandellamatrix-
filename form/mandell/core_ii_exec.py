#!/usr/bin/env python3
"""Core II runtime 51-99. Formalized executable state."""
from __future__ import annotations
import copy
from dataclasses import dataclass, field
from typing import Any, Dict, List

TRACES_CAP = 512
SNAPSHOTS_CAP = 64

@dataclass
class CoreIIState:
    scope: str = "plane"
    selected: List[str] = field(default_factory=list)
    store: Dict[str, Any] = field(default_factory=dict)
    groups: Dict[str, List[str]] = field(default_factory=dict)
    defs: Dict[str, str] = field(default_factory=dict)
    aliases: Dict[str, str] = field(default_factory=dict)
    compositions: Dict[str, str] = field(default_factory=dict)
    staged: List[Dict[str, Any]] = field(default_factory=list)
    snapshots: List[Dict[str, Any]] = field(default_factory=list)
    last_error: str = ""
    last_diff: Dict[str, Any] = field(default_factory=dict)
    # Step 9 (B14): the shared Diff baseline — a _ckpt dict
    # captured by spectrum_ops._note_mutation immediately
    # before the most recent store mutation (any writer).
    # Session-only: never serialized (not in CORE_II_DURABLE),
    # so a save/load-restored state has baseline None and
    # Diff reports baseline_missing until the next mutation.
    diff_baseline: Any = None
    traces: List[str] = field(default_factory=list)
    # T7/D8-06: outcome per trace line, index-aligned with traces
    # (trimmed together). The line itself stays seed-shaped;
    # ok/error lives here so failure != success in the record.
    trace_outcomes: List[Dict[str, Any]] = field(default_factory=list)
    weights: Dict[str, float] = field(default_factory=dict)
    context: str = ""
    try_depth: int = 0
    branch: Dict[str, Any] = field(default_factory=dict)
    parallel: List[str] = field(default_factory=list)
    route: str = "primary"
    limit: str = ""
    refs: Dict[str, str] = field(default_factory=dict)
    causes: List[tuple] = field(default_factory=list)
    deps: List[tuple] = field(default_factory=list)
    last_assert: str = ""
    last_guard: str = "ALLOW"
    frames: List[Dict[str, Any]] = field(default_factory=list)
    last_frame: Dict[str, Any] = field(default_factory=dict)
    last_control: Dict[str, Any] = field(default_factory=dict)
    flow_taken: List[str] = field(default_factory=list)
    flow_blocked: List[str] = field(default_factory=list)
    control_steps: int = 0
    last_result: Dict[str, Any] = field(default_factory=dict)
    omega: Dict[str, Any] = field(default_factory=dict)
    tx: List[Dict[str, Any]] = field(default_factory=list)
    # AF-5: session-only dropped counters (never durable — the
    # collections reset on load, so a durable counter would
    # false-witness session loss across a reload).
    traces_dropped_total: int = 0
    snapshots_dropped_total: int = 0
    tx_dropped_total: int = 0
    def snap(self) -> Dict[str, Any]:
        # Checkpoint fidelity (Delta <<[Delta] / shot() -> Revert):
        # snap() must be a SUPERSET of every field
        # spectrum_ops._restore reads, deep-copied so later mutation
        # cannot rewrite the checkpoint. weights/refs/causes/deps
        # were missing (Revert wiped them to {} / []), store was a
        # shallow copy (nested values aliased live state), and
        # staged was stored as a bare count (contents unrecoverable).
        # omega/limit/parallel are live working state and ride the
        # checkpoint too: Revert after 100[Omega] reopens the close,
        # and a Limit/Parallel set before the checkpoint is the one
        # restored. Deliberately NOT rewound: tx/frames (transaction
        # identity), traces/trace_outcomes, flow_taken/flow_blocked,
        # last_result/last_control/last_diff/diff_baseline,
        # last_error, snapshots, dropped counters — history and
        # identity, not working state.
        return {"scope": self.scope, "selected": list(self.selected),
                "store": copy.deepcopy(dict(self.store)),
                "groups": {k: list(v) for k, v in self.groups.items()},
                "defs": dict(self.defs),
                "aliases": dict(self.aliases),
                "compositions": dict(self.compositions),
                "staged": copy.deepcopy(list(self.staged)),
                "try_depth": self.try_depth, "context": self.context,
                "route": self.route,
                "branch": copy.deepcopy(dict(self.branch)),
                "weights": dict(self.weights),
                "refs": dict(self.refs),
                "causes": [tuple(x) for x in self.causes],
                "deps": [tuple(x) for x in self.deps],
                "last_assert": self.last_assert,
                "last_guard": self.last_guard,
                "last_frame": copy.deepcopy(dict(self.last_frame)),
                "control_steps": self.control_steps,
                "omega": copy.deepcopy(dict(self.omega)),
                "limit": self.limit,
                "parallel": list(self.parallel)}

def _trim_oldest(items: list, cap: int) -> int:
    """Drop the oldest entries beyond cap; return the count."""
    excess = len(items) - cap
    if excess > 0:
        del items[:excess]
        return excess
    return 0

def append_snapshot(st: CoreIIState) -> None:
    """AF-5: the ONE snapshot append path (shot() and the
    chain_exec DeltaFlow checkpoint both route here). Bottom-
    trim preserves Revert's top-of-stack contract."""
    st.snapshots.append(st.snap())
    st.snapshots_dropped_total += _trim_oldest(st.snapshots, SNAPSHOTS_CAP)

def attach(program: Any) -> CoreIIState:
    st = getattr(program, "core_ii", None)
    if not isinstance(st, CoreIIState):
        st = CoreIIState()
        try: program.core_ii = st
        except Exception: pass
    return st

def _ids(program: Any) -> List[str]:
    try: return list(program.cube.session.plane.units.keys())
    except Exception: return list(getattr(program, "_units", {}).keys())

def _pred(label: str, uid: str) -> bool:
    lab = (label or "").lower(); u = str(uid).lower()
    return True if not lab else lab in u or u.startswith(lab.replace(" ", "_"))

# D1 reconciliation R1 (Director ruling, 2026-10-29): scope is a
# real selection boundary, not a label. Supported scope names are
# defined explicitly: "plane" (the whole plane — the default) or
# the name of an existing group in st.groups (that group's
# membership, intersected with the plane in plane order). Any
# other scope value is unknown and must refuse, never silently
# widen to the whole plane.
def scope_supported(st: Any) -> List[str]:
    return ["plane"] + sorted(st.groups.keys())

def scope_universe(st: Any, program: Any):
    """(ids, err): the canonical membership for st.scope."""
    ids = _ids(program)
    if st.scope == "plane":
        return ids, ""
    members = st.groups.get(st.scope)
    if members is None:
        return None, f"scope_unknown:{st.scope}"
    member_set = set(members)
    return [i for i in ids if i in member_set], ""

def execute_core_ii(program: Any, n: int, term: str, label: str, messages: List[str], roles: Any = None) -> Dict[str, Any]:
    # DAF-01: roles = validated typed arguments carried losslessly
    # from chain_exec (None on every legacy/direct path).
    st = attach(program); lab = label or ""; ok = True; err = ""
    _cell_before = id(st.last_result)
    history_recorded = True; history_error = ""
    # T34: a valid Join publishes its executed count so chain
    # receipts can name executed=/zero_executed beside the
    # message; None for every other atom (and for a refused
    # Join policy, which judged nothing).
    join_executed = None
    def mark():
        nonlocal history_recorded, history_error
        # Step 3b (DAF-02 chain follow-up): under a Sanitize chain's
        # redaction flag, the trace line and the history label carry
        # the sanitized lab; the handler still executes with the
        # real lab (payload semantics preserved).
        _lab_shown = lab
        if lab and getattr(program, "_chain_sanitize_redact", False):
            from .redaction import sanitize_text
            _lab_shown = sanitize_text(lab)
        st.traces.append(f"{n:02d}[{term}]::{_lab_shown}")
        st.trace_outcomes.append({"ok": bool(ok), "error": err or ""})
        st.traces_dropped_total += _trim_oldest(st.traces, TRACES_CAP)
        _trim_oldest(st.trace_outcomes, TRACES_CAP)
        if hasattr(program, "note_seed"):
            # T7/D8-07: a failed history write is disclosed, never
            # swallowed (executor Merge/Split precedent); the atom
            # outcome stands, the divergence is named.
            try:
                import inspect as _inspect
                if "outcome" in _inspect.signature(
                        program.note_seed).parameters:
                    program.note_seed(
                        n, term, _lab_shown or term,
                        outcome={"ok": bool(ok), "error": err or ""})
                else:
                    program.note_seed(n, term, _lab_shown or term)
            except Exception as exc:
                history_recorded = False
                history_error = f"{type(exc).__name__}: {exc}"
                messages.append(
                    "note_seed failed (trace recorded, history "
                    f"missing): {history_error}")
    def shot():
        append_snapshot(st)
        # Step 3c (DAF-02, Director Mode D): snapshots are NOT
        # sanitized, even under a Sanitize chain. A snapshot is a
        # rollback checkpoint — Revert restores live state from
        # it — so it is executable state, not display evidence.
        # Step 3b sanitized the appended copy in place and the
        # Director's probe showed Revert then restoring
        # "password=[REDACTED]" instead of the original value.
        # The snapshot stays exactly as a non-Sanitize control
        # leaves it; redaction applies only to detached outward
        # copies at their own boundaries.
    try:
        from .query_ops import QUERY_DELLS, apply_query
        if n in QUERY_DELLS:
            ok, err = apply_query(n, st, program, lab, term, messages, _ids, _pred, shot, roles=roles)
        elif n == 53:
            name = lab or "plane"
            if name == "plane" or name in st.groups:
                st.scope = name
                messages.append(f"Scope -> {st.scope}")
            else:
                ok = False
                err = f"scope_unknown:{name}"
                messages.append(
                    f"Scope refused: unknown scope {name!r} "
                    f"(supported: {', '.join(scope_supported(st))})")
        elif n == 60:
            from .control_runtime import ControlFrame, eval_condition_detail
            detail = eval_condition_detail(st, program, lab)
            if detail.get("error"):
                # DD-42: an unparseable Branch condition takes
                # NO arm — the atom refuses with the error.
                ok = False
                err = detail["error"]
                messages.append(f"Branch refused ({err}) cond={lab or '(missing)'}")
                st.last_result = {"value": None, "matched": False,
                                  "source": "branch", "predicate": "unparseable",
                                  "error": err, "trace": "60"}
                taken = None
            else:
                taken = bool(detail.get("matched"))
            if taken is not None:
                st.branch = {"cond": lab, "taken": taken, "path": "true" if taken else "false"}
                frame = ControlFrame(id=f"br{len(st.frames)}", kind="branch", condition=lab, status="taken" if taken else "skipped")
                st.last_frame = frame.as_dict(); st.frames.append(st.last_frame)
                messages.append(f"Branch cond={lab} taken={taken} unchosen_not_run")
        elif n == 61:
            from .control_runtime import ControlFrame
            policy = (lab or "all").strip().lower()
            if policy not in ("all", "any"):
                # T34 (P6-13): an unknown Join policy refuses
                # typed with zero mutation — it never silently
                # degrades to "all" semantics. Bare Join keeps
                # the Step 11 default policy "all".
                ok = False
                err = f"join_policy_unknown:{policy}"
                messages.append(
                    f"Join refused ({err}) policy={policy!r} "
                    f"(supported: all, any)")
                incoming = None
            else:
                incoming = list((st.last_frame or {}).get("results") or [])
                # Step 7 (B7/DAF-08): Join evaluates EXECUTED results.
                # A skipped occurrence (lawful conditional skip, flow
                # skip, zero-iteration body) is an omission, not a
                # failure — it never counts as a Join failure; the
                # chain layer publishes the completed block's actual
                # results to last_frame before the closing Join runs.
                # A previous Join's own receipt (owned_by) is a verdict,
                # not a child execution — excluding it avoids counting
                # one failure twice, since the failed children that
                # produced that verdict are themselves in the results.
                executed = [r for r in incoming
                            if not r.get("skipped") and "owned_by" not in r]
                fails = [r for r in executed if not r.get("ok", True)]
                if policy in ("any",):
                    join_ok = (not executed) or any(r.get("ok", True) for r in executed)
                else:
                    join_ok = not fails
                # EXEC-08: a frame that already failed before its
                # Join (control-head refusal, multiple else,
                # unspecified bound — body receipts all skipped)
                # never settles a vacuous ok over an empty executed
                # set, under either policy. A bounded loop frame
                # (status "bounded") is NOT this case: its Join
                # judges the executed receipts (72-21 W1 pin).
                _lf = st.last_frame or {}
                if (_lf.get("status") == "fail"
                        and _lf.get("kind") in ("branch", "parallel",
                                                "sequence", "until",
                                                "while", "foreach")):
                    # kind "join" excluded: a standalone re-verdict
                    # Join over a prior Join's results keeps policy
                    # semantics (any passes on mixed results, B7 pin).
                    join_ok = False
                frame = ControlFrame(id=f"jn{len(st.frames)}", kind="join", condition=policy, status="ok" if join_ok else "fail", policy=policy, results=incoming)
                if not join_ok:
                    ok = False
                    err = "join_fail"
                    frame.error = err
                st.last_frame = frame.as_dict(); st.frames.append(st.last_frame)
                # T34: the verdict names its executed count; a
                # zero-executed Join is ok per the Step 11
                # settlement but is named zero_executed, never
                # dressed as a judged pass.
                join_executed = len(executed)
                messages.append(
                    f"Join policy={policy} ok={join_ok} "
                    f"incoming={len(incoming)} "
                    f"executed={join_executed} fails={len(fails)}"
                    + (" zero_executed" if join_executed == 0
                       else ""))
        elif n == 62:
            from .control_runtime import ControlFrame
            members = [p.strip() for p in lab.split(",") if p.strip()]
            if not members:
                # T34 (M-05 remainder): no stated members and
                # no Parallel body (the chain layer supplies a
                # stated body's atoms as the operand) — refuse
                # typed, st.parallel unchanged, no pending
                # frame claimed. Members are never invented
                # (the old ["a", "b"] fabrication).
                ok = False
                err = "operand_unspecified"
                messages.append(
                    "Parallel refused (operand_unspecified): "
                    "no members stated — state members "
                    "(62[Parallel] :: a,b) or a Parallel body")
            else:
                st.parallel = members
                frame = ControlFrame(id=f"pr{len(st.frames)}", kind="parallel", status="pending")
                st.last_frame = frame.as_dict(); st.frames.append(st.last_frame)
                messages.append(f"Parallel n={len(st.parallel)} offline_deterministic")
        elif n == 63:
            from .control_runtime import ControlFrame
            frame = ControlFrame(id=f"sq{len(st.frames)}", kind="sequence", status="pending")
            st.last_frame = frame.as_dict(); st.frames.append(st.last_frame)
            messages.append(f"Sequence {lab or 'ordered'}")
        elif n == 64:
            from .control_runtime import ControlFrame, eval_condition_detail, bound_display
            # Step 7 (B8) preserved explicitly: bare Until is the
            # designed zero-iteration boundary (already satisfied,
            # body never runs) -- stated here, not inherited from
            # a shared empty-condition default (P6-02 removed
            # that). A stated-but-unknown Until condition refuses.
            if not (lab or "").strip():
                pred = True
            else:
                _detail = eval_condition_detail(st, program, lab)
                if _detail.get("error"):
                    ok, err = False, _detail["error"]
                    messages.append(f"Until refused ({err}) cond={lab}")
                pred = bool(_detail.get("matched"))
            frame = ControlFrame(id=f"un{len(st.frames)}", kind="until", condition=lab, status="ready" if not pred else "zero")
            st.last_frame = frame.as_dict(); st.frames.append(st.last_frame)
            messages.append(f"Until cond={lab or 'true'} already={pred} bound={bound_display(st)}")
        elif n == 65:
            from .control_runtime import ControlFrame, eval_condition_detail, bound_display
            # P6-02: bare/unknown While condition refuses typed;
            # it never defaults true and loops to the bound.
            _detail = eval_condition_detail(st, program, lab)
            if _detail.get("error"):
                ok, err = False, _detail["error"]
                messages.append(f"While refused ({err}) cond={lab or '(missing)'}")
            pred = bool(_detail.get("matched"))
            frame = ControlFrame(id=f"wh{len(st.frames)}", kind="while", condition=lab, status="ready" if pred else "zero")
            st.last_frame = frame.as_dict(); st.frames.append(st.last_frame)
            if not _detail.get("error"):
                messages.append(f"While cond={lab} already={pred} bound={bound_display(st)}")
        elif n == 66:
            from .control_runtime import ControlFrame
            # Step 7 (B9): empty selection means zero iterations —
            # the plane-id fallback is DELETED, so the core arm
            # agrees with the chain layer ("empty selection valid").
            ids = list(st.selected or [])
            frame = ControlFrame(id=f"fe{len(st.frames)}", kind="foreach", status="pending", body=list(range(len(ids))))
            st.last_frame = frame.as_dict(); st.frames.append(st.last_frame)
            messages.append(f"ForEach n={len(ids)} op={lab or 'identity'} empty_ok={len(ids)==0}")
        elif 80 <= n <= 99:
            from .spectrum_ops import apply_spectrum
            ok, err = apply_spectrum(n, st, program, lab, term, messages, _ids, shot, roles=roles)
        elif n == 100:
            # Omega (Ace ruling 2026-12-21): bound / completion /
            # terminal close. Optional label = definition of done;
            # "max=<positive int>" states a numeric bound. Invalid
            # bound refuses with zero mutation. Bare Omega closes
            # with bound "complete". Functional, not mythical:
            # records the close in state + last_result receipt.
            bound = (lab or "").strip() or "complete"
            if bound.lower().startswith("max="):
                raw = bound[4:].strip()
                if not raw.isdigit() or int(raw) <= 0:
                    ok = False; err = f"omega_bound_invalid:{bound}"
                    messages.append(f"Omega refused ({err})")
                else:
                    bound = f"max={int(raw)}"
            if ok:
                shot()
                st.omega = {"bound": bound, "closed": True,
                            "traces_at_close": len(st.traces)}
                st.last_result = {"value": bound, "matched": True,
                                  "source": "omega", "trace": "100"}
                messages.append(f"Omega close bound={bound}")
        else:
            ok=False; err=f"unmapped:{n}"; messages.append(f"Core II Dell {n} unmapped")
    except Exception as exc:
        ok=False; err=str(exc); st.last_error=err; messages.append(f"Core II fail {n}: {err}")
    if id(st.last_result) == _cell_before:
        # REG-05: handler published no result cell — a stale
        # previous cell must never survive into a later atom's
        # last_result read. Publish an honest outcome-only cell:
        # matched=False (no query hit is fabricated), outcome_ok
        # carries the atom verdict, error mirrors the refusal.
        # predicate stays empty: the label (e.g. Set k=<secret>)
        # must not echo into the canonical cell.
        # Control heads: chain layer re-evaluates the condition
        # from last_result after the head atom, so the outcome
        # cell must carry the head's own verdict, not False.
        _matched = False
        _value = None
        if n == 60 and ok:
            _matched = bool((st.branch or {}).get("taken"))
            _value = _matched
        elif n == 61:
            _matched = bool(ok); _value = _matched
        elif n == 64 and ok:
            _matched = (st.last_frame or {}).get("status") == "zero"
            _value = _matched
        elif n == 65 and ok:
            _matched = (st.last_frame or {}).get("status") == "ready"
            _value = _matched
        st.last_result = {"value": _value, "matched": _matched,
                          "source": (term or "").lower(),
                          "predicate": "", "error": err or "",
                          "trace": str(n),
                          "cell_kind": "outcome_only",
                          "outcome_ok": bool(ok)}
    if not ok:
        st.last_error = err or st.last_error
        # Step 8 (B15): the canonical outcome hook — every
        # executed Core II failure (query, scope, Join,
        # spectrum, composition, exception) marks the
        # innermost active transaction frame failed, first
        # root cause preserved. st.last_error stays a global
        # diagnostic only; it owns nothing (B16).
        from .spectrum_ops import note_atom_failure
        note_atom_failure(st, err)
    mark()
    out = {"ok": ok, "error": err, "dell": n, "core_ii": st.snap(), "result": dict(st.last_result or {}), "history_recorded": history_recorded, "history_error": history_error}
    if join_executed is not None:
        out["executed"] = join_executed
        out["zero_executed"] = join_executed == 0
    return out
