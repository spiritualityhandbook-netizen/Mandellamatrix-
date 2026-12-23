"""HCN I-02 heartbeat/demand-beat measurement suite."""
import hashlib, json, os, tempfile
from form.hcn.heartbeat import BeatError, measure_demand_beat, measure_from_nursery

R = []
def chk(name, cond): R.append((name, bool(cond)))

def main():
    R.clear()

    BAND = {"label": "DERIVED", "ace_confirmed": False, "beat_quantum_s": 10.0,
            "receipt_batch_size": 2, "budget_bytes_per_beat": 100}
    SIG = [{"ts": 0, "bytes": 40, "origin_family": "mcp", "kind": "idea"},
           {"ts": 1, "bytes": 40, "origin_family": "mcp", "kind": "idea"},
           {"ts": 2, "bytes": 40, "origin_family": "owner", "kind": "idea"},
           {"ts": 25, "bytes": 10, "origin_family": "owner", "kind": "note"}]
    m = measure_demand_beat(SIG, BAND)
    chk("authority_none", m["authority"] == "none_measurement_only" and m["mutations"] == 0)
    chk("guest_proposal_only", m["guest"] == "proposal_only")
    chk("beats_bucketed", m["beats_total"] == 3 and m["beats"][0]["count"] == 3)
    chk("idle_beat_named", m["idle_beats"] == 1 and m["beats"][1]["count"] == 0)
    chk("overload_count", m["overloaded_beats"] == [0])
    chk("overload_reasons", set(m["beats"][0]["overload"]) == {"batch", "budget"})
    chk("peak", m["peak_count"] == 3 and m["peak_bytes"] == 120)
    chk("by_origin", m["by_origin_family"] == {"mcp": 2, "owner": 2})
    chk("proposal_pending_only", len(m["routing_proposals"]) == 1
        and m["routing_proposals"][0]["status"] == "PENDING"
        and m["routing_proposals"][0]["executed"] is False)
    chk("band_unconfirmed_carried", m["band_ace_confirmed"] is False and m["label"] == "DERIVED")
    chk("deterministic", measure_demand_beat(list(reversed(SIG)), BAND) == m)
    u = measure_demand_beat(SIG, {"label": "UNKNOWN", "ace_confirmed": False,
                                  "beat_quantum_s": None, "receipt_batch_size": None,
                                  "budget_bytes_per_beat": None})
    chk("unknown_band_no_estimate", u["label"] == "UNKNOWN" and u["beats"] == []
        and u["routing_proposals"] == [])
    for bad in ([{"ts": "x", "bytes": 1}], [{"ts": 0, "bytes": -1}], [{"bytes": 1}], "nope"):
        try:
            measure_demand_beat(bad, BAND); chk(f"bad_refused_{type(bad).__name__}_{len(str(bad))}", False)
        except BeatError:
            chk(f"bad_refused_{type(bad).__name__}_{len(str(bad))}", True)
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "nursery_ace.json")
        recs = {f"p{i}": {"label": f"x{i}", "status": "pending", "kind": "idea",
                          "origin": "mcp:g:s", "topic": "t",
                          "created": f"2026-12-20T00:00:{i*2:02d}+00:00"} for i in range(10)}
        open(p, "w").write(json.dumps(recs))
        h0 = hashlib.sha256(open(p, "rb").read()).hexdigest()
        n = measure_from_nursery(p)
        chk("nursery_measured", n["signals_total"] == 10 and n["label"] == "DERIVED")
        chk("nursery_zero_mutation", hashlib.sha256(open(p, "rb").read()).hexdigest() == h0)
        a = measure_from_nursery(os.path.join(d, "absent.json"))
        chk("absent_unknown", a["label"] == "UNKNOWN" and a["signals_total"] == 0)

    bad = [n for n, ok in R if not ok]
    print(f"{len(R)-len(bad)}/{len(R)}" + (f" FAIL {bad}" if bad else ""))
    return 1 if bad else 0

def smoke():
    return main() == 0

if __name__ == "__main__":
    raise SystemExit(main())
