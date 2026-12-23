#!/usr/bin/env python3
"""U5 — loopback-only HTTP API, 1:1 with MCP semantics.

Design authority: universal dock design section 3.3, 6 (U5), 8.

One semantics, three transports: every HTTP route dispatches into
the same DellMatrixDock.call_tool the MCP surface wraps, so results
and refusals cannot diverge by transport. Tiers come from the
owner-issued token's scope (read | propose | execute); the subject
is the token's issuance record, never a caller-supplied string. No
token = no surface, not even the manifest. Non-loopback bind is
refused before any socket opens — remote hosting is a later
circuit, not v1. Confirm/grant/learn routes do not exist at any
tier; asking for one returns the same human-sovereign refusal MCP
returns. Execute/checkpoint/rollback routes exist (U3d) but are
owner-only: an execute-scope token plus a host-bound grant, and
the grant handle is never caller input.

Routes (all JSON):
  GET  /manifest            -> dellmatrix_manifest
  GET  /registry            -> dellmatrix_registry
  GET  /nursery/pending     -> dellmatrix_nursery_list (pending)
  GET  /receipts            -> dellmatrix_receipts
  GET  /a2a/card            -> A2A agent card generated from manifest
  POST /parse               -> dellmatrix_parse_chain
  POST /propose             -> dellmatrix_propose
  POST /propose-chain       -> dellmatrix_propose_chain
  POST /a2a/tasks           -> U6 reception (PENDING testimony)
  POST /execute             -> dellmatrix_execute_chain (owner grant)
  POST /checkpoint          -> dellmatrix_checkpoint (owner grant)
  POST /rollback            -> dellmatrix_rollback (owner grant)
  POST /tools/<tool_name>   -> any tool by name, same dispatch
Body of a POST is the tool arguments object, closed-schema checked
by the same dispatch MCP uses. Request bodies are size-capped;
oversize refuses typed, never truncated. Content-Length must be
digits-only within the cap (negative/signed/duplicate lengths and
chunked transfer-encoding refuse typed — a negative length must
never become read(-1)-to-EOF past the cap); any refusal that leaves
body bytes unread closes the connection instead of desyncing
keep-alive, and the body is read before the per-session lock so a
slow body cannot hold the session.
"""
from __future__ import annotations

import argparse
import ipaddress
import json
import os
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, Optional, Tuple
from urllib.parse import urlparse

from .a2a import build_agent_card, receive_task
from .common import dock_refusal as _refusal
from .library import DellMatrixDock
from .tokens import TokenStore
from form.open import new_threading_lock

MAX_BODY_BYTES = 64 * 1024

_GET_ROUTES = {
    "/manifest": ("dellmatrix_manifest", {}),
    "/registry": ("dellmatrix_registry", {}),
    "/nursery/pending": ("dellmatrix_nursery_list",
                         {"status_filter": "pending"}),
    "/receipts": ("dellmatrix_receipts", {}),
}
_POST_ROUTES = {
    "/parse": "dellmatrix_parse_chain",
    "/propose": "dellmatrix_propose",
    "/propose-chain": "dellmatrix_propose_chain",
    "/execute": "dellmatrix_execute_chain",
    "/checkpoint": "dellmatrix_checkpoint",
    "/rollback": "dellmatrix_rollback",
}


def is_loopback_host(host: str) -> bool:
    if host in ("localhost",):
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


class DockHTTPServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, owner: str, state_dir: str,
                 host: str = "127.0.0.1", port: int = 0,
                 adapter_registry: Any = None,
                 grant_id: Optional[str] = None):
        if not is_loopback_host(host):
            raise ValueError(
                f"non-loopback bind refused: {host!r}. The HTTP "
                "dock is loopback-only in v1; remote hosting "
                "requires explicit owner config + TLS + token and "
                "is a later circuit.")
        self.owner = owner
        self.state_dir = os.path.abspath(state_dir)
        self.tokens = TokenStore(owner, self.state_dir)
        self.adapter_registry = adapter_registry
        # U3d: host-bound grant handle, never caller input. An
        # execute-ceiling token alone authorizes nothing.
        self._grant_id = grant_id
        self._sessions: Dict[str, DellMatrixDock] = {}
        self._session_locks: Dict[str, Any] = {}
        self._sessions_guard = new_threading_lock()
        super().__init__((host, port), _Handler)

    def _retire_invalid_sessions(self) -> None:
        """ARGUS-12/0028: expired/revoked sessions release locks,
        but never while that session has a request in flight.

        Caller holds _sessions_guard. The per-session lock is
        try-acquired (never blocking: request path order is
        session_lock -> guard, so blocking here would deadlock).
        A busy session stays registered and is retired by a later
        sweep once its active operation completes, retaining the
        owner execution lock until then."""
        for tid in list(self._sessions):
            if self.tokens.is_valid(tid):
                continue
            lock = self._session_locks.get(tid)
            if lock is not None and not lock.acquire(blocking=False):
                continue  # active request; defer retirement
            try:
                dock = self._sessions.pop(tid, None)
                self._session_locks.pop(tid, None)
                if dock is not None:
                    try:
                        dock.undock()
                    except Exception:
                        pass
            finally:
                if lock is not None:
                    lock.release()

    def session_lock(self, token_id: str) -> Any:
        with self._sessions_guard:
            return self._session_locks.setdefault(
                token_id, new_threading_lock())

    def dock_for(self, grant: Dict[str, Any]) -> DellMatrixDock:
        """One session per token; subject/scope from issuance."""
        with self._sessions_guard:
            self._retire_invalid_sessions()
        token_id = grant["token_id"]
        dock = self._sessions.get(token_id)
        if dock is None:
            if grant["scope"] == "execute" and self._grant_id \
                    and grant["subject"] == self.owner:
                dock = DellMatrixDock.open(
                    self.owner, guest=self.owner,
                    state_dir=self.state_dir,
                    adapter_registry=self.adapter_registry,
                    grant_id=self._grant_id)
            else:
                guest = grant["subject"] \
                    if grant["scope"] in ("propose", "execute") \
                    else None
                dock = DellMatrixDock.open(
                    self.owner, guest=guest,
                    state_dir=self.state_dir,
                    adapter_registry=self.adapter_registry)
            self._sessions[token_id] = dock
        return dock

    @property
    def url(self) -> str:
        host, port = self.server_address[:2]
        return f"http://{host}:{port}"


class _Handler(BaseHTTPRequestHandler):
    server: DockHTTPServer
    protocol_version = "HTTP/1.1"
    # Slow-loris bound: a stalled body/header cannot hold the
    # handler thread (or, now, the session lock) forever.
    timeout = 30

    def log_message(self, *args):  # tokens never enter logs
        pass

    # -- plumbing ----------------------------------------------------------
    def _send(self, status: int, payload: Dict[str, Any]) -> None:
        body = json.dumps(payload, default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        if self.close_connection:
            self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def _authenticate(self) -> Tuple[Optional[Dict[str, Any]],
                                     Optional[Dict[str, Any]]]:
        header = self.headers.get("Authorization", "")
        raw = header[7:].strip() if header.startswith("Bearer ") \
            else None
        grant = self.server.tokens.verify(raw)
        if not grant.get("ok"):
            return None, grant
        return grant, None

    def _read_body(self) -> Tuple[Optional[Any],
                                  Optional[Dict[str, Any]]]:
        """Strict body framing (DOCK-06). Every refusal here leaves
        the connection unusable for keep-alive (unread/ambiguous
        bytes), so it is closed rather than desynced."""
        if self.headers.get("Transfer-Encoding") is not None:
            self.close_connection = True
            return None, _refusal(
                "invalid_request",
                "chunked/transfer-encoded bodies are not accepted; "
                "send Content-Length within the cap")
        lengths = self.headers.get_all("Content-Length") or []
        if len(lengths) > 1:
            self.close_connection = True
            return None, _refusal(
                "invalid_request",
                "duplicate Content-Length refused; framing must "
                "be unambiguous")
        if not lengths:
            return {}, None
        length = lengths[0].strip()
        if not re.fullmatch(r"[0-9]+", length):
            self.close_connection = True
            return None, _refusal(
                "invalid_request",
                "Content-Length must be digits only, 0.."
                f"{MAX_BODY_BYTES}; signed/negative lengths refuse")
        size = int(length)
        if size > MAX_BODY_BYTES:
            self.close_connection = True
            return None, _refusal(
                "bound_exceeded",
                f"request body exceeds {MAX_BODY_BYTES} bytes; "
                "refused whole, never truncated")
        raw = self.rfile.read(size) if size else b""
        if len(raw) < size:
            self.close_connection = True
            return None, _refusal(
                "invalid_request",
                "request body ended before Content-Length bytes")
        if not raw:
            return {}, None
        try:
            return json.loads(raw.decode("utf-8")), None
        except Exception:
            return None, _refusal("invalid_json",
                                  "request body must be JSON")

    # -- routing -------------------------------------------------------------
    def do_GET(self) -> None:
        self._dispatch("GET")

    def do_POST(self) -> None:
        self._dispatch("POST")

    def _dispatch(self, method: str) -> None:
        path = urlparse(self.path).path.rstrip("/") or "/"
        grant, refusal = self._authenticate()
        if refusal is not None:
            # Unread body bytes would parse as the next request on
            # a keep-alive connection; close instead of desyncing.
            if self.headers.get("Transfer-Encoding") is not None \
                    or (self.headers.get("Content-Length")
                        or "0").strip() not in ("", "0"):
                self.close_connection = True
            self._send(401, refusal)
            return
        body = None
        if method == "POST":
            # Read (and bound) the body BEFORE the session lock: a
            # slow body must not block the token's whole session.
            body, refusal = self._read_body()
            if refusal is not None:
                self._send(400, refusal)
                return
        elif (self.headers.get("Content-Length")
              or "0").strip() not in ("", "0") \
                or self.headers.get("Transfer-Encoding") is not None:
            # GET routes never consume a body; close after reply.
            self.close_connection = True
        # ARGUS-11: serialize all ops sharing one session dock.
        with self.server.session_lock(grant["token_id"]):
            self._dispatch_locked(method, path, grant, body)
        return

    def _dispatch_locked(self, method: str, path: str,
                         grant: Dict[str, Any],
                         body: Any = None) -> None:
        dock = self.server.dock_for(grant)
        if method == "GET" and path == "/a2a/card":
            manifest = dock.manifest()
            if not manifest.get("ok"):
                # DOCK-02: an undocked session's manifest is a
                # typed refusal; never dress it up as a 200 card
                # generated from an empty manifest.
                self._send(403, manifest)
                return
            card = build_agent_card(
                manifest, url=self.server.url + "/a2a")
            self._send(200, {"ok": True, "card": card})
            return
        if method == "GET" and path in _GET_ROUTES:
            tool, args = _GET_ROUTES[path]
            self._send(200, dock.call_tool(tool, dict(args)))
            return
        if method == "POST":
            if path == "/a2a/tasks":
                self._send(200, receive_task(dock, body))
                return
            if path in _POST_ROUTES:
                self._send(200, dock.call_tool(_POST_ROUTES[path],
                                               body))
                return
            if path.startswith("/tools/"):
                tool = path[len("/tools/"):]
                if tool and "/" not in tool:
                    self._send(200, dock.call_tool(tool, body))
                    return
        # Unknown route: same refusal shape as an unknown MCP tool.
        self._send(404, _refusal(
            "unknown_tool",
            f"no such route: {method} {path}. Confirm/grant/learn "
            "are not offered at any tier; execute is owner-only "
            "under a host-bound grant via POST /execute."))


def main(argv: Optional[list] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Mandellamatrix HTTP dock (U5 loopback, token auth; "
                    "U6 A2A card + reception)")
    parser.add_argument("--owner", required=True,
                        help="host-established owner binding")
    parser.add_argument("--state-dir", default=None)
    parser.add_argument("--host", default="127.0.0.1",
                        help="loopback only; non-loopback refused")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--issue-token", action="store_true",
                        help="issue a token and exit (trusted host "
                             "act; raw token printed once)")
    parser.add_argument("--subject", default=None)
    parser.add_argument("--scope", default="read",
                        choices=["read", "propose", "execute"],
                        help="execute = owner-only ceiling; "
                             "authorizes nothing without --grant-id")
    parser.add_argument("--fs-root", default=None,
                        help="host-scoped root for the U4 filesystem "
                             "read-only adapter; registering it is "
                             "a trusted-host act done here, never "
                             "by the caller (mirrors the MCP CLI)")
    parser.add_argument("--fs-max-bytes", type=int, default=None,
                        help="filesystem adapter per-file byte bound")
    parser.add_argument("--grant-id", default=None,
                        help="host-bound U3 grant handle "
                             "(or DELLMATRIX_GRANT_ID env); "
                             "never caller input")
    parser.add_argument("--ttl-seconds", type=int, default=3600)
    parser.add_argument("--revoke-token", default=None,
                        metavar="TOKEN_ID")
    args = parser.parse_args(argv)
    from form.state_paths import state_dir as _resolved_state_dir
    state_dir = args.state_dir or _resolved_state_dir()
    state_dir = os.path.abspath(state_dir)
    if args.issue_token or args.revoke_token:
        store = TokenStore(args.owner, state_dir)
        if args.revoke_token:
            outcome = store.revoke(args.revoke_token)
        else:
            if not args.subject:
                parser.error("--issue-token needs --subject")
            outcome = store.issue(args.subject, args.scope,
                                  args.ttl_seconds)
        print(json.dumps(outcome, indent=2, default=str))
        return 0 if outcome.get("ok") else 1
    adapter_registry = None
    if args.fs_root:
        from .adapters import DEFAULT_MAX_BYTES, AdapterRegistry
        adapter_registry = AdapterRegistry(args.owner, state_dir)
        outcome = adapter_registry.register_filesystem(
            args.fs_root,
            max_bytes=args.fs_max_bytes or DEFAULT_MAX_BYTES)
        if not outcome.get("ok"):
            parser.error("filesystem adapter registration refused: "
                         + json.dumps(outcome, default=str))
    try:
        server = DockHTTPServer(
            args.owner, state_dir, host=args.host, port=args.port,
            adapter_registry=adapter_registry,
            grant_id=args.grant_id
            or os.environ.get("DELLMATRIX_GRANT_ID"))
    except ValueError as exc:
        parser.error(str(exc))
    print(f"Mandellamatrix HTTP dock on {server.url} "
          f"(owner {args.owner}, loopback, token required)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
