#!/usr/bin/env python3
"""ARGUS rows 10-13 (Ledger 0010, Codex P1/P2 on #555).

10 refused rollback must not skip pre-execution seal.
11 concurrent HTTP execute on one session respects chain cap.
12 revoked/expired token releases execute-session lock.
13 propose after load must not stale-cache nursery for ckpt/rollback.
INTEGRATION, unique owner canonical state, loud cleanup.
"""
import glob, json, os, shutil, sys, threading, urllib.request
from datetime import datetime, timedelta, timezone
_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
if _ROOT not in sys.path: sys.path.insert(0, _ROOT)
STATE = os.path.join(_ROOT, "form", "state")
OWNER = "argus1013probe"
RESULTS = []
def _rec(n, c, d=""): RESULTS.append((n, bool(c), str(d)[:240]))
def _future(): return (datetime.now(timezone.utc)+timedelta(days=7)).isoformat()
def _cleanup():
    for f in glob.glob(os.path.join(STATE, f"*{OWNER}*")):
        shutil.rmtree(f) if os.path.isdir(f) else os.remove(f)
    for f in glob.glob(os.path.join(STATE, ".locks", f"*{OWNER}*")):
        os.remove(f)
CHAIN = '08[Create](name="Argus Wish", skin="SPHERE") > 70[Count]'

def _dock(store, max_chains=5):
    from form.dock.library import DellMatrixDock
    g = store.issue(tools=["execute_chain", "checkpoint", "rollback"],
                    dell_allowlist=[8, 70], expires_at=_future(),
                    reason="argus probe", max_chains_per_session=max_chains)
    return DellMatrixDock.open(OWNER, guest=OWNER, state_dir=STATE,
                               grant_id=g["grant_id"]), g

def main():
    from form.dock.grants import GrantStore
    from form.dock.tokens import TokenStore
    from form.dock.http_api import DockHTTPServer
    _cleanup()
    server = None
    try:
        store = GrantStore(OWNER, STATE)
        # Row 10: refused rollback first, then execute must seal.
        dock, _ = _dock(store)
        out = dock.call_tool("dellmatrix_rollback",
                             {"generation": "g0000000000000000"})
        _rec("10 refused rollback refused", not out.get("ok"), out)
        out = dock.call_tool("dellmatrix_execute_chain", {"text": CHAIN})
        seal = (out.get("receipt") or {}).get("seal_generation")
        _rec("10 execute after refused rollback ok", out.get("ok"), out)
        _rec("10 pre-execution seal present", bool(seal), out.get("receipt"))
        # Row 13: propose after load, checkpoint+rollback still work,
        # pending proposal survives checkpoint.
        out = dock.call_tool("dellmatrix_checkpoint", {})
        _rec("13 checkpoint before propose ok", out.get("ok"), out)
        out = dock.call_tool("dellmatrix_propose", {
            "label": "Argus pending", "words": "survive checkpoint",
            "reason": "argus row13 probe"})
        _rec("13 propose ok", out.get("ok"), out)
        out = dock.call_tool("dellmatrix_checkpoint", {})
        _rec("13 checkpoint after propose ok", out.get("ok"), out)
        gen = out.get("generation_id")
        out = dock.call_tool("dellmatrix_rollback", {"generation": gen})
        _rec("13 rollback after propose ok", out.get("ok"), out)
        npath = os.path.join(STATE, f"nursery_{OWNER}.json")
        ndata = json.load(open(npath)) if os.path.exists(npath) else {}
        _rec("13 pending proposal survives",
             "argus_pending" in json.dumps(ndata), list(ndata)[:5])
        dock.undock()

        # Rows 11+12 over HTTP.
        g = store.issue(tools=["execute_chain", "checkpoint", "rollback"],
                        dell_allowlist=[8, 70], expires_at=_future(),
                        reason="argus http", max_chains_per_session=1)
        server = DockHTTPServer(OWNER, STATE, grant_id=g["grant_id"])
        threading.Thread(target=server.serve_forever, daemon=True).start()
        ts = TokenStore(OWNER, STATE)
        tok = ts.issue(OWNER, "execute", 3600)
        def http(token, path, args):
            req = urllib.request.Request(
                server.url + path,
                data=json.dumps(args).encode(),
                headers={"Authorization": f"Bearer {token}",
                         "Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    return json.loads(r.read())
            except urllib.error.HTTPError as e:
                return json.loads(e.read())
        # Row 11: two concurrent executes, cap=1 -> exactly one ok.
        results = []
        def worker():
            results.append(http(tok["token"], "/execute", {"text": CHAIN}))
        threads = [threading.Thread(target=worker) for _ in range(2)]
        for t in threads: t.start()
        for t in threads: t.join(60)
        oks = sum(1 for r in results if r.get("ok"))
        _rec("11 concurrent execute cap=1 exactly one ok",
             oks == 1, results)
        # Row 12: revoke token, replacement token session can execute.
        ts.revoke(tok["token_id"], "argus row12 probe")
        tok2 = ts.issue(OWNER, "execute", 3600)
        out = http(tok2["token"], "/execute", {"text": CHAIN})
        _rec("12 replacement session executes after revoke",
             out.get("ok"), out)
        # Row 12b (ARGUS0028/Critic P1): retirement must not undock
        # a session whose request is still in flight (session lock
        # held); it defers until the operation completes.
        class _FakeDock:
            undocked = False
            def undock(self):
                self.undocked = True
                return {"ok": True}
        fake = _FakeDock()
        server._sessions[tok["token_id"]] = fake
        held = server.session_lock(tok["token_id"])
        held.acquire()
        try:
            with server._sessions_guard:
                server._retire_invalid_sessions()
            _rec("12b busy revoked session not undocked",
                 not fake.undocked
                 and tok["token_id"] in server._sessions, fake.undocked)
        finally:
            held.release()
        with server._sessions_guard:
            server._retire_invalid_sessions()
        _rec("12b idle revoked session retired after release",
             fake.undocked
             and tok["token_id"] not in server._sessions, fake.undocked)
    finally:
        if server is not None:
            server.shutdown(); server.server_close()
        _cleanup()
    passed = sum(1 for _, c, _ in RESULTS if c)
    for n, c, d in RESULTS:
        print(("PASS " if c else "FAIL ") + n + ("" if c else f" :: {d}"))
    print(f"{passed}/{len(RESULTS)}")
    return 0 if passed == len(RESULTS) else 1

def smoke():
    return main() == 0

if __name__ == "__main__":
    sys.exit(main())
