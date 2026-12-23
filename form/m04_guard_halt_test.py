#!/usr/bin/env python3
"""M-04 — Guard halt / Assert verdict (Director ruling C,
receipt comment 7949402733 on former-repo PR 602) + Checker-B M-07
trailing-flow repair.

Ruling C: Guard BLOCK halts '>' successors (receipted
skipped, reason guard_block) until a Catch handles it;
Join settlement and Catch handling still dispatch.
Assert FAIL remains a captured verdict — successors run.
Manor/manifest wording is honest about the split (the
ruling's draft "use '>>' for advisory capture" read
backwards against FlowThru blocking semantics and is NOT
used; '>>' blocks after any failure, it is not advisory).

Also: parse_directive_v2 dangling/garbage flow tails
refuse (M-07: never a silent downgrade), and a stated
'>>' between directive atoms keeps its flow instead of
downgrading to '>'.

Guest probe runs under a real dock grant (allowlist
92/91/8/55) in canonical state with a uuid owner and
loud cleanup, mirroring u3b_execute_chain_test.
"""
from __future__ import annotations

import glob
import os
import shutil
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO = str(Path(__file__).resolve().parents[1])
sys.path.insert(0, REPO)
STATE = os.path.join(REPO, "form", "state")
RUN = uuid.uuid4().hex[:8]
RESULTS = []
_CLEANUP_ERRORS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print(f"{'PASS' if cond else 'FAIL'}  {name}  {detail}")


def _prog(tag):
    from form.open import Program
    from form.mandell.core_ii_exec import attach
    p = Program(owner=f"M04{tag}{RUN}")
    attach(p)
    return p


def _run(p, chain):
    from form.mandell.executor import execute_seed
    return execute_seed(p, chain)


def _recs(out):
    return [(r.get("dell"), r.get("ok"), r.get("error") or None,
             bool(r.get("skipped")))
            for r in out.get("atom_results", [])]


def _cleanup_owner(owner):
    from form.persist import _STATE_DIR, _safe_owner
    from form.dell_matrix.nursery import owner_nursery_path
    safe = _safe_owner(owner)
    cands = [Path(_STATE_DIR) / f"program_{safe}.json",
             Path(owner_nursery_path(owner))]
    cands += list(Path(_STATE_DIR).glob(f"*{safe}*"))
    locks = Path(_STATE_DIR) / ".locks"
    if locks.is_dir():
        cands += list(locks.glob(f"*{safe}*"))
    for pth in set(cands):
        try:
            if pth.is_dir():
                shutil.rmtree(pth)
            elif pth.exists():
                pth.unlink()
        except OSError as exc:
            _CLEANUP_ERRORS.append(f"{pth}: {exc}")


def main():
    tags = []

    # -- ruling probe (d): Guard::block / Assert::fail ------
    tag = "A"; tags.append(tag)
    p = _prog(tag)
    out = _run(p, "92[Guard] :: block > 08[Create] :: afterguard")
    check("probe.guard_block_create_skipped",
          _recs(out) == [(92, False, "guard_block", False),
                         (8, False, "guard_block", True)]
          and "afterguard" not in p.cube.session.plane.units
          and out["error"] == "guard_block",
          f"{_recs(out)} units={sorted(p.cube.session.plane.units)}")
    reason = out["atom_results"][1].get("reason") or ""
    check("probe.skipped_receipt_names_guard_block",
          "guard_block" in reason and "not executed" in reason,
          reason)

    tag = "B"; tags.append(tag)
    p = _prog(tag)
    out = _run(p, "91[Assert] :: fail > 08[Create] :: afterassert")
    # 'fail' word: assert verdict FAIL, Create executed.
    check("probe.assert_fail_create_executed",
          out["error"] == "assert_fail"
          and p.core_ii.last_assert == "FAIL"
          and "afterassert" in p.cube.session.plane.units,
          f"{_recs(out)} units={sorted(p.cube.session.plane.units)}")

    # -- halt scope -------------------------------------------
    tag = "C"; tags.append(tag)
    p = _prog(tag)
    out = _run(p, "92[Guard] :: false > 55[Set] :: a=1 > 55[Set] :: b=2")
    check("halt.all_successors_skipped_not_just_next",
          _recs(out) == [(92, False, "guard_block", False),
                         (55, False, "guard_block", True),
                         (55, False, "guard_block", True)]
          and dict(p.core_ii.store) == {},
          f"{_recs(out)} store={dict(p.core_ii.store)}")

    tag = "D"; tags.append(tag)
    p = _prog(tag)
    out = _run(p, "92[Guard] :: true > 55[Set] :: a=1")
    check("halt.guard_allow_successor_runs",
          out["ok"] is True and p.core_ii.store.get("a") == "1",
          f"{_recs(out)}")

    tag = "E"; tags.append(tag)
    p = _prog(tag)
    out = _run(p, "92[Guard] :: gt:N 3 extra > 55[Set] :: a=1")
    check("halt.condition_refusal_is_not_block_no_halt",
          out["error"] != "guard_block"
          and p.core_ii.last_guard != "BLOCK"
          and p.core_ii.store.get("a") == "1",
          f"err={out['error']!r} lg={p.core_ii.last_guard!r} "
          f"store={dict(p.core_ii.store)}")

    tag = "F"; tags.append(tag)
    p = _prog(tag)
    out = _run(p, "60[Branch] :: true > 92[Guard] :: false > 55[Set] :: a=1 "
                  "> 59[Else] > 55[Set] :: b=1 > 61[Join] "
                  "> 55[Set] :: c=1")
    check("halt.branch_guard_propagates_past_join",
          dict(p.core_ii.store) == {}
          and (61, False, "join_fail", False) in _recs(out),
          f"{_recs(out)} store={dict(p.core_ii.store)}")

    tag = "G"; tags.append(tag)
    p = _prog(tag)
    out = _run(p, "62[Parallel] > 92[Guard] :: false > 55[Set] :: a=1 "
                  "> 61[Join] > 55[Set] :: b=1")
    check("halt.parallel_guard_halts_later_members",
          dict(p.core_ii.store) == {},
          f"{_recs(out)} store={dict(p.core_ii.store)}")

    tag = "H"; tags.append(tag)
    p = _prog(tag)
    out = _run(p, "92[Guard] :: false :> 55[Set] :: a=1")
    check("halt.slice_flow_successor_also_skipped",
          _recs(out)[1] == (55, False, "guard_block", True)
          and dict(p.core_ii.store) == {},
          f"{_recs(out)}")

    # -- manor / manifest honesty ------------------------------
    from form.mandell.registry import get_dell
    g_manor = get_dell(92)["manor"]
    a_manor = get_dell(91)["manor"]
    check("manor.guard_states_halt",
          "BLOCK halts" in g_manor and "skipped" in g_manor,
          g_manor)
    check("manor.assert_states_advisory",
          "Advisory" in a_manor and "still run" in a_manor,
          a_manor)
    check("manor.no_backwards_flowthru_advice",
          "advisory capture" not in g_manor, g_manor)
    from form.dock.manifest import dell_row
    check("manifest.rows_carry_split_manors",
          dell_row(92)["manor"] == g_manor
          and dell_row(91)["manor"] == a_manor)
    from form.mandell.signatures import get_signature
    check("signature.guard_failures_state_halt",
          "halts" in get_signature(92).failures,
          get_signature(92).failures)
    check("signature.assert_output_states_advisory",
          "Advisory" in get_signature(91).output,
          get_signature(91).output)

    # -- directive codec M-07 ----------------------------------
    from form.mandell.canonical import parse_directive_v2 as pd
    for text in ("08[Create] >", "08[Create] >>",
                 "08[Create] >>>", "08[Create] :>",
                 "08[Create] <:", "08[Create] <:>",
                 "08[Create]\n>", "08[Create] > junk",
                 "08[Create] > > 12[Test]",
                 "08[Create] :: payload >",
                 "08[Create]\n>\n>\n12[Test]",
                 ">\n08[Create]"):
        g = pd(text)
        check(f"codec.dangling_tail_refuses[{text!r}]",
              g["ok"] is False and bool(g["errors"]),
              f"ok={g['ok']} errors={g['errors']}")
    g = pd("08[Create] >> 12[Test]")
    check("codec.flowthru_edge_not_downgraded",
          g["ok"] is True and g["edges"][0]["flow"] == ">>"
          and g["nodes"][0]["payload"] == "",
          f"{g['edges']} {g['nodes']}")
    g = pd("08[Create]\n>\n12[Test]")
    check("codec.flow_only_line_between_atoms_ok",
          g["ok"] is True and g["flows"] == [">"], f"{g['flows']}")
    g = pd("97[Define:Obj] :: LINE")
    check("codec.payload_preserved",
          g["ok"] is True and g["nodes"][0]["payload"] == "LINE")

    # -- guest probe under grant --------------------------------
    owner = f"m04guest{RUN}"
    try:
        from form.dock.grants import GrantStore
        from form.dock.library import DellMatrixDock
        store = GrantStore(owner, STATE)
        issued = store.issue(
            tools=["execute_chain"],
            dell_allowlist=[92, 91, 8, 55],
            expires_at=(datetime.now(timezone.utc)
                        + timedelta(days=7)).isoformat(),
            reason="m04 guest probe",
            max_chains_per_session=4, max_atoms_per_chain=4)
        check("guest.grant_issued", issued.get("ok"))
        dock = DellMatrixDock.open(owner, guest=owner,
                                   state_dir=STATE,
                                   grant_id=issued["grant_id"])
        out = dock.call_tool(
            "dellmatrix_execute_chain",
            {"text": "92[Guard] :: false > 08[Create] :: afterguard"})
        atoms = out.get("atoms") or []
        check("guest.guard_block_create_skipped_disposition",
              out.get("ok") is False
              and [a.get("disposition") for a in atoms]
              == ["refused", "skipped"]
              and "guard_block" in (atoms[1].get("reason") or ""),
              f"{out.get('ok')} {atoms}")
        out2 = dock.call_tool(
            "dellmatrix_execute_chain",
            {"text": "91[Assert] :: false > 08[Create] :: afterassert"})
        atoms2 = out2.get("atoms") or []
        check("guest.assert_fail_create_executed_disposition",
              [a.get("disposition") for a in atoms2]
              == ["refused", "executed"],
              f"{atoms2}")
        man = dock.call_tool("dellmatrix_manifest", {})
        rows = {r.get("dell"): r for r in
                (man.get("dells") or man.get("registry") or [])}
        if rows:
            check("guest.manifest_manors_split",
                  "BLOCK halts" in (rows[92].get("manor") or "")
                  and "Advisory" in (rows[91].get("manor") or ""),
                  f"{rows.get(92, {}).get('manor')}")
        dock.undock()
        # Reloaded program: afterguard absent, afterassert present.
        from form.persist import load
        prog = load(owner, os.path.join(
            STATE, f"program_{owner}.json"), activate=False)
        units = sorted(prog.cube.session.plane.units)
        check("guest.persisted_units_match_dispositions",
              "afterguard" not in units
              and "afterassert" in units,
              f"units={units}")
    finally:
        _cleanup_owner(owner)
        for f in glob.glob(os.path.join(STATE, f"*{owner}*")):
            try:
                os.remove(f)
            except OSError as exc:
                _CLEANUP_ERRORS.append(f"{f}: {exc}")

    for t in tags:
        _cleanup_owner(f"M04{t}{RUN}")
    check("cleanup.no_errors", not _CLEANUP_ERRORS,
          str(_CLEANUP_ERRORS))
    total = len(RESULTS)
    passed = sum(1 for _, ok in RESULTS if ok)
    print(f"m04_guard_halt_test: {passed}/{total} PASS")
    return 0 if passed == total else 1


def smoke():
    return main() == 0


if __name__ == "__main__":
    sys.exit(main())
