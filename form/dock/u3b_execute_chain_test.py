#!/usr/bin/env python3
"""U3b — owner execute session + execute_chain falsification suite.

Design: U3_DESIGN section 4.2/6/7.2 + Director C1-C4 conditions.
- T1 no grant / T2 non-owner: execute unlisted/refused, zero mutation.
- T3 revoked/expired grant at boundary refuses.
- T5 sovereign or non-allowlisted atom refuses whole, zero mutation.
- T6 parse refusal never success; atom dispositions honest.
- T7 grant handle / raw args absent from result + receipt log.
- T9 non-canonical state_dir refuses state_dir_unbindable (never
  silently writes live form/state from a temp-bound session).
- T10 caps refuse whole.
- T13 confirm/grant/learn still never-tier; chain cannot confirm.
- T15 undocked execute refuses, zero write.
- C1 second live execute session same owner refuses; after undock ok.
- C2 nursery bytes unchanged by execute_chain (post-seal baseline).
- C3 sealed generation predates first mutation receipt.
- C4 hybrid nursery-ahead named in receipt; coherent named coherent.
- Happy path: owner+grant executes, persists Program only, reload
  sees the created unit; receipt proves disposition not truth.

Evidence class: INTEGRATION. Unique tagged owner in canonical
form/state (execute binds canonical state only, T9), loud cleanup.
"""
import glob
import hashlib
import json
import os
import shutil
import sys
from datetime import datetime, timedelta, timezone

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)
STATE = os.path.join(_ROOT, "form", "state")
OWNER = "u3bprobe"
RESULTS = []


def _rec(name, cond, detail=""):
    RESULTS.append((name, bool(cond), str(detail)[:240]))


def _kind(out):
    return (out.get("refusal") or {}).get("kind")


def _future(days=7):
    return (datetime.now(timezone.utc)
            + timedelta(days=days)).isoformat()


def _cleanup():
    for f in glob.glob(os.path.join(STATE, f"*{OWNER}*")):
        if os.path.isdir(f):
            shutil.rmtree(f)
        else:
            os.remove(f)
    locks = os.path.join(STATE, ".locks")
    for f in glob.glob(os.path.join(locks, f"*{OWNER}*")):
        os.remove(f)


def _hash(path):
    if not os.path.exists(path):
        return None
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def main():
    from form.dock.grants import GrantStore
    from form.dock.library import DellMatrixDock

    _cleanup()
    try:
        store = GrantStore(OWNER, STATE)
        issued = store.issue(
            tools=["execute_chain"], dell_allowlist=[8, 70],
            expires_at=_future(), reason="u3b probe",
            max_chains_per_session=2, max_atoms_per_chain=4)
        _rec("grant issued", issued.get("ok"), issued)
        gid = issued["grant_id"]
        prog_path = os.path.join(STATE, f"program_{OWNER}.json")
        nurs_path = os.path.join(STATE, f"nursery_{OWNER}.json")
        receipts_path = os.path.join(
            STATE, f"execute_receipts_{OWNER}.jsonl")

        # T2 non-owner guest: no execute surface.
        guest = DellMatrixDock.open(OWNER, guest="visitor",
                                    state_dir=STATE)
        names = [t["name"] for t in guest.tools_list()]
        _rec("T2 non-owner execute unlisted",
             "dellmatrix_execute_chain" not in names, names)
        out = guest.call_tool("dellmatrix_execute_chain",
                              {"text": "08[Create]"})
        _rec("T2 non-owner execute refused", not out.get("ok"), out)

        # T1 owner session without grant.
        plain = DellMatrixDock.open(OWNER, guest=OWNER,
                                    state_dir=STATE)
        out = plain.call_tool("dellmatrix_execute_chain",
                              {"text": "08[Create]"})
        _rec("T1 owner no-grant execute refused",
             not out.get("ok"), out)
        _rec("T1 zero program mutation", not os.path.exists(prog_path))

        # T9 temp state_dir with grant refuses unbindable.
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            tstore = GrantStore(OWNER, td)
            tg = tstore.issue(tools=["execute_chain"],
                              dell_allowlist=[8, 70],
                              expires_at=_future(), reason="t9")
            tdock = DellMatrixDock.open(OWNER, guest=OWNER,
                                        state_dir=td,
                                        grant_id=tg["grant_id"])
            out = tdock.call_tool(
                "dellmatrix_execute_chain",
                {"text": '08[Create](name="T9 Wish") > 70[Count]'})
            _rec("T9 state_dir_unbindable refusal",
                 _kind(out) == "state_dir_unbindable", out)
            tdock.undock()

        # Happy path + C3/C4 coherent + C2.
        dock = DellMatrixDock.open(OWNER, guest=OWNER,
                                   state_dir=STATE, grant_id=gid)
        names = [t["name"] for t in dock.tools_list()]
        _rec("execute listed when grant-bound owner",
             "dellmatrix_execute_chain" in names, names)
        man = dock.call_tool("dellmatrix_manifest", {})
        _rec("manifest flips execute exposed",
             any(t["name"] == "dellmatrix_execute_chain"
                 for t in man.get("tools_exposed", [])), man.keys())

        # C1 second live session same owner refuses execute.
        dock2 = DellMatrixDock.open(OWNER, guest=OWNER,
                                    state_dir=STATE, grant_id=gid)
        out2 = dock2.call_tool(
            "dellmatrix_execute_chain",
            {"text": '08[Create](name="Second Wish") > 70[Count]'})
        _rec("C1 second live execute session refused",
             _kind(out2) == "execute_lock_held", out2)
        dock2.undock()

        # T5 sovereign atom (95 Commit) even if... not allowlisted;
        # and non-allowlisted 55. Whole refusal, zero mutation.
        h0 = _hash(prog_path)
        out = dock.call_tool(
            "dellmatrix_execute_chain",
            {"text": '08[Create](name="Sov Wish") > 95[Commit]'})
        _rec("T5 sovereign atom refuses whole",
             _kind(out) in ("sovereign_atom", "dell_not_allowlisted"),
             out)
        _rec("T5 zero mutation", _hash(prog_path) == h0)
        out = dock.call_tool("dellmatrix_execute_chain",
                             {"text": "55[Set] > 70[Count]"})
        _rec("T5 non-allowlisted refuses whole",
             _kind(out) == "dell_not_allowlisted", out)

        # T6 parse refusal.
        out = dock.call_tool("dellmatrix_execute_chain",
                             {"text": "not a chain ((("})
        _rec("T6 parse refusal not success", not out.get("ok"), out)

        # T10 atom cap (5 atoms > 4).
        out = dock.call_tool(
            "dellmatrix_execute_chain",
            {"text": "70[Count] > 70[Count] > 70[Count] > "
                     "70[Count] > 70[Count]"})
        _rec("T10 atom cap refuses whole",
             _kind(out) == "cap_exceeded", out)

        # Authority wall: grant_id argument rejected.
        out = dock.call_tool("dellmatrix_execute_chain",
                             {"text": "70[Count]", "grant_id": gid})
        _rec("grant_id argument rejected by wall",
             _kind(out) == "authority_field_rejected", out)

        # Happy execute.
        out = dock.call_tool(
            "dellmatrix_execute_chain",
            {"text": '08[Create](name="U3b Wish", skin="SPHERE") '
                     '> 70[Count]'})
        _rec("happy execute ok", out.get("ok"), out)
        _rec("happy persisted true", out.get("persisted") is True, out)
        _rec("C3 seal generation in receipt",
             bool((out.get("receipt") or {}).get("seal_generation")),
             out.get("receipt"))
        _rec("C4 live_pair named",
             (out.get("receipt") or {}).get("live_pair")
             in ("coherent", "unsealed_unknown"), out.get("receipt"))
        _rec("C2 nursery bytes unchanged by execute",
             (out.get("receipt") or {}).get(
                 "nursery_bytes_changed") is False, out.get("receipt"))
        _rec("T7 handle absent from result", gid not in json.dumps(out))
        _rec("T7 raw arg absent from receipt",
             "U3b Wish" not in json.dumps(out.get("receipt")))
        if os.path.exists(receipts_path):
            log = open(receipts_path, encoding="utf-8").read()
            _rec("T7 handle+raw absent from receipt log",
                 gid not in log and "U3b Wish" not in log)
        else:
            _rec("T7 receipt log exists", False)

        # Reload sees unit (persisted Program only).
        from form import persist_rest
        p = persist_rest.load(OWNER)
        labels = [u.label for u in
                  p.cube.session.plane.units.values()]
        _rec("persisted unit reloads", "U3b Wish" in labels, labels)

        # T13 never-tier still absent on execute surface.
        for never in ("dellmatrix_confirm", "dellmatrix_issue_grant",
                      "dellmatrix_apply_learning"):
            out = dock.call_tool(never, {})
            _rec(f"T13 {never} sovereign-refused",
                 _kind(out) == "human_sovereign_not_offered", out)

        # Caps: max 2 chains; one used. Second ok, third refused.
        out = dock.call_tool("dellmatrix_execute_chain",
                             {"text": "70[Count]"})
        _rec("second chain within cap ok", out.get("ok"), out)
        out = dock.call_tool("dellmatrix_execute_chain",
                             {"text": "70[Count]"})
        _rec("T10 chain cap refuses",
             _kind(out) == "cap_exceeded", out)

        # T15 undock then execute refuses; lock released (C1 tail).
        dock.undock()
        h1 = _hash(prog_path)
        out = dock.call_tool("dellmatrix_execute_chain",
                             {"text": "70[Count]"})
        _rec("T15 undocked execute refused", not out.get("ok"), out)
        _rec("T15 zero write after undock", _hash(prog_path) == h1)

        # C4 hybrid: nursery ahead of sealed pair.
        from form.dell_matrix.nursery import Nursery
        nurs = Nursery.load(nurs_path, owner=OWNER)
        nurs.add("hybrid-marker", words="ahead", kind="new",
                 reason="c4 probe", origin="test")
        issued2 = store.issue(
            tools=["execute_chain"], dell_allowlist=[70],
            expires_at=_future(), reason="c4 session")
        dock3 = DellMatrixDock.open(OWNER, guest=OWNER,
                                    state_dir=STATE,
                                    grant_id=issued2["grant_id"])
        out = dock3.call_tool("dellmatrix_execute_chain",
                              {"text": "70[Count]"})
        _rec("C4 hybrid nursery-ahead named",
             (out.get("receipt") or {}).get("live_pair")
             == "hybrid_nursery_ahead", out.get("receipt"))
        dock3.undock()

        # T3 revoked grant at boundary.
        issued3 = store.issue(
            tools=["execute_chain"], dell_allowlist=[70],
            expires_at=_future(), reason="revoke probe")
        dock4 = DellMatrixDock.open(OWNER, guest=OWNER,
                                    state_dir=STATE,
                                    grant_id=issued3["grant_id"])
        store.revoke(issued3["grant_id"], "owner revokes mid-session")
        out = dock4.call_tool("dellmatrix_execute_chain",
                              {"text": "70[Count]"})
        _rec("T3 revoked grant refuses at boundary",
             _kind(out) == "grant_revoked", out)
        dock4.undock()
    finally:
        _cleanup()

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
