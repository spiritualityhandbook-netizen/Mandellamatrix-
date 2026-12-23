#!/usr/bin/env python3
"""U0 — capability manifest + adapter-declaration schemas.

Design authority: universal dock design (Ace, 2026-12-19), sections 1, 2.1,
5, 6 (U0), 7. Everything published here is DERIVED from existing authorities:

- registry rows      <- form.mandell.registry.DELLS / get_dell
- execution standing <- form.mandell.registry.execution_standing
- typed signatures   <- form.mandell.signatures.get_signature
- English dimension  <- form.mandell.dell_cards.english_named_dells
- deep-contract note <- form.mandell.dell_cards.DEEP_NOTES
- parse              <- form.mandell.seed.parse_seed

No second authority: registry claim, Dell Plan authority, and implemented
contract are separate fields and are never merged. Per-Dell Dell-Plan debt
is not recorded in code; it is published as UNKNOWN with the plan tally
cited, never invented per Dell (design section 7).

The bare-invocation proof dimension is NOT probed here: probing executes,
and U1 is read-tier. It is labeled not_probed_read_tier; the committed
proof-card survey remains its record.
"""
from __future__ import annotations

import json
import math
import re
from datetime import date
from functools import lru_cache
from typing import Any, Dict, List, Optional

from form.mandell.dell_cards import DEEP_NOTES, english_named_dells
from form.mandell.registry import DELLS, execution_standing, get_dell
from form.mandell.seed import parse_seed
from form.mandell.signatures import get_signature

MANIFEST_SCHEMA = "dellmatrix.capability-manifest/1"
DECLARATION_SCHEMA = "dellmatrix.adapter-declaration/1"

# Permission tiers (design section 2.1). U1 exposes `read` only; the other
# tiers are named so a docking AI can see the whole law, and `never` names
# what is not offered at any tier.
TIERS: Dict[str, Dict[str, Any]] = {
    "read": {
        "meaning": "No state change; owner-scoped reads.",
        "grant_needed": "docked session",
        "exposed_in_u1": True,
    },
    "propose": {
        "meaning": "Creates PENDING Nursery proposals only.",
        "grant_needed": "docked session",
        "exposed_in_u1": False,
        "circuit": "U2",
    },
    "execute": {
        "meaning": "Runs a chain; atoms may mutate program state.",
        "grant_needed": "issued grant, scoped",
        "exposed_in_u1": False,
        "circuit": "U3 (owner-only, grant-bound)",
    },
    "commit": {
        "meaning": "Chain contains Commit-class / irreversible acts.",
        "grant_needed": "issued grant + per-action owner approval",
        "exposed_in_u1": False,
        "circuit": "U3/U4",
    },
    "never": {
        "meaning": ("Confirm, grant issuance, learning apply, owner "
                    "rebinding, credential access. Human-sovereign; "
                    "not exposed at any tier."),
        "grant_needed": "none exists",
        "exposed_in_u1": False,
    },
}

PROPOSE_TOOLS = [
    "dellmatrix_propose",
    "dellmatrix_propose_chain",
    "dellmatrix_relate",
    "dellmatrix_synthesize",
    "dellmatrix_flag",
    "dellmatrix_comprehend",
    "dellmatrix_undock",
]

READ_TOOLS = [
    "dellmatrix_manifest",
    "dellmatrix_registry",
    "dellmatrix_dell_card",
    "dellmatrix_parse_chain",
    "dellmatrix_nursery_list",
    "dellmatrix_receipts",
    "dellmatrix_knowledge_explain",
    # Served by ReadOnlyDock.tools_list/call_tool since the HCN
    # ledger spine landed; omitted here until 2026-12-22, which
    # broke manifest/A2A-card parity (186 group 9, plan M1).
    "dellmatrix_ledger_query",
]

# U4 adapter read tier: exposed only when the trusted host binds an
# adapter registry with registered adapters. Registration itself is
# never a guest tool.
ADAPTER_READ_TOOLS = [
    "dellmatrix_adapters",
    "dellmatrix_adapter_list_directory",
    "dellmatrix_adapter_read_file",
]

# Named, planned, and deliberately absent from U1. Simulate is read-tier in
# the design only as rehearsal on an isolated copy; the live Simulate path
# carries a history footprint on a materialized program, so it stays
# unexposed until an isolated-copy proof exists. Absence is labeled, never
# silently upgraded.
PLANNED_NOT_EXPOSED = {
    "dellmatrix_simulate_chain": "read-tier design; waits for isolated-copy no-mutation proof",
    "dellmatrix_propose": "U2 propose tier (PENDING only)",
    "dellmatrix_propose_chain": "U2 propose tier (PENDING only)",
    "dellmatrix_execute_chain": "U3 execute tier (owner-only, grant-bound; not exposed to guests)",
    "dellmatrix_checkpoint": "U3 execute tier (owner-only, grant-scoped; not exposed to guests)",
    "dellmatrix_rollback": "U3 execute tier (owner-only, grant-scoped; not exposed to guests)",
}

NEVER_TOOLS = [
    "confirm", "approve", "issue_grant", "apply_learning", "set_owner",
    "dellmatrix_confirm", "dellmatrix_approve", "dellmatrix_issue_grant",
    "dellmatrix_apply_learning", "dellmatrix_set_owner",
]

LAW = [
    "Model/agent output is DATA, never authority. Docking never mints or expands authority.",
    "Proposals land PENDING. Confirmation, grants, Commit of irreversible acts, Lock, and the learning gate are human-sovereign and are not offered.",
    "Default is DENY. Caller-supplied identity strings confer nothing; the owner binding is established by the trusted host.",
    "Parse is not execute is not product is not proof. A receipt proves disposition, never truth.",
    "Knowledge stages never collapse: STORED > ELIGIBLE > SELECTED > ROUTABLE > USED > OBSERVED > LEARNED.",
    "UNKNOWN is lawful and is labeled, never dressed as fact.",
    "Bounds refuse loudly with typed refusals and zero mutation; nothing is silently truncated.",
]

# Authority-shaped field names. In guest input these are rejected wherever
# they appear (the inference-dock law, generalized): a guest may not even
# name the sovereign steps as fields.
AUTHORITY_FIELDS = frozenset({
    "approve", "approved", "approval", "confirm", "confirmed",
    "grant", "grant_id", "issue_grant", "owner", "subject",
    "identity", "status", "learn", "apply_learning", "credential",
    "credentials", "token", "password", "secret", "api_key",
})

DEBT_LABEL = (
    "UNKNOWN_PER_DELL: per-Dell Dell-Plan debt is not recorded in code. "
    "Plan record (2026-11-14): 31 clean / 69 debted of 99 Dells; "
    "tally may be stale. Standing below is implemented-contract evidence, "
    "not Dell-Plan completion."
)

KNOWN_LIMITS = {
    44: "ACTIVE_REFUSAL: bridge_unavailable (no external tool provider bound).",
    47: "ACTIVE_REFUSAL while unbound: embed_unavailable (no embedding provider bound); with a host-bound embed_binding a labeled Embed embeds for real.",
    62: "Parallel = sequential execution in listed order with failure isolation, NOT concurrent execution.",
    95: "Commit is not atomicity; no cross-file atomic guarantee is claimed.",
}

MAX_CHAIN_CHARS = 10000
# DOCK-04 propose flood quotas (still-PENDING counts; enforced in
# session.GuestDock.propose, published here so guests see the bound
# before they hit it).
MAX_PENDING_PER_GUEST = 50
MAX_PENDING_TOTAL = 250


def find_authority_fields(obj: Any, path: str = "") -> List[str]:
    """Paths of authority-shaped keys anywhere inside guest input."""
    hits: List[str] = []
    if isinstance(obj, dict):
        for key, value in obj.items():
            here = f"{path}.{key}" if path else str(key)
            if str(key).lower() in AUTHORITY_FIELDS:
                hits.append(here)
            hits.extend(find_authority_fields(value, here))
    elif isinstance(obj, list):
        for i, value in enumerate(obj):
            hits.extend(find_authority_fields(value, f"{path}[{i}]"))
    return hits


@lru_cache(maxsize=1)
def _english_named() -> frozenset:
    return frozenset(english_named_dells())


def _signature_view(n: int) -> Optional[Dict[str, Any]]:
    sig = get_signature(n)
    if sig is None:
        return None
    return {
        "roles": [
            {"name": r.name, "type": r.type, "required": bool(r.required),
             "description": r.description, "values": r.values}
            for r in (sig.roles or [])
        ],
        "output": sig.output,
        "failures": sig.failures,
        "derived_from": sig.derived_from,
    }


def _deep_note(n: int) -> str:
    """Deep note with REG-05 correction: notes claiming no result
    cell predate outcome-only cells; the guest surface must not
    contradict live behavior. Source text in dell_cards.py is
    owned by open former-repo PR 618 this run — refresh owed there."""
    note = DEEP_NOTES.get(n, "")
    if "NO result cell" in note or "no last_result" in note:
        note += (" Correction (REG-05): this Dell now publishes "
                 "an outcome-only last_result cell "
                 "(cell_kind='outcome_only', matched=False); the "
                 "previous Dell's cell does not survive.")
    return note


def dell_row(n: int) -> Dict[str, Any]:
    """One registry row, dimensions kept separate (never merged)."""
    entry = get_dell(n)
    standing = execution_standing(n)
    sig = _signature_view(n)
    return {
        "dell": n,
        "name": entry["name"] if entry else None,
        "manor": entry["manor"] if entry else None,
        "namespace": entry["namespace"] if entry else None,
        "registry_claim": "registered" if n in DELLS else standing["standing"],
        "execution_standing": standing["standing"],
        "bare_effect": standing.get("bare_effect", ""),
        "bare_effect_evidence": standing.get(
            "bare_effect_evidence", ""),
        "operand_effect": standing.get("operand_effect", ""),
        "operand_effect_evidence": standing.get(
            "operand_effect_evidence", ""),
        "typed_debt_reason": standing.get(
            "typed_debt_reason", ""),
        "implemented_contract": {
            "dispatch": standing["dispatch"],
            "evidence": standing["evidence"],
        },
        "dell_plan_authority": DEBT_LABEL,
        "typed_signature_present": sig is not None,
        "typed_signature": sig,
        "english_named": n in _english_named(),
        "bare_invocation": {
            "outcome": "not_probed_read_tier",
            "note": ("Bare probing executes; U1 does not execute. "
                     "Committed proof-card survey is the record."),
        },
        "deep_note": _deep_note(n),
        "known_limits": _known_limits(n, standing),
    }


def _known_limits(n: int, standing: Dict[str, Any]) -> str:
    """Declared limits plus the bare-effect disclosure: a
    MESSAGE_ONLY_BARE Dell must say so in the field guests scan
    for limits, not only in its deep note (REG-02)."""
    parts = []
    if KNOWN_LIMITS.get(n):
        parts.append(KNOWN_LIMITS[n])
    if standing.get("bare_effect") == "MESSAGE_ONLY_BARE":
        parts.append(
            "MESSAGE_ONLY_BARE: bare invocation is messages "
            "only — " + standing.get("bare_effect_evidence", ""))
    if standing.get("operand_effect") == "OPERAND_THIN_ECHO":
        parts.append(
            "OPERAND_THIN_ECHO: labeled form echoes/thins its "
            "operand — "
            + standing.get("operand_effect_evidence", ""))
    return " ".join(parts)


def registry_rows() -> List[Dict[str, Any]]:
    return [dell_row(n) for n in sorted(DELLS)]


def dell_card(n: int) -> Dict[str, Any]:
    """One Dell card. Reserved addresses answer with their standing;
    unregistered addresses are a structured refusal, not a card."""
    if not isinstance(n, int) or isinstance(n, bool):
        return {"ok": False, "refusal": {
            "kind": "invalid_dell_address",
            "reason": "dell must be an integer address"}}
    standing = execution_standing(n)
    if standing["standing"] == "UNREGISTERED":
        return {"ok": False, "refusal": {
            "kind": "unregistered_dell",
            "reason": standing["evidence"],
            "dell": n}}
    if n not in DELLS:  # reserved address space
        entry = get_dell(n) or {}
        return {"ok": True, "card": {
            "dell": n,
            "name": entry.get("name"),
            "manor": entry.get("manor"),
            "namespace": "ADDRESS_RESERVED",
            "registry_claim": "RESERVED_NOT_ACTIVE",
            "execution_standing": "RESERVED_NOT_ACTIVE",
            "bare_effect": "NOT_ACTIVE",
            "bare_effect_evidence": "reserved address; must not execute",
            "operand_effect": "NOT_ACTIVE",
            "operand_effect_evidence": "reserved address; must not execute",
            "typed_debt_reason": "",
            "implemented_contract": {
                "dispatch": "none",
                "evidence": standing["evidence"]},
            "dell_plan_authority": DEBT_LABEL,
            "typed_signature_present": False,
            "typed_signature": None,
            "english_named": False,
            "bare_invocation": {"outcome": "must_not_execute",
                                "note": "Reserved addresses never execute."},
            "deep_note": "",
            "known_limits": "Reserved-not-active: parses as an address, must not execute.",
        }}
    return {"ok": True, "card": dell_row(n)}


def build_manifest(owner: str, propose_exposed: bool = False,
                   guest: Optional[str] = None,
                   session_id: Optional[str] = None,
                   adapters: Optional[List[Dict[str, Any]]] = None,
                   execute_exposed: bool = False,
                   execute_tools: Optional[List[str]] = None
                   ) -> Dict[str, Any]:
    """The capability manifest: first thing a docking AI reads."""
    rows = registry_rows()
    typed = [r["dell"] for r in rows if r["typed_signature_present"]]
    standing_counts: Dict[str, int] = {}
    bare_effect_counts: Dict[str, int] = {}
    operand_effect_counts: Dict[str, int] = {}
    typed_debt_reason_counts: Dict[str, int] = {}
    for r in rows:
        standing_counts[r["execution_standing"]] = (
            standing_counts.get(r["execution_standing"], 0) + 1)
        bare_effect_counts[r["bare_effect"]] = (
            bare_effect_counts.get(r["bare_effect"], 0) + 1)
        operand_effect_counts[r["operand_effect"]] = (
            operand_effect_counts.get(r["operand_effect"], 0) + 1)
        if r["typed_debt_reason"]:
            typed_debt_reason_counts[r["typed_debt_reason"]] = (
                typed_debt_reason_counts.get(
                    r["typed_debt_reason"], 0) + 1)
    tiers = {k: dict(v) for k, v in TIERS.items()}
    planned = dict(PLANNED_NOT_EXPOSED)
    tools_exposed = [{"name": t, "tier": "read"} for t in READ_TOOLS]
    adapters = list(adapters or [])
    if adapters:
        tools_exposed += [{"name": t, "tier": "read"}
                          for t in ADAPTER_READ_TOOLS]
        if propose_exposed:
            tools_exposed.append(
                {"name": "dellmatrix_adapter_propose_finding",
                 "tier": "propose"})
    if propose_exposed:
        tiers["propose"]["exposed_in_u1"] = True
        tiers["propose"]["exposed_circuit"] = "U2"
        planned.pop("dellmatrix_propose", None)
        planned.pop("dellmatrix_propose_chain", None)
        tools_exposed += [{"name": t, "tier": "propose"}
                          for t in PROPOSE_TOOLS]
    if execute_exposed:
        # U3b/U3c: only grant-scoped execute tools flip exposed;
        # Simulate withheld, never-tier unchanged.
        tiers["execute"]["exposed_in_u1"] = True
        tiers["execute"]["exposed_circuit"] = "U3"
        for tool in (execute_tools
                     or ["dellmatrix_execute_chain"]):
            planned.pop(tool, None)
            tools_exposed.append({"name": tool, "tier": "execute"})
    return {
        "schema": MANIFEST_SCHEMA,
        "owner_binding": {
            "owner": owner,
            "established_by": "trusted host (server construction), never by guest assertion",
            "caller_supplied_identity_confers": "nothing",
        },
        "law": LAW,
        "tiers": tiers,
        "guest_binding": ({"guest": guest, "session_id": session_id,
                           "established_by": "trusted host (server construction), never by guest assertion",
                           "proposals_land": "PENDING"}
                          if propose_exposed else None),
        "tools_exposed": tools_exposed,
        "planned_not_exposed": planned,
        "never_offered": NEVER_TOOLS,
        "adapters_registered": adapters,
        "adapters_note": (
            "U4 governed adapter registry: registration is a "
            "trusted-host act, never a guest tool; versions are "
            "attenuation-only without a new owner grant record; "
            "Class 4 is refused. Adapter findings land PENDING "
            "via the propose path, never as direct state."
            if adapters else
            "Adapter registry is circuit U4; none registered on "
            "this surface. Declarations validate against "
            + DECLARATION_SCHEMA + " today."),
        "bounds": {"max_chain_chars": MAX_CHAIN_CHARS,
                   "propose": {"label": 200, "words": 5000,
                               "reason": 1000, "detail": 2000,
                               "goals": "8 x 200",
                               "max_pending_per_guest":
                                   MAX_PENDING_PER_GUEST,
                               "max_pending_total":
                                   MAX_PENDING_TOTAL}},
        "registry_summary": {
            "dells": len(rows),
            "typed_signatures": len(typed),
            "typed_signature_dells": typed,
            "english_named": sum(1 for r in rows if r["english_named"]),
            "standing_counts": standing_counts,
            "bare_effect_counts": bare_effect_counts,
            "operand_effect_counts": operand_effect_counts,
            "typed_debt_reason_counts": typed_debt_reason_counts,
            "reserved_address_space": "101-999 RESERVED_NOT_ACTIVE (must not execute)",
        },
        "dells": rows,
    }


def parse_chain(text: str, owner: str) -> Dict[str, Any]:
    """Parse only. Owner binding is named in every result: cells/customs
    are owner-bound language, and a parse quoted without its owner is an
    incomplete receipt."""
    base = {
        "owner_binding": owner,
        "note": "Parse is not execute is not product is not proof.",
    }
    if not isinstance(text, str) or not text.strip():
        return {**base, "ok": False, "refusal": {
            "kind": "empty_chain", "reason": "chain text is empty"}}
    if len(text) > MAX_CHAIN_CHARS:
        return {**base, "ok": False, "refusal": {
            "kind": "chain_too_large",
            "reason": f"chain exceeds {MAX_CHAIN_CHARS} chars; refused whole, never truncated"}}
    seed = parse_seed(text)
    if not seed.ok:
        return {**base, "ok": False, "refusal": {
            "kind": "parse_refusal", "reason": seed.error, "raw": text}}
    atoms = []
    for atom in seed.atoms:
        standing = execution_standing(atom.dell)
        atoms.append({
            "dell": atom.dell,
            "term": atom.term,
            "resolved_term": atom.resolved_term,
            "label": atom.label,
            "args": dict(atom.args),
            "origin": atom.origin,
            "execution_standing": standing["standing"],
            "bare_effect": standing.get("bare_effect", ""),
        })
    return {
        **base,
        "ok": True,
        "atoms": atoms,
        "flows": list(seed.flows),
        "label": seed.label,
        "as_mandel": seed.as_mandel(),
        "as_english": seed.as_english(),
    }


KNOWLEDGE_STAGES = [
    ("STORED", "Recorded. Storage grants no permission to influence anything."),
    ("ELIGIBLE", "Passed the positive-evidence hard gates: confirmed, on-plane, revision-active, participation-active, dependency-valid. Scoring and explicit choice never bypass."),
    ("SELECTED", "Chosen for a context from the eligible set only. No match is scoped-empty, never a fallback."),
    ("ROUTABLE", "Addressable into a chain/context under its labels."),
    ("USED", "Actually consumed by an execution, receipted."),
    ("OBSERVED", "An outcome was observed and recorded. Outcome is not truth."),
    ("LEARNED", "Passed DuoBeta's separate gated lifecycle (>=3 distinct outcomes, deterministic gate, human switches). Influence is bounded advisory reordering of already-eligible candidates; never truth, never eligibility."),
]


def knowledge_explain(knowledge_id: Optional[str] = None) -> Dict[str, Any]:
    """The seven-state chain. U1 binds no live program, so an item's
    current state is UNKNOWN here — labeled, never guessed."""
    return {
        "ok": True,
        "stages": [{"stage": name, "meaning": meaning}
                   for name, meaning in KNOWLEDGE_STAGES],
        "law": "Stages never collapse; each transition has its own gate.",
        "knowledge_id": knowledge_id,
        "current_state": "UNKNOWN",
        "current_state_reason": (
            "U1 read surface binds no live program; per-item state is "
            "not established here and is never inferred."),
    }


# ---------------------------------------------------------------------------
# U0 adapter-declaration validator (design section 1.1).
# Falsification contract: a declaration carrying an authority field, a
# capability serving no Dell, or a missing recovery declaration must be
# REJECTED. A valid declaration round-trips byte-stable under canonical JSON.
# ---------------------------------------------------------------------------

_DECL_TOP_KEYS = frozenset({
    "adapter_id", "version", "class", "provider", "capabilities",
    "credentials", "receipts",
})
_CAP_KEYS = frozenset({
    "name", "serves_dells", "commit_class", "permissions", "inputs",
    "outputs", "side_effects", "verification", "failure", "recovery",
    "bounds",
})
_PERMISSION_REQUIRES = frozenset({
    "owner_approval_per_action", "standing_rule", "read_only",
})
# A15-07 remainder (Tranche 14): the declaration is the published
# contract for a door, so its bounds and enumerations must be sane
# at the schema door. Nonsense that validated before -- negative or
# NaN timeouts, teleport side effects, duplicate capabilities,
# max_per_session="lots", receipts with no fields, verification by
# the app's say-so -- publishes a contract no driver can honor.
# Vocabularies are closed: a new side effect / recovery kind is a
# deliberate schema extension here, never a free-text invention in
# one declaration.
_SIDE_EFFECTS = frozenset({
    "none", "read_only", "external_read", "state_write",
    "external_write", "external_send", "deletion",
    "financial_transaction", "irreversible",
})
# external_read may combine with acting effects (read+send is
# coherent); none/read_only may not.
_NON_ACTING_EFFECTS = frozenset({"none", "read_only"})
_RECOVERY_KINDS = frozenset({
    "rollback", "compensation", "none_irreversible",
    "none_needed_read_only",
})
# Verification is never the app's say-so alone (design 1.1): methods
# naming self-report refuse by name; any other method must still
# state how, in words a checker can falsify.
_SAY_SO_METHODS = frozenset({
    "app_say_so", "say_so", "self_report", "self_attested", "trust",
    "none", "asserted",
})
_RECEIPT_MIN_FIELDS = frozenset({"adapter_id", "capability", "outcome"})
_MAX_TIMEOUT_S = 3600
_MAX_PAYLOAD_CHARS = 100_000_000
_IDENT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")
_SNAKE_RE = re.compile(r"^[a-z][a-z0-9_]{0,63}$")


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False)


def _closed_schema_ok(schema: Any) -> bool:
    return (isinstance(schema, dict)
            and schema.get("type") == "object"
            and schema.get("additionalProperties") is False)


def _str_list_ok(value: Any) -> bool:
    return (isinstance(value, list) and bool(value)
            and all(isinstance(v, str) and v.strip() for v in value)
            and len(set(value)) == len(value))


def validate_adapter_declaration(decl: Any) -> Dict[str, Any]:
    errors: List[str] = []
    if not isinstance(decl, dict):
        return {"ok": False, "errors": ["declaration must be an object"]}

    # Authority fields anywhere — except the structural top-level
    # `credentials` declaration (held_by/never_in), which names where
    # credentials may never go and carries no credential value.
    probe = {k: v for k, v in decl.items() if k != "credentials"}
    for hit in find_authority_fields(probe):
        errors.append(f"authority_field_rejected: {hit}")

    keys = set(decl.keys())
    if keys != set(_DECL_TOP_KEYS):
        errors.append(
            f"top_level_fields: expected {sorted(_DECL_TOP_KEYS)}, "
            f"got {sorted(keys, key=str)}")
    if not isinstance(decl.get("adapter_id"), str) \
            or not _IDENT_RE.match(decl.get("adapter_id") or ""):
        errors.append(
            "adapter_id: identifier required "
            "([A-Za-z0-9][A-Za-z0-9_.-]{0,127}, no whitespace)")
    if not isinstance(decl.get("version"), str) \
            or not re.match(r"^[A-Za-z0-9][A-Za-z0-9_.+-]{0,127}$",
                            decl.get("version") or ""):
        errors.append(
            "version: identifier required "
            "([A-Za-z0-9][A-Za-z0-9_.+-]{0,127}, no whitespace)")
    cls = decl.get("class")
    if not isinstance(cls, int) or isinstance(cls, bool) \
            or cls not in (1, 2, 3, 4):
        errors.append("class: must be 1, 2, 3, or 4")
    elif cls == 4:
        errors.append(
            "class_4_closed: Mandellamatrix does not connect to closed / "
            "terms-forbidding apps; the chain governs around it")

    provider = decl.get("provider")
    if not isinstance(provider, dict) \
            or set(provider.keys()) != {
                "name", "kind", "license", "terms_checked"} \
            or not isinstance(provider.get("name"), str) \
            or not provider.get("name", "").strip() \
            or provider.get("kind") not in (
                "mcp", "api", "library", "gui-profile") \
            or not isinstance(provider.get("license"), str) \
            or not provider.get("license", "").strip():
        errors.append(
            "provider: exactly name, kind "
            "(mcp|api|library|gui-profile), license, and "
            "terms_checked are required, as non-empty strings")
    else:
        try:
            date.fromisoformat(provider.get("terms_checked") or "")
        except (TypeError, ValueError):
            errors.append(
                "provider.terms_checked: ISO date (YYYY-MM-DD) "
                "required; 'recently' is not a terms check")

    creds = decl.get("credentials")
    if not isinstance(creds, dict) \
            or set(creds.keys()) != {"held_by", "never_in"} \
            or creds.get("held_by") != "trusted_adapter_only" \
            or not _str_list_ok(creds.get("never_in")) \
            or "receipts" not in (creds.get("never_in") or []):
        errors.append(
            "credentials: exactly held_by=trusted_adapter_only and "
            "never_in (unique names including receipts) are required")

    receipts = decl.get("receipts")
    if not isinstance(receipts, dict) \
            or set(receipts.keys()) != {"every_call", "fields"} \
            or receipts.get("every_call") is not True \
            or not _str_list_ok(receipts.get("fields")) \
            or not _RECEIPT_MIN_FIELDS.issubset(
                set(receipts.get("fields") or [])):
        errors.append(
            "receipts: exactly every_call=true and fields (unique "
            "names including adapter_id, capability, outcome) are "
            "required; a receipt naming none of these is not a "
            "receipt")

    caps = decl.get("capabilities")
    if not isinstance(caps, list) or not caps:
        errors.append("capabilities: non-empty list required")
        caps = []
    seen_names = set()
    for i, cap in enumerate(caps):
        where = f"capabilities[{i}]"
        if not isinstance(cap, dict):
            errors.append(f"{where}: object required")
            continue
        if set(cap.keys()) != set(_CAP_KEYS):
            errors.append(
                f"{where}: fields must be exactly {sorted(_CAP_KEYS)}")
        name = cap.get("name")
        if not isinstance(name, str) or not _SNAKE_RE.match(name or ""):
            errors.append(
                f"{where}.name: snake_case identifier required")
        elif name in seen_names:
            errors.append(
                f"{where}.name: duplicate capability {name!r}; one "
                "name, one door")
        else:
            seen_names.add(name)
        serves = cap.get("serves_dells")
        if not isinstance(serves, list) or not serves:
            errors.append(
                f"{where}.serves_dells: a capability serving no Dell "
                "is a side door; registration refused")
        elif any(not isinstance(d, int) or isinstance(d, bool)
                 or d not in DELLS for d in serves) \
                or len(set(serves)) != len(serves):
            errors.append(
                f"{where}.serves_dells: every entry must be a "
                "registered Dell (0-100), listed once")
        if not isinstance(cap.get("commit_class"), bool):
            errors.append(f"{where}.commit_class: boolean required")
        perms = cap.get("permissions")
        # Tranche 25: isinstance(str) before frozenset membership --
        # requires=[] (JSON-representable) crashed raw TypeError
        # unhashable instead of refusing named (Adaeze HOLD #580).
        if not isinstance(perms, dict) \
                or not isinstance(perms.get("requires"), str) \
                or perms.get("requires") not in _PERMISSION_REQUIRES \
                or not set(perms.keys()).issubset(
                    {"requires", "grant_scope", "max_per_session"}):
            errors.append(
                f"{where}.permissions: requires must be one of "
                f"{sorted(_PERMISSION_REQUIRES)} and fields only "
                "requires/grant_scope/max_per_session")
        else:
            if "grant_scope" in perms and (
                    not isinstance(perms["grant_scope"], str)
                    or not perms["grant_scope"].strip()):
                errors.append(
                    f"{where}.permissions.grant_scope: non-empty "
                    "string required")
            if "max_per_session" in perms and (
                    not isinstance(perms["max_per_session"], int)
                    or isinstance(perms["max_per_session"], bool)
                    or perms["max_per_session"] <= 0):
                errors.append(
                    f"{where}.permissions.max_per_session: positive "
                    "integer required")
        for io in ("inputs", "outputs"):
            schema = cap.get(io)
            if not _closed_schema_ok(schema) \
                    or not set(schema.keys()).issubset(
                        {"type", "required", "additionalProperties",
                         "properties"}) \
                    or ("required" in schema
                        and not _str_list_ok(schema["required"])) \
                    or ("properties" in schema and not isinstance(
                        schema["properties"], dict)):
                errors.append(
                    f"{where}.{io}: closed schema required "
                    "(type=object, additionalProperties=false, "
                    "required a list of unique field names)")
        effects = cap.get("side_effects")
        if not _str_list_ok(effects) \
                or not set(effects or []).issubset(_SIDE_EFFECTS):
            errors.append(
                f"{where}.side_effects: non-empty unique list from "
                f"{sorted(_SIDE_EFFECTS)} required; an unenumerated "
                "effect is an ungoverned one")
        elif set(effects) & _NON_ACTING_EFFECTS \
                and not set(effects).issubset(_NON_ACTING_EFFECTS):
            errors.append(
                f"{where}.side_effects: read_only/none cannot be "
                "combined with acting effects; the declaration "
                "contradicts itself")
        elif "irreversible" in effects \
                and cap.get("commit_class") is not True:
            errors.append(
                f"{where}.side_effects: irreversible effects are "
                "Commit-class; commit_class=true required")
        ver = cap.get("verification")
        if not isinstance(ver, dict) \
                or set(ver.keys()) != {"method", "how"} \
                or not isinstance(ver.get("method"), str) \
                or not _SNAKE_RE.match(ver.get("method") or "") \
                or ver.get("method") in _SAY_SO_METHODS \
                or not isinstance(ver.get("how"), str) \
                or not ver.get("how", "").strip():
            errors.append(
                f"{where}.verification: method and how required; "
                "never the app's say-so alone")
        fail = cap.get("failure")
        if not isinstance(fail, dict) \
                or set(fail.keys()) != {"modes", "state_left_behind"} \
                or not _str_list_ok(fail.get("modes")) \
                or not isinstance(fail.get("state_left_behind"), str) \
                or not fail.get("state_left_behind", "").strip():
            errors.append(
                f"{where}.failure: modes (unique names) and "
                "state_left_behind required "
                "(unknown is a first-class state)")
        rec = cap.get("recovery")
        if not isinstance(rec, dict) \
                or not set(rec.keys()).issubset(
                    {"kind", "compensation"}) \
                or not isinstance(rec.get("kind"), str) \
                or rec.get("kind") not in _RECOVERY_KINDS \
                or ("compensation" in rec and (
                    not isinstance(rec["compensation"], str)
                    or not rec["compensation"].strip())):
            errors.append(
                f"{where}.recovery: kind must be one of "
                f"{sorted(_RECOVERY_KINDS)} (rollback, compensation, "
                "or honest none_irreversible)")
        bounds = cap.get("bounds")
        if not isinstance(bounds, dict) \
                or set(bounds.keys()) != {
                    "timeout_s", "max_payload_chars"}:
            errors.append(
                f"{where}.bounds: exactly timeout_s and "
                "max_payload_chars required")
        else:
            timeout = bounds["timeout_s"]
            if not isinstance(timeout, (int, float)) \
                    or isinstance(timeout, bool) \
                    or not math.isfinite(timeout) \
                    or timeout <= 0 or timeout > _MAX_TIMEOUT_S:
                errors.append(
                    f"{where}.bounds.timeout_s: finite number in "
                    f"(0, {_MAX_TIMEOUT_S}] required")
            payload = bounds["max_payload_chars"]
            if not isinstance(payload, int) \
                    or isinstance(payload, bool) \
                    or payload <= 0 or payload > _MAX_PAYLOAD_CHARS:
                errors.append(
                    f"{where}.bounds.max_payload_chars: integer in "
                    f"[1, {_MAX_PAYLOAD_CHARS}] required")

    return {"ok": not errors, "errors": errors,
            "schema": DECLARATION_SCHEMA}
