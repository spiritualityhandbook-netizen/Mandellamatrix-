#!/usr/bin/env python3
"""Mandellamatrix Studio — local GUI server (Python standard library only).

Serves the Studio frontend and a small JSON API over the REAL
Mandellamatrix program, reached only through its public paths:

  * form.open.open_program(handle)          — canonical constructor
  * form.mandell.executor.execute_seed     — the front door
  * form.mandell.registry.DELLS            — the canonical registry
  * form.mandell.core_ii.CORE_II           — Core II metadata
  * form.dell_matrix.view_rooms            — the growth lens
  * form.dock.visual_toolbox               — representation
    catalog/payloads (E1, former-repo PR 617), read-only GET only

The GUI adds no execution authority of its own. Since the
execute-door closure (2026-12-22) Studio execution is
proposal-only: /api/execute runs ONLY a chain that first landed
PENDING in the owner's Nursery through /api/english (plain
English in, AI chain of thought as inspectable trace), bound to
that landed pid, allowlisted and non-sovereign, consumed
stamp-before-run (durable executed_once written before the chain
runs, fail-closed) under cross-process owner+Nursery locks, so a
pid can never be replayed after partial mutation. There is no
arbitrary-seed door and no seed-writing surface;
sovereign steps (Commit, Lock, the learning gate) remain the
user's explicit actions outside Studio execution. Capability
loss, named: Studio cannot run non-allowlist Dells at all, and
sovereign-in-Studio would need a new ruling (see
director-reports/EXECUTE_DOOR_CLOSURE_2026-12-22.md).

Launch:
    python3 -m gui.server [--principal HANDLE] [--port 8765] [--host 127.0.0.1]

Identity is the principals registry (form.principals), never a
typed string: --principal and /api/owner select a REGISTERED
principal by handle (unknown handles refuse); with no flag the
registry's owner principal is active, and with no owner principal
none is active until one is selected in the Studio — Studio never
invents an "Operator". The program/Nursery/lock key passed to the
form layer is the principal's unique handle (display names are
not unique and are never a key). Pre-registry programs stored
under a typed name are not silently adopted by a principal.

Local security posture (Studio security circuit, 2026-11-03): the
server is a loopback service and defends that boundary explicitly —
a Host allowlist defeats DNS rebinding, a per-launch session token
(served only inside the index page) plus Origin and Content-Type
discipline defeat cross-origin request forgery from web content in
the user's browser, and request bodies are size-capped before they
are read. Binding a non-loopback host refuses to start. There is no
remote-exposure override: Studio is a local application.
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import sys
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
_STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")

from form.dell_matrix.nursery import owner_nursery_path  # noqa: E402
from form.dell_matrix.view_rooms import filter_nodes_for_room  # noqa: E402
from form.mandell.core_ii import CORE_II  # noqa: E402
from form.owner_state_lock import (OwnerLockBusy,  # noqa: E402
                                   OwnerLockUnavailable,
                                   file_transaction_lock,
                                   owner_state_lock)
from form.mandell.executor import execute_seed  # noqa: E402
from form.mandell.registry import DELLS  # noqa: E402
from form.mandell.seed import parse_seed  # noqa: E402
from form.open import open_program  # noqa: E402
from form.principals import Registry, RegistryError  # noqa: E402
from gui.english import english_to_seed  # noqa: E402
from gui.ai_dock import ai_translate, check_proposal, dock_status, save_key  # noqa: E402
from form.dock.visual_toolbox import (  # noqa: E402
    representation_catalog, representation_payload)
from gui.nursery_landing import (land_english_proposal,  # noqa: E402
                                 mark_proposal_executed,
                                 refresh_cached_program,
                                 verify_landed_proposal)

_LOCK = threading.RLock()
_PROGRAMS: dict = {}
# Process-local half of the pid replay pin (durable half:
# executed_once in the landed record's detail, gui/nursery_landing).
# Keyed (principal handle, pid); only ever touched under _LOCK.
_EXECUTED_PIDS: set = set()
# Active principal HANDLE (form.principals), or None when no
# principal is selected yet. Never a typed display string.
_ACTIVE_PRINCIPAL = None
# Registry path override (tests); None = registry default state dir.
_REGISTRY_PATH = None
# Bounded wait for the cross-process Studio locks (gate fixes,
# 2026-12-22). Module-level so tests can shrink it instead of
# waiting out the production bound; contention past the bound is
# a typed refusal (409 busy / 503 unavailable), never a hang and
# never unlocked.
_EXECUTE_LOCK_TIMEOUT_S = 10.0


@contextmanager
def _studio_locks(handle):
    """Cross-process Studio transaction locks, defined order.

    Caller already holds _LOCK (in-process). Then
    owner_state_lock(owner) — the lock canonical Program save
    already takes, so execute_seed's internal saves join by
    same-thread re-entrancy — then
    file_transaction_lock(handle nursery) — the exact lock
    GuestDock.propose holds, so landing and executing serialize
    against each other. No Studio path acquires in reverse.
    Scope: Studio-vs-Studio and Studio-vs-propose on one
    machine/filesystem (the primitives' own scope); a writer
    taking neither lock (e.g. a REPL status change) can still
    interleave — named residual, not claimed closed."""
    with owner_state_lock(handle, timeout=_EXECUTE_LOCK_TIMEOUT_S):
        with file_transaction_lock(
                owner_nursery_path(handle),
                timeout=_EXECUTE_LOCK_TIMEOUT_S):
            yield

# --- local security controls (see module docstring) ----------------
# Per-launch session token: minted once per server process, served
# only inside the index page, required on every POST /api/*. It
# defeats web-borne forgery (a cross-origin page can neither read
# the token nor set the header without a preflight this server
# never grants). A local process able to fetch the page can obtain
# it — excluding untrusted local processes needs OS-level auth and
# is out of this circuit's claim.
_SESSION_TOKEN = secrets.token_urlsafe(32)
_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
# Largest legitimate request body measured at circuit time: 113
# bytes (longest shipped example seed, wrapped as JSON). The cap
# leaves ~580x headroom while bounding a single request's memory.
_MAX_BODY_BYTES = 65536
_REQUEST_TIMEOUT_S = 30


def _split_host(value):
    """Split a Host/Origin authority into (hostname, port|None)."""
    value = (value or "").strip()
    if value.startswith("["):
        end = value.find("]")
        if end < 0:
            return value.lower(), None
        rest = value[end + 1:]
        port = int(rest[1:]) if rest.startswith(":") \
            and rest[1:].isdigit() else None
        return value[1:end].lower(), port
    if value.count(":") == 1:
        name, _, port = value.partition(":")
        return name.lower(), (int(port) if port.isdigit() else None)
    return value.lower(), None

_STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
}


def _safe(value, depth=0):
    """Convert a program value into JSON-safe data with hard caps,
    so a state snapshot can never explode or hang the API."""
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, str):
        return value if len(value) <= 2000 else value[:2000] + "…"
    if depth >= 4:
        return repr(value)[:200]
    if isinstance(value, dict):
        return {str(k): _safe(v, depth + 1)
                for k, v in list(value.items())[:100]}
    if isinstance(value, (list, tuple)):
        return [_safe(v, depth + 1) for v in list(value)[:100]]
    return repr(value)[:200]


def _get_program(handle: str):
    """Program for a registered principal, keyed by handle."""
    with _LOCK:
        prog = _PROGRAMS.get(handle)
        if prog is None:
            prog = open_program(handle)
            _PROGRAMS[handle] = prog
        return prog


def _registry():
    return Registry(_REGISTRY_PATH)


def _principal_view(principal):
    if not principal:
        return None
    return {"handle": principal["handle"],
            "display_name": principal.get("display_name", ""),
            "is_owner": bool(principal.get("is_owner"))}


def _resolve_principal(handle):
    if not isinstance(handle, str) or not handle.strip():
        return None
    return _registry().get(handle.strip())


def _active_principal():
    return _resolve_principal(_ACTIVE_PRINCIPAL) \
        if _ACTIVE_PRINCIPAL else None


_NO_PRINCIPAL = ("no principal selected — sign up first "
                 "(launch.py signup), then select a registered "
                 "principal in Studio; Studio never invents an identity")
_TYPED_OWNER = ("typed 'owner' identity is retired — select a "
                "registered principal by handle ('principal' field; "
                "see GET /api/seats)")


def _principal_from(query, body=None):
    """Resolve request identity to a REGISTERED principal.

    Returns (principal, status, error). An explicit principal/
    handle must exist in the registry; a legacy typed 'owner'
    refuses; with neither, the active principal applies, and if
    none is active the request refuses 409 rather than falling
    back to an invented name."""
    body = body or {}
    if "owner" in body or "owner" in (query or {}):
        return None, 400, _TYPED_OWNER
    explicit = body.get("principal", body.get("handle"))
    if explicit is None and query:
        values = query.get("principal") or query.get("handle")
        explicit = values[0] if values else None
    if explicit is not None:
        if not isinstance(explicit, str) or not explicit.strip():
            return None, 400, "principal handle must be a non-empty string"
        principal = _resolve_principal(explicit)
        if principal is None:
            return None, 404, ("unknown principal %r — sign up first "
                               "(launch.py signup); handles are not "
                               "created by typing them here"
                               % explicit.strip())
        return principal, 200, None
    principal = _active_principal()
    if principal is None:
        return None, 409, _NO_PRINCIPAL
    return principal, 200, None


def _select_principal(handle):
    """Make a registered principal active. (principal, status, error)"""
    global _ACTIVE_PRINCIPAL
    if not isinstance(handle, str) or not handle.strip():
        return None, 400, ("handle is required — select a registered "
                           "principal (see GET /api/seats)")
    principal = _resolve_principal(handle)
    if principal is None:
        return None, 404, ("unknown principal %r — sign up first "
                           "(launch.py signup)" % handle.strip())
    _ACTIVE_PRINCIPAL = principal["handle"]
    return principal, 200, None


def _plants(program):
    # ForceField is a dataclass of forces; the plants live on its
    # GrowthForce: program.forces.growth.plants. (A flat
    # forces.plants does not exist — reading it silently yielded
    # an empty field in the first P1 smoke.)
    forces = getattr(program, "forces", None)
    if forces is None:
        return []
    growth = getattr(forces, "growth", None)
    plants = getattr(growth, "plants", None)
    if plants is None:
        plants = getattr(forces, "plants", [])
    return [p for p in (plants or []) if isinstance(p, dict)]


def _state_snapshot(program, principal=None):
    core_ii = getattr(program, "core_ii", None)
    store = {}
    selected = None
    last_result = None
    if core_ii is not None:
        raw_store = getattr(core_ii, "store", {}) or {}
        store = {str(k): _safe(v) for k, v in list(raw_store.items())[:200]}
        selected = _safe(getattr(core_ii, "selected", None))
        last_result = _safe(getattr(core_ii, "last_result", None))
    plants = _plants(program)
    return {
        "principal": _principal_view(principal) if principal else None,
        "store": store,
        "store_count": len(store),
        "selected": selected,
        "last_result": last_result,
        "plants": [{"idea": p.get("idea"),
                    "idea_full": p.get("idea_full"),
                    "stage": p.get("stage")} for p in plants[:200]],
        "plant_count": len(plants),
        "history_count": len(getattr(program, "history", []) or []),
        "history_tail": [_safe(h)
                         for h in list(getattr(program, "history", [])
                                       or [])[-10:]],
    }


def _parse_payload(seed_text):
    """Parse a seed with the canonical parser (form.mandell.seed)
    so the Studio canvas renders the REAL chain — atoms, flow
    operators, arguments, segment labels — never a frontend guess.
    A parse refusal is data (ok=False + the parser's own reason),
    not a server error."""
    seed = parse_seed(seed_text or "")
    atoms = []
    for atom in seed.atoms:
        entry = DELLS.get(atom.dell) or {}
        atoms.append({
            "num": atom.dell,
            "name": entry.get("name", ""),
            "term": atom.term,
            "resolved": atom.resolved_term,
            "confidence": atom.confidence,
            "reason": atom.resolve_reason,
            "origin": atom.origin,
            "args": dict(atom.args or {}),
            "label": atom.label,
        })
    return {
        "ok": bool(seed.ok),
        "error": seed.error or "",
        "label": seed.label,
        "atoms": atoms,
        "flows": list(seed.flows),
    }


def _dells_payload():
    out = []
    for n in range(101):
        entry = DELLS.get(n) or {}
        row = {
            "num": n,
            "name": entry.get("name", ""),
            "manor": entry.get("manor", ""),
            "core": "I" if n <= 50 else "II",
        }
        c2 = CORE_II.get(n)
        if c2:
            row["family"] = c2.get("family")
            row["effect"] = c2.get("effect")
            row["root"] = c2.get("root")
        out.append(row)
    return out


def _growth_available(program):
    """True when the growth force's plant list is actually readable.

    Mirrors _plants()' own resolution chain. The distinction matters:
    the view_rooms lens stamps stage_source="unavailable" when no
    plant list is supplied and "unplanted" when an empty/present list
    proves no plant matches — passing [] for a force that cannot be
    read at all would fabricate the stronger claim.
    """
    forces = getattr(program, "forces", None)
    if forces is None:
        return False
    growth = getattr(forces, "growth", None)
    if growth is not None and getattr(growth, "plants", None) is not None:
        return True
    return getattr(forces, "plants", None) is not None


def _growth_payload(program):
    # SM-54 (DIR-SUS-WAKE-2026-11-04 P1): nodes are the canonical
    # plane units from Program.nodes_payload() through the view_rooms
    # growth lens — the same projection every other lens consumer
    # uses. The previous implementation fabricated one node per plant,
    # which hid every unplanted plane idea and invented nodes for
    # plants that have no plane unit. Plants now do exactly one job:
    # the lens attributes a stage to a node only where plant-to-node
    # identity is proven (unit_id, or the DIR-T2-R2 label rules).
    plants = _plants(program)
    nodes = program.nodes_payload() if hasattr(program, "nodes_payload") else []
    viewed = filter_nodes_for_room(
        "growth", nodes,
        plants=plants if _growth_available(program) else None)
    return {"nodes": _safe(viewed), "plant_count": len(plants)}


_REPRESENTATION_PARAMS = frozenset({"id", "rings", "size", "principal"})
_MAX_REPRESENTATION_BYTES = 262144


def _representations_payload():
    """E1 catalog for Studio: plain-English labels over the real
    modules form.dock.visual_toolbox resolves. Read-only."""
    return {"ok": True,
            "representations": representation_catalog()}


def _representation_payload(query, handle):
    """One bounded representation payload, or an honest refusal.

    Strict parameter discipline: only id/rings/size/principal, each at
    most once, integers spelled as integers. Unknown ids refuse
    404; malformed/oversize options refuse 400 (the catalog's own
    bounds refuse, never clamp). No execution, no mutation, no
    sovereign surface: this is a data lens only."""
    extra = set(query) - _REPRESENTATION_PARAMS
    if extra:
        return 400, {"ok": False,
                     "error": "unknown parameter(s): %s"
                              % ", ".join(sorted(extra))}
    for key, values in query.items():
        if len(values) != 1:
            return 400, {"ok": False,
                         "error": "parameter %s given twice" % key}
    rep_id = (query.get("id") or [""])[0].strip()
    if not rep_id:
        return 400, {"ok": False, "error": "id is required"}
    opts = {}
    for key in ("rings", "size"):
        if key in query:
            raw = query[key][0].strip()
            if not raw.lstrip("-").isdigit():
                return 400, {"ok": False,
                             "error": "%s must be an integer" % key}
            opts[key] = int(raw)
    if rep_id == "psalm_matrix":
        if not handle:
            return 409, {"ok": False, "error": _NO_PRINCIPAL}
        opts["owner"] = handle  # form.dock key = principal handle
    result = representation_payload(rep_id, **opts)
    if not result.get("ok"):
        status = 404 if result.get("reason") == \
            "unknown_representation" else 400
        return status, {"ok": False,
                        "error": result.get("reason", "refused"),
                        "id": rep_id}
    if len(json.dumps(result).encode("utf-8")) > \
            _MAX_REPRESENTATION_BYTES:
        return 400, {"ok": False,
                     "error": "representation payload too large",
                     "id": rep_id}
    return 200, result


class _Handler(BaseHTTPRequestHandler):
    server_version = "DellMatrixStudio/1.0"

    def log_message(self, fmt, *args):  # keep the console quiet
        pass

    def setup(self):
        self.request.settimeout(_REQUEST_TIMEOUT_S)
        super().setup()

    # -- security guards -------------------------------------------
    def _bound_port(self):
        try:
            return int(self.server.server_address[1])
        except Exception:
            return None

    def _host_ok(self):
        host = self.headers.get("Host")
        if host is None:
            return False
        name, port = _split_host(host)
        if name not in _LOOPBACK_HOSTS:
            return False
        return port is None or port == self._bound_port()

    def _origin_ok(self):
        origin = self.headers.get("Origin")
        if origin is None:
            return True  # non-browser tooling; the token is the gate
        parsed = urlparse(origin)
        if parsed.scheme != "http" or not parsed.hostname:
            return False  # covers Origin: null and foreign schemes
        if parsed.hostname.lower() not in _LOOPBACK_HOSTS:
            return False
        try:
            port = parsed.port
        except ValueError:
            return False
        # Director Mode C correction (2026-11-03): an omitted
        # port resolves to the HTTP default port 80 — it is not
        # a wildcard. Compare the EFFECTIVE port with the bound
        # server port, so a no-port Origin is accepted only when
        # this server is itself bound to port 80.
        effective_port = port if port is not None else 80
        return effective_port == self._bound_port()

    def _token_ok(self):
        given = self.headers.get("X-Studio-Token") or ""
        return secrets.compare_digest(given, _SESSION_TOKEN)

    def _refuse(self, status, error):
        self._send_json({"ok": False, "error": error}, status=status)

    def _send_json(self, payload, status=200):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_static(self, path):
        name, ctype = _STATIC_FILES[path]
        full = os.path.join(_STATIC_DIR, name)
        try:
            with open(full, "rb") as fh:
                body = fh.read()
        except OSError:
            self._send_json({"ok": False, "error": "static file missing: %s" % name},
                            status=404)
            return
        is_index = name == "index.html"
        if is_index:
            # The session token rides ONLY in the index page, which
            # is served no-store so the token is not cached to disk.
            body = body.replace(b"__STUDIO_TOKEN__",
                                _SESSION_TOKEN.encode("ascii"))
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        if is_index:
            self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _refuse_principal(self, status, error):
        self._send_json({"ok": False, "error": error,
                         "refusal_kind": "principal_refused"},
                        status=status)

    def do_GET(self):
        try:
            if not self._host_ok():
                self._refuse(403, "host not allowed")
                return
            parsed = urlparse(self.path)
            path = parsed.path
            query = parse_qs(parsed.query)
            if path in _STATIC_FILES:
                self._send_static(path)
                return
            if path == "/api/dells":
                self._send_json({"ok": True, "dells": _dells_payload()})
                return
            if path == "/api/seats":
                # AI Seats panel data: registered principals + seats.
                # Read-only here; seat changes go through POST below
                # (session-token checked like every POST /api/*).
                self._send_json(
                    {"ok": True,
                     "principals": _registry().principals(),
                     "active_handle": _ACTIVE_PRINCIPAL})
                return
            if path == "/api/owner":
                self._send_json(
                    {"ok": True,
                     "principal": _principal_view(_active_principal()),
                     "principals": [_principal_view(p) for p in
                                    _registry().principals()]})
                return
            if path == "/api/state":
                principal, status, error = _principal_from(query)
                if principal is None:
                    self._refuse_principal(status, error)
                    return
                with _LOCK:
                    program = _get_program(principal["handle"])
                    self._send_json(
                        {"ok": True,
                         "state": _state_snapshot(program, principal)})
                return
            if path == "/api/representations":
                if query:
                    self._send_json(
                        {"ok": False,
                         "error": "catalog takes no parameters"},
                        status=400)
                    return
                self._send_json(_representations_payload())
                return
            if path == "/api/representation":
                principal, status, error = _principal_from(query)
                if principal is None and status != 409:
                    self._refuse_principal(status, error)
                    return
                # 409 (none active) still serves representations
                # that need no program; psalm_matrix refuses in
                # _representation_payload.
                status, payload = _representation_payload(
                    query, principal["handle"] if principal else None)
                self._send_json(payload, status=status)
                return
            if path == "/api/growth":
                principal, status, error = _principal_from(query)
                if principal is None:
                    self._refuse_principal(status, error)
                    return
                with _LOCK:
                    program = _get_program(principal["handle"])
                    self._send_json({"ok": True,
                                     "growth": _growth_payload(program)})
                return
            self._send_json({"ok": False, "error": "unknown path: %s" % path},
                            status=404)
        except Exception as exc:  # the API reports, never crashes
            self._send_json({"ok": False, "error": "%s: %s"
                             % (type(exc).__name__, exc)}, status=500)

    def do_POST(self):
        try:
            if not self._host_ok():
                self._refuse(403, "host not allowed")
                return
            parsed = urlparse(self.path)
            path = parsed.path
            # Header discipline BEFORE the body is read: a refused
            # request never costs a body read or a state touch.
            raw_length = self.headers.get("Content-Length")
            if raw_length is None:
                length = 0
            else:
                try:
                    length = int(raw_length)
                except (TypeError, ValueError):
                    self._refuse(400, "malformed Content-Length")
                    return
                if length < 0:
                    self._refuse(400, "malformed Content-Length")
                    return
                if length > _MAX_BODY_BYTES:
                    self._refuse(413, "request body too large")
                    return
            if path.startswith("/api/"):
                ctype = (self.headers.get("Content-Type") or "")
                ctype = ctype.split(";")[0].strip().lower()
                if ctype != "application/json":
                    self._refuse(415, "Content-Type must be "
                                      "application/json")
                    return
                if not self._token_ok():
                    self._refuse(401, "missing or invalid session token")
                    return
                if not self._origin_ok():
                    self._refuse(403, "origin not allowed")
                    return
            raw = self.rfile.read(length) if length > 0 else b"{}"
            try:
                body = json.loads(raw.decode("utf-8")) if raw else {}
            except (ValueError, UnicodeDecodeError):
                self._send_json({"ok": False, "error": "request body is not JSON"},
                                status=400)
                return
            if path == "/api/parse":
                seed_text = body.get("seed")
                if not isinstance(seed_text, str):
                    self._send_json({"ok": False,
                                     "error": "seed must be a string"},
                                    status=400)
                    return
                self._send_json({"ok": True,
                                 "parse": _parse_payload(seed_text)})
                return
            if path == "/api/english":
                english = body.get("english")
                if not isinstance(english, str):
                    self._send_json({"ok": False,
                                     "error": "english must be a string"},
                                    status=400)
                    return
                # Translation executes zero Dells. A successful
                # proposal then lands PENDING in the owner's
                # Nursery, origin-stamped, through the canonical
                # propose door (gui/nursery_landing.py) BEFORE it
                # is shown as runnable; if landing refuses, the
                # chain is not presented as runnable at all.
                # Running it stays the user's explicit RUN
                # PROPOSAL press, bound to the landed pid.
                principal, status, error = _principal_from({}, body)
                if principal is None:
                    self._refuse_principal(status, error)
                    return
                handle = principal["handle"]
                result = english_to_seed(english)
                source = "deterministic"
                if not result.get("ok") and "refused" not in result.get("error", ""):
                    docked = ai_translate(english)
                    if docked.get("ok"):
                        result = docked
                        source = "gemini-keeper"
                    elif docked.get("error") == "no_ai_docked":
                        result["error"] += (" No AI is docked yet — "
                                            "dock the Keeper seat below.")
                if result.get("ok"):
                    # Landing + refresh under the same defined
                    # lock order as execute (_LOCK ->
                    # owner_state_lock -> Nursery file lock;
                    # propose's own file lock joins re-entrantly),
                    # so landing serializes against executing.
                    # Translation/AI above stays outside the locks.
                    try:
                        with _LOCK, _studio_locks(handle):
                            landed = land_english_proposal(
                                handle, english, result, source)
                            if landed.get("ok"):
                                refresh_error = \
                                    refresh_cached_program(
                                        _PROGRAMS.get(handle), handle)
                                if refresh_error:
                                    # The proposal DID land; evict
                                    # the stale cached Program so
                                    # the next open reloads Nursery
                                    # disk truth instead of saving
                                    # over it.
                                    _PROGRAMS.pop(handle, None)
                                    result["nursery_refresh"] = (
                                        "cached program evicted: "
                                        + refresh_error)
                    except OwnerLockBusy as exc:
                        self._send_json(
                            {"ok": False,
                             "refusal_kind": "landing_lock_busy",
                             "error": "Proposal not landed: %s; "
                                      "nothing landed, try again"
                                      % exc},
                            status=409)
                        return
                    except OwnerLockUnavailable as exc:
                        self._send_json(
                            {"ok": False,
                             "refusal_kind":
                                 "landing_lock_unavailable",
                             "error": "Proposal not landed: %s; "
                                      "refusing unlocked" % exc},
                            status=503)
                        return
                    if not landed.get("ok"):
                        self._send_json(
                            {"ok": False,
                             "error": "Proposal refused before "
                                      "landing: " + landed["error"]},
                            status=403)
                        return
                    result["nursery"] = landed["nursery"]
                    result["source"] = source
                self._send_json(result)
                return
            if path == "/api/ai-key":
                self._send_json(save_key(body.get("key") or ""))
                return
            if path == "/api/execute":
                # Proposal-only execute door (2026-12-22). REFUSE,
                # never land-then-run: a request that is not an
                # ai_proposal run of an already-landed pid refuses
                # 403 BEFORE any seed validation, so arbitrary
                # seeds (sovereign, reserved, non-allowlist, or
                # plain allowlisted) have no Studio execution path.
                # Marker-is-not-auth: origin="ai_proposal" only
                # names the claimed door; authorization is the
                # pid-bound landed Nursery record — the executed
                # seed is read back from that record, and a client
                # seed that differs refuses whole.
                principal, status, error = _principal_from({}, body)
                if principal is None:
                    self._refuse_principal(status, error)
                    return
                handle = principal["handle"]
                if body.get("origin") != "ai_proposal":
                    self._send_json(
                        {"ok": False,
                         "refusal_kind": "proposal_only_execute",
                         "error": "Studio execution is proposal-only: "
                                  "say it in English, review the "
                                  "landed PENDING proposal, then "
                                  "RUN PROPOSAL. Arbitrary seeds "
                                  "do not run here; nothing ran."},
                        status=403)
                    return
                # Verify -> stamp -> execute inside _LOCK plus
                # the cross-process owner+Nursery locks (defined
                # order, _studio_locks), so no landing, owner
                # switch, second execute, or second Studio process
                # can interleave between the pid check and the
                # run, and the cached Program cannot save stale
                # Nursery state over the landed record. Verify
                # loads the Nursery AFTER acquiring the locks.
                # Lock contention is a typed refusal: nothing ran,
                # pid unconsumed. Scope named in _studio_locks.
                try:
                    with _LOCK, _studio_locks(handle):
                        verified = verify_landed_proposal(
                            handle, body.get("pid"))
                        if not verified.get("ok"):
                            self._send_json(
                                {"ok": False,
                                 "refusal_kind": verified.get(
                                     "refusal_kind",
                                     "landed_proposal_refused"),
                                 "error": verified["error"]},
                                status=403)
                            return
                        pid = verified["pid"]
                        seed = body.get("seed")
                        if isinstance(seed, str) and seed.strip() \
                                and seed.strip() != verified["seed"]:
                            self._send_json(
                                {"ok": False,
                                 "refusal_kind": "seed_mismatch",
                                 "error": "seed does not match the "
                                          "landed Nursery proposal; "
                                          "nothing ran"},
                                status=403)
                            return
                        if (handle, pid) in _EXECUTED_PIDS:
                            self._send_json(
                                {"ok": False,
                                 "refusal_kind": "pid_already_executed",
                                 "error": "Nursery proposal %r was "
                                          "already executed once; "
                                          "replay refused, nothing ran"
                                          % pid},
                                status=403)
                            return
                        refusal = check_proposal(
                            parse_seed(verified["seed"]))
                        if refusal:
                            self._send_json(
                                {"ok": False,
                                 "refusal_kind": "landed_chain_refused",
                                 "error": refusal},
                                status=403)
                            return
                        program = _get_program(handle)
                        refresh_error = refresh_cached_program(
                            program, handle)
                        if refresh_error:
                            _PROGRAMS.pop(handle, None)
                            self._send_json(
                                {"ok": False,
                                 "refusal_kind": "nursery_refresh_refused",
                                 "error": refresh_error
                                          + "; nothing ran"},
                                status=403)
                            return
                        # Stamp-before-run (fail-closed): the durable
                        # executed_once marker is written BEFORE any
                        # Dell runs, so raise/crash/SIGKILL after
                        # partial mutation can never leave the pid
                        # replayable. If the stamp cannot be written,
                        # nothing runs and the pid is not consumed —
                        # there is no process-only run any more.
                        marker_error = mark_proposal_executed(handle, pid)
                        if marker_error:
                            self._send_json(
                                {"ok": False,
                                 "refusal_kind": "marker_refused",
                                 "error": marker_error
                                          + "; nothing ran, pid not "
                                            "consumed"},
                                status=403)
                            return
                        _EXECUTED_PIDS.add((handle, pid))
                        # Refresh again so the cached Program's
                        # Nursery carries executed_once and a save
                        # during execution cannot overwrite the
                        # marker with stale state.
                        refresh_error = refresh_cached_program(
                            program, handle)
                        if refresh_error:
                            _PROGRAMS.pop(handle, None)
                            self._send_json(
                                {"ok": False,
                                 "refusal_kind": "consumed_not_run",
                                 "error": refresh_error
                                          + "; pid %r is consumed "
                                            "(durable stamp written) "
                                            "and nothing ran; reword "
                                            "the English for a new "
                                            "proposal" % pid},
                                status=403)
                            return
                        nursery_receipt = {
                            "pid": pid,
                            "origin": verified["origin"],
                            "status": "pending",
                            "executed_once": True,
                            "marker": "durable",
                        }
                        try:
                            result = execute_seed(program,
                                                  verified["seed"])
                        except Exception as exc:
                            # Performed-but-raised: pid stays consumed
                            # in both halves, partial mutation is
                            # named, never retried by replay, and the
                            # receipt is not lost to a generic 500.
                            result = {
                                "ok": False,
                                "error": "executor raised %s: %s"
                                         % (type(exc).__name__, exc),
                                "exception": type(exc).__name__,
                            }
                        # Top-level ok stays True for a performed
                        # execution (the UI discards the receipt on
                        # !ok); result_ok carries the chain's truth.
                        self._send_json({
                            "ok": True,
                            "performed": True,
                            "result_ok": bool(
                                isinstance(result, dict)
                                and result.get("ok")),
                            "result": _safe(result),
                            "state": _state_snapshot(program, principal),
                            "nursery": nursery_receipt,
                        })
                except OwnerLockBusy as exc:
                    self._send_json(
                        {"ok": False,
                         "refusal_kind": "execute_lock_busy",
                         "error": "%s; nothing ran, pid not "
                                  "consumed" % exc},
                        status=409)
                except OwnerLockUnavailable as exc:
                    self._send_json(
                        {"ok": False,
                         "refusal_kind": "execute_lock_unavailable",
                         "error": "%s; nothing ran, refusing "
                                  "unlocked" % exc},
                        status=503)
                return
            if path == "/api/seats":
                # Seat CRUD for a registered principal. Body:
                # {"action": "add"|"remove", "handle": ..., "seat": ...,
                #  "provider_model": ..., "role": "proposer"|"checker"}
                reg = _registry()
                fields = ("handle", "seat", "provider_model", "role")
                if any(k in body and not isinstance(body[k], str)
                       for k in fields):
                    self._send_json(
                        {"ok": False,
                         "error": "handle/seat/provider_model/role "
                                  "must be strings"}, status=400)
                    return
                try:
                    if body.get("action") == "add":
                        seat = reg.add_seat(
                            body.get("handle", ""), body.get("seat", ""),
                            body.get("provider_model", ""),
                            body.get("role", "proposer"))
                    elif body.get("action") == "remove":
                        seat = reg.remove_seat(
                            body.get("handle", ""), body.get("seat", ""))
                    else:
                        self._send_json(
                            {"ok": False,
                             "error": "action must be add or remove"},
                            status=400)
                        return
                except RegistryError as exc:
                    self._send_json({"ok": False, "error": str(exc)},
                                    status=400)
                    return
                self._send_json({"ok": True, "seat": seat,
                                 "principals": reg.principals(),
                                 "active_handle": _ACTIVE_PRINCIPAL})
                return
            if path == "/api/owner":
                # Select the active REGISTERED principal by handle.
                # A typed name never creates or becomes an identity.
                if "owner" in body:
                    self._refuse_principal(400, _TYPED_OWNER)
                    return
                with _LOCK:
                    principal, status, error = _select_principal(
                        body.get("handle", body.get("principal")))
                    if principal is None:
                        self._refuse_principal(status, error)
                        return
                    program = _get_program(principal["handle"])
                    self._send_json(
                        {"ok": True,
                         "principal": _principal_view(principal),
                         "state": _state_snapshot(program, principal)})
                return
            self._send_json({"ok": False, "error": "unknown path: %s" % path},
                            status=404)
        except Exception as exc:
            self._send_json({"ok": False, "error": "%s: %s"
                             % (type(exc).__name__, exc)}, status=500)


def main(argv=None):
    global _ACTIVE_PRINCIPAL
    ap = argparse.ArgumentParser(
        description="Mandellamatrix Studio \u2014 local GUI server")
    ap.add_argument("--principal", default=None, metavar="HANDLE",
                    help="registered principal handle to open first "
                         "(default: the registry owner principal, "
                         "else none until selected in Studio)")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--host", default="127.0.0.1")
    args = ap.parse_args(argv)
    host_name, _ = _split_host(args.host)
    if host_name not in _LOOPBACK_HOSTS:
        print("Refusing to start: --host %s is not loopback. "
              "Studio is a local application and has no "
              "remote-exposure override." % args.host,
              file=sys.stderr, flush=True)
        return 2
    if args.principal is not None:
        principal, _status, error = _select_principal(args.principal)
        if principal is None:
            print("Refusing to start: %s" % error,
                  file=sys.stderr, flush=True)
            return 2
    else:
        owner_principal = _registry().owner()
        _ACTIVE_PRINCIPAL = (owner_principal["handle"]
                             if owner_principal else None)
    if _ACTIVE_PRINCIPAL:
        _get_program(_ACTIVE_PRINCIPAL)  # fail fast if it cannot open
    server = ThreadingHTTPServer((args.host, args.port), _Handler)
    print("Mandellamatrix Studio: http://%s:%d  (principal: %s)"
          % (args.host, args.port,
             _ACTIVE_PRINCIPAL or "none selected \u2014 sign up, then "
             "select one in Studio"), flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
