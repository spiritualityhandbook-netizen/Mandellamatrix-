#!/usr/bin/env python3
"""U3a — persisted execute-grant store (trusted-host acts only).

Director ruling (2026-12-19, U3 design + holds discharge):
- owner-only first: subject must equal the bound owner;
- explicit Dell allowlist required at issuance, no default set
  (positive-evidence law: absence from an exclusion list is not
  permission);
- the grant handle is session-bound by the host, never a tool
  argument (the authority-field wall already rejects grant/grant_id
  in guest input; this store is never reachable from a dock tool);
- attenuation narrows only; revoking an ancestor denies unfinished
  descendants at every check; expiry checked at the boundary.

Storage law mirrors the U4 adapter registry: owner-scoped file beside
owner state, atomic replace with fsync, corrupt bytes refused typed
and untouched, foreign owner refused as collision before any read or
write. Receipts name grants by hash reference + scope summary only —
the handle value never enters receipts, logs, or describe output.
Issuance returns the handle to the trusted host caller exactly once;
that return is the issuance act, not a guest surface.

AcceptancePolicy remains the sole decision authority for grantable
operations: present_to_policy re-presents a live store grant to the
policy as operation "dock.execute" with the scope bound as content.
This store is the issuance record; it does not keep a second grant
checker beside the policy for operation interchangeability — a
dock.execute grant cannot confirm or rollback, and vice versa
(policy _check_grant denies operation mismatch).
"""
import functools
import hashlib
import json
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

GRANTS_SCHEMA = "dellmatrix.grants/1"
RECEIPT_SCHEMA = "dellmatrix.grant-receipt/1"
OPERATION = "dock.execute"
EXECUTE_TOOLS = frozenset({"execute_chain", "checkpoint", "rollback"})
MAX_GRANT_DEPTH = 8


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat()


def _parse_iso(value: Any) -> Optional[datetime]:
    if not isinstance(value, str) or not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


# R10: one refusal constructor (form.dock.common); the grant
# store's historical wire shape names the text "message", preserved
# explicitly here instead of by a duplicate definition.
from .common import dock_refusal as _dock_refusal
from .common import owner_slug_ok

_refusal = functools.partial(_dock_refusal, message_key="message")


def _record_shape_ok(key: Any, record: Any) -> bool:
    """DOCK-11: nested grant records are validated at load, mirroring
    the issuance shape exactly — a corrupt-but-JSON record refuses
    state_unreadable untouched instead of crashing check/describe
    with a raw KeyError/AttributeError past the typed boundary."""
    if not isinstance(record, dict) or record.get("grant_id") != key:
        return False
    for field in ("grant_id", "issued_by", "subject", "operation",
                  "reason", "issued_at"):
        if not isinstance(record.get(field), str) \
                or not record[field]:
            return False
    if record.get("parent_grant_id") is not None and not isinstance(
            record.get("parent_grant_id"), str):
        return False
    if record.get("revoked_at") is not None and not isinstance(
            record.get("revoked_at"), str):
        return False
    scope = record.get("scope")
    if not isinstance(scope, dict):
        return False
    tools = scope.get("tools")
    if not isinstance(tools, list) or not tools or not all(
            isinstance(t, str) for t in tools):
        return False
    allow = scope.get("dell_allowlist")
    if not isinstance(allow, list) or not allow or not all(
            isinstance(d, int) and not isinstance(d, bool)
            for d in allow):
        return False
    for cap in ("max_chains_per_session", "max_atoms_per_chain"):
        if not isinstance(scope.get(cap), int) \
                or isinstance(scope.get(cap), bool) \
                or scope[cap] < 1:
            return False
    if not isinstance(scope.get("expires_at"), str) \
            or not isinstance(scope.get("single_use"), bool):
        return False
    return True


def grant_ref(grant_id: str) -> str:
    """Non-secret reference for receipts/describe: hash prefix only."""
    return "grt_ref_" + hashlib.sha256(
        grant_id.encode("utf-8")).hexdigest()[:16]


class GrantStore:
    """Owner-bound grant issuance record. Host acts only; no dock
    tool reaches this class (U3a exposes no execute surface)."""

    def __init__(self, owner: str, state_dir: str):
        # DOCK-12: same owner-slug rule as every dock store; the
        # owner is a filename component and must not escape
        # state_dir via traversal shapes.
        if not owner_slug_ok(owner):
            raise ValueError(
                "owner must be a host-established slug "
                "([A-Za-z0-9][A-Za-z0-9_.-]{0,63}, no '..')")
        self.owner = owner
        self.state_dir = os.path.abspath(state_dir)

    # -- persistence (U4 registry law) ----------------------------------
    def _path(self) -> str:
        return os.path.join(self.state_dir, f"grants_{self.owner}.json")

    def _receipts_path(self) -> str:
        return os.path.join(self.state_dir,
                            f"grant_receipts_{self.owner}.jsonl")

    def _load(self) -> Tuple[Optional[Dict[str, Any]], Optional[Dict]]:
        path = self._path()
        if not os.path.exists(path):
            return {"schema": GRANTS_SCHEMA, "owner": self.owner,
                    "grants": {}}, None
        try:
            with open(path, "rb") as fh:
                data = json.loads(fh.read().decode("utf-8"))
        except Exception as exc:
            return None, _refusal(
                "state_unreadable",
                "grant store refused typed; bytes untouched",
                detail=f"{type(exc).__name__}: {exc}")
        if not isinstance(data, dict) \
                or data.get("schema") != GRANTS_SCHEMA \
                or not isinstance(data.get("grants"), dict):
            return None, _refusal(
                "state_unreadable",
                "grant store shape unrecognized; refused, "
                "bytes untouched")
        if data.get("owner") != self.owner:
            return None, _refusal(
                "owner_collision",
                "grant store does not belong to the bound owner; "
                "refused before any read or write")
        if not all(_record_shape_ok(k, v)
                   for k, v in data["grants"].items()):
            return None, _refusal(
                "state_unreadable",
                "grant record shape unrecognized; refused, "
                "bytes untouched")
        return data, None

    def _save(self, data: Dict[str, Any]) -> None:
        # DOCK-10: unique temp + fsync + atomic replace under the
        # store transaction lock (load-modify-save serialized).
        from form.owner_state_lock import write_json_atomic
        write_json_atomic(self._path(), data)

    def _locked(self):
        from form.owner_state_lock import file_transaction_lock
        return file_transaction_lock(self._path())

    def _receipt(self, action: str, record: Dict[str, Any],
                 outcome: str) -> Dict[str, Any]:
        receipt = {
            "schema": RECEIPT_SCHEMA,
            "receipt_id": uuid.uuid4().hex[:16],
            "ts": _iso(_now()),
            "action": action,
            "outcome": outcome,
            "owner_binding": self.owner,
            "grant_ref": grant_ref(record["grant_id"]),
            "operation": OPERATION,
            "scope": {
                "tools": sorted(record["scope"]["tools"]),
                "dell_allowlist": sorted(
                    record["scope"]["dell_allowlist"]),
                "max_chains_per_session":
                    record["scope"]["max_chains_per_session"],
                "max_atoms_per_chain":
                    record["scope"]["max_atoms_per_chain"],
                "expires_at": record["scope"]["expires_at"],
                "single_use": record["scope"]["single_use"],
            },
            "parent_ref": (grant_ref(record["parent_grant_id"])
                           if record.get("parent_grant_id") else None),
            "note": "Receipt proves disposition, never truth. "
                    "Handle value never recorded.",
        }
        os.makedirs(self.state_dir, exist_ok=True)
        with open(self._receipts_path(), "a", encoding="utf-8") as fh:
            fh.write(json.dumps(receipt, sort_keys=True) + "\n")
        return receipt

    # -- validation -------------------------------------------------------
    def _validate_scope(self, *, tools: Any, dell_allowlist: Any,
                        expires_at: Any, max_chains: Any,
                        max_atoms: Any, single_use: Any,
                        reason: Any, subject: Any
                        ) -> Tuple[Optional[Dict[str, Any]],
                                   Optional[Dict]]:
        if subject is not None and subject != self.owner:
            return None, _refusal(
                "subject_not_owner",
                "U3 execute grants are owner-only; subject must "
                "equal the bound owner")
        if not isinstance(reason, str) or not reason.strip():
            return None, _refusal("reason_required",
                                  "grant reason is required")
        if not isinstance(tools, (list, tuple)) or not tools \
                or not set(tools) <= EXECUTE_TOOLS \
                or len(set(tools)) != len(tools):
            return None, _refusal(
                "tools_invalid",
                f"tools must be a non-empty subset of "
                f"{sorted(EXECUTE_TOOLS)}")
        # Q1: explicit allowlist required; absent/empty is a refusal,
        # never a default set.
        if not isinstance(dell_allowlist, (list, tuple)) \
                or not dell_allowlist:
            return None, _refusal(
                "allowlist_required",
                "explicit dell_allowlist required; no default set "
                "exists (positive-evidence law)")
        if any(not isinstance(d, int) or isinstance(d, bool)
               or not (0 <= d <= 100) for d in dell_allowlist) \
                or len(set(dell_allowlist)) != len(dell_allowlist):
            return None, _refusal(
                "allowlist_invalid",
                "dell_allowlist must be unique Dell numbers 0-100")
        expiry = _parse_iso(expires_at)
        if expiry is None:
            return None, _refusal("expiry_invalid",
                                  "expires_at must be ISO8601")
        if expiry <= _now():
            return None, _refusal("expiry_invalid",
                                  "expires_at must be in the future")
        for name, val in (("max_chains_per_session", max_chains),
                          ("max_atoms_per_chain", max_atoms)):
            if not isinstance(val, int) or isinstance(val, bool) \
                    or val < 1:
                return None, _refusal(
                    "caps_invalid", f"{name} must be a positive int")
        if not isinstance(single_use, bool):
            return None, _refusal("scope_invalid",
                                  "single_use must be bool")
        scope = {
            "tools": sorted(tools),
            "dell_allowlist": sorted(dell_allowlist),
            "max_chains_per_session": max_chains,
            "max_atoms_per_chain": max_atoms,
            "expires_at": _iso(expiry),
            "single_use": single_use,
        }
        return scope, None

    def _ancestors(self, data: Dict[str, Any],
                   record: Dict[str, Any]) -> List[Dict[str, Any]]:
        out, seen = [], {record["grant_id"]}
        cur = record.get("parent_grant_id")
        while cur:
            if cur in seen:
                break
            seen.add(cur)
            parent = data["grants"].get(cur)
            if parent is None:
                break
            out.append(parent)
            cur = parent.get("parent_grant_id")
        return out

    # -- host acts ---------------------------------------------------------
    def issue(self, **kwargs: Any) -> Dict[str, Any]:
        with self._locked():
            return self._issue_txn(**kwargs)

    def _issue_txn(self, *, tools: Any, dell_allowlist: Any,
              expires_at: Any, reason: Any,
              max_chains_per_session: int = 20,
              max_atoms_per_chain: int = 64,
              single_use: bool = False,
              parent_grant_id: Optional[str] = None,
              subject: Optional[str] = None) -> Dict[str, Any]:
        """Issue a grant. TRUSTED HOST PATH ONLY; never a dock tool.
        Refusals leave the store byte-unchanged."""
        scope, err = self._validate_scope(
            tools=tools, dell_allowlist=dell_allowlist,
            expires_at=expires_at,
            max_chains=max_chains_per_session,
            max_atoms=max_atoms_per_chain, single_use=single_use,
            reason=reason, subject=subject)
        if err:
            return err
        data, err = self._load()
        if err:
            return err
        if parent_grant_id is not None:
            parent = data["grants"].get(parent_grant_id)
            if parent is None:
                return _refusal("parent_unknown",
                                "parent grant not in store")
            if parent.get("revoked_at"):
                return _refusal("parent_revoked",
                                "parent grant is revoked")
            if any(a.get("revoked_at")
                   for a in self._ancestors(data, parent)):
                return _refusal("ancestor_revoked",
                                "an ancestor grant is revoked")
            if len(self._ancestors(data, parent)) + 1 \
                    >= MAX_GRANT_DEPTH:
                return _refusal("depth_exceeded",
                                "grant chain depth bound reached")
            ps = parent["scope"]
            widened = []
            if not set(scope["tools"]) <= set(ps["tools"]):
                widened.append("tools")
            if not set(scope["dell_allowlist"]) \
                    <= set(ps["dell_allowlist"]):
                widened.append("dell_allowlist")
            if scope["max_chains_per_session"] \
                    > ps["max_chains_per_session"]:
                widened.append("max_chains_per_session")
            if scope["max_atoms_per_chain"] \
                    > ps["max_atoms_per_chain"]:
                widened.append("max_atoms_per_chain")
            if _parse_iso(scope["expires_at"]) \
                    > _parse_iso(ps["expires_at"]):
                widened.append("expires_at")
            if ps["single_use"] and not scope["single_use"]:
                widened.append("single_use")
            if widened:
                return _refusal(
                    "attenuation_widening",
                    "child grant may only narrow; widening refused "
                    "whole, store byte-unchanged",
                    widened=widened)
        record = {
            "grant_id": "grt_" + uuid.uuid4().hex,
            "issued_by": self.owner,
            "subject": self.owner,
            "operation": OPERATION,
            "scope": scope,
            "parent_grant_id": parent_grant_id,
            "reason": reason.strip()[:500],
            "issued_at": _iso(_now()),
            "revoked_at": None,
        }
        data["grants"][record["grant_id"]] = record
        self._save(data)
        receipt = self._receipt("issue", record, "issued")
        return {"ok": True, "grant_id": record["grant_id"],
                "grant_ref": grant_ref(record["grant_id"]),
                "scope": scope, "receipt": receipt}

    def revoke(self, grant_id: Any, reason: Any = "") -> Dict[str, Any]:
        with self._locked():
            return self._revoke_txn(grant_id, reason)

    def _revoke_txn(self, grant_id: Any,
                    reason: Any = "") -> Dict[str, Any]:
        """Revoke by handle from the trusted path. Descendants deny
        at check time; past receipts stand."""
        data, err = self._load()
        if err:
            return err
        record = data["grants"].get(grant_id) \
            if isinstance(grant_id, str) else None
        if record is None:
            return _refusal("grant_unknown", "grant not in store")
        if record.get("revoked_at"):
            return _refusal("already_revoked",
                            "grant already revoked")
        record["revoked_at"] = _iso(_now())
        record["revoke_reason"] = str(reason)[:500]
        self._save(data)
        receipt = self._receipt("revoke", record, "revoked")
        return {"ok": True, "grant_ref": grant_ref(grant_id),
                "receipt": receipt}

    # -- boundary check -----------------------------------------------------
    def check(self, grant_id: Any, *, tool: Any,
              dell_numbers: Any = None,
              now: Optional[datetime] = None) -> Dict[str, Any]:
        """Decision for one execute act. Never raises; every denial
        is typed and names its mechanism. Called at every mutation
        boundary by U3b; U3a ships the decision, no execute surface.
        """
        data, err = self._load()
        if err:
            return err
        record = data["grants"].get(grant_id) \
            if isinstance(grant_id, str) and grant_id else None
        if record is None:
            return _refusal("grant_absent",
                            "no live grant bound to this session")
        if record.get("issued_by") != self.owner \
                or record.get("subject") != self.owner:
            return _refusal("owner_collision",
                            "grant does not belong to bound owner")
        if record.get("revoked_at"):
            return _refusal("grant_revoked", "grant is revoked")
        if any(a.get("revoked_at")
               for a in self._ancestors(data, record)):
            return _refusal(
                "ancestor_revoked",
                "an ancestor grant is revoked; unfinished "
                "descendants deny")
        expiry = _parse_iso(record["scope"]["expires_at"])
        if expiry is None or expiry <= (now or _now()):
            return _refusal("grant_expired", "grant has expired")
        if tool not in record["scope"]["tools"]:
            return _refusal("tool_not_in_scope",
                            f"tool {tool!r} not in grant scope")
        if dell_numbers is not None:
            if not isinstance(dell_numbers, (list, tuple)) \
                    or any(not isinstance(d, int)
                           or isinstance(d, bool)
                           for d in dell_numbers):
                return _refusal("allowlist_invalid",
                                "dell_numbers must be Dell ints")
            outside = sorted(set(dell_numbers)
                             - set(record["scope"]["dell_allowlist"]))
            if outside:
                return _refusal(
                    "dell_not_allowlisted",
                    "chain names Dells outside the explicit "
                    "allowlist; refuse whole before any atom runs",
                    outside=outside)
        return {"ok": True, "grant_ref": grant_ref(grant_id),
                "operation": OPERATION,
                "scope": record["scope"]}

    def describe(self) -> Dict[str, Any]:
        """Operator visibility WITHOUT handles."""
        data, err = self._load()
        if err:
            return err
        rows = []
        for record in data["grants"].values():
            rows.append({
                "grant_ref": grant_ref(record["grant_id"]),
                "issued_by": record["issued_by"],
                "subject": record["subject"],
                "operation": record["operation"],
                "scope": record["scope"],
                "parent_ref": (grant_ref(record["parent_grant_id"])
                               if record.get("parent_grant_id")
                               else None),
                "issued_at": record["issued_at"],
                "revoked_at": record.get("revoked_at"),
            })
        return {"ok": True, "grants": rows}

    def present_to_policy(self, policy: Any,
                          grant_id: Any) -> Dict[str, Any]:
        """Re-present a live store grant to AcceptancePolicy as
        operation dock.execute, scope bound as content. The policy
        handle stays host-side (session-bound by U3b), never a tool
        argument. A dead/expired/revoked store grant presents
        nothing."""
        decision = self.check(grant_id, tool="execute_chain") \
            if self._tool_in_scope(grant_id, "execute_chain") \
            else self._check_any_tool(grant_id)
        if not decision.get("ok"):
            return decision
        scope = decision["scope"]
        issued = policy.issue_grant(
            issuer=self.owner, subject=self.owner, owner=self.owner,
            operation=OPERATION, target=self.owner,
            content={"tools": scope["tools"],
                     "dell_allowlist": scope["dell_allowlist"],
                     "max_chains_per_session":
                         scope["max_chains_per_session"],
                     "max_atoms_per_chain":
                         scope["max_atoms_per_chain"],
                     "expires_at": scope["expires_at"],
                     "single_use": scope["single_use"]},
            max_depth=0,
            note="U3a store grant presented at session construction")
        return {"ok": True, "policy_grant_id": issued["grant_id"],
                "descriptor": issued["descriptor"],
                "grant_ref": decision["grant_ref"]}

    def _tool_in_scope(self, grant_id: Any, tool: str) -> bool:
        data, err = self._load()
        if err:
            return False
        record = data["grants"].get(grant_id) \
            if isinstance(grant_id, str) else None
        return bool(record) and tool in record["scope"]["tools"]

    def _check_any_tool(self, grant_id: Any) -> Dict[str, Any]:
        data, err = self._load()
        if err:
            return err
        record = data["grants"].get(grant_id) \
            if isinstance(grant_id, str) and grant_id else None
        if record is None:
            return _refusal("grant_absent",
                            "no live grant bound to this session")
        tools = record["scope"]["tools"]
        return self.check(grant_id, tool=tools[0]) if tools else \
            _refusal("tools_invalid", "grant scope names no tools")
