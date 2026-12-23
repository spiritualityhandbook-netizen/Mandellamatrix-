#!/usr/bin/env python3
"""Dock composition — data classes, 12 seats, skill leases, rooms.

eiy-147 area 12 / E3-E1 (SANDBOX_THE_DOCK named builds, relevant +
not-done per user ruling 2026-12-22 09:15 CST). December dock covers
grant-bound execute + PENDING proposals (session/grants/library);
composition — who may perceive what, how seats group, which seat
holds which skill, what may leave a sandbox room, how demand maps
to seats — had no mechanism. This module is that layer, and only
that layer:

- Data-class registry enforced at perception. Classes are derived
  from existing authorities, not invented surfaces: capability
  manifest (manifest.py read tier), own proposals + receipts
  (session.py guest-scoped reads), owner state (host/read tier),
  credential + grant handle (NEVER perceivable by a docked seat —
  grants.py: the handle never enters receipts/logs/describe;
  skeleton NEVER tier). Unknown class refuses; perceiving a class
  grants no act tier.
- 12-seat manager: seat = {system, provider, model, tier} (docked-AI
  study 2026-12-21, seats-not-blobs), at most MAX_SEATS docked,
  sections + loadouts are named validated groupings of docked
  seats. Composition tier is none/read/propose only — execute stays
  owner-only grant-bound in grants.py/session.py, never here.
- Skill registry + clash classes + lease ledger: a seat may lease
  only a skill it offers; never-tier skills refuse (skeleton.NEVER
  is the single authority); exclusive/shared clash classes are
  named on refusal; every lease/release is receipted. A lease is
  coordination, not permission — it grants no authority.
- Sandbox rooms with knowledge-only egress: room members are
  docked seats; egress is limited to knowledge classes
  (own_proposals, receipts, capability_manifest). Owner state,
  credentials and grant handles never leave a room.
- Demand Beat allocator: deterministic allocation PLAN from demand
  signals (measurement/planning only, like hcn/heartbeat.py; it
  executes nothing and grants nothing), unknown systems named,
  never silently dropped or invented.

Authority NEVER increases by docking, perceiving, leasing,
grouping, rooming, or allocating. Confirm/grant/learn do not exist
here. In-memory composition state only: persistence, transport and
provider calls belong to their existing authorities and are not
duplicated here.
"""
from __future__ import annotations

import copy
import math
import re
from typing import Any, Dict, List, Optional

from form.dock.skeleton import NEVER

MAX_SEATS = 12
MAX_PERCEIVES = 16
MAX_OFFERS = 64
MAX_LOADOUTS = 64
MAX_ROOMS = 64
_TIERS = ("none", "read", "propose")
_TIER_RANK = {t: i for i, t in enumerate(_TIERS)}
_ID_OK = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:\-]{0,95}$")

# perception: never | knowledge (sandbox-egressable) | tiered
# min_tier applies to tiered/knowledge classes at dock time.
DATA_CLASSES: Dict[str, Dict[str, Any]] = {
    "capability_manifest": {"perception": "knowledge", "min_tier": "none",
                            "source": "form/dock/manifest.py read tier"},
    "own_proposals": {"perception": "knowledge", "min_tier": "propose",
                      "source": "form/dock/session.py guest-scoped list"},
    "receipts": {"perception": "knowledge", "min_tier": "read",
                 "source": "form/dock/session.py guest-scoped receipts"},
    "owner_state": {"perception": "tiered", "min_tier": "read",
                    "source": "host/read tier; never sandbox egress"},
    "credential": {"perception": "never", "min_tier": None,
                   "source": "skeleton NEVER tier"},
    "grant_handle": {"perception": "never", "min_tier": None,
                     "source": "form/dock/grants.py handle law"},
}
KNOWLEDGE_CLASSES = tuple(
    k for k, v in DATA_CLASSES.items() if v["perception"] == "knowledge")


def data_class_registry() -> Dict[str, Dict[str, Any]]:
    """Deep copy: callers cannot mutate the registry authority."""
    return copy.deepcopy(DATA_CLASSES)


def _norm_skill(s: Any) -> Optional[str]:
    if not isinstance(s, str) or not s.strip() or len(s) > 96:
        return None
    return s.strip().lower().replace("-", "_").replace(".", "_") \
        .replace(":", "_").removeprefix("dellmatrix_")


def _refuse(reason: str, **kw) -> Dict[str, Any]:
    return {"ok": False, "reason": reason, "authority_granted": "none", **kw}


class DockComposition:
    """Composition state for one owner's dock. Host-established
    owner; nothing in seat input can rebind it or raise authority."""

    def __init__(self, owner: str):
        if not isinstance(owner, str) or not owner.strip():
            raise ValueError("owner required")
        self.owner = owner.strip()
        self._seats: Dict[str, Dict[str, Any]] = {}
        self._leases: Dict[str, Dict[str, str]] = {}  # skill -> {system: mode}
        self._loadouts: Dict[str, Dict[str, Any]] = {}
        self._rooms: Dict[str, Dict[str, Any]] = {}
        self.receipts: List[Dict[str, Any]] = []
        self._seq = 0

    def _receipt(self, act: str, detail: Dict[str, Any]) -> Dict[str, Any]:
        self._seq += 1
        r = {**detail, "seq": self._seq, "act": act, "owner": self.owner}
        self.receipts.append(r)
        return copy.deepcopy(r)

    # -- seats ------------------------------------------------------------
    def dock_seat(self, seat: Any) -> Dict[str, Any]:
        if not isinstance(seat, dict):
            return _refuse("seat_not_dict")
        system = seat.get("system")
        if not isinstance(system, str) or not _ID_OK.match(system):
            return _refuse("bad_system")
        for field in ("provider", "model"):
            v = seat.get(field)
            if not isinstance(v, str) or not v.strip() or len(v) > 96:
                return _refuse(f"bad_{field}")
        tier = seat.get("tier", "none")
        if tier not in _TIERS:
            return _refuse(f"authority_increase_refused:{tier}")
        perceives = seat.get("perceives") or []
        if not isinstance(perceives, (list, tuple)) \
                or len(perceives) > MAX_PERCEIVES:
            return _refuse("perceives_invalid")
        for cls in perceives:
            if cls not in DATA_CLASSES:
                return _refuse(f"unknown_data_class:{cls}")
            spec = DATA_CLASSES[cls]
            if spec["perception"] == "never":
                return _refuse(f"never_data_class:{cls}")
            if _TIER_RANK[tier] < _TIER_RANK[spec["min_tier"]]:
                return _refuse(
                    f"data_class_tier:{cls}_needs_{spec['min_tier']}")
        raw_offers = seat.get("offers") or []
        if not isinstance(raw_offers, (list, tuple)) \
                or len(raw_offers) > MAX_OFFERS:
            return _refuse("offers_invalid")
        offers = [_norm_skill(x) for x in raw_offers]
        if any(o is None for o in offers):
            return _refuse("offers_invalid")
        bad = sorted({o for o in offers if o in NEVER})
        if bad:
            return _refuse(f"never_tier_offered:{','.join(bad)}")
        if system in self._seats:
            return _refuse("already_docked", system=system)
        if len(self._seats) >= MAX_SEATS:
            r = self._receipt("dock_seat_refused",
                              {"reason": "omega_max_seats", "system": system})
            return _refuse("omega_max_seats", limit=MAX_SEATS, receipt=r)
        record = {
            "system": system, "provider": seat["provider"].strip(),
            "model": seat["model"].strip(), "tier": tier,
            "perceives": sorted(set(perceives)),
            "offers": sorted(set(offers)),
            "authority_granted": "none",  # docking grants nothing
        }
        self._seats[system] = record
        r = self._receipt("dock_seat", {"system": system, "tier": tier,
                                        "perceives": record["perceives"]})
        return {"ok": True, "system": system,
                "authority_granted": "none", "receipt": r}

    def undock_seat(self, system: Any) -> Dict[str, Any]:
        if not isinstance(system, str) or system not in self._seats:
            return _refuse("not_docked", system=str(system))
        released = []
        for skill, holders in list(self._leases.items()):
            if system in holders:
                del holders[system]
                released.append(skill)
                if not holders:
                    del self._leases[skill]
        del self._seats[system]
        r = self._receipt("undock_seat", {"system": system,
                                          "leases_released": sorted(released)})
        return {"ok": True, "system": system, "receipt": r}

    def seats(self) -> Dict[str, Dict[str, Any]]:
        return copy.deepcopy(self._seats)

    def perceive(self, system: Any, data_class: Any) -> Dict[str, Any]:
        """Perception check only: may this seat see this class?
        Returns no data and grants no act tier."""
        seat = self._seats.get(system) if isinstance(system, str) else None
        if seat is None:
            return _refuse("not_docked", system=str(system))
        if data_class not in DATA_CLASSES:
            return _refuse(f"unknown_data_class:{data_class}")
        if DATA_CLASSES[data_class]["perception"] == "never":
            return _refuse(f"never_data_class:{data_class}")
        if data_class not in seat["perceives"]:
            return _refuse(f"not_declared_at_dock:{data_class}")
        return {"ok": True, "system": system, "data_class": data_class,
                "authority_granted": "none"}

    # -- skill leases -------------------------------------------------------
    def lease_skill(self, system: Any, skill: Any, mode: Any) -> Dict[str, Any]:
        seat = self._seats.get(system) if isinstance(system, str) else None
        if seat is None:
            return _refuse("not_docked", system=str(system))
        norm = _norm_skill(skill)
        if norm is None:
            return _refuse("skill_invalid")
        if norm in NEVER:
            return _refuse(f"never_tier_skill:{norm}")
        if mode not in ("exclusive", "shared"):
            return _refuse(f"lease_mode_invalid:{mode}")
        if norm not in seat["offers"]:
            return _refuse(f"skill_not_offered:{norm}", system=system)
        holders = self._leases.get(norm, {})
        if system in holders:
            return _refuse("already_leased", system=system, skill=norm)
        for holder, held_mode in holders.items():
            clash = f"{held_mode}_vs_{mode}"
            if held_mode == "exclusive" or mode == "exclusive":
                r = self._receipt("lease_refused",
                                  {"system": system, "skill": norm,
                                   "clash": clash, "holder": holder})
                return _refuse(f"skill_clash:{clash}", clash=clash,
                               holder=holder, skill=norm, receipt=r)
        self._leases.setdefault(norm, {})[system] = mode
        r = self._receipt("lease", {"system": system, "skill": norm,
                                    "mode": mode})
        return {"ok": True, "system": system, "skill": norm, "mode": mode,
                "authority_granted": "none", "receipt": r}

    def release_skill(self, system: Any, skill: Any) -> Dict[str, Any]:
        norm = _norm_skill(skill)
        holders = self._leases.get(norm or "", {})
        if not isinstance(system, str) or system not in holders:
            return _refuse("not_leased", system=str(system), skill=norm)
        del holders[system]
        if not holders:
            del self._leases[norm]
        r = self._receipt("lease_release", {"system": system, "skill": norm})
        return {"ok": True, "system": system, "skill": norm, "receipt": r}

    def leases(self) -> Dict[str, Dict[str, str]]:
        return copy.deepcopy(self._leases)

    # -- sections / loadouts --------------------------------------------------
    def define_loadout(self, name: Any, systems: Any,
                       section: Any = None) -> Dict[str, Any]:
        if not isinstance(name, str) or not _ID_OK.match(name):
            return _refuse("bad_loadout_name")
        if section is not None and (not isinstance(section, str)
                                    or not _ID_OK.match(section)):
            return _refuse("bad_section")
        if not isinstance(systems, (list, tuple)) or not systems \
                or len(systems) > MAX_SEATS:
            return _refuse("loadout_systems_invalid")
        if len(set(map(str, systems))) != len(systems):
            return _refuse("loadout_duplicate_seat")
        missing = [s for s in systems if s not in self._seats]
        if missing:
            return _refuse(f"loadout_seat_not_docked:{missing[0]}")
        if name not in self._loadouts and len(self._loadouts) >= MAX_LOADOUTS:
            return _refuse("omega_max_loadouts", limit=MAX_LOADOUTS)
        record = {"name": name, "section": section,
                  "systems": list(systems), "authority_granted": "none"}
        self._loadouts[name] = record
        r = self._receipt("loadout", {"name": name, "section": section,
                                      "systems": list(systems)})
        return {"ok": True, **copy.deepcopy(record), "receipt": r}

    def loadouts(self) -> Dict[str, Dict[str, Any]]:
        return copy.deepcopy(self._loadouts)

    # -- sandbox rooms --------------------------------------------------------
    def open_room(self, room: Any, systems: Any) -> Dict[str, Any]:
        if not isinstance(room, str) or not _ID_OK.match(room):
            return _refuse("bad_room")
        if not isinstance(systems, (list, tuple)) or not systems \
                or len(systems) > MAX_SEATS:
            return _refuse("room_systems_invalid")
        if len(set(map(str, systems))) != len(systems):
            return _refuse("room_duplicate_seat")
        missing = [s for s in systems if s not in self._seats]
        if missing:
            return _refuse(f"room_seat_not_docked:{missing[0]}")
        if room not in self._rooms and len(self._rooms) >= MAX_ROOMS:
            return _refuse("omega_max_rooms", limit=MAX_ROOMS)
        self._rooms[room] = {"room": room, "systems": list(systems),
                             "egress": list(KNOWLEDGE_CLASSES),
                             "authority_granted": "none"}
        r = self._receipt("room_open", {"room": room,
                                        "systems": list(systems)})
        return {"ok": True, "room": room, "egress": list(KNOWLEDGE_CLASSES),
                "authority_granted": "none", "receipt": r}

    def room_egress(self, room: Any, data_class: Any) -> Dict[str, Any]:
        """Knowledge-only egress: proposals/receipts/manifest may
        leave a room; owner state and never-classes may not."""
        if not isinstance(room, str) or room not in self._rooms:
            return _refuse("room_not_open", room=str(room))
        if data_class not in DATA_CLASSES:
            return _refuse(f"unknown_data_class:{data_class}")
        if data_class not in KNOWLEDGE_CLASSES:
            return _refuse(f"egress_not_knowledge:{data_class}", room=room)
        return {"ok": True, "room": room, "data_class": data_class,
                "authority_granted": "none"}

    # -- Demand Beat allocator --------------------------------------------------
    def demand_beat(self, signals: Any) -> Dict[str, Any]:
        """Deterministic allocation plan: docked seats ranked by
        demand (desc, system asc tie-break). Planning only —
        executes nothing, grants nothing. Unknown systems are
        named, never allocated or silently dropped."""
        if not isinstance(signals, dict):
            return _refuse("signals_not_dict")
        unknown, ranked = [], []
        for system, demand in signals.items():
            if not isinstance(demand, (int, float)) \
                    or isinstance(demand, bool) \
                    or not math.isfinite(demand) or demand < 0:
                return _refuse(f"demand_invalid:{system}")
            if system not in self._seats:
                unknown.append(str(system))
            else:
                ranked.append({"system": system, "demand": demand})
        ranked.sort(key=lambda x: (-x["demand"], x["system"]))
        r = self._receipt("demand_beat",
                          {"allocation": [x["system"] for x in ranked],
                           "unknown_systems": sorted(unknown)})
        return {"ok": True, "allocation": ranked[:MAX_SEATS],
                "unknown_systems": sorted(unknown),
                "authority_granted": "none", "receipt": r}
