#!/usr/bin/env python3
"""HCN I-01 Census (first host: Nursery) falsification suite.
R3 Q-R2.2: band numbers from MEASURED flows, not estimates;
Ace confirms. Fails if: numbers invented from thin samples,
census mutates host, corrupt input silently zeroed, band
numbers presented as confirmed, authority surface appears.
Evidence: INTEGRATION, isolated temp state."""
import hashlib, json, os, sys, tempfile
_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, _ROOT)
R=[]
def ck(n,c,d=""):
    R.append((n,bool(c),d)); print(("PASS " if c else "FAIL ")+n+((" "+str(d)) if d and not c else ""))
def main():
    from form.hcn.census import census_nursery, CensusError, MIN_SAMPLES
    from form.dell_matrix.nursery import Nursery
    with tempfile.TemporaryDirectory() as td:
        path=os.path.join(td,"nursery_ace.json")
        n=Nursery(path=path, owner="ace")
        # measured flow: 12 proposals, known statuses/kinds/origins
        for i in range(12):
            p=n.add(f"idea {i}", f"words {i}", kind="new" if i%2 else "evolved",
                    origin="mcp:groq-guest:s1" if i<3 else "", seed=i)
        ids=list(n.proposals)
        for pid in ids[:4]: n.proposals[pid].status="confirmed"
        for pid in ids[4:6]: n.proposals[pid].status="rejected"
        n.save()
        before=hashlib.sha256(open(path,'rb').read()).hexdigest()
        c=census_nursery(path)
        after=hashlib.sha256(open(path,'rb').read()).hexdigest()
        ck("zero_mutation", before==after)
        ck("total_measured", c["flows"]["total"]==12, c["flows"])
        ck("status_counts", c["flows"]["by_status"]=={"pending":6,"confirmed":4,"rejected":2}, c["flows"]["by_status"])
        ck("kind_counts", c["flows"]["by_kind"].get("new")==6 and c["flows"]["by_kind"].get("evolved")==6)
        ck("origin_family", c["flows"]["by_origin_family"].get("mcp")==3)
        ck("payload_bytes_positive", c["flows"]["payload_bytes_total"]>0 and c["flows"]["payload_bytes_max"]>=c["flows"]["payload_bytes_median"]>0)
        ck("band_derived_labeled", c["band"]["label"]=="DERIVED" and c["band"]["ace_confirmed"] is False)
        ck("band_numbers_present", all(isinstance(c["band"][k],(int,float)) and c["band"][k]>0 for k in ("beat_quantum_s","receipt_batch_size","budget_bytes_per_beat")), c["band"])
        ck("band_inputs_named", c["band"]["inputs"]["samples"]==12 and "median_interarrival_s" in c["band"]["inputs"])
        ck("no_authority_surface", not any(k in json.dumps(c) for k in ("confirm_proposal","grant_id","execute")))
        # thin sample: refuse to invent band numbers
        p2=os.path.join(td,"nursery_thin.json"); t=Nursery(path=p2,owner="ace")
        t.add("only","one",seed=1); t.save()
        c2=census_nursery(p2)
        ck("thin_sample_unknown", c2["band"]["label"]=="UNKNOWN" and c2["band"]["beat_quantum_s"] is None, c2["band"])
        ck("thin_flows_still_measured", c2["flows"]["total"]==1)
        # absent file: tri-state, not zero-flow invention
        c3=census_nursery(os.path.join(td,"nursery_absent.json"))
        ck("absent_named", c3["state"]=="absent" and c3["band"]["label"]=="UNKNOWN")
        # corrupt: typed refusal, bytes untouched
        p4=os.path.join(td,"nursery_bad.json"); open(p4,'wb').write(b"{not json")
        b4=hashlib.sha256(open(p4,'rb').read()).hexdigest()
        try:
            census_nursery(p4); ck("corrupt_refused", False)
        except CensusError:
            ck("corrupt_refused", hashlib.sha256(open(p4,'rb').read()).hexdigest()==b4)
        # deterministic: same bytes, same census (minus stamp)
        ca=census_nursery(path); cb=census_nursery(path)
        ca.pop("measured_at"); cb.pop("measured_at")
        ck("deterministic", ca==cb)
        ck("min_samples_named", MIN_SAMPLES>=8)
        # T12/CENSUS-07: band gate counts TIMED samples, not records.
        # 8 records but only 2 timed -> UNKNOWN, never DERIVED batch.
        p5=os.path.join(td,"nursery_sparse.json")
        rec={f"r{i}":{"label":f"x{i}","status":"pending",
              "created":f"2026-12-20T00:0{i}:00+00:00"} for i in range(2)}
        rec.update({f"u{i}":{"label":f"u{i}","status":"pending"}
                    for i in range(6)})
        open(p5,"w").write(json.dumps(rec))
        c5=census_nursery(p5)
        ck("sparse_timed_band_unknown",
           c5["band"]["label"]=="UNKNOWN"
           and c5["band"]["receipt_batch_size"] is None
           and c5["band"]["inputs"]["samples"]==2
           and c5["band"]["inputs"]["records_total"]==8, c5["band"])
        # directory input: typed CensusError, not raw OSError leak
        try:
            census_nursery(td); ck("directory_refused_typed", False)
        except CensusError:
            ck("directory_refused_typed", True)
        except Exception as e:
            ck("directory_refused_typed", False, repr(e))
    ok=sum(1 for _,c,_ in R if c); print(f"{ok}/{len(R)}")
    return 0 if ok==len(R) else 1
def smoke():
    return main() == 0

if __name__=="__main__": sys.exit(main())
