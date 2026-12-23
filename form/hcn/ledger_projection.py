"""HCN I-03 Ledger interface — R3 §4 derived projection.

ONE receipt projection over existing ledgers: no new book,
holds no truth of its own, rebuildable from sources at any
time. Conservation cross-check names omissions, duplicates,
conflicts, and tampering (Q-R3.3 drill shape). Read-only,
no mutation, existing ledgers remain authority."""
from __future__ import annotations
import copy, hashlib, json

class ProjectionError(ValueError):
    """Malformed ledger source; projection refuses whole."""

def _hash(record) -> str:
    blob = json.dumps(record, sort_keys=True, separators=(",", ":"),
                      default=str).encode()
    return hashlib.sha256(blob).hexdigest()

def project_receipts(sources) -> dict:
    if not isinstance(sources, dict):
        raise ProjectionError("sources_not_an_object")
    rows, counts, duplicates, conflicts = [], {}, [], []
    for source in sorted(sources):
        records = sources[source]
        if not isinstance(source, str) or not source or not isinstance(records, list):
            raise ProjectionError("source_malformed")
        counts[source] = len(records)
        seen = {}
        for rec in records:
            if not isinstance(rec, dict):
                raise ProjectionError("record_not_an_object")
            h = _hash(rec)
            rid = rec.get("id") or rec.get("receipt_id") or h[:16]
            if not isinstance(rid, str):
                rid = str(rid)
            key = (source, rid)
            if key in seen:
                (duplicates if seen[key] == h else conflicts).append(
                    f"{source}:{rid}")
            else:
                seen[key] = h
            rows.append({"source": source, "id": rid, "hash": h})
    rows.sort(key=lambda r: (r["source"], r["id"], r["hash"]))
    return {
        "authority": "none_derived_projection", "holds_truth": False,
        "mutations": 0, "label": "DERIVED",
        "counts": counts, "total": len(rows), "rows": rows,
        "duplicates": sorted(set(duplicates)),
        "conflicts": sorted(set(conflicts)),
        "projection_hash": _hash(rows),
    }

def rebuild_projection(sources) -> dict:
    """Corrupt projection is disposable: rebuild from ledgers."""
    return project_receipts(copy.deepcopy(sources))

def verify_projection(projection, sources) -> dict:
    """Conservation: projection vs ledgers, divergences named."""
    if not isinstance(projection, dict) or not isinstance(
            projection.get("rows"), list):
        raise ProjectionError("projection_malformed")
    fresh = project_receipts(sources)
    divergences = []
    have = {(r.get("source"), r.get("id"), r.get("hash"))
            for r in projection["rows"] if isinstance(r, dict)}
    want = {(r["source"], r["id"], r["hash"]) for r in fresh["rows"]}
    for source, rid, _ in sorted(want - have, key=str):
        divergences.append(f"missing_in_projection:{source}:{rid}")
    for source, rid, _ in sorted(have - want, key=str):
        divergences.append(f"not_in_ledgers:{source}:{rid}")
    if projection.get("counts") != fresh["counts"]:
        divergences.append(
            f"counts_diverged:projection={projection.get('counts')}"
            f" ledgers={fresh['counts']}")
    return {
        "authority": "none_derived_projection", "mutations": 0,
        "verdict": "CONSERVED" if not divergences else "DIVERGED",
        "divergences": divergences,
        "duplicates": fresh["duplicates"], "conflicts": fresh["conflicts"],
    }
