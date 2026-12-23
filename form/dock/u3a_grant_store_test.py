#!/usr/bin/env python3
"""U3a — grant store + dock.execute policy falsification suite.

Director ruling 2026-12-19 (U3 design + holds discharge):
owner-only, explicit Dell allowlist required (no default),
session-bound handle never a tool argument, attenuation narrows
only, revocation-ancestor denies, expiry at boundary,
AcceptancePolicy sole authority (dock.execute added, operations
non-interchangeable).

Subset of design falsification tests applicable to U3a (no execute
surface exists yet — that absence is itself probed):
- T1 execute without grant: tools unlisted, call refused, zero
  mutation by state hash (owner session).
- T2 non-owner guest: same.
- T3 revoked / revoked-ancestor / expired grant check denies.
- T7 handle never in receipts/describe/check/policy audit.
- T13 confirm/grant/learn tools do not exist; grant_id in guest
  input rejected by authority wall.
- C2 static audit: no dock code performs a bare pair-save
  (nursery save + program save); grants module imports no executor,
  nursery, or program authority.
Plus T4-store attenuation widening refused byte-unchanged,
corrupt/foreign store refused bytes-untouched.

Evidence class: INTEGRATION. Isolated temp state only.
"""
import hashlib
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

RESULTS = []


def _rec(name, cond, detail=""):
    RESULTS.append((name, bool(cond), str(detail)[:220]))


def _hash_tree(path):
    digest = hashlib.sha256()
    for dirpath, dirnames, filenames in os.walk(path):
        dirnames.sort()
        for name in sorted(filenames):
            full = os.path.join(dirpath, name)
            digest.update(os.path.relpath(full, path).encode())
            with open(full, "rb") as fh:
                digest.update(fh.read())
    return digest.hexdigest()


def _kind(out):
    return (out.get("refusal") or {}).get("kind")


def _future(days=7):
    return (datetime.now(timezone.utc)
            + timedelta(days=days)).isoformat()


def main():
    from form.dock.grants import GrantStore, OPERATION
    from form.dock.library import DellMatrixDock
    from form.dell_matrix.acceptance_policy import (
        AcceptancePolicy, ApprovalError)

    with tempfile.TemporaryDirectory() as td:
        state = os.path.join(td, "state")
        os.makedirs(state)
        store = GrantStore("ace", state)
        store_path = os.path.join(state, "grants_ace.json")

        # -- issuance validation -------------------------------------
        out = store.issue(tools=["execute_chain"], dell_allowlist=None,
                          expires_at=_future(), reason="r")
        _rec("Q1 allowlist absent refused, no default",
             _kind(out) == "allowlist_required", out)
        out = store.issue(tools=["execute_chain"], dell_allowlist=[],
                          expires_at=_future(), reason="r")
        _rec("Q1 allowlist empty refused",
             _kind(out) == "allowlist_required", out)
        out = store.issue(tools=["execute_chain"],
                          dell_allowlist=[55, 101],
                          expires_at=_future(), reason="r")
        _rec("allowlist reserved/out-of-range refused",
             _kind(out) == "allowlist_invalid", out)
        out = store.issue(tools=["execute_chain", "confirm"],
                          dell_allowlist=[55], expires_at=_future(),
                          reason="r")
        _rec("tools outside execute set refused",
             _kind(out) == "tools_invalid", out)
        out = store.issue(tools=["execute_chain"], dell_allowlist=[55],
                          expires_at=_future(), reason="r",
                          subject="someone-else")
        _rec("owner-only: non-owner subject refused",
             _kind(out) == "subject_not_owner", out)
        out = store.issue(tools=["execute_chain"], dell_allowlist=[55],
                          expires_at=_future(), reason="  ")
        _rec("reason required", _kind(out) == "reason_required", out)
        out = store.issue(tools=["execute_chain"], dell_allowlist=[55],
                          expires_at=_future(-1), reason="r")
        _rec("past expiry refused", _kind(out) == "expiry_invalid", out)
        _rec("refusals wrote no store file",
             not os.path.exists(store_path))

        parent = store.issue(
            tools=["execute_chain", "checkpoint"],
            dell_allowlist=[55, 56, 62], expires_at=_future(7),
            reason="owner execute session", max_chains_per_session=20,
            max_atoms_per_chain=64)
        _rec("issue ok, handle to host only",
             parent.get("ok") and parent["grant_id"].startswith("grt_"),
             parent)
        pid = parent["grant_id"]

        chk = store.check(pid, tool="execute_chain",
                          dell_numbers=[55, 62])
        _rec("check allows in-scope tool+dells", chk.get("ok"), chk)
        chk = store.check(pid, tool="rollback")
        _rec("check denies tool outside scope",
             _kind(chk) == "tool_not_in_scope", chk)
        chk = store.check(pid, tool="execute_chain",
                          dell_numbers=[55, 95])
        _rec("check denies dell outside allowlist whole",
             _kind(chk) == "dell_not_allowlisted"
             and chk["refusal"]["outside"] == [95], chk)
        chk = store.check(None, tool="execute_chain")
        _rec("T1-store no grant bound denies",
             _kind(chk) == "grant_absent", chk)
        chk = store.check("grt_forged", tool="execute_chain")
        _rec("forged handle denies", _kind(chk) == "grant_absent", chk)

        # -- attenuation (T4 store half) ------------------------------
        child = store.issue(
            tools=["execute_chain"], dell_allowlist=[55],
            expires_at=_future(1), reason="narrower",
            max_chains_per_session=5, max_atoms_per_chain=8,
            parent_grant_id=pid)
        _rec("attenuated child issues", child.get("ok"), child)
        cid = child["grant_id"]
        before = open(store_path, "rb").read()
        widenings = [
            dict(tools=["execute_chain", "rollback"],
                 dell_allowlist=[55], expires_at=_future(1)),
            dict(tools=["execute_chain"], dell_allowlist=[55, 57],
                 expires_at=_future(1)),
            dict(tools=["execute_chain"], dell_allowlist=[55],
                 expires_at=_future(30)),
            dict(tools=["execute_chain"], dell_allowlist=[55],
                 expires_at=_future(1), max_chains_per_session=99),
            dict(tools=["execute_chain"], dell_allowlist=[55],
                 expires_at=_future(1), max_atoms_per_chain=999),
        ]
        for i, kw in enumerate(widenings):
            out = store.issue(reason="widen", parent_grant_id=pid, **kw)
            _rec(f"T4 widening[{i}] refused",
                 _kind(out) == "attenuation_widening", out)
        _rec("T4 store byte-unchanged after widening refusals",
             open(store_path, "rb").read() == before)

        # -- T3 revocation / ancestor / expiry -------------------------
        out = store.revoke(pid, "owner revokes parent")
        _rec("revoke parent ok", out.get("ok"), out)
        chk = store.check(pid, tool="execute_chain")
        _rec("T3 revoked grant denies",
             _kind(chk) == "grant_revoked", chk)
        chk = store.check(cid, tool="execute_chain")
        _rec("T3 revoked ancestor denies descendant",
             _kind(chk) == "ancestor_revoked", chk)
        out = store.issue(tools=["execute_chain"], dell_allowlist=[55],
                          expires_at=_future(1), reason="child of dead",
                          parent_grant_id=pid)
        _rec("issue under revoked parent refused",
             _kind(out) == "parent_revoked", out)

        exp = store.issue(tools=["execute_chain"], dell_allowlist=[55],
                          expires_at=_future(1), reason="expiry probe")
        later = datetime.now(timezone.utc) + timedelta(days=2)
        chk = store.check(exp["grant_id"], tool="execute_chain",
                          now=later)
        _rec("T3 expired grant denies at boundary",
             _kind(chk) == "grant_expired", chk)

        # -- T7 handle never leaks --------------------------------------
        receipts = open(os.path.join(
            state, "grant_receipts_ace.jsonl"), encoding="utf-8").read()
        _rec("T7 handle absent from receipt log",
             pid not in receipts and cid not in receipts)
        desc = json.dumps(store.describe())
        _rec("T7 handle absent from describe", pid not in desc)
        chk = store.check(exp["grant_id"], tool="execute_chain")
        _rec("T7 handle absent from check result",
             exp["grant_id"] not in json.dumps(chk))

        # -- policy integration ------------------------------------------
        _rec("dock.execute grantable in AcceptancePolicy",
             OPERATION in AcceptancePolicy.GRANTABLE_OPERATIONS)
        policy = AcceptancePolicy()
        presented = store.present_to_policy(policy, exp["grant_id"])
        _rec("present live grant to policy ok",
             presented.get("ok")
             and presented["descriptor"]["operation"] == OPERATION,
             presented)
        _rec("T7 handle absent from policy audit/describe",
             presented["policy_grant_id"]
             not in json.dumps(policy.audit_log())
             and presented["policy_grant_id"]
             not in json.dumps(policy.describe_grants()))
        dead = store.present_to_policy(policy, pid)
        _rec("present revoked grant refused",
             _kind(dead) == "grant_revoked", dead)
        try:
            policy.issue_grant(issuer="ace", subject="ace",
                               owner="ace", operation="dock.confirm")
            _rec("ungrantable operation still rejected", False)
        except ApprovalError:
            _rec("ungrantable operation still rejected", True)

        # -- corrupt / foreign store --------------------------------------
        with open(store_path, "wb") as fh:
            fh.write(b"{not json")
        corrupt_before = open(store_path, "rb").read()
        out = store.check(pid, tool="execute_chain")
        _rec("corrupt store refused typed",
             _kind(out) == "state_unreadable", out)
        out = store.issue(tools=["execute_chain"], dell_allowlist=[55],
                          expires_at=_future(), reason="r")
        _rec("corrupt store issue refused",
             _kind(out) == "state_unreadable", out)
        _rec("corrupt bytes untouched",
             open(store_path, "rb").read() == corrupt_before)

        foreign_state = os.path.join(td, "foreign")
        os.makedirs(foreign_state)
        with open(os.path.join(foreign_state, "grants_ace.json"),
                  "w", encoding="utf-8") as fh:
            json.dump({"schema": "dellmatrix.grants/1",
                       "owner": "mallory", "grants": {}}, fh)
        fstore = GrantStore("ace", foreign_state)
        out = fstore.issue(tools=["execute_chain"],
                           dell_allowlist=[55], expires_at=_future(),
                           reason="r")
        _rec("foreign-owner store collision refused",
             _kind(out) == "owner_collision", out)

        # -- T1/T2/T13: no execute surface in U3a -------------------------
        for label, guest in (("T1 owner session", "ace"),
                             ("T2 non-owner guest", "visitor")):
            dock_state = os.path.join(td, f"dock-{guest}")
            os.makedirs(dock_state)
            dock = DellMatrixDock.open("ace", guest=guest,
                                       state_dir=dock_state)
            names = [t["name"] for t in dock.tools_list()]
            _rec(f"{label}: execute tools unlisted",
                 not any("execute" in n or "checkpoint" in n
                         or "rollback" in n for n in names), names)
            h0 = _hash_tree(dock_state)
            out = dock.call_tool("dellmatrix_execute_chain",
                                 {"text": "55[Keep]"})
            _rec(f"{label}: execute call refused planned",
                 not out.get("ok")
                 and _kind(out) == "tier_not_exposed", out)
            _rec(f"{label}: zero mutation by state hash",
                 _hash_tree(dock_state) == h0)
            for never in ("dellmatrix_confirm", "dellmatrix_issue_grant",
                          "dellmatrix_apply_learning",
                          "dellmatrix_set_owner"):
                out = dock.call_tool(never, {})
                _rec(f"T13 {never} sovereign-refused ({guest})",
                     _kind(out) == "human_sovereign_not_offered", out)
            out = dock.call_tool("dellmatrix_propose", {
                "label": "x", "words": "y", "reason": "z",
                "grant_id": "grt_forged"})
            _rec(f"T13 grant_id guest input rejected ({guest})",
                 _kind(out) == "authority_field_rejected", out)

    # -- C2 static audit --------------------------------------------------
    dock_dir = os.path.join(_ROOT, "form", "dock")
    pair_save_hits = []
    for name in sorted(os.listdir(dock_dir)):
        if not name.endswith(".py") or name.endswith("_test.py"):
            continue
        src = open(os.path.join(dock_dir, name),
                   encoding="utf-8").read()
        has_nursery_save = "nursery.save" in src or ".nursery.save" in src
        has_program_save = "program.save" in src
        if has_nursery_save and has_program_save:
            pair_save_hits.append(name)
    _rec("C2 no dock module bare pair-saves (nursery+program)",
         not pair_save_hits, pair_save_hits)
    grants_src = open(os.path.join(dock_dir, "grants.py"),
                      encoding="utf-8").read()
    _rec("C2 grants module imports no executor/nursery/program",
         all(s not in grants_src for s in
             ("execute_seed", "import nursery", "from form.program",
              "persist_rest")))

    passed = sum(1 for _, ok, _ in RESULTS if ok)
    for name, ok, detail in RESULTS:
        print(f"{'PASS' if ok else 'FAIL'} {name}"
              + ("" if ok else f" :: {detail}"))
    print(f"{passed}/{len(RESULTS)}")
    return 0 if passed == len(RESULTS) else 1


def smoke():
    return main() == 0


if __name__ == "__main__":
    sys.exit(main())
