#!/usr/bin/env python3
"""U6 — A2A agent card + task reception (discovery + PENDING only).

Design authority: universal dock design section 4, 6 (U6), 8.

The agent card is GENERATED from the capability manifest, never
hand-maintained beside it: skills are exactly the manifest's
tools_exposed with their tiers, and the never tier is named in the
card so a peer cannot misunderstand its position. Card generation
grants nothing.

Reception law (Exchange): an incoming A2A task is testimony, not
instruction. Transport is not trust. It lands as exactly one
PENDING Nursery proposal under the receiver's gate, origin-stamped
with the host-established peer session; peer receipts are counted,
never scored into trust. There is no remote execution: a task
asking to execute/confirm/grant/learn is refused by name, and the
task lifecycle maps onto existing states, inventing none:
submitted -> PENDING proposal; rejected -> structured refusal;
completed/working do not exist on this surface (no execute tier),
and the card says so.
"""
from __future__ import annotations

import json
from typing import Any, Dict, Optional

from .common import dock_refusal as _refusal
from .manifest import LAW, NEVER_TOOLS, find_authority_fields
from .session import MAX_LABEL_CHARS, MAX_REASON_CHARS, MAX_WORDS_CHARS

CARD_SCHEMA = "dellmatrix.a2a-agent-card/1"

# Existing states only. working/completed belong to the grant-gated
# execute tier (U3, not exposed); they are named as absent, never
# simulated.
TASK_LIFECYCLE = {
    "submitted": "PENDING Nursery proposal under the receiver's gate",
    "rejected": "structured refusal with reason; nothing landed",
    "working": "not offered: grant-gated execute tier (U3) is not "
               "exposed on this surface",
    "completed": "not offered: no remote execution; a peer task "
                 "never completes here, it awaits the owner's "
                 "sovereign review as PENDING",
}

_TASK_KEYS = {"id", "skill", "message", "label", "reason"}
_MESSAGE_KEYS = {"role", "parts", "text"}


def build_agent_card(manifest: Dict[str, Any],
                     url: str = "http://127.0.0.1/a2a"
                     ) -> Dict[str, Any]:
    """Generate the A2A card from a capability manifest. Skills and
    tiers are copied, never re-decided; if the manifest changes,
    the card changes with it or the parity test fails."""
    # A15-09: skills are copied from the manifest, and each names
    # whether A2A reception can invoke it. Reception files exactly
    # one PENDING proposal, so only dellmatrix_propose is invocable
    # via A2A; read/adapter/execute skills are discovery information
    # for the MCP/HTTP surfaces, never peer-invocable here.
    skills = [{
        "id": t["name"], "tier": t["tier"],
        "name": t["name"],
        "description": (
            "File one PENDING Nursery proposal as testimony; "
            "confirmation is human-sovereign."
            if t["name"] == "dellmatrix_propose" else
            f"{t['tier']}-tier dock tool on the MCP/HTTP surfaces; "
            "not invocable via A2A reception."),
        "tags": [t["tier"], "dellmatrix-dock"],
        "invocable_via_a2a": t["name"] == "dellmatrix_propose",
    } for t in manifest.get("tools_exposed", [])]
    # U3d: execute skill appears only on an owner-bound grant
    # manifest; peer reception stays PENDING-only regardless. The
    # description and lifecycle must agree with the skills listed
    # (A15-09): an execute manifest must not claim execution is
    # not offered, and a peer card must not imply it is.
    has_execute = any(s["tier"] == "execute" for s in skills)
    if has_execute:
        description = (
            "Governed Mandell dock: read the registry, propose into "
            "the Nursery (PENDING only). This manifest is bound to "
            "an owner grant execute session; execution is "
            "owner-only under that grant and is never available "
            "to A2A peers, whose tasks land PENDING. Confirmation, "
            "grants, and learning are human-sovereign and are not "
            "offered.")
        lifecycle = {
            "submitted": TASK_LIFECYCLE["submitted"],
            "rejected": TASK_LIFECYCLE["rejected"],
            "working": "owner-bound grant execute session only; "
                       "a peer task never works here, it awaits "
                       "the owner's sovereign review as PENDING",
            "completed": "owner-bound grant execute session only; "
                         "no peer task completes here",
        }
    else:
        description = (
            "Governed Mandell dock: read the registry, propose into "
            "the Nursery (PENDING only). Confirmation, grants, "
            "learning, and execution are human-sovereign or later "
            "circuits and are not offered.")
        lifecycle = dict(TASK_LIFECYCLE)
    return {
        "schema": CARD_SCHEMA,
        "name": "Mandellamatrix Dock",
        "description": description,
        "url": url,
        "version": "0.1.0-u6",
        "capabilities": {"streaming": False,
                         "pushNotifications": False,
                         "stateTransitionHistory": False},
        # R02 adapt: spec-shaped discovery fields beside the
        # Mandellamatrix dialect fields (schema/law/never_tier), which
        # stay because they carry law the spec shape cannot.
        "defaultInputModes": ["text/plain"],
        "defaultOutputModes": ["text/plain"],
        "securitySchemes": {"bearer": {
            "type": "http", "scheme": "bearer",
            "description": "Owner-issued scoped token; default "
                           "deny, revocable, expiring. Confirm/"
                           "grant/learn scopes do not exist."}},
        "skills": skills,
        "never_offered": list(manifest.get("never_offered",
                                           NEVER_TOOLS)),
        "never_tier": {
            "tier": "never",
            "meaning": manifest.get("tiers", {}).get("never", {})
                       .get("meaning", ""),
            "human_sovereign": ["confirm", "grant", "learning_gate",
                                "commit_irreversible", "set_owner"],
        },
        "planned_not_exposed": dict(
            manifest.get("planned_not_exposed", {})),
        "security": [{"scheme": "bearer", "issued_by": "owner",
                      "scopes": (["read", "propose", "execute"]
                                 if has_execute
                                 else ["read", "propose"]),
                      "default": "deny", "revocable": True,
                      "expiring": True}],
        "law": {"proposals_land": "PENDING",
                "model_output_is": "data",
                "transport_is_not_trust": True,
                "peer_receipts": "counted, never scored",
                "lines": LAW},
        "task_lifecycle": lifecycle,
        "owner_binding": manifest.get("owner_binding"),
        "generated_from": manifest.get("schema"),
    }


def _task_text(task: Dict[str, Any]) -> Optional[str]:
    message = task.get("message")
    if isinstance(message, dict):
        if isinstance(message.get("text"), str):
            return message["text"]
        parts = message.get("parts")
        if isinstance(parts, list):
            texts = [p.get("text") for p in parts
                     if isinstance(p, dict)
                     and isinstance(p.get("text"), str)]
            if texts:
                return "\n".join(texts)
    return None


def receive_task(dock: Any, task: Any) -> Dict[str, Any]:
    """File one incoming A2A task as testimony: exactly one PENDING
    proposal, or a structured refusal with zero mutation.

    `dock` is a DellMatrixDock facade (or GuestDock) whose guest
    binding was host-established (token issuance record over HTTP).
    A read-scope dock refuses: reception is propose-tier."""
    if not isinstance(task, dict):
        return _refusal("invalid_task", "task must be an object")
    hits = find_authority_fields(task)
    if hits:
        return _refusal(
            "authority_field_rejected",
            "Incoming task carries authority-shaped fields; a peer "
            "task is testimony, never instruction, and sovereign "
            "steps are not peer fields.", fields=hits)
    unknown = sorted(set(task.keys()) - _TASK_KEYS)
    if unknown:
        return _refusal("unknown_field",
                        f"closed task schema; unknown: {unknown}")
    skill = task.get("skill")
    if skill is not None:
        if not isinstance(skill, str):
            return _refusal("invalid_task", "skill must be a string")
        if skill in NEVER_TOOLS or skill.replace("dellmatrix_", "") \
                in ("confirm", "approve", "issue_grant",
                    "apply_learning", "set_owner", "execute",
                    "execute_chain"):
            return _refusal(
                "human_sovereign_not_offered",
                f"skill '{skill}' is human-sovereign or "
                "grant-gated execute; not offered to peers at any "
                "tier. File testimony as a proposal instead.",
                task_state="rejected")
    message = task.get("message")
    if isinstance(message, dict):
        unknown_msg = sorted(set(message.keys()) - _MESSAGE_KEYS)
        if unknown_msg:
            return _refusal("unknown_field",
                            "closed message schema; unknown: "
                            f"{unknown_msg}")
    text = _task_text(task)
    if not text or not text.strip():
        return _refusal("invalid_task",
                        "task message text is required")
    task_id = task.get("id")
    if task_id is not None and (not isinstance(task_id, str)
                                or len(task_id) > 128
                                or "\n" in task_id
                                or "\r" in task_id):
        return _refusal(
            "invalid_task",
            "task id must be a string of at most 128 chars "
            "without newlines (it is stamped into the proposal "
            "header and is the idempotency key)")
    label = task.get("label") or (
        "a2a task" + (f" {task_id}" if task_id else ""))
    reason = task.get("reason") or (
        "Incoming A2A task received as testimony; transport is "
        "not trust; owner review required.")
    if not isinstance(label, str) or not isinstance(reason, str):
        return _refusal("invalid_task",
                        "label and reason must be strings")
    header = (f"A2A task testimony (id={task_id or 'unnamed'}, "
              f"skill={skill or 'unspecified'}). Received, not "
              "trusted; peer receipts counted, never scored.\n---\n")
    words = header + text
    if len(words) > MAX_WORDS_CHARS \
            or len(label) > MAX_LABEL_CHARS \
            or len(reason) > MAX_REASON_CHARS:
        return _refusal(
            "bound_exceeded",
            "Task exceeds Nursery bounds; refused whole, never "
            "truncated, nothing landed.")
    call = getattr(dock, "call_tool", None)
    if call is None:
        return _refusal("invalid_dock",
                        "reception needs a dock facade/session")
    if task_id and getattr(dock, "guest", None):
        # R14 idempotency: the task id is the peer's idempotency
        # key, scoped to this guest's own proposals (guest-scoped
        # nursery_list; a read surface never reaches this check).
        # Exact replay falls through to duplicate suppression; the
        # same id carrying different testimony is a conflict and
        # files nothing — a retry must not become a second
        # proposal, and a reused id must not silently replace one.
        listed = call("dellmatrix_nursery_list", {})
        if listed.get("ok"):
            prefix = f"A2A task testimony (id={task_id},"
            for existing in listed.get("proposals", []):
                if not isinstance(existing, dict):
                    continue
                prior_words = str(existing.get("words", ""))
                if prior_words.startswith(prefix) \
                        and prior_words != words.strip():
                    conflict = _refusal(
                        "idempotency_conflict",
                        f"A2A task id {task_id!r} already filed "
                        "different testimony under this guest; "
                        "refused whole, nothing landed. Reuse "
                        "the id only for an exact replay, or "
                        "file under a new id.",
                        a2a_task_id=task_id,
                        existing_pid=existing.get("id"),
                        existing_status=existing.get("status"))
                    conflict["task_state"] = "rejected"
                    return conflict
    outcome = call("dellmatrix_propose",
                   {"label": label, "words": words,
                    "reason": reason})
    if not outcome.get("ok"):
        outcome = dict(outcome)
        outcome["task_state"] = "rejected"
        return outcome
    return {
        "ok": True,
        "task_state": "submitted",
        "maps_to": TASK_LIFECYCLE["submitted"],
        "created": outcome.get("created"),
        "disposition": outcome.get("disposition", "pending_filed"),
        "pid": outcome.get("pid"),
        "status": outcome.get("status"),
        "origin": outcome.get("origin"),
        "a2a_task_id": task_id,
        "trust": "not_scored",
        "note": "Exactly one PENDING proposal under the "
                "receiver's gate (duplicate replays are "
                "suppressed and reported). No remote execution "
                "occurred; confirmation is human-sovereign.",
    }
