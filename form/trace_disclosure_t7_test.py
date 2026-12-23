#!/usr/bin/env python3
"""Tranche 7 — Trace disclosure (studio audit dept 8, D8-01..09).

Contract: every truncation disclosed with counts; propose_chain
refuses whole instead of cutting detail into invalid JSON;
failure vs success distinguishable in trace/history/receipts;
retained receipt history not rewritable by a returned receipt.
Isolated state only (temp dirs + unique Program owner, cleaned).
"""
import glob
import json
import os
import shutil
import tempfile

RESULTS = []


def _rec(name, cond, detail=""):
    RESULTS.append((name, bool(cond), str(detail)[:300]))


def _cleanup(owner):
    base = os.path.join("form", "state")
    if not os.path.isdir(base):
        return
    for pat in (f"program_{owner}.json", f"nursery_{owner}.json",
                f"checkpoint_{owner}_*", f"gen_{owner}_*",
                f"current_{owner}.json"):
        for f in glob.glob(os.path.join(base, pat)):
            os.remove(f)
    for d in glob.glob(os.path.join(base, f"ideas_{owner}*")):
        if os.path.isdir(d):
            shutil.rmtree(d)


def main():
    RESULTS.clear()
    from form.open import Program
    from form.mandell.executor import execute_seed
    from form.mandell.core_ii_exec import attach, execute_core_ii

    owner = "T7TraceDisclosure"
    _cleanup(owner)
    p = Program(owner=owner)
    st = attach(p)
    p.history = []
    if hasattr(p, "history_outcomes"):
        p.history_outcomes = []

    # D8-06: failed atom distinguishable from success (trace+history)
    r1 = execute_seed(p, "55[Set] :: a=1")
    r2 = execute_seed(p, "53[Scope] :: no_such_scope")
    _rec("setup set ok / scope fails",
         r1.get("ok") and not r2.get("ok"), f"{r1.get('ok')}/{r2.get('ok')}")
    outs = getattr(st, "trace_outcomes", None) or []
    _rec("D8-06 trace outcomes distinguish ok vs error",
         len(outs) >= 2 and outs[-2].get("ok") is True
         and outs[-1].get("ok") is False
         and "scope_unknown" in str(outs[-1].get("error")),
         f"outs={outs[-2:]}")
    houts = getattr(p, "history_outcomes", None) or []
    _rec("D8-06 history outcomes distinguish ok vs error",
         len(houts) == len(p.history)
         and any(isinstance(o, dict) and o.get("ok") is False
                 for o in houts)
         and any(isinstance(o, dict) and o.get("ok") is True
                 for o in houts),
         f"houts={houts} hist={p.history}")

    # D8-01: Trace 90 discloses retained/dropped/total/shown
    st.traces = [f"55[Set]::k{i}={i}" for i in range(512)]
    st.trace_outcomes = [{"ok": True, "error": ""} for _ in range(512)]
    st.traces_dropped_total = 89
    r = execute_seed(p, "90[Trace]")
    cell = st.last_result or {}
    msgs = " | ".join(r.get("messages") or [])
    _rec("D8-01 Trace cell discloses dropped/total/shown/truncated",
         cell.get("count") == 512 and cell.get("dropped") == 89
         and cell.get("total") == 601 and cell.get("shown") == 8
         and cell.get("truncated") is True
         and len(cell.get("outcomes") or []) == 512,
         f"cell keys={sorted(cell)} dropped={cell.get('dropped')}")
    _rec("D8-01 Trace message discloses counts + outcome marks",
         "512 retained" in msgs and "89 dropped" in msgs
         and "601" in msgs and "[ok]" in msgs, msgs[:240])

    # D8-07: note_seed failure surfaced, not swallowed
    class Boom:
        core_ii = st
        def note_seed(self, *a, **k):
            raise RuntimeError("boom-history")
    msgs2 = []
    rr = execute_core_ii(Boom(), 55, "Set", "x=1", msgs2)
    _rec("D8-07 note_seed failure disclosed in messages+result",
         rr.get("ok") is True
         and rr.get("history_recorded") is False
         and "boom-history" in str(rr.get("history_error"))
         and any("note_seed failed" in m for m in msgs2),
         f"rr={ {k: rr.get(k) for k in ('ok','history_recorded','history_error')} } msgs={msgs2}")

    # D8-02: history cap/entry/label truncations counted + Discover wording
    p.history = []
    if hasattr(p, "history_outcomes"):
        p.history_outcomes = []
    p.history_dropped_total = 0
    p.history_truncated_total = 0
    for i in range(30):
        p.note(f"label{i}")
    _rec("D8-02 history dropped counted",
         len(p.history) == 24
         and getattr(p, "history_dropped_total", None) == 6,
         f"len={len(p.history)} dropped={getattr(p,'history_dropped_total',None)}")
    p.note("x" * 200)
    p.note_seed(55, "Set", "y" * 100)
    _rec("D8-02 entry+label truncations counted",
         getattr(p, "history_truncated_total", 0) >= 2,
         f"trunc={getattr(p,'history_truncated_total',None)}")
    r = execute_seed(p, "35[Discover] :: trace")
    ld = getattr(p, "last_discover", {}) or {}
    msgs = " | ".join(r.get("messages") or [])
    _rec("D8-02 Discover trace discloses retained/dropped/total",
         ld.get("retained") == len(p.history)
         and ld.get("dropped", 0) >= 6
         and ld.get("total") == ld.get("retained", 0) + ld.get("dropped", 0)
         and "retained" in msgs and "dropped" in msgs,
         f"ld={ {k: ld.get(k) for k in ('count','retained','dropped','total','shown')} } msgs={msgs[:200]}")

    with tempfile.TemporaryDirectory() as td:
        from form.dock.session import GuestDock
        from form.dock.mcp_server import ReadOnlyDock
        from form.dock.adapters import AdapterRegistry

        # D8-03: propose_chain refuses whole, never invalid-JSON detail
        g = GuestDock("t7owner", "t7guest", state_dir=td)
        chain = " > ".join(f"55[Set] :: k{i}={i}" for i in range(120))
        _rec("setup chain under words cap", len(chain) < 5000, len(chain))
        res = g.propose_chain(chain, "long chain evidence")
        lst = g.nursery_list()
        _rec("D8-03 long propose_chain refused whole, zero filed",
             res.get("ok") is False
             and (res.get("refusal") or {}).get("kind") == "bound_exceeded"
             and len(lst.get("proposals") or []) == 0,
             f"res={str(res)[:240]} filed={len(lst.get('proposals') or [])}")
        ok_chain = g.propose_chain("55[Set] :: city=dallas", "short")
        props = g.nursery_list().get("proposals") or []
        detail_ok = False
        if props:
            try:
                detail_ok = "chain_atoms" in json.loads(props[0]["detail"])
            except Exception:
                detail_ok = False
        _rec("D8-03 short chain filed with valid-JSON detail",
             ok_chain.get("ok") is True and detail_ok,
             f"ok={ok_chain.get('ok')} detail_ok={detail_ok}")
        _rec("D8-09 propose returns compositional receipt, non-durable named",
             isinstance(ok_chain.get("compositional_receipt"), dict)
             and ok_chain["compositional_receipt"].get("durable") is False
             and bool(ok_chain["compositional_receipt"].get("id")),
             f"receipt={str(ok_chain.get('compositional_receipt'))[:200]}")

        # D8-04 guest receipts disclosure
        for i in range(24):
            g.propose(f"label{i}", f"words {i}", "reason")
        rec = g.receipts(limit=20)
        _rec("D8-04 guest receipts total/returned/truncated",
             rec.get("total") == 25 and rec.get("returned") == 20
             and rec.get("truncated") is True
             and len(rec.get("receipts") or []) == 20,
             f"total={rec.get('total')} returned={rec.get('returned')} trunc={rec.get('truncated')}")

        # D8-09 undock receipt non-null + disclosed process-local
        und = g.call_tool("dellmatrix_undock", {})
        _rec("D8-09 undock receipt present, durability disclosed",
             und.get("ok") is True
             and isinstance(und.get("receipt"), dict)
             and und["receipt"].get("durable") is False,
             f"und={str(und)[:220]}")

        # D8-04 MCP receipts + ledger_query precap disclosure
        records = [{"id": f"r{i}", "actor": "alice", "kind": "propose",
                    "time": f"2026-01-01T00:{i // 60:02d}:{i % 60:02d}"}
                   for i in range(150)]
        with open(os.path.join(td, "program_t7owner.json"), "w") as fh:
            json.dump({"owner": "t7owner",
                       "outcome_ledger": {"version": 1, "seq": 150,
                                          "records": records}}, fh)
        dock = ReadOnlyDock("t7owner", state_dir=td)
        rec = dock.receipts(limit=20)
        _rec("D8-04 MCP receipts total/returned/truncated",
             rec.get("total") == 150 and rec.get("returned") == 20
             and rec.get("truncated") is True,
             f"total={rec.get('total')} returned={rec.get('returned')}")
        lq = dock.ledger_query({"question": "actor_trail",
                                "actor": "alice", "limit": 1000})
        _rec("D8-04 ledger_query precap + row truncation disclosed",
             lq.get("ok") is True
             and lq.get("source_total") == 150
             and lq.get("source_returned") == 100
             and lq.get("source_truncated") is True
             and lq.get("rows_total") == 100
             and lq.get("rows_returned") == 100
             and lq.get("rows_truncated") is False,
             f"lq={ {k: lq.get(k) for k in ('source_total','source_returned','source_truncated','rows_total','rows_returned','rows_truncated')} }")

        # D8-04/05 adapter receipts disclosure + limit validation
        reg = AdapterRegistry("t7owner", td)
        with open(reg._receipts_path(), "w") as fh:
            for i in range(60):
                fh.write(json.dumps({"receipt_id": str(i)}) + "\n")
        rec = reg.receipts(limit=50)
        _rec("D8-04 adapter receipts total/returned/truncated",
             rec.get("total") == 60 and rec.get("returned") == 50
             and rec.get("truncated") is True,
             f"total={rec.get('total')} returned={rec.get('returned')}")
        _rec("D8-05 adapter limit 0/-1/bool refused",
             reg.receipts(limit=0).get("ok") is False
             and reg.receipts(limit=-1).get("ok") is False
             and reg.receipts(limit=True).get("ok") is False,
             f"0={reg.receipts(limit=0)} -1={reg.receipts(limit=-1)}")

    # D8-04 ledger_query row slice disclosure (direct)
    from form.hcn.ledger_query import LedgerQuery
    rows = [{"id": f"r{i}", "actor": "alice", "kind": "k",
             "time": f"2026-01-01T00:00:{i % 60:02d}"} for i in range(30)]
    lq = LedgerQuery({"receipts": rows}).ask(
        {"question": "actor_trail", "actor": "alice", "limit": 10})
    _rec("D8-04 LedgerQuery rows_total/returned/truncated",
         lq.get("rows_total") == 30 and lq.get("rows_returned") == 10
         and lq.get("rows_truncated") is True and len(lq["rows"]) == 10,
         f"{ {k: lq.get(k) for k in ('rows_total','rows_returned','rows_truncated')} }")

    # D8-09 emission ids unique + timed + capped disclosure fields
    from form.hcn.compositional_ledger import emit_safe
    e1 = emit_safe("dock:dock", "propose", actor="g")
    e2 = emit_safe("dock:dock", "propose", actor="g")
    _rec("D8-09 emission ids unique, timed, durability named",
         e1.get("id") != e2.get("id") and e1.get("time")
         and e1.get("durable") is False
         and "emissions_dropped_total" in e1,
         f"ids={e1.get('id')} / {e2.get('id')} time={e1.get('time')}")

    # D8-08 returned receipt cannot rewrite retained history
    with tempfile.TemporaryDirectory() as td:
        from form.dell_matrix.nursery import Nursery
        n = Nursery(owner="t7owner",
                    path=os.path.join(td, "nursery_t7owner.json"))
        prop = n.add("label", words="words", reason="r")
        out = n.organize_proposal(prop.id, actor="owner",
                                  topic="topic1", tags=["a"])
        _rec("setup organize ok", out.get("ok") is True, str(out)[:160])
        receipt = out.get("receipt") or {}
        if receipt.get("after"):
            receipt["after"]["tags"].append("MUTATED_BY_CALLER")
            receipt["after"]["topic"] = "MUTATED"
        stored = list(n.organization_edit_receipts.values())
        _rec("D8-08 stored receipt history not rewritable via returned",
             bool(stored)
             and "MUTATED_BY_CALLER" not in stored[-1]["after"]["tags"]
             and stored[-1]["after"]["topic"] != "MUTATED"
             and "MUTATED_BY_CALLER" not in
             (n.last_organization_receipt or {}).get("after", {}).get("tags", []),
             f"stored_after={stored[-1]['after'] if stored else None}")

    # execute receipt detail truncation disclosed
    from form.dock.execute import OwnerExecuteDock as ExecuteDock
    import inspect
    src = inspect.getsource(ExecuteDock._receipt)
    _rec("execute receipt detail truncation fields present",
         "detail_truncated" in src and "detail_original_chars" in src,
         "source inspection")

    _cleanup(owner)
    failed = [r for r in RESULTS if not r[1]]
    for name, ok, detail in RESULTS:
        print(f"{'PASS' if ok else 'FAIL'} {name} :: {detail}")
    print(f"{len(RESULTS) - len(failed)}/{len(RESULTS)} passed")
    # regress runner requires the literal True (r is True), not 0/1.
    return not failed


def smoke():
    return main()


if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
