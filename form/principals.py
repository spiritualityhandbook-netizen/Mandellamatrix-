"""Principal registry — the Mandellamatrix front door.

Owner model (see JOIN.md): anybody can maintain Mandellamatrix;
mostly AI maintains it, sponsored by named humans. A human signs
up, names themselves, and brings their own AIs ("seats"). Humans
merge, AIs propose, only the human owner certifies.

This module is the local registry behind that model. It replaces
identity-by-typed-string in the paths that use it: a principal is a
registered record (unique handle + display name + created date),
not whatever name was typed at a prompt. AI seats hang off a
principal and can never hold merge or certify rights.

Storage: one JSON file in the state directory
($MANDELLAMATRIX_STATE_DIR or ~/.mandellamatrix/state;
see form/state_paths.py), written atomically.
No network, no credentials, no keys are stored here — a seat
records only a provider/model label, never a secret.
"""
from __future__ import annotations

import json
import os
import re
import tempfile
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

SCHEMA_VERSION = 1
HANDLE_RE = re.compile(r"^[a-z][a-z0-9_-]{1,31}$")
RESERVED_HANDLES = frozenset({
    "operator", "system", "admin", "root", "owner", "mandellamatrix",
    "mandell", "ai", "bot", "checker", "proposer", "guest",
})
# Explicit guest identity: "guest" or a labelled guest namespace
# "guest:<label>" (own state files, no principal, no permissions).
# Guest is a deliberate choice at the door, never a typed name
# silently treated as a person.
GUEST_OWNER = "guest"
_GUEST_RE = re.compile(r"^guest(?::[A-Za-z0-9][A-Za-z0-9_-]{0,63})?$")
SEAT_ROLES = ("proposer", "checker")
ACTIONS = ("propose", "check", "merge", "certify")

# Permission matrix. Humans merge; AIs propose/check; only the
# owner principal certifies. Enforced by Registry.can().
PERMISSION_MATRIX: Dict[str, Dict[str, bool]] = {
    "human":          {"propose": True,  "check": True,
                       "merge": True,    "certify": False},
    "owner":          {"propose": True,  "check": True,
                       "merge": True,    "certify": True},
    "seat:proposer":  {"propose": True,  "check": False,
                       "merge": False,   "certify": False},
    "seat:checker":   {"propose": False, "check": True,
                       "merge": False,   "certify": False},
}


class RegistryError(ValueError):
    """A signup/seat/permission request was refused, with a reason."""


def default_state_dir() -> str:
    from form.state_paths import state_dir
    return state_dir()


def normalize_handle(raw: str) -> str:
    handle = (raw or "").strip().lower()
    if not HANDLE_RE.match(handle):
        raise RegistryError(
            "handle must be 2-32 chars: lowercase letters, digits, "
            "'-' or '_', starting with a letter (got %r)" % (raw,))
    if handle in RESERVED_HANDLES:
        raise RegistryError("handle %r is reserved" % handle)
    return handle


def _clean_text(raw: str, field: str, limit: int = 80) -> str:
    text = " ".join((raw or "").split())
    if not text:
        raise RegistryError("%s must not be empty" % field)
    if len(text) > limit:
        raise RegistryError("%s is too long (max %d chars)" % (field, limit))
    return text


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Registry:
    """Named human principals and their AI seats, persisted as JSON."""

    def __init__(self, path: Optional[str] = None):
        self.path = path or os.path.join(default_state_dir(),
                                          "principals.json")
        self._data: Dict[str, Any] = {"schema": SCHEMA_VERSION,
                                      "principals": {}}
        if os.path.isfile(self.path):
            with open(self.path, "r", encoding="utf-8") as fh:
                loaded = json.load(fh)
            if not isinstance(loaded, dict) or \
                    not isinstance(loaded.get("principals"), dict):
                raise RegistryError(
                    "principal registry at %s is malformed" % self.path)
            self._data = loaded

    # -- persistence -------------------------------------------------
    def _save(self) -> None:
        directory = os.path.dirname(os.path.abspath(self.path))
        os.makedirs(directory, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=directory, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(self._data, fh, indent=2, sort_keys=True)
                fh.write("\n")
            os.replace(tmp, self.path)
        except BaseException:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise

    # -- principals --------------------------------------------------
    def principals(self) -> List[Dict[str, Any]]:
        return [self._data["principals"][h]
                for h in sorted(self._data["principals"])]

    def get(self, handle: str) -> Optional[Dict[str, Any]]:
        return self._data["principals"].get((handle or "").strip().lower())

    def find(self, owner: str) -> Optional[Dict[str, Any]]:
        """Principal for an owner string: handle (case-insensitive)
        or a unique display name (launch passes display names as
        the owner namespace). Ambiguous display names raise —
        identity is never guessed between two people."""
        principal = self.get(owner or "")
        if principal is not None:
            return principal
        wanted = " ".join((owner or "").split()).lower()
        if not wanted:
            return None
        matches = [p for p in self.principals()
                   if p["display_name"].lower() == wanted]
        if len(matches) > 1:
            raise RegistryError(
                "owner %r matches %d principals by display name; "
                "use the handle instead" % (owner, len(matches)))
        return matches[0] if matches else None

    def owner(self) -> Optional[Dict[str, Any]]:
        for principal in self.principals():
            if principal.get("is_owner"):
                return principal
        return None

    def signup(self, handle: str, display_name: str,
               claim_owner: bool = False) -> Dict[str, Any]:
        """Register a named human. First principal may claim owner."""
        handle = normalize_handle(handle)
        display_name = _clean_text(display_name, "display name")
        if handle in self._data["principals"]:
            raise RegistryError("handle %r is already taken" % handle)
        is_owner = False
        if claim_owner:
            if self.owner() is not None:
                raise RegistryError(
                    "an owner principal already exists; certify rights "
                    "cannot be claimed by signup")
            is_owner = True
        principal = {
            "handle": handle,
            "display_name": display_name,
            "is_owner": is_owner,
            "created": _now(),
            "seats": [],
        }
        self._data["principals"][handle] = principal
        self._save()
        return principal

    # -- AI seats ------------------------------------------------------
    def add_seat(self, handle: str, seat_name: str, provider_model: str,
                 role: str = "proposer") -> Dict[str, Any]:
        principal = self.get(handle)
        if principal is None:
            raise RegistryError("no principal %r — sign up first" % handle)
        seat_name = _clean_text(seat_name, "seat name", limit=48)
        provider_model = _clean_text(provider_model, "provider/model label")
        if role not in SEAT_ROLES:
            raise RegistryError("seat role must be one of %s"
                                % (", ".join(SEAT_ROLES),))
        if any(s["name"].lower() == seat_name.lower()
               for s in principal["seats"]):
            raise RegistryError("seat %r already exists for %r"
                                % (seat_name, principal["handle"]))
        seat = {"name": seat_name, "provider_model": provider_model,
                "role": role, "created": _now()}
        principal["seats"].append(seat)
        self._save()
        return seat

    def remove_seat(self, handle: str, seat_name: str) -> Dict[str, Any]:
        principal = self.get(handle)
        if principal is None:
            raise RegistryError("no principal %r" % handle)
        for i, seat in enumerate(principal["seats"]):
            if seat["name"].lower() == (seat_name or "").strip().lower():
                removed = principal["seats"].pop(i)
                self._save()
                return removed
        raise RegistryError("no seat %r for %r"
                            % (seat_name, principal["handle"]))

    def seats(self, handle: str) -> List[Dict[str, Any]]:
        principal = self.get(handle)
        if principal is None:
            raise RegistryError("no principal %r" % handle)
        return list(principal["seats"])

    # -- permissions ---------------------------------------------------
    def actor_kind(self, actor: Tuple[str, ...]) -> str:
        """Resolve an actor tuple to a permission-matrix row.

        ("human", handle) or ("seat", handle, seat_name). Unknown
        actors raise — identity is never taken on faith.
        """
        if not actor:
            raise RegistryError("empty actor")
        if actor[0] == "human" and len(actor) == 2:
            principal = self.get(actor[1])
            if principal is None:
                raise RegistryError("unknown principal %r" % (actor[1],))
            return "owner" if principal.get("is_owner") else "human"
        if actor[0] == "seat" and len(actor) == 3:
            for seat in self.seats(actor[1]):
                if seat["name"].lower() == actor[2].strip().lower():
                    return "seat:" + seat["role"]
            raise RegistryError("unknown seat %r for %r"
                                % (actor[2], actor[1]))
        raise RegistryError("malformed actor %r" % (actor,))

    def can(self, actor: Tuple[str, ...], action: str) -> bool:
        if action not in ACTIONS:
            raise RegistryError("unknown action %r (one of %s)"
                                % (action, ", ".join(ACTIONS)))
        return PERMISSION_MATRIX[self.actor_kind(actor)][action]

    def can_check(self, proposer_handle: str, checker_handle: str) -> bool:
        """Sybil rule: checker must be a different principal.

        One human with two accounts or two AIs is still one checker;
        independence is distinct registered principals.
        """
        proposer = self.get(proposer_handle)
        checker = self.get(checker_handle)
        if proposer is None or checker is None:
            raise RegistryError("both proposer and checker must be "
                                "registered principals")
        return proposer["handle"] != checker["handle"]


def is_guest_owner(owner: Any) -> bool:
    return isinstance(owner, str) and bool(_GUEST_RE.match(owner.strip()))


def resolve_owner(owner: Optional[str] = None, *, guest: bool = False,
                  registry: Optional[Registry] = None) -> Dict[str, Any]:
    """Resolve an owner string to a registered principal or guest.

    Returns {owner, principal_handle, is_guest, identity_status}
    where identity_status is "principal" | "guest" |
    "unregistered". The owner string itself is preserved (it keys
    the state files; renaming it would orphan existing state).

    Rules: explicit guest (guest=True or owner "guest"/"guest:x")
    always works and holds no permissions. A registered principal
    (handle or unique display name) always works. Anything else
    is refused once any principal is registered — sign up or use
    guest. While NO principal is registered yet, an unregistered
    owner is allowed as a migration path (fresh installs, scripts
    and the regression copy, which excludes form/state) and is
    reported honestly as identity_status="unregistered"; it holds
    no permissions. Registering the first principal turns
    enforcement on.
    """
    if guest:
        if owner is None or owner == "" or is_guest_owner(owner):
            return {"owner": (owner.strip() if is_guest_owner(owner)
                              else GUEST_OWNER),
                    "principal_handle": None, "is_guest": True,
                    "identity_status": "guest"}
        raise RegistryError(
            "guest=True with owner %r is contradictory; pass "
            "owner='guest' (or 'guest:<label>') or drop guest=True"
            % (owner,))
    if owner is None or not isinstance(owner, str):
        raise RegistryError(
            "owner is required: a registered principal handle (or "
            "display name), or explicit guest (owner='guest')")
    if is_guest_owner(owner):
        return {"owner": owner.strip(), "principal_handle": None,
                "is_guest": True, "identity_status": "guest"}
    reg = registry if registry is not None else Registry()
    principal = reg.find(owner)
    if principal is not None:
        return {"owner": owner,
                "principal_handle": principal["handle"],
                "is_guest": False, "identity_status": "principal"}
    if not reg.principals():
        return {"owner": owner, "principal_handle": None,
                "is_guest": False, "identity_status": "unregistered"}
    raise RegistryError(
        "owner %r is not a registered principal. Sign up "
        "(launch.py signup <handle> <Display Name>) and use that "
        "handle, or run explicitly as guest (owner='guest'). "
        "Typed names are not identities." % (owner,))


def _actor_tuple(actor: Any) -> Optional[Tuple[str, ...]]:
    """Normalize an actor: handle str, actor tuple, or guest.
    Returns None for guest (no permissions)."""
    if actor is None:
        raise RegistryError("actor is required")
    if isinstance(actor, str):
        if is_guest_owner(actor):
            return None
        return ("human", actor)
    actor = tuple(actor)
    if actor and actor[0] == "guest":
        return None
    return actor


def actor_can(actor: Any, action: str,
              registry: Optional[Registry] = None) -> bool:
    """Permission check via Registry.can(); guest can do none of
    propose/check/merge/certify. Unknown actors raise."""
    normalized = _actor_tuple(actor)
    if normalized is None:
        if action not in ACTIONS:
            raise RegistryError("unknown action %r" % (action,))
        return False
    reg = registry if registry is not None else Registry()
    return reg.can(normalized, action)


def require_permission(actor: Any, action: str,
                       registry: Optional[Registry] = None) -> bool:
    if not actor_can(actor, action, registry=registry):
        raise RegistryError(
            "actor %r may not %s (humans merge, AI seats propose/"
            "check, only the owner principal certifies; guest "
            "holds no permissions)" % (actor, action))
    return True
