"""Ledger access: ask anything, scoped, derived only."""
from form.hcn.compositional_ledger import emit_receipt
from form.hcn.ledger_query import LedgerQuery, LedgerQueryError, main

R = []
def _rec(n, ok): R.append((n, bool(ok)))

def smoke():
    del R[:]
    recs = [
        emit_receipt("organ:nursery", "confirm", actor="ace",
                     time="2026-12-20T01:00:00Z"),
        emit_receipt("organ:nursery", "propose", actor="guest1",
                     time="2026-12-20T02:00:00Z"),
        emit_receipt("dell:1", "execute", actor="ace",
                     time="2026-12-20T03:00:00Z"),
    ]
    q = LedgerQuery({"receipts": recs})
    h = q.ask({"question": "component_history",
               "component": "organ:nursery"})
    _rec("history.identity_and_rows", h["component"]["name"] == "nursery"
         and len(h["rows"]) == 2 and h["mutations"] == 0)
    a = q.ask({"question": "actor_trail", "actor": "ace"})
    _rec("actor.trail", len(a["rows"]) == 2)
    k = q.ask({"question": "kind_time", "kind": "execute",
               "since": "2026-12-20T02:30:00Z",
               "until": "2026-12-20T04:00:00Z"})
    _rec("kind_time.range", len(k["rows"]) == 1)
    w = q.ask({"question": "whole_verify"})
    _rec("whole.conserved", w["verdict"] == "CONSERVED"
         and w["whole"]["parts_total"] >= 129)
    o = q.ask({"question": "orphan_coverage"})
    _rec("coverage.named", "orphans" in o and "coverage" in o
         and o["parts_total"] >= 129)
    c = q.ask({"question": "handoff_chain", "component": "organ:nursery"})
    _rec("handoff.walk", c["chain"][0] == "organ:nursery")
    g = LedgerQuery({"receipts": recs}, scope_actor="guest1")
    gh = g.ask({"question": "component_history",
                "component": "organ:nursery"})
    _rec("guest.scoped_rows", len(gh["rows"]) == 1)
    try:
        g.ask({"question": "actor_trail", "actor": "ace"})
        _rec("guest.other_actor_refused", False)
    except LedgerQueryError:
        _rec("guest.other_actor_refused", True)
    try:
        q.ask({"question": "component_history", "component": "nope:x"})
        _rec("unknown_component_refused", False)
    except LedgerQueryError:
        _rec("unknown_component_refused", True)
    try:
        q.ask({"question": "bogus"})
        _rec("unknown_question_refused", False)
    except LedgerQueryError:
        _rec("unknown_question_refused", True)
    _rec("cli.coverage_exit0",
         main(["orphan_coverage"]) == 0)
    from form.dock.mcp_server import ReadOnlyDock
    dock = ReadOnlyDock("ace", state_dir="/nonexistent-ledger-query")
    names = [t["name"] for t in dock.tools_list()]
    _rec("dock.tool_listed", "dellmatrix_ledger_query" in names)
    res = dock.call_tool("dellmatrix_ledger_query",
                         {"question": "orphan_coverage"})
    _rec("dock.query_ok", res.get("ok") is True
         and res.get("owner_binding") == "ace")
    bad = dock.call_tool("dellmatrix_ledger_query",
                         {"question": "actor_trail", "actor": "ace",
                          "owner": "mallory"})
    _rec("dock.authority_field_refused", bad.get("ok") is False)
    passed = sum(1 for _, ok in R if ok)
    for n, ok in R:
        print(("PASS " if ok else "FAIL ") + n)
    print(f"{passed}/{len(R)}")
    return passed == len(R)

if __name__ == "__main__":
    raise SystemExit(0 if smoke() else 1)
