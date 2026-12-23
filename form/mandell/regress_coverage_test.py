#!/usr/bin/env python3
"""Regress coverage meta-suite (Ten-Phase P2, evidence integrity).

The regress is Mandellamatrix's evidence base. Before P2 it had a silent
hole: discovery matched only ``*_test.py``, so plural ``*_tests.py``
suites ran only via LIST, and twelve GDP-001 proof harnesses plus the
hard invariants ran nowhere at all — a contract could regress with
every suite green.

This suite makes coverage itself a checked contract:

1. Every test-like file on disk (``*_test.py``, ``*_tests.py``,
   ``*_proof.py``, ``*_circuit.py``, ``*_probe.py``, ``*_child.py``,
   plus three named harnesses whose names match no pattern) is either
   an intended regress entry (LIST ∪ discovery) or listed in
   ALLOWLIST below with a recorded reason.
2. Discovery covers the plural ``*_tests.py`` suffix directly.
3. ``form.invariants`` is registered (a production module whose
   smoke() is evidence; only LIST can carry it).
4. Every intended entry names a module file that exists on disk
   (no phantom registrations).
5. ALLOWLIST hygiene: an allowlisted module must exist and must NOT
   be registered — a stale entry fails, so the allowlist cannot
   become a place to hide a suite from the regress.
6. No vacuous literal checks (Q10-01, extended after the former-repo PR 576
   external HOLD; blind spots closed tranche 13): AST scan of every
   *_test / *_tests / *_test_spec / *_proof / *_probe / *_circuit /
   *_child file for ``... or True``, ``... or 1``, ``assert True``
   and recorder calls with a literal True verdict — positional or
   keyword (check(name, ok=True)) — where recorder names are the
   check/rec/_rec/chk whitelist UNION any locally defined PASS/FAIL
   recorder under any name. Production files are scanned too for
   ``or True`` / ``assert True`` with zero exemptions (production
   ``x or 1`` defaulting is legit and not flagged). A literal verdict
   cannot fail, so each surviving site needs an explicit exemption
   receipt below (file:line + reason: except-branch records, guard /
   loop-else / refusal-safe branches, cross-reference and observation
   receipts). An unexempted site fails; a stale exemption (site fixed
   or moved) also fails, so the list cannot silently rot.
"""

from __future__ import annotations

import os
import sys

_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from form import regress  # noqa: E402

# Deliberately unregistered, with reasons. Child/probe support files
# are executed by their registered parent suites (by import or by
# file path); registering them as standalone suites would run them
# outside the parent context that gives their checks meaning.
ALLOWLIST = {
    "form.track_d_td1_r2_child": "child process support for the registered track_d_td1_r2 suite",
    "form.mandell.r61_child": "child process support for the registered r61 suite",
    "form.mandell.r62_child": "child process support spawned by path from r62_docking_test",
    "form.mandell.r64_child": "child process support for the registered r64 suites",
    "form.mandell.r65_fresh_probe": "fresh-process probe spawned by the registered r65 suite",
    "form.mandell.r65_verify_probe": "verify probe spawned by the registered r65 suite",
}

# Harnesses whose names match no test-like suffix pattern.
NAMED_HARNESSES = {
    "form.mandell.confirm_crash_matrix",
    "form.mandell.p2_susx100",
    "form.mandell.english_brain_150_loop",
}

_SUFFIXES = ("_test", "_tests", "_proof", "_circuit", "_probe", "_child",
             "_test_spec")

# Explicit exclusion receipts for fail-first plan-stage specs (Q10-03).
# These are NOT passes and must never be counted as such: each spec
# documents behavior not yet built, so registering it would RED the
# regress until its code stage lands and renames it *_test.py (the
# journey_* precedent in regress.LIST). Listing them here makes the
# exclusion a checked receipt: a NEW *_test_spec.py without an entry
# fails every_test_like_file_registered_or_allowlisted, and a spec
# that gets registered makes its receipt stale (allowlist_exact).
SPEC_EXCLUSIONS = {
    "form.c4_zipper_inject_distill_test_spec": "fail-first plan-stage spec; excluded until code stage renames to *_test.py",
    "form.c7_measure_family_test_spec": "fail-first plan-stage spec; excluded until code stage renames to *_test.py",
    "form.c9_translate_honesty_test_spec": "fail-first plan-stage spec; excluded until code stage renames to *_test.py",
    "form.c10_harmonic_stamps_test_spec": "fail-first plan-stage spec (stamp attachment unbuilt); excluded until code stage renames to *_test.py. Q10-04: hcn/contracts.py nursery health_test pointer repaired to the registered form.nursery_c5r1_holding_test; i04 gate forbids spec/unregistered health pointers",
    "form.c11_shelf_manifest_move_test_spec": "fail-first plan-stage spec; excluded until code stage renames to *_test.py",
    "form.fi011_w4_adversarial_probe_test_spec": "fail-first plan-stage spec; excluded until code stage renames to *_test.py",
    "form.fi012_adversarial_matrix_probe_test_spec": "fail-first plan-stage spec; excluded until code stage renames to *_test.py",
}
ALLOWLIST.update(SPEC_EXCLUSIONS)


# Q10-01 vacuous-literal exemption receipts. Key: (repo-relative
# file, line, pattern). Every entry was audited site by site
# (former-repo PR 576 HOLD repair): the verdict is literal because reaching the
# line is itself the evidence (expected exception fired, guard did
# not trip, loop completed) or because the line is an honest
# cross-reference / observation receipt rather than evidence.
# Sites that could carry a real condition were fixed instead.
VACUOUS_EXEMPTIONS = {
    ("form/census_standdown_test.py", 72, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/census_standdown_test.py", 105, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/checkpoint_generation_stress_test.py", 183, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/critic_checkpoint_seal_fixture_test.py", 214, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/critic_checkpoint_seal_fixture_test.py", 226, "recorder_true"): 'conditional-branch record: typed-refusal branch satisfies (a); the else branch runs the real accounted-set check',
    ("form/critic_checkpoint_seal_fixture_test.py", 261, "recorder_true"): 'conditional-absence record: no incomplete snapshot exists to restore; the else branch runs the real byte-preservation check',
    ("form/daf09_timeout_tree_test.py", 390, "recorder_true"): 'try-body no-crash record: the except branch records FAIL for the same check',
    ("form/dag_edge_ledger_test.py", 118, "recorder_true"): 'guard-else record: missing ledger records FAIL and returns above; reaching here proves the file loaded',
    ("form/dock/u3a_grant_store_test.py", 224, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/fi012_row9_label_test.py", 89, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/fi012_row9_label_test.py", 104, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/fi012_row9_label_test.py", 120, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/gate_reconciliation_test.py", 162, "recorder_true"): 'branch record: the opposite branch records FAIL for the same check',
    ("form/hcn/i01_census_test.py", 80, "recorder_true"): 'except-branch record: reaching it proves the expected CensusError fired; the no-raise and wrong-exception paths record FAIL',
    ("form/hcn/compositional_ledger_test.py", 44, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/hcn/compositional_ledger_test.py", 48, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/hcn/i02_heartbeat_test.py", 40, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/hcn/i03_anatomy_ledger_test.py", 41, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/hcn/i03_anatomy_ledger_test.py", 77, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/hcn/ledger_index_test.py", 68, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/hcn/ledger_index_test.py", 73, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/hcn/ledger_query_test.py", 45, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/hcn/ledger_query_test.py", 50, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/hcn/ledger_query_test.py", 55, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/hcn/organ_health_test.py", 112, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/hcn/organ_health_test.py", 117, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/journey_views_test.py", 659, "recorder_true"): 'conditional-absence receipt: Muse Space absent at this head; the present branch runs the real provenance contract',
    ("form/lattice_modules_restore_test.py", 417, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/lattice_modules_restore_test.py", 437, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/lattice_modules_restore_test.py", 496, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/lattice_modules_restore_test.py", 514, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/lattice_modules_restore_test.py", 530, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/lattice_modules_restore_test.py", 538, "recorder_true"): 'try-body no-crash record: the except branch records FAIL for the same check',
    ("form/lineage_authority_test.py", 96, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/core_ii_persist_test.py", 99, "recorder_true"): 'try-body no-crash record: the except branch records FAIL for the same check',
    ("form/mandell/d20_reference_test.py", 107, "recorder_true"): 'try/except-return record: a raised reference sequence records FAIL and returns above',
    ("form/mandell/dcc_xix_test.py", 1095, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/dcc_xviii_test.py", 175, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/dcc_xviii_test.py", 205, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/dcc_xviii_test.py", 263, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/dcc_xviii_test.py", 270, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/dcc_xviii_test.py", 316, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/dcc_xviii_test.py", 512, "recorder_true"): 'loop-guard record: a generation mismatch inside the loop records FAIL and returns',
    ("form/mandell/dcc_xviii_test.py", 579, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/dcc_xviii_test.py", 784, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/dcc_xx_test.py", 466, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/english_composer_test.py", 170, "recorder_true"): 'refusal-safe branch record: composed branch runs the real no-split check; refusal is the safe outcome',
    ("form/mandell/english_composer_test.py", 185, "recorder_true"): 'refusal-safe branch record: composed branch runs the real injection-visible check; refusal is the safe outcome',
    ("form/mandell/fcnd_i_test.py", 30, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/flow_executor_test.py", 123, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/graph_idea_save_guard_test.py", 126, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/graph_idea_save_guard_test.py", 134, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/graph_idea_save_guard_test.py", 150, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/p0r1_persist_test.py", 786, "recorder_true"): 'observation record: perf baseline timings printed above; measurement, not a contract',
    ("form/mandell/p1_idea_test.py", 190, "recorder_true"): 'assert-loop summary record: the per-source asserts in the loop above are the check',
    ("form/mandell/p2_graph_test.py", 120, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/p2_graph_test.py", 151, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/p3_r35_integration_proof.py", 428, "recorder_true"): 'observation record: documented Outcome limitation printed above; measurement, not a contract',
    ("form/mandell/p5_sd2_test.py", 247, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/pac_i_test.py", 215, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/pac_i_test.py", 235, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/pac_i_test.py", 259, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/pac_i_test.py", 350, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/r61_authority_test.py", 326, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/r61_authority_test.py", 923, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/r61_authority_test.py", 969, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/r62_docking_test.py", 281, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/r62_docking_test.py", 305, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/r62_docking_test.py", 349, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/r62_docking_test.py", 591, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/r64_multi_intelligence_test.py", 119, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/r64_multi_intelligence_test.py", 128, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/r64_multi_intelligence_test.py", 264, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/r64_multi_intelligence_test.py", 406, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/r64_multi_intelligence_test.py", 860, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/r64_multi_intelligence_test.py", 1122, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/r64_multi_intelligence_test.py", 1151, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/r64_multi_intelligence_test.py", 1290, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/r64_multi_intelligence_test.py", 1308, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/r64_multi_intelligence_test.py", 1320, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/r64_multi_intelligence_test.py", 1336, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/r64_multi_intelligence_test.py", 1352, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/r64_multi_intelligence_test.py", 1562, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/repair_r2_test.py", 118, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/ssi_i_test.py", 99, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/ssi_i_test.py", 138, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/supersession_failure_test.py", 178, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/wo51_adversarial_test.py", 199, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/wo51_adversarial_test.py", 222, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/wo51_adversarial_test.py", 250, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/mandell/wo51_adversarial_test.py", 288, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/muse_space_test.py", 164, "recorder_true"): 'import-guard record: import failure records FAIL and returns above',
    ("form/muse_space_test.py", 271, "recorder_true"): 'import-guard record: import failure records FAIL and returns above',
    ("form/muse_space_views_pin_test.py", 151, "recorder_true"): 'import-guard record: import failure records FAIL and returns above',
    ("form/p0s_restore_refusal_test.py", 251, "recorder_true"): 'conditional-branch record: refused load has nothing to resave; the else branch runs the real resave check',
    ("form/part6_unknowns_probe_test.py", 141, "recorder_true"): 'observation record: measured hardened entry-point set printed above; measurement, not a contract',
    ("form/r19sib_count_door_test.py", 130, "recorder_true"): 'try-body no-crash record: the except branch records FAIL for the same check',
    ("form/r19sib_count_door_test.py", 151, "recorder_true"): 'try-body no-crash record: the except branch records FAIL for the same check',
    ("form/snapshot_revalidation_test.py", 218, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/snapshot_revalidation_test.py", 223, "recorder_true"): 'except-branch record: reaching it proves the expected refusal/exception fired; the no-raise path records FAIL',
    ("form/sonification_test.py", 103, "recorder_true"): 'import-guard record: import failure records FAIL and returns above',
    ("form/sonification_test.py", 123, "recorder_true"): 'loop-else record: the loop body records FAIL and breaks on the first violation',
    ("form/sonification_test.py", 442, "recorder_true"): 'loop-else record: the loop body records FAIL and breaks on the first violation',
    ("form/track_d_td1_r2_test.py", 210, "recorder_true"): 'no-crash record: json.loads of the repaired bytes above raises if the save did not repair them',
}


def _disk_modules() -> set:
    out = set()
    for top in ("form", "ops"):
        base = os.path.join(_ROOT, top)
        for d, dirs, files in os.walk(base):
            dirs[:] = sorted(
                x for x in dirs
                if x not in regress._SKIP_DIRS and not (d == base and x == "state")
            )
            for f in sorted(files):
                if f.endswith(".py"):
                    rel = os.path.relpath(os.path.join(d, f[:-3]), _ROOT)
                    out.add(rel.replace(os.sep, "."))
    return out


def _test_like(mod: str) -> bool:
    name = mod.rsplit(".", 1)[-1]
    # Q10-08: ops/ suites use the pytest-style test_*.py prefix and
    # live outside form/; they are test-like too and must be
    # registered or allowlisted, never silently unrun.
    return (any(name.endswith(s) for s in _SUFFIXES)
            or mod in NAMED_HARNESSES
            or (mod.startswith("ops.") and name.startswith("test_")))


def smoke() -> bool:
    checks = []

    def rec(name, ok, detail=""):
        checks.append((name, bool(ok)))
        print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" | {detail}" if detail and not ok else ""))

    intended = {e.split(":")[0] for e in regress.intended_entries(_ROOT)}
    discovered = {e.split(":")[0] for e in regress.discovered_suites(_ROOT)}
    disk = _disk_modules()

    unaccounted = sorted(
        m for m in disk
        if _test_like(m) and m not in intended and m not in ALLOWLIST
    )
    rec("every_test_like_file_registered_or_allowlisted", not unaccounted,
        f"unaccounted={unaccounted}")

    plural = {"form.mandell.phrase_tests", "form.mandell.polyglot_tests"}
    rec("discovery_covers_plural_tests_suffix", plural <= discovered,
        f"missing={sorted(plural - discovered)}")

    rec("invariants_registered", "form.invariants" in intended)

    phantom = sorted(m for m in intended if m not in disk)
    rec("no_phantom_registrations", not phantom, f"phantom={phantom}")

    stale = sorted(
        m for m in ALLOWLIST if m not in disk or m in intended
    )
    rec("allowlist_exact", not stale, f"stale={stale}")

    # Q10-01 anti-regression gate (extended, former-repo PR 576 HOLD): no
    # vacuous literal check in any test-like file. AST scan (not
    # text) so docstrings/comments/probe strings mentioning the
    # patterns do not false-positive. Patterns: or_true, or_one,
    # assert_true, recorder_true (check/rec/_rec/chk with a literal
    # True verdict). Every hit must carry an exemption receipt in
    # VACUOUS_EXEMPTIONS; every receipt must still match a hit.
    import ast
    _scan_suffixes = ("_test", "_tests", "_test_spec", "_proof",
                      "_probe", "_circuit", "_child")
    _recorders = {"check", "rec", "_rec", "chk"}
    _verdict_kwargs = {"ok", "cond", "condition", "passed", "verdict",
                       "result"}

    def _derived_recorders(tree):
        # A locally defined recorder under ANY name (ck, record_true,
        # ...): >=2 params, second param used in a body that prints
        # PASS/FAIL. Union with the whitelist above — the whitelist
        # alone was a blind spot (live ck(name, True) site, Q10
        # residual tranche 13).
        out = set()
        for fn in ast.walk(tree):
            if not isinstance(fn, ast.FunctionDef) \
                    or len(fn.args.args) < 2:
                continue
            p2 = fn.args.args[1].arg
            body = list(ast.walk(fn))
            if any(isinstance(n, ast.Constant)
                   and isinstance(n.value, str)
                   and ("PASS" in n.value or "FAIL" in n.value)
                   for n in body) and any(
                    isinstance(n, ast.Name) and n.id == p2 for n in body):
                out.add(fn.name)
        return out

    hits = set()
    unparseable = []
    for mod in sorted(disk):
        name_tail = mod.rsplit(".", 1)[-1]
        is_test_like = name_tail.endswith(_scan_suffixes)
        path = os.path.join(_ROOT, *mod.split(".")) + ".py"
        rel = os.path.relpath(path, _ROOT).replace(os.sep, "/")
        try:
            tree = ast.parse(open(path, encoding="utf-8").read())
        except (OSError, SyntaxError) as e:
            unparseable.append(f"{rel}: unparseable {e}")
            continue
        recorders = _recorders | _derived_recorders(tree)
        for node in ast.walk(tree):
            pattern = None
            if isinstance(node, ast.BoolOp) and isinstance(node.op, ast.Or):
                if any(isinstance(v, ast.Constant) and v.value is True
                       for v in node.values):
                    pattern = "or_true"
                elif is_test_like and any(
                        isinstance(v, ast.Constant)
                        and type(v.value) is int and v.value == 1
                        for v in node.values):
                    # Production `x or 1` is a legit defaulting idiom
                    # (denominators, lineage_version); only test files
                    # treat or_one as vacuous. Production or_true /
                    # assert_true are vacuous everywhere and scanned
                    # with zero exemptions.
                    pattern = "or_one"
            elif isinstance(node, ast.Assert) and isinstance(
                    node.test, ast.Constant) and node.test.value is True:
                pattern = "assert_true"
            elif is_test_like and isinstance(node, ast.Call):
                fn = node.func
                name = fn.id if isinstance(fn, ast.Name) else (
                    fn.attr if isinstance(fn, ast.Attribute) else None)
                if name in recorders and (
                        (len(node.args) >= 2
                         and isinstance(node.args[1], ast.Constant)
                         and node.args[1].value is True)
                        or any(k.arg in _verdict_kwargs
                               and isinstance(k.value, ast.Constant)
                               and k.value.value is True
                               for k in node.keywords)):
                    pattern = "recorder_true"
            if pattern:
                hits.add((rel, node.lineno, pattern))
    unexempted = sorted(hits - set(VACUOUS_EXEMPTIONS))
    rec("no_unexempted_vacuous_literals",
        not unexempted and not unparseable,
        f"unexempted={unexempted} unparseable={unparseable}")
    stale_exemptions = sorted(set(VACUOUS_EXEMPTIONS) - hits)
    rec("vacuous_exemptions_exact", not stale_exemptions,
        f"stale={stale_exemptions}")

    npass = sum(1 for _, ok in checks if ok)
    print(f"regress_coverage_test: {npass}/{len(checks)}")
    return npass == len(checks)


if __name__ == "__main__":
    sys.exit(0 if smoke() else 1)
