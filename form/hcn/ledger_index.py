"""Unified ledger index — derived-only query surface.

Ace order 2026-12-20: ledger system beautiful = efficient,
organized, productive. Audit finding: Trace records, nursery
receipts, HCN projection rows, and Mandell-Ledger entries each
carry different field names for the same four questions (which
organ, which actor, what kind, when), so cross-ledger lookup
was a full scan with per-source translation at every call site.

This index normalizes once, buckets by organ/actor/kind/source
for O(bucket) lookup, sorts deterministically by (time, source,
id), and names missing coverage instead of inventing values.
Derived only: holds no truth, existing ledgers remain authority,
rebuildable at any time, conservation-verifiable against sources
and agreeing with the I-03 projection total."""
from __future__ import annotations
import copy, hashlib, json

class LedgerIndexError(ValueError):
    """Malformed source or query; index refuses whole."""

_ID = ("id", "receipt_id", "operation_id", "entry")
_ORGAN = ("organ", "component", "module")
_ACTOR = ("actor", "author", "reviewer", "owner")
_KIND = ("kind", "type", "operation", "event")
_TIME = ("time", "timestamp", "created_at", "at")
_BUCKETS = ("organ", "actor", "kind", "source")
_QUERY_KEYS = frozenset(_BUCKETS + ("since", "until"))

def _hash(record) -> str:
    blob = json.dumps(record, sort_keys=True, separators=(",", ":"),
                      default=str).encode()
    return hashlib.sha256(blob).hexdigest()

def _pick(rec, names):
    for name in names:
        value = rec.get(name)
        if isinstance(value, str) and value:
            return value
    return None

def _validate(sources):
    if not isinstance(sources, dict):
        raise LedgerIndexError("sources_not_an_object")
    for source, records in sources.items():
        if not isinstance(source, str) or not source \
                or not isinstance(records, list):
            raise LedgerIndexError("source_malformed")
        for rec in records:
            if not isinstance(rec, dict):
                raise LedgerIndexError("record_not_an_object")

def build_index(sources) -> dict:
    _validate(sources)
    rows = []
    coverage = {f"missing_{f}": 0 for f in ("organ", "actor", "kind", "time")}
    for source in sorted(sources):
        for rec in sources[source]:
            h = _hash(rec)
            row = {
                "source": source,
                "id": _pick(rec, _ID) or h[:16],
                "organ": _pick(rec, _ORGAN),
                "actor": _pick(rec, _ACTOR),
                "kind": _pick(rec, _KIND),
                "time": _pick(rec, _TIME),
                "hash": h,
            }
            for field in coverage:
                if row[field[8:]] is None:
                    coverage[field] += 1
            rows.append(row)
    rows.sort(key=lambda r: (r["time"] or "", r["source"], r["id"], r["hash"]))
    buckets = {name: {} for name in _BUCKETS}
    for pos, row in enumerate(rows):
        for name in _BUCKETS:
            value = row[name]
            if value is not None:
                buckets[name].setdefault(value, []).append(pos)
    return {
        "authority": "none_derived_index", "holds_truth": False,
        "mutations": 0, "label": "DERIVED",
        "total": len(rows), "rows": rows, "buckets": buckets,
        "coverage": coverage,
        "counts": {s: len(sources[s]) for s in sorted(sources)},
        "index_hash": _hash(rows),
    }

def query(index, **filters) -> list:
    if not isinstance(index, dict) or not isinstance(index.get("rows"), list) \
            or not isinstance(index.get("buckets"), dict):
        raise LedgerIndexError("index_malformed")
    unknown = set(filters) - _QUERY_KEYS
    if unknown:
        raise LedgerIndexError(f"query_keys_unknown:{sorted(unknown)}")
    positions = None
    for name in _BUCKETS:
        if name in filters:
            hits = set(index["buckets"].get(name, {}).get(filters[name], []))
            positions = hits if positions is None else positions & hits
    rows = [index["rows"][p] for p in sorted(
        positions if positions is not None else range(len(index["rows"])))]
    since, until = filters.get("since"), filters.get("until")
    if since is not None:
        rows = [r for r in rows if r["time"] is not None and r["time"] >= since]
    if until is not None:
        rows = [r for r in rows if r["time"] is not None and r["time"] <= until]
    return copy.deepcopy(rows)

def audit_ledger_shapes(sources) -> dict:
    """Efficiency/organization/productivity audit per source:
    field coverage for the four questions, named not averaged."""
    _validate(sources)
    out = {}
    for source in sorted(sources):
        records = sources[source]
        n = len(records)
        entry = {"records": n}
        for field, names in (("organ", _ORGAN), ("actor", _ACTOR),
                             ("kind", _KIND), ("time", _TIME)):
            have = sum(1 for r in records if _pick(r, names) is not None)
            entry[f"{field}_coverage"] = (have / n) if n else 0.0
        entry["queryable"] = all(
            entry[f"{f}_coverage"] == 1.0
            for f in ("organ", "actor", "kind", "time"))
        out[source] = entry
    return {"authority": "none_audit_only", "mutations": 0,
            "label": "DERIVED", "sources": out}

def verify_index(index, sources) -> dict:
    if not isinstance(index, dict) or not isinstance(index.get("rows"), list):
        raise LedgerIndexError("index_malformed")
    fresh = build_index(sources)
    divergences = []
    if index.get("index_hash") != fresh["index_hash"] \
            or index["rows"] != fresh["rows"]:
        have = {(r.get("source"), r.get("id"), r.get("hash"))
                for r in index["rows"] if isinstance(r, dict)}
        want = {(r["source"], r["id"], r["hash"]) for r in fresh["rows"]}
        divergences += [f"missing_in_index:{s}:{i}"
                        for s, i, _ in sorted(want - have, key=str)]
        divergences += [f"not_in_ledgers:{s}:{i}"
                        for s, i, _ in sorted(have - want, key=str)]
        if not divergences:
            divergences.append("index_rows_diverged")
    return {"authority": "none_derived_index", "mutations": 0,
            "verdict": "CONSERVED" if not divergences else "DIVERGED",
            "divergences": divergences}

def merkle_root(hashes):
    """Merkle-style root over child receipt hashes: sorted leaves,
    pairwise sha256, odd leaf promoted. Empty -> None (named
    absence, never a fabricated root). Order-independent."""
    if not hashes:
        return None
    level = sorted(hashes)
    while len(level) > 1:
        nxt = []
        for i in range(0, len(level) - 1, 2):
            nxt.append(hashlib.sha256(
                (level[i] + level[i + 1]).encode()).hexdigest())
        if len(level) % 2:
            nxt.append(level[-1])
        level = nxt
    return level[0]
