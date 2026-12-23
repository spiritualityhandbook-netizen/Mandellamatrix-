"""Psalm P1 — read-only roster surface.

One read view over existing authorities only: dock_session evidence
(LIVE = open records, HISTORY = closed records), GuestDock guest
persons derived from Nursery proposal origins
(``mcp:{guest}:{session_id}``, the origin GuestDock stamps), plus an
optional GrantStore.describe() projection. No new store, no
mutation, no authority: this view can confirm/grant/learn/execute
nothing. Malformed and foreign-owner records are counted and named
by kind, never silently hidden and never shown as Psalms.

Guest presence honesty: a Nursery origin proves a guest docked and
proposed in that session; it does NOT prove the guest is live now,
so guest rows carry ``live=False`` /
``presence_evidence="nursery_origin"``. Live presence is only ever
asserted by the host holding the session (psalm_standing.enter).

Grant projection is an allowlist, owner-filtered: raw handles
(``grant_id``) and unknown fields never pass through, and a grant
issued by / owned by anyone but ``owner`` is counted foreign, never
shown (studio audit PSALM-05).
"""
from __future__ import annotations
import copy
import re
from typing import Any, Dict, Iterable, Optional

# GuestDock's host-established identity law (form/dock/session.py).
_GUEST_OK = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")
_SESSION_OK = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")

_GRANT_FIELDS = ("grant_ref", "subject", "operation", "scope",
                 "parent_ref", "acts_used", "acts_remaining",
                 "issued_at", "revoked_at")


def _records(dock_sessions: Any) -> list:
    if isinstance(dock_sessions, dict):
        # program.dock_sessions is {session_id: record}; a persisted
        # section is {sessions:[...], history:[...]}.
        if "sessions" in dock_sessions or "history" in dock_sessions:
            out = []
            for key in ("sessions", "history"):
                v = dock_sessions.get(key)
                if isinstance(v, list):
                    out.extend(v)
            return out
        return list(dock_sessions.values())
    if isinstance(dock_sessions, (list, tuple)):
        return list(dock_sessions)
    return []


def _proposal_rows(proposals: Any) -> list:
    """Normalize Nursery proposals (dicts or Proposal objects, or a
    {pid: proposal} mapping) to plain dict rows. Read-only."""
    if proposals is None:
        return []
    if isinstance(proposals, dict):
        proposals = list(proposals.values())
    rows = []
    for p in proposals if isinstance(proposals, (list, tuple)) else []:
        if isinstance(p, dict):
            rows.append(p)
        elif p is not None and hasattr(p, "origin"):
            rows.append({"id": getattr(p, "id", None),
                         "status": getattr(p, "status", None),
                         "origin": getattr(p, "origin", None),
                         "created": getattr(p, "created", None)})
    return rows


def guest_persons_from_proposals(proposals: Any) -> list:
    """Docked guest persons evidenced by Nursery origins.

    Only the exact GuestDock origin shape ``mcp:{guest}:{session}``
    with slug-safe segments counts; anything else is not a guest
    person and is ignored here (it remains visible in the Nursery
    itself, the authority). Grouped guest -> sessions -> pids."""
    guests: Dict[str, Dict[str, Any]] = {}
    for p in _proposal_rows(proposals):
        origin = p.get("origin")
        if not isinstance(origin, str):
            continue
        parts = origin.split(":")
        if len(parts) != 3 or parts[0] != "mcp":
            continue
        guest, session_id = parts[1], parts[2]
        if not _GUEST_OK.match(guest) or not _SESSION_OK.match(session_id):
            continue
        person = guests.setdefault(guest, {
            "guest": guest, "subject": guest, "live": False,
            "presence_evidence": "nursery_origin",
            "authority": "none_read_only", "sessions": {}})
        sess = person["sessions"].setdefault(session_id, {
            "session_id": session_id, "origin": origin,
            "proposal_pids": [], "statuses": {}})
        pid = p.get("id") or p.get("pid")
        if pid:
            sess["proposal_pids"].append(pid)
        status = str(p.get("status") or "unrecorded")
        sess["statuses"][status] = sess["statuses"].get(status, 0) + 1
    out = []
    for guest in sorted(guests):
        person = guests[guest]
        person["sessions"] = [person["sessions"][k]
                              for k in sorted(person["sessions"])]
        person["proposals_filed"] = sum(
            len(s["proposal_pids"]) for s in person["sessions"])
        out.append(person)
    return out


def _project_grants(owner: str, grants_describe: Any):
    grants, foreign = [], 0
    if isinstance(grants_describe, dict) and grants_describe.get("ok"):
        for g in grants_describe.get("grants", []):
            if not isinstance(g, dict):
                continue
            for key in ("issued_by", "owner"):
                if g.get(key) is not None and g.get(key) != owner:
                    foreign += 1
                    break
            else:
                grants.append({k: copy.deepcopy(g[k])
                               for k in _GRANT_FIELDS if k in g})
    return grants, foreign


def psalm_roster(owner: str, dock_sessions: Any = None,
                 grants_describe: Optional[Dict[str, Any]] = None,
                 proposals: Any = None
                 ) -> Dict[str, Any]:
    live, history, malformed, foreign = [], [], 0, 0
    for rec in _records(dock_sessions):
        if not isinstance(rec, dict) or not rec.get("session_id") \
                or not rec.get("subject"):
            malformed += 1
            continue
        if rec.get("owner") != owner:
            foreign += 1
            continue
        props = rec.get("proposals") if isinstance(
            rec.get("proposals"), list) else []
        row = {
            "session_id": rec["session_id"], "subject": rec["subject"],
            "provider": rec.get("provider"), "model": rec.get("model"),
            "task": rec.get("task"), "started": rec.get("started"),
            "closed": rec.get("closed"), "snap_name": rec.get("snap_name"),
            "proposal_pids": [p.get("pid") for p in props
                              if isinstance(p, dict) and p.get("pid")],
            "proposals_filed": len(props),
            "dropped": rec.get("dropped", 0),
            "tier": "live" if rec.get("closed") is None else "history",
        }
        (live if row["tier"] == "live" else history).append(row)
    grants, foreign_grants = _project_grants(owner, grants_describe)
    guest_persons = guest_persons_from_proposals(proposals)
    guest_sessions = sum(len(g["sessions"]) for g in guest_persons)
    return {
        "ok": True, "owner": owner, "authority": "none_read_only",
        "confirm": "never_exposed", "live": live, "history": history,
        "guest_persons": guest_persons,
        "counts": {"live": len(live), "history": len(history),
                   "malformed": malformed, "foreign_owner": foreign,
                   "grants": len(grants),
                   "foreign_grants": foreign_grants,
                   "guest_persons": len(guest_persons),
                   "guest_sessions": guest_sessions},
        "grants": grants,
        "shown_total": f"{len(live)+len(history)}/"
                       f"{len(live)+len(history)+malformed+foreign}",
    }
