"""Psalm P2 latitude envelope tests."""
import hashlib, os, tempfile
from datetime import datetime, timedelta, timezone
from form.dell_matrix.acceptance_policy import AcceptancePolicy
from form.dock.psalm_latitude import LatitudeEnvelopeStore, LatitudeSession, VERBS

R=[]
def ck(n,c): R.append((n,bool(c)))
def future(h=24): return (datetime.now(timezone.utc)+timedelta(hours=h)).isoformat()
def main():
    with tempfile.TemporaryDirectory() as d:
        s=LatitudeEnvelopeStore("ace",d)
        base=dict(subject="psalm-groq",verbs=["study","create"],dell_allowlist=[8,51],expires_at=future(),reason="resident study",max_acts=10)
        ck("verbs_fi013",VERBS==frozenset({"test","discover","create","play","study"}))
        ck("no_allowlist_refused",s.issue(**{**base,"dell_allowlist":[]})["refusal"]["kind"]=="allowlist_required")
        ck("bad_verb_refused",not s.issue(**{**base,"verbs":["confirm"]})["ok"])
        ck("sovereign_dell_refused",s.issue(**{**base,"dell_allowlist":[23]})["refusal"]["kind"]=="sovereign_dell_forbidden")
        ck("reason_required",not s.issue(**{**base,"reason":""})["ok"])
        ck("subject_required",not s.issue(**{**base,"subject":""})["ok"])
        i=s.issue(**base); ck("issue_ok",i["ok"] and i["grant_id"])
        sess=LatitudeSession(s,i["grant_id"],"psalm-groq")
        a=sess.act_check("study",[8]); ck("act_ok_pending",a["ok"] and a["output"]=="PENDING" and a["self_confirm"]=="never")
        ck("verb_outside_refused",sess.act_check("play",[8])["refusal"]["kind"]=="verb_not_in_scope")
        ck("dell_outside_refused_whole",sess.act_check("study",[8,99])["refusal"]["kind"]=="dell_not_allowlisted")
        ck("foreign_subject_refused",LatitudeSession(s,i["grant_id"],"other").act_check("study",[8])["refusal"]["kind"]=="subject_mismatch")
        # attenuation widening refused, narrowing ok
        ck("widening_refused",s.issue(**{**base,"verbs":["study","play"],"parent_grant_id":i["grant_id"]})["refusal"]["kind"]=="attenuation_widening")
        child=s.issue(**{**base,"verbs":["study"],"dell_allowlist":[8],"max_acts":5,"parent_grant_id":i["grant_id"]})
        ck("narrowing_ok",child["ok"])
        # policy presentation sole checker, operation distinct
        pol=AcceptancePolicy(); p=s.present_to_policy(pol,i["grant_id"])
        ck("policy_presented",p["ok"] and p["descriptor"]["operation"]=="psalm.latitude" and p["descriptor"]["subject"]=="psalm-groq")
        ck("policy_grantable","psalm.latitude" in AcceptancePolicy.GRANTABLE_OPERATIONS)
        # describe no handle
        desc=str(s.describe()); ck("describe_no_handle",i["grant_id"] not in desc and "grt_ref_" in desc)
        # revoke ancestor denies child
        ck("revoke_ok",s.revoke(i["grant_id"],"done")["ok"])
        ck("revoked_denies",sess.act_check("study",[8])["refusal"]["kind"]=="grant_revoked")
        ck("ancestor_revoked_denies_child",LatitudeSession(s,child["grant_id"],"psalm-groq").act_check("study",[8])["refusal"]["kind"]=="ancestor_revoked")
        ck("dead_presents_nothing",not s.present_to_policy(AcceptancePolicy(),i["grant_id"])["ok"])
        # expiry
        e=s.issue(**{**base,"expires_at":future(1)})
        ck("expired_denies",s.check(e["grant_id"],subject="psalm-groq",verb="study",dell_numbers=[8],now=datetime.now(timezone.utc)+timedelta(hours=2))["refusal"]["kind"]=="grant_expired")
        # corrupt untouched
        path=os.path.join(d,"latitude_ace.json"); open(path,"wb").write(b"{bad"); h=hashlib.sha256(open(path,"rb").read()).hexdigest()
        ck("corrupt_refused_untouched",s.describe()["refusal"]["kind"]=="state_unreadable" and hashlib.sha256(open(path,"rb").read()).hexdigest()==h)
    bad=[n for n,c in R if not c]
    for n,c in R: print(("PASS " if c else "FAIL ")+n)
    print(f"{len(R)-len(bad)}/{len(R)}")
    return 0 if not bad else 1
def smoke():
    return main() == 0

if __name__=="__main__": raise SystemExit(main())
