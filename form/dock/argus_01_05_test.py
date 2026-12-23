"""ARGUS Ledger 0010 rows 01-05 disposition suite."""
import json, os, shutil, sys, tempfile, uuid
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
N=0
def check(name, cond):
    global N; print(("PASS " if cond else "FAIL ")+name)
    if not cond: raise AssertionError(name)
    N+=1

def row01():
    from form.mandell.idea import Idea, Provenance, ProvenanceSource
    from form.mandell.idea_persist import save_idea, load_idea
    from form.mandell.semantic_graph import SemanticGraph, DerivationKind, GraphConflictError, graph_path, graph_journal_path
    from form.persist import _STATE_DIR
    owner="ARGUS0105_"+uuid.uuid4().hex[:8]
    prov=Provenance(source=ProvenanceSource.HUMAN, activity="argus", agent="argus")
    def mk(t):
        i=Idea(title=t); save_idea(i,owner); return i
    try:
        house,sub,c1,c2=mk("House"),mk("Sub"),mk("C1"),mk("C2")
        g=SemanticGraph.load(owner)
        g.declare_dependency(house.id,house.id,DerivationKind.CHILD_COUNT,"room_count",subject_id=house.id,provenance=prov)
        stale=SemanticGraph.load(owner)
        g.nest(c1.id,house.id,prov); g.nest(c2.id,house.id,prov)
        check("01 setup count 2", load_idea(house.id,owner).get_active_properties().get("room_count")==2)
        try:
            stale.nest(c1.id,house.id,prov); raised=False
        except GraphConflictError: raised=True
        check("01 stale nest refused", raised)
        check("01 count unchanged", load_idea(house.id,owner).get_active_properties().get("room_count")==2)
        check("01 no journal left", not os.path.exists(graph_journal_path(owner)))
        check("01 graph still both children", sorted(SemanticGraph.load(owner).children(house.id))==sorted([c1.id,c2.id]))
    finally:
        shutil.rmtree(os.path.join(_STATE_DIR,f"ideas_{owner}"),ignore_errors=True)
        for p in (graph_path(owner),graph_journal_path(owner)):
            if os.path.exists(p): os.remove(p)

def row02():
    from form.dock.adapters import AdapterRegistry, FS_ADAPTER_ID
    with tempfile.TemporaryDirectory() as td:
        root=os.path.join(td,"root"); sub=os.path.join(root,"sub"); os.makedirs(sub)
        open(os.path.join(root,"secret.txt"),"w").write("outside")
        open(os.path.join(sub,"ok.txt"),"w").write("inside")
        state=os.path.join(td,"state")
        r1=AdapterRegistry("ace",state); r1.register_filesystem(root)
        r2=AdapterRegistry("ace",state)
        check("02 initial read", r2.call(FS_ADAPTER_ID,"read_file",{"path":"secret.txt"}).get("ok"))
        narrowed=r1.register_filesystem(sub,version="1.1.0")
        check("02 narrow registered", narrowed.get("ok"), )
        res=r2.call(FS_ADAPTER_ID,"read_file",{"path":"secret.txt"})
        check("02 stale driver refused outside narrowed root", not res.get("ok"))
        check("02 inside still readable", r2.call(FS_ADAPTER_ID,"read_file",{"path":"ok.txt"}).get("ok"))

def row03():
    from form.dock.session import GuestDock
    from form.dock.mcp_server import ReadOnlyDock
    with tempfile.TemporaryDirectory() as td:
        d=GuestDock("alice.smith","guest1",state_dir=td)
        res=d.propose("Idea one","words here","reason here")
        check("03 propose ok", res.get("ok"))
        check("03 canonical file", os.path.exists(os.path.join(td,"nursery_alice_smith.json")))
        check("03 no dotted file", not os.path.exists(os.path.join(td,"nursery_alice.smith.json")))
        lst=ReadOnlyDock("alice.smith",state_dir=td).nursery_list()
        check("03 read tier sees proposal", lst.get("ok") and len(lst.get("proposals",[]))==1)

def row04():
    from form.dock.mcp_server import ReadOnlyDock
    with tempfile.TemporaryDirectory() as td:
        json.dump({"__owner__":{"owner":"mallory"},"p1":{"status":"pending","label":"secret","words":"private"}},
                  open(os.path.join(td,"nursery_ace.json"),"w"))
        res=ReadOnlyDock("ace",state_dir=td).nursery_list()
        check("04 foreign nursery refused", not res.get("ok") and "secret" not in json.dumps(res))
        json.dump({"owner":"mallory","outcome_ledger":{"outcome_version":1,"outcome_seq":1,"records":{"o1":{"id":"o1"}}}},
                  open(os.path.join(td,"program_ace.json"),"w"))
        res2=ReadOnlyDock("ace",state_dir=td).receipts()
        check("04 foreign program refused", not res2.get("ok"))

def row05():
    from form.dock.mcp_server import ReadOnlyDock
    with tempfile.TemporaryDirectory() as td:
        json.dump({"owner":"ace","outcome_ledger":{"outcome_version":1,"outcome_seq":1,"records":{"o1":{"id":"o1","kind":"done"}}}},
                  open(os.path.join(td,"program_ace.json"),"w"))
        res=ReadOnlyDock("ace",state_dir=td).receipts()
        check("05 records extracted", res.get("receipts")==[{"id":"o1","kind":"done"}])
        json.dump({"owner":"ace","outcome_ledger":{"outcome_version":1,"outcome_seq":0,"records":{}}},
                  open(os.path.join(td,"program_ace.json"),"w"))
        check("05 empty ledger no metadata", ReadOnlyDock("ace",state_dir=td).receipts().get("receipts")==[])

def main():
    row01(); row02(); row03(); row04(); row05()
    print(f"{N}/{N}")
    return 0

def smoke():
    return main() == 0

if __name__=="__main__":
    sys.exit(main())
