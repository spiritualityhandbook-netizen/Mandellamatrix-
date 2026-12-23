"""Compositional ledger suite — parts make the whole (Ace 2026-12-20)."""
from form.hcn.compositional_ledger import (
    CompositionError, component_catalog, emit_receipt, compose,
    whole_receipt, verify_whole)
from form.hcn.ledger_index import merkle_root, build_index, query

def main():
    rows = []
    def check(name, cond):
        rows.append((name, bool(cond)))

    cat = component_catalog()
    fams = {c["family"] for c in cat}
    check("families_all", {"dell", "organ", "dock", "nursery",
          "executor", "adapter", "psalm", "workspace"} <= fams)
    check("dells_101", sum(c["family"] == "dell" for c in cat) == 101)
    check("organs_23", sum(c["family"] == "organ" for c in cat) == 23)
    check("identity_five", all(
        set(("name", "job", "handoff", "health_test", "ledger"))
        <= set(c) for c in cat))
    check("unknown_named_not_invented", all(
        c["unknown_factors"] == [k for k in
            ("job", "handoff", "health_test", "ledger") if not c[k]]
        for c in cat))
    # psalm/workspace modules absent on this branch: orphan named,
    # never silently dropped from the whole.
    orphans = {c["id"] for c in cat if c["orphan"]}
    check("absent_named_orphan",
          any(i.startswith("psalm") for i in orphans)
          or any(c["family"] == "psalm" and c["present"] for c in cat))

    r1 = emit_receipt("organ:nursery", "confirm", actor="ace",
                      time="2026-12-20T01:00:00Z", payload={"pid": "p1"})
    r2 = emit_receipt("dell:10", "execute", actor="uni",
                      time="2026-12-20T02:00:00Z", payload={"ok": True})
    check("receipt_identity", r1["identity"]["name"] == "nursery"
          and r1["identity"]["job"] and "ledger" in r1["identity"])
    check("receipt_hash_stable", r1["hash"] == emit_receipt(
        "organ:nursery", "confirm", actor="ace",
        time="2026-12-20T01:00:00Z", payload={"pid": "p1"})["hash"])
    try:
        emit_receipt("organ:nope", "x"); check("unknown_component_refused", False)
    except CompositionError:
        check("unknown_component_refused", True)
    try:
        emit_receipt("organ:nursery", ""); check("empty_kind_refused", False)
    except CompositionError:
        check("empty_kind_refused", True)

    parent = compose("whole:dellmatrix", [r1, r2])
    check("parent_merkle", parent["children_root"]
          == merkle_root([r1["hash"], r2["hash"]]))
    check("parent_order_independent",
          compose("whole:dellmatrix", [r2, r1])["hash"] == parent["hash"])
    check("merkle_empty_named", merkle_root([]) is None)
    tampered = dict(r1, payload={"pid": "evil"})
    check("tamper_changes_verify",
          verify_whole(parent, [tampered, r2])["verdict"] == "DIVERGED")
    check("missing_child_named",
          any("missing_child" in d for d in
              verify_whole(parent, [r1])["divergences"]))

    whole = whole_receipt([r1, r2])
    check("whole_verifies_parts",
          verify_whole(whole, [r1, r2])["verdict"] == "CONSERVED")
    check("whole_names_orphans", set(orphans) <= set(whole["orphans"]))
    check("whole_coverage_honest",
          whole["parts_present"] + len(whole["orphans"])
          == whole["parts_total"] == len(cat))
    check("derived_no_truth", whole["holds_truth"] is False
          and whole["mutations"] == 0)

    # Wave5: verify_whole actually checks every hash it claims.
    check("verify_unanchored_named",
          verify_whole(whole, [r1, r2])["anchored"] is False
          and "unkeyed" in verify_whole(whole, [r1, r2])["hash_check"])
    forged_parent = dict(whole, parts_present=whole["parts_present"] + 1)
    check("parent_tamper_named",
          "parent_hash_diverged" in
          verify_whole(forged_parent, [r1, r2])["divergences"])
    check("extra_child_named",
          any(d.startswith("extra_child:")
              for d in verify_whole(parent, [r1, r2, r1])["divergences"])
          or any(d.startswith("duplicate_child:")
                 for d in verify_whole(parent, [r1, r2, r1])["divergences"]))
    r3 = emit_receipt("dell:11", "execute", actor="uni",
                      time="2026-12-20T03:00:00Z")
    check("extra_distinct_child_named",
          any(d.startswith("extra_child:")
              for d in verify_whole(parent, [r1, r2, r3])["divergences"]))
    check("child_hashes_divergence_named",
          "child_hashes_diverged" in verify_whole(
              dict(parent, child_hashes=["0" * 64]),
              [r1, r2])["divergences"])
    try:
        compose("whole:x", [r1, r1]); check("compose_duplicate_refused", False)
    except CompositionError:
        check("compose_duplicate_refused", True)
    try:
        compose("whole:x", [{"hash": "abc"}])
        check("compose_missing_id_refused", False)
    except CompositionError:
        check("compose_missing_id_refused", True)

    # Receipts flow into the unified index like every other ledger.
    idx = build_index({"compositional": [r1, r2]})
    check("index_queryable", len(query(idx, organ="nursery")) == 1
          and len(query(idx, actor="uni")) == 1)

    passed = sum(ok for _, ok in rows)
    for name, ok in rows:
        print(f"[{'PASS' if ok else 'FAIL'}] {name}")
    print(f"compositional_ledger {passed}/{len(rows)}")
    return 0 if passed == len(rows) else 1

def smoke():
    return main() == 0

if __name__ == "__main__":
    raise SystemExit(main())
