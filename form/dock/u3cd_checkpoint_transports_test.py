#!/usr/bin/env python3
"""U3c/U3d — checkpoint/rollback tools + MCP/HTTP transports.

T11 rollback unsealed/foreign refuses, pointer honesty in receipt.
Scope: checkpoint/rollback only when grant tools name them.
Transports T14: MCP handle + HTTP same dispatch/refusals; execute
token ceiling alone authorizes nothing; sovereign never listed.
INTEGRATION, unique owner canonical state, loud cleanup.
"""
import glob, hashlib, json, os, shutil, sys, threading
from datetime import datetime, timedelta, timezone
_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _ROOT not in sys.path: sys.path.insert(0, _ROOT)
STATE = os.path.join(_ROOT, "form", "state")
OWNER = "u3cdprobe"
RESULTS = []
def _rec(n, c, d=""): RESULTS.append((n, bool(c), str(d)[:240]))
def _kind(o): return (o.get("refusal") or {}).get("kind")
def _future(): return (datetime.now(timezone.utc)+timedelta(days=7)).isoformat()
def _cleanup():
    for f in glob.glob(os.path.join(STATE, f"*{OWNER}*")):
        shutil.rmtree(f) if os.path.isdir(f) else os.remove(f)
    for f in glob.glob(os.path.join(STATE, ".locks", f"*{OWNER}*")):
        os.remove(f)
def _hash(p):
    return hashlib.sha256(open(p,"rb").read()).hexdigest() if os.path.exists(p) else None

def main():
    from form.dock.grants import GrantStore
    from form.dock.library import DellMatrixDock
    _cleanup()
    try:
        store = GrantStore(OWNER, STATE)
        # Scope-limited grant: execute only -> ckpt/rollback unlisted+refused
        g1 = store.issue(tools=["execute_chain"], dell_allowlist=[8,70],
                         expires_at=_future(), reason="scope probe")
        dock = DellMatrixDock.open(OWNER, guest=OWNER, state_dir=STATE,
                                   grant_id=g1["grant_id"])
        names = [t["name"] for t in dock.tools_list()]
        _rec("checkpoint unlisted when out of scope",
             "dellmatrix_checkpoint" not in names, names)
        _rec("rollback unlisted when out of scope",
             "dellmatrix_rollback" not in names, names)
        out = dock.call_tool("dellmatrix_checkpoint", {})
        _rec("checkpoint out-of-scope refused",
             _kind(out) == "tool_not_in_scope", out)
        out = dock.call_tool("dellmatrix_rollback", {})
        _rec("rollback out-of-scope refused",
             _kind(out) == "tool_not_in_scope", out)
        man = dock.call_tool("dellmatrix_manifest", {})
        exposed = [t["name"] for t in man.get("tools_exposed", [])]
        _rec("manifest no ckpt/rollback out of scope",
             "dellmatrix_checkpoint" not in exposed
             and "dellmatrix_rollback" not in exposed, exposed)
        dock.undock()

        # Full grant
        g2 = store.issue(tools=["execute_chain","checkpoint","rollback"],
                         dell_allowlist=[8,70], expires_at=_future(),
                         reason="u3cd probe", max_chains_per_session=5)
        dock = DellMatrixDock.open(OWNER, guest=OWNER, state_dir=STATE,
                                   grant_id=g2["grant_id"])
        names = [t["name"] for t in dock.tools_list()]
        _rec("ckpt+rollback listed in scope",
             "dellmatrix_checkpoint" in names
             and "dellmatrix_rollback" in names, names)
        _rec("sovereign never listed",
             not any("confirm" in n or "grant" in n for n in names), names)
        # authority wall on new tools
        out = dock.call_tool("dellmatrix_rollback",
                             {"generation": "x", "grant_id": g2["grant_id"]})
        _rec("rollback grant_id arg rejected",
             _kind(out) == "authority_field_rejected", out)
        # T11 unsealed/foreign generation refuses zero mutation
        prog = os.path.join(STATE, f"program_{OWNER}.json")
        h0 = _hash(prog)
        out = dock.call_tool("dellmatrix_rollback",
                             {"generation": "g0000000000000000"})
        _rec("T11 unsealed generation refused", not out.get("ok"), out)
        _rec("T11 zero mutation", _hash(prog) == h0)
        # execute create, checkpoint seal, execute more, rollback
        out = dock.call_tool("dellmatrix_execute_chain",
            {"text": '08[Create](name="Keep Wish", skin="SPHERE") > 70[Count]'})
        _rec("execute before checkpoint ok", out.get("ok"), out)
        out = dock.call_tool("dellmatrix_checkpoint", {})
        _rec("checkpoint ok", out.get("ok"), out)
        gen = out.get("generation_id")
        _rec("checkpoint generation named", bool(gen), out)
        _rec("checkpoint receipt pointer honesty",
             "pointer" in json.dumps(out).lower(), out)
        out = dock.call_tool("dellmatrix_execute_chain",
            {"text": '08[Create](name="Drop Wish", skin="SPHERE") > 70[Count]'})
        _rec("execute after checkpoint ok", out.get("ok"), out)
        out = dock.call_tool("dellmatrix_rollback", {"generation": gen})
        _rec("rollback ok", out.get("ok"), out)
        _rec("rollback receipt pointer honesty",
             "pointer" in json.dumps(out).lower(), out)
        _rec("grant handle absent rollback result",
             g2["grant_id"] not in json.dumps(out))
        from form import persist_rest
        p = persist_rest.load(OWNER)
        labels = [u.label for u in p.cube.session.plane.units.values()]
        _rec("rollback restored Keep, dropped Drop",
             "Keep Wish" in labels and "Drop Wish" not in labels, labels)
        dock.undock()
        out = dock.call_tool("dellmatrix_checkpoint", {})
        _rec("undocked checkpoint refused", not out.get("ok"), out)

        # U3d HTTP: execute token ceiling alone authorizes nothing
        from form.dock.tokens import TokenStore
        from form.dock.http_api import DockHTTPServer
        import urllib.request
        ts = TokenStore(OWNER, STATE)
        bad = ts.issue("peer1", "execute", 3600)
        _rec("execute token non-owner subject refused",
             not bad.get("ok"), bad)
        tok = ts.issue(OWNER, "execute", 3600)
        _rec("execute token owner issued", tok.get("ok"), tok.keys())
        def http(server, token, tool, args):
            req = urllib.request.Request(
                server.url + "/tools/" + tool,
                data=json.dumps(args).encode(),
                headers={"Authorization": "Bearer "+token,
                         "Content-Type": "application/json"},
                method="POST")
            with urllib.request.urlopen(req, timeout=10) as r:
                return json.loads(r.read())
        # No host grant bound: execute refuses over HTTP
        srv = DockHTTPServer(OWNER, STATE)
        th = threading.Thread(target=srv.serve_forever, daemon=True); th.start()
        try:
            out = http(srv, tok["token"], "dellmatrix_execute_chain",
                       {"text": "70[Count]"})
            _rec("HTTP execute token alone authorizes nothing",
                 not out.get("ok"), out)
            out = http(srv, tok["token"], "dellmatrix_confirm", {})
            _rec("HTTP confirm sovereign refused",
                 _kind(out) == "human_sovereign_not_offered", out)
        finally:
            srv.shutdown(); srv.server_close()
        # Host grant bound: execute+checkpoint over HTTP same dispatch
        g3 = store.issue(tools=["execute_chain","checkpoint"],
                         dell_allowlist=[70], expires_at=_future(),
                         reason="http probe")
        srv = DockHTTPServer(OWNER, STATE, grant_id=g3["grant_id"])
        th = threading.Thread(target=srv.serve_forever, daemon=True); th.start()
        try:
            out = http(srv, tok["token"], "dellmatrix_execute_chain",
                       {"text": "70[Count]"})
            _rec("HTTP grant-bound execute ok", out.get("ok"), out)
            out = http(srv, tok["token"], "dellmatrix_checkpoint", {})
            _rec("HTTP grant-bound checkpoint ok", out.get("ok"), out)
            out = http(srv, tok["token"], "dellmatrix_rollback", {})
            _rec("HTTP rollback out of scope refused",
                 _kind(out) == "tool_not_in_scope", out)
            # A2A card from execute manifest lists execute, never confirm
            req = urllib.request.Request(srv.url + "/a2a/card",
                headers={"Authorization": "Bearer "+tok["token"]})
            with urllib.request.urlopen(req, timeout=10) as r:
                card = json.loads(r.read())["card"]
            skills = [s["id"] for s in card["skills"]]
            _rec("A2A card execute skill owner-bound",
                 "dellmatrix_execute_chain" in skills, skills)
            _rec("A2A card no sovereign skill",
                 not any("confirm" in s for s in skills), skills)
        finally:
            srv.shutdown(); srv.server_close()
        # MCP handle parity: same refusal kinds
        from form.dock.execute import OwnerExecuteDock
        mcp = OwnerExecuteDock(OWNER, OWNER, STATE, grant_id=g3["grant_id"])
        reply = mcp.handle({"jsonrpc":"2.0","id":1,"method":"tools/list"})
        mnames = [t["name"] for t in reply["result"]["tools"]]
        _rec("MCP tools/list execute+checkpoint",
             "dellmatrix_execute_chain" in mnames
             and "dellmatrix_checkpoint" in mnames, mnames)
        reply = mcp.handle({"jsonrpc":"2.0","id":2,"method":"tools/call",
            "params":{"name":"dellmatrix_rollback","arguments":{}}})
        _rec("MCP rollback refusal parity",
             reply["result"]["structuredContent"]["refusal"]["kind"]
             == "tool_not_in_scope", reply)
        mcp.call_tool("dellmatrix_undock", {})
    finally:
        _cleanup()
    passed = sum(1 for _, ok, _ in RESULTS if ok)
    for n, ok, d in RESULTS:
        print(f"{'PASS' if ok else 'FAIL'} {n}" + ("" if ok else f" :: {d}"))
    print(f"{passed}/{len(RESULTS)}")
    return 0 if passed == len(RESULTS) else 1

def smoke(): return main() == 0
if __name__ == "__main__": sys.exit(main())
