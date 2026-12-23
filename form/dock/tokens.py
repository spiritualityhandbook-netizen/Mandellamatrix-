#!/usr/bin/env python3
"""U5 — owner-issued scoped dock tokens (HTTP surface auth).

Design authority: universal dock design section 3.3, 6 (U5), 8.

The token is the session's birth certificate, issued by the owner
through the trusted host path. It establishes the subject and the
tier ceiling (scope: read | propose); caller-supplied identity
strings confer nothing. The raw token is returned to the host exactly
once at issuance and is never stored, receipted, or logged — only its
sha256 hash is kept, in an owner-bound file beside owner state.
Tokens expire and are revocable; issuance and revocation are
receipted (token id + scope, never the token). No token = no surface.
Confirm/grant/learn scopes do not exist and cannot be issued;
the execute scope is an owner-only ceiling that authorizes
nothing without a host-bound grant (U3d).
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import time
import uuid
from typing import Any, Dict, List, Optional

from .common import OWNER_OK as _SUBJECT_OK
from .common import dock_refusal as _refusal
from .common import owner_slug_ok

SCOPES = ("read", "propose", "execute")
MAX_TTL_SECONDS = 30 * 24 * 3600


def _hash(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class TokenStore:
    """Owner-bound token issuance/verification/revocation.

    One file per owner: dock_tokens_<owner>.json. Corrupt bytes
    refuse typed and untouched; a foreign-owner file refuses as a
    collision before any read or write."""

    def __init__(self, owner: str, state_dir: str):
        if not owner_slug_ok(owner):
            raise ValueError("owner must be host-established and "
                             "filename-safe")
        self.owner = owner
        self.state_dir = os.path.abspath(state_dir)
        self.path = os.path.join(self.state_dir,
                                 f"dock_tokens_{owner}.json")
        self.receipts_path = os.path.join(
            self.state_dir, f"dock_token_receipts_{owner}.jsonl")

    # -- persistence -------------------------------------------------------
    def _load(self):
        """(records, None) or (None, refusal). Absent file = no
        tokens issued yet, a labeled empty state, not an error."""
        if not os.path.exists(self.path):
            return [], None
        try:
            with open(self.path, "rb") as fh:
                data = json.loads(fh.read().decode("utf-8"))
        except Exception as exc:
            return None, _refusal(
                "state_unreadable",
                "Token store refused typed; bytes untouched",
                detail=f"{type(exc).__name__}: {exc}")
        if not isinstance(data, dict) \
                or not isinstance(data.get("tokens"), list):
            return None, _refusal(
                "state_unreadable",
                "Token store shape not recognized; refused, "
                "nothing invented")
        if data.get("owner") != self.owner:
            return None, _refusal(
                "owner_collision",
                "Token store does not belong to the bound owner; "
                "refused before any read or write")
        return data["tokens"], None

    def _save(self, records: List[Dict[str, Any]]) -> None:
        # DOCK-10: unique temp + fsync + atomic replace; callers
        # hold the store transaction lock across load-modify-save.
        from form.owner_state_lock import write_json_atomic
        write_json_atomic(self.path,
                          {"owner": self.owner, "tokens": records})

    def _locked(self):
        from form.owner_state_lock import file_transaction_lock
        return file_transaction_lock(self.path)

    def _receipt(self, act: str, record: Dict[str, Any],
                 now: float) -> Dict[str, Any]:
        receipt = {
            "receipt_id": uuid.uuid4().hex[:16],
            "act": act,
            "token_id": record["token_id"],
            "subject": record["subject"],
            "scope": record["scope"],
            "owner_binding": self.owner,
            "at": now,
            "note": "Token value never enters receipts; hash only "
                    "in the store, id + scope here.",
        }
        os.makedirs(self.state_dir, exist_ok=True)
        with open(self.receipts_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(receipt, sort_keys=True) + "\n")
        return receipt

    # -- host acts (trusted path only; never guest tools) ------------------
    def issue(self, subject: str, scope: str, ttl_seconds: int,
              now: Optional[float] = None) -> Dict[str, Any]:
        with self._locked():
            return self._issue_txn(subject, scope, ttl_seconds, now)

    def _issue_txn(self, subject: str, scope: str, ttl_seconds: int,
                   now: Optional[float] = None) -> Dict[str, Any]:
        now = time.time() if now is None else now
        if not isinstance(subject, str) or not _SUBJECT_OK.match(subject):
            return _refusal("invalid_subject",
                            "subject must be slug-safe (letters, "
                            "digits, _ . -, max 64 chars)")
        if scope not in SCOPES:
            return _refusal(
                "invalid_scope",
                f"scope must be one of {list(SCOPES)}; confirm/"
                "grant/learn scopes do not exist and cannot be "
                "issued. Execute is a ceiling only: it authorizes "
                "nothing without a host-bound live grant.")
        if scope == "execute" and subject != self.owner:
            return _refusal(
                "execute_subject_not_owner",
                "execute ceiling is owner-only; subject must equal "
                "the bound owner")
        if not isinstance(ttl_seconds, int) \
                or isinstance(ttl_seconds, bool) \
                or not (1 <= ttl_seconds <= MAX_TTL_SECONDS):
            return _refusal("invalid_ttl",
                            f"ttl_seconds must be 1..{MAX_TTL_SECONDS}")
        records, refusal = self._load()
        if refusal is not None:
            return refusal
        raw = "dmdock_" + secrets.token_urlsafe(32)
        record = {
            "token_id": uuid.uuid4().hex[:16],
            "subject": subject,
            "scope": scope,
            "token_hash": _hash(raw),
            "issued_at": now,
            "expires_at": now + ttl_seconds,
            "revoked_at": None,
        }
        records.append(record)
        self._save(records)
        receipt = self._receipt("issue", record, now)
        return {"ok": True, "token": raw,
                "token_id": record["token_id"],
                "subject": subject, "scope": scope,
                "expires_at": record["expires_at"],
                "receipt": receipt,
                "note": "Raw token shown to the host once; only its "
                        "hash is stored. Hand it to the subject "
                        "through the trusted path."}

    def revoke(self, token_id: str,
               now: Optional[float] = None) -> Dict[str, Any]:
        # Serialized with issue: a stale load can no longer save
        # over a revocation and resurrect the token (DOCK-10).
        with self._locked():
            return self._revoke_txn(token_id, now)

    def _revoke_txn(self, token_id: str,
                    now: Optional[float] = None) -> Dict[str, Any]:
        now = time.time() if now is None else now
        records, refusal = self._load()
        if refusal is not None:
            return refusal
        for record in records:
            if record.get("token_id") == token_id:
                if record.get("revoked_at") is not None:
                    return {"ok": True, "already_revoked": True,
                            "token_id": token_id,
                            "note": "Revocation is idempotent; "
                                    "history untouched."}
                record["revoked_at"] = now
                self._save(records)
                receipt = self._receipt("revoke", record, now)
                return {"ok": True, "revoked": True,
                        "token_id": token_id,
                        "subject": record["subject"],
                        "scope": record["scope"],
                        "receipt": receipt}
        return _refusal("unknown_token",
                        f"no token with id {token_id!r} for this owner")

    def list_tokens(self) -> Dict[str, Any]:
        """Host view: ids/subjects/scopes/expiry, never hashes."""
        records, refusal = self._load()
        if refusal is not None:
            return refusal
        return {"ok": True, "owner_binding": self.owner, "tokens": [
            {k: r.get(k) for k in ("token_id", "subject", "scope",
                                   "issued_at", "expires_at",
                                   "revoked_at")}
            for r in records]}

    # -- verification (the HTTP surface's only door) -----------------------
    def is_valid(self, token_id: str,
                 now: Optional[float] = None) -> bool:
        """ARGUS-12: session-retirement check by id (no raw token)."""
        now = time.time() if now is None else now
        records, refusal = self._load()
        if refusal is not None:
            return False
        for record in records:
            if record.get("token_id") == token_id:
                return (record.get("revoked_at") is None
                        and now < float(record.get("expires_at", 0)))
        return False

    def verify(self, raw: Optional[str],
               now: Optional[float] = None) -> Dict[str, Any]:
        now = time.time() if now is None else now
        if not raw or not isinstance(raw, str):
            return _refusal("token_missing",
                            "No token, no surface. The owner issues "
                            "scoped tokens through the trusted path.")
        records, refusal = self._load()
        if refusal is not None:
            return refusal
        presented = _hash(raw)
        for record in records:
            if hmac.compare_digest(str(record.get("token_hash", "")),
                                   presented):
                if record.get("revoked_at") is not None:
                    return _refusal(
                        "token_revoked",
                        "This token was revoked by the owner; "
                        "reissue is a new session, history "
                        "untouched.", token_id=record["token_id"])
                if now >= float(record.get("expires_at", 0)):
                    return _refusal(
                        "token_expired",
                        "This token has expired; ask the owner to "
                        "reissue through the trusted path.",
                        token_id=record["token_id"])
                return {"ok": True,
                        "token_id": record["token_id"],
                        "subject": record["subject"],
                        "scope": record["scope"],
                        "expires_at": record["expires_at"],
                        "owner_binding": self.owner}
        return _refusal("token_invalid",
                        "Token not recognized for this owner; "
                        "caller-supplied identity confers nothing.")
