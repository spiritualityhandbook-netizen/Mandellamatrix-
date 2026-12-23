#!/usr/bin/env python3
"""F-N4 hidden-flow audit instrument + F-N5 watermark receipt.

Pure, read-only. An influence/flow record names an ``output`` and
``legs`` — each leg ``{source, gate, receipt, kind?, legs?}`` —
and the audit walks the legs backward (nested legs included, so
branch and timing legs are walked like any other). A leg with
neither a gate nor a receipt is a finding: influence that arrived
through no gate and left no receipt is hidden flow. A leg with no
source is malformed and is also a finding. Nothing is mutated and
no direction-to-operator mapping is invented or assumed; ``kind``
is carried through verbatim for the reader.

F-N5: a ledger-reading flow receipt carries
``computed_at_watermark`` — the ledger watermark the flow was
computed at. When no watermark is supplied the field is explicit
``None`` plus a ``missing_watermark`` finding; a watermark is
never fabricated.
"""
from __future__ import annotations

import copy
from typing import Any, Dict, List, Optional


def _present(v: Any) -> bool:
    return v is not None and v != "" and v is not False


def _walk(legs: Any, path: str, findings: List[Dict[str, Any]]) -> int:
    walked = 0
    if legs is None:
        return 0
    if not isinstance(legs, list):
        findings.append({"path": path, "source": None, "kind": None,
                         "reason": "legs_not_a_list"})
        return 0
    for i, leg in enumerate(legs):
        here = f"{path}[{i}]"
        walked += 1
        if not isinstance(leg, dict):
            findings.append({"path": here, "source": None, "kind": None,
                             "reason": "leg_not_a_record"})
            continue
        source = leg.get("source")
        kind = leg.get("kind")
        if not (isinstance(source, str) and source):
            findings.append({"path": here, "source": source,
                             "kind": kind, "reason": "missing_source"})
        if not _present(leg.get("gate")) \
                and not _present(leg.get("receipt")):
            findings.append({"path": here, "source": source,
                             "kind": kind,
                             "reason": "no_gate_no_receipt"})
        walked += _walk(leg.get("legs"), f"{here}.legs", findings)
    return walked


def audit_hidden_flow(record: Any, *,
                      require_watermark: bool = False) -> Dict[str, Any]:
    """Audit one influence record; returns findings, never mutates."""
    if not isinstance(record, dict):
        return {"ok": False, "output": None, "legs_walked": 0,
                "computed_at_watermark": None,
                "findings": [{"path": "$", "source": None, "kind": None,
                              "reason": "record_not_a_record"}]}
    findings: List[Dict[str, Any]] = []
    walked = _walk(record.get("legs"), "legs", findings)
    watermark = record.get("computed_at_watermark")
    if (require_watermark or record.get("ledger_reading")
            or "computed_at_watermark" in record) \
            and not _present(watermark):
        findings.append({"path": "$", "source": None, "kind": None,
                         "reason": "missing_watermark"})
        watermark = None
    return {"ok": not findings,
            "output": record.get("output"),
            "legs_walked": walked,
            "computed_at_watermark": watermark,
            "findings": findings}


def make_flow_receipt(output: Any, legs: Any, *,
                      computed_at_watermark: Optional[Any] = None,
                      ledger_reading: bool = True) -> Dict[str, Any]:
    """Build a flow receipt that always carries the watermark field.

    Missing watermark stays explicit None with a finding — it is
    never invented. Legs are deep-copied so later caller mutation
    cannot rewrite the receipt.
    """
    record = {"output": output, "legs": copy.deepcopy(legs),
              "ledger_reading": ledger_reading,
              "computed_at_watermark": computed_at_watermark}
    audit = audit_hidden_flow(record)
    return {"output": output,
            "legs": record["legs"],
            "computed_at_watermark": audit["computed_at_watermark"],
            "legs_walked": audit["legs_walked"],
            "findings": audit["findings"],
            "ok": audit["ok"]}


def smoke() -> bool:
    good = make_flow_receipt(
        "out", [{"source": "a", "gate": "g", "receipt": "r"}],
        computed_at_watermark="ledger@1")
    bad = make_flow_receipt("out", [{"source": "shadow"}])
    ok = good["ok"] and not bad["ok"] \
        and bad["computed_at_watermark"] is None
    print(f"[{'PASS' if ok else 'FAIL'}] hidden-flow audit smoke")
    return ok


if __name__ == "__main__":
    import sys
    sys.exit(0 if smoke() else 1)
