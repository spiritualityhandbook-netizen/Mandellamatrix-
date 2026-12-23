#!/usr/bin/env python3
"""Visual / toolbox / multi-dock / flow surface (E1-E4).

Existing-task slice only (super-swarm inventory E1-E4, user rulings
2026-12-21): the engine modules already exist; this file is the one
data surface that exposes them, plus assembly save/export, a multi-AI
seat registry, and flow-direction metadata. It builds no new visual
math and invents no meanings.

E1  Representation catalog: every entry resolves to a real existing
    module/symbol (checked by import at catalog time, never claimed).
    Honest naming from a codebase search at main a43eb334:
    geometry/harmonic/flower/Verita live in form/dell_matrix/
    {sacred_geometry,verita,harmonic_lattice,harmonic_core,
    graph_harmony,fourier,sonification}.py; Room = view_rooms.py;
    Sky = the up/level/down pitch of first_person.look_fp (no Sky
    module exists); TreeView has no module -- the graph/tree data is
    graph_view.build_view; Psalm Matrix data is the read-only
    dock/psalm_roster.psalm_roster. Payloads are plain JSON data for
    Studio/English-first surfaces; the user never writes seeds and
    there is no RUN SEED here.
E2  Blank Matrix assemblies save/export: canonical JSON round-trip
    through the skeleton's own mechanical fit check. Export strips
    host-bound state (status, authority_granted, session_origin);
    import re-docks every block, so AI/info/adapter land PENDING
    again and forged status/never-tier offers are refused by the
    skeleton itself. Receipts are counted, never imported as truth.
E3  Multi-AI dock registry: named seats with host-bound identity
    (the host mints seat_id/origin; caller-claimed identity,
    authority, or status is refused). Proposals land PENDING,
    origin-stamped. Sovereign/confirm/grant and the whole
    never-tier are refused to every AI seat; there is no confirm
    surface here at all. Docking grants nothing: authority_granted
    stays "none" before, during, and after.
E4  Flow directions: the nine canonical operators come from
    form.mandell.control_runtime.FLOW_CONTRACT unchanged. The 26
    directions (8 cardinal + 9 upper + 9 lower) come from
    form.dell_matrix.decision_shells and are metadata/rendering
    only -- there is NO direction-to-operator mapping, invented or
    otherwise; annotate_flow returns operator_mapping=None always.
"""
from __future__ import annotations

import copy
import importlib
import json
import re
import unicodedata
from typing import Any, Dict, List, Optional

from form.mandell.floor import FLOOR, assert_floor_intact

# ---------------------------------------------------------------- E1 --

# id, plain-English label, description, module, symbol
_REPRESENTATIONS = (
    ("flower_of_life", "Flower of life",
     "Overlapping circles: centers, vesicas, seed of life.",
     "form.dell_matrix.sacred_geometry", "flower_draw_payload"),
    ("sacred_geometry", "Sacred geometry",
     "Geometry primitives behind the flower and vesica views.",
     "form.dell_matrix.sacred_geometry", "flower_circles"),
    ("verita", "Verita (truth of overlap)",
     "How strongly two ideas truly meet, and solo integrity.",
     "form.dell_matrix.verita", "vesica_strength"),
    ("harmonic_plane", "Harmonic plane",
     "The lattice of cells with musical-note overlay labels.",
     "form.dell_matrix.harmonic_lattice", "HarmonicLattice"),
    ("harmonic_core", "Harmonic core",
     "Pulse constants the harmonic surfaces share.",
     "form.dell_matrix.harmonic_core", "pulse_status"),
    ("graph_harmony", "Graph harmony",
     "Coherence of a set of connected ideas.",
     "form.dell_matrix.graph_harmony", "graph_coherence"),
    ("graph_tree", "Graph / tree view",
     "Nodes and edges of the plane as data (no TreeView module "
     "exists; this is the real graph-view builder).",
     "form.dell_matrix.graph_view", "build_view"),
    ("room", "Rooms",
     "Lenses that change how you look, never the data.",
     "form.dell_matrix.view_rooms", "list_rooms"),
    ("sky", "Sky / level / floor",
     "First-person look pitch (no Sky module exists; this is the "
     "real pitch surface).",
     "form.dell_matrix.first_person", "look_fp"),
    ("psalm_matrix", "Psalm matrix",
     "Read-only roster of docked guests and standing; confirms "
     "nothing, grants nothing.",
     "form.dock.psalm_roster", "psalm_roster"),
    ("plane_svg", "Plane picture (SVG)",
     "The plane rendered as a scalable picture.",
     "form.dell_matrix.visual", "plane_to_svg"),
    ("fourier", "Fourier spectrum",
     "Frequencies inside a signal of thought.",
     "form.dell_matrix.fourier", "spectrum"),
    ("sonification", "Sonification",
     "An idea described as sound: pitch, place, relation.",
     "form.dell_matrix.sonification", "sonify_idea"),
    ("live_visual", "Live visual",
     "The live browser visual surface (resolved, never started "
     "from a data payload).",
     "form.dell_matrix.live_visual", "start_live"),
)


def _resolve(module: str, symbol: str) -> bool:
    try:
        return hasattr(importlib.import_module(module), symbol)
    except Exception:
        return False


def representation_catalog() -> List[Dict[str, Any]]:
    """Every visual representation, resolved against real modules."""
    assert_floor_intact()
    return [{"id": rid, "label": label, "description": desc,
             "module": module, "symbol": symbol,
             "resolved": _resolve(module, symbol)}
            for rid, label, desc, module, symbol in _REPRESENTATIONS]


def _refuse(reason: str, **kw) -> Dict[str, Any]:
    return {"ok": False, "reason": reason, **kw}


def representation_payload(rep_id: str, **opts) -> Dict[str, Any]:
    """Bounded, JSON-serializable data for one representation.

    Only registry ids are callable; options are validated per surface
    and anything oversize/unknown is refused, never clamped silently
    into a different claim.
    """
    assert_floor_intact()
    if rep_id not in {r[0] for r in _REPRESENTATIONS}:
        return _refuse("unknown_representation", id=rep_id)
    try:
        if rep_id == "flower_of_life":
            rings = opts.get("rings", 2)
            if not isinstance(rings, int) or isinstance(rings, bool) \
                    or not 0 <= rings <= 4:
                return _refuse("rings_out_of_bounds", rings=rings)
            from form.dell_matrix.sacred_geometry import flower_draw_payload
            data = flower_draw_payload(rings=rings)
        elif rep_id == "sacred_geometry":
            from form.dell_matrix.sacred_geometry import flower_circles
            data = {"circles": flower_circles(rings=1)}
        elif rep_id == "verita":
            from form.dell_matrix.verita import vesica_strength
            data = vesica_strength(1.0, 1.0, 1.0)
        elif rep_id == "harmonic_plane":
            size = opts.get("size", 4)
            if not isinstance(size, int) or isinstance(size, bool) \
                    or not 1 <= size <= 12:
                return _refuse("size_out_of_bounds", size=size)
            from form.dell_matrix.harmonic_lattice import HarmonicLattice
            lat = HarmonicLattice(size=size)
            data = {"size": size, "cells": [
                {"h": h, "v": v, "f": 0, "note": lat.note_at(h, v, 0)}
                for h in range(size) for v in range(size)]}
        elif rep_id == "harmonic_core":
            from form.dell_matrix.harmonic_core import pulse_status
            data = pulse_status()
        elif rep_id == "graph_harmony":
            from form.dell_matrix.graph_harmony import graph_coherence
            data = {"coherence_empty": graph_coherence(None, [])}
        elif rep_id == "graph_tree":
            from form.dell_matrix.graph_view import build_view
            from form.dell_matrix.plane import Plane
            data = build_view(Plane()).to_dict()
        elif rep_id == "room":
            from form.dell_matrix.view_rooms import list_rooms
            data = {"rooms": list_rooms()}
        elif rep_id == "sky":
            # Pitch names are first_person.look_fp's real vocabulary.
            data = {"pitches": ["level", "up", "down"],
                    "aliases": {"sky": "up", "floor": "down"}}
        elif rep_id == "psalm_matrix":
            owner = opts.get("owner")
            if not isinstance(owner, str) or not owner.strip():
                return _refuse("owner_required")
            from form.dock.psalm_roster import psalm_roster
            data = psalm_roster(owner.strip())
        elif rep_id == "plane_svg":
            from form.dell_matrix.plane import Plane
            from form.dell_matrix.visual import plane_to_svg
            data = {"svg": plane_to_svg(Plane())}
        elif rep_id == "fourier":
            from form.dell_matrix.fourier import make_sine, spectrum
            data = {"spectrum": spectrum(make_sine(n=16, freq=2.0))}
        elif rep_id == "sonification":
            from form.dell_matrix.sonification import sonify_idea
            desc = sonify_idea({"id": "demo", "label": "Demo idea",
                                "coords": [0, 0, 0]})
            data = desc.to_dict() if hasattr(desc, "to_dict") else {
                "descriptor": str(desc)}
        elif rep_id == "live_visual":
            data = {"started": False,
                    "note": "data surface only; starting the live "
                            "visual is a host act, not a payload"}
        else:  # pragma: no cover - registry guard above
            return _refuse("unknown_representation", id=rep_id)
    except Exception as exc:  # honest failure, never fabricated data
        return _refuse("payload_failed", id=rep_id,
                       error=f"{type(exc).__name__}: {exc}")
    json.dumps(data)  # payload contract: JSON data or refusal above
    return {"ok": True, "id": rep_id, "data": data}


# ---------------------------------------------------------------- E2 --

ASSEMBLY_SCHEMA = "dellmatrix.assembly/1"
_EXPORT_KEYS = ("id", "kind", "entry", "seal", "receipts", "bounds",
                "visible", "offers", "authority", "landing", "affinity",
                "floor")


def export_assembly(matrix) -> Dict[str, Any]:
    """Save/export a Blank Matrix assembly as plain data.

    Host-bound state (status, authority_granted, session_origin) is
    stripped: an exported file can never carry a confirmed AI block
    or a live session identity into another matrix.
    """
    assert_floor_intact()
    blocks = []
    for kind in sorted(matrix.ports):
        for bid in sorted(matrix.ports[kind]):
            block = matrix.ports[kind][bid]
            row = {k: copy.deepcopy(block[k]) for k in _EXPORT_KEYS
                   if k in block}
            if kind == "persona" and block.get("slot"):
                row["slot"] = block["slot"]
                row["persona_id"] = block.get("persona_id")
            blocks.append(row)
    return {"schema": ASSEMBLY_SCHEMA, "owner": matrix.owner,
            "floor": list(FLOOR), "blocks": blocks,
            "source_receipt_count": len(matrix.receipts)}


def export_assembly_json(matrix) -> str:
    """Canonical JSON: same assembly, same bytes, every time."""
    return json.dumps(export_assembly(matrix), sort_keys=True,
                      separators=(",", ":"))


def import_assembly(data, expected_owner: Optional[str] = None
                    ) -> Dict[str, Any]:
    """Load an exported assembly into a fresh Blank Matrix.

    Every block re-docks through the skeleton's mechanical fit
    check, so the import path can grant nothing the dock path
    would refuse. Any refusal aborts the whole import: no partial
    assembly is dressed as loaded.
    """
    assert_floor_intact()
    if isinstance(data, (str, bytes)):
        try:
            data = json.loads(data)
        except Exception:
            return _refuse("assembly_not_json")
    if not isinstance(data, dict):
        return _refuse("assembly_not_dict")
    if data.get("schema") != ASSEMBLY_SCHEMA:
        return _refuse("assembly_schema_mismatch", schema=data.get("schema"))
    try:
        assert_floor_intact(data.get("floor"))
    except RuntimeError:
        return _refuse("floor_mismatch")
    owner = data.get("owner")
    if not isinstance(owner, str) or not owner.strip():
        return _refuse("owner_required")
    if expected_owner is not None and owner.strip() != expected_owner:
        return _refuse("owner_mismatch", owner=owner)
    blocks = data.get("blocks")
    if not isinstance(blocks, list):
        return _refuse("blocks_not_list")
    from form.dock.skeleton import BlankMatrix
    matrix = BlankMatrix(owner.strip())
    for row in blocks:
        if not isinstance(row, dict):
            return _refuse("block_not_dict")
        # Never-tier offers refused in every spelling: token-split so
        # punctuation/compound variants (confirm., read.confirm,
        # confirm-grant) and sovereign cannot slip in as labels.
        offers = row.get("offers") or []
        if isinstance(offers, (list, tuple)):
            for offer in offers:
                # NFKC-fold fullwidth etc. and strip zero-width/format
                # chars so encoded spellings cannot slip in as labels.
                folded = "".join(
                    ch for ch in unicodedata.normalize(
                        "NFKC", str(offer))
                    if unicodedata.category(ch) != "Cf")
                # Offer labels are plain ASCII only: confusable or
                # encoded spellings (Cyrillic/Greek lookalikes,
                # combining marks) refuse outright, never dock.
                if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.\- ]*",
                                    folded.strip()):
                    return _refuse(
                        "block_refused", id=row.get("id"),
                        reason_detail="never_tier_offered:non_ascii_label")
                tokens = re.split(r"[^a-z0-9]+", folded.lower())
                stripped = re.sub(r"[^a-z0-9]", "", folded.lower())
                bad = [t for t in tokens if t in NEVER_FOR_AI]
                bad += [t for t in NEVER_FOR_AI
                        if re.sub(r"[^a-z0-9]", "", t) == stripped]
                if bad:
                    return _refuse("block_refused", id=row.get("id"),
                                   reason_detail="never_tier_offered:"
                                   + ",".join(sorted(set(bad))))
        if row.get("kind") == "persona":
            # Persona identity is host-validated, never a file label:
            # slot + persona_id required, no forged extra fields, and
            # canonical offers/authority only (refused, not sanitized).
            if not row.get("slot") or not row.get("persona_id"):
                return _refuse("block_refused", id=row.get("id"),
                               reason_detail="persona_slot_required")
            extra = set(row) - set(_EXPORT_KEYS) - {"slot", "persona_id"}
            if extra:
                return _refuse("block_refused", id=row.get("id"),
                               reason_detail="unknown_manifest_keys:"
                               + ",".join(sorted(map(str, extra))))
            if row.get("offers") not in (None, ["method"]):
                return _refuse("block_refused", id=row.get("id"),
                               reason_detail="persona_offers_not_canonical")
            if row.get("authority") not in (None, "none"):
                return _refuse("block_refused", id=row.get("id"),
                               reason_detail="authority_increase_refused")
            out = matrix.dock_persona(row["slot"], row["persona_id"])
            if not out.get("ok"):
                return _refuse("block_refused", id=row.get("id"),
                               reason_detail=out.get("reason"))
            continue
        out = matrix.dock(copy.deepcopy(row))
        if not out.get("ok"):
            return _refuse("block_refused", id=row.get("id"),
                           reason_detail=out.get("reason"))
    return {"ok": True, "matrix": matrix, "owner": matrix.owner,
            "blocks": len(blocks)}


# ---------------------------------------------------------------- E3 --

NEVER_FOR_AI = ("confirm", "grant", "sovereign", "learn", "execute",
                "credentials", "credential", "owner_rebind", "commit",
                "approve", "teach", "apply_learning", "issue_grant",
                "set_owner", "lock", "write", "certify")
_SEAT_OK = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")
MAX_SEATS = 32
MAX_PROPOSAL_CHARS = 4000


class MultiAIDockRegistry:
    """Named AI seats docked side by side; none gains authority.

    Identity is host-bound: the host mints seat_id and origin from
    the seat name and a host sequence. A caller claiming its own
    origin/authority/status is refused. Proposals are PENDING and
    origin-stamped; confirmation lives with the owner elsewhere --
    this registry deliberately has no confirm surface.
    """

    def __init__(self, owner: str):
        if not isinstance(owner, str) or not owner.strip():
            raise ValueError("owner required")
        assert_floor_intact()
        self.owner = owner.strip()
        self._seats: Dict[str, Dict[str, Any]] = {}
        self._proposals: List[Dict[str, Any]] = []
        self._seq = 0

    def register_seat(self, name: str, provider: str = "",
                      model: str = "", **claims) -> Dict[str, Any]:
        if claims:
            return _refuse("caller_claimed_identity_refused",
                           claims=sorted(claims))
        if not isinstance(name, str) or not _SEAT_OK.match(name.strip()):
            return _refuse("bad_seat_name", name=name)
        name = name.strip()
        if name[-1] in ".-_":
            return _refuse("bad_seat_name", name=name)
        if name.casefold() in (self.owner.casefold(), "owner"):
            return _refuse("seat_name_reserved", name=name)
        seat_id = f"ai:{name}"
        if seat_id in self._seats or any(
                s["name"].casefold() == name.casefold()
                for s in self._seats.values()):
            return _refuse("seat_already_registered", seat_id=seat_id)
        if len(self._seats) >= MAX_SEATS:
            return _refuse("omega_max_seats", limit=MAX_SEATS)
        self._seq += 1
        seat = {"seat_id": seat_id, "name": name,
                "provider": str(provider or ""), "model": str(model or ""),
                "origin": f"multi-ai:{name}:{self._seq}",
                "status": "pending", "authority_granted": "none",
                "owner": self.owner}
        self._seats[seat_id] = seat
        return {"ok": True, "seat": copy.deepcopy(seat)}

    def seat(self, seat_id: str) -> Optional[Dict[str, Any]]:
        found = self._seats.get(seat_id)
        return copy.deepcopy(found) if found else None

    def seats(self) -> List[Dict[str, Any]]:
        return [copy.deepcopy(self._seats[k]) for k in sorted(self._seats)]

    def propose(self, seat_id: str, text: str) -> Dict[str, Any]:
        """Plain-English proposal from a seat: PENDING, stamped."""
        seat = self._seats.get(seat_id)
        if seat is None:
            return _refuse("unknown_seat", seat_id=seat_id)
        if not isinstance(text, str) or not text.strip():
            return _refuse("empty_proposal")
        if len(text) > MAX_PROPOSAL_CHARS:
            return _refuse("proposal_too_long", limit=MAX_PROPOSAL_CHARS)
        self._seq += 1
        proposal = {"id": f"proposal:{self._seq}", "seat_id": seat_id,
                    "origin": seat["origin"], "text": text.strip(),
                    "status": "PENDING", "owner": self.owner}
        self._proposals.append(proposal)
        return {"ok": True, "proposal": copy.deepcopy(proposal)}

    def proposals(self) -> List[Dict[str, Any]]:
        return [copy.deepcopy(p) for p in self._proposals]

    def attempt(self, seat_id: str, action: str) -> Dict[str, Any]:
        """What a seat may do. Never-tier refused to every seat."""
        if seat_id not in self._seats:
            return _refuse("unknown_seat", seat_id=seat_id)
        folded = "".join(
            ch for ch in unicodedata.normalize("NFKC", str(action or ""))
            if unicodedata.category(ch) != "Cf")
        verb = folded.strip().lower().replace("-", "_") \
            .replace(".", "_").replace(":", "_") \
            .removeprefix("dellmatrix_")
        if verb in NEVER_FOR_AI:
            return _refuse("sovereign_refused_to_ai_seat", action=verb,
                           seat_id=seat_id)
        if verb in ("read", "propose"):
            return {"ok": True, "action": verb, "seat_id": seat_id,
                    "authority_granted": "none"}
        return _refuse("unknown_action", action=verb)

    def attach(self, matrix) -> Dict[str, Any]:
        """Dock every seat into a Blank Matrix through its one port
        standard. Seats land PENDING; docking grants nothing."""
        if matrix.owner != self.owner:
            return _refuse("owner_mismatch", owner=matrix.owner)
        docked = []
        for seat in self.seats():
            out = matrix.dock({
                "id": seat["seat_id"], "kind": "ai",
                "entry": "host-registered multi-AI seat",
                "seal": "undock removes seat",
                "receipts": True, "bounds": {"pending_quota": 50},
                "visible": True, "offers": ["read", "propose"],
                "authority": "propose", "landing": "pending",
                "affinity": ["multi-ai"]})
            if not out.get("ok"):
                return _refuse("seat_dock_refused", seat_id=seat["seat_id"],
                               reason_detail=out.get("reason"))
            docked.append(seat["seat_id"])
        return {"ok": True, "docked": docked}


# ---------------------------------------------------------------- E4 --

_CARDINAL_VECTORS = {
    "N": (0, 1, 0), "NE": (1, 1, 0), "E": (1, 0, 0), "SE": (1, -1, 0),
    "S": (0, -1, 0), "SW": (-1, -1, 0), "W": (-1, 0, 0),
    "NW": (-1, 1, 0),
}


def flow_operators() -> Dict[str, str]:
    """The nine canonical flow operators, unchanged (one vocabulary)."""
    from form.mandell.control_runtime import FLOW_CONTRACT
    return dict(FLOW_CONTRACT)


def flow_directions() -> List[Dict[str, Any]]:
    """26 directions from decision_shells, metadata/rendering only.

    Vectors are plain geometry for drawing (x east, y north, z up);
    they carry no operator meaning and no mapping is defined.
    """
    from form.dell_matrix.decision_shells import Cardinal, Lower, Upper
    out = []
    for group, enum, z in (("cardinal", Cardinal, 0),
                           ("upper", Upper, 1), ("lower", Lower, -1)):
        for member in enum:
            code = member.value
            base = code[1:] if group != "cardinal" else code
            x, y, _ = _CARDINAL_VECTORS.get(base, (0, 0, 0))
            out.append({"code": code, "group": group,
                        "vector": [x, y, z]})
    return out


def annotate_flow(operator: str, direction: Optional[str] = None
                  ) -> Dict[str, Any]:
    """One flow step: canonical operator + optional direction note.

    The direction annotates rendering/metadata only; it never
    changes, selects, or maps to an operator.
    """
    ops = flow_operators()
    if operator not in ops:
        return _refuse("unknown_operator", operator=operator)
    note = None
    if direction is not None:
        match = [d for d in flow_directions() if d["code"] == direction]
        if not match:
            return _refuse("unknown_direction", direction=direction)
        note = match[0]
    return {"ok": True, "operator": operator,
            "operator_name": ops[operator], "direction": note,
            "direction_is_metadata_only": True, "operator_mapping": None}
