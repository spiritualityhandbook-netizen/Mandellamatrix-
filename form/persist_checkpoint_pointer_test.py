#!/usr/bin/env python3
"""Checkpoint/pointer honesty suite (Tier B item 8 slice).

Audit: studio-audit 07-persistence PERSIST-04/12.
  * 04: legacy checkpoint() stamps were second-resolution, so two
    checkpoints in one second returned the same path and the first
    snapshot was silently overwritten. Every checkpoint must land
    at a distinct path and never overwrite an existing snapshot.
    (checkpoint() also persists via guarded save() by documented
    legacy contract; that behavior is named, not changed here.)
  * 12: a corrupt CURRENT pointer was bypassed by ordinary load():
    committed_generation_state said "unreadable" while load()
    exposed canonical state anyway, so readers did not honor the
    pointer commit boundary. Default-path load must refuse typed
    on an unreadable pointer, bytes preserved. Absent pointer
    (legacy owner) and verified pointer load normally; explicit
    path load (staged/member contract) is unchanged.
"""
from __future__ import annotations

import hashlib
import json
import os
import threading

from form.open import open_program
from form import persist_rest as pr
from form.persist import _path
from form.mandell.checkpoint_generation import (
    CHECKPOINT_PROTOCOL_VERSION, _pointer_path)

RESULTS = []


def rec(name, ok, detail=""):
    print(f"[{'PASS' if ok else 'FAIL'}] {name}"
          + (f" | {detail}" if detail and not ok else ""))
    RESULTS.append((name, bool(ok)))


def _sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def _seed(owner):
    p = open_program(owner)
    p.place("a", "AlphaIdea", words="one")
    p.history = ["seed-history"]
    pr.save(p, reset=True)
    return p


def smoke():
    # ---- PERSIST-04: same-second checkpoints never overwrite
    owner = "T35Checkpoint04"
    p = _seed(owner)
    before = set(pr.list_checkpoints(owner))
    cp1 = pr.checkpoint(p)
    sha1 = _sha(cp1)
    p.history = ["second-history"]
    cp2 = pr.checkpoint(p)
    rec("04 rapid checkpoints get distinct paths", cp1 != cp2,
        f"{cp1} == {cp2}")
    rec("04 first snapshot bytes survive second checkpoint",
        os.path.isfile(cp1) and _sha(cp1) == sha1)
    rec("04 both snapshots listed",
        {cp1, cp2} <= set(pr.list_checkpoints(owner)) - before
        or {cp1, cp2} <= set(pr.list_checkpoints(owner)))
    paths = [pr.checkpoint(p) for _ in range(8)]
    rec("04 burst of checkpoints all distinct, none overwritten",
        len(set(paths)) == 8 and all(os.path.isfile(x) for x in paths)
        and _sha(cp1) == sha1)

    # ---- PERSIST-12: corrupt CURRENT pointer refuses default load
    owner = "T35Pointer12"
    _seed(owner)
    canon_sha = _sha(_path(owner))
    ptr = _pointer_path(owner)
    if os.path.exists(ptr):
        os.unlink(ptr)
    rec("12 absent pointer loads (legacy owner)",
        pr.load(owner, activate=False).owner == owner)
    with open(ptr, "w", encoding="utf-8") as f:
        f.write("{garbage pointer")
    _refused = False
    try:
        pr.load(owner, activate=False)
    except pr.ProgramLoadError:
        _refused = True
    except Exception as e:
        rec("12 corrupt pointer refuses default load typed", False,
            f"{type(e).__name__}: {e}")
    if _refused:
        rec("12 corrupt pointer refuses default load typed", _refused)
    elif not any(n == "12 corrupt pointer refuses default load typed"
                 for n, _ in RESULTS):
        rec("12 corrupt pointer refuses default load typed", _refused,
            "LOADED past corrupt CURRENT")
    rec("12 canonical bytes preserved after refusal",
        _sha(_path(owner)) == canon_sha)
    rec("12 explicit-path load unchanged (staged contract)",
        pr.load(owner, path=_path(owner), activate=False).owner == owner)
    with open(ptr, "w", encoding="utf-8") as f:
        json.dump({"checkpoint_protocol_version":
                   CHECKPOINT_PROTOCOL_VERSION,
                   "generation_id": "g_t35_verified",
                   "previous_generation_id": None,
                   "owner": owner}, f)
    rec("12 well-formed pointer loads (syntax/owner only)",
        pr.load(owner, activate=False).owner == owner)
    # corrupt pointer + missing canonical: refuse, never fabricate
    owner2 = "T35Pointer12Missing"
    ptr2 = _pointer_path(owner2)
    with open(ptr2, "w", encoding="utf-8") as f:
        f.write("not json")
    if os.path.exists(_path(owner2)):
        os.unlink(_path(owner2))
    _refused2 = False
    try:
        pr.load(owner2, activate=False)
    except pr.ProgramLoadError:
        _refused2 = True
    except Exception as e:
        rec("12 corrupt pointer + missing canonical refuses", False,
            f"{type(e).__name__}: {e}")
    if _refused2:
        rec("12 corrupt pointer + missing canonical refuses",
            _refused2)
    elif not any(
            n == "12 corrupt pointer + missing canonical refuses"
            for n, _ in RESULTS):
        rec("12 corrupt pointer + missing canonical refuses",
            _refused2, "fabricated fresh program")

    # ---- PERSIST-04 concurrent same-stamp: claim must be atomic
    # (check-then-replace overwrote under concurrency). Forced
    # identical stamp, 8 threads, distinct history markers. The
    # legacy guarded save() is stubbed here: this leg pins the
    # snapshot claim only; save contract is pinned by its suites.
    owner3 = "T35CheckpointRace"
    _seed(owner3)
    _real_cp_path = pr._cp_path
    _real_save = pr.save
    _fixed = _real_cp_path(owner3, stamp="20990101T000000000000Z")
    for _cand in [_fixed] + [
            _fixed[:-len(".json")] + f"_{_n}.json"
            for _n in range(2, 12)]:
        if os.path.exists(_cand):
            os.unlink(_cand)
    pr._cp_path = lambda owner, stamp=None: _fixed
    pr.save = lambda program, reset=False, _fail_at=None: None
    _barrier = threading.Barrier(8)
    _paths, _errors = [], []

    def _racer(i):
        try:
            prog = open_program(owner3)
            prog.history = [f"race-marker-{i}"]
            _barrier.wait(timeout=30)
            _paths.append(pr.checkpoint(prog, reset=True))
        except Exception as e:  # recorded, asserted below
            _errors.append(f"{type(e).__name__}: {e}")

    try:
        _threads = [threading.Thread(target=_racer, args=(i,))
                    for i in range(8)]
        for _t in _threads:
            _t.start()
        for _t in _threads:
            _t.join(timeout=60)
    finally:
        pr._cp_path = _real_cp_path
        pr.save = _real_save
    _markers = set()
    for _snap in set(_paths):
        if os.path.isfile(_snap):
            with open(_snap, encoding="utf-8") as _f:
                _markers.update(json.load(_f).get("history") or [])
    rec("04 concurrent same-stamp checkpoints all distinct paths",
        not _errors and len(_paths) == 8
        and len(set(_paths)) == 8,
        f"errors={_errors} paths={_paths}")
    rec("04 concurrent same-stamp no snapshot overwritten",
        _markers == {f"race-marker-{i}" for i in range(8)},
        f"markers={sorted(_markers)}")

    # ---- PERSIST-04 claim bound: exhaustion refuses typed,
    # pre-existing snapshots and canonical bytes untouched,
    # save() never called.
    _bound_base = _real_cp_path(owner3,
                                stamp="20990102T000000000000Z")
    _bound = [_bound_base] + [
        _bound_base[:-len(".json")] + f"_{_n}.json"
        for _n in range(2, 101)]
    for _cand in _bound:
        with open(_cand, "w", encoding="utf-8") as _f:
            _f.write("{pre-existing snapshot}")
    _bound_shas = {c: _sha(c) for c in _bound}
    _canon_sha = _sha(_path(owner3))
    _save_calls = []
    pr._cp_path = lambda owner, stamp=None: _bound_base
    pr.save = lambda program, reset=False, _fail_at=None: \
        _save_calls.append(owner3)
    _exhausted = False
    try:
        prog = open_program(owner3)
        prog.history = ["bound-marker"]
        pr.checkpoint(prog, reset=True)
    except Exception as e:
        _exhausted = type(e).__name__ == "CheckpointPathExhausted"
        if not _exhausted:
            rec("04 claim exhaustion refuses typed", False,
                f"{type(e).__name__}: {e}")
    finally:
        pr._cp_path = _real_cp_path
        pr.save = _real_save
    if _exhausted or not any(
            n == "04 claim exhaustion refuses typed"
            for n, _ in RESULTS):
        rec("04 claim exhaustion refuses typed", _exhausted,
            "checkpoint succeeded past 100 claimed paths")
    rec("04 exhaustion leaves snapshots+canonical untouched",
        all(_sha(c) == _bound_shas[c] for c in _bound)
        and _sha(_path(owner3)) == _canon_sha
        and not _save_calls,
        f"save_calls={_save_calls}")
    for _cand in _bound + [_bound_base[:-len('.json')]
                           + '_101.json'] + list(set(_paths)):
        if os.path.exists(_cand):
            os.unlink(_cand)

    for x in (ptr, ptr2):
        if os.path.exists(x):
            os.unlink(x)

    passed = sum(1 for _, ok in RESULTS if ok)
    print(f"{passed}/{len(RESULTS)}")
    return passed == len(RESULTS)


if __name__ == "__main__":
    raise SystemExit(0 if smoke() else 1)
