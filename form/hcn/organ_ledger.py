"""HCN organ ledger emission — receipts from real events only.

Ace order 2026-12-20: ledger beautiful = efficient, organized,
productive; every organ needs NAME/JOB/HAND-OFF/HEALTH/LEDGER.

STOOD DOWN / test-only (Wave5, audit 06): this module has zero
production importers. It is NOT the audit organ's production
hand-off, whatever earlier text claimed. run_audit_receipt
executes incorporation_audit.run_audit and returns its result
as a normalized receipt row when a test (or a future wired
caller) invokes it.
emit_organ_receipts stamps caller-supplied real event records
(nursery grant/edit receipts, ringed suppression receipts, audit
receipts) with their organ and shapes them as unified-index
sources, naming organs without receipts instead of inventing
rows for them. Derived shaping only: source ledgers remain
authority, inputs never mutated, unknown/conflicting organ
refused whole."""
from __future__ import annotations
import contextlib, copy, io

class OrganLedgerError(ValueError):
    """Malformed organ event; emission refuses whole."""

def _organs():
    from form.dell_matrix.matrix_body import ORGANS
    return ORGANS

def run_audit_receipt(*, actor, time, receipt_id) -> dict:
    """Run the incorporation audit; receipt is the real result."""
    for name, value in (("actor", actor), ("time", time),
                        ("receipt_id", receipt_id)):
        if not isinstance(value, str) or not value:
            raise OrganLedgerError(f"audit_receipt_{name}_required")
    from form.dell_matrix.incorporation_audit import run_audit
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        ok = run_audit()
    lines = [ln.strip() for ln in buf.getvalue().splitlines() if ln.strip()]
    return {"id": receipt_id, "organ": "audit", "actor": actor,
            "kind": "incorporation_audit", "time": time,
            "ok": bool(ok),
            "detail": lines[-1] if lines else ""}

def emit_organ_receipts(events) -> dict:
    """events: {organ_name: [real event records]} -> index sources.

    Returns {organ: [records stamped organ=...], "__coverage__":
    {...}}. Coverage key is metadata for the caller; drop it
    before build_index (it is not a record list)."""
    if not isinstance(events, dict):
        raise OrganLedgerError("events_not_an_object")
    organs = _organs()
    sources, with_receipts = {}, []
    for organ in sorted(events):
        if organ not in organs:
            raise OrganLedgerError(f"unknown_organ:{organ}")
        records = events[organ]
        if not isinstance(records, list):
            raise OrganLedgerError(f"organ_records_not_a_list:{organ}")
        stamped = []
        for rec in records:
            if not isinstance(rec, dict):
                raise OrganLedgerError(f"organ_record_not_an_object:{organ}")
            claimed = rec.get("organ")
            if claimed is not None and claimed != organ:
                raise OrganLedgerError(
                    f"organ_conflict:{organ}!={claimed}")
            row = copy.deepcopy(rec)
            row["organ"] = organ
            stamped.append(row)
        if stamped:
            sources[organ] = stamped
            with_receipts.append(organ)
    sources["__coverage__"] = {
        "organs_with_receipts": with_receipts,
        "organs_without_receipts": sorted(
            set(organs) - set(with_receipts)),
        "label": "DERIVED", "holds_truth": False,
    }
    return sources

def index_sources(emitted) -> dict:
    """Strip coverage metadata; remainder feeds build_index."""
    if not isinstance(emitted, dict):
        raise OrganLedgerError("emitted_not_an_object")
    return {k: v for k, v in emitted.items() if k != "__coverage__"}
