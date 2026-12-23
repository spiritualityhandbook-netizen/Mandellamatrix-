#!/usr/bin/env python3
"""U7 — computer-use door: honest standing + typed refusals.

Design authority: universal dock design section 6 (U7: one generic
computer-use adapter + one app profile, mandatory Show-before-Commit;
falsification: Commit without Show receipt fails, screen-state
verification for an irreversible act without a human gate fails) and
the U7/Simulate design sequence (S2 Show, S3 Commit).

Reality this surface publishes, derived — never asserted:

- No live Class-3 driver exists. The adapter registry binds exactly
  one driver (filesystem read-only, Class 1); a Class-3/gui-profile
  declaration is refused at registration (no_live_driver /
  declaration_driver_mismatch, form/dock/adapters.py). Standing here
  is derived from the host-supplied registry listing, so the day a
  real Class-3 driver registers, this surface says so without an
  edit — and until then it cannot dress a declaration up as a door.
- Show and Commit are NOT built: no screen capture, no input
  injection surface exists anywhere in this module. request_gui_act
  is the typed refusal surface a caller meets instead of a fake GUI:
  Commit without a Show receipt for the exact plan hash refuses
  show_before_commit_required; everything else refuses
  no_live_driver. Irreversible acts additionally name the human
  gate screen-state verification can never replace.
- Simulate stays withheld. Its standing is read from the manifest
  authority (planned_not_exposed), not restated here: the executor's
  Simulate needs a materialized Program and isolated-copy
  zero-live-footprint proof does not exist in-process.
- Guest listing law (U3/U7): U7 tools are listed to guests only
  when an adapter is registered AND grant-bound. Neither holds, so
  this door is host-side only (library facade verb), never a guest
  tool on MCP/HTTP/A2A dispatch.
- Confirm / grant / learn are never exposed here, at any tier.

This module holds no store and mutates nothing; sources are the
manifest builder and a host-supplied adapter listing value.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from .manifest import (build_manifest, find_authority_fields,
                       validate_adapter_declaration)

DOOR_SCHEMA = "dellmatrix.computer-use-door/1"

# The acts U7 will one day serve. Anything else — including the
# sovereign steps — is not an act this door names.
GUI_ACTS = ("show", "commit")

# Closed plan schema for a refusal-surface request. A plan is data
# describing intent; it confers nothing and executes nothing.
_PLAN_KEYS = frozenset({"target", "show_receipt_ref", "irreversible"})

_COMMIT_REQUIRES = [
    "show_receipt_for_exact_plan_hash",
    "owner_grant_naming_adapter_profile_act_class",
    "in_flight_revocation_check",
    "compensation_or_irreversible_effect_receipt",
    "human_gate_per_irreversible_act",
]
_SHOW_REQUIRES = [
    "registered_class3_adapter_with_live_driver",
    "host_bound_app_profile",
    "capture_and_predicted_dispositions_receipt",
    "zero_input_injection",
]


def _refusal(kind: str, reason: str, **extra: Any) -> Dict[str, Any]:
    return {"ok": False,
            "refusal": {"kind": kind, "reason": reason},
            "input_injected": False, "mutated": False,
            "authority": "none_read_only",
            "confirm": "never_exposed", **extra}


def _simulate_standing(owner: str) -> Dict[str, Any]:
    """Derived from the manifest authority, never restated: if the
    manifest stops withholding Simulate, this surface follows it."""
    planned = build_manifest(owner)["planned_not_exposed"]
    if "dellmatrix_simulate_chain" in planned:
        return {"standing": "withheld",
                "reason": planned["dellmatrix_simulate_chain"],
                "requires": "isolated-copy zero-live-footprint proof"}
    return {"standing": "not_in_planned_not_exposed",
            "reason": ("manifest no longer lists Simulate as "
                       "planned; its live surface, if any, is the "
                       "manifest's to name, not this door's")}


def computer_use_door(owner: str,
                      adapter_listing: Optional[Dict[str, Any]] = None
                      ) -> Dict[str, Any]:
    """Read-only U7 standing for one owner.

    ``adapter_listing`` is the host's AdapterRegistry.list_adapters()
    value (or None when no registry is bound). A foreign-owner
    listing refuses whole; an unreadable listing is named, never
    read as empty-and-therefore-safe; malformed rows are counted.
    """
    if not isinstance(owner, str) or not owner:
        return _refusal("invalid_argument", "owner required")
    rows: List[Dict[str, Any]] = []
    malformed = 0
    listing_state = "no_registry_bound"
    if adapter_listing is not None:
        if not isinstance(adapter_listing, dict):
            return _refusal("invalid_argument",
                            "adapter_listing must be an object")
        if adapter_listing.get("ok") is not True:
            listing_state = "listing_unreadable"
        elif adapter_listing.get("owner_binding") != owner:
            return _refusal(
                "foreign_owner_listing",
                "adapter listing is bound to another owner; "
                "refused whole, nothing shown as this owner's door")
        elif adapter_listing.get("adapters") is not None \
                and not isinstance(adapter_listing.get("adapters"),
                                   list):
            # Tranche 25: host-malformed adapters (e.g. 42) refuses
            # typed, never raises iterating a non-list (Adaeze
            # HOLD #583).
            return _refusal(
                "invalid_argument",
                "adapter_listing.adapters must be a list")
        else:
            listing_state = "listed"
            for row in adapter_listing.get("adapters") or []:
                if not isinstance(row, dict) \
                        or not isinstance(row.get("adapter_id"), str) \
                        or row.get("class") not in (1, 2, 3, 4):
                    malformed += 1
                    continue
                rows.append(row)
    class3 = [r for r in rows if r["class"] == 3]
    live = [r for r in class3
            if r.get("live_driver") is True
            and r.get("status") not in
            (None, "unavailable_no_live_driver")]
    if listing_state == "listing_unreadable":
        standing = "listing_unreadable"
    elif live:
        # A live driver alone still builds neither Show nor Commit.
        standing = "live_driver_present_show_commit_not_built"
    else:
        standing = "no_live_driver"
    return {
        "ok": True,
        "schema": DOOR_SCHEMA,
        "owner_binding": owner,
        "standing": standing,
        "listing_state": listing_state,
        "registered_adapters": len(rows),
        "malformed_rows": malformed,
        "class3_adapters": [
            {"adapter_id": r["adapter_id"],
             "version": r.get("version"),
             "status": r.get("status"),
             "live_driver": r.get("live_driver") is True}
            for r in class3],
        "live_class3_adapters": [r["adapter_id"] for r in live],
        "show": {"exposed": False, "requires": list(_SHOW_REQUIRES),
                 "input_injection": "none_exists"},
        "commit": {"exposed": False,
                   "requires": list(_COMMIT_REQUIRES),
                   "input_injection": "none_exists"},
        "simulate": _simulate_standing(owner),
        "guest_listing": "not_listed",
        "guest_listing_law": (
            "U7 tools list to guests only when an adapter is "
            "registered and grant-bound; neither holds, so this "
            "door is host-side only"),
        "authority": "none_read_only",
        "confirm": "never_exposed",
        "grant": "never_exposed",
        "learn": "never_exposed",
    }


def request_gui_act(owner: str, act: Any,
                    plan: Optional[Dict[str, Any]] = None,
                    adapter_listing: Optional[Dict[str, Any]] = None
                    ) -> Dict[str, Any]:
    """Typed refusal surface for Show/Commit. Executes nothing,
    injects nothing, mutates nothing — every path refuses typed
    until a live driver, an app profile, and the S2/S3 receipts
    exist. Commit-without-Show is refused on that law first, so
    the falsification the design names is the refusal a caller
    actually meets."""
    if not isinstance(owner, str) or not owner:
        return _refusal("invalid_argument", "owner required")
    if act not in GUI_ACTS:
        return _refusal(
            "invalid_act",
            f"act must be one of {list(GUI_ACTS)}; confirm, grant "
            "and learn are human-sovereign and are not GUI acts")
    plan = {} if plan is None else plan
    if not isinstance(plan, dict):
        return _refusal("invalid_argument", "plan must be an object")
    authority_hits = find_authority_fields(plan)
    if authority_hits:
        return _refusal(
            "authority_field_rejected",
            "plan carries authority-shaped fields: "
            + ", ".join(authority_hits))
    if any(not isinstance(k, str) for k in plan.keys()):
        # Tranche 25: mixed-type plan keys crashed sorted(extra)
        # raw TypeError; the closed plan schema names string fields.
        return _refusal(
            "invalid_argument",
            "plan fields must be strings; the plan schema is closed")
    extra = set(plan.keys()) - _PLAN_KEYS
    if extra:
        return _refusal(
            "invalid_argument",
            f"plan carries undeclared fields {sorted(extra)}; "
            "the plan schema is closed")
    if act == "commit" and not plan.get("show_receipt_ref"):
        return _refusal(
            "show_before_commit_required",
            "Commit requires a Show receipt for this exact plan "
            "hash; none was presented, and no Show surface exists "
            "yet to issue one")
    door = computer_use_door(owner, adapter_listing)
    if not door["ok"]:
        return door
    gate = ("; this act is marked irreversible, so a human_gate "
            "per act is additionally required — screen-state "
            "verification alone never suffices"
            if plan.get("irreversible") is True else "")
    if door["standing"] == "live_driver_present_show_commit_not_built":
        return _refusal(
            "show_commit_not_built",
            f"{act} cannot run: a live Class-3 driver is "
            f"registered, but Show/Commit receipts, the app "
            f"profile, and grant binding are not built{gate}",
            door_standing=door["standing"])
    return _refusal(
        "no_live_driver",
        f"{act} cannot run: computer-use door standing is "
        f"{door['standing']} (no registered Class-3 adapter with "
        f"a live driver, no host-bound app profile){gate}",
        door_standing=door["standing"])


def preflight_door_declaration(decl: Any) -> Dict[str, Any]:
    """Host preflight for a future Class-3 profile declaration:
    U0 schema validation plus the binding reality. Schema-valid is
    never registrable — the registry's declaration/driver binding
    is the authority, and today only the Class-1 filesystem driver
    binds, so a Class-3 declaration refuses at registration."""
    verdict = validate_adapter_declaration(decl)
    errors = list(verdict.get("errors") or [])
    cls = decl.get("class") if isinstance(decl, dict) else None
    if cls != 3 and not any("class_4_closed" in e for e in errors):
        errors.append(
            f"not_class_3: a computer-use door declaration is "
            f"Class 3 (gui-profile); got class {cls!r}")
    return {
        "ok": not errors,
        "adapter_id": decl.get("adapter_id")
        if isinstance(decl, dict) else None,
        "class": cls,
        "errors": errors,
        "live_driver": False,
        "registrable": False,
        "binding": (
            "no_live_driver: registry binding is the authority "
            "(form/dock/adapters.py); only filesystem.readonly "
            "(Class 1) binds today, Class-3 declarations refuse "
            "at registration until a real driver exists"),
        "authority": "none_read_only",
        "confirm": "never_exposed",
    }
