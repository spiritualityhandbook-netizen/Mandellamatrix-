#!/usr/bin/env python3
"""Tier B item 5 — executor flow/receipt honesty (EXEC-03/05/07/08/10).

Contract pinned here (studio audit Dept 2, public entry path):
  EXEC-03  A lawful conditional skip inside a control frame never
           reads as failure to a FlowThru (>>) sibling: the sibling
           runs and the chain verdict stays honest. A real executed
           failure inside the frame still blocks FlowThru.
  EXEC-05  depth_bound receipts EVERY occurrence in the refused
           frame (head, body, inner heads/Joins, closing Join) in
           atom order; atoms after the frame keep sibling policy.
  EXEC-07  A Simulate refusal receipts every consumed operand
           occurrence as skipped with the refusal reason; nothing
           executes live.
  EXEC-08  The Join closing a frame whose head was refused is
           never vacuously ok: ok=False, frame/chain keep the
           head's root-cause error.
  EXEC-10  Unbalanced control text is never silent: a stray/extra
           Join receipt is marked stray_join with its incoming
           basis (empty-set Join success itself is the Step 11
           settlement, preserved), and a control head with no
           closing Join is marked unclosed on its receipt and
           frame. Balanced frames carry neither mark.

Isolation: uuid-unique owners; no live Nursery mutation beyond the
fresh owner's own program state.
"""
from __future__ import annotations

import uuid

CHECKS: list = []


def check(name, cond, detail=""):
    CHECKS.append((name, bool(cond), str(detail or "")))
    if not cond:
        print(f"FAIL {name} :: {detail}")


def run(tag, line):
    from form.open import open_program
    from form.mandell.core_ii_exec import attach
    from form.mandell.executor import execute_seed
    p = open_program(f"efrh_{tag}_{uuid.uuid4().hex[:12]}")
    attach(p)
    out = execute_seed(p, line)
    return p, out, p.core_ii


def recs(out):
    return out.get("atom_results") or []


def by_dell(out, n):
    return [r for r in recs(out) if r.get("dell") == n]


def main():
    # EXEC-03: lawful Branch skip, FlowThru sibling must run.
    _, out, st = run("e03a", "60[Branch] :: false > 55[Set] :: a=1 "
                             "> 61[Join] >> 55[Set] :: b=2")
    check("EXEC03.branch_skip_flowthru_runs",
          out.get("ok") is True and st.store.get("b") == "2"
          and "a" not in st.store, f"ok={out.get('ok')} store={st.store} recs={recs(out)}")
    # EXEC-03 sibling: zero-iteration While.
    _, out, st = run("e03b", "65[While] :: false > 55[Set] :: a=1 "
                             "> 61[Join] >> 55[Set] :: b=2")
    check("EXEC03.while_zero_flowthru_runs",
          out.get("ok") is True and st.store.get("b") == "2",
          f"ok={out.get('ok')} store={st.store} recs={recs(out)}")
    # EXEC-03 sibling: Parallel wrapping a lawful Branch skip.
    _, out, st = run("e03c", "62[Parallel] > 60[Branch] :: false "
                             "> 55[Set] :: a=1 > 61[Join] > 61[Join] "
                             ">> 55[Set] :: b=2")
    check("EXEC03.parallel_branch_skip_flowthru_runs",
          out.get("ok") is True and st.store.get("b") == "2",
          f"ok={out.get('ok')} store={st.store} recs={recs(out)}")
    # EXEC-03 control: real executed failure still blocks FlowThru.
    _, out, st = run("e03d", "63[Sequence] > 91[Assert] :: false "
                             "> 61[Join] >> 55[Set] :: b=2")
    check("EXEC03.real_failure_still_blocks_flowthru",
          out.get("ok") is False and "b" not in st.store
          and any(r.get("error") == "flow_thru_block" for r in recs(out)),
          f"ok={out.get('ok')} store={st.store} recs={recs(out)}")

    # EXEC-05: 6 nested Sequences + deep Set + 6 Joins + after.
    chain = " > ".join(["63[Sequence]"] * 6 + ["55[Set] :: deep=1"]
                       + ["61[Join]"] * 6 + ["55[Set] :: after=1"])
    _, out, st = run("e05", chain)
    check("EXEC05.depth_bound_chain_honest",
          out.get("ok") is False and out.get("error") == "depth_bound",
          f"ok={out.get('ok')} err={out.get('error')}")
    check("EXEC05.every_occurrence_receipted",
          [r.get("dell") for r in recs(out)]
          == [63, 63, 63, 63, 63, 63, 55, 61, 61, 61, 61, 61, 61, 55],
          f"recs={recs(out)}")
    deep = [r for r in by_dell(out, 55)]
    check("EXEC05.deep_set_skipped_after_runs",
          len(deep) == 2 and deep[0].get("skipped") is True
          and "depth_bound" in str(deep[0].get("reason", ""))
          and deep[1].get("ok") is True
          and st.store.get("after") == "1" and "deep" not in st.store,
          f"deep={deep} store={st.store}")
    check("EXEC05.skipped_list_complete",
          sorted(out.get("chain_skipped") or []) == [55, 61, 61, 63, 63],
          f"skipped={out.get('chain_skipped')} ran={out.get('chain_ran')}")

    # EXEC-07: Simulate refusal receipts consumed operands.
    _, out, st = run("e07a", "31[Simulate] > 55[Set] :: b=2")
    operand = by_dell(out, 55)
    check("EXEC07.simulate_refusal_operand_receipted",
          out.get("ok") is False and len(operand) == 1
          and operand[0].get("skipped") is True
          and "simulate" in str(operand[0].get("reason", "")).lower()
          and "b" not in st.store and 55 in (out.get("chain_skipped") or []),
          f"ok={out.get('ok')} err={out.get('error')} recs={recs(out)} store={st.store}")
    _, out, st = run("e07b", "55[Set] :: a=1 > 31[Simulate] "
                             "> 55[Set] :: b=2 > 55[Set] :: c=3")
    sets = by_dell(out, 55)
    check("EXEC07.mid_chain_operands_all_receipted",
          len(sets) == 3 and sets[0].get("ok") is True
          and all(r.get("skipped") is True for r in sets[1:])
          and st.store.get("a") == "1" and "b" not in st.store
          and "c" not in st.store,
          f"recs={recs(out)} store={st.store}")

    # EXEC-08: Join after control-head refusal never vacuously ok.
    _, out, st = run("e08a", '62[Parallel](bogus="x") > 55[Set] :: a=1 '
                             "> 61[Join]")
    join = by_dell(out, 61)
    check("EXEC08.join_after_head_refusal_not_ok",
          out.get("ok") is False and len(join) == 1
          and join[0].get("ok") is False
          and "a" not in st.store
          and str(out.get("error", "")).startswith("UNSUPPORTED_ARGS"),
          f"ok={out.get('ok')} err={out.get('error')} recs={recs(out)}")
    # EXEC-08 sibling: Branch condition refusal shape.
    _, out, st = run("e08b", "60[Branch] :: false extra > 55[Set] :: a=1 "
                             "> 61[Join]")
    join = by_dell(out, 61)
    check("EXEC08.join_after_condition_refusal_not_ok",
          out.get("ok") is False and len(join) == 1
          and join[0].get("ok") is False and "a" not in st.store,
          f"ok={out.get('ok')} err={out.get('error')} recs={recs(out)}")
    # EXEC-08 control: lawful zero-iteration Join stays ok.
    _, out, st = run("e08c", "65[While] :: false > 55[Set] :: a=1 "
                             "> 61[Join]")
    join = by_dell(out, 61)
    check("EXEC08.lawful_zero_join_still_ok",
          out.get("ok") is True and len(join) == 1
          and join[0].get("ok") is True,
          f"ok={out.get('ok')} recs={recs(out)}")

    # EXEC-10: stray Join marked, Step 11 empty-set ok preserved.
    _, out, st = run("e10a", "61[Join] > 55[Set] :: a=1")
    join = by_dell(out, 61)
    check("EXEC10.stray_join_marked",
          len(join) == 1 and join[0].get("stray_join") is True
          and "stray" in str(join[0].get("reason", "")).lower()
          and st.store.get("a") == "1",
          f"recs={recs(out)} store={st.store}")
    # EXEC-10: extra Join after a closed frame marked stray; the
    # frame's own Join is not.
    _, out, st = run("e10b", "63[Sequence] > 55[Set] :: a=1 > 61[Join] "
                             "> 61[Join] > 55[Set] :: b=2")
    joins = by_dell(out, 61)
    check("EXEC10.extra_join_marked_frame_join_not",
          len(joins) == 2 and not joins[0].get("stray_join")
          and joins[1].get("stray_join") is True
          and st.store.get("b") == "2",
          f"recs={recs(out)} store={st.store}")
    # EXEC-10: missing Join marked unclosed on head receipt + frame.
    _, out, st = run("e10c", "63[Sequence] > 55[Set] :: a=1 "
                             "> 55[Set] :: b=2")
    head = by_dell(out, 63)
    check("EXEC10.missing_join_marked_unclosed",
          len(head) == 1 and head[0].get("unclosed") is True
          and "unclosed" in str(head[0].get("reason", "")).lower()
          and (st.last_frame or {}).get("unclosed") is True
          and st.store.get("a") == "1" and st.store.get("b") == "2",
          f"recs={recs(out)} frame={st.last_frame} store={st.store}")
    # EXEC-10 control: balanced frame carries neither mark.
    _, out, st = run("e10d", "63[Sequence] > 55[Set] :: a=1 > 61[Join]")
    check("EXEC10.balanced_frame_unmarked",
          out.get("ok") is True
          and not any(r.get("stray_join") or r.get("unclosed")
                      for r in recs(out))
          and not (st.last_frame or {}).get("unclosed"),
          f"recs={recs(out)} frame={st.last_frame}")

    passed = sum(1 for _, ok, _ in CHECKS if ok)
    print(f"EXECUTOR_FLOW_RECEIPT_HONESTY: {passed} passed, "
          f"{len(CHECKS) - passed} failed")
    print(f"EXECUTOR_FLOW_RECEIPT_HONESTY: {passed}/{len(CHECKS)}")
    return 0 if passed == len(CHECKS) else 1


def smoke():
    try:
        main()
    except Exception:
        return False
    return all(ok for _, ok, _ in CHECKS)


if __name__ == "__main__":
    raise SystemExit(main())
