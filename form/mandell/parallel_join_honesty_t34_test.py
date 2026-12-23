#!/usr/bin/env python3
"""T34: Parallel 62 / Join 61 operand + policy honesty.

Residual 3 (residual-scout packet, CONFIRMED-BY-CODE at main
2ea69d2; reproduced first-hand at 1351f74):

1. Bare ``62[Parallel]`` fabricated members ``["a", "b"]`` and
   claimed ``Parallel n=2`` — invented operands, the M-05 class
   T30 removed for Set/Route/Group/etc. Now: a Parallel with no
   stated members AND no body refuses typed
   ``operand_unspecified`` (T30 semantics), ``st.parallel``
   unchanged, no pending frame claimed. Stated members
   (``62[Parallel] :: a,b``) still work, and a bare Parallel HEAD
   whose body is stated in the chain takes its members from that
   body (the Route flow-bound-operand shape: the operand is
   stated by the structure, never invented) — EXEC-03/08 frame
   grammar and sequential failure isolation are preserved.
2. ``61[Join] :: anny`` silently degraded to ``all`` semantics.
   Now the policy is validated in {all, any} (bare = all, the
   Step 11 settlement) and an unknown policy refuses typed
   ``join_policy_unknown:<policy>`` with zero mutation.
3. A zero-executed Join stays ok per the Step 11 settlement, but
   the message and receipt now name ``executed=<n>`` and, when
   n == 0, ``zero_executed`` — incoming>0 with executed=0 (all
   skipped) no longer reads like a judged pass.

Also closed here, same mechanism: the seed trailing-label
fallback polluted both operands (``... >> 55[Set] :: b=2`` made
Parallel members ``['b=2']`` and Join ``policy=b=2``). Dell 61/62
payloads are the atom's own label (or its term variant), never
the seed's trailing label.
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
    RESULTS.append((name, bool(cond), str(detail)[:240]))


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


def _run(tag, seed, preset=None):
    """Fresh isolated owner, sentinel slices, one chain."""
    from form.open import Program
    from form.mandell.core_ii_exec import attach
    from form.mandell.executor import execute_seed
    owner = f"T34{tag}{uuid.uuid4().hex[:8]}"
    _cleanup(owner)
    p = Program(owner)
    st = attach(p)
    st.parallel = ["sentinel"]
    if preset:
        preset(st)
    r = execute_seed(p, seed)
    _cleanup(owner)
    return r, st


def _msgs(r):
    return [m for m in (r.get("messages") or [])
            if not m.startswith(("--", "Mandell:", "English:",
                                 "Chain atoms"))]


def _recs(r):
    return r.get("atom_results") or []


def _by(r, dell):
    return [x for x in _recs(r) if x.get("dell") == dell]


def main():
    # 1. Bare Parallel: typed refusal, zero mutation, no frame.
    r, st = _run("bare", "62[Parallel]")
    head = _by(r, 62)
    _rec("t34_bare_parallel_refuses_operand_unspecified",
         r.get("ok") is False
         and r.get("error") == "operand_unspecified"
         and len(head) == 1 and head[0].get("ok") is False
         and head[0].get("error") == "operand_unspecified"
         and st.parallel == ["sentinel"]
         and not any(f.get("status") == "pending"
                     for f in st.frames)
         and not any("Parallel n=" in m for m in _msgs(r)),
         f"ok={r.get('ok')} err={r.get('error')} "
         f"parallel={st.parallel} frames={st.frames} "
         f"msgs={_msgs(r)}")

    # 2. Stated members still work; unclosed marking preserved.
    r, st = _run("stated", "62[Parallel] :: a,b")
    head = _by(r, 62)
    _rec("t34_stated_parallel_members_work_unclosed_marked",
         r.get("ok") is True and st.parallel == ["a", "b"]
         and "Parallel n=2 offline_deterministic" in _msgs(r)
         and len(head) == 1 and head[0].get("unclosed") is True,
         f"ok={r.get('ok')} parallel={st.parallel} "
         f"msgs={_msgs(r)} recs={_recs(r)}")

    # 3. Stated members + body + Join: stated members stand.
    r, st = _run("statedbody",
                 "62[Parallel] :: a,b > 55[Set] :: k=A > 61[Join]")
    _rec("t34_stated_parallel_with_body",
         r.get("ok") is True and st.parallel == ["a", "b"]
         and st.store.get("k") == "A"
         and _by(r, 61)[0].get("ok") is True,
         f"ok={r.get('ok')} parallel={st.parallel} "
         f"store={st.store} msgs={_msgs(r)}")

    # 4. Bare Parallel head with a stated body: members are the
    # body atoms (stated by structure), failure isolation holds
    # (sibling still runs, sequential — Dell 62 is NOT
    # concurrent), Join all fails, root cause kept.
    r, st = _run("bodyfail",
                 # P6-04: term-as-condition (91[false]) no longer states a
    # condition; the stated shape is the segment label.
                 "62[Parallel] > 91[Assert] :: false > 80[TrueArm] > 61[Join]")
    join = _by(r, 61)
    _rec("t34_bare_parallel_body_members_failure_isolation",
         r.get("ok") is False and r.get("error") == "assert_fail"
         and st.parallel == ["Assert", "TrueArm"]
         and st.context == "TrueArm"
         and len(join) == 1 and join[0].get("ok") is False
         and join[0].get("error") == "join_fail"
         and join[0].get("executed") == 2
         and join[0].get("zero_executed") is False,
         f"ok={r.get('ok')} err={r.get('error')} "
         f"parallel={st.parallel} ctx={st.context} "
         f"msgs={_msgs(r)} recs={_recs(r)}")

    # 5. Bare empty Parallel frame: head refuses; the closing
    # Join never settles a vacuous ok over the failed frame
    # (EXEC-08 shape). Supersedes frame_guarantees J2P.
    r, st = _run("emptyframe", "62[Parallel] > 61[Join]")
    join = _by(r, 61)
    _rec("t34_bare_empty_parallel_frame_join_fails",
         r.get("ok") is False
         and r.get("error") == "operand_unspecified"
         and st.parallel == ["sentinel"]
         and len(join) == 1 and join[0].get("ok") is False,
         f"ok={r.get('ok')} err={r.get('error')} "
         f"parallel={st.parallel} msgs={_msgs(r)} "
         f"recs={_recs(r)}")

    # 6. EXEC-03 preserved + trailing-label pollution closed:
    # the seed label b=2 is neither Parallel members nor Join
    # policy; the lawful Branch skip still passes FlowThru.
    r, st = _run("e03c",
                 "62[Parallel] > 60[Branch] :: false "
                 "> 55[Set] :: a=1 > 61[Join] > 61[Join] "
                 ">> 55[Set] :: b=2")
    _rec("t34_exec03_parallel_branch_skip_no_label_pollution",
         r.get("ok") is True and st.store.get("b") == "2"
         and "a" not in st.store
         and st.parallel == ["Branch", "Set", "Join"]
         and not any("policy=b=2" in m for m in _msgs(r))
         and any(m.startswith("Join policy=all") for m in _msgs(r)),
         f"ok={r.get('ok')} store={st.store} "
         f"parallel={st.parallel} msgs={_msgs(r)}")

    # 7. Unknown Join policy (stray): typed refusal, zero
    # mutation — last_frame/frames/store/parallel untouched.
    def _preset(st):
        st.last_frame = {"kind": "sequence", "status": "ok",
                         "results": [{"dell": 55, "ok": True}]}
        st.frames = [dict(st.last_frame)]
        st.store["keep"] = "1"
    r, st = _run("anny", "61[Join] :: anny", preset=_preset)
    join = _by(r, 61)
    _rec("t34_join_unknown_policy_refuses_zero_mutation",
         r.get("ok") is False
         and r.get("error") == "join_policy_unknown:anny"
         and len(join) == 1 and join[0].get("ok") is False
         and join[0].get("error") == "join_policy_unknown:anny"
         and st.last_frame.get("kind") == "sequence"
         and len(st.frames) == 1
         and st.store == {"keep": "1"}
         and st.parallel == ["sentinel"],
         f"ok={r.get('ok')} err={r.get('error')} "
         f"last_frame={st.last_frame} frames={len(st.frames)} "
         f"msgs={_msgs(r)}")

    # 8. Unknown policy on a closing Join: typed error named
    # (not masked as join_fail), body work stands, frame fails.
    r, st = _run("annyclose",
                 "63[Sequence] > 55[Set] :: a=1 > 61[Join] :: anny")
    join = _by(r, 61)
    _rec("t34_join_unknown_policy_closing_named_not_masked",
         r.get("ok") is False
         and r.get("error") == "join_policy_unknown:anny"
         and st.store.get("a") == "1"
         and len(join) == 1 and join[0].get("ok") is False
         and join[0].get("error") == "join_policy_unknown:anny"
         and st.last_frame.get("status") == "fail"
         and st.last_frame.get("error")
         == "join_policy_unknown:anny",
         f"ok={r.get('ok')} err={r.get('error')} "
         f"store={st.store} last_frame={st.last_frame} "
         f"msgs={_msgs(r)}")

    # 9. Term-variant unknown policy refuses the same way.
    r, st = _run("annyterm", "61[anny]", preset=_preset)
    _rec("t34_join_unknown_policy_term_variant_refuses",
         r.get("ok") is False
         and r.get("error") == "join_policy_unknown:anny"
         and st.last_frame.get("kind") == "sequence",
         f"ok={r.get('ok')} err={r.get('error')} msgs={_msgs(r)}")

    # 10. Valid policies: bare=all, any, case-insensitive ANY.
    r1, _ = _run("polall", "63[Sequence] > 55[Set] :: a=1 "
                           "> 61[Join] :: all")
    r2, _ = _run("polany", "63[Sequence] > 86[Delete] :: miss "
                           "> 55[Set] :: a=1 > 61[any]")
    r3, _ = _run("polANY", "63[Sequence] > 86[Delete] :: miss "
                           "> 55[Set] :: a=1 > 61[Join] :: ANY")
    _rec("t34_join_valid_policies_all_any_case_insensitive",
         r1.get("ok") is True
         and _by(r2, 61)[0].get("ok") is True
         and _by(r3, 61)[0].get("ok") is True
         and any(m.startswith("Join policy=any")
                 for m in _msgs(r3)),
         f"r1={r1.get('ok')} r2={_msgs(r2)} r3={_msgs(r3)}")

    # 11. Zero-executed Join (zero-iteration While): ok per
    # Step 11, message + receipt name executed=0/zero_executed.
    r, st = _run("zero",
                 "65[While] :: false > 55[Set] :: a=1 > 61[Join]")
    join = _by(r, 61)
    _rec("t34_zero_executed_join_ok_and_named",
         r.get("ok") is True and len(join) == 1
         and join[0].get("ok") is True
         and join[0].get("executed") == 0
         and join[0].get("zero_executed") is True
         and any("executed=0" in m and "zero_executed" in m
                 for m in _msgs(r)),
         f"ok={r.get('ok')} msgs={_msgs(r)} recs={_recs(r)}")

    # 12. Lawful-skip Join (EXEC-03 Branch arm): ok, named zero.
    r, st = _run("lawfulskip",
                 "60[Branch] :: false > 55[Set] :: a=1 > 61[Join]")
    join = _by(r, 61)
    _rec("t34_lawful_skip_join_ok_zero_named",
         r.get("ok") is True and len(join) == 1
         and join[0].get("ok") is True
         and join[0].get("executed") == 0
         and join[0].get("zero_executed") is True
         and any("zero_executed" in m for m in _msgs(r)),
         f"ok={r.get('ok')} msgs={_msgs(r)} recs={_recs(r)}")

    # 13. Stray bare Join: Step 11 ok + stray marking preserved,
    # zero-executed named on message and receipt.
    r, st = _run("stray", "61[Join]")
    join = _by(r, 61)
    _rec("t34_stray_join_settlement_marked_zero_named",
         r.get("ok") is True and len(join) == 1
         and join[0].get("ok") is True
         and join[0].get("stray_join") is True
         and join[0].get("executed") == 0
         and join[0].get("zero_executed") is True
         and any("executed=0" in m and "zero_executed" in m
                 for m in _msgs(r)),
         f"ok={r.get('ok')} msgs={_msgs(r)} recs={_recs(r)}")

    # 14. Nonzero executed count named; no zero token.
    r, st = _run("counted",
                 "63[Sequence] > 55[Set] :: a=1 > 55[Set] :: b=2 "
                 "> 61[Join]")
    join = _by(r, 61)
    _rec("t34_join_executed_count_named_nonzero",
         r.get("ok") is True and len(join) == 1
         and join[0].get("executed") == 2
         and join[0].get("zero_executed") is False
         and any("executed=2" in m and "zero_executed" not in m
                 for m in _msgs(r) if m.startswith("Join ")),
         f"ok={r.get('ok')} msgs={_msgs(r)} recs={_recs(r)}")

    # 15. EXEC-08 preserved: Join after a refused Parallel head
    # (typed-args gate) never vacuously ok.
    r, st = _run("e08", '62[Parallel](bogus="x") > 55[Set] :: a=1 '
                        "> 61[Join]")
    join = _by(r, 61)
    _rec("t34_exec08_join_after_head_refusal_not_ok",
         r.get("ok") is False and len(join) == 1
         and join[0].get("ok") is False
         and "a" not in st.store
         and str(r.get("error", "")).startswith("UNSUPPORTED_ARGS"),
         f"ok={r.get('ok')} err={r.get('error')} "
         f"store={st.store} recs={_recs(r)}")

    # 16. any over zero executed: ok per settlement, named zero.
    r, st = _run("anyzero", "63[Sequence] > 61[any]")
    join = _by(r, 61)
    _rec("t34_join_any_zero_executed_ok_named",
         r.get("ok") is True and len(join) == 1
         and join[0].get("ok") is True
         and join[0].get("executed") == 0
         and join[0].get("zero_executed") is True,
         f"ok={r.get('ok')} msgs={_msgs(r)} recs={_recs(r)}")

    ok = all(c for _, c, _ in RESULTS)
    for name, cond, detail in RESULTS:
        print(f"[{'ok' if cond else 'FAIL'}] {name} :: {detail}")
    n = sum(1 for _, c, _ in RESULTS if c)
    print(f"PARALLEL_JOIN_HONESTY_T34: {n}/{len(RESULTS)}")
    return ok


def smoke():
    return main()


if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
