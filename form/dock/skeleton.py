#!/usr/bin/env python3
"""Blank Matrix skeleton — the empty core everything docks into.

Ace ruling 2026-12-21: floor first, perfect before moving on; functional
only, mapping the realm of thought. Floor model:
  Alpha  beyond beginning/end — infinity both ways, everything that could
         exist; fractal down to a finite thought (entry AND seal, one door)
  Delta  change — every change checkpointed and receipted
  Omega  limit / definition of done — bounds stated, checkable
  Omni   one is all, all is one — whole field visible at once, synchronicity
  Like attracts like — resonance/harmony pulls similar together (declared
         affinity tags here; scoring lives in resonance/verita, not merged)

Core never docks, never removed: Floor + empty Plane + Nursery (PENDING
gate) + receipt log + owner. Everything else is a block docking through
ONE port standard, five kinds: persona, ai, info, component, adapter.

Fit is mechanical. A block docks only if its manifest declares:
  Alpha: entry + seal (how it opens, how it closes)
  Delta: receipts=True (its changes are receipted)
  Omega: bounds (max_items / quota — a stated limit, definition of done)
  Omni:  visible=True (shows in whole-field assembly report)
Authority NEVER increases by docking. Never-tier (confirm, grant, learn,
owner-rebind, credentials) is refused in any manifest, any kind.
AI/info blocks land PENDING; human confirms what becomes true.
"""
from __future__ import annotations

import copy
import math
import re
from typing import Any, Dict, List, Optional

from form.mandell.floor import FLOOR, assert_floor_intact

KINDS = ("persona", "ai", "info", "component", "adapter")
NEVER = ("confirm", "grant", "learn", "owner_rebind", "credentials",
         "commit", "teach", "approve", "issue_grant", "apply_learning",
         "set_owner", "credential", "execute", "lock", "write")
_ID_OK = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:\-]{0,95}$")
MAX_BLOCKS = 256
MAX_BOUNDS = 32
MAX_OFFERS = 64
MAX_AFFINITY = 64
_RESERVED = ("status","authority_granted","session_origin","owner","seq","floor")
_ALLOWED_KEYS = {"id","kind","entry","seal","receipts","bounds","visible","offers","authority","landing","affinity","floor"}


def _refuse(reason: str, **kw) -> Dict[str, Any]:
    return {"ok": False, "reason": reason, **kw}


class BlankMatrix:
    """Empty matrix: floor + Plane + Nursery + ports + receipts + owner."""

    def __init__(self, owner: str):
        if not isinstance(owner, str) or not owner.strip():
            raise ValueError("owner required")
        assert_floor_intact()
        from form.dell_matrix.nursery import Nursery
        from form.dell_matrix.plane import Plane
        self.owner = owner.strip()
        self.floor = list(FLOOR)
        self.plane = Plane()          # empty field
        self.nursery = Nursery()      # in-memory PENDING gate, no path
        self.ports: Dict[str, Dict[str, Any]] = {k: {} for k in KINDS}
        self.receipts: List[Dict[str, Any]] = []
        self._seq = 0
        self._ai_sessions: Dict[str, Any] = {}
        self._receipt("alpha_open", {"owner": self.owner,
                                     "floor": list(FLOOR)})

    # -- Delta: every change receipted ------------------------------------
    def _receipt(self, act: str, detail: Dict[str, Any]) -> Dict[str, Any]:
        self._seq += 1
        r = {**detail, "seq": self._seq, "act": act, "owner": self.owner,
             "floor": list(FLOOR)}
        self.receipts.append(r)
        return copy.deepcopy(r)

    # -- mechanical fit check ---------------------------------------------
    def _fit(self, m: Any) -> Optional[str]:
        if not isinstance(m, dict):
            return "manifest_not_dict"
        bid, kind = m.get("id"), m.get("kind")
        if not isinstance(bid, str) or not _ID_OK.match(bid):
            return "bad_id"
        if kind not in KINDS:
            return f"unknown_kind:{kind}"
        unknown = set(m) - _ALLOWED_KEYS
        if unknown:
            return f"unknown_manifest_keys:{','.join(sorted(map(str, unknown)))}"
        try:
            assert_floor_intact(m.get("floor", list(FLOOR)))
        except RuntimeError:
            return "floor_mismatch"
        # Alpha: entry and seal declared (one door both ways)
        if not isinstance(m.get("entry"), str) or not m["entry"].strip():
            return "alpha_entry_undeclared"
        if not isinstance(m.get("seal"), str) or not m["seal"].strip():
            return "alpha_seal_undeclared"
        # Delta: changes receipted
        if m.get("receipts") is not True:
            return "delta_receipts_undeclared"
        # Omega: stated bound / definition of done
        bounds = m.get("bounds")
        if not isinstance(bounds, dict) or not bounds:
            return "omega_bounds_undeclared"
        if len(bounds) > MAX_BOUNDS:
            return "omega_bounds_too_many"
        for k, v in bounds.items():
            if not isinstance(k, str) or not k.strip():
                return "omega_bound_invalid:key"
            if (not isinstance(v, (int, float)) or isinstance(v, bool)
                    or not math.isfinite(v) or v <= 0 or v > 10**12):
                return f"omega_bound_invalid:{k}"
        # Omni: visible in whole-field report
        if m.get("visible") is not True:
            return "omni_visibility_undeclared"
        # Authority never increases by docking; never-tier refused
        raw_offers = m.get("offers") or []
        if not isinstance(raw_offers, (list, tuple)) or len(raw_offers) > MAX_OFFERS:
            return "offers_invalid"
        if any(not isinstance(x, str) for x in raw_offers):
            return "offers_invalid"
        offers = [x.strip().lower().replace("-", "_").replace(".", "_")
                  .replace(":", "_").removeprefix("dellmatrix_")
                  for x in raw_offers]
        bad = [x for x in offers if x in NEVER]
        if bad:
            return f"never_tier_offered:{','.join(sorted(bad))}"
        aff = m.get("affinity") or []
        if (not isinstance(aff, (list, tuple)) or len(aff) > MAX_AFFINITY
                or any(not isinstance(x, str) or not x.strip() or len(x) > 96
                       for x in aff)):
            return "affinity_invalid"
        auth = m.get("authority")
        if auth is not None:
            if not isinstance(auth, str) or auth.strip().lower() not in ("none", "read", "propose"):
                return f"authority_increase_refused:{auth}"
        if kind in ("ai", "info", "adapter") and m.get("landing", "pending") != "pending":
            return "ai_info_adapter_must_land_pending"
        if len(m["entry"]) > 512 or len(m["seal"]) > 512:
            return "alpha_entry_seal_too_long"
        return None

    def dock(self, manifest: Dict[str, Any]) -> Dict[str, Any]:
        assert_floor_intact()
        err = self._fit(manifest)
        if err:
            r = self._receipt("dock_refused", {"reason": err,
                                               "id": manifest.get("id")
                                               if isinstance(manifest, dict)
                                               else None})
            return _refuse(err, receipt=r)
        bid, kind = manifest["id"], manifest["kind"]
        if any(bid in p for p in self.ports.values()):
            r = self._receipt("dock_refused", {"reason": "already_docked", "id": bid})
            return _refuse("already_docked", id=bid, receipt=r)
        if sum(len(p) for p in self.ports.values()) >= MAX_BLOCKS:
            r = self._receipt("dock_refused", {"reason": "omega_max_blocks", "id": bid})
            return _refuse("omega_max_blocks", limit=MAX_BLOCKS, receipt=r)
        block = {k: copy.deepcopy(v) for k, v in manifest.items()
                 if k in _ALLOWED_KEYS}
        block["status"] = "pending" if kind in ("ai", "info", "adapter") else "docked"
        if isinstance(block.get("affinity"), (list, tuple)):
            block["affinity"] = sorted({x.strip().lower() for x in block["affinity"]})
        block["authority_granted"] = "none"  # docking grants nothing
        self.ports[kind][bid] = block
        r = self._receipt("dock", {"id": bid, "kind": kind,
                                   "status": block["status"],
                                   "affinity": list(block.get("affinity") or [])})
        return {"ok": True, "id": bid, "kind": kind,
                "status": block["status"], "receipt": r}

    def undock(self, kind: str, bid: str) -> Dict[str, Any]:
        if (not isinstance(kind, str) or not isinstance(bid, str)
                or kind not in KINDS or bid not in self.ports.get(kind, {})):
            r = self._receipt("undock_refused", {"reason": "not_docked",
                                                  "kind": str(kind), "id": str(bid)})
            return _refuse("not_docked", kind=kind, id=bid, receipt=r)
        block = self.ports[kind][bid]
        # Alpha seal: real mechanism closes, not just the manifest.
        if kind == "ai" and bid in self._ai_sessions:
            try:
                self._ai_sessions[bid].call_tool("dellmatrix_undock", {})
            finally:
                del self._ai_sessions[bid]
        if kind == "persona" and hasattr(self, "_bimo"):
            slot, pid = block.get("slot"), block.get("persona_id")
            if slot and self._bimo.slots.get(slot) == pid:
                self._bimo.undock(slot)
        del self.ports[kind][bid]
        r = self._receipt("undock", {"id": bid, "kind": kind})
        return {"ok": True, "id": bid, "kind": kind, "receipt": r}

    # -- Omni: whole field at once ----------------------------------------
    def assembly(self) -> Dict[str, Any]:
        assert_floor_intact()
        return {
            "owner": self.owner, "floor": list(FLOOR),
            "plane_units": len(self.plane.units),
            "nursery_pending": len(self.nursery.proposals),
            "ports": {k: sorted(v) for k, v in self.ports.items()},
            "blocks": {k: [copy.deepcopy(b) for b in v.values()]
                       for k, v in self.ports.items()},
            "receipts": len(self.receipts),
        }

    def resonate(self, affinity: str) -> List[str]:
        """Like attracts like: docked blocks sharing an affinity tag.
        Declaration-level only; scoring stays in resonance/verita."""
        if not isinstance(affinity, str):
            return []
        return sorted(b["id"] for p in self.ports.values()
                      for b in p.values()
                      if b.get("status") == "docked"
                      and affinity in (b.get("affinity") or []))

    # -- wrap real mechanisms ---------------------------------------------
    def _precheck(self, bid: str) -> Optional[Dict[str, Any]]:
        """Duplicate/cap check BEFORE touching any real mechanism."""
        if any(bid in port for port in self.ports.values()):
            r = self._receipt("dock_refused", {"reason": "already_docked", "id": bid})
            return _refuse("already_docked", id=bid, receipt=r)
        if sum(len(x) for x in self.ports.values()) >= MAX_BLOCKS:
            r = self._receipt("dock_refused", {"reason": "omega_max_blocks", "id": bid})
            return _refuse("omega_max_blocks", limit=MAX_BLOCKS, receipt=r)
        return None

    def dock_persona(self, slot: str, persona_id: str) -> Dict[str, Any]:
        """Real BIMO persona dock behind the one manifest standard.
        Pre-checked, slot-normalized, rolled back on refusal; an
        occupied slot's old block is undocked atomically (seal)."""
        if not isinstance(slot, str) or not isinstance(persona_id, str):
            r = self._receipt("dock_refused", {"reason": "bad_persona_input"})
            return _refuse("bad_persona_input", receipt=r)
        slot_n = slot.lower().strip()
        from form.dell_matrix.personas import BIMOBody, normalize_persona_id
        if not hasattr(self, "_bimo"):
            self._bimo = BIMOBody()
        pid = normalize_persona_id(persona_id, layer=self._bimo.layer)
        if slot_n not in self._bimo.slots or not pid:
            r = self._receipt("dock_refused", {"reason": "unknown_slot_or_persona",
                                               "slot": slot_n})
            return _refuse("unknown_slot_or_persona", receipt=r)
        bid = f"persona:{slot_n}:{pid}"
        pre = self._precheck(bid)
        if pre:
            return pre
        # Occupied slot: seal old block first so ports never diverge.
        for old in list(self.ports["persona"].values()):
            if old.get("slot") == slot_n:
                self.undock("persona", old["id"])
        prev = self._bimo.slots.get(slot_n)
        res = self._bimo.dock(slot_n, pid)
        if not res.get("ok"):
            r = self._receipt("dock_refused", {"reason": res.get("reason", "persona_dock_failed")})
            return _refuse(res.get("reason", "persona_dock_failed"), receipt=r)
        out = self.dock({
            "id": bid, "kind": "persona",
            "entry": f"bimo slot {slot_n}", "seal": f"undock {slot_n}",
            "receipts": True, "bounds": {"slots": 1}, "visible": True,
            "offers": ["method"], "authority": "none",
            "affinity": [slot_n]})
        if not out.get("ok"):  # roll BIMO back — no leak, no eviction
            self._bimo.slots[slot_n] = prev
            return out
        self.ports["persona"][bid]["slot"] = slot_n
        self.ports["persona"][bid]["persona_id"] = pid
        return out

    def dock_ai_guest(self, guest: str, state_dir: Optional[str] = None) -> Dict[str, Any]:
        """Real GuestDock (propose-tier, PENDING only) behind standard.
        Session is RETAINED in _ai_sessions (never in the block, so
        assembly deep-copy cannot clone it) and closed on undock.
        state_dir=None means GuestDock's canonical owner state dir —
        proposals land in the owner's real Nursery file; pass an
        explicit state_dir to isolate. Docking grants nothing new."""
        if not isinstance(guest, str):
            r = self._receipt("dock_refused", {"reason": "bad_guest_input"})
            return _refuse("bad_guest_input", receipt=r)
        bid = f"ai:{guest}"
        pre = self._precheck(bid)
        if pre:
            return pre
        from form.dock.session import GuestDock
        try:
            session = GuestDock(self.owner, guest, state_dir=state_dir)
        except ValueError as e:
            r = self._receipt("dock_refused", {"reason": str(e), "id": bid})
            return _refuse(str(e), receipt=r)
        out = self.dock({
            "id": bid, "kind": "ai",
            "entry": "host-established guest session",
            "seal": "undock closes session",
            "receipts": True, "bounds": {"pending_quota": 50},
            "visible": True, "offers": ["read", "propose"],
            "authority": "propose", "landing": "pending",
            "affinity": ["guest"]})
        if not out.get("ok"):
            session.call_tool("dellmatrix_undock", {})
            return out
        self._ai_sessions[bid] = session
        self.ports["ai"][bid]["session_origin"] = session.origin
        out["session_origin"] = session.origin
        out["confirm_tool_exists"] = hasattr(session, "confirm")
        return out
