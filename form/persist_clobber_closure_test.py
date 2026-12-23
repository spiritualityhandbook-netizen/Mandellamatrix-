#!/usr/bin/env python3
"""Persistence clobber + writer/reader closure suite (Tranche 3).

Audit: studio-audit 07-persistence PERSIST-01/02/03.
  * 01: an untouched fresh unstamped instance must not silently
    clobber a loadable canonical program file (lost update
    refused typed, bytes preserved). An authored fresh instance
    keeps the established reset/seed contract (the tranche's
    first CI proved refusing authored saves breaks the codebase:
    pass1 365/384, pass2 341/384). Repair over unloadable bytes
    and first save for a new owner stay lawful; a loaded
    instance and an explicit restore (loaded from a
    non-canonical path) still save. The suite itself is
    repeatable against its own leftover state.
  * 02: save must never write state its own loader refuses
    (writer/reader closure, validate-before-replace): junk
    outcome_records / agent_local_states refuse typed pre-byte,
    previous generation intact and reloadable.
  * 03: NaN/Infinity never emitted: save refuses pre-byte. The
    load door stays lenient per the P0-S decided boundary
    (designed normalization sites load; section-clearing
    non-finite values refuse typed in their validators), and a
    legacy file carrying the literal cannot round-trip: resave
    refuses pre-byte, bytes preserved.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import tempfile

from form.open import open_program
from form import persist_rest as pr
from form.persist import _path

RESULTS = []


def rec(name, ok, detail=""):
    print(f"[{'PASS' if ok else 'FAIL'}] {name}"
          + (f" | {detail}" if detail and not ok else ""))
    RESULTS.append((name, bool(ok)))


def _sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def _seed(owner, reset=False):
    p = open_program(owner)
    p.place("a", "AlphaIdea", words="one")
    p.history = ["seed-history"]
    pr.save(p, reset=reset)
    return p


def smoke():
    # ---- PERSIST-01: untouched fresh clobber refused
    owner = "T3Clobber01"
    _seed(owner)
    before = _sha(_path(owner))
    fresh = open_program(owner)
    try:
        pr.save(fresh)
        rec("01 untouched fresh save over loadable canonical refused", False,
            "SAVED (clobber)")
    except pr.ProgramConflictError:
        rec("01 untouched fresh save over loadable canonical refused",
            _sha(_path(owner)) == before)
    except Exception as e:
        rec("01 untouched fresh save over loadable canonical refused", False,
            f"{type(e).__name__}: {e}")
    rec("01 canonical bytes preserved after refusal",
        _sha(_path(owner)) == before)

    # aged untouched instance: construction timestamps (duo_ledger
    # ts) are not authorship — backdating them must not disarm the
    # guard (a fresh instance older than one second previously
    # compared as authored and clobbered).
    aged = open_program(owner)
    for _entry in aged.duo.ledger:
        _entry.ts = "2000-01-01T00:00:00Z"
    try:
        pr.save(aged)
        rec("01 aged untouched fresh save still refused", False,
            "SAVED (clobber)")
    except pr.ProgramConflictError:
        rec("01 aged untouched fresh save still refused",
            _sha(_path(owner)) == before)
    except Exception as e:
        rec("01 aged untouched fresh save still refused", False,
            f"{type(e).__name__}: {e}")

    q = pr.load(owner, activate=False)
    rec("01 seeded state still loads (unit+history)",
        "a" in q.cube.session.plane.units and "seed-history" in list(q.history))

    # loaded instance still saves; same instance re-saves
    q.history = ["seed-history", "loaded-edit"]
    try:
        pr.save(q)
        pr.save(q)
        rec("01 loaded instance save + re-save lawful",
            "loaded-edit" in list(
                pr.load(owner, activate=False).history))
    except Exception as e:
        rec("01 loaded instance save + re-save lawful", False,
            f"{type(e).__name__}: {e}")

    # authored fresh instance: whole replacement is explicit
    # reset intent only (Tranche 21) — authoring state on a
    # fresh handle then saving with reset=True replaces the
    # canonical file lawfully, and repeating it (this suite's
    # own second run over its leftovers) stays lawful. Without
    # reset intent the authored delta overlays unseen state
    # (persist_loadfirst_closure_test).
    try:
        _seed(owner, reset=True)
        _seed(owner, reset=True)
        q = pr.load(owner, activate=False)
        rec("01 authored fresh reset lawful + repeatable",
            "a" in q.cube.session.plane.units
            and list(q.history) == ["seed-history"])
    except Exception as e:
        rec("01 authored fresh reset lawful + repeatable", False,
            f"{type(e).__name__}: {e}")

    # first save for a brand-new owner lawful
    try:
        _seed("T3ClobberNew")
        rec("01 first save for new owner lawful",
            "a" in pr.load("T3ClobberNew", activate=False)
            .cube.session.plane.units)
    except Exception as e:
        rec("01 first save for new owner lawful", False,
            f"{type(e).__name__}: {e}")

    # repair posture: fresh save over unloadable bytes lawful
    owner_r = "T3ClobberRepair"
    _seed(owner_r)
    with open(_path(owner_r), "wb") as f:
        f.write(b"{not json")
    try:
        pr.save(open_program(owner_r))
        rec("01 fresh repair save over corrupt bytes lawful",
            pr.load(owner_r, activate=False).owner == owner_r)
    except Exception as e:
        rec("01 fresh repair save over corrupt bytes lawful", False,
            f"{type(e).__name__}: {e}")

    # generation seal through an untouched fresh handle seals the
    # canonical state on disk instead of clobbering it blank
    # (cac checkpoint verb / p1 proof setup pattern)
    _seed(owner)
    before = _sha(_path(owner))
    try:
        from form.mandell import checkpoint_generation as _cg
        receipt = _cg.commit_checkpoint(open_program(owner))
        q = pr.load(owner, activate=False)
        rec("01 untouched generation seal seals canonical, no clobber",
            _sha(_path(owner)) == before
            and receipt.get("committed") is True
            and "a" in q.cube.session.plane.units
            and list(q.history) == ["seed-history"])
    except Exception as e:
        rec("01 untouched generation seal seals canonical, no clobber",
            False, f"{type(e).__name__}: {e}")

    # explicit restore: load from non-canonical copy, save canonical
    with tempfile.TemporaryDirectory() as td:
        copy_path = os.path.join(td, "snapshot.json")
        src = pr.load(owner, activate=False)
        pr.save(src, copy_path)
        restored = pr.load(owner, path=copy_path, activate=False)
        restored.history = ["restored-edit"]
        try:
            pr.save(restored)
            rec("01 explicit restore save to canonical lawful",
                list(pr.load(owner, activate=False).history)
                == ["restored-edit"])
        except Exception as e:
            rec("01 explicit restore save to canonical lawful", False,
                f"{type(e).__name__}: {e}")

    # ---- PERSIST-02: writer/reader closure
    for label, poison in (
            ("outcome_records", lambda p: setattr(
                p, "outcome_records", {"bad": {"pad": "x"}})),
            ("agent_local_states", lambda p: setattr(
                p, "agent_local_states", {"subj": {"pad": "x"}}))):
        o = f"T3Closure{label}"
        _seed(o)
        before = _sha(_path(o))
        p = pr.load(o, activate=False)
        poison(p)
        try:
            pr.save(p)
            rec(f"02 junk {label} save refused pre-byte", False, "SAVED")
        except Exception as e:
            rec(f"02 junk {label} save refused pre-byte",
                _sha(_path(o)) == before, f"{type(e).__name__}: {e}")
        try:
            rec(f"02 canonical still reloadable after {label} refusal",
                pr.load(o, activate=False).owner == o)
        except Exception as e:
            rec(f"02 canonical still reloadable after {label} refusal", False,
                f"{type(e).__name__}: {e}")

    # non-canonical write is closed too: no unloadable file created
    with tempfile.TemporaryDirectory() as td:
        target = os.path.join(td, "export.json")
        p = pr.load(owner, activate=False)
        p.outcome_records = {"bad": {"pad": "x"}}
        try:
            pr.save(p, target)
            rec("02 junk non-canonical save refused, no file", False, "SAVED")
        except Exception:
            rec("02 junk non-canonical save refused, no file",
                not os.path.exists(target))

    # validation refusal must not poison pair coherence: the pair
    # intent is written only after the payload is proven loadable,
    # so a refused save leaves classify_live_pair() untouched.
    o = "T3ClosurePairIntent"
    _seed(o)
    from form import pair_state as _pair
    _pair_before = _pair.classify_live_pair(o)
    p = pr.load(o, activate=False)
    p.outcome_records = {"bad": {"pad": "x"}}
    try:
        pr.save(p)
        rec("02 validation refusal leaves pair coherence intact",
            False, "SAVED")
    except Exception:
        rec("02 validation refusal leaves pair coherence intact",
            _pair.classify_live_pair(o) == _pair_before,
            f"{_pair_before} -> {_pair.classify_live_pair(o)}")

    # untouched fresh checkpoint refused before any cp byte
    o = "T3ClosureCheckpointFresh"
    _seed(o)
    before = _sha(_path(o))
    cps_before = set(pr.list_checkpoints(o))
    try:
        pr.checkpoint(open_program(o))
        rec("01 untouched fresh checkpoint refused pre-byte",
            False, "SAVED")
    except pr.ProgramConflictError:
        rec("01 untouched fresh checkpoint refused pre-byte",
            _sha(_path(o)) == before
            and set(pr.list_checkpoints(o)) == cps_before)
    except Exception as e:
        rec("01 untouched fresh checkpoint refused pre-byte", False,
            f"{type(e).__name__}: {e}")

    # checkpoint validates before writing cp file or canonical
    o = "T3ClosureCheckpoint"
    _seed(o)
    before = _sha(_path(o))
    cps_before = set(pr.list_checkpoints(o))
    p = pr.load(o, activate=False)
    p.outcome_records = {"bad": {"pad": "x"}}
    try:
        pr.checkpoint(p)
        rec("02 junk checkpoint refused pre-byte", False, "SAVED")
    except Exception:
        rec("02 junk checkpoint refused pre-byte",
            _sha(_path(o)) == before
            and set(pr.list_checkpoints(o)) == cps_before)

    # ---- PERSIST-03: NaN / Infinity writer door closed
    for label, val in (("NaN", math.nan), ("Infinity", math.inf)):
        o = f"T3Finite{label}"
        _seed(o)
        before = _sha(_path(o))
        p = pr.load(o, activate=False)
        p.main.tags = {"t": val}
        try:
            pr.save(p)
            rec(f"03 {label} save refused pre-byte", False, "SAVED")
        except Exception:
            rec(f"03 {label} save refused pre-byte",
                _sha(_path(o)) == before)
        # load door lenient (P0-S boundary), writer door closed:
        # a legacy file carrying the bare literal loads, but
        # resaving it refuses pre-byte — the literal can never
        # round-trip, and the on-disk bytes are preserved.
        data = json.loads(open(_path(o), encoding="utf-8").read())
        data["main"]["tags"] = {"t": val}
        with open(_path(o), "w", encoding="utf-8") as f:
            f.write(json.dumps(data))  # emits bare NaN/Infinity literal
        poisoned = _sha(_path(o))
        try:
            legacy = pr.load(o, activate=False)
            try:
                pr.save(legacy)
                rec(f"03 {label} literal cannot round-trip", False,
                    "RESAVED")
            except Exception:
                rec(f"03 {label} literal cannot round-trip",
                    _sha(_path(o)) == poisoned)
        except Exception as e:
            rec(f"03 {label} literal cannot round-trip", False,
                f"load raised {type(e).__name__}: {e}")

    passed = sum(1 for _, ok in RESULTS if ok)
    print(f"{passed}/{len(RESULTS)}")
    return passed == len(RESULTS) and len(RESULTS) > 0


if __name__ == "__main__":
    raise SystemExit(0 if smoke() else 1)
