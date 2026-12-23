#!/usr/bin/env python3
"""ARGUS rows 06-09 disposition suite (execute.py). INTEGRATION."""
import glob, json, os, shutil, sys, uuid
from datetime import datetime, timedelta, timezone
_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, _ROOT)
STATE = os.path.join(_ROOT, "form", "state")
TAG = uuid.uuid4().hex[:8]
OWNER = f"argus0609{TAG}"
DOTOWNER = f"argus0609.{TAG}"
RESULTS = []
def _rec(n, c, d=""): RESULTS.append((n, bool(c), str(d)[:300]))
def _future(): return (datetime.now(timezone.utc)+timedelta(days=7)).isoformat()
def _cleanup():
    for pat in (f"*{OWNER}*", f"*{DOTOWNER}*", f"*argus0609_{TAG}*"):
        for f in glob.glob(os.path.join(STATE, pat)):
            shutil.rmtree(f) if os.path.isdir(f) else os.remove(f)
        for f in glob.glob(os.path.join(STATE, ".locks", pat)):
            os.remove(f)
def _dock(owner, allow, single=False):
    from form.dock.grants import GrantStore
    from form.dock.library import DellMatrixDock
    store = GrantStore(owner, STATE)
    issued = store.issue(tools=["execute_chain"], dell_allowlist=allow,
        expires_at=_future(), reason="argus probe", single_use=single,
        max_chains_per_session=5, max_atoms_per_chain=4)
    dock = DellMatrixDock.open(owner, guest=owner, state_dir=STATE,
                               grant_id=issued["grant_id"])
    return store, issued["grant_id"], dock
def main():
    _cleanup()
    try:
        # 06 replay bypass: grant only 48 / only 42
        for dell, text in ((48, "48[Macro] :: replay 1"), (42, "42[Retry]")):
            store, gid, dock = _dock(OWNER, [dell])
            out = dock.call_tool("dellmatrix_execute_chain", {"text": text})
            _rec(f"06 dell{dell} replay refused indirect",
                 not out.get("ok") and (out.get("refusal") or {}).get("kind") == "indirect_execution", out)
            dock.call_tool("dellmatrix_undock", {})
        # 08 secret redaction (ARGUS0023: non-vacuous receipt assertion)
        def _receipt_lines():
            lines = []
            for f in sorted(glob.glob(os.path.join(STATE, f"execute_receipts_*{OWNER}*"))):
                lines += open(f).read().splitlines()
            return lines
        def _receipt_pred(before, after):
            new = after[len(before):]
            return bool(new) and "PRIVATE_SECRET_XYZ" not in "\n".join(new)
        before = _receipt_lines()
        store, gid, dock = _dock(OWNER, [8])
        out = dock.call_tool("dellmatrix_execute_chain",
            {"text": '08[Create](name="safe", skin="PRIVATE_SECRET_XYZ")'})
        blob = json.dumps(out)
        after = _receipt_lines()
        # FACT: invalid skin value refuses; receipt still written, redacted.
        _rec("08 execute refused invalid skin", not out.get("ok")
             and (out.get("atoms") or [{}])[0].get("disposition") == "refused", out)
        _rec("08 secret absent result", "PRIVATE_SECRET_XYZ" not in blob, blob[:200])
        _rec("08 receipt written, secret absent new lines",
             _receipt_pred(before, after), f"before={len(before)} after={len(after)}")
        _rec("08 missing-receipt control fails predicate",
             not _receipt_pred(before, before))
        dock.call_tool("dellmatrix_undock", {})
        # 07 failure accounting: executor raises, single-use consumed.
        # ARGUS0025: exact kinds only — any-refusal assertions also accept
        # absent/expired grants and cannot prove the executor ran.
        store, gid, dock = _dock(OWNER, [8], single=True)
        pre = store.check(gid, tool="execute_chain")
        _rec("07 grant valid before injection", pre.get("ok"), pre)
        import form.mandell.executor as exmod
        orig = exmod.execute_seed
        ran = []
        def _boom(p, t):
            ran.append(True)
            raise RuntimeError("boom SECRET2")
        exmod.execute_seed = _boom
        try:
            out = dock.call_tool("dellmatrix_execute_chain", {"text": "08[Create] :: x"})
        finally:
            exmod.execute_seed = orig
        _rec("07 injected executor ran", ran == [True], ran)
        _rec("07 executor_error refused exact",
             not out.get("ok")
             and (out.get("refusal") or {}).get("kind") == "executor_error", out)
        _rec("07 error secret redacted", "SECRET2" not in json.dumps(out), out)
        chk = store.check(gid, tool="execute_chain")
        _rec("07 single-use consumed on failure exact",
             not chk.get("ok")
             and (chk.get("refusal") or {}).get("kind") == "grant_revoked", chk)
        # negative controls: unrelated refusals must not satisfy row 07
        absent = store.check("no-such-grant", tool="execute_chain")
        _rec("07 control absent grant is not revoked",
             (absent.get("refusal") or {}).get("kind") == "grant_absent", absent)
        dock.call_tool("dellmatrix_undock", {})
        # 09 dotted owner canonical paths
        store, gid, dock = _dock(DOTOWNER, [8, 70])
        out = dock.call_tool("dellmatrix_execute_chain", {"text": "08[Create] :: dotted"})
        rec = out.get("receipt") or {}
        _rec("09 dotted execute ok", out.get("ok"), out)
        _rec("09 program_hash_after measured", bool(rec.get("program_hash_after")), rec)
        dock.call_tool("dellmatrix_undock", {})
    finally:
        _cleanup()
    passed = sum(1 for _, c, _ in RESULTS if c)
    for n, c, d in RESULTS:
        print(("PASS " if c else "FAIL ") + n + ("" if c else f" :: {d}"))
    print(f"{passed}/{len(RESULTS)}")
    return 0 if passed == len(RESULTS) else 1
def smoke():
    return main() == 0
if __name__ == "__main__":
    raise SystemExit(main())
