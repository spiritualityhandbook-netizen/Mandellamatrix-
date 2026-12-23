#!/usr/bin/env python3
"""Ledger access — six fixed questions, derived only.

One query surface over the compositional ledger (130 catalogued
parts: 101 Dells + 23 organs + 6 families, identity five) +
unified index: component history, actor trail, kind/time range,
whole verification (unkeyed-hash consistency check, not
tamper-proofing), orphan/coverage report, hand-off chain walk.
Answers cover only the sources supplied (the dock caller
precaps them), never silently all history.

Scope: owner (scope_actor None) sees all rows; a guest scope sees
only its own actor rows and may not trail another actor. Catalog and
coverage aggregates are public shape, never other actors' rows.
Derived only: holds no truth, ledgers remain authority, mutations 0.
Unknown question/component refuses whole, named.

CLI: python3 -m form.hcn.ledger_query <question> [--component ID]
     [--actor A] [--kind K] [--since T] [--until T]
     [--sources FILE.json] [--scope-actor A]
"""
from __future__ import annotations
import argparse, copy, json, re, sys

from form.hcn.compositional_ledger import (
    component_catalog, verify_whole, whole_receipt)
from form.hcn.ledger_index import (
    audit_ledger_shapes, build_index, query as index_query)

class LedgerQueryError(ValueError):
    """Unknown question/component or scope breach; refuses whole."""

QUESTIONS = ("component_history", "actor_trail", "kind_time",
             "whole_verify", "orphan_coverage", "handoff_chain")

def _rows(rows, limit):
    """T7/D8-04: a sliced row answer carries its own counts."""
    return {"rows": rows[-limit:], "rows_total": len(rows),
            "rows_returned": min(limit, len(rows)),
            "rows_truncated": len(rows) > limit, "limit": limit}

def _base(**extra):
    return {"authority": "none_derived_query", "holds_truth": False,
            "mutations": 0, "label": "DERIVED", **extra}

class LedgerQuery:
    def __init__(self, sources=None, scope_actor=None):
        self.sources = sources or {}
        self.scope_actor = scope_actor
        self.index = build_index(self.sources)
        self.catalog = {c["id"]: c for c in component_catalog()}

    def _scoped(self, rows):
        if self.scope_actor is None:
            return rows
        return [r for r in rows if r.get("actor") == self.scope_actor]

    def _component(self, cid):
        comp = self.catalog.get(cid)
        if comp is None:
            raise LedgerQueryError(f"component_unknown:{cid}")
        return comp

    def ask(self, question) -> dict:
        if not isinstance(question, dict):
            raise LedgerQueryError("question_not_an_object")
        name = question.get("question")
        if name not in QUESTIONS:
            raise LedgerQueryError(f"question_unknown:{name}")
        limit = question.get("limit", 100)
        if not isinstance(limit, int) or isinstance(limit, bool) \
                or not 1 <= limit <= 1000:
            raise LedgerQueryError("limit_out_of_bounds")
        handler = getattr(self, f"_q_{name}")
        return handler(question, limit)

    def _q_component_history(self, q, limit):
        comp = self._component(q.get("component"))
        rows = [r for r in self.index["rows"]
                if r["organ"] in (comp["name"], comp["id"])
                or r["id"].startswith(comp["id"] + ":")]
        return _base(question="component_history",
                     component=copy.deepcopy(comp),
                     **_rows(self._scoped(rows), limit))

    def _q_actor_trail(self, q, limit):
        actor = q.get("actor")
        if not isinstance(actor, str) or not actor:
            raise LedgerQueryError("actor_required")
        if self.scope_actor is not None and actor != self.scope_actor:
            raise LedgerQueryError("actor_out_of_scope")
        return _base(question="actor_trail", actor=actor,
                     **_rows(index_query(self.index, actor=actor),
                             limit))

    def _q_kind_time(self, q, limit):
        filters = {k: q[k] for k in ("kind", "since", "until")
                   if q.get(k) is not None}
        if not filters:
            raise LedgerQueryError("kind_or_time_required")
        for v in filters.values():
            if not isinstance(v, str) or not v:
                raise LedgerQueryError("filter_malformed")
        rows = self._scoped(index_query(self.index, **filters))
        return _base(question="kind_time", filters=filters,
                     **_rows(rows, limit))

    def _children(self):
        out = []
        for records in self.sources.values():
            for rec in records:
                if isinstance(rec, dict) and rec.get("hash") \
                        and rec.get("id"):
                    if self.scope_actor is None or \
                            rec.get("actor") == self.scope_actor:
                        out.append(rec)
        return out

    def _q_whole_verify(self, q, limit):
        children = self._children()
        whole = whole_receipt(children)
        verdict = verify_whole(whole, children)
        return _base(question="whole_verify", whole=whole,
                     children=len(children), **verdict)

    def _q_orphan_coverage(self, q, limit):
        orphans = sorted(c["id"] for c in self.catalog.values()
                         if c["orphan"])
        unknown = {}
        for comp in self.catalog.values():
            for factor in comp["unknown_factors"]:
                unknown[factor] = unknown.get(factor, 0) + 1
        return _base(
            question="orphan_coverage",
            parts_total=len(self.catalog),
            parts_present=len(self.catalog) - len(orphans),
            orphans=orphans, unknown_factors=unknown,
            coverage=self.index["coverage"],
            shapes=audit_ledger_shapes(self.sources)["sources"],
            index_total=self.index["total"],
            index_hash=self.index["index_hash"])

    def _q_handoff_chain(self, q, limit):
        start = self._component(q.get("component"))["id"]
        chain, seen, frontier = [start], {start}, [start]
        while frontier and len(chain) < limit:
            nxt = []
            for cid in frontier:
                text = self.catalog[cid].get("handoff") or ""
                for other_id, other in self.catalog.items():
                    if other_id in seen:
                        continue
                    if other_id in text or re.search(
                            r"\b" + re.escape(other["name"]) + r"\b",
                            text):
                        seen.add(other_id)
                        chain.append(other_id)
                        nxt.append(other_id)
            frontier = nxt
        return _base(question="handoff_chain", start=start,
                     chain=chain, chain_returned=len(chain),
                     chain_truncated=bool(frontier)
                     and len(chain) >= limit, limit=limit,
                     handoffs={cid: self.catalog[cid].get("handoff")
                               for cid in chain})

def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="ledger_query")
    parser.add_argument("question", choices=QUESTIONS)
    for flag in ("component", "actor", "kind", "since", "until",
                 "sources", "scope-actor"):
        parser.add_argument(f"--{flag}")
    parser.add_argument("--limit", type=int, default=100)
    args = parser.parse_args(argv)
    sources = {}
    if args.sources:
        with open(args.sources, encoding="utf-8") as fh:
            sources = json.load(fh)
    question = {"question": args.question, "limit": args.limit}
    for key in ("component", "actor", "kind", "since", "until"):
        value = getattr(args, key)
        if value is not None:
            question[key] = value
    try:
        result = LedgerQuery(
            sources, scope_actor=args.scope_actor).ask(question)
    except LedgerQueryError as exc:
        print(json.dumps({"ok": False, "refusal": str(exc)}))
        return 1
    print(json.dumps({"ok": True, **result}, indent=2, default=str))
    return 0

if __name__ == "__main__":
    sys.exit(main())
