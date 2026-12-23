"""Unified ledger index suite — derived-only, deterministic."""
from form.hcn.ledger_index import (
    LedgerIndexError, audit_ledger_shapes, build_index, query,
    verify_index)
from form.hcn.ledger_projection import project_receipts

SOURCES = {
    "trace": [
        {"id": "t2", "organ": "executor", "actor": "uni",
         "kind": "execute", "time": "2026-12-20T02:00:00Z"},
        {"id": "t1", "organ": "executor", "actor": "guest",
         "kind": "execute", "time": "2026-12-20T01:00:00Z"},
    ],
    "nursery": [
        {"operation_id": "op1", "actor": "ace",
         "kind": "confirm", "created_at": "2026-12-20T03:00:00Z"},
        {"operation_id": "op2"},  # sparse: coverage named, not invented
    ],
    "mandell_ledger": [
        {"entry": "0027", "author": "argus", "type": "audit",
         "timestamp": "2026-12-20T00:00:00Z"},
    ],
}

def main():
    rows = []
    def check(name, cond):
        rows.append((name, bool(cond)))
    idx = build_index(SOURCES)
    check("derived_only", idx["authority"] == "none_derived_index"
          and idx["holds_truth"] is False and idx["mutations"] == 0)
    check("total", idx["total"] == 5)
    check("deterministic", build_index(SOURCES)["index_hash"]
          == idx["index_hash"])
    check("organ_bucket", [r["id"] for r in query(idx, organ="executor")]
          == ["t1", "t2"])  # time-ordered
    check("actor_bucket", [r["id"] for r in query(idx, actor="ace")]
          == ["op1"])
    check("kind_bucket", len(query(idx, kind="execute")) == 2)
    check("source_bucket", len(query(idx, source="nursery")) == 2)
    check("combined_filter", [r["id"] for r in query(
        idx, organ="executor", actor="guest")] == ["t1"])
    check("time_range", [r["id"] for r in query(
        idx, since="2026-12-20T01:30:00Z",
        until="2026-12-20T02:30:00Z")] == ["t2"])
    check("unknown_bucket_empty", query(idx, actor="nobody") == [])
    check("sparse_named_unknown", idx["coverage"]["missing_actor"] == 1
          and idx["coverage"]["missing_time"] == 1
          and idx["coverage"]["missing_organ"] == 3)
    check("no_invented_actor", all(
        r["actor"] != "unknown" for r in idx["rows"]))
    audit = audit_ledger_shapes(SOURCES)
    check("audit_sources", set(audit["sources"])
          == {"trace", "nursery", "mandell_ledger"})
    check("audit_field_coverage",
          audit["sources"]["nursery"]["actor_coverage"] == 0.5)
    check("conserved", verify_index(idx, SOURCES)["verdict"]
          == "CONSERVED")
    tampered = dict(idx, rows=idx["rows"][:-1])
    check("tamper_named", verify_index(tampered, SOURCES)["verdict"]
          == "DIVERGED")
    check("projection_agrees", project_receipts(SOURCES)["total"]
          == idx["total"])
    try:
        build_index({"x": [{"id": 1}, "bad"]})
        check("malformed_refused", False)
    except LedgerIndexError:
        check("malformed_refused", True)
    try:
        query(idx, bogus="x")
        check("bad_query_refused", False)
    except LedgerIndexError:
        check("bad_query_refused", True)
    passed = sum(1 for _, ok in rows if ok)
    for name, ok in rows:
        print(f"[{'PASS' if ok else 'FAIL'}] {name}")
    print(f"ledger_index {passed}/{len(rows)}")
    return 0 if passed == len(rows) else 1

def smoke():
    return main() == 0

if __name__ == "__main__":
    raise SystemExit(main())
