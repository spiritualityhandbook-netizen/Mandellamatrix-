#!/usr/bin/env python3
"""Tier B item 6 slice (T30): Mandell term/operand honesty.

M-12: Bridge/Dell 45 never report ok=True for UNKNOWN English.
M-05 slice: bare atoms never invent operands (Set value=1,
Route primary, Weight target=1.0, Reference (none), Group=all
units, Copy object, Define def) — missing operand is a typed
refusal (operand_unspecified, the DD-44 Limit pattern), zero
mutation. A stated selection remains a stated operand (Copy/
Reference/Group fall back to selected[0]/selected, never to an
invented name or to all units). Coordinator semantics (CI repair):
a NAMED Group with no selection is a stated operand — it creates
that named EMPTY group and invents no members (the scope-creation
idiom); only the bare unnamed Group refuses. A flow-bound Route
(59[Route] :> 70[Count]) has its destination stated by the :>
operator (the next term), so it is allowed; a bare Route, or one
followed by a plain >, still refuses. Key-only Set (55[done])
stays refused — callers state 55[Set] :: done=1.
M-14 slice: vacuous quantifier/threshold verdicts never stamp
matched=True (All/None/Any over an empty selection, bare
Threshold gte:count 0). Compare/Assert/Guard bare already
refuse (P6-02) — pinned here.
Out of slice (core_ii_exec, #596 lane): Parallel 62 / Join 61.
"""
from __future__ import annotations

import glob
import os
import shutil

RESULTS = []
STATE_DIR = os.path.join(os.path.dirname(__file__), "..", "state")


def _rec(name, cond, detail=""):
    RESULTS.append((name, bool(cond), str(detail)))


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


def _fresh(owner):
    _cleanup(owner)
    from form.open import Program
    return Program(owner)


def main():
    from form.mandell.bridge import bridge
    from form.mandell.core_ii_exec import attach
    from form.mandell.executor import execute_seed
    from form.mandell.predicate import eval_predicate

    # --- M-12 bridge honesty -------------------------------------
    rep = bridge("flibberty gibbet")
    _rec("m12_bridge_unknown_not_ok",
         rep.get("ok") is False and rep.get("intent_action") == "unknown"
         and rep.get("error") == "intent_unknown", str(rep)[:120])
    rep = bridge("")
    _rec("m12_bridge_empty_not_ok",
         rep.get("ok") is False
         and rep.get("error") == "nothing_to_translate", str(rep)[:120])
    rep = bridge("show status")
    _rec("m12_bridge_known_still_ok",
         rep.get("ok") is True and rep.get("mandel") == "09[Show]",
         str(rep)[:120])

    owner = "T30Honesty"
    p = _fresh(owner)
    st = attach(p)

    r = execute_seed(p, "45[Translate] :: flibberty gibbet")
    _rec("m12_dell45_unknown_refuses",
         r.get("ok") is False and r.get("error") == "intent_unknown"
         and any("UNKNOWN" in m for m in (r.get("messages") or [])),
         f"ok={r.get('ok')} err={r.get('error')}")
    r = execute_seed(p, "45[Translate] :: never create a bomb")
    _rec("m12_dell45_negated_unknown_refuses",
         r.get("ok") is False and r.get("error") == "intent_unknown",
         f"ok={r.get('ok')} err={r.get('error')}")
    r = execute_seed(p, "45[Translate] :: create a garden")
    _rec("m12_dell45_known_still_ok", r.get("ok") is True,
         f"ok={r.get('ok')} err={r.get('error')}")

    # --- M-05 bare atoms invent nothing --------------------------
    route_before = st.route
    bare = [
        ("55[Set]", lambda: "value" not in st.store),
        ("55[Set] :: flag", lambda: "flag" not in st.store),
        ("59[Route]", lambda: st.route == route_before),
        ("74[Weight]", lambda: "target" not in st.weights),
        ("74[Weight] :: alpha", lambda: "alpha" not in st.weights),
        ("81[Reference]", lambda: "ref" not in st.refs),
        ("82[Group]", lambda: "group" not in st.groups),
        ("55[done]", lambda: "done" not in st.store),
        ("84[Copy]", lambda: "copy_object" not in st.store),
        ("97[Define]", lambda: "def" not in st.defs),
    ]
    for seed, untouched in bare:
        r = execute_seed(p, seed)
        _rec(f"m05_bare_refuses[{seed}]",
             r.get("ok") is False
             and r.get("error") == "operand_unspecified" and untouched(),
             f"ok={r.get('ok')} err={r.get('error')}")

    # stated operands still work (positive controls)
    r = execute_seed(p, "55[Set] :: A=hello")
    _rec("m05_set_stated_ok", r.get("ok") and st.store.get("A") == "hello")
    r = execute_seed(p, "55[Set] :: B=")
    _rec("m05_set_stated_empty_ok", r.get("ok") and st.store.get("B") == "")
    r = execute_seed(p, "59[Route] :: north")
    _rec("m05_route_stated_ok", r.get("ok") and st.route == "north")
    # flow-bound Route: :> states the destination (next term)
    r = execute_seed(p, "59[Route] :> 70[Count]")
    _rec("m05_route_flow_bound_ok",
         r.get("ok") and st.route == "Count",
         f"ok={r.get('ok')} err={r.get('error')} route={st.route}")
    # plain > states no destination: bare Route still refuses
    r = execute_seed(p, "59[Route] > 70[Count]")
    _rec("m05_route_plain_flow_refuses",
         r.get("ok") is False
         and r.get("error") == "operand_unspecified"
         and st.route == "Count",
         f"ok={r.get('ok')} err={r.get('error')} route={st.route}")
    r = execute_seed(p, "55[Set] :: done=1")
    _rec("m05_set_done_stated_ok",
         r.get("ok") and st.store.get("done") == "1")
    r = execute_seed(p, "74[Weight] :: alpha=2.5")
    _rec("m05_weight_stated_ok",
         r.get("ok") and st.weights.get("alpha") == 2.5)
    r = execute_seed(p, "97[Define] :: widget=a thing")
    _rec("m05_define_stated_ok",
         r.get("ok") and st.defs.get("widget") == "a thing")
    # named Group, no selection: stated name creates EMPTY group
    st.selected = []
    r = execute_seed(p, "82[Group] :: crew")
    _rec("m05_group_named_empty_ok",
         r.get("ok") and st.groups.get("crew") == [],
         f"ok={r.get('ok')} err={r.get('error')} crew={st.groups.get('crew')}")
    st.selected = ["A"]
    r = execute_seed(p, "84[Copy]")
    _rec("m05_copy_selected_operand_ok",
         r.get("ok") and st.store.get("copy_A") == "hello")
    r = execute_seed(p, "81[Reference]")
    _rec("m05_reference_selected_operand_ok",
         r.get("ok") and st.refs.get("A") == "A")
    r = execute_seed(p, "82[Group] :: crew")
    _rec("m05_group_selected_members_ok",
         r.get("ok") and st.groups.get("crew") == ["A"])
    st.selected = []

    # --- M-14 vacuous verdicts never PASS ------------------------
    for seed in ("67[Any]", "68[All]", "69[None]"):
        r = execute_seed(p, seed)
        lr = st.last_result or {}
        _rec(f"m14_vacuous_quantifier_refuses[{seed}]",
             r.get("ok") is False and r.get("error") == "vacuous_verdict"
             and lr.get("matched") is False
             and lr.get("error") == "vacuous_verdict",
             f"ok={r.get('ok')} err={r.get('error')} lr={lr.get('matched')}")
    r = execute_seed(p, "73[Threshold]")
    lr = st.last_result or {}
    _rec("m14_bare_threshold_refuses",
         r.get("ok") is False and r.get("error") == "operand_unspecified"
         and lr.get("matched") is False,
         f"ok={r.get('ok')} err={r.get('error')}")
    st.selected = ["alpha"]
    r = execute_seed(p, "68[All] :: alpha")
    _rec("m14_all_stated_selection_ok",
         r.get("ok") and (st.last_result or {}).get("matched") is True)
    r = execute_seed(p, "69[None] :: gamma")
    _rec("m14_none_stated_selection_ok",
         r.get("ok") and (st.last_result or {}).get("matched") is True)
    st.selected = []
    r = execute_seed(p, "73[Threshold] :: gte:count 0")
    _rec("m14_threshold_stated_ok", r.get("ok") is True,
         f"ok={r.get('ok')} err={r.get('error')}")

    # already-honest surfaces pinned (P6-02/P6-03/T23)
    for seed in ("57[Compare]", "91[Assert]", "92[Guard]"):
        r = execute_seed(p, seed)
        _rec(f"m14_bare_verdict_refuses[{seed}]",
             r.get("ok") is False and r.get("error") == "condition_missing",
             f"ok={r.get('ok')} err={r.get('error')}")
    _rec("m14_predicate_eq_under_arity",
         eval_predicate(st, p, "eq:").get("error") == "condition_missing")
    _rec("m14_predicate_all_empty_selection",
         eval_predicate(st, p, "all: alpha").get("error")
         == "condition_unknown")
    _cleanup(owner)

    ok = all(c for _, c, _ in RESULTS)
    for name, cond, detail in RESULTS:
        print(f"[{'ok' if cond else 'FAIL'}] {name} :: {detail}")
    n = sum(1 for _, c, _ in RESULTS if c)
    print(f"TERM_OPERAND_HONESTY_T30: {n}/{len(RESULTS)}")
    return ok


def smoke():
    return main()


if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
