"""HCN Anatomy Audit — R3 I-02 (owed; heartbeat took I-02 name).

Audits matrix_body.ORGANS (sole catalog authority; organ_atlas
stood down) against ORGAN = NAME x JOB x HAND-OFF x HEALTH TEST
x LEDGER. Zero factors named per organ, never averaged away.
R3 twelve organ names are UNKNOWN in current record, so
member-for-member vs twelve is UNKNOWN, not claimed.
Read-only: module presence via find_spec (no import execution),
no mutation, no second authority."""
from __future__ import annotations
import importlib.util

class AnatomyError(ValueError):
    """Malformed registry; audit refuses whole."""

def _present(dotted):
    try:
        return importlib.util.find_spec(dotted) is not None
    except (ImportError, ValueError, AttributeError):
        return False

def audit_organs(registry=None) -> dict:
    contracts = {}
    if registry is None:
        from form.dell_matrix.matrix_body import ORGANS
        from form.hcn.contracts import CONTRACTS
        registry, contracts = ORGANS, CONTRACTS
    if not isinstance(registry, dict) or not registry:
        raise AnatomyError("registry_not_nonempty_object")
    organs, self_ref = [], []
    for name in sorted(registry):
        meta = registry[name]
        if not isinstance(name, str) or not name or not isinstance(meta, dict):
            raise AnatomyError("organ_entry_malformed")
        module = meta.get("module")
        c = contracts.get(name, {})
        factors = {
            "name": bool(name),
            "job": bool(meta.get("role")),
            "handoff": bool(meta.get("handoff") or c.get("handoff")),
            "health_test": bool(meta.get("health_test") or c.get("health_test")),
            "ledger": bool(meta.get("ledger") or c.get("ledger")),
        }
        present = _present(module) if isinstance(module, str) and module else False
        if module == "form.dell_matrix.matrix_body":
            self_ref.append(name)
        organs.append({
            "name": name, "role": meta.get("role"), "module": module,
            "dell": meta.get("dell"), "vital": bool(meta.get("vital")),
            "hardware": meta.get("hardware"),
            "module_present": present, "factors": factors,
            "contract": c or None,
            "zero_factors": [k for k, v in factors.items() if not v],
        })
    return {
        "authority": "none_audit_only", "mutations": 0,
        "catalog_authority": "matrix_body.ORGANS",
        "organ_atlas_authority": False,
        "organ_count": len(organs), "organs": organs,
        "complete_organs": [o["name"] for o in organs if not o["zero_factors"]],
        "missing_modules": [o["name"] for o in organs if not o["module_present"]],
        "self_referential": sorted(self_ref),
        "r3_twelve_member_for_member": "UNKNOWN",
        "r3_note": "R3 twelve organ names/contracts UNKNOWN in record; "
                   "registry count is not the twelve, no mapping claimed",
        "label": "DERIVED",
    }
