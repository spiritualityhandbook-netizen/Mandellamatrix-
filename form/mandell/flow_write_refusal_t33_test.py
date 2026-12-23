#!/usr/bin/env python3
"""T33: flow operators never write Core II slices after a refused atom.

Residual 1 (residual-scout packet, CONFIRMED-BY-CODE at main
2ea69d2): `59[Route] <:> 70[Count]` — the Route atom refuses
operand_unspecified (T30: a flow-bound destination is stated only
by `:>`), yet the `<:>` flow still wrote route=north->Count and
refs["from"], with a dynamicflow mutation note. The sibling
slice-writing flows (`:` context, `::` refs["deep"], `:>` route,
`<:` refs["from"]) had the same shape: none gated on the previous
atom's verdict. Only `>>` gated (EXEC-03).

Contract pinned here: the five slice-writing flows gate their
write on prev_flow_ok (the EXEC-03 lawful-skip semantics — an
omission is not a failure), NOT on raw last_ok. A suppressed
write is receipted honestly (flow_blocked + message), records no
mutation note, and does NOT change chain continuation: the next
atom still runs (sibling policy unchanged). `<<[Delta]` is not a
slice-value write (it checkpoints state as-is) and is untouched.

Residual 2 (embedded-Set) is characterization ONLY: whether
`45[Translate] :: <seed>` should consume the seed is an unstated
contract awaiting a Director/Ace ruling; this suite pins current
behavior (the Set executes as an ordinary chain atom) so the
ruling, when it lands, flips a visible pin instead of discovering
silent drift. No behavior change for Residual 2 in this tranche.
"""
from __future__ import annotations

import copy
import glob
import os
import shutil
import uuid

RESULTS = []
STATE_DIR = os.path.join(os.path.dirname(__file__), "..", "state")


def _rec(name, cond, detail=""):
    RESULTS.append((name, bool(cond), str(detail)[:220]))


def _cleanup(owner):
    for pat in (f"program_{owner}.json", f"nursery_{owner}.json",
                f"checkpoint_{owner}_*", f"confirm_{owner}.journal.json",
                f"current_{owner}.json"):
        for f in glob.glob(os.path.join(STATE_DIR, pat)):
            try:
                os.remove(f)
            except FileNotFoundError:
                pass
    d = os.path.join(STATE_DIR, f"ideas_{owner}")
    if os.path.isdir(d):
        shutil.rmtree(d)


def _run(tag, seed):
    """Fresh isolated owner, sentinel slices, one chain."""
    from form.open import Program
    from form.mandell.core_ii_exec import attach
    from form.mandell.executor import execute_seed
    owner = f"T33{tag}{uuid.uuid4().hex[:8]}"
    _cleanup(owner)
    p = Program(owner)
    st = attach(p)
    st.route = "north"
    st.context = "ctx0"
    st.refs["deep"] = "deep0"
    st.refs["from"] = "from0"
    baseline_before = copy.deepcopy(getattr(st, "diff_baseline", None))
    r = execute_seed(p, seed)
    _cleanup(owner)
    return r, st, baseline_before


def _slices_untouched(st):
    return (st.route == "north" and st.context == "ctx0"
            and st.refs.get("deep") == "deep0"
            and st.refs.get("from") == "from0")


def main():
    # --- five slice-writing flows after a refused atom -----------
    # Bare 55[Set] refuses operand_unspecified (T30); the flow that
    # follows must write nothing, note no mutation, and the next
    # atom still runs (continuation policy unchanged).
    for op, flow_name in ((":", "FlowBy"), ("::", "DeepFlowBy"),
                          (":>", "FlowTowards"), ("<:", "FlowFrom"),
                          ("<:>", "DynamicFlow")):
        r, st, base0 = _run(f"ref{op}", f"55[Set] {op} 70[Count]")
        recs = r.get("atom_results") or []
        _rec(f"t33_refused_no_flow_write[{op}]",
             r.get("ok") is False
             and r.get("error") == "operand_unspecified"
             and _slices_untouched(st),
             f"ok={r.get('ok')} err={r.get('error')} route={st.route} "
             f"ctx={st.context} refs={st.refs}")
        _rec(f"t33_refused_no_mutation_note[{op}]",
             copy.deepcopy(getattr(st, "diff_baseline", None)) == base0
             and flow_name in st.flow_blocked
             and any("write suppressed" in m
                     for m in (r.get("messages") or [])),
             f"blocked={st.flow_blocked}")
        _rec(f"t33_refused_next_atom_still_runs[{op}]",
             len(recs) == 2 and recs[1].get("dell") == 70
             and recs[1].get("ok") is True,
             f"recs={recs}")

    # --- headline: refused Route + DynamicFlow -------------------
    r, st, base0 = _run("headline", "59[Route] <:> 70[Count]")
    _rec("t33_headline_route_refusal_writes_nothing",
         r.get("ok") is False
         and r.get("error") == "operand_unspecified"
         and _slices_untouched(st)
         and copy.deepcopy(getattr(st, "diff_baseline", None)) == base0,
         f"ok={r.get('ok')} err={r.get('error')} route={st.route} "
         f"refs={st.refs}")

    # --- executed failure (not refusal): same gate ---------------
    # G31 T-5a shape: Assert runs and FAILs; the FlowBy bind
    # after it is suppressed (T33 supersedes the T-5a pin that
    # the bind persisted — Director stamp requested at gate).
    r, st, _ = _run("assertfail", "91[Assert] : 70[Count] :: false")
    _rec("t33_executed_failure_no_flow_write",
         r.get("ok") is False and _slices_untouched(st)
         and "FlowBy" in st.flow_blocked,
         f"ok={r.get('ok')} err={r.get('error')} ctx={st.context} "
         f"blocked={st.flow_blocked}")

    # --- lawful-skip predecessor: omission is not failure --------
    # EXEC-03 shape: unchosen Branch arm receipts ok=False,
    # skipped=True, error="". The <:> after the frame must still
    # apply — the gate is prev_flow_ok, not raw last_ok.
    r, st, _ = _run("lawful",
                    "60[Branch] :: false > 55[Set] :: a=1 "
                    "> 61[Join] <:> 70[Count]")
    _rec("t33_lawful_skip_flow_still_applies",
         r.get("ok") is True and st.route == "Count"
         and st.refs.get("from") == "Join" and "a" not in st.store
         and "DynamicFlow" not in st.flow_blocked,
         f"ok={r.get('ok')} route={st.route} refs={st.refs} "
         f"blocked={st.flow_blocked}")

    # --- stated / successful predecessors: writes stand ----------
    r, st, _ = _run("stated", "59[Route] :: north <:> 70[Count]")
    _rec("t33_stated_route_dynamicflow_stands",
         r.get("ok") is True and st.route == "Count"
         and st.refs.get("from") == "Route"
         and "DynamicFlow" not in st.flow_blocked,
         f"ok={r.get('ok')} route={st.route} refs={st.refs}")
    for op, check in (
            (":", lambda st: st.context == "Count"),
            ("::", lambda st: st.refs.get("deep") == "Count"),
            (":>", lambda st: st.route == "Count"),
            ("<:", lambda st: st.refs.get("from") == "Set"),
            ("<:>", lambda st: st.route == "Count"
             and st.refs.get("from") == "Set")):
        r, st, _ = _run(f"ok{op}", f"55[Set] :: A=1 {op} 70[Count]")
        _rec(f"t33_successful_flow_write_stands[{op}]",
             r.get("ok") is True and check(st) and st.flow_blocked == [],
             f"ok={r.get('ok')} route={st.route} ctx={st.context} "
             f"refs={st.refs} blocked={st.flow_blocked}")
    # flow-bound Route (:> states the destination, T30) unchanged
    r, st, _ = _run("flowbound", "59[Route] :> 70[Count]")
    _rec("t33_flow_bound_route_unchanged",
         r.get("ok") is True and st.route == "Count",
         f"ok={r.get('ok')} err={r.get('error')} route={st.route}")

    # --- Residual 2 characterization ONLY (ruling pending) -------
    # P6-05: Translate no longer inherits the trailing A=1 as its
    # payload, so it refuses nothing_to_translate (was
    # intent_unknown under label bleed); the
    # embedded Set executes as an ordinary chain atom (A=1). The
    # :: deep bind is a flow write after a refusal, so T33 gates
    # it; whether the Set should execute at all is the open
    # contract question — pinned, not decided, here.
    r, st, _ = _run("embedded", "45[Translate] :: 55[Set] :: A=1")
    recs = r.get("atom_results") or []
    _rec("t33_embedded_set_characterization",
         r.get("ok") is False and r.get("error") == "nothing_to_translate"
         and st.store.get("A") == "1"
         and st.refs.get("deep") == "deep0"
         and len(recs) == 2 and recs[1].get("dell") == 55
         and recs[1].get("ok") is True,
         f"ok={r.get('ok')} err={r.get('error')} store={st.store} "
         f"refs={st.refs} recs={recs}")

    ok = all(c for _, c, _ in RESULTS)
    for name, cond, detail in RESULTS:
        print(f"[{'ok' if cond else 'FAIL'}] {name} :: {detail}")
    n = sum(1 for _, c, _ in RESULTS if c)
    print(f"FLOW_WRITE_REFUSAL_T33: {n}/{len(RESULTS)}")
    return ok


def smoke():
    return main()


if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
