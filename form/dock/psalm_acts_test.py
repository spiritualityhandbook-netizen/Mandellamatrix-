"""Psalm P3 acts / max_acts counting tests."""
import hashlib, os, tempfile
from datetime import datetime, timedelta, timezone
from form.dock.psalm_latitude import LatitudeEnvelopeStore, LatitudeSession

R=[]
def ck(n,c): R.append((n,bool(c)))
def future(h=24): return (datetime.now(timezone.utc)+timedelta(hours=h)).isoformat()
def main():
    with tempfile.TemporaryDirectory() as d:
        s=LatitudeEnvelopeStore("ace",d)
        base=dict(subject="psalm-groq",verbs=["study","create"],dell_allowlist=[8,51],
                  expires_at=future(),reason="resident study",max_acts=3)
        i=s.issue(**base); sess=LatitudeSession(s,i["grant_id"],"psalm-groq")
        # act_check is a check, never consumes budget
        ck("check_no_consume",sess.act_check("study",[8])["acts_remaining"]==3
           and sess.act_check("study",[8])["acts_remaining"]==3)
        a1=sess.act("study",[8],act_id="a1")
        ck("act1_counted_pending",a1["ok"] and a1["acts_used"]==1 and a1["acts_remaining"]==2
           and a1["output"]=="PENDING" and a1["self_confirm"]=="never")
        # replay of same act_id: no double count, named duplicate
        dup=sess.act("study",[8],act_id="a1")
        ck("replay_no_double_count",dup["ok"] and dup.get("duplicate") is True
           and dup["acts_used"]==1)
        # refused act consumes nothing, zero mutation of store bytes
        path=os.path.join(d,"latitude_ace.json")
        h=hashlib.sha256(open(path,"rb").read()).hexdigest()
        bad=sess.act("play",[8],act_id="bad1")
        ck("refused_act_zero_mutation",not bad["ok"]
           and hashlib.sha256(open(path,"rb").read()).hexdigest()==h)
        ck("dell_outside_no_consume",not sess.act("study",[99],act_id="bad2")["ok"]
           and sess.act_check("study",[8])["acts_remaining"]==2)
        # persistence: fresh store/session sees count (restart)
        s2=LatitudeEnvelopeStore("ace",d)
        ck("count_persists_restart",LatitudeSession(s2,i["grant_id"],"psalm-groq")
           .act_check("study",[8])["acts_used"]==1)
        # child acts consume child AND ancestor budget (no multiplication)
        child=s.issue(**{**base,"verbs":["study"],"dell_allowlist":[8],"max_acts":2,
                         "parent_grant_id":i["grant_id"]})
        cs=LatitudeSession(s,child["grant_id"],"psalm-groq")
        ca=cs.act("study",[8],act_id="c1")
        ck("child_act_counts_ancestor",ca["ok"] and ca["acts_used"]==1
           and sess.act_check("study",[8])["acts_used"]==2)
        # parent now 2/3; one more parent act fills parent; child then bound by ancestor
        ck("parent_third_act",sess.act("create",[51],act_id="a2")["ok"])
        h=hashlib.sha256(open(path,"rb").read()).hexdigest()
        over=sess.act("study",[8],act_id="a3")
        ck("bound_breach_refused_whole",over["refusal"]["kind"]=="acts_exhausted"
           and hashlib.sha256(open(path,"rb").read()).hexdigest()==h)
        ck("ancestor_bound_denies_child",cs.act("study",[8],act_id="c2")["refusal"]["kind"]=="acts_exhausted")
        ck("check_reports_exhausted",sess.act_check("study",[8])["acts_remaining"]==0)
        # describe carries counts, no handle
        desc=s.describe(); ck("describe_counts",desc["ok"]
           and any(g["acts_used"]==3 and g["acts_remaining"]==0 for g in desc["grants"])
           and i["grant_id"] not in str(desc))
        # revoked envelope act refused, no consume on fresh grant
        j=s.issue(**{**base,"max_acts":2}); s.revoke(j["grant_id"],"done")
        ck("revoked_act_refused",LatitudeSession(s,j["grant_id"],"psalm-groq")
           .act("study",[8],act_id="r1")["refusal"]["kind"]=="grant_revoked")
        # act_id required + shape
        k=s.issue(**{**base,"max_acts":2}); ks=LatitudeSession(s,k["grant_id"],"psalm-groq")
        ck("act_id_required",ks.act("study",[8])["refusal"]["kind"]=="act_id_required")
        ck("act_id_shape",ks.act("study",[8],act_id="")["refusal"]["kind"]=="act_id_required")
        # legacy P2 record without acts fields counts from zero
        import json
        data=json.load(open(path))
        for g in data["grants"].values():
            g.pop("acts_used",None); g.pop("act_ids",None)
        json.dump(data,open(path,"w"))
        ck("legacy_record_zero",ks.act_check("study",[8])["acts_used"]==0
           and ks.act("study",[8],act_id="L1")["acts_used"]==1)
    bad=[n for n,c in R if not c]
    for n,c in R: print(("PASS " if c else "FAIL ")+n)
    print(f"{len(R)-len(bad)}/{len(R)}")
    return 0 if not bad else 1
def smoke():
    return main() == 0

if __name__=="__main__": raise SystemExit(main())
