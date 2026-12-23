"""Psalm standing surface — enter / observe / resume (Tranche 11).

The smallest real wiring of the landed-but-orphaned Psalm P1-P3
code (studio audit PSALM-01/11): a host-side, read-only surface
over existing authorities only. It creates NO store and NO second
authority:

- presence authority: the host-held GuestDock session itself
  (enter) or Nursery proposal origins (resume/observe);
- roster authority: form.dock.psalm_roster over dock_session
  evidence + guest persons derived from Nursery origins;
- latitude authority: LatitudeEnvelopeStore.describe() refs only,
  subject-bound to the guest (PSALM-08: an envelope whose subject
  is not the docked guest is refused, never shown as theirs);
- HCN: ledger spine is already wired (mcp ledger_query, session /
  executor / nursery-confirm emit_safe); observe() additionally
  wires the orphaned census read (census_nursery) when the host
  supplies a Nursery path, and derives the remaining organ half
  (heartbeat / anatomy / organ_ledger / ledger_projection)
  stand-down view from form.census_standdown, the one receipt
  home — no production caller, band numbers remain
  ace_confirmed=False pending Ace's Q-R2.2 confirmation, so they
  are not wired into any decision path here.

Nothing here can confirm/grant/learn/execute. ``live=True`` is
asserted only by enter() over a host-held docked session; resume()
from Nursery evidence is honest ``live=False`` — re-docking is a
new host-established session (GuestDock law), resume restores the
standing view (roster row + envelope state), never a session.
"""
from __future__ import annotations
import copy
from typing import Any, Callable, Dict, Optional

from form.dock.psalm_roster import psalm_roster

def hcn_standdown_view(receipts=None):
    """HCN organ-half standing DERIVED from the one receipt home
    (form.census_standdown, CENSUS-06). This replaces the second
    literal the census lane parity-checked until the Psalm lane
    derived it (186 group 6 remainder): stood_down, receipts and
    revisit conditions now move only when the registry moves.
    ``receipts`` is injectable for falsification; observe() always
    reads the live registry. Read-only display; no authority."""
    if receipts is None:
        from form.census_standdown import STANDDOWN_RECEIPTS
        receipts = STANDDOWN_RECEIPTS
    hcn = {m: dict(r) for m, r in receipts.items()
           if m.startswith("form.hcn.")
           and r.get("status") == "stood-down"}
    revisits = "; ".join(sorted({r.get("revisit", "")
                                  for r in hcn.values()} - {""}))
    return {
        "ledger_spine": "wired",
        "ledger_spine_callers": [
            "form/dock/mcp_server.py ledger_query",
            "form/dock/session.py compositional_ledger.emit_safe",
            "form/mandell/executor.py emit_safe",
            "form/open.py emit_safe (nursery confirm)"],
        "census": "wired_here_when_nursery_path_supplied",
        "stood_down": [m.split(".")[-1] for m in hcn],
        "receipts": hcn,
        "receipt_home": "form.census_standdown",
        "standdown_reason": (
            "landed-but-orphaned organ half (PSALM-09): no "
            "production caller; census/heartbeat band numbers are "
            "DERIVED with ace_confirmed=False until Ace confirms "
            "(Q-R2.2), so no decision path may consume them yet. "
            "Preserved inert, test-proven only; revisit: "
            + revisits),
    }


# Derived snapshot for existing readers; observe() re-derives live.
HCN_STANDDOWN = hcn_standdown_view()


def _refusal(kind: str, message: str, **extra: Any) -> Dict[str, Any]:
    return {"ok": False, "error": kind, "message": message,
            "authority": "none_read_only",
            "confirm": "never_exposed", **extra}


def _latitude_refusal(described: Dict[str, Any]) -> Dict[str, Any]:
    """Propagate a latitude-store refusal whole, aliased to the
    flat shape this surface's own refusals carry (mirrors the
    nursery-refusal aliasing in the library facade): nested
    ``refusal.kind`` preserved, flat ``error`` added, authority
    and confirm named. Never an empty roster dressed as truth
    over a refusal (ARGUS-04)."""
    refusal = copy.deepcopy(described)
    nested = refusal.get("refusal")
    if isinstance(nested, dict) and nested.get("kind"):
        refusal.setdefault("error", nested["kind"])
    refusal.setdefault("error", "state_unreadable")
    refusal.setdefault("authority", "none_read_only")
    refusal.setdefault("confirm", "never_exposed")
    refusal["ok"] = False
    return refusal


class PsalmStanding:
    """Host-bound standing view for one owner. Sources are values
    or zero-arg callables returning current authority state, so the
    host decides freshness; this surface holds no truth of its own.
    """

    def __init__(self, owner: str, dock_sessions: Any = None,
                 proposals: Any = None, latitude_store: Any = None,
                 nursery_path: Optional[str] = None):
        if not isinstance(owner, str) or not owner:
            raise ValueError("owner required")
        self.owner = owner
        self._dock_sessions = dock_sessions
        self._proposals = proposals
        self._latitude_store = latitude_store
        self._nursery_path = nursery_path

    @staticmethod
    def _resolve(source: Any) -> Any:
        return source() if callable(source) else source

    def _latitude_for(self, subject: str):
        """(rows, refusal): envelope refs for exactly this subject."""
        if self._latitude_store is None:
            return [], None
        described = self._latitude_store.describe()
        if not described.get("ok"):
            return None, _latitude_refusal(described)
        rows = [{k: v for k, v in g.items() if k != "grant_id"}
                for g in described.get("grants", [])
                if g.get("subject") == subject
                and g.get("issued_by", self.owner) == self.owner]
        return rows, None

    def _roster(self, subject: Optional[str] = None):
        """(roster, None) or (None, refusal). A latitude-store
        refusal propagates typed, never silent-empty. When a
        subject is named (enter/resume guest standing view), the
        embedded roster grants are subject-bound exactly like the
        top-level latitude refs (PSALM-08): another subject's
        grant_ref never rides along. Observe (subject=None) is
        the host whole picture and keeps every owner grant."""
        grants = None
        if self._latitude_store is not None:
            described = self._latitude_store.describe()
            if not described.get("ok"):
                return None, _latitude_refusal(described)
            grants = described
            if subject is not None:
                grants = dict(described)
                grants["grants"] = [
                    g for g in described.get("grants", [])
                    if isinstance(g, dict)
                    and g.get("subject") == subject]
        return psalm_roster(
            self.owner, self._resolve(self._dock_sessions), grants,
            proposals=self._resolve(self._proposals)), None

    def observe(self) -> Dict[str, Any]:
        """Whole standing picture: roster (inference Psalms + guest
        persons), HCN census read when a Nursery path is supplied,
        HCN stand-down receipt for the organ half."""
        roster, refusal = self._roster()
        if refusal is not None:
            return refusal
        # Re-derived from the live receipt registry each call, so
        # a registry disposition is reflected, never frozen in a
        # literal; the fresh dict also isolates caller mutation.
        hcn = hcn_standdown_view()
        if self._nursery_path:
            try:
                from form.hcn.census import census_nursery
                hcn["census_read"] = census_nursery(self._nursery_path)
            except Exception as exc:  # corrupt host state refuses typed
                hcn["census_read"] = {
                    "ok": False, "error": "census_refused",
                    "detail": f"{type(exc).__name__}: {exc}"[:300]}
        return {"ok": True, "owner": self.owner,
                "authority": "none_read_only",
                "confirm": "never_exposed",
                "roster": roster, "hcn": hcn}

    def enter(self, guest_dock: Any) -> Dict[str, Any]:
        """Standing view for a host-held, currently docked guest
        session. The guest supplies nothing; identity comes from
        the host-established session object."""
        if guest_dock is None or not hasattr(guest_dock, "guest"):
            return _refusal("session_absent",
                            "no host-held guest session supplied")
        if getattr(guest_dock, "owner", None) != self.owner:
            return _refusal("owner_collision",
                            "guest session belongs to another owner")
        if not getattr(guest_dock, "docked", False):
            return _refusal("undocked",
                            "session is undocked; no standing. "
                            "Re-docking is a new host-established "
                            "session.")
        guest = guest_dock.guest
        latitude, refusal = self._latitude_for(guest)
        if refusal is not None:
            return refusal
        roster, refusal = self._roster(subject=guest)
        if refusal is not None:
            return refusal
        # The entering guest is visible even before their first
        # proposal: presence is the host session, named as such.
        visible = any(g["guest"] == guest
                      for g in roster["guest_persons"])
        return {"ok": True, "owner": self.owner, "guest": guest,
                "subject": guest,
                "session_id": getattr(guest_dock, "session_id", None),
                "origin": getattr(guest_dock, "origin", None),
                "live": True, "presence_evidence": "host_session",
                "in_roster_from_nursery": visible,
                "authority": "none_read_only",
                "confirm": "never_exposed",
                "roster": roster, "latitude": latitude}

    def resume(self, guest: str, session_id: str,
               latitude_subject: Optional[str] = None
               ) -> Dict[str, Any]:
        """Restore the standing view for a prior guest session from
        Nursery-origin evidence. Refuses whole when no such
        evidence exists (no fabricated presence) or when the
        latitude subject does not match the guest (PSALM-08)."""
        if latitude_subject is not None and latitude_subject != guest:
            return _refusal(
                "subject_mismatch",
                "latitude envelope subject is not the docked guest; "
                "refused whole")
        # Evidence first (resume_unknown ordering preserved): the
        # evidence roster is built from proposals only, so a
        # corrupt latitude store cannot mask unknown presence,
        # and unknown presence cannot mask the latitude refusal
        # once evidence exists (checked below, before success).
        evidence = psalm_roster(
            self.owner, self._resolve(self._dock_sessions), None,
            proposals=self._resolve(self._proposals))
        roster = evidence
        person = next((g for g in roster["guest_persons"]
                       if g["guest"] == guest), None)
        sess = None
        if person is not None:
            sess = next((s for s in person["sessions"]
                         if s["session_id"] == session_id), None)
        if sess is None:
            return _refusal(
                "resume_unknown",
                "no Nursery-origin evidence for that guest session; "
                "presence is never fabricated. Re-dock for a new "
                "host-established session.")
        latitude, refusal = self._latitude_for(guest)
        if refusal is not None:
            return refusal
        roster, refusal = self._roster(subject=guest)
        if refusal is not None:
            return refusal
        return {"ok": True, "owner": self.owner, "guest": guest,
                "subject": guest, "session_id": session_id,
                "origin": sess["origin"], "live": False,
                "presence_evidence": "nursery_origin",
                "proposal_pids": sess["proposal_pids"],
                "statuses": sess["statuses"],
                "authority": "none_read_only",
                "confirm": "never_exposed",
                "roster": roster, "latitude": latitude,
                "note": "Standing view restored from evidence; the "
                        "session itself is not live. Re-docking is "
                        "a new host-established session."}
