"""Compositional ledger — the parts make the whole.

Ace order 2026-12-20: not just organs, all of Mandellamatrix functions
with the innovative ledger that uses the parts to make the whole.
Every component (101 Dells, 23 organs, dock, nursery, executor,
adapters, psalm, workspace) carries NAME/JOB/HAND-OFF/HEALTH/
LEDGER identity; receipts carry that identity, child receipts
compose into a parent receipt via Merkle root over child hashes,
and the whole-system receipt verifies its parts — a missing or
absent part is named orphan, never silently dropped.

Derived only: holds no truth, existing ledgers remain authority,
mutations 0. Unknown factors stay UNKNOWN (None), named in
unknown_factors; presence is probed with find_spec (no import
execution), so a family not yet landed on this branch appears as
orphan in the whole receipt until it truly arrives."""
from __future__ import annotations
import copy, hashlib, importlib.util, json
from datetime import datetime, timezone

from form.hcn.contracts import (COMPONENT_FAMILIES, CONTRACTS,
                                  DELL_HEALTH_TESTS)
from form.hcn.ledger_index import merkle_root
from form.mandell.registry import DELLS

class CompositionError(ValueError):
    """Unknown component or malformed receipt; refuses whole."""

_FACTORS = ("job", "handoff", "health_test", "ledger")

def _present(module) -> bool:
    try:
        return importlib.util.find_spec(module) is not None
    except (ImportError, ValueError):
        return False

def _component(cid, family, name, job, handoff, health, ledger,
               present=True):
    factors = {"job": job, "handoff": handoff,
               "health_test": health, "ledger": ledger}
    return {"id": cid, "family": family, "name": name, **factors,
            "present": present,
            "unknown_factors": [k for k in _FACTORS if not factors[k]],
            "orphan": (not present) or (not handoff and not health)}

def component_catalog() -> list:
    """Every part of Mandellamatrix, identity five, orphans named."""
    cat = []
    for n in sorted(DELLS):
        cat.append(_component(
            f"dell:{n}", "dell", DELLS[n]["name"], DELLS[n]["manor"],
            "form.mandell.executor execute_seed chain",
            DELL_HEALTH_TESTS.get(n), "Trace ledger execution records"))
    for name in sorted(CONTRACTS):
        c = CONTRACTS[name]
        cat.append(_component(
            f"organ:{name}", "organ", name, c["job"], c["handoff"],
            c["health_test"], c["ledger"]))
    for family in sorted(COMPONENT_FAMILIES):
        f = COMPONENT_FAMILIES[family]
        cat.append(_component(
            f"{family}:{family}", family, family, f["job"],
            f["handoff"], f["health_test"], f["ledger"],
            present=_present(f["module"])))
    return cat

_CATALOG = {c["id"]: c for c in component_catalog()}

def _hash(record) -> str:
    blob = json.dumps(record, sort_keys=True, separators=(",", ":"),
                      default=str).encode()
    return hashlib.sha256(blob).hexdigest()

def emit_receipt(component_id, kind, actor=None, time=None,
                 payload=None) -> dict:
    """One part speaks: receipt with full identity, index-ready
    organ/actor/kind/time fields, content hash."""
    comp = _CATALOG.get(component_id)
    if comp is None:
        raise CompositionError(f"component_unknown:{component_id}")
    if not isinstance(kind, str) or not kind:
        raise CompositionError("kind_empty")
    receipt = {
        "id": f"{component_id}:{kind}:{time or 'untimed'}",
        "component": component_id, "organ": comp["name"],
        "family": comp["family"], "kind": kind,
        "actor": actor, "time": time,
        "identity": {k: comp[k] for k in ("name",) + _FACTORS},
        "unknown_factors": list(comp["unknown_factors"]),
        "orphan": comp["orphan"],
        "payload": copy.deepcopy(payload) if payload is not None else {},
        "authority": "none_derived_receipt", "holds_truth": False,
        "mutations": 0, "label": "DERIVED",
    }
    receipt["hash"] = _hash({k: v for k, v in receipt.items()})
    return receipt

def compose(parent_id, children) -> dict:
    """Child receipts compose into parent: Merkle root binds every
    child hash; order-independent. Unkeyed hashes: inconsistency
    is detectable against a trusted root, a recomputed forgery
    is not (no signature/anchored root — audit 06 C6)."""
    if not isinstance(children, list) or not children:
        raise CompositionError("children_empty")
    seen_ids = set()
    for child in children:
        if (not isinstance(child, dict)
                or not isinstance(child.get("id"), str)
                or not child.get("id")
                or not isinstance(child.get("hash"), str)
                or not child.get("hash")):
            raise CompositionError("child_malformed")
        if child["id"] in seen_ids:
            raise CompositionError(f"child_duplicate:{child['id']}")
        seen_ids.add(child["id"])
    parent = {
        "id": parent_id, "kind": "compose",
        "children": sorted(c["id"] for c in children),
        "child_hashes": sorted(c["hash"] for c in children),
        "children_root": merkle_root([c["hash"] for c in children]),
        "authority": "none_derived_receipt", "holds_truth": False,
        "mutations": 0, "label": "DERIVED",
    }
    parent["hash"] = _hash(parent)
    return parent

def whole_receipt(children) -> dict:
    """The whole verifies the parts: catalog coverage, orphans
    named, children composed under one root."""
    cat = component_catalog()
    orphans = sorted(c["id"] for c in cat if c["orphan"])
    whole = compose("whole:dellmatrix", children) if children else {
        "id": "whole:dellmatrix", "kind": "compose", "children": [],
        "child_hashes": [], "children_root": None,
        "authority": "none_derived_receipt", "holds_truth": False,
        "mutations": 0, "label": "DERIVED"}
    whole.update({
        "parts_total": len(cat),
        "parts_present": len(cat) - len(orphans),
        "orphans": orphans,
        "families": sorted({c["family"] for c in cat}),
    })
    whole["hash"] = _hash({k: v for k, v in whole.items()
                           if k != "hash"})
    return whole

def verify_whole(parent, children) -> dict:
    """Recompute from parts: divergences named, never averaged.

    Actually checks hashes (audit 06 C6): every child hash, the
    Merkle root, the parent's own hash, the declared child
    id/hash lists against the children supplied (missing, extra,
    duplicate, malformed), and — when present — parts_total /
    parts_present / orphans against each other and the catalog.
    CONSERVED means internally consistent with the supplied
    root only: hashes are unkeyed, so a forger who recomputes
    child + root + parent hashes is not detected here.
    """
    divergences = []
    if not isinstance(parent, dict) or not isinstance(children, list):
        raise CompositionError("verify_malformed")
    # Parent's own hash.
    if not parent.get("hash"):
        divergences.append("parent_hash_missing")
    elif _hash({k: v for k, v in parent.items()
                if k != "hash"}) != parent["hash"]:
        divergences.append("parent_hash_diverged")
    # Children: shape, duplicates, per-child hash.
    have_ids = []
    for child in children:
        if (not isinstance(child, dict)
                or not isinstance(child.get("id"), str)
                or not child.get("id")
                or not isinstance(child.get("hash"), str)
                or not child.get("hash")):
            divergences.append("child_malformed")
            continue
        if child["id"] in have_ids:
            divergences.append(f"duplicate_child:{child['id']}")
        have_ids.append(child["id"])
        recomputed = _hash({k: v for k, v in child.items()
                            if k != "hash"})
        if recomputed != child["hash"]:
            divergences.append(f"child_tampered:{child['id']}")
    declared_ids = parent.get("children")
    if not isinstance(declared_ids, list):
        divergences.append("parent_children_missing")
        declared_ids = []
    for cid in declared_ids:
        if cid not in have_ids:
            divergences.append(f"missing_child:{cid}")
    for cid in have_ids:
        if cid not in declared_ids:
            divergences.append(f"extra_child:{cid}")
    if sorted(declared_ids) != declared_ids or \
            len(set(declared_ids)) != len(declared_ids):
        divergences.append("parent_children_not_sorted_unique")
    declared_hashes = parent.get("child_hashes")
    actual_hashes = sorted(c["hash"] for c in children
                            if isinstance(c, dict) and c.get("hash"))
    if declared_hashes != actual_hashes:
        divergences.append("child_hashes_diverged")
    root = merkle_root([c["hash"] for c in children
                        if isinstance(c, dict) and c.get("hash")])
    if root != parent.get("children_root"):
        divergences.append("children_root_diverged")
    # Whole-receipt coverage fields, when present.
    if any(k in parent for k in ("parts_total", "parts_present",
                                  "orphans")):
        orphans = parent.get("orphans")
        if not isinstance(orphans, list) or \
                sorted(set(orphans)) != orphans:
            divergences.append("orphans_not_sorted_unique")
            orphans = orphans if isinstance(orphans, list) else []
        if parent.get("parts_present") != \
                (parent.get("parts_total") or 0) - len(orphans):
            divergences.append("parts_present_diverged")
        cat = component_catalog()
        if parent.get("parts_total") != len(cat):
            divergences.append("parts_total_diverged")
        if orphans != sorted(c["id"] for c in cat if c["orphan"]):
            divergences.append("orphans_diverged")
    return {"authority": "none_derived_receipt", "mutations": 0,
            "verdict": "CONSERVED" if not divergences else "DIVERGED",
            "divergences": divergences,
            "hash_check": "unkeyed_sha256_consistency_only",
            "anchored": False}

EMISSIONS = []
EMISSIONS_CAP = 1000
_EMISSION_SEQ = [0]
_EMISSIONS_DROPPED = [0]

def last_emission(component_id=None, kind=None):
    for r in reversed(EMISSIONS):
        if component_id and r.get("component") != component_id: continue
        if kind and r.get("kind") != kind: continue
        return r
    return None

def emit_safe(component_id, kind, actor=None, time=None,
              payload=None) -> dict:
    """Fail-open emission for real event paths: receipt or named
    failure, never raises, never authority. Event proceeds either
    way; a broken ledger must not break Mandellamatrix, and the
    failure is named in the result, never silently dropped."""
    # T7/D8-09: emissions are process-local and say so; ids are
    # unique (monotonic seq) and timed, never colliding "untimed".
    _EMISSION_SEQ[0] += 1
    seq = _EMISSION_SEQ[0]
    when = time or datetime.now(timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ")
    try:
        receipt = emit_receipt(component_id, kind, actor=actor,
                               time=when, payload=payload)
        receipt["id"] = f"{receipt['id']}:{seq}"
        receipt["hash"] = _hash(
            {k: v for k, v in receipt.items() if k != "hash"})
    except Exception as exc:
        receipt = {"emission_failed": str(exc)[:200],
                "id": f"{component_id}:{kind}:{when}:{seq}",
                "component": component_id, "kind": kind,
                "actor": actor, "time": when,
                   "authority": "none_derived_receipt",
                   "holds_truth": False, "mutations": 0,
                   "label": "DERIVED"}
    receipt["seq"] = seq
    receipt["durable"] = False
    receipt["storage"] = "process_memory"
    EMISSIONS.append(receipt)
    excess = len(EMISSIONS) - EMISSIONS_CAP
    if excess > 0:
        del EMISSIONS[:excess]
        _EMISSIONS_DROPPED[0] += excess
    receipt["emissions_retained"] = len(EMISSIONS)
    receipt["emissions_dropped_total"] = _EMISSIONS_DROPPED[0]
    return copy.deepcopy(receipt)
