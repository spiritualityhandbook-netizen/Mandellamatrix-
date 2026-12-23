#!/usr/bin/env python3
"""U1 — read-only MCP server (stdio, JSON-RPC 2.0, MCP spec shape).

Design authority: universal dock design sections 2, 5, 6 (U1), 8.
Owner binding is established by the trusted host at construction
(--owner); guest input can never name an owner, subject, grant, approval,
or status — authority-shaped fields are rejected wherever they appear.
Confirm/grant/learn/execute tools do not exist; asking for one returns a
structured refusal naming the human-sovereign step.

State reads (Nursery list, receipts) are raw read-only JSON file reads
under the host-supplied state directory: absent / present / unreadable
are three distinct labeled states, corrupt bytes are refused untouched,
and no read path writes, creates, or repairs anything. No live Program
is constructed: constructing one may load persisted state, and U1 must
prove zero mutation by state hash.

Run:  python3 -m form.dock.mcp_server --owner <owner> [--state-dir DIR]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any, Dict, List, Optional

from .common import dock_refusal as _refusal
from .common import owner_slug_ok
from .manifest import (
    LAW,
    NEVER_TOOLS,
    PLANNED_NOT_EXPOSED,
    build_manifest,
    dell_card,
    find_authority_fields,
    knowledge_explain,
    parse_chain,
    registry_rows,
)

PROTOCOL_VERSION = "2024-11-05"
# R01: versions this surface actually speaks. Initialize negotiates
# against this set and never echoes an unchecked client version: an
# unsupported request is answered with the supported version (MCP
# lifecycle law), so the client — not a false echo — decides whether
# to proceed. Claiming a newer version untested would be false
# standing; widen this set only with wire evidence.
SUPPORTED_PROTOCOL_VERSIONS = (PROTOCOL_VERSION,)


def negotiate_protocol_version(requested: Any) -> str:
    """Single negotiation authority for every MCP surface (shared
    shape with tranche 19 / former-repo PR 585, which landed in the open queue
    during this tranche: one authority, not two). A supported
    requested version is agreed as-is; anything else (unsupported,
    missing, non-string) is answered with the version this server
    does speak, so the client decides whether it can proceed."""
    if isinstance(requested, str) \
            and requested in SUPPORTED_PROTOCOL_VERSIONS:
        return requested
    return PROTOCOL_VERSION
# DOCK-14: one stdio JSON-RPC line is byte-bounded. The largest
# lawful guest payload is bounded well below this (words <= 5000
# chars, chain <= 10000); 256 KiB leaves generous headroom while an
# unbounded line can no longer grow memory without limit.
MAX_STDIO_LINE_BYTES = 256 * 1024
SERVER_INFO = {"name": "dellmatrix-dock", "version": "0.1.0-u1-readonly"}


# Closed argument schemas per tool: exact keys, checked before dispatch.
_TOOL_ARGS: Dict[str, Dict[str, Any]] = {
    "dellmatrix_manifest": {"required": [], "optional": []},
    "dellmatrix_registry": {"required": [], "optional": []},
    "dellmatrix_dell_card": {"required": ["dell"], "optional": []},
    "dellmatrix_parse_chain": {"required": ["text"], "optional": []},
    "dellmatrix_nursery_list": {"required": [], "optional": ["status_filter"]},
    "dellmatrix_receipts": {"required": [], "optional": ["filter", "limit"]},
    "dellmatrix_knowledge_explain": {"required": [], "optional": ["knowledge_id"]},
    "dellmatrix_ledger_query": {"required": ["question"],
        "optional": ["component", "actor", "kind", "since", "until", "limit"]},
}

# U4 adapter read tools: present only when the trusted host binds an
# adapter registry. Registration/unregister are host acts, not tools.
_ADAPTER_TOOL_ARGS: Dict[str, Dict[str, Any]] = {
    "dellmatrix_adapters": {"required": [], "optional": []},
    "dellmatrix_adapter_list_directory": {
        "required": ["adapter_id"], "optional": ["path"]},
    "dellmatrix_adapter_read_file": {
        "required": ["adapter_id", "path"], "optional": []},
}

_ADAPTER_TOOL_DESCRIPTIONS = {
    "dellmatrix_adapters": "Registered adapters (U4 governed registry): id, pinned version, class, capabilities, side effects, bounds. Host config such as a scoped root is not published.",
    "dellmatrix_adapter_list_directory": "List a directory through a registered read-only adapter. Relative paths only; traversal and symlinks refuse typed. Receipted.",
    "dellmatrix_adapter_read_file": "Read a UTF-8 file through a registered read-only adapter, read-back hash verified before content returns. Bounds refuse whole. Receipted.",
}

_TOOL_DESCRIPTIONS = {
    "dellmatrix_manifest": "Capability manifest: owner binding, law, tiers, bounds, registry summary, and what is NOT offered. Read this first.",
    "dellmatrix_registry": "The 101 Dells: number, name, manor, standing, typed-signature presence. Registry claim, Dell Plan authority, and implemented contract are separate fields.",
    "dellmatrix_dell_card": "One Dell card with proof dimensions kept separate (typed / English / bare). Bare invocation is not probed in the read tier.",
    "dellmatrix_parse_chain": "Parse a Mandell chain only: atoms, flows, structured refusal if invalid. Parse is not execute. Owner binding named in every result.",
    "dellmatrix_nursery_list": "Owner's Nursery proposals, read-only. No confirm path exists on this surface.",
    "dellmatrix_receipts": "Receipt/outcome evidence reads. Receipts prove disposition, never truth.",
    "dellmatrix_knowledge_explain": "The seven knowledge stages, never collapsed. Per-item current state is UNKNOWN on this surface, labeled.",
    "dellmatrix_ledger_query": "Ask the compositional ledger anything: component_history, actor_trail, kind_time, whole_verify, orphan_coverage, handoff_chain. Read-only derived; guest scope sees only its own rows.",
}




class ReadOnlyDock:
    """Owner-bound read-tier surface. One instance = one owner binding."""

    def __init__(self, owner: str, state_dir: Optional[str] = None,
                 adapter_registry: Any = None):
        if not owner_slug_ok(owner):
            raise ValueError(
                "owner must be host-established and filename-safe "
                "(letters, digits, _ . -, max 64 chars)")
        self.owner = owner
        if state_dir is None:
            from form.state_paths import state_dir as _resolved_state_dir
            state_dir = _resolved_state_dir()
        self.state_dir = os.path.abspath(state_dir)
        # U4: host-bound governed adapter registry, or None. Guests
        # can read through registered adapters; they cannot register,
        # re-version, or unregister one.
        self.adapter_registry = adapter_registry

    def _manifest_adapters(self) -> List[Dict[str, Any]]:
        if self.adapter_registry is None:
            return []
        listed = self.adapter_registry.list_adapters()
        return listed.get("adapters", []) if listed.get("ok") else []

    # -- raw state reads: absent / present / unreadable, never written --
    def _read_state_json(self, filename: str) -> Dict[str, Any]:
        path = os.path.join(self.state_dir, filename)
        if not os.path.exists(path):
            return {"state": "absent", "data": None}
        try:
            with open(path, "rb") as fh:
                raw = fh.read()
            return {"state": "present", "data": json.loads(raw.decode("utf-8"))}
        except Exception as exc:  # corrupt bytes: refuse, untouched
            return {"state": "unreadable",
                    "error": f"{type(exc).__name__}: {exc}"}

    @staticmethod
    def _extract_list(data: Any, keys: List[str]) -> Optional[List[Any]]:
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            for key in keys:
                value = data.get(key)
                if isinstance(value, list):
                    return value
                if isinstance(value, dict):
                    return list(value.values())
        return None

    def nursery_list(self, status_filter: Optional[str] = None) -> Dict[str, Any]:
        from form.persist import _safe_owner
        read = self._read_state_json(f"nursery_{_safe_owner(self.owner)}.json")
        if read["state"] == "unreadable":
            return _refusal("state_unreadable",
                            "Nursery state refused typed; bytes untouched",
                            detail=read["error"])
        if read["state"] == "absent":
            return {"ok": True, "owner_binding": self.owner,
                    "state": "absent", "proposals": []}
        # ARGUS 04: proven foreign-owner binding refuses before any
        # proposal leaves; legacy unbound files keep prior posture.
        if isinstance(read["data"], dict):
            section = read["data"].get("__owner__")
            stored = section.get("owner") if isinstance(section, dict) else None
            if isinstance(stored, str) and stored != self.owner:
                return _refusal("owner_collision",
                                "Nursery file does not belong to the bound owner; refused before any read")
        proposals = self._extract_list(
            read["data"], ["proposals", "pending", "items", "nursery"])
        if proposals is None and isinstance(read["data"], dict):
            # The Nursery authority's own file shape: pid-keyed
            # proposal dicts beside __meta__ keys. Recognizing it
            # keeps the read tier honest about what is pending
            # (U5: HTTP /nursery/pending must not read empty over
            # a populated Nursery); still a raw read, no writes.
            proposals = [v for k, v in read["data"].items()
                         if not str(k).startswith("__")
                         and isinstance(v, dict) and "status" in v]
        if proposals is None:
            return {"ok": True, "owner_binding": self.owner,
                    "state": "present_shape_unknown", "proposals": [],
                    "note": "Shape not recognized; nothing invented."}
        if status_filter:
            proposals = [p for p in proposals
                         if isinstance(p, dict)
                         and str(p.get("status", "")) == status_filter]
        return {"ok": True, "owner_binding": self.owner,
                "state": "present", "proposals": proposals}

    def _adapter_receipts(self, filter_text, limit):
        """Adapter receipt log via the registry authority (bound
        registry if the host bound one, else the owner-scoped log
        in this state dir). Additive labeled fields: program
        receipt semantics above are unchanged. A broken adapter
        log is labeled, never silently empty."""
        try:
            registry = self.adapter_registry
            if registry is None:
                from .adapters import AdapterRegistry
                registry = AdapterRegistry(self.owner,
                                           self.state_dir)
            out = registry.receipts(limit=10000)
        except Exception as exc:
            return {"adapter_state": "unavailable",
                    "adapter_receipts": [],
                    "adapter_receipts_total": None,
                    "adapter_chain": None,
                    "adapter_detail":
                        f"{type(exc).__name__}: {exc}"[:200]}
        if not out.get("ok"):
            return {"adapter_state": "unreadable",
                    "adapter_receipts": [],
                    "adapter_receipts_total": None,
                    "adapter_chain": None,
                    "adapter_detail": (out.get("refusal") or {}).get(
                        "detail")}
        rows = out.get("receipts") or []
        if filter_text:
            rows = [r for r in rows
                    if filter_text.lower()
                    in json.dumps(r, default=str).lower()]
        return {"adapter_state": out.get("state"),
                "adapter_receipts": rows[-limit:],
                "adapter_receipts_total": len(rows),
                "adapter_receipts_truncated": len(rows) > limit,
                "adapter_chain": out.get("chain")}

    def receipts(self, filter_text: Optional[str] = None,
                 limit: int = 20) -> Dict[str, Any]:
        if not isinstance(limit, int) or isinstance(limit, bool) \
                or not (1 <= limit <= 100):
            return _refusal("invalid_limit", "limit must be an integer 1-100")
        from form.persist import _safe_owner
        read = self._read_state_json(f"program_{_safe_owner(self.owner)}.json")
        if read["state"] == "unreadable":
            return _refusal("state_unreadable",
                            "Program state refused typed; bytes untouched",
                            detail=read["error"])
        note = "Receipts prove disposition, never truth."
        adapter = self._adapter_receipts(filter_text, limit)
        if read["state"] == "absent":
            return {"ok": True, "owner_binding": self.owner,
                    "state": "absent", "receipts": [], "total": 0,
                    "returned": 0, "truncated": False,
                    "limit": limit, "note": note, **adapter}
        if isinstance(read["data"], dict):
            stored = read["data"].get("owner")
            if isinstance(stored, str) and stored != self.owner:
                return _refusal("owner_collision",
                                "Program file does not belong to the bound owner; refused before any read")
        # ARGUS 05: outcome_ledger is an envelope {version, seq, records};
        # extract records, never metadata as receipts.
        data = read["data"]
        if isinstance(data, dict) and isinstance(data.get("outcome_ledger"), dict) \
                and isinstance(data["outcome_ledger"].get("records"), (dict, list)):
            found = self._extract_list(data["outcome_ledger"], ["records"])
        else:
            found = self._extract_list(
                data,
                ["outcome_ledger", "outcomes", "receipts", "trace", "history"])
        if found is None:
            return {"ok": True, "owner_binding": self.owner,
                    "state": "present_shape_unknown", "receipts": [],
                    "total": None, "returned": 0, "truncated": None,
                    "limit": limit,
                    "note": note + " Shape not recognized; nothing invented.",
                    **adapter}
        if filter_text:
            found = [r for r in found
                     if filter_text.lower() in json.dumps(r, default=str).lower()]
        return {"ok": True, "owner_binding": self.owner,
                "state": "present", "receipts": found[-limit:],
                "total": len(found),
                "returned": min(limit, len(found)),
                "truncated": len(found) > limit,
                "limit": limit,
                "note": note, **adapter}

    def ledger_query(self, arguments):
        from form.hcn.ledger_query import LedgerQuery, LedgerQueryError
        receipts = self.receipts(None, 100)
        records = receipts.get("receipts", []) \
            if receipts.get("ok") else []
        guest = getattr(self, "guest", None)
        question = {k: v for k, v in arguments.items() if v is not None}
        try:
            result = LedgerQuery(
                {"receipts": records},
                scope_actor=guest).ask(question)
        except LedgerQueryError as exc:
            return _refusal("ledger_query_refused", str(exc))
        # T7/D8-04: the receipts(None, 100) precap is disclosed —
        # a whole/actor answer over a window never reads complete.
        return {"ok": True, "owner_binding": self.owner,
                "scope": "guest" if guest else "owner",
                "source_total": receipts.get("total"),
                "source_returned": receipts.get("returned",
                                                len(records)),
                "source_truncated": receipts.get("truncated"),
                "source_state": receipts.get("state"),
                "source_ok": bool(receipts.get("ok")),
                **result}

    # -- tool dispatch ----------------------------------------------------
    def call_tool(self, name: Any, arguments: Any) -> Dict[str, Any]:
        if not isinstance(name, str):
            return _refusal("invalid_tool", "tool name must be a string")
        if name in NEVER_TOOLS:
            return _refusal(
                "human_sovereign_not_offered",
                f"'{name}' is a human-sovereign step (confirm / grant / "
                "learning / owner binding). It is not exposed at any "
                "tier; ask the owner through the trusted path.")
        if name in PLANNED_NOT_EXPOSED:
            # Refusal kind renamed 2026-12-20: tier_not_exposed_in_u1
            # -> tier_not_exposed (ARGUS0019). Clients matching the old
            # string must migrate; tier_not_exposed_in_u4 is unchanged.
            return _refusal(
                "tier_not_exposed",
                f"'{name}' is planned, not exposed: "
                + PLANNED_NOT_EXPOSED[name])
        if name in _ADAPTER_TOOL_ARGS and self.adapter_registry is None:
            return _refusal(
                "tier_not_exposed_in_u4",
                f"'{name}' needs a host-bound adapter registry with "
                "a registered adapter; none is bound on this surface")
        if name not in _TOOL_ARGS and name not in _ADAPTER_TOOL_ARGS:
            return _refusal("unknown_tool", f"no such read-tier tool: {name}")
        if arguments is None:
            arguments = {}
        if not isinstance(arguments, dict):
            return _refusal("invalid_arguments", "arguments must be an object")
        authority_hits = find_authority_fields(arguments)
        if authority_hits:
            return _refusal(
                "authority_field_rejected",
                "Guest input may not carry authority-shaped fields; "
                "owner binding is host-established and sovereign steps "
                "are not guest fields.",
                fields=authority_hits)
        spec = _TOOL_ARGS.get(name) or _ADAPTER_TOOL_ARGS[name]
        allowed = set(spec["required"]) | set(spec["optional"])
        unknown = sorted(set(arguments.keys()) - allowed)
        if unknown:
            return _refusal("unknown_argument",
                            f"closed schema; unknown arguments: {unknown}")
        missing = [k for k in spec["required"] if k not in arguments]
        if missing:
            return _refusal("missing_argument", f"required: {missing}")

        if name == "dellmatrix_adapters":
            return self.adapter_registry.list_adapters()
        if name == "dellmatrix_adapter_list_directory":
            return self.adapter_registry.call(
                arguments["adapter_id"], "list_directory",
                {"path": arguments.get("path") or "."},
                guest=getattr(self, "guest", None),
                session_id=getattr(self, "session_id", None))
        if name == "dellmatrix_adapter_read_file":
            return self.adapter_registry.call(
                arguments["adapter_id"], "read_file",
                {"path": arguments["path"]},
                guest=getattr(self, "guest", None),
                session_id=getattr(self, "session_id", None))
        if name == "dellmatrix_manifest":
            return {"ok": True, **build_manifest(
                self.owner, adapters=self._manifest_adapters())}
        if name == "dellmatrix_registry":
            return {"ok": True, "owner_binding": self.owner,
                    "dells": registry_rows()}
        if name == "dellmatrix_dell_card":
            return dell_card(arguments["dell"])
        if name == "dellmatrix_parse_chain":
            return parse_chain(arguments["text"], self.owner)
        if name == "dellmatrix_nursery_list":
            sf = arguments.get("status_filter")
            if sf is not None and not isinstance(sf, str):
                return _refusal("invalid_argument",
                                "status_filter must be a string")
            return self.nursery_list(sf)
        if name == "dellmatrix_receipts":
            f = arguments.get("filter")
            if f is not None and not isinstance(f, str):
                return _refusal("invalid_argument", "filter must be a string")
            return self.receipts(f, arguments.get("limit", 20))
        if name == "dellmatrix_ledger_query":
            return self.ledger_query(arguments)
        if name == "dellmatrix_knowledge_explain":
            kid = arguments.get("knowledge_id")
            if kid is not None and not isinstance(kid, str):
                return _refusal("invalid_argument",
                                "knowledge_id must be a string")
            return knowledge_explain(kid)
        return _refusal("unknown_tool", f"no such read-tier tool: {name}")

    def tools_list(self) -> List[Dict[str, Any]]:
        tools = []
        for name, spec in _TOOL_ARGS.items():
            props = {k: {"type": "string"}
                     for k in spec["required"] + spec["optional"]}
            if "dell" in props:
                props["dell"] = {"type": "integer"}
            if "limit" in props:
                props["limit"] = {"type": "integer", "minimum": 1,
                                  "maximum": 100}
            tools.append({
                "name": name,
                "description": _TOOL_DESCRIPTIONS[name],
                "inputSchema": {
                    "type": "object",
                    "properties": props,
                    "required": spec["required"],
                    "additionalProperties": False,
                },
                "annotations": {"tier": "read", "readOnlyHint": True},
            })
        if self.adapter_registry is not None:
            for name, spec in _ADAPTER_TOOL_ARGS.items():
                props = {k: {"type": "string"}
                         for k in spec["required"] + spec["optional"]}
                tools.append({
                    "name": name,
                    "description": _ADAPTER_TOOL_DESCRIPTIONS[name],
                    "inputSchema": {
                        "type": "object",
                        "properties": props,
                        "required": spec["required"],
                        "additionalProperties": False,
                    },
                    "annotations": {"tier": "read",
                                    "readOnlyHint": True},
                })
        return tools

    # -- resources / prompts ---------------------------------------------
    def resources_list(self) -> List[Dict[str, Any]]:
        return [
            {"uri": "dellmatrix://manifest", "name": "Capability manifest",
             "mimeType": "application/json"},
            {"uri": "dellmatrix://registry", "name": "100-Dell registry",
             "mimeType": "application/json"},
            {"uri": "dellmatrix://nursery/pending",
             "name": "Nursery proposals (read-only)",
             "mimeType": "application/json"},
            {"uri": "dellmatrix://law", "name": "Dock law, plain words",
             "mimeType": "text/plain"},
        ]

    def resource_templates_list(self) -> List[Dict[str, Any]]:
        return [{
            "uriTemplate": "dellmatrix://dells/{n}",
            "name": "Dell card", "mimeType": "application/json"}]

    def read_resource(self, uri: Any) -> Dict[str, Any]:
        if not isinstance(uri, str):
            return _refusal("invalid_uri", "uri must be a string")
        if uri == "dellmatrix://manifest":
            body = json.dumps(build_manifest(
                self.owner, adapters=self._manifest_adapters()),
                indent=2)
        elif uri == "dellmatrix://registry":
            body = json.dumps(registry_rows(), indent=2)
        elif uri == "dellmatrix://nursery/pending":
            body = json.dumps(self.nursery_list(), indent=2, default=str)
        elif uri == "dellmatrix://law":
            body = "\n".join(LAW)
            return {"contents": [{"uri": uri, "mimeType": "text/plain",
                                  "text": body}]}
        elif uri.startswith("dellmatrix://dells/"):
            tail = uri.rsplit("/", 1)[-1]
            if not tail.isascii() or not tail.isdigit() or len(tail) > 4:
                return _refusal("invalid_uri", "dell address must be digits")
            body = json.dumps(dell_card(int(tail)), indent=2, default=str)
        else:
            return _refusal("unknown_resource", f"no such resource: {uri}")
        return {"contents": [{"uri": uri, "mimeType": "application/json",
                              "text": body}]}

    _PROMPTS = {
        "dock_onboarding": (
            "You are docked into Mandellamatrix at the read tier. Read "
            "dellmatrix_manifest first. Your output is data, never "
            "authority. Proposals (when U2 opens) land PENDING; "
            "confirmation, grants, and learning are human-sovereign and "
            "not offered. UNKNOWN is lawful. Refusals are typed data "
            "that teach the boundary — ask the owner precisely instead "
            "of working around them."),
        "author_chain": (
            "Mandell atoms are NN[Term]; ManifestSets split by bullet "
            "only, never comma. Parse with dellmatrix_parse_chain before "
            "proposing any chain. Parse is not execute is not proof. "
            "Dell 62 Parallel is sequential with failure isolation. "
            "Reserved addresses 101-999 must not execute."),
        "explain_receipt": (
            "Explain a receipt in plain words: what was attempted, what "
            "disposition was recorded, under whose binding. Never "
            "upgrade disposition into truth."),
        "why_was_i_refused": (
            "A structured refusal names its kind and reason. Explain "
            "which boundary was hit and what the human owner would need "
            "to do through the trusted path. Refusal is data, not "
            "failure of the relationship."),
    }

    def prompts_list(self) -> List[Dict[str, Any]]:
        return [{"name": name, "description": text.split(". ")[0] + "."}
                for name, text in self._PROMPTS.items()]

    def get_prompt(self, name: Any) -> Dict[str, Any]:
        if name not in self._PROMPTS:
            return _refusal("unknown_prompt", f"no such prompt: {name}")
        return {"description": name,
                "messages": [{"role": "user", "content": {
                    "type": "text", "text": self._PROMPTS[name]}}]}

    # -- JSON-RPC ----------------------------------------------------------
    @staticmethod
    def _initialize_result(params: Dict[str, Any],
                           server_info: Dict[str, Any],
                           instructions: str) -> Dict[str, Any]:
        """One initialize negotiator for every tier (R01/R10): the
        requested version is honored only if actually supported;
        otherwise the supported version is answered, never an
        unchecked echo. Guest/execute surfaces reuse this instead
        of hand-rolling their own initialize shape."""
        negotiated = negotiate_protocol_version(
            params.get("protocolVersion"))
        return {
            "protocolVersion": negotiated,
            "capabilities": {
                "tools": {"listChanged": False},
                "resources": {"listChanged": False},
                "prompts": {"listChanged": False}},
            "serverInfo": server_info,
            "instructions": instructions,
        }

    def handle(self, message: Any) -> Optional[Dict[str, Any]]:
        if not isinstance(message, dict):
            return self._error(None, -32600, "invalid request")
        method = message.get("method")
        msg_id = message.get("id")
        params = message.get("params") or {}
        if not isinstance(params, dict):
            params = {}
        if method == "notifications/initialized" or (
                isinstance(method, str) and method.startswith("notifications/")):
            return None
        if method == "initialize":
            return self._result(msg_id, self._initialize_result(
                params, SERVER_INFO,
                "Read-tier Mandellamatrix dock. Call "
                "dellmatrix_manifest first. Confirm/grant/learn/"
                "execute are not offered; they are human-sovereign "
                "or later circuits."))
        if method in ("tools/list", "resources/list",
                      "resources/templates/list", "prompts/list") \
                and params.get("cursor") is not None:
            # R01: every list fits one page, so no cursor this
            # server issued exists; a supplied cursor is invalid
            # (-32602 per MCP pagination law), never silently
            # ignored into a full list the client reads as a page.
            return self._error(
                msg_id, -32602,
                "invalid cursor: this surface returns each list "
                "whole in one page and issues no cursors")
        if method == "ping":
            return self._result(msg_id, {})
        if method == "tools/list":
            return self._result(msg_id, {"tools": self.tools_list()})
        if method == "tools/call":
            outcome = self.call_tool(params.get("name"),
                                     params.get("arguments"))
            return self._result(msg_id, {
                "content": [{"type": "text",
                             "text": json.dumps(outcome, default=str)}],
                "structuredContent": outcome,
                "isError": not outcome.get("ok", False),
            })
        if method == "resources/list":
            return self._result(msg_id,
                                {"resources": self.resources_list()})
        if method == "resources/templates/list":
            return self._result(msg_id, {
                "resourceTemplates": self.resource_templates_list()})
        if method == "resources/read":
            outcome = self.read_resource(params.get("uri"))
            if outcome.get("ok") is False:
                return self._result(msg_id, {
                    "content": [{"type": "text",
                                 "text": json.dumps(outcome, default=str)}],
                    "structuredContent": outcome, "isError": True})
            return self._result(msg_id, outcome)
        if method == "prompts/list":
            return self._result(msg_id, {"prompts": self.prompts_list()})
        if method == "prompts/get":
            outcome = self.get_prompt(params.get("name"))
            if outcome.get("ok") is False:
                return self._error(msg_id, -32602,
                                   outcome["refusal"]["reason"])
            return self._result(msg_id, outcome)
        return self._error(msg_id, -32601, f"method not found: {method}")

    @staticmethod
    def _result(msg_id: Any, result: Dict[str, Any]) -> Dict[str, Any]:
        return {"jsonrpc": "2.0", "id": msg_id, "result": result}

    @staticmethod
    def _error(msg_id: Any, code: int, message: str) -> Dict[str, Any]:
        return {"jsonrpc": "2.0", "id": msg_id,
                "error": {"code": code, "message": message}}

    def serve(self, stdin=None, stdout=None) -> int:
        stdin = stdin or sys.stdin
        stdout = stdout or sys.stdout
        while True:
            # DOCK-14: bounded line read. readline(limit) caps the
            # allocation; an oversize line is drained to its newline
            # (in bounded chunks, discarded) so the next message
            # still parses — refusal, then resync, never a hang or
            # an unbounded buffer.
            raw = stdin.readline(MAX_STDIO_LINE_BYTES + 2)
            if not raw:
                break
            oversize = len(raw) - (1 if raw.endswith("\n") else 0) \
                > MAX_STDIO_LINE_BYTES
            if oversize:
                if not raw.endswith("\n"):
                    while True:
                        chunk = stdin.readline(
                            MAX_STDIO_LINE_BYTES + 2)
                        if not chunk or chunk.endswith("\n"):
                            break
                reply = self._error(
                    None, -32600,
                    f"message exceeds {MAX_STDIO_LINE_BYTES}-byte "
                    "stdio line bound; refused whole, stream "
                    "resynchronized at the next line")
                stdout.write(json.dumps(reply) + "\n")
                stdout.flush()
                continue
            line = raw.strip()
            if not line:
                continue
            try:
                message = json.loads(line)
            except Exception:
                reply = self._error(None, -32700, "parse error")
                stdout.write(json.dumps(reply) + "\n")
                stdout.flush()
                continue
            reply = self.handle(message)
            if reply is not None:
                stdout.write(json.dumps(reply, default=str) + "\n")
                stdout.flush()
        return 0


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Mandellamatrix MCP dock (default U1 read-only; U2 propose "
                    "with --guest, PENDING only; U3 owner execute only "
                    "with --execute-as-owner + host-bound --grant-id)")
    parser.add_argument("--owner", required=True,
                        help="host-established owner binding")
    parser.add_argument("--state-dir", default=None,
                        help="owner state directory")
    parser.add_argument("--guest", default=None,
                        help="host-established guest identity; when "
                             "given, the U2 propose tier is exposed "
                             "(PENDING only). Without it (and without "
                             "owner-execute mode) the surface is "
                             "read-only and propose is refused.")
    parser.add_argument("--fs-root", default=None,
                        help="host-scoped root for the U4 filesystem "
                             "read-only adapter; registering it is a "
                             "trusted-host act done here, never by "
                             "the guest")
    parser.add_argument("--fs-max-bytes", type=int, default=None,
                        help="filesystem adapter per-file byte bound")
    parser.add_argument("--execute-as-owner", action="store_true",
                        help="U3d: owner-only execute session; "
                             "requires --grant-id host binding")
    parser.add_argument("--grant-id", default=None,
                        help="host-bound U3 grant handle (or "
                             "DELLMATRIX_GRANT_ID env); never a "
                             "tool argument")
    args = parser.parse_args(argv)
    adapter_registry = None
    if args.fs_root:
        from .adapters import (DEFAULT_MAX_BYTES, AdapterRegistry)
        from form.state_paths import state_dir as _resolved_state_dir
        state_dir = args.state_dir or _resolved_state_dir()
        adapter_registry = AdapterRegistry(
            args.owner, os.path.abspath(state_dir))
        outcome = adapter_registry.register_filesystem(
            args.fs_root,
            max_bytes=args.fs_max_bytes or DEFAULT_MAX_BYTES)
        if not outcome.get("ok"):
            parser.error("filesystem adapter registration refused: "
                         + json.dumps(outcome, default=str))
    grant_id = args.grant_id or os.environ.get(
        "DELLMATRIX_GRANT_ID")
    if args.execute_as_owner:
        if not grant_id:
            parser.error("--execute-as-owner needs --grant-id "
                         "(host-bound grant; token/flag alone "
                         "authorizes nothing)")
        if args.guest and args.guest != args.owner:
            parser.error("execute sessions are owner-only; "
                         "--guest must equal --owner")
        from .execute import OwnerExecuteDock
        dock = OwnerExecuteDock(args.owner, args.owner,
                                args.state_dir,
                                adapter_registry=adapter_registry,
                                grant_id=grant_id)
    elif args.guest:
        from .session import GuestDock
        dock = GuestDock(args.owner, args.guest, args.state_dir,
                         adapter_registry=adapter_registry)
    else:
        dock = ReadOnlyDock(args.owner, args.state_dir,
                            adapter_registry=adapter_registry)
    return dock.serve()


if __name__ == "__main__":
    sys.exit(main())
