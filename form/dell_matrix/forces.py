#!/usr/bin/env python3
"""
Nature Forces — ported from src/forces/nature_forces.js into form/.

Modular matrices: water · growth · breath · gravity · time · weather · space
Forces snap into the main matrix, affect growth/resonance, and evolve with use.
Every tick starts with body_pulse (organ sense) so circulation knows the body.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
import copy
import math
import time


FORCE_TYPES = ("water", "growth", "breath", "gravity", "time", "weather", "space")

_STAGES = ["seed", "sprout", "stem", "branch", "leaf", "fruit"]

# eiy-147 lane C: the resonance log bound is stated, and every event
# dropped past it is receipted in resonance_dropped — never silent.
RESONANCE_LOG_BOUND = 80
WEATHER_CONDITIONS = ("clear", "rain", "storm", "fog")
BREATH_PHASES = ("inhale", "exhale")


class ForceRestoreError(ValueError):
    """Typed refusal: a present forces payload is malformed.

    Raised instead of raw ValueError/TypeError/AttributeError or
    silent coercion (string numbers, bools, NaN/inf, float cycle
    truncation, invalid weather/phase, char-split active). The
    persist boundary already converts any from_dict failure into
    ProgramLoadError before binding (P0-S), so this stays
    fail-closed end to end. Malformed *records* keep the designed
    skip normalization, now receipted in restore_receipt.
    """


def _section(data, name):
    if name not in data:
        return {}
    v = data[name]
    if not isinstance(v, dict):
        raise ForceRestoreError(
            f"forces.{name} is not an object (got {type(v).__name__})")
    return v


def _finite_float(section, key, default, where):
    if key not in section:
        return float(default)
    v = section[key]
    if isinstance(v, bool) or not isinstance(v, (int, float)) \
            or not math.isfinite(v):
        raise ForceRestoreError(
            f"forces.{where}.{key} is not a finite number: {v!r}")
    return float(v)


def _nonneg_int(section, key, default, where):
    if key not in section:
        return int(default)
    v = section[key]
    if isinstance(v, bool) or not isinstance(v, int) or v < 0:
        raise ForceRestoreError(
            f"forces.{where}.{key} is not a non-negative integer: {v!r}")
    return v


def _body_pulse_safe() -> Dict[str, Any]:
    try:
        from form.dell_matrix.matrix_body import body_pulse
        return body_pulse()
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}", "missing": [], "decisions": []}


@dataclass
class ForceMatrix:
    name: str = "Force"
    type: str = "custom"
    intensity: float = 0.5
    description: str = ""
    active: bool = True
    evolution_level: float = 1.0
    resonance_log: List[Dict[str, Any]] = field(default_factory=list)
    resonance_dropped: int = 0

    def record(self, event: Dict[str, Any]) -> None:
        e = dict(event)
        e.setdefault("ts", time.time())
        e["intensity"] = self.intensity
        self.resonance_log.append(e)
        overflow = len(self.resonance_log) - RESONANCE_LOG_BOUND
        if overflow > 0:
            self.resonance_log = self.resonance_log[-RESONANCE_LOG_BOUND:]
            self.resonance_dropped += overflow

    def evolve(self, amount: float = 0.05) -> float:
        self.evolution_level = round(self.evolution_level + amount, 3)
        self.intensity = min(1.0, self.intensity + amount * 0.1)
        return self.evolution_level

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "type": self.type,
            "intensity": round(self.intensity, 3),
            "description": self.description,
            "active": self.active,
            "evolution_level": self.evolution_level,
            "resonance_count": len(self.resonance_log),
            "resonance_bound": RESONANCE_LOG_BOUND,
            "resonance_dropped": self.resonance_dropped,
            "resonance_truncated": self.resonance_dropped > 0,
            "counts_only": True,
        }


@dataclass
class WaterForce(ForceMatrix):
    streams: List[Dict[str, Any]] = field(default_factory=list)
    pools: List[Dict[str, Any]] = field(default_factory=list)

    def __post_init__(self):
        self.name = "Water"
        self.type = "water"
        if not self.description:
            self.description = "Ideas flow like water. Streams merge into rivers."
        if self.intensity == 0.5:
            self.intensity = 0.7

    def _next_id(self, prefix: str) -> str:
        """The next stream/river id. Historically len-based, which
        is exact while records are never removed; after the Water
        persistence repair, records survive reload, so minting
        additionally skips any id already present — an identifier
        is never reused while its record lives."""
        n = len(self.streams) + 1
        taken = {s.get("id") for s in self.streams}
        while f"{prefix}-{n}" in taken:
            n += 1
        return f"{prefix}-{n}"

    def flow(self, idea: str, source: str = "local") -> Dict[str, Any]:
        stream = {
            "id": self._next_id("stream"),
            "idea": str(idea)[:80],
            "source": source,
            "volume": 1.0,
            "form": "stream",
            "merges": [],
        }
        self.streams.append(stream)
        self.record({"type": "flow", "idea": stream["idea"]})
        return stream

    def merge_last_two(self) -> Optional[Dict[str, Any]]:
        active = [s for s in self.streams if s.get("form") in ("stream", "river")]
        if len(active) < 2:
            return None
        a, b = active[-2], active[-1]
        merged = {
            "id": self._next_id("river"),
            "idea": f"{a['idea']} ⇄ {b['idea']}",
            "source": "merge",
            "volume": a["volume"] + b["volume"],
            "form": "river",
            "parents": [a["id"], b["id"]],
            "merges": [],
        }
        self.streams.append(merged)
        self.evolve(0.08)
        self.record({"type": "merge", "result": merged["idea"]})
        return merged

    def settle(self, stream_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        stream = None
        if stream_id:
            stream = next((s for s in self.streams if s["id"] == stream_id), None)
        elif self.streams:
            stream = self.streams[-1]
        if not stream:
            return None
        stream["form"] = "pool"
        self.pools.append(stream)
        self.record({"type": "settle", "id": stream["id"]})
        return stream


@dataclass
class GrowthForce(ForceMatrix):
    plants: List[Dict[str, Any]] = field(default_factory=list)

    def __post_init__(self):
        self.name = "Growth"
        self.type = "growth"
        if not self.description:
            self.description = "Ideas grow like trees: seed → sprout → stem → branch → leaf → fruit"
        if self.intensity == 0.5:
            self.intensity = 0.65

    def plant(self, idea: str, planter: str = "Operator",
              unit_id: str = None) -> Dict[str, Any]:
        full = str(idea)
        uid = str(unit_id) if unit_id else None
        # SM-39: when a unit id is supplied it IS the identity —
        # two distinct units sharing one identical full label are
        # two plants, and re-planting the same unit returns its
        # own record. Without a unit id, the DIR-T2-R2 (C-Q3)
        # label rule below applies unchanged, but only against
        # other label-keyed records: a label-only call must not
        # collapse into a uid-keyed record it cannot prove is its.
        if uid:
            for existing in self.plants:
                if existing.get("unit_id") == uid:
                    return existing
        else:
            # DIR-T2-R2 (C-Q3): one exact identity = one plant record.
            # Re-planting an identity that already exists returns its
            # record instead of appending a divergent duplicate — dedupe
            # call sites compare full labels against truncated keys and
            # would otherwise re-plant long labels on every invocation.
            for existing in self.plants:
                if existing.get("unit_id"):
                    continue
                known_full = existing.get("idea_full")
                if known_full:
                    if known_full == full:
                        return existing
                elif existing.get("idea") == full:
                    return existing
        plant = {
            "id": f"plant-{len(self.plants)+1}",
            "idea": full[:80],
            # Exact identity retained alongside the truncated
            # display key (C-Q3): the growth lens may attribute a
            # stage only where identity is proven, never by prefix.
            "idea_full": full,
            "planter": planter,
            "stage": "seed",
            "height": 0.0,
            "age": 0,
            "history": [{"stage": "seed"}],
        }
        if uid:
            plant["unit_id"] = uid
        self.plants.append(plant)
        self.record({"type": "planted", "idea": plant["idea"]})
        return plant

    def grow_all(self, amount: float = 0.4) -> List[Dict[str, Any]]:
        grown = []
        for plant in self.plants:
            plant["age"] += 1
            plant["height"] = round(plant["height"] + amount * self.intensity, 2)
            idx = _STAGES.index(plant["stage"]) if plant["stage"] in _STAGES else 0
            threshold = (idx + 1) * 1.5
            if plant["height"] >= threshold and idx < len(_STAGES) - 1:
                plant["stage"] = _STAGES[idx + 1]
                plant["history"].append({"stage": plant["stage"], "height": plant["height"]})
                self.evolve(0.05)
                self.record({"type": "growth-stage", "stage": plant["stage"]})
            grown.append(dict(plant))
        return grown

    def map(self) -> List[str]:
        art = {
            "seed": "·", "sprout": "🌱", "stem": "｜",
            "branch": "Ｙ", "leaf": "🌿", "fruit": "🍎",
        }
        # Restored legacy records may lack stage/height; render
        # honestly ('?' / 0) instead of crashing status().
        return [
            f"  {art.get(p.get('stage'), '?')} "
            f"{str(p.get('idea') or '')[:40]} "
            f"[{p.get('stage') or '?'} h={p.get('height', 0)}]"
            for p in self.plants
        ]


@dataclass
class BreathForce(ForceMatrix):
    phase: str = "inhale"
    cycle: int = 0

    def __post_init__(self):
        self.name = "Breath"
        self.type = "breath"
        if not self.description:
            self.description = "Inhale gathers. Exhale releases. Heartbeat is shared rhythm."
        if self.intensity == 0.5:
            self.intensity = 0.6

    def inhale(self, count: int = 0) -> Dict[str, Any]:
        self.phase = "inhale"
        self.cycle += 1
        self.record({"type": "inhale", "cycle": self.cycle, "count": count})
        return {"phase": "inhale", "cycle": self.cycle, "gathered": count}

    def exhale(self, count: int = 1) -> Dict[str, Any]:
        self.phase = "exhale"
        self.record({"type": "exhale", "cycle": self.cycle, "released": count})
        self.evolve(0.03)
        return {"phase": "exhale", "cycle": self.cycle, "released": count}

    def heartbeat(self, gathered: int = 0) -> Dict[str, Any]:
        inn = self.inhale(gathered)
        out = self.exhale(max(1, gathered // 2 or 1))
        return {"inhale": inn, "exhale": out}


@dataclass
class GravityForce(ForceMatrix):
    wells: List[Dict[str, Any]] = field(default_factory=list)

    def __post_init__(self):
        self.name = "Gravity"
        self.type = "gravity"
        if not self.description:
            self.description = "Heavy ideas pull others toward them."
        if self.intensity == 0.5:
            self.intensity = 0.55

    def set_wells_from_scores(self, nodes: List[Dict[str, Any]], top_n: int = 3) -> List[Dict[str, Any]]:
        ranked = sorted(nodes, key=lambda n: -float(n.get("score") or 0))[:top_n]
        self.wells = [
            {"id": n.get("id"), "label": n.get("label"), "mass": float(n.get("score") or 0) + 1.0}
            for n in ranked
        ]
        self.record({"type": "wells", "count": len(self.wells)})
        return list(self.wells)


@dataclass
class TimeForce(ForceMatrix):
    tick: int = 0

    def __post_init__(self):
        self.name = "Time"
        self.type = "time"
        if not self.description:
            self.description = "Everything ages. Cycles move only forward."

    def advance(self) -> int:
        self.tick += 1
        self.evolve(0.02)
        self.record({"type": "tick", "tick": self.tick})
        return self.tick


@dataclass
class WeatherForce(ForceMatrix):
    condition: str = "clear"  # clear | rain | storm | fog

    def __post_init__(self):
        self.name = "Weather"
        self.type = "weather"
        if not self.description:
            self.description = "Clear, rain (seeds), storm (shake), fog (reduced clarity)."

    def set_condition(self, condition: str) -> str:
        c = (condition or "clear").lower()
        if c not in WEATHER_CONDITIONS:
            c = "clear"
        self.condition = c
        self.record({"type": "weather", "condition": c})
        if c == "storm":
            self.evolve(0.04)
        return self.condition


@dataclass
class SpaceForce(ForceMatrix):
    def __post_init__(self):
        self.name = "Space"
        self.type = "space"
        if not self.description:
            self.description = "Negative space and voids between nodes — room to grow."


@dataclass
class ForceField:
    """All nature forces on a Program."""
    water: WaterForce = field(default_factory=WaterForce)
    growth: GrowthForce = field(default_factory=GrowthForce)
    breath: BreathForce = field(default_factory=BreathForce)
    gravity: GravityForce = field(default_factory=GravityForce)
    time: TimeForce = field(default_factory=TimeForce)
    weather: WeatherForce = field(default_factory=WeatherForce)
    space: SpaceForce = field(default_factory=SpaceForce)
    active: List[str] = field(default_factory=lambda: ["growth", "water", "breath"])
    # Receipt of the last from_dict restore: skipped malformed
    # records (section + reason) and unknown active names that were
    # preserved verbatim (loadfirst law) but named here, not hidden.
    restore_receipt: Dict[str, Any] = field(default_factory=lambda: {
        "skipped": [], "skipped_count": 0, "unknown_active": []})

    def get(self, force_type: str) -> Optional[ForceMatrix]:
        return getattr(self, force_type, None) if force_type in FORCE_TYPES else None

    def list_forces(self) -> List[Dict[str, Any]]:
        out = []
        for t in FORCE_TYPES:
            f = self.get(t)
            if f:
                d = f.to_dict()
                d["field_active"] = t in self.active
                out.append(d)
        return out

    def activate(self, force_type: str) -> bool:
        if force_type not in FORCE_TYPES:
            return False
        if force_type not in self.active:
            self.active.append(force_type)
        f = self.get(force_type)
        if f:
            f.active = True
        return True

    def deactivate(self, force_type: str) -> bool:
        if force_type in self.active:
            self.active.remove(force_type)
        f = self.get(force_type)
        if f:
            f.active = False
        return True

    def tick(self, nodes: Optional[List[Dict[str, Any]]] = None, owner: str = "Operator") -> Dict[str, Any]:
        """One evolution pulse. Body senses organs first, then forces circulate."""
        nodes = nodes or []
        body = _body_pulse_safe()
        report: Dict[str, Any] = {
            "ok": True,
            "forces": [],
            "body": {
                "present": body.get("present"),
                "missing": body.get("missing"),
                "top_decision": (body.get("decisions") or [{}])[0],
            },
        }
        # Weather responds to body health
        missing = body.get("missing") or []
        if len(missing) >= 8:
            self.weather.set_condition("fog")
        elif len(missing) >= 4:
            self.weather.set_condition("rain")
        else:
            if self.weather.condition == "fog":
                self.weather.set_condition("clear")

        if "time" in self.active:
            report["time"] = self.time.advance()
            report["forces"].append("time")
        if "breath" in self.active:
            report["breath"] = self.breath.heartbeat(len(nodes))
            report["forces"].append("breath")
        if "growth" in self.active:
            known = {p["idea"] for p in self.growth.plants
                     if not p.get("unit_id")}
            known_uids = {p["unit_id"] for p in self.growth.plants
                          if p.get("unit_id")}
            for n in nodes[:8]:
                lab = str(n.get("label") or "")
                nid = str(n.get("id") or "")
                if nid:
                    if lab and nid not in known_uids:
                        self.growth.plant(lab, owner, unit_id=nid)
                        known_uids.add(nid)
                elif lab and lab not in known:
                    self.growth.plant(lab, owner)
                    known.add(lab)
            # plant body restore labels when vital missing
            for d in (body.get("decisions") or [])[:3]:
                act = str(d.get("action") or "")
                if act.startswith("densify_or_restore:"):
                    organ = act.split(":", 1)[-1]
                    lab = f"Restore {organ}"
                    if lab not in known:
                        self.growth.plant(lab, owner)
                        known.add(lab)
            report["growth"] = self.growth.grow_all()
            report["forces"].append("growth")
        if "water" in self.active and nodes:
            for n in nodes[:3]:
                self.water.flow(str(n.get("label") or n.get("id")), owner)
            if len(self.water.streams) >= 2:
                report["water_merge"] = self.water.merge_last_two()
            report["forces"].append("water")
        if "gravity" in self.active and nodes:
            report["gravity"] = self.gravity.set_wells_from_scores(nodes)
            report["forces"].append("gravity")
        if "weather" in self.active:
            report["weather"] = self.weather.condition
            report["forces"].append("weather")
        report["law"] = "body pulse first · forces circulate · weather tracks organ health"
        return report

    def status(self) -> Dict[str, Any]:
        dropped = sum(self.get(t).resonance_dropped for t in FORCE_TYPES)
        return {
            "active": list(self.active),
            "forces": self.list_forces(),
            "growth_map": self.growth.map()[:8],
            "water_streams": len(self.water.streams),
            "water_pools": len(self.water.pools),
            # Counts are labeled counts-only: a bare count is not
            # the records, and resonance truncation is stated.
            "counts": {
                "water_streams": {"count": len(self.water.streams),
                                  "counts_only": True, "truncated": False},
                "water_pools": {"count": len(self.water.pools),
                                "counts_only": True, "truncated": False},
                "growth_plants": {"count": len(self.growth.plants),
                                  "counts_only": True, "truncated": False},
                "resonance": {
                    "count": sum(len(self.get(t).resonance_log)
                                 for t in FORCE_TYPES),
                    "counts_only": True,
                    "bound_per_force": RESONANCE_LOG_BOUND,
                    "dropped": dropped,
                    "truncated": dropped > 0},
            },
            "restore_receipt": copy.deepcopy(self.restore_receipt),
            "breath": {"phase": self.breath.phase, "cycle": self.breath.cycle},
            "weather": self.weather.condition,
            "time_tick": self.time.tick,
            "gravity_wells": list(self.gravity.wells),
        }

    def to_dict(self) -> Dict[str, Any]:
        return {
            "active": list(self.active),
            # Water persistence repair (Director disposition
            # 2026-11-04, the SM-39 pattern): the legacy counts are
            # retained for older readers, and the full stream
            # records ride alongside. Pools alias stream objects in
            # memory (settle appends the same dict), so pools
            # serialize as stream-id references — never as second
            # copies that could diverge on restore.
            "water": {"streams": len(self.water.streams), "pools": len(self.water.pools),
                      "stream_records": copy.deepcopy(self.water.streams),
                      "pool_ids": [s.get("id") for s in self.water.pools],
                      "intensity": self.water.intensity, "evolution_level": self.water.evolution_level},
            # SM-39 persistence closure: the legacy "plants" count is
            # retained for older readers, and the full records ride
            # alongside it — a count alone cannot restore identity,
            # stage or history, and from_dict must never fabricate
            # records from one.
            "growth": {"plants": len(self.growth.plants),
                       "plant_records": copy.deepcopy(self.growth.plants),
                       "intensity": self.growth.intensity,
                       "evolution_level": self.growth.evolution_level},
            "breath": {"phase": self.breath.phase, "cycle": self.breath.cycle,
                       "evolution_level": self.breath.evolution_level},
            "gravity": {"wells": self.gravity.wells, "evolution_level": self.gravity.evolution_level},
            "time": {"tick": self.time.tick, "evolution_level": self.time.evolution_level},
            "weather": {"condition": self.weather.condition, "evolution_level": self.weather.evolution_level},
            "space": {"evolution_level": self.space.evolution_level},
            # Cap receipts ride the save so dropped history stays
            # visible after reload; counts-only, never the records.
            "resonance_receipts": {
                t: {"bound": RESONANCE_LOG_BOUND,
                    "count": len(self.get(t).resonance_log),
                    "dropped": self.get(t).resonance_dropped,
                    "truncated": self.get(t).resonance_dropped > 0,
                    "counts_only": True}
                for t in FORCE_TYPES},
        }

    @classmethod
    def from_dict(cls, data: Optional[Dict[str, Any]]) -> "ForceField":
        ff = cls()
        if data is None:
            return ff
        if not isinstance(data, dict):
            raise ForceRestoreError(
                f"forces section is not an object "
                f"(got {type(data).__name__})")
        if not data:
            return ff
        skipped: List[Dict[str, Any]] = []

        def skip(section, reason):
            skipped.append({"section": section, "reason": reason})

        # Active: a present list restores verbatim (empty stays
        # empty; unknown names and duplicates are preserved per
        # the loadfirst law) but unknown names are receipted.
        # A present non-list (e.g. a string, which list() would
        # char-split) refuses typed.
        if "active" in data:
            act = data["active"]
            if not isinstance(act, list) or not all(
                    isinstance(a, str) for a in act):
                raise ForceRestoreError(
                    f"forces.active is not a list of names: {act!r}")
            ff.active = list(act)
        unknown_active = [a for a in ff.active if a not in FORCE_TYPES]

        w = _section(data, "water")
        ff.water.intensity = _finite_float(
            w, "intensity", ff.water.intensity, "water")
        ff.water.evolution_level = _finite_float(
            w, "evolution_level", 1.0, "water")
        # Water persistence repair: restore stream records when
        # carried; legacy count-only payloads stay empty (a count
        # is never expanded into invented records). Identity:
        # non-empty string id, duplicate keeps FIRST, pools
        # re-link by id. Every skip is now receipted.
        srecs = w.get("stream_records")
        if srecs is not None and not isinstance(srecs, list):
            skip("water.stream_records", "not_a_list")
            srecs = None
        if isinstance(srecs, list):
            restored_streams: List[Dict[str, Any]] = []
            by_id: Dict[str, Any] = {}
            for rec in srecs:
                if not isinstance(rec, dict):
                    skip("water.stream_records", "not_a_record")
                    continue
                rid = rec.get("id")
                if not (isinstance(rid, str) and rid):
                    skip("water.stream_records", "missing_id")
                    continue
                if rid in by_id:
                    skip("water.stream_records", "duplicate_id")
                    continue
                kept = copy.deepcopy(rec)
                by_id[rid] = kept
                restored_streams.append(kept)
            ff.water.streams = restored_streams
            pool_ids = w.get("pool_ids")
            if isinstance(pool_ids, list):
                ff.water.pools = []
                for pid in pool_ids:
                    if pid in by_id:
                        ff.water.pools.append(by_id[pid])
                    else:
                        skip("water.pool_ids", "no_restored_stream")
            elif pool_ids is not None:
                skip("water.pool_ids", "not_a_list")
                ff.water.pools = [x for x in restored_streams
                                  if x.get("form") == "pool"]
            else:
                ff.water.pools = [x for x in restored_streams
                                  if x.get("form") == "pool"]
        g = _section(data, "growth")
        ff.growth.intensity = _finite_float(
            g, "intensity", ff.growth.intensity, "growth")
        ff.growth.evolution_level = _finite_float(
            g, "evolution_level", 1.0, "growth")
        # SM-39: plant records restore verbatim under identity
        # discipline (unit_id else full label, duplicate keeps
        # FIRST); count-only legacy loads empty. Skips receipted.
        records = g.get("plant_records")
        if records is not None and not isinstance(records, list):
            skip("growth.plant_records", "not_a_list")
            records = None
        if isinstance(records, list):
            restored: List[Dict[str, Any]] = []
            seen: set = set()
            for rec in records:
                if not isinstance(rec, dict):
                    skip("growth.plant_records", "not_a_record")
                    continue
                uid = rec.get("unit_id")
                if isinstance(uid, str) and uid:
                    key = ("uid", uid)
                else:
                    full = rec.get("idea_full") or rec.get("idea") or ""
                    if not (isinstance(full, str) and full):
                        skip("growth.plant_records", "missing_identity")
                        continue
                    key = ("label", full)
                if key in seen:
                    skip("growth.plant_records", "duplicate_identity")
                    continue
                seen.add(key)
                restored.append(copy.deepcopy(rec))
            ff.growth.plants = restored
        # G-04: gravity wells restore as the saved snapshot;
        # malformed entries skip (receipted), never fabricated.
        gr = _section(data, "gravity")
        ff.gravity.evolution_level = _finite_float(
            gr, "evolution_level", 1.0, "gravity")
        wells = gr.get("wells")
        if wells is not None and not isinstance(wells, list):
            skip("gravity.wells", "not_a_list")
            wells = None
        if isinstance(wells, list):
            ff.gravity.wells = []
            for wl in wells:
                if isinstance(wl, dict):
                    ff.gravity.wells.append(copy.deepcopy(wl))
                else:
                    skip("gravity.wells", "not_a_record")
        b = _section(data, "breath")
        if "phase" in b:
            if b["phase"] not in BREATH_PHASES:
                raise ForceRestoreError(
                    f"forces.breath.phase is not a breath phase: "
                    f"{b['phase']!r}")
            ff.breath.phase = b["phase"]
        ff.breath.cycle = _nonneg_int(b, "cycle", 0, "breath")
        ff.breath.evolution_level = _finite_float(
            b, "evolution_level", 1.0, "breath")
        t = _section(data, "time")
        ff.time.tick = _nonneg_int(t, "tick", 0, "time")
        ff.time.evolution_level = _finite_float(
            t, "evolution_level", 1.0, "time")
        ww = _section(data, "weather")
        if "condition" in ww:
            if ww["condition"] not in WEATHER_CONDITIONS:
                raise ForceRestoreError(
                    f"forces.weather.condition is not a weather "
                    f"condition: {ww['condition']!r}")
            ff.weather.condition = ww["condition"]
        ff.weather.evolution_level = _finite_float(
            ww, "evolution_level", 1.0, "weather")
        sp = _section(data, "space")
        ff.space.evolution_level = _finite_float(
            sp, "evolution_level", 1.0, "space")
        # Resonance cap receipts: dropped counters restore so
        # truncated history stays visible; malformed refuses.
        rr = _section(data, "resonance_receipts")
        for name, receipt in rr.items():
            if name not in FORCE_TYPES:
                skip("resonance_receipts", f"unknown_force:{name}")
                continue
            if not isinstance(receipt, dict):
                raise ForceRestoreError(
                    f"forces.resonance_receipts.{name} is not an "
                    f"object")
            ff.get(name).resonance_dropped = _nonneg_int(
                receipt, "dropped", 0, f"resonance_receipts.{name}")
        ff.restore_receipt = {
            "skipped": skipped,
            "skipped_count": len(skipped),
            "unknown_active": unknown_active,
        }
        return ff

def smoke() -> bool:
    print("=== FORCES SMOKE ===")
    ff = ForceField()
    ff.growth.plant("Alpha")
    ff.growth.grow_all(2.0)
    ff.water.flow("A")
    ff.water.flow("B")
    m = ff.water.merge_last_two()
    ff.breath.heartbeat(2)
    report = ff.tick([{"id": "a", "label": "Test", "score": 1.0}])
    ok = m is not None and report.get("ok") and len(ff.list_forces()) == 7
    ok = ok and "body" in report
    print(f"[{'PASS' if ok else 'FAIL'}] 7 forces + tick + body")
    return ok


if __name__ == "__main__":
    import sys
    sys.exit(0 if smoke() else 1)
