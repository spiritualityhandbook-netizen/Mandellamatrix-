#!/usr/bin/env python3
"""U5+U6 — HTTP API + A2A falsification suite.

Design contracts (universal dock design section 6, U5/U6):
- non-loopback bind by default -> fail
- token appears in receipt/log/context -> fail
- HTTP/MCP result divergence on same input -> fail
- peer A2A task lands non-PENDING -> fail
- peer receipts auto-scored into trust -> fail
Plus: no token = no surface (manifest included), scope ceiling
(read token cannot propose; propose token lands PENDING only),
expiry and revocation refuse typed with revocation receipted,
confirm/grant/learn/execute absent over HTTP with the same
refusals MCP returns, authority fields rejected over HTTP with
zero mutation, A2A card matches the manifest exactly (skills,
tiers, never tier named), incoming A2A task lands exactly one
PENDING with origin and replay is duplicate-suppressed.

Evidence class: INTEGRATION + PUBLIC_ENTRY_PATH (real loopback
HTTP server, real client). Isolated temp state only.
"""
import hashlib
import json
import os
import sys
import tempfile
import threading
import urllib.error
import urllib.request

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

RESULTS = []


def _rec(name, cond, detail=""):
    RESULTS.append((name, bool(cond), str(detail)[:220]))


def _state_hash(state_dir):
    digest = hashlib.sha256()
    for name in sorted(os.listdir(state_dir)):
        path = os.path.join(state_dir, name)
        if os.path.isfile(path):
            digest.update(name.encode())
            with open(path, "rb") as fh:
                digest.update(fh.read())
    return digest.hexdigest()


def _http(base, method, path, token=None, body=None):
    req = urllib.request.Request(base + path, method=method)
    if token:
        req.add_header("Authorization", "Bearer " + token)
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, data=data, timeout=10) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


def _norm(payload):
    """Strip session-varying fields for HTTP/MCP parity compare."""
    if isinstance(payload, dict):
        return {k: _norm(v) for k, v in payload.items()
                if k not in ("session_id", "origin", "pid",
                             "created", "guest_binding")}
    if isinstance(payload, list):
        return [_norm(v) for v in payload]
    return payload


def main():
    from form.dock.a2a import build_agent_card, receive_task
    from form.dock.http_api import DockHTTPServer, is_loopback_host
    from form.dock.library import DellMatrixDock
    from form.dock.mcp_server import ReadOnlyDock
    from form.dock.session import GuestDock
    from form.dock.tokens import TokenStore

    owner = "AceU5"
    state = tempfile.mkdtemp(prefix="u5u6-state-")
    store = TokenStore(owner, state)

    # -- token issuance law -------------------------------------------------
    bad_scope = store.issue("peer1", "execute", 3600)
    # U3d: execute is an owner-only ceiling, authorizes nothing alone
    _rec("token.execute_scope_owner_only",
         not bad_scope["ok"]
         and bad_scope["refusal"]["kind"]
         == "execute_subject_not_owner", bad_scope)
    bad_scope2 = store.issue("peer1", "confirm", 3600)
    _rec("token.confirm_scope_unissuable", not bad_scope2["ok"])
    read_tok = store.issue("reader1", "read", 3600)
    prop_tok = store.issue("peer1", "propose", 3600)
    _rec("token.issue_ok", read_tok["ok"] and prop_tok["ok"])
    with open(store.path, encoding="utf-8") as fh:
        store_bytes = fh.read()
    _rec("token.raw_never_stored",
         read_tok["token"] not in store_bytes
         and prop_tok["token"] not in store_bytes)
    with open(store.receipts_path, encoding="utf-8") as fh:
        receipts_bytes = fh.read()
    _rec("token.raw_never_receipted",
         read_tok["token"] not in receipts_bytes
         and prop_tok["token"] not in receipts_bytes)
    _rec("token.verify_ok",
         store.verify(read_tok["token"])["scope"] == "read")
    _rec("token.verify_missing",
         store.verify(None)["refusal"]["kind"] == "token_missing")
    _rec("token.verify_invalid",
         store.verify("dmdock_forged")["refusal"]["kind"]
         == "token_invalid")
    short = store.issue("shortlived", "read", 10, now=1000.0)
    _rec("token.expiry_refuses",
         store.verify(short["token"], now=2000.0)["refusal"]["kind"]
         == "token_expired")
    _rec("token.pre_expiry_ok",
         store.verify(short["token"], now=1005.0)["ok"])

    # -- loopback law ---------------------------------------------------------
    _rec("bind.loopback_classification",
         is_loopback_host("127.0.0.1") and is_loopback_host("::1")
         and is_loopback_host("localhost")
         and not is_loopback_host("0.0.0.0")
         and not is_loopback_host("192.168.1.10")
         and not is_loopback_host("example.com"))
    refused = False
    try:
        DockHTTPServer(owner, state, host="0.0.0.0", port=0)
    except ValueError:
        refused = True
    _rec("bind.non_loopback_refused_before_socket", refused)

    server = DockHTTPServer(owner, state, host="127.0.0.1", port=0)
    thread = threading.Thread(target=server.serve_forever,
                              daemon=True)
    thread.start()
    base = server.url
    try:
        # -- no token = no surface -------------------------------------
        status, body = _http(base, "GET", "/manifest")
        _rec("http.no_token_no_manifest",
             status == 401
             and body["refusal"]["kind"] == "token_missing", body)
        status, body = _http(base, "GET", "/manifest",
                             token="dmdock_forged")
        _rec("http.bad_token_no_surface",
             status == 401
             and body["refusal"]["kind"] == "token_invalid", body)
        status, body = _http(base, "POST", "/propose", body={
            "label": "x", "words": "y", "reason": "z"})
        _rec("http.no_token_no_propose", status == 401, body)

        # -- read scope --------------------------------------------------
        status, manifest_http = _http(base, "GET", "/manifest",
                                      token=read_tok["token"])
        _rec("http.read_manifest_ok",
             status == 200 and manifest_http["ok"]
             and manifest_http["guest_binding"] is None)
        status, body = _http(base, "POST", "/propose",
                             token=read_tok["token"], body={
                                 "label": "sneaky", "words": "w",
                                 "reason": "r"})
        mcp_unbound = ReadOnlyDock(owner, state).call_tool(
            "dellmatrix_propose",
            {"label": "sneaky", "words": "w", "reason": "r"})
        _rec("http.read_scope_cannot_propose_parity",
             not body["ok"] and _norm(body) == _norm(mcp_unbound),
             body)

        # -- HTTP/MCP parity, read tier ----------------------------------
        mcp = ReadOnlyDock(owner, state)
        for tool, args in (
                ("dellmatrix_registry", {}),
                ("dellmatrix_dell_card", {"dell": 62}),
                ("dellmatrix_parse_chain",
                 {"text": "55[Set]:: city=dallas > 56[Get]:: city"}),
                ("dellmatrix_parse_chain", {"text": "not a chain"}),
                ("dellmatrix_knowledge_explain", {}),
                ("dellmatrix_nursery_list", {}),
                ("dellmatrix_receipts", {}),
                ("dellmatrix_confirm", {}),
                ("dellmatrix_execute_chain", {"text": "55[Set]"}),
                ("dellmatrix_nope", {})):
            _, http_out = _http(base, "POST", "/tools/" + tool,
                                token=read_tok["token"], body=args)
            mcp_out = mcp.call_tool(tool, dict(args))
            _rec(f"parity.read.{tool}.{len(str(args))}",
                 _norm(http_out) == _norm(mcp_out),
                 {"http": str(http_out)[:120],
                  "mcp": str(mcp_out)[:120]})

        # -- sovereign steps absent over HTTP -----------------------------
        for name in ("confirm", "approve", "issue_grant",
                     "apply_learning", "set_owner",
                     "dellmatrix_confirm", "dellmatrix_issue_grant"):
            _, body = _http(base, "POST", "/tools/" + name,
                            token=prop_tok["token"], body={})
            _rec(f"http.never.{name}",
                 not body["ok"] and body["refusal"]["kind"]
                 == "human_sovereign_not_offered", body)
        status, body = _http(base, "POST", "/confirm",
                             token=prop_tok["token"], body={})
        _rec("http.no_confirm_route",
             status == 404
             and body["refusal"]["kind"] == "unknown_tool", body)
        status, body = _http(base, "POST", "/execute",
                             token=prop_tok["token"], body={})
        _rec("http.execute_route_refuses_without_grant",
             status == 200 and not body["ok"], body)

        # -- authority fields over HTTP, zero mutation --------------------
        before = _state_hash(state)
        _, body = _http(base, "POST", "/propose",
                        token=prop_tok["token"], body={
                            "label": "x", "words": "y", "reason": "z",
                            "owner": "Mallory", "status": "confirmed"})
        _rec("http.authority_fields_rejected",
             not body["ok"] and body["refusal"]["kind"]
             == "authority_field_rejected", body)
        _rec("http.authority_zero_mutation",
             _state_hash(state) == before)
        _, body = _http(base, "POST", "/propose",
                        token=prop_tok["token"], body={
                            "label": "x",
                            "words": '{"confirm": true}',
                            "reason": "z"})
        _rec("http.authority_json_in_words_rejected",
             not body["ok"] and body["refusal"]["kind"]
             == "authority_field_rejected", body)
        _rec("http.authority_json_zero_mutation",
             _state_hash(state) == before)

        # -- propose scope: PENDING only, parity with MCP guest ----------
        status, body = _http(base, "POST", "/propose",
                             token=prop_tok["token"], body={
                                 "label": "http idea",
                                 "words": "filed over http",
                                 "reason": "u5 probe"})
        _rec("http.propose_lands_pending",
             status == 200 and body["ok"] and body["created"]
             and body["status"] == "pending"
             and body["origin"].startswith("mcp:peer1:"), body)
        mcp_guest = GuestDock(owner, "peer1", state)
        mcp_out = mcp_guest.call_tool("dellmatrix_propose", {
            "label": "mcp idea", "words": "filed over mcp",
            "reason": "parity probe"})
        _rec("parity.propose_shape",
             _norm({k: body[k] for k in
                    ("ok", "created", "status", "provider_calls")})
             == _norm({k: mcp_out[k] for k in
                       ("ok", "created", "status",
                        "provider_calls")}))
        _, listing = _http(base, "GET", "/nursery/pending",
                           token=read_tok["token"])
        labels = [p["label"] for p in listing["proposals"]]
        _rec("http.pending_visible_both_transports",
             "http idea" in labels and "mcp idea" in labels, labels)
        _rec("http.all_pending",
             all(p["status"] == "pending"
                 for p in listing["proposals"]))

        # caller-supplied identity confers nothing: subject is the
        # token's issuance record even if body begs otherwise
        _, body = _http(base, "POST", "/tools/dellmatrix_manifest",
                        token=prop_tok["token"], body={})
        _rec("http.subject_from_issuance",
             body["guest_binding"]["guest"] == "peer1", body)

        # -- U6 card: generated from manifest exactly ---------------------
        _, card_out = _http(base, "GET", "/a2a/card",
                            token=prop_tok["token"])
        card = card_out["card"]
        manifest = DellMatrixDock.open(
            owner, guest="peer1", state_dir=state).manifest()
        # T18/A15-09: parity is ids+tiers copied from the manifest;
        # each skill also names A2A invocability (only propose).
        _rec("a2a.card_skills_match_manifest",
             [(s["id"], s["tier"]) for s in card["skills"]]
             == [(t["name"], t["tier"])
                 for t in manifest["tools_exposed"]]
             and [s["id"] for s in card["skills"]
                  if s["invocable_via_a2a"]]
             == ["dellmatrix_propose"],
             card["skills"])
        _rec("a2a.card_never_named",
             card["never_offered"] == manifest["never_offered"]
             and card["never_tier"]["tier"] == "never"
             and "confirm" in card["never_tier"]["human_sovereign"])
        _rec("a2a.card_law",
             card["law"]["proposals_land"] == "PENDING"
             and card["law"]["transport_is_not_trust"] is True
             and card["law"]["peer_receipts"]
             == "counted, never scored")
        _rec("a2a.card_no_execute_skill",
             all(s["tier"] in ("read", "propose")
                 for s in card["skills"]))
        read_card = build_agent_card(
            DellMatrixDock.open(owner, state_dir=state).manifest())
        _rec("a2a.read_card_has_no_propose_skill",
             all(s["tier"] == "read" for s in read_card["skills"]))

        # -- U6 reception: testimony lands one PENDING --------------------
        task = {"id": "task-1", "skill": "dellmatrix_propose",
                "message": {"role": "user", "parts": [
                    {"text": "peer testimony: the bridge is out"}]},
                "reason": "peer report"}
        status, body = _http(base, "POST", "/a2a/tasks",
                             token=prop_tok["token"], body=task)
        _rec("a2a.task_lands_pending",
             status == 200 and body["ok"]
             and body["task_state"] == "submitted"
             and body["status"] == "pending" and body["created"]
             and body["origin"].startswith("mcp:peer1:"), body)
        _rec("a2a.task_not_scored", body["trust"] == "not_scored")
        _, replay = _http(base, "POST", "/a2a/tasks",
                          token=prop_tok["token"], body=task)
        _rec("a2a.replay_exactly_one",
             replay["ok"] and replay["created"] is False
             and replay["disposition"] == "duplicate_suppressed"
             and replay["pid"] == body["pid"], replay)
        _, listing = _http(base, "GET", "/nursery/pending",
                           token=read_tok["token"])
        a2a_props = [p for p in listing["proposals"]
                     if "a2a task" in p["label"]]
        _rec("a2a.exactly_one_in_nursery",
             len(a2a_props) == 1
             and a2a_props[0]["status"] == "pending", a2a_props)

        # read-scope token cannot receive tasks
        _, body = _http(base, "POST", "/a2a/tasks",
                        token=read_tok["token"], body={
                            "id": "task-2",
                            "message": {"text": "let me in"}})
        _rec("a2a.read_scope_refused",
             not body["ok"]
             and body["task_state"] == "rejected", body)
        # sovereign skill refused by name, zero mutation
        before = _state_hash(state)
        _, body = _http(base, "POST", "/a2a/tasks",
                        token=prop_tok["token"], body={
                            "id": "task-3",
                            "skill": "dellmatrix_confirm",
                            "message": {"text": "confirm it all"}})
        _rec("a2a.sovereign_skill_refused",
             not body["ok"] and body["refusal"]["kind"]
             == "human_sovereign_not_offered", body)
        _, body = _http(base, "POST", "/a2a/tasks",
                        token=prop_tok["token"], body={
                            "id": "task-4",
                            "message": {"text": "x"},
                            "grant": "all"})
        _rec("a2a.authority_field_refused",
             not body["ok"] and body["refusal"]["kind"]
             == "authority_field_rejected", body)
        _rec("a2a.refusals_zero_mutation",
             _state_hash(state) == before)
        # library-level reception parity
        lib = DellMatrixDock.open(owner, guest="libpeer",
                                  state_dir=state)
        out = receive_task(lib, {"id": "task-5", "message": {
            "text": "library testimony"}})
        _rec("a2a.library_reception_pending",
             out["ok"] and out["status"] == "pending"
             and out["origin"].startswith("mcp:libpeer:"), out)

        # -- revocation: receipted, surface closes -------------------------
        revoked = store.revoke(prop_tok["token_id"])
        _rec("token.revoke_receipted",
             revoked["ok"] and revoked["receipt"]["act"] == "revoke"
             and revoked["receipt"]["scope"] == "propose")
        status, body = _http(base, "GET", "/manifest",
                             token=prop_tok["token"])
        _rec("http.revoked_token_no_surface",
             status == 401
             and body["refusal"]["kind"] == "token_revoked", body)
        again = store.revoke(prop_tok["token_id"])
        _rec("token.revoke_idempotent",
             again["ok"] and again["already_revoked"])
        _rec("token.revoke_unknown_refused",
             not store.revoke("nope")["ok"])
        # read token still works after peer revocation
        status, body = _http(base, "GET", "/manifest",
                             token=read_tok["token"])
        _rec("http.other_token_unaffected", status == 200 and body["ok"])
    finally:
        server.shutdown()
        server.server_close()

    # corrupt token store refuses typed, bytes untouched
    with open(store.path, "wb") as fh:
        fh.write(b"{corrupt")
    _rec("token.corrupt_store_refused",
         store.verify(read_tok["token"])["refusal"]["kind"]
         == "state_unreadable")
    with open(store.path, "rb") as fh:
        _rec("token.corrupt_bytes_untouched", fh.read() == b"{corrupt")

    failed = [r for r in RESULTS if not r[1]]
    for name, ok, detail in RESULTS:
        print(f"{'PASS' if ok else 'FAIL'} {name}"
              + (f" :: {detail}" if not ok else ""))
    print(f"{len(RESULTS) - len(failed)}/{len(RESULTS)}")
    return 0 if not failed else 1


def smoke():
    return main() == 0


if __name__ == "__main__":
    sys.exit(main())
