"""HCN I-01 Census — first host: the Nursery (R3 Q-R2.2).

Measured flows -> band numbers (beat quanta, receipt batch
sizes, budgets). Numbers derive ONLY from measured records;
below MIN_SAMPLES the band is UNKNOWN, never estimated.
Read-only: raw bytes parsed, host never mutated, corrupt
input refused typed with bytes untouched, absent named.
Band numbers are DERIVED and ace_confirmed=False until Ace
confirms (Q-R2.2 closure). No routing, no authority: the
census observes; existing authorities decide."""
from __future__ import annotations
import json, math, os, statistics
from collections import Counter
from datetime import datetime, timezone

MIN_SAMPLES = 8
_STATUSES = ("pending", "confirmed", "rejected")

class CensusError(ValueError):
    """Corrupt/unreadable host state; census refuses, never zeroes."""

def _parse_ts(v):
    if not isinstance(v, str): return None
    try:
        return datetime.fromisoformat(v.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None

def census_nursery(path: str) -> dict:
    stamp = datetime.now(timezone.utc).isoformat()
    if not os.path.exists(path):
        return {"host": "nursery", "state": "absent", "measured_at": stamp,
                "flows": {"total": 0},
                "band": {"label": "UNKNOWN", "ace_confirmed": False,
                         "beat_quantum_s": None, "receipt_batch_size": None,
                         "budget_bytes_per_beat": None,
                         "inputs": {"samples": 0, "records_total": 0,
                                    "reason": "host_absent"}}}
    try:
        raw = open(path, "rb").read()
    except OSError as e:
        raise CensusError(f"nursery_unreadable: {e}") from e
    try:
        data = json.loads(raw.decode("utf-8"))
    except Exception as e:
        raise CensusError(f"nursery_unreadable: {e}") from e
    if not isinstance(data, dict):
        raise CensusError("nursery_unreadable: top level not an object")
    records, sections = [], {}
    for k, v in data.items():
        if k.startswith("__"):
            sections[k] = len(v) if isinstance(v, (dict, list)) else 1
        elif isinstance(v, dict) and "label" in v:
            records.append(v)
        else:
            raise CensusError(f"nursery_unreadable: bad record {k!r}")
    by_status, by_kind, by_origin, by_topic = Counter(), Counter(), Counter(), Counter()
    sizes, times = [], []
    for r in records:
        st = r.get("status", "pending")
        if st not in _STATUSES:
            raise CensusError(f"nursery_unreadable: unknown status {st!r}")
        by_status[st] += 1
        by_kind[str(r.get("kind") or "unrecorded")] += 1
        origin = str(r.get("origin") or "")
        by_origin[origin.split(":")[0] if origin else "unrecorded"] += 1
        by_topic[str(r.get("topic") or "unclassified")] += 1
        sizes.append(len(json.dumps(r, sort_keys=True).encode("utf-8")))
        t = _parse_ts(r.get("created"))
        if t is not None: times.append(t)
    times.sort()
    gaps = [b - a for a, b in zip(times, times[1:]) if b >= a]
    flows = {
        "total": len(records),
        "by_status": {s: by_status.get(s, 0) for s in _STATUSES},
        "by_kind": dict(sorted(by_kind.items())),
        "by_origin_family": dict(sorted(by_origin.items())),
        "by_topic": dict(sorted(by_topic.items())),
        "receipt_sections": sections,
        "payload_bytes_total": sum(sizes),
        "payload_bytes_median": int(statistics.median(sizes)) if sizes else 0,
        "payload_bytes_max": max(sizes) if sizes else 0,
        "created_span_s": (times[-1] - times[0]) if len(times) > 1 else 0,
        "median_interarrival_s": statistics.median(gaps) if gaps else None,
        "file_bytes": len(raw),
    }
    # Band derives from TIMED records only: untimed records carry
    # no inter-arrival evidence, so they never inflate the sample
    # count past MIN_SAMPLES (CENSUS-07: 8 records / 2 timed once
    # derived a batch of 8 from a single gap).
    n = len(times)
    if n < MIN_SAMPLES or flows["median_interarrival_s"] is None:
        band = {"label": "UNKNOWN", "ace_confirmed": False,
                "beat_quantum_s": None, "receipt_batch_size": None,
                "budget_bytes_per_beat": None,
                "inputs": {"samples": n, "records_total": len(records),
                           "min_samples": MIN_SAMPLES,
                           "reason": "thin_sample_no_estimate"}}
    else:
        # Beat quantum: median inter-arrival, floored at 1s so a
        # burst-written host does not derive a zero beat.
        quantum = max(1.0, float(flows["median_interarrival_s"]))
        span = max(flows["created_span_s"], quantum)
        per_beat = n * quantum / span
        batch = max(1, math.ceil(per_beat))
        band = {"label": "DERIVED", "ace_confirmed": False,
                "beat_quantum_s": quantum,
                "receipt_batch_size": batch,
                "budget_bytes_per_beat": batch * flows["payload_bytes_median"],
                "inputs": {"samples": n, "records_total": len(records),
                           "median_interarrival_s": flows["median_interarrival_s"],
                           "created_span_s": flows["created_span_s"],
                           "payload_bytes_median": flows["payload_bytes_median"]}}
    return {"host": "nursery", "state": "present", "measured_at": stamp,
            "flows": flows, "band": band}
