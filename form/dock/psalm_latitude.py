#!/usr/bin/env python3
"""Psalm P2/P3 — FI-013 latitude envelope + act counting.

A human grants a named Psalm subject verbs subset of
test/discover/create/play/study within an explicit Dell allowlist,
caps, expiry, reason. Products are PENDING or read-only; confirm/
grant/learn are never in scope and sovereign Dells cannot be
allowlisted. Handle is session-bound by host (LatitudeSession),
never a tool argument. AcceptancePolicy is sole checker:
present_to_policy re-presents live envelope as psalm.latitude;
this store is issuance record mirroring GrantStore law (atomic,
corrupt-refuse untouched, foreign-owner collision, attenuation
narrow-only, ancestor revocation denies descendants, receipts
hash-ref only). P3: act() counts against max_acts persisted on
the grant AND every ancestor (child cannot multiply budget),
act_id replay dedupes across the whole chain (PSALM-04;
legacy child-only act_ids backfill to ancestors on load),
Dell-less acts refuse typed (PSALM-03), bound breach refuses whole with zero
mutation; counting only — act products stay PENDING/read-only
and execution surfaces remain later tranches.
"""
import json, os, uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional
from form.dock.common import SOVEREIGN_DELLS, owner_slug_ok
from form.dock.grants import grant_ref, _parse_iso, _iso, _now, _refusal, MAX_GRANT_DEPTH

SCHEMA="dellmatrix.psalm-latitude/1"; OPERATION="psalm.latitude"
VERBS=frozenset({"test","discover","create","play","study"})
MAX_ACTS=10000  # retention bound: act_ids per grant <= max_acts <= this

class LatitudeEnvelopeStore:
    def __init__(self, owner:str, state_dir:str):
        if not owner_slug_ok(owner): raise ValueError("owner must be a host-established slug (no traversal)")
        self.owner=owner; self.state_dir=os.path.abspath(state_dir)
    def _path(self): return os.path.join(self.state_dir,f"latitude_{self.owner}.json")
    def _load(self):
        p=self._path()
        if not os.path.exists(p): return {"schema":SCHEMA,"owner":self.owner,"grants":{}},None
        try: data=json.loads(open(p,"rb").read().decode())
        except Exception as e: return None,_refusal("state_unreadable","latitude store refused; bytes untouched",detail=str(e))
        if not isinstance(data,dict) or data.get("schema")!=SCHEMA or not isinstance(data.get("grants"),dict):
            return None,_refusal("state_unreadable","latitude store shape unrecognized; bytes untouched")
        for g in data["grants"].values():
            if not isinstance(g,dict): return None,_refusal("state_unreadable","latitude grant shape unrecognized; bytes untouched")
            au,ai=g.get("acts_used",0),g.get("act_ids",[])
            if not isinstance(au,int) or isinstance(au,bool) or au<0 or not isinstance(ai,list) or not all(isinstance(x,str) for x in ai):
                return None,_refusal("state_unreadable","latitude act count shape unrecognized; bytes untouched")
        if data.get("owner")!=self.owner:
            return None,_refusal("owner_collision","latitude store foreign owner; refused")
        self._backfill_ancestor_act_ids(data)
        return data,None
    def _backfill_ancestor_act_ids(self,data):
        # PSALM-04 legacy migration: pre-chain-dedupe record_act
        # appended act_id only to the acting grant while counting
        # every ancestor, so persisted child acts were invisible to
        # parent/sibling replay. Propagate descendant ids upward on
        # load (persisted on next save). Bounded: distinct ids under
        # an ancestor <= its acts_used (each required a count there),
        # so len(act_ids) <= acts_used <= max_acts is preserved; the
        # acts_used cap also refuses growth from inconsistent state.
        for rec in data["grants"].values():
            ids=rec.get("act_ids",[])
            if not ids: continue
            for anc in self._ancestors(data,rec):
                have=anc.setdefault("act_ids",[])
                for act_id in ids:
                    if act_id not in have and len(have)<anc.get("acts_used",0):
                        have.append(act_id)
    def _save(self,data):
        # DOCK-10: unique temp + atomic replace under store lock.
        from form.owner_state_lock import write_json_atomic
        write_json_atomic(self._path(),data)
    def _locked(self):
        from form.owner_state_lock import file_transaction_lock
        return file_transaction_lock(self._path())
    def _receipt(self,action,rec,outcome,extra=None):
        r={"schema":"dellmatrix.latitude-receipt/1","receipt_id":uuid.uuid4().hex[:16],"ts":_iso(_now()),
           "action":action,"outcome":outcome,"owner_binding":self.owner,"grant_ref":grant_ref(rec["grant_id"]),
           "operation":OPERATION,"subject":rec["subject"],"scope":rec["scope"],
           "output":"PENDING","self_confirm":"never","per_dell_debt":"UNKNOWN",
           "note":"Receipt proves disposition, never truth. Handle never recorded."}
        if extra: r.update(extra)
        os.makedirs(self.state_dir,exist_ok=True)
        with open(os.path.join(self.state_dir,f"latitude_receipts_{self.owner}.jsonl"),"a") as fh:
            fh.write(json.dumps(r,sort_keys=True)+"\n")
        return r
    def _ancestors(self,data,rec):
        out,seen,cur=[],{rec["grant_id"]},rec.get("parent_grant_id")
        while cur and cur not in seen:
            seen.add(cur); par=data["grants"].get(cur)
            if par is None: break
            out.append(par); cur=par.get("parent_grant_id")
        return out
    def issue(self,**kwargs):
        with self._locked(): return self._issue_txn(**kwargs)
    def _issue_txn(self,*,subject,verbs,dell_allowlist,expires_at,reason,max_acts=20,parent_grant_id=None):
        if not isinstance(subject,str) or not subject.strip():
            return _refusal("subject_required","Psalm subject required")
        if not isinstance(reason,str) or not reason.strip():
            return _refusal("reason_required","envelope reason required (human will, named)")
        if not isinstance(verbs,(list,tuple)) or not verbs or not set(verbs)<=VERBS or len(set(verbs))!=len(verbs):
            return _refusal("verbs_invalid",f"verbs must be non-empty subset of {sorted(VERBS)}; confirm/grant/learn never")
        if not isinstance(dell_allowlist,(list,tuple)) or not dell_allowlist:
            return _refusal("allowlist_required","explicit dell_allowlist required; no default")
        # Issuance allowlist spans 0-100 (Omega = Dell 100, main law);
        # act/check Dell numbers stay pinned 0-99 in _validate_act
        # (PSALM-03 act law) — Dell 100 may be allowlisted, never acted.
        if any(not isinstance(d,int) or isinstance(d,bool) or not 0<=d<=100 for d in dell_allowlist) or len(set(dell_allowlist))!=len(dell_allowlist):
            return _refusal("allowlist_invalid","unique Dell numbers 0-100")
        if set(dell_allowlist)&SOVEREIGN_DELLS:
            return _refusal("sovereign_dell_forbidden","sovereign Dells cannot enter latitude",outside=sorted(set(dell_allowlist)&SOVEREIGN_DELLS))
        exp=_parse_iso(expires_at)
        if exp is None or exp<=_now(): return _refusal("expiry_invalid","expires_at future ISO8601")
        if not isinstance(max_acts,int) or isinstance(max_acts,bool) or not 1<=max_acts<=MAX_ACTS:
            return _refusal("caps_invalid",f"max_acts int in 1..{MAX_ACTS} (act_id retention bound)")
        scope={"verbs":sorted(verbs),"dell_allowlist":sorted(dell_allowlist),
               "max_acts":max_acts,"expires_at":_iso(exp)}
        data,err=self._load()
        if err: return err
        if parent_grant_id is not None:
            par=data["grants"].get(parent_grant_id)
            if par is None: return _refusal("parent_unknown","parent not in store")
            if par["subject"]!=subject: return _refusal("attenuation_widening","subject reassignment is widening",widened=["subject"])
            if par.get("revoked_at") or any(a.get("revoked_at") for a in self._ancestors(data,par)):
                return _refusal("ancestor_revoked","parent/ancestor revoked")
            if len(self._ancestors(data,par))+1>=MAX_GRANT_DEPTH:
                return _refusal("depth_exceeded","depth bound")
            ps=par["scope"]; widened=[]
            if not set(scope["verbs"])<=set(ps["verbs"]): widened.append("verbs")
            if not set(scope["dell_allowlist"])<=set(ps["dell_allowlist"]): widened.append("dell_allowlist")
            if scope["max_acts"]>ps["max_acts"]: widened.append("max_acts")
            if _parse_iso(scope["expires_at"])>_parse_iso(ps["expires_at"]): widened.append("expires_at")
            if widened: return _refusal("attenuation_widening","child may only narrow; refused whole",widened=widened)
        rec={"grant_id":"grt_"+uuid.uuid4().hex,"issued_by":self.owner,"subject":subject,
             "operation":OPERATION,"scope":scope,"parent_grant_id":parent_grant_id,
             "reason":reason.strip()[:500],"issued_at":_iso(_now()),"revoked_at":None,"acts_used":0,"act_ids":[]}
        data["grants"][rec["grant_id"]]=rec; self._save(data)
        return {"ok":True,"grant_id":rec["grant_id"],"grant_ref":grant_ref(rec["grant_id"]),
                "scope":scope,"receipt":self._receipt("issue",rec,"issued")}
    def revoke(self,grant_id,reason=""):
        with self._locked(): return self._revoke_txn(grant_id,reason)
    def _revoke_txn(self,grant_id,reason=""):
        data,err=self._load()
        if err: return err
        rec=data["grants"].get(grant_id) if isinstance(grant_id,str) else None
        if rec is None: return _refusal("grant_unknown","not in store")
        if rec.get("revoked_at"): return _refusal("already_revoked","already revoked")
        rec["revoked_at"]=_iso(_now()); rec["revoke_reason"]=str(reason)[:500]; self._save(data)
        return {"ok":True,"grant_ref":grant_ref(grant_id),"receipt":self._receipt("revoke",rec,"revoked")}
    def _chain(self,data,rec): return [rec]+self._ancestors(data,rec)
    def _remaining(self,data,rec):
        return min(max(0,r["scope"]["max_acts"]-r.get("acts_used",0)) for r in self._chain(data,rec))
    def _validate(self,data,rec,*,subject,verb,dell_numbers=None,now=None,require_dells=True):
        if rec["issued_by"]!=self.owner: return _refusal("owner_collision","foreign envelope")
        if rec["subject"]!=subject: return _refusal("subject_mismatch","envelope subject is another Psalm")
        if rec.get("revoked_at"): return _refusal("grant_revoked","envelope revoked")
        if any(a.get("revoked_at") for a in self._ancestors(data,rec)):
            return _refusal("ancestor_revoked","ancestor revoked; descendants deny")
        exp=_parse_iso(rec["scope"]["expires_at"])
        if exp is None or exp<=(now or _now()): return _refusal("grant_expired","envelope expired")
        if verb not in rec["scope"]["verbs"]:
            return _refusal("verb_not_in_scope",f"verb {verb!r} not in envelope")
        # PSALM-03: an act/check names its Dells or refuses typed;
        # Dell-less acts are not a class (no host wiring needs one).
        # require_dells=False is envelope-liveness only
        # (present_to_policy), never an act path.
        if require_dells or dell_numbers is not None:
            if dell_numbers is None or (isinstance(dell_numbers,(list,tuple)) and not dell_numbers):
                return _refusal("dell_numbers_required","act must name its Dell numbers; Dell-less act refused")
            if (not isinstance(dell_numbers,(list,tuple))
                    or any(not isinstance(d,int) or isinstance(d,bool) or not 0<=d<=99 for d in dell_numbers)
                    or len(set(dell_numbers))!=len(dell_numbers)):
                return _refusal("dell_numbers_invalid","unique Dell numbers 0-99 (typed ints only)")
            outside=sorted(set(dell_numbers)-set(rec["scope"]["dell_allowlist"]))
            if outside: return _refusal("dell_not_allowlisted","refuse whole before any act",outside=outside)
        return None
    def _act_view(self,data,rec,subject,extra=None):
        out={"ok":True,"grant_ref":grant_ref(rec["grant_id"]),"operation":OPERATION,
             "subject":subject,"scope":rec["scope"],"output":"PENDING",
             "self_confirm":"never","per_dell_debt":"UNKNOWN",
             "acts_used":rec.get("acts_used",0),"acts_remaining":self._remaining(data,rec)}
        if extra: out.update(extra)
        return out
    def check(self,grant_id,*,subject,verb,dell_numbers=None,now=None):
        """Validate only; never consumes act budget."""
        data,err=self._load()
        if err: return err
        rec=data["grants"].get(grant_id) if isinstance(grant_id,str) and grant_id else None
        if rec is None: return _refusal("grant_absent","no live envelope bound")
        bad=self._validate(data,rec,subject=subject,verb=verb,dell_numbers=dell_numbers,now=now)
        if bad: return bad
        return self._act_view(data,rec,subject)
    def record_act(self,grant_id,**kwargs):
        with self._locked(): return self._record_act_txn(grant_id,**kwargs)
    def _record_act_txn(self,grant_id,*,subject,verb,dell_numbers=None,act_id=None):
        """Count one act against grant+ancestors, or refuse whole
        with zero mutation. act_id replay dedupes (no double count)."""
        if not isinstance(act_id,str) or not act_id.strip() or len(act_id)>128:
            return _refusal("act_id_required","host act_id required for replay-safe counting")
        data,err=self._load()
        if err: return err
        rec=data["grants"].get(grant_id) if isinstance(grant_id,str) and grant_id else None
        if rec is None: return _refusal("grant_absent","no live envelope bound")
        bad=self._validate(data,rec,subject=subject,verb=verb,dell_numbers=dell_numbers)
        if bad: return bad
        # PSALM-04: one act_id counts once across the whole chain;
        # parent/child/sibling replay (shared ancestry) is duplicate.
        if any(act_id in r.get("act_ids",[]) for r in self._chain(data,rec)):
            return self._act_view(data,rec,subject,{"duplicate":True,"act_id":act_id})
        if self._remaining(data,rec)<1:
            return _refusal("acts_exhausted","max_acts bound reached on grant or ancestor; refused whole",
                            acts_used=rec.get("acts_used",0),acts_remaining=0)
        for r in self._chain(data,rec):
            r["acts_used"]=r.get("acts_used",0)+1
            # Record on every ancestor: sibling replay dedupes via
            # the shared parent. Retention <= acts_used <= max_acts.
            if act_id not in r.setdefault("act_ids",[]): r["act_ids"].append(act_id)
        self._save(data)
        view=self._act_view(data,rec,subject,{"duplicate":False,"act_id":act_id,"verb":verb,
                                              "dell_numbers":sorted(dell_numbers) if dell_numbers else []})
        view["receipt"]=self._receipt("act",rec,"counted",
            {"verb":verb,"act_id":act_id,"acts_used":view["acts_used"],
             "acts_remaining":view["acts_remaining"]})
        return view
    def describe(self):
        data,err=self._load()
        if err: return err
        return {"ok":True,"grants":[{"grant_ref":grant_ref(r["grant_id"]),"issued_by":r["issued_by"],
            "subject":r["subject"],"operation":OPERATION,"scope":r["scope"],
            "parent_ref":grant_ref(r["parent_grant_id"]) if r.get("parent_grant_id") else None,
            "acts_used":r.get("acts_used",0),"acts_remaining":self._remaining(data,r),
            "issued_at":r["issued_at"],"revoked_at":r.get("revoked_at")} for r in data["grants"].values()]}
    def present_to_policy(self,policy,grant_id):
        data,err=self._load()
        if err: return err
        rec=data["grants"].get(grant_id) if isinstance(grant_id,str) else None
        if rec is None: return _refusal("grant_absent","no live envelope")
        bad=self._validate(data,rec,subject=rec["subject"],
                           verb=rec["scope"]["verbs"][0],require_dells=False)
        if bad: return bad
        d=self._act_view(data,rec,rec["subject"])
        issued=policy.issue_grant(issuer=self.owner,subject=rec["subject"],owner=self.owner,
            operation=OPERATION,target=self.owner,content=dict(rec["scope"]),max_depth=0,
            note="P2 latitude envelope presented at session construction")
        return {"ok":True,"policy_grant_id":issued["grant_id"],"descriptor":issued["descriptor"],"grant_ref":d["grant_ref"]}

class LatitudeSession:
    """Host-bound envelope+subject. Guest surface takes verb/Dells
    only — handle is never an argument a Psalm can supply."""
    def __init__(self,store,grant_id,subject):
        self._store=store; self._grant_id=grant_id; self.subject=subject
    def act_check(self,verb,dell_numbers=None):
        return self._store.check(self._grant_id,subject=self.subject,verb=verb,dell_numbers=dell_numbers)
    def act(self,verb,dell_numbers=None,act_id=None):
        return self._store.record_act(self._grant_id,subject=self.subject,verb=verb,
                                      dell_numbers=dell_numbers,act_id=act_id)
