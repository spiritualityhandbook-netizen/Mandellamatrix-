#!/usr/bin/env python3
"""Tranche 6 — dock session hardening (DOCK-02/03/04/06/10).

Failing-first rows for: undock closes every guest surface (not just
propose/execute — MCP resources/templates/list and the HTTP A2A card
included), guest nursery_list is guest-scoped (not owner-wide),
propose pending quotas refuse whole (guest + owner-total, A2A shares
the same door), HTTP Content-Length validation (negative / duplicate /
chunked / oversize cannot bypass the body cap or desync keep-alive),
and dock stores serialize load-modify-save (concurrent issue/revoke
cannot corrupt JSON or resurrect a revoked token/grant).

Isolated state only (tempfile under TMPDIR); no canonical form/state.
"""
from __future__ import annotations

import json
import os
import socket
import sys
import tempfile
import threading
from datetime import datetime, timedelta, timezone

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

RESULTS = []


def _rec(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))


def _kind(out):
    return (out.get("refusal") or {}).get("kind")


def _future_iso(hours=2):
    return (datetime.now(timezone.utc)
            + timedelta(hours=hours)).isoformat()


def main():
    from form.dock import session as session_mod
    from form.dock.adapters import AdapterRegistry
    from form.dock.a2a import receive_task
    from form.dock.grants import GrantStore
    from form.dock.http_api import DockHTTPServer
    from form.dock.library import DellMatrixDock
    from form.dock.mcp_server import ReadOnlyDock
    from form.dock.psalm_latitude import LatitudeEnvelopeStore
    from form.dock.session import GuestDock
    from form.dock.tokens import TokenStore

    owner = "ace"

    # -- DOCK-03: guest nursery_list is guest-scoped --------------------
    state = tempfile.mkdtemp(prefix="t6-scope-")
    other = GuestDock(owner, "other-guest", state)
    other.propose("other secret label", "other words xyz", "r")
    mine = GuestDock(owner, "my-guest", state)
    mine.propose("my label", "my words", "r")
    listing = mine.call_tool("dellmatrix_nursery_list", {})
    labels = [p.get("label") for p in listing.get("proposals", [])]
    _rec("scope.guest_sees_own_only",
         listing.get("ok") and labels == ["my label"]
         and "other words xyz" not in json.dumps(listing), listing)
    res = mine.read_resource("dellmatrix://nursery/pending")
    _rec("scope.resource_guest_scoped",
         "other secret label" not in json.dumps(res), res)
    ro = ReadOnlyDock(owner, state).call_tool(
        "dellmatrix_nursery_list", {})
    _rec("scope.read_tier_owner_wide_kept",
         ro.get("ok") and len(ro.get("proposals", [])) == 2, ro)
    own = GuestDock(owner, owner, state)
    own_listing = own.call_tool("dellmatrix_nursery_list", {})
    _rec("scope.owner_session_owner_wide",
         own_listing.get("ok")
         and len(own_listing.get("proposals", [])) == 2, own_listing)

    # -- DOCK-02: undock closes every surface ---------------------------
    fs_root = tempfile.mkdtemp(prefix="t6-fs-")
    with open(os.path.join(fs_root, "hello.txt"), "w") as fh:
        fh.write("hello adapter")
    reg = AdapterRegistry(owner, state)
    reg.register_filesystem(fs_root)
    dock = GuestDock(owner, "leaver", state, adapter_registry=reg)
    dock.propose("before undock", "w", "r")
    templates = dock.handle({"jsonrpc": "2.0", "id": 8,
                             "method": "resources/templates/list"})
    _rec("undock.templates_listed_while_docked",
         [t.get("uriTemplate") for t in
          templates["result"]["resourceTemplates"]]
         == ["dellmatrix://dells/{n}"], templates)
    out = dock.call_tool("dellmatrix_undock", {})
    _rec("undock.ok", out.get("ok") and out.get("docked") is False, out)
    for tool, args in (
            ("dellmatrix_manifest", {}),
            ("dellmatrix_registry", {}),
            ("dellmatrix_dell_card", {"dell": 62}),
            ("dellmatrix_parse_chain", {"text": "55[Set]"}),
            ("dellmatrix_nursery_list", {}),
            ("dellmatrix_receipts", {}),
            ("dellmatrix_knowledge_explain", {}),
            ("dellmatrix_ledger_query", {"question": "component_history"}),
            ("dellmatrix_adapters", {}),
            ("dellmatrix_adapter_list_directory",
             {"adapter_id": "filesystem.readonly"}),
            ("dellmatrix_adapter_read_file",
             {"adapter_id": "filesystem.readonly", "path": "hello.txt"}),
            ("dellmatrix_propose",
             {"label": "x", "words": "y", "reason": "z"}),
            ("dellmatrix_propose_chain",
             {"text": "55[Set]", "reason": "z"}),
            ("dellmatrix_adapter_propose_finding",
             {"adapter_id": "filesystem.readonly", "path": "hello.txt",
              "label": "x", "reason": "z"})):
        out = dock.call_tool(tool, dict(args))
        _rec(f"undock.refuses.{tool}",
             not out.get("ok") and _kind(out) == "undocked"
             and "hello adapter" not in json.dumps(out), out)
    _rec("undock.tools_list_empty", dock.tools_list() == [],
         dock.tools_list())
    _rec("undock.resources_list_empty", dock.resources_list() == [],
         dock.resources_list())
    out = dock.read_resource("dellmatrix://nursery/pending")
    _rec("undock.resource_refused",
         not out.get("ok") and _kind(out) == "undocked", out)
    _rec("undock.prompts_list_empty", dock.prompts_list() == [],
         dock.prompts_list())
    out = dock.get_prompt("dock_onboarding")
    _rec("undock.prompt_refused",
         not out.get("ok") and _kind(out) == "undocked", out)
    _rec("undock.direct_nursery_refused",
         _kind(dock.nursery_list()) == "undocked", dock.nursery_list())
    _rec("undock.direct_receipts_refused",
         _kind(dock.receipts()) == "undocked", dock.receipts())
    handle_out = dock.handle({"jsonrpc": "2.0", "id": 9,
                              "method": "tools/list"})
    _rec("undock.handle_tools_list_empty",
         handle_out["result"]["tools"] == [], handle_out)
    _rec("undock.resource_templates_list_empty",
         dock.resource_templates_list() == [],
         dock.resource_templates_list())
    handle_out = dock.handle({"jsonrpc": "2.0", "id": 10,
                              "method": "resources/templates/list"})
    _rec("undock.handle_templates_list_empty",
         handle_out["result"]["resourceTemplates"] == [], handle_out)

    # -- DOCK-04: propose quotas -----------------------------------------
    qstate = tempfile.mkdtemp(prefix="t6-quota-")
    saved = (getattr(session_mod, "MAX_PENDING_PER_GUEST", None),
             getattr(session_mod, "MAX_PENDING_TOTAL", None))
    try:
        session_mod.MAX_PENDING_PER_GUEST = 3
        session_mod.MAX_PENDING_TOTAL = 100
        flood = GuestDock(owner, "flooder", qstate)
        created = [flood.propose(f"flood {i}", f"words {i}", "r")
                   for i in range(3)]
        _rec("quota.under_cap_created",
             all(c.get("created") for c in created), created)
        over = flood.propose("flood 3", "words 3", "r")
        _rec("quota.per_guest_refuses_whole",
             not over.get("ok") and _kind(over) == "bound_exceeded"
             and over["refusal"].get("quota") == "per_guest_pending",
             over)
        dup = flood.propose("flood 0", "words 0", "r")
        _rec("quota.duplicate_still_suppressed",
             dup.get("ok") and dup.get("created") is False, dup)
        # A fresh session for the same guest does not reset the quota.
        again = GuestDock(owner, "flooder", qstate)
        over2 = again.propose("flood new session", "words", "r")
        _rec("quota.survives_redock",
             not over2.get("ok") and _kind(over2) == "bound_exceeded",
             over2)
        # Another guest is unaffected by the flooder's cap...
        neighbour = GuestDock(owner, "neighbour", qstate)
        ok_out = neighbour.propose("neighbour idea", "w", "r")
        _rec("quota.other_guest_unaffected",
             ok_out.get("created") is True, ok_out)
        # ...until the owner-total pending cap binds everyone.
        session_mod.MAX_PENDING_TOTAL = 4
        third = GuestDock(owner, "third", qstate)
        over3 = third.propose("one too many", "w", "r")
        _rec("quota.total_refuses_whole",
             not over3.get("ok") and _kind(over3) == "bound_exceeded"
             and over3["refusal"].get("quota") == "total_pending",
             over3)
        # A2A reception shares the same budget/door.
        facade = DellMatrixDock.open(owner, guest="third",
                                     state_dir=qstate)
        a2a_out = receive_task(facade, {
            "id": "t1", "message": {"text": "peer flood"}})
        _rec("quota.a2a_shares_budget",
             not a2a_out.get("ok")
             and _kind(a2a_out) == "bound_exceeded", a2a_out)
        listing = ReadOnlyDock(owner, qstate).nursery_list()
        _rec("quota.no_extra_landings",
             len(listing.get("proposals", [])) == 4, listing)
    finally:
        (session_mod.MAX_PENDING_PER_GUEST,
         session_mod.MAX_PENDING_TOTAL) = saved

    # -- DOCK-06: HTTP body hardening -------------------------------------
    hstate = tempfile.mkdtemp(prefix="t6-http-")
    tokens = TokenStore(owner, hstate)
    issued = tokens.issue("http-guest", "propose", 3600)
    raw_token = issued["token"]
    server = DockHTTPServer(owner, hstate)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    def raw_http(payload: bytes) -> bytes:
        with socket.create_connection(("127.0.0.1", port),
                                      timeout=10) as sock:
            try:
                sock.sendall(payload)
                sock.shutdown(socket.SHUT_WR)
            except OSError:
                pass  # server refused + closed before body arrived
            chunks = []
            try:
                while True:
                    chunk = sock.recv(65536)
                    if not chunk:
                        break
                    chunks.append(chunk)
            except OSError:
                pass
            return b"".join(chunks)

    def post_headers(extra: bytes, body: bytes) -> bytes:
        return (b"POST /propose HTTP/1.1\r\nHost: 127.0.0.1\r\n"
                b"Authorization: Bearer " + raw_token.encode()
                + b"\r\nContent-Type: application/json\r\n"
                + extra + b"\r\n" + body)

    body = json.dumps({"label": "neg", "words": "w",
                       "reason": "r"}).encode()
    resp = raw_http(post_headers(b"Content-Length: -1\r\n", body))
    _rec("http.negative_content_length_refused",
         resp.startswith(b"HTTP/1.1 400")
         and b"invalid_request" in resp, resp[:300])
    resp = raw_http(post_headers(
        b"Content-Length: " + str(len(body)).encode()
        + b"\r\nContent-Length: " + str(len(body)).encode()
        + b"\r\n", body))
    _rec("http.duplicate_content_length_refused",
         resp.startswith(b"HTTP/1.1 400"), resp[:300])
    resp = raw_http(post_headers(
        b"Transfer-Encoding: chunked\r\n",
        b"%x\r\n%s\r\n0\r\n\r\n" % (len(body), body)))
    _rec("http.chunked_refused",
         resp.startswith(b"HTTP/1.1 400"), resp[:300])
    resp = raw_http(post_headers(b"Content-Length: +5\r\n", body))
    _rec("http.signed_content_length_refused",
         resp.startswith(b"HTTP/1.1 400"), resp[:300])
    big = b"x" * (64 * 1024 + 1)
    resp = raw_http(post_headers(
        b"Content-Length: " + str(len(big)).encode() + b"\r\n", big))
    _rec("http.oversize_refused_and_close",
         resp.startswith(b"HTTP/1.1 400")
         and b"connection: close" in resp.lower(), resp[:300])
    listing = ReadOnlyDock(owner, hstate).nursery_list()
    _rec("http.no_proposal_from_bypasses",
         listing.get("proposals") == [], listing)
    good = json.dumps({"label": "good", "words": "w",
                       "reason": "r"}).encode()
    resp = raw_http(post_headers(
        b"Content-Length: " + str(len(good)).encode() + b"\r\n", good))
    _rec("http.valid_propose_still_works",
         resp.startswith(b"HTTP/1.1 200") and b'"created": true' in resp,
         resp[:300])
    # Auth failure with an unread body must close, not desync keep-alive.
    resp = raw_http(
        b"POST /propose HTTP/1.1\r\nHost: 127.0.0.1\r\n"
        b"Content-Length: " + str(len(good)).encode()
        + b"\r\n\r\n" + good)
    _rec("http.auth_failure_closes_unread_body",
         resp.startswith(b"HTTP/1.1 401")
         and b"connection: close" in resp.lower(), resp[:300])
    # DOCK-02 over HTTP: the A2A card is a guest surface too. While
    # docked it serves; after undock (same token/session) it must
    # refuse typed, never a 200 card built from a refused manifest.
    def authed(method: bytes, path: bytes,
               payload: bytes = b"") -> bytes:
        return raw_http(
            method + b" " + path + b" HTTP/1.1\r\n"
            b"Host: 127.0.0.1\r\n"
            b"Authorization: Bearer " + raw_token.encode() + b"\r\n"
            b"Content-Type: application/json\r\n"
            b"Content-Length: " + str(len(payload)).encode()
            + b"\r\n\r\n" + payload)

    resp = authed(b"GET", b"/a2a/card")
    _rec("http.card_while_docked",
         resp.startswith(b"HTTP/1.1 200") and b'"card"' in resp
         and b'"skills"' in resp, resp[:300])
    resp = authed(b"POST", b"/tools/dellmatrix_undock", b"{}")
    _rec("http.undock_via_tools_route",
         resp.startswith(b"HTTP/1.1 200")
         and b'"docked": false' in resp, resp[:300])
    resp = authed(b"GET", b"/a2a/card")
    _rec("http.card_after_undock_refused_typed",
         resp.startswith(b"HTTP/1.1 403")
         and b'"ok": false' in resp and b'"undocked"' in resp
         and b'"card"' not in resp, resp[:300])
    server.shutdown()
    server.server_close()

    # -- DOCK-10: store races ----------------------------------------------
    tstate = tempfile.mkdtemp(prefix="t6-tokens-")
    store = TokenStore(owner, tstate)
    seed = store.issue("seed", "propose", 3600)
    errors, issued_all = [], []

    def issue_many(n):
        try:
            for i in range(n):
                out = TokenStore(owner, tstate).issue(
                    f"guest-{threading.get_ident()}-{i}",
                    "propose", 3600)
                if out.get("ok"):
                    issued_all.append(out)
                else:
                    errors.append(out)
        except Exception as exc:  # noqa: BLE001 - recorded as evidence
            errors.append(f"{type(exc).__name__}: {exc}")

    threads = [threading.Thread(target=issue_many, args=(10,))
               for _ in range(4)]
    revoker = threading.Thread(
        target=lambda: TokenStore(owner, tstate).revoke(
            seed["token_id"]))
    for t in threads:
        t.start()
    revoker.start()
    for t in threads:
        t.join()
    revoker.join()
    _rec("stores.tokens_concurrent_issue_all_ok",
         not errors and len(issued_all) == 40, errors[:3])
    with open(store.path, encoding="utf-8") as fh:
        json.load(fh)  # corrupt JSON raises -> suite fails loudly
    listed = store.list_tokens()
    _rec("stores.tokens_file_valid_complete",
         listed.get("ok") and len(listed["tokens"]) == 41, listed)
    _rec("stores.revoked_token_not_resurrected",
         not store.verify(seed["token"]).get("ok")
         and _kind(store.verify(seed["token"])) == "token_revoked",
         store.verify(seed["token"]))
    _rec("stores.issued_tokens_verify",
         all(store.verify(o["token"]).get("ok") for o in issued_all))

    gstate = tempfile.mkdtemp(prefix="t6-grants-")
    gstore = GrantStore(owner, gstate)
    gseed = gstore.issue(tools=["execute_chain"], dell_allowlist=[55],
                         expires_at=_future_iso(), reason="seed")
    g_errors, g_issued = [], []

    def grant_many(n):
        try:
            for _ in range(n):
                out = GrantStore(owner, gstate).issue(
                    tools=["execute_chain"], dell_allowlist=[55],
                    expires_at=_future_iso(), reason="race")
                if out.get("ok"):
                    g_issued.append(out["grant_id"])
                else:
                    g_errors.append(out)
        except Exception as exc:  # noqa: BLE001
            g_errors.append(f"{type(exc).__name__}: {exc}")

    threads = [threading.Thread(target=grant_many, args=(8,))
               for _ in range(4)]
    grevoker = threading.Thread(
        target=lambda: GrantStore(owner, gstate).revoke(
            gseed["grant_id"], "race revoke"))
    for t in threads:
        t.start()
    grevoker.start()
    for t in threads:
        t.join()
    grevoker.join()
    _rec("stores.grants_concurrent_issue_all_ok",
         not g_errors and len(g_issued) == 32, g_errors[:3])
    check = gstore.check(gseed["grant_id"], tool="execute_chain",
                         dell_numbers=[55])
    _rec("stores.revoked_grant_not_resurrected",
         not check.get("ok"), check)
    described = gstore.describe()
    _rec("stores.grants_file_valid_complete",
         described.get("ok") and len(described["grants"]) == 33,
         described)

    astate = tempfile.mkdtemp(prefix="t6-adapters-")
    # Same root from every thread: identical declaration+config is
    # idempotent; the race under test is store corruption, not
    # version pinning (different roots rightly refuse version_pinned).
    roots = [tempfile.mkdtemp(prefix="t6-aroot-")] * 4
    a_errors = []

    def register_many(root):
        try:
            for _ in range(5):
                out = AdapterRegistry(owner, astate).register_filesystem(
                    root)
                if not out.get("ok"):
                    a_errors.append(out)
        except Exception as exc:  # noqa: BLE001
            a_errors.append(f"{type(exc).__name__}: {exc}")

    threads = [threading.Thread(target=register_many, args=(r,))
               for r in roots]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    listed = AdapterRegistry(owner, astate).list_adapters()
    _rec("stores.adapters_concurrent_register_ok",
         not a_errors and listed.get("ok")
         and len(listed.get("adapters", [])) == 1,
         (a_errors[:3], listed))

    lstate = tempfile.mkdtemp(prefix="t6-latitude-")
    lstore = LatitudeEnvelopeStore(owner, lstate)
    lenv = lstore.issue(subject="psalm-a", verbs=["study"],
                        dell_allowlist=[55],
                        expires_at=_future_iso(), reason="race",
                        max_acts=100)
    l_errors = []

    def act_many(base):
        try:
            for i in range(10):
                out = LatitudeEnvelopeStore(owner, lstate).record_act(
                    lenv["grant_id"], subject="psalm-a", verb="study",
                    dell_numbers=[55], act_id=f"act-{base}-{i}")
                if not out.get("ok") or out.get("duplicate"):
                    l_errors.append(out)
        except Exception as exc:  # noqa: BLE001
            l_errors.append(f"{type(exc).__name__}: {exc}")

    threads = [threading.Thread(target=act_many, args=(b,))
               for b in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    final = lstore.check(lenv["grant_id"], subject="psalm-a",
                         verb="study", dell_numbers=[55])
    _rec("stores.latitude_concurrent_acts_exact",
         not l_errors and final.get("acts_used") == 40,
         (l_errors[:3], final))

    failed = [r for r in RESULTS if not r[1]]
    for name, ok, detail in RESULTS:
        print(f"{'PASS' if ok else 'FAIL'} {name}"
              + (f" :: {str(detail)[:400]}" if not ok else ""))
    print(f"{len(RESULTS) - len(failed)}/{len(RESULTS)}")
    return 1 if failed else 0


def smoke():
    return main() == 0


if __name__ == "__main__":
    sys.exit(main())
