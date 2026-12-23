"""HCN organ contracts — traced from real code 2026-12-20.

JOB = matrix_body.ORGANS role (sole catalog). HAND-OFF = production
callers found by import trace (representative, not exhaustive).
HEALTH = test module importing the organ module. LEDGER = durable
receipt/trace mechanism in the organ's own code. None = UNKNOWN:
no caller/test/ledger found — named, never invented. Sensory organs
are stubs in matrix_body; internal gate_turn hand-off only.

Catalog scope (CENSUS-01, honest subset): the compositional
catalog built from this data is 101 Dells + 23 organs + 6
families = 130 catalogued parts, NOT every production module
under form/ (~266). Uncatalogued modules are not claimed
present or absent here; module-level standing lives in
form.census_standdown receipts. parts_total counts catalogued
parts only."""
from form.census_standdown import STANDDOWN_RECEIPTS
from form.dell_matrix.matrix_body import ORGANS

def _stood_down_handoff(module):
    """Handoff label derived from the canonical stand-down
    registry (form.census_standdown), never hand-written here:
    one standing, one receipt home (CENSUS-06). Absent receipt
    = UNKNOWN (None), named, never invented."""
    r = STANDDOWN_RECEIPTS.get(module)
    if r and r.get("status") == "stood-down":
        return f"stood-down receipt ({r['ruling']})"
    return None

# name: (handoff, health_test, ledger, evidence)
_TRACED = {
 "audit": (None,
   "form.hcn.organ_health_test",
   None,
   "no production hand-off/ledger: form.hcn.organ_ledger."
   "run_audit_receipt exists but has zero production importers "
   "(test-only, stood-down half — Wave5 audit 06); earlier "
   "'wired 2026-12-20' claim corrected, not restated"),
 "content": ("gate_discipline.gate_turn (internal stub)", "form.mandell.p11_satellites_test", None,
   "SenseIntake.ingest_content; no external prod caller, no ledger"),
 "ear": ("gate_discipline.gate_turn via ingest_content (stub)", "form.mandell.p11_satellites_test", None,
   "listen_stub hardware-gated; no ledger"),
 "eigen": ("form.dell_matrix.incorporation_audit", "form.hcn.organ_health_test", None,
   "sole prod importer incorporation_audit; trace word is matrix trace"),
 "english_brain": ("form.repl, form.mandell.translate", "form.mandell.d1_recon5_argument_loss_test", None,
   "prod importers repl/translate/live_visual; ledger word is preference-ledger phrase"),
 "eye_cam": ("gate_discipline.gate_turn via ingest_content (stub)", "form.mandell.p11_satellites_test", None,
   "see_stub hardware-gated; no ledger"),
 "floor": ("form.open, form.persist, form.invariants", "form.mandell.mandell_activation_test", None,
   "14-line constants module; no ledger of its own"),
 "forces": ("form.open, form.persist_rest", "form.forcefield_gravity_evolution_test", None,
   "prod importers open/persist_rest; no receipt mechanism found"),
 "fourier": ("form.dell_matrix.incorporation_audit", "form.hcn.organ_health_test", None,
   "sole prod importer incorporation_audit"),
 "gate": ("form.dell_matrix.matrix_body", "form.hcn.organ_health_test", None,
   "sole prod importer matrix_body (gate_turn intake)"),
 "lattice": ("form.open, form.persist, form.dell_matrix.sonification", "form.lattice_modules_restore_test", None,
   "prod importers open/persist/sonification; no ledger"),
 "linear_algebra": ("form.dell_matrix.eigen_stability, incorporation_audit", "form.hcn.organ_health_test", None,
   "trace word is matrix trace, not a ledger"),
 "live_visual": ("form.open, form.dell_matrix.live_host", "form.persona_purity_test", None,
   "receipt word is commentary; no durable ledger in module"),
 "logistic": ("form.dell_matrix.eigen_stability, incorporation_audit", "form.hcn.organ_health_test", None,
   "pure map; no test importer, no ledger"),
 "nature": ("form.dell_matrix.live_visual, neuroevo, linear_algebra", "form.hcn.organ_health_test", None,
   "prod importers found; no test importer, no ledger"),
 "neuroevo": (_stood_down_handoff("form.dell_matrix.neuroevo"),
   "form.hcn.organ_health_test", None,
   "no prod caller; neuroevo_run mutates live program forces, "
   "autonomous wiring refused; revisit only by fresh Ace/"
   "Director disposition naming a proposal-only surface"),
 "nursery": ("form.open, form.repl, form.dell_matrix.dock_session", "form.nursery_c5r1_holding_test",
   "nursery durable grant-use receipts + organization_edit_receipts",
   "append-only receipt records in nursery.py"),
 "perception": ("form.open, form.persist, harmonic_lattice", "form.hcn.organ_health_test", None,
   "prod importers found; no test importer, no ledger"),
 "personas": ("form.open, form.repl, form.dell_matrix.inference_dock", "form.personamatrix_test", None,
   "ledger word is persona flavor text, not a mechanism"),
 "plane": ("form.open, form.repl, form.accept", "form.confirm_placement_test", None,
   "prod importers open/repl/accept/persist; no ledger of its own"),
 "ringed_growth": ("form.open, form.repl, form.dell_matrix.plane", "form.equation_ledger_invariants_test",
   "ringed_growth receipted exclusion/cycle marks",
   "receipt marks persisted per cycle in ringed_growth.py"),
 "screen": ("gate_discipline.gate_turn via ingest_content (stub)", "form.mandell.p11_satellites_test", None,
   "screen_stub hardware-gated; no ledger"),
 "vision": ("form.open, form.dell_matrix.live_visual, perspective_views", "form.hcn.organ_health_test", None,
   "prod importers found; no test importer, no ledger"),
}

CONTRACTS = {
    name: {"name": name, "job": ORGANS[name]["role"],
           "handoff": _TRACED[name][0], "health_test": _TRACED[name][1],
           "ledger": _TRACED[name][2], "evidence": _TRACED[name][3],
           "unknown_factors": [k for k, v in
               zip(("handoff", "health_test", "ledger"), _TRACED[name][:3]) if not v]}
    for name in ORGANS
}

def contract_for(name):
    return CONTRACTS.get(name)

# Whole-Mandellamatrix component families (Ace 2026-12-20: parts make
# the whole). module = presence probe; absent module = orphan named
# in the whole receipt, never dropped. None factor = UNKNOWN.
COMPONENT_FAMILIES = {
 "dock": {"module": "form.dock.mcp_server",
   "job": "guest dock: manifest/read/propose/execute under grant",
   "handoff": "form.dock.session -> nursery proposals",
   "health_test": "form.dock.u2_propose_mcp_test",
   "ledger": "dock session receipts + nursery proposal records"},
 "nursery": {"module": "form.dell_matrix.nursery",
   "job": "authority door: proposals PENDING until confirm",
   "handoff": "form.open Program.confirm_proposal",
   "health_test": "form.nursery_c5r1_holding_test",
   "ledger": "nursery durable grant-use + organization receipts"},
 "executor": {"module": "form.mandell.executor",
   "job": "execute Mandell chains through Dell registry",
   "handoff": "form.open Program -> execute_seed",
   "health_test": "form.mandell.flow_executor_test",
   "ledger": "Trace ledger records per execution"},
 "adapter": {"module": "form.dock.adapters",
   "job": "thin adapters to external capability under fence",
   "handoff": "form.dock AdapterRegistry -> dock execute",
   "health_test": "form.dock.u4_adapter_registry_test",
   # CENSUS-12: ledger existed (owner-scoped receipt log, every
   # call receipted in adapters.py); None was stale UNKNOWN.
   "ledger": "owner-scoped adapter receipt log "
             "(adapter_receipts_<owner>.jsonl), every call receipted"},
 # CENSUS-02: psalm code landed as form.dock.psalm_roster /
 # psalm_latitude (former-repo PR 566); probing nonexistent form.psalm made
 # the catalog call a landed family absent. Present + tested,
 # handoff/ledger stay UNKNOWN: zero production callers,
 # landed-unwired until roster/latitude wire to a named surface.
 "psalm": {"module": "form.dock.psalm_roster",
   "job": "docked-AI residents with latitude envelope "
          "(landed-unwired: roster+latitude, zero production callers)",
   "handoff": None, "health_test": "form.dock.psalm_roster_test",
   "ledger": None,
   # Standing is explicit so present/orphan (module-presence
   # semantics in compositional_ledger) is never read as wired:
   # present=True + orphan=False means landed and tested only.
   "standing": "landed-unwired"},
 # CENSUS-03: genuinely absent; orphan named, never counted
 # present, until the windowed-workspace step lands it.
 "workspace": {"module": "form.workspace",
   "job": "windowed workspace / tree projection "
          "(absent: orphan named, not present)",
   "handoff": None, "health_test": None, "ledger": None,
   "standing": "absent-orphan"},
}

# Dell health_test: real regress suites. Registry-pass clusters are
# deep per-Dell contracts through public seed path (leaf 00-07,
# leaf2 09-20, leaf3 21-36, leaf4 38-50, coreii_a 52/55/59-66,
# coreii_b 70-83, spectrum 89-99); Dell-specific suites override.
def _dell_health():
    m = {}
    for lo, hi, suite in (
            (0, 7, "form.mandell.d1_registry_leaf_test"),
            (9, 20, "form.mandell.d1_registry_leaf2_test"),
            (21, 36, "form.mandell.d1_registry_leaf3_test"),
            (38, 50, "form.mandell.d1_registry_leaf4_test"),
            (70, 83, "form.mandell.d1_registry_coreii_b_test"),
            (89, 99, "form.mandell.d1_registry_spectrum_test")):
        for n in range(lo, hi + 1):
            m[n] = suite
    for n in (52, 55, *range(59, 67)):
        m[n] = "form.mandell.d1_registry_coreii_a_test"
    m[53] = "form.mandell.control_runtime_test"
    for n, suite in {
            8: "form.mandell.d1_dell8_create_test",
            37: "form.mandell.dell37_nurture_test",
            51: "form.mandell.d1_dell51_select_test",
            54: "form.mandell.d1_dell54_query_test",
            56: "form.mandell.d1_dell56_get_test",
            57: "form.mandell.d1_dell57_compare_test",
            58: "form.mandell.d1_dell58_match_test",
            67: "form.mandell.d1_dell67_any_test",
            68: "form.mandell.d1_dell68_all_test",
            69: "form.mandell.d1_dell69_none_test",
            84: "form.mandell.d1_dell84_copy_test",
            85: "form.mandell.d1_dell85_move_test",
            86: "form.mandell.d1_dell86_delete_test",
            87: "form.mandell.d1_dell87_replace_test",
            88: "form.mandell.d1_dell88_patch_test"}.items():
        m[n] = suite
    # Omega = Dell 100 (Ace ruling 2026-12-21, former-repo PR 605): the
    # hand-maintained ranges above silently dropped it from the
    # health map; its real suite is named here (census unify).
    m[100] = "form.mandell.omega_dell100_test"
    return m

DELL_HEALTH_TESTS = _dell_health()
