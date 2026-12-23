#!/usr/bin/env python3
"""Checkpoint restore fidelity — Delta <<[Delta], Omega shot(),
and Try -> Omega -> Revert through the _ckpt frame.

Defect: CoreIIState.snap() omitted weights/refs/causes/deps that
spectrum_ops._restore reads (Revert wiped them), shallow-copied store
(nested values aliased live state), and stored staged as a bare
count. Repair: snap() is a deep-copied superset; _restore restores
extra fields when present and leaves current values untouched for
old snapshots that never recorded them.
"""
from __future__ import annotations

import uuid

CHECKS = []


def check(name, cond, detail=""):
    CHECKS.append((name, bool(cond), str(detail or "")))
    if not cond:
        print(f"FAIL {name} :: {detail}")


def _fresh(tag):
    from form.open import open_program
    from form.mandell.core_ii_exec import attach
    p = open_program(f"ckpt_{tag}_{uuid.uuid4().hex[:10]}")
    return p, attach(p)


def _seed_state(st):
    st.weights = {"a": 1.5}
    st.refs = {"r": "x"}
    st.causes = [("a", "b")]
    st.deps = [("c", "d")]
    st.staged = [{"op": "commit", "id": "tx0"}]
    st.store = {"nested": {"k": [1, 2]}, "plain": "v1"}
    st.limit = "limit-a"
    st.parallel = ["a", "b"]


def _mutate(st):
    st.weights.clear()
    st.refs.clear()
    st.causes.clear()
    st.deps.clear()
    st.staged.clear()
    st.store["nested"]["k"].append(99)
    st.store["plain"] = "v2"
    st.limit = "limit-b"
    st.parallel = ["z"]


def _assert_restored(tag, st):
    check(f"{tag}.weights", st.weights == {"a": 1.5}, st.weights)
    check(f"{tag}.refs", st.refs == {"r": "x"}, st.refs)
    check(f"{tag}.causes", st.causes == [("a", "b")], st.causes)
    check(f"{tag}.deps", st.deps == [("c", "d")], st.deps)
    check(f"{tag}.staged_full",
          st.staged == [{"op": "commit", "id": "tx0"}], st.staged)
    check(f"{tag}.store_deepcopy",
          st.store == {"nested": {"k": [1, 2]}, "plain": "v1"}, st.store)
    check(f"{tag}.limit", st.limit == "limit-a", st.limit)
    check(f"{tag}.parallel", st.parallel == ["a", "b"], st.parallel)


def smoke() -> bool:
    CHECKS.clear()
    from form.mandell.executor import execute_seed
    from form.mandell.spectrum_ops import _restore

    # Delta checkpoint via the public seed door, then mutate + Revert.
    p, st = _fresh("delta")
    _seed_state(st)
    r = execute_seed(p, "70[Count] <<[Delta] 70[Count]")
    check("delta.checkpoint_taken",
          bool(r.get("ok")) and len(st.snapshots) == 1,
          f"ok={r.get('ok')} snapshots={len(st.snapshots)}")
    snap = st.snapshots[-1]
    check("delta.snap_superset",
          all(k in snap for k in
              ("weights", "refs", "causes", "deps", "staged",
               "omega", "limit", "parallel"))
          and isinstance(snap["staged"], list),
          sorted(snap))
    _mutate(st)
    r = execute_seed(p, "96[Revert]")
    check("delta.revert_ok", bool(r.get("ok")), r.get("error"))
    _assert_restored("delta", st)

    # Omega shot() variant: 100[Omega] checkpoints before closing;
    # Revert restores the named working-state scope (snap() fields)
    # and reopens the close — history/identity fields are not
    # rewound (see snap() comment).
    p, st = _fresh("omega")
    _seed_state(st)
    r = execute_seed(p, "100[Omega]:: max=3")
    check("omega.close_ok",
          bool(r.get("ok")) and st.omega.get("closed") is True
          and len(st.snapshots) == 1,
          f"ok={r.get('ok')} omega={st.omega} "
          f"snapshots={len(st.snapshots)}")
    _mutate(st)
    r = execute_seed(p, "96[Revert]")
    check("omega.revert_ok", bool(r.get("ok")), r.get("error"))
    _assert_restored("omega", st)
    check("omega.reopened", st.omega == {}, st.omega)

    # Old-snapshot compatibility: a pre-fix snap() shape (no
    # weights/refs/causes/deps, staged as count) restores what it
    # recorded and does NOT wipe what it never recorded.
    p, st = _fresh("old")
    _seed_state(st)
    old = {"scope": "plane", "selected": [], "store": {"plain": "old"},
           "groups": {}, "defs": {}, "aliases": {}, "compositions": {},
           "staged": 1, "try_depth": 0, "context": "", "route": "primary",
           "branch": {}, "last_assert": "", "last_guard": "ALLOW",
           "last_frame": {}, "control_steps": 0}
    st.omega = {"bound": "x", "closed": True}
    _restore(st, old)
    check("old.store_restored", st.store == {"plain": "old"}, st.store)
    check("old.weights_kept", st.weights == {"a": 1.5}, st.weights)
    check("old.refs_causes_deps_kept",
          st.refs == {"r": "x"} and st.causes == [("a", "b")]
          and st.deps == [("c", "d")],
          f"{st.refs} {st.causes} {st.deps}")
    check("old.staged_count_kept",
          st.staged == [{"op": "commit", "id": "tx0"}], st.staged)
    check("old.omega_limit_parallel_kept",
          st.omega == {"bound": "x", "closed": True}
          and st.limit == "limit-a" and st.parallel == ["a", "b"],
          f"{st.omega} {st.limit} {st.parallel}")

    # Try -> Omega -> Revert: the _ckpt Try frame carries
    # omega/limit/parallel, so Revert reopens the Omega close
    # and restores limit/parallel exactly as the snapshot
    # legs above do (one checkpoint semantics).
    p, st = _fresh("tryomega")
    _seed_state(st)
    r = execute_seed(p, "93[Try]")
    frame = st.tx[-1] if st.tx else {}
    ckpt = frame.get("checkpoint") or {}
    check("tryomega.ckpt_carries",
          bool(r.get("ok"))
          and ckpt.get("omega") == {}
          and ckpt.get("limit") == "limit-a"
          and ckpt.get("parallel") == ["a", "b"],
          f"ok={r.get('ok')} ckpt_omega={ckpt.get('omega')} "
          f"limit={ckpt.get('limit')} parallel={ckpt.get('parallel')}")
    r = execute_seed(p, "100[Omega]:: max=3")
    check("tryomega.close_ok",
          bool(r.get("ok")) and st.omega.get("closed") is True,
          f"ok={r.get('ok')} omega={st.omega}")
    st.limit = "limit-b"
    st.parallel = ["z"]
    r = execute_seed(p, "96[Revert]")
    check("tryomega.revert_ok", bool(r.get("ok")), r.get("error"))
    check("tryomega.reopened", st.omega == {}, st.omega)
    check("tryomega.limit_parallel_restored",
          st.limit == "limit-a" and st.parallel == ["a", "b"],
          f"{st.limit} {st.parallel}")

    passed = sum(1 for _, ok, _ in CHECKS if ok)
    print(f"checkpoint_restore_fidelity_test: {passed}/{len(CHECKS)}")
    return passed == len(CHECKS)


if __name__ == "__main__":
    raise SystemExit(0 if smoke() else 1)
