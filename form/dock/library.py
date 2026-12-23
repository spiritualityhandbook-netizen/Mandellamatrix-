#!/usr/bin/env python3
"""U5 library facade — one semantics, three transports.

Design authority: universal dock design section 3.1. The facade adds
no semantics; it composes the existing authorities (ReadOnlyDock read
tier, GuestDock propose tier) behind the design's library shape.
MCP (stdio) and HTTP (loopback) both wrap this same dispatch, so
transport divergence is impossible by construction rather than by
discipline: there is exactly one call_tool underneath.

Scope law: a facade opened without a guest is read-tier; propose
tools refuse exactly as the unbound MCP surface refuses them. A
facade opened with a host-established guest is propose-tier,
PENDING only. Execute exists only as the separate owner-only,
grant-bound session opened with a host-established grant_id
(guest must equal owner); it is never reachable from the read or
guest-propose scopes. Confirm/grant/learn do not exist at any
scope; asking returns the human-sovereign / planned refusals.
Mode selection is not permission: the grant, not the open call,
authorizes execution.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from .mcp_server import ReadOnlyDock
from .session import GuestDock


class DellMatrixDock:
    """In-process dock facade. Owner (and guest, when propose-tier)
    are host-established at open; nothing in guest input can rebind
    them."""

    def __init__(self, surface: Any):
        self._surface = surface

    @classmethod
    def open(cls, owner: str, guest: Optional[str] = None,
             state_dir: Optional[str] = None,
             adapter_registry: Any = None,
             grant_id: Optional[str] = None) -> "DellMatrixDock":
        # U3b: a host-bound grant opens the owner-only execute
        # session (guest must equal owner; enforced there). The
        # handle is host-established here, never a tool argument.
        if grant_id:
            from .execute import OwnerExecuteDock
            return cls(OwnerExecuteDock(
                owner, guest or owner, state_dir,
                adapter_registry=adapter_registry,
                grant_id=grant_id))
        if guest:
            return cls(GuestDock(owner, guest, state_dir,
                                 adapter_registry=adapter_registry))
        return cls(ReadOnlyDock(owner, state_dir,
                                adapter_registry=adapter_registry))

    @property
    def owner(self) -> str:
        return self._surface.owner

    @property
    def guest(self) -> Optional[str]:
        return getattr(self._surface, "guest", None)

    @property
    def scope(self) -> str:
        from .execute import OwnerExecuteDock
        if isinstance(self._surface, OwnerExecuteDock):
            return "execute"
        return "propose" if isinstance(self._surface, GuestDock) \
            else "read"

    # -- the one dispatch every transport wraps ---------------------------
    def call_tool(self, name: Any, arguments: Any = None
                  ) -> Dict[str, Any]:
        return self._surface.call_tool(name, arguments)

    def tools_list(self) -> List[Dict[str, Any]]:
        return self._surface.tools_list()

    # -- design section 3.1 convenience verbs (same dispatch) -------------
    def manifest(self) -> Dict[str, Any]:
        return self.call_tool("dellmatrix_manifest", {})

    def registry(self) -> Dict[str, Any]:
        return self.call_tool("dellmatrix_registry", {})

    def dell_card(self, dell: int) -> Dict[str, Any]:
        return self.call_tool("dellmatrix_dell_card", {"dell": dell})

    def parse(self, text: str) -> Dict[str, Any]:
        return self.call_tool("dellmatrix_parse_chain", {"text": text})

    def nursery_list(self, status_filter: Optional[str] = None
                     ) -> Dict[str, Any]:
        args: Dict[str, Any] = {}
        if status_filter is not None:
            args["status_filter"] = status_filter
        return self.call_tool("dellmatrix_nursery_list", args)

    def receipts(self, filter_text: Optional[str] = None,
                 limit: int = 20) -> Dict[str, Any]:
        args: Dict[str, Any] = {"limit": limit}
        if filter_text is not None:
            args["filter"] = filter_text
        return self.call_tool("dellmatrix_receipts", args)

    def propose(self, label: str, words: str, reason: str,
                detail: str = "", goals: Optional[List[str]] = None
                ) -> Dict[str, Any]:
        args: Dict[str, Any] = {"label": label, "words": words,
                                "reason": reason}
        if detail:
            args["detail"] = detail
        if goals is not None:
            args["goals"] = goals
        return self.call_tool("dellmatrix_propose", args)

    def propose_chain(self, text: str, reason: str) -> Dict[str, Any]:
        return self.call_tool("dellmatrix_propose_chain",
                              {"text": text, "reason": reason})

    def execute_chain(self, text: str) -> Dict[str, Any]:
        return self.call_tool("dellmatrix_execute_chain",
                              {"text": text})

    def checkpoint(self) -> Dict[str, Any]:
        return self.call_tool("dellmatrix_checkpoint", {})

    def rollback(self, generation: Optional[str] = None
                 ) -> Dict[str, Any]:
        args: Dict[str, Any] = {}
        if generation is not None:
            args["generation"] = generation
        return self.call_tool("dellmatrix_rollback", args)

    def undock(self) -> Dict[str, Any]:
        return self.call_tool("dellmatrix_undock", {})

    # -- U7 computer-use door (host-side only) ----------------------
    # Standing + typed refusals derived from the bound adapter
    # registry listing. Deliberately NOT a guest tool: U7 lists to
    # guests only when an adapter is registered and grant-bound,
    # and neither holds (form/dock/u7_door.py).
    def _adapter_listing(self) -> Optional[Dict[str, Any]]:
        registry = getattr(self._surface, "adapter_registry", None)
        return registry.list_adapters() if registry is not None \
            else None

    def computer_use_door(self) -> Dict[str, Any]:
        from .u7_door import computer_use_door
        return computer_use_door(self.owner, self._adapter_listing())

    def request_gui_act(self, act: str,
                        plan: Optional[Dict[str, Any]] = None
                        ) -> Dict[str, Any]:
        from .u7_door import request_gui_act
        return request_gui_act(self.owner, act, plan=plan,
                               adapter_listing=self._adapter_listing())

    # -- Psalm sync surface (host-side only) ------------------------
    # enter/observe/resume over the landed PsalmStanding authority
    # (form/dock/psalm_standing.py). Deliberately NOT guest tools:
    # presence evidence is host-held (the session object itself /
    # Nursery origins), never guest-asserted. The facade adds
    # composition only: no store is created (a latitude store is a
    # host-supplied value or None), no second authority, no
    # mutation, and confirm/grant/learn never exist here. A
    # nursery_list refusal (foreign-owner / unreadable state)
    # propagates whole; an empty roster is never dressed as truth
    # over a refusal (ARGUS-04 honesty law).
    def _psalm_nursery_path(self) -> Optional[str]:
        path_fn = getattr(self._surface, "_nursery_path", None)
        if callable(path_fn):
            return path_fn()
        state_dir = getattr(self._surface, "state_dir", None)
        if not state_dir:
            return None
        # Read tier has no _nursery_path; compose the same
        # canonical filename GuestDock uses (persist._safe_owner).
        import os
        from form.persist import _safe_owner
        return os.path.join(
            state_dir, f"nursery_{_safe_owner(self.owner)}.json")

    def _psalm_standing(self, latitude_store: Any = None):
        """(PsalmStanding, None) or (None, refusal): proposals are
        read once through the bound surface's own nursery_list, so
        guest-tier scoping (own proposals only) and typed refusals
        are the surface's law, not re-decided here."""
        from .psalm_standing import PsalmStanding
        listed = self._surface.nursery_list()
        if not listed.get("ok"):
            refusal = dict(listed)
            # Dock refusals nest kind under "refusal"; the Psalm
            # surface's own refusals carry flat "error". Propagate
            # the typed refusal whole and alias the kind flat, so
            # callers see one shape without losing the original.
            nested = refusal.get("refusal")
            if isinstance(nested, dict) and nested.get("kind"):
                refusal.setdefault("error", nested["kind"])
            refusal.setdefault("authority", "none_read_only")
            refusal.setdefault("confirm", "never_exposed")
            return None, refusal
        return PsalmStanding(
            self.owner, proposals=listed.get("proposals") or [],
            latitude_store=latitude_store,
            nursery_path=self._psalm_nursery_path()), None

    def psalm_observe(self, latitude_store: Any = None
                      ) -> Dict[str, Any]:
        standing, refusal = self._psalm_standing(latitude_store)
        if refusal is not None:
            return refusal
        return standing.observe()

    def psalm_enter(self, latitude_store: Any = None
                    ) -> Dict[str, Any]:
        # Live presence only from the host-held guest session
        # itself; the read-tier facade has none and refuses typed
        # (session_absent), an undocked session refuses undocked
        # with zero reads. Session refusals are PsalmStanding's
        # own, produced before any Nursery read.
        from .psalm_standing import PsalmStanding
        surface = self._surface
        guest_dock = surface if getattr(surface, "guest", None) \
            else None
        if guest_dock is None or not getattr(guest_dock, "docked",
                                             False):
            return PsalmStanding(self.owner).enter(guest_dock)
        standing, refusal = self._psalm_standing(latitude_store)
        if refusal is not None:
            return refusal
        return standing.enter(guest_dock)

    def psalm_resume(self, guest: str, session_id: str,
                     latitude_store: Any = None,
                     latitude_subject: Optional[str] = None
                     ) -> Dict[str, Any]:
        # Subject mismatch (PSALM-08) refuses whole before any
        # Nursery read, exactly as PsalmStanding orders it.
        if latitude_subject is not None \
                and latitude_subject != guest:
            from .psalm_standing import PsalmStanding
            return PsalmStanding(self.owner).resume(
                guest, session_id,
                latitude_subject=latitude_subject)
        standing, refusal = self._psalm_standing(latitude_store)
        if refusal is not None:
            return refusal
        return standing.resume(
            guest, session_id, latitude_subject=latitude_subject)
