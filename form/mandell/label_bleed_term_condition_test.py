#!/usr/bin/env python3
"""P6-04 / P6-05 intake honesty (186 queue area 2 remainder).

P6-05 label bleed: a segment label belongs to its own atom only.
Before this suite, chain_exec._eff_label fell back to Seed.label
(the LAST segment's label) for every unlabeled atom, so trailing
words silently became an earlier atom's condition/operand
(91[Assert] >> 70[Count] :: true asserted true; a bare Set wrote
the trailing b=2; a bare Route routed north). T34 had carved out
61/62 only. Now own-label-only for every consumer; single-atom
and last-atom labels are unchanged by construction. The lawful
shape for a stated condition is the segment label on its own
atom: 91[Assert] :: true >> 70[Count].

P6-04 term-as-condition: a term variant (91[true], 92[allow],
60[N]) is a name, not a stated condition. On verdict/control
Dells (57 Compare, 60 Branch, 64 Until, 65 While, 73 Threshold,
91 Assert, 92 Guard) the term variant no longer becomes the
condition and never overrides the atom's own segment label;
the bare-atom law then applies (condition_missing /
operand_unspecified / bare-Until zero-iteration). Term-as-operand
spellings on non-verdict Dells stay designed (61[any] Join
policy, 59[north] Route, 82[crew] Group) and are pinned here.

M-05/M-14 boundary pins: bare Parallel refuses
operand_unspecified (T34), vacuous quantifiers refuse
vacuous_verdict (T30) — re-pinned beside the bleed fix so the
boundary receipt has one home. Named designed defaults (53
Scope plane, 61 Join all/zero_executed, 64 Until zero-iteration,
100 Omega complete) are defaults stated in code, not invented
operands; bleed must not replace them.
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
    from form.mandell.core_ii_exec import attach
    from form.mandell.executor import execute_seed

    owner = "P6LabelTerm"
    p = _fresh(owner)
    st = attach(p)
    st.store["N"] = "5"

    # --- P6-05: trailing label is the LAST atom's, nobody else's --
    before = dict(st.store)
    r = execute_seed(p, "91[Assert] >> 70[Count] :: true")
    _rec("p605_assert_trailing_true_refuses",
         r.get("ok") is False and r.get("error") == "condition_missing"
         and 70 in (r.get("chain_skipped") or [])
         and dict(st.store) == before,
         f"ok={r.get('ok')} err={r.get('error')} ran={r.get('chain_ran')}")
    r = execute_seed(p, "91[Assert] :: true >> 70[Count]")
    _rec("p605_assert_own_label_true_ok",
         r.get("ok") is True and r.get("chain_ran") == [91, 70],
         f"ok={r.get('ok')} err={r.get('error')}")
    r = execute_seed(p, "92[Guard] > 55[Set] :: k=v")
    _rec("p605_guard_no_bleed_set_own_label",
         r.get("error") == "condition_missing"
         and st.store.get("k") == "v",
         f"err={r.get('error')} k={st.store.get('k')}")
    r = execute_seed(p, "55[Set] > 70[Count] :: b=2")
    _rec("p605_set_trailing_refuses_no_write",
         r.get("ok") is False and "b" not in st.store
         and any(a.get("error") == "operand_unspecified"
                 for a in (r.get("atom_results") or [])),
         f"ok={r.get('ok')} store_b={st.store.get('b')}")
    route_before = st.route
    r = execute_seed(p, "59[Route] > 70[Count] :: north")
    _rec("p605_route_trailing_refuses",
         r.get("ok") is False and st.route == route_before,
         f"ok={r.get('ok')} route={st.route}")
    r = execute_seed(p, "53[Scope] > 70[Count] :: nowhere")
    _rec("p605_scope_bare_default_not_bled",
         r.get("ok") is True and st.scope == "plane",
         f"ok={r.get('ok')} err={r.get('error')} scope={st.scope}")
    r = execute_seed(p, "100[Omega] > 70[Count] :: max=1")
    _rec("p605_omega_bare_bound_not_bled",
         r.get("ok") is True,
         f"ok={r.get('ok')} err={r.get('error')}")
    r = execute_seed(p, "13[Loop] > 70[Count] :: 3")
    _rec("p605_loop_count_not_bled",
         (r.get("chain_ran") or []).count(70) == 1,
         f"ran={r.get('chain_ran')}")
    r = execute_seed(p, "65[While] > 55[Set] :: a=1 > 61[Join] :: false")
    _rec("p605_while_trailing_false_not_condition",
         "a" not in st.store
         and any("condition_missing" in str(a.get("error"))
                 for a in (r.get("atom_results") or [])),
         f"ok={r.get('ok')} err={r.get('error')} a={st.store.get('a')} "
         f"atoms={[(a.get('dell'), a.get('error')) for a in (r.get('atom_results') or [])]}")
    r = execute_seed(
        p, '55[Set](key="a", value="1") > 70[Count] :: other=9')
    _rec("p605_typed_args_no_bled_conflict",
         r.get("ok") is True and st.store.get("a") == "1"
         and "other" not in st.store,
         f"ok={r.get('ok')} err={r.get('error')} a={st.store.get('a')}")
    # preserved: single-atom and last-atom own labels unchanged
    r = execute_seed(p, "55[Set] :: solo=1")
    _rec("p605_single_atom_label_ok",
         r.get("ok") and st.store.get("solo") == "1")
    r = execute_seed(p, "70[Count] > 55[Set] :: last=2")
    _rec("p605_last_atom_label_ok",
         r.get("ok") and st.store.get("last") == "2")

    # --- P6-04: term variant is not a stated condition -----------
    for seed, err in (("91[true]", "condition_missing"),
                      ("91[ok]", "condition_missing"),
                      ("91[N]", "condition_missing"),
                      ("92[allow]", "condition_missing"),
                      ("92[deny]", "condition_missing"),
                      ("57[true]", "condition_missing"),
                      ("73[true]", "operand_unspecified")):
        before = dict(st.store)
        r = execute_seed(p, seed)
        _rec(f"p604_term_not_condition[{seed}]",
             r.get("ok") is False and r.get("error") == err
             and dict(st.store) == before,
             f"ok={r.get('ok')} err={r.get('error')}")
    r = execute_seed(p, "60[true] > 55[Set] :: br=1 > 61[Join]")
    _rec("p604_branch_term_not_condition",
         r.get("ok") is False and "br" not in st.store,
         f"ok={r.get('ok')} err={r.get('error')}")
    r = execute_seed(p, "65[false] > 55[Set] :: wh=1 > 61[Join]")
    _rec("p604_while_term_not_condition",
         r.get("ok") is False and "wh" not in st.store,
         f"ok={r.get('ok')} err={r.get('error')}")
    r = execute_seed(p, "64[true] > 55[Set] :: un=1 > 61[Join]")
    _rec("p604_until_term_bare_zero_iteration",
         "un" not in st.store
         and (st.last_frame or {}).get("condition") == "",
         f"ok={r.get('ok')} frame_cond="
         f"{(st.last_frame or {}).get('condition')!r}")
    # own segment label wins over term variant (never overridden)
    r = execute_seed(p, "91[true] :: false")
    _rec("p604_label_wins_over_term_assert",
         r.get("ok") is False and r.get("error") == "assert_fail",
         f"ok={r.get('ok')} err={r.get('error')}")
    r = execute_seed(p, "60[false] :: true > 55[Set] :: bw=1 > 61[Join]")
    _rec("p604_label_wins_over_term_branch",
         st.store.get("bw") == "1",
         f"ok={r.get('ok')} bw={st.store.get('bw')}")
    # preserved designed term-operand spellings (non-verdict)
    r = execute_seed(p, "61[any]")
    _rec("p604_join_any_term_preserved", r.get("ok") is True,
         f"err={r.get('error')}")
    r = execute_seed(p, "59[north]")
    _rec("p604_route_term_preserved",
         r.get("ok") and st.route == "north", f"route={st.route}")
    st.selected = ["solo"]
    r = execute_seed(p, "82[crew]")
    _rec("p604_group_term_preserved",
         r.get("ok") and st.groups.get("crew") == ["solo"],
         f"crew={st.groups.get('crew')}")
    st.selected = []

    # --- M-05/M-14 boundary re-pins beside the bleed fix ---------
    r = execute_seed(p, "62[Parallel]")
    _rec("m05_bare_parallel_refuses",
         r.get("ok") is False
         and r.get("error") == "operand_unspecified",
         f"ok={r.get('ok')} err={r.get('error')}")
    for seed in ("67[Any]", "68[All]", "69[None]"):
        r = execute_seed(p, seed)
        _rec(f"m14_vacuous_refuses[{seed}]",
             r.get("ok") is False
             and r.get("error") == "vacuous_verdict",
             f"ok={r.get('ok')} err={r.get('error')}")
    _cleanup(owner)

    ok = all(c for _, c, _ in RESULTS)
    for name, cond, detail in RESULTS:
        print(f"[{'ok' if cond else 'FAIL'}] {name} :: {detail}")
    n = sum(1 for _, c, _ in RESULTS if c)
    print(f"LABEL_BLEED_TERM_CONDITION: {n}/{len(RESULTS)}")
    return ok


def smoke():
    return main()


if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
