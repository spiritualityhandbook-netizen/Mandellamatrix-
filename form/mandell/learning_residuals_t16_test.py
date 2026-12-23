#!/usr/bin/env python3
"""Tranche 16 — learning residuals F5/F6/F7 (dept13, former-repo PR 569 not-in-scope).

F5 explicit resolution must not say SELECTED when nothing selected
   (empty context), and explicit set must respect max_selected with
   over-limit ids receipted, not silently exceeding the bound.
F6 why_not_used must surface ROUTABLE=false (quarantined) as a
   blocking reason, not an empty list.
F7 eligibility text must name all five gates incl. participation
   (canonical_lifecycle), in influence reason/source and selector docs.

Label: INTEGRATION (isolated-owner Program, synthetic confirmed units
injected into nursery/plane; selector + influence exercised directly).
"""
from __future__ import annotations
import os, pathlib, sys
from types import SimpleNamespace
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, REPO)
from form.open import Program
from form.mandell.knowledge_selector import select_for_context
from form.mandell import knowledge_influence as ki
import form.mandell.knowledge_selector as ks

CHECKS=[]; _OWNERS=[]; _c=[0]
def check(n,c):
    CHECKS.append((n,bool(c)))
    if not c: print(f"  FAIL: {n}")
def fresh(units):
    _c[0]+=1; owner=f"t16-learning-isolated-{os.getpid()}-{_c[0]}"
    p=Program(owner=owner); _OWNERS.append(owner)
    if p.nursery.proposals: raise AssertionError("isolation violated")
    for kid,text in units:
        p.nursery.proposals[kid]=SimpleNamespace(status="confirmed",label=text,id=kid)
        p.cube.session.plane.units[kid]=SimpleNamespace(label=text,detail=text,words=text.lower())
    return p
def teardown():
    for o in _OWNERS:
        for f in pathlib.Path(REPO,"form","state").glob(f"*{o}*"):
            try: f.unlink()
            except OSError: pass

def smoke():
    # F5a empty context
    p=fresh([("k1","alpha knowledge")])
    r=select_for_context(p,"",explicit_ids=["k1"])
    check("F5a.selected_empty",r["selected"]==[])
    check("F5a.resolution_not_selected",r["explicit_choice"]["resolutions"].get("k1")=="NOT_SELECTED")
    check("F5a.selected_explicit_empty",r["explicit_choice"]["selected_explicit"]==[])
    # F5b cap: 7 explicit, max 5
    p=fresh([(f"k{i}",f"alpha topic{i} knowledge") for i in range(1,8)])
    r=select_for_context(p,"alpha knowledge",max_selected=5,explicit_ids=[f"k{i}" for i in range(1,8)])
    check("F5b.within_bound",len(r["selected"])<=5)
    res=r["explicit_choice"]["resolutions"]
    check("F5b.five_selected",sum(v=="SELECTED" for v in res.values())==5)
    check("F5b.two_over_limit",sum(v=="OVER_LIMIT" for v in res.values())==2)
    check("F5b.selected_explicit_matches",r["explicit_choice"]["selected_explicit"]==[s["id"] for s in r["selected"]])
    # F5c normal explicit still SELECTED (no regression)
    p=fresh([("k1","alpha knowledge"),("k2","beta knowledge")])
    r=select_for_context(p,"alpha",explicit_ids=["k1"])
    check("F5c.normal_selected",r["explicit_choice"]["resolutions"].get("k1")=="SELECTED" and r["selected"][0]["id"]=="k1")
    # F6 quarantined pair: selected but not routable
    p=fresh([("k1","plants need sunlight water"),("k2","plants never need sunlight water")])
    exp=ki.explain_influence(p,"k1",context="plants sunlight water")
    check("F6.setup_routable_false",exp["chain"]["ROUTABLE"].get("routable") is False)
    w=ki.why_not_used(p,"k1",context="plants sunlight water")
    check("F6.routable_blocking",any(x["state"]=="ROUTABLE" for x in w["blocking_reasons"]))
    # F7 five-gate text
    p=fresh([("k1","alpha knowledge")])
    e=ki.explain_influence(p,"k1",context="alpha")["chain"]["ELIGIBLE"]
    check("F7.eligible_true",e.get("eligible") is True)
    check("F7.reason_five", "five" in (e.get("reason") or "") and "participation" in (e.get("reason") or ""))
    check("F7.source_lifecycle","canonical_lifecycle" in (e.get("source") or ""))
    doc=(ks.__doc__ or "")+(select_for_context.__doc__ or "")
    check("F7.selector_doc_participation","participation" in doc.lower())
    check("F7.selector_doc_no_stale","confirmed status AND promoted to cube" not in doc)
    passed=sum(ok for _,ok in CHECKS)
    print(f"learning_residuals_t16: {passed}/{len(CHECKS)} checks green")
    return passed==len(CHECKS)
if __name__=="__main__":
    try: ok=smoke()
    finally: teardown()
    sys.exit(0 if ok else 1)
