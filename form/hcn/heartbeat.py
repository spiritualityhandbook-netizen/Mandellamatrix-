"""HCN I-02 Heartbeat / Demand Beat — measurement only (R3 §7/§8).

Buckets measured demand signals into beats of the I-01 census
band quantum and reports load vs batch/budget. Heartbeat
routes, NEVER mutates host (R3 §3): this module executes
nothing, grants nothing, joining grants nothing. Overloaded
beats yield PENDING routing proposals only — guest and host
alike must pass existing authorities (Nursery) to act.
UNKNOWN band -> UNKNOWN measurement, never estimated.
Containment HOLD (Director ruling16) noted; built under Ace
full-authority order 2026-12-20, landing gated."""
from __future__ import annotations
import json, math, os
from collections import Counter
from form.hcn.census import census_nursery, _parse_ts

class BeatError(ValueError):
    """Malformed demand signal; measurement refuses whole."""

def _validate(signals):
    if not isinstance(signals, list):
        raise BeatError("signals_not_a_list")
    out = []
    for s in signals:
        if not isinstance(s, dict):
            raise BeatError("signal_not_an_object")
        ts, by = s.get("ts"), s.get("bytes")
        if not isinstance(ts, (int, float)) or isinstance(ts, bool) or not math.isfinite(ts):
            raise BeatError("signal_ts_invalid")
        if not isinstance(by, int) or isinstance(by, bool) or by < 0:
            raise BeatError("signal_bytes_invalid")
        out.append({"ts": float(ts), "bytes": by,
                    "origin_family": str(s.get("origin_family") or "unrecorded"),
                    "kind": str(s.get("kind") or "unrecorded")})
    return sorted(out, key=lambda s: (s["ts"], s["origin_family"], s["kind"], s["bytes"]))

def measure_demand_beat(signals, band: dict) -> dict:
    sig = _validate(signals)
    base = {"authority": "none_measurement_only", "guest": "proposal_only",
            "mutations": 0, "signals_total": len(sig),
            "by_origin_family": dict(sorted(Counter(s["origin_family"] for s in sig).items())),
            "by_kind": dict(sorted(Counter(s["kind"] for s in sig).items())),
            "band_ace_confirmed": bool(band.get("ace_confirmed")) if isinstance(band, dict) else False}
    q = band.get("beat_quantum_s") if isinstance(band, dict) else None
    if not q or band.get("label") != "DERIVED":
        return {**base, "label": "UNKNOWN", "beats": [], "beats_total": 0,
                "idle_beats": 0, "overloaded_beats": [], "peak_count": 0,
                "peak_bytes": 0, "routing_proposals": [],
                "reason": "band_unknown_no_estimate"}
    batch, budget = band.get("receipt_batch_size"), band.get("budget_bytes_per_beat")
    beats = {}
    if sig:
        t0 = sig[0]["ts"]
        last = int((sig[-1]["ts"] - t0) // q)
        beats = {i: {"beat": i, "count": 0, "bytes": 0} for i in range(last + 1)}
        for s in sig:
            b = beats[int((s["ts"] - t0) // q)]
            b["count"] += 1; b["bytes"] += s["bytes"]
    rows, overloaded, proposals = [], [], []
    for i in sorted(beats):
        b = beats[i]; over = []
        if batch is not None and b["count"] > batch: over.append("batch")
        if budget is not None and b["bytes"] > budget: over.append("budget")
        rows.append({**b, "overload": over})
        if over:
            overloaded.append(i)
            proposals.append({"status": "PENDING", "executed": False, "beat": i,
                              "kind": "demand_beat_routing",
                              "reason": f"beat {i} overloaded {','.join(over)}: "
                                        f"count={b['count']} bytes={b['bytes']}",
                              "suggestion": "split batch across next idle beat; "
                                            "existing authority decides"})
    return {**base, "label": "DERIVED", "beat_quantum_s": q,
            "receipt_batch_size": batch, "budget_bytes_per_beat": budget,
            "beats": rows, "beats_total": len(rows),
            "idle_beats": sum(1 for r in rows if r["count"] == 0),
            "overloaded_beats": overloaded,
            "peak_count": max((r["count"] for r in rows), default=0),
            "peak_bytes": max((r["bytes"] for r in rows), default=0),
            "routing_proposals": proposals}

def measure_from_nursery(path: str) -> dict:
    """Read-only: census band + record timestamps from same bytes."""
    census = census_nursery(path)
    if census["state"] == "absent":
        return measure_demand_beat([], census["band"])
    data = json.loads(open(path, "rb").read().decode("utf-8"))
    sig = []
    for v in data.values():
        if isinstance(v, dict) and "label" in v:
            t = _parse_ts(v.get("created"))
            if t is not None:
                origin = str(v.get("origin") or "")
                sig.append({"ts": t, "bytes": len(json.dumps(v, sort_keys=True).encode()),
                            "origin_family": origin.split(":")[0] if origin else "unrecorded",
                            "kind": str(v.get("kind") or "unrecorded")})
    return measure_demand_beat(sig, census["band"])
