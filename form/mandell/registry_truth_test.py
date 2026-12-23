#!/usr/bin/env python3
"""Registry truth tranche (studio audit dept 5, REG-01/02/03/06).

Failing-first contract, written against main 53a5984 before the
repair. Three published-truth defects:

1. DEEP_NOTES published verbatim to docking guests
   (form/dock/manifest.py dell_row) describe repaired defects as
   live exhibits: 41 Sanitize IN echoes RAW (executor_leaf now
   sanitizes IN, DAF-02), 72 bare Limit defaults 8 (bare refuses
   limit_unspecified, DD-44; 'max' states 64), 76 Resolve label
   ignored (label resolves, Step 10 B11), 83 missing ungroup
   ok=True released=0 (refuses ungroup_missing, B12), 47 Embed
   unconditional refusal (succeeds when a binding is bound),
   64/65 loop bound default 8 (bound_unspecified refusal),
   99 failed define-run still stored + compose bound default 8
   (B18 non-publication; bound_unspecified).
2. The 11 GP-E07 bare MESSAGE_ONLY Dells (00,01,03,04,12,17,24,
   32,41,43,50) publish plain ACTIVE standing with no bare-effect
   dimension and no manifest known_limits. Repair: 04 refuses an
   unknown/bare transform honestly, 12 runs real checks and
   publishes a structured test_report; the remaining nine are
   reclassified MESSAGE_ONLY_BARE in execution_standing and the
   guest manifest (bare scope only; labeled forms may act).
3. Typed signatures 17/100. Repair adds 12 whole-label Core II
   signatures (59,71,72,73,76,77,80,82,83,89,91,92) whose single
   role lowers losslessly to the lab the handler already
   consumes, taking typed coverage to 29/100, and drops stale
   line-range citations from derived_from (REG-06).

Labels: seed execution PUBLIC_ENTRY_PATH (execute_seed on a real
Program, isolated owner, loud cleanup); manifest read is the
guest surface itself.
"""
from __future__ import annotations

import glob
import os
import shutil

RESULTS = []
STATE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                         "..", "state")
OWNER = "RegTruthT9"


def _rec(name, cond, detail=""):
    RESULTS.append((name, bool(cond), str(detail)))


def _cleanup(owner):
    for pat in (f"program_{owner}.json", f"nursery_{owner}.json",
                f"checkpoint_{owner}_*", f"confirm_{owner}.journal.json",
                f"checkpoint_{owner}.journal.json", f"gen_{owner}_*",
                f"current_{owner}.json"):
        for f in glob.glob(os.path.join(STATE_DIR, pat)):
            try:
                os.remove(f)
            except FileNotFoundError:
                pass
            except OSError as exc:
                raise RuntimeError(f"cleanup failed for {f}: {exc}")
    d = os.path.join(STATE_DIR, f"ideas_{owner}")
    if os.path.isdir(d):
        shutil.rmtree(d)


def _fresh():
    _cleanup(OWNER)
    from form.open import Program
    return Program(OWNER)


def _notes():
    from form.mandell.dell_cards import DEEP_NOTES
    stale = {
        41: "echoes the RAW",
        72: "bare (or 'max') is the",
        76: "label is ignored",
        83: "missing name is ok=True",
        47: "bare and labeled refuse identically",
        64: "(default 8)",
        99: "is still stored",
    }
    for n, frag in stale.items():
        _rec(f"deep_note_{n}_not_stale", frag not in DEEP_NOTES[n],
             DEEP_NOTES[n][:120])
    truth = {
        41: "sanitized",
        72: "limit_unspecified",
        76: "target_required",
        83: "ungroup_missing",
        47: "embed_binding",
        64: "bound_unspecified",
        65: "bound_unspecified",
        99: "not published",
    }
    for n, frag in truth.items():
        _rec(f"deep_note_{n}_states_current_contract",
             frag in DEEP_NOTES[n], DEEP_NOTES[n][:120])


def _standing_and_manifest():
    from form.dock.manifest import build_manifest, dell_row
    from form.mandell.registry import execution_standing
    message_only_bare = {0, 1, 3, 17, 24, 32, 41, 43, 50}
    for n in sorted(message_only_bare):
        st = execution_standing(n)
        _rec(f"standing_{n}_message_only_bare",
             st.get("bare_effect") == "MESSAGE_ONLY_BARE"
             and bool(st.get("bare_effect_evidence")),
             f"standing={st}")
        row = dell_row(n)
        _rec(f"manifest_{n}_discloses_bare_effect",
             row.get("bare_effect") == "MESSAGE_ONLY_BARE"
             and "MESSAGE_ONLY_BARE" in row.get("known_limits", ""),
             f"row bare_effect={row.get('bare_effect')} "
             f"limits={row.get('known_limits')!r}")
    for n in (4, 12):
        st = execution_standing(n)
        _rec(f"standing_{n}_no_longer_message_only",
             st.get("bare_effect") == "CONTRACT", f"standing={st}")
    man = build_manifest(OWNER)
    summary = man["registry_summary"]
    _rec("manifest_summary_counts_bare_effect",
         summary.get("bare_effect_counts", {}).get(
             "MESSAGE_ONLY_BARE") == len(message_only_bare),
         f"summary={summary}")
    _rec("manifest_typed_count_37",
         summary["typed_signatures"] == 37, f"summary={summary}")


def _transform_and_test():
    from form.mandell.executor import execute_seed
    p = _fresh()
    before = (len(p.cube.session.plane.units),
              p.avatar_status()["describe"])
    r = execute_seed(p, "04[Transform]")
    _rec("04_bare_transform_refuses_named",
         not r.get("ok") and r.get("error") == "transform_unknown",
         f"ok={r.get('ok')} err={r.get('error')}")
    r = execute_seed(p, "04[Transform] :: sideways")
    _rec("04_unknown_transform_refuses_named",
         not r.get("ok") and r.get("error") == "transform_unknown"
         and (len(p.cube.session.plane.units),
              p.avatar_status()["describe"]) == before,
         f"ok={r.get('ok')} err={r.get('error')}")
    r = execute_seed(p, "04[Transform] :: left")
    _rec("04_known_transform_still_executes", bool(r.get("ok")),
         f"ok={r.get('ok')} err={r.get('error')}")
    r = execute_seed(p, "12[Test]")
    report = r.get("test_report") or {}
    _rec("12_test_publishes_structured_report",
         bool(r.get("ok")) and report.get("passed") == 5
         and report.get("total") == 5
         and set(report.get("checks") or {}) == {
             "floor", "lattice", "growth", "nursery", "ideas"},
         f"ok={r.get('ok')} report={report}")
    # A broken organ must fail the atom, not print FAIL under ok.
    saved = p.lattice
    p.lattice = None
    try:
        r = execute_seed(p, "12[Test]")
    finally:
        p.lattice = saved
    _rec("12_test_failure_fails_atom",
         not r.get("ok")
         and (r.get("test_report") or {}).get("checks", {}).get(
             "lattice") is False,
         f"ok={r.get('ok')} report={r.get('test_report')}")
    _cleanup(OWNER)


# (dell, term, valid typed seed, state probe after valid seed)
TYPED_NEW = [
    (59, "Route", '59[Route](destination="north")',
     lambda st: st.route == "north"),
    (71, "Measure", '71[Measure](label="items:selected")',
     lambda st: st.last_result.get("measure_kind") == "selected"),
    (72, "Limit", '72[Limit](bound="5")',
     lambda st: st.limit == "5"),
    (73, "Threshold", '73[Threshold](expression="gte:count 0")',
     lambda st: st.last_result.get("matched") is True),
    (76, "Resolve", '76[Resolve](target="Select")',
     lambda st: st.last_result.get("value") == "Select"),
    (77, "Infer", '77[Infer](evidence="rain coming")',
     lambda st: st.last_result.get("projected") is True),
    (80, "Context", '80[Context](name="harbor")',
     lambda st: st.context == "harbor"),
    (82, "Group", '82[Group](name="greens")',
     lambda st: "greens" in st.groups),
    (83, "Ungroup", '83[Ungroup](name="greens")',
     lambda st: "greens" not in st.groups),
    (89, "Diff", '89[Diff](scope="store")',
     lambda st: (st.last_diff or {}).get("scope") == "store"),
    (91, "Assert", '91[Assert](condition="true")',
     lambda st: st.last_assert == "PASS"),
    (92, "Guard", '92[Guard](condition="true")',
     lambda st: st.last_guard == "ALLOW"),
]


def _typed():
    from form.mandell.core_ii_exec import attach
    from form.mandell.executor import execute_seed
    from form.mandell.signatures import get_signature
    p = _fresh()
    st = attach(p)
    execute_seed(p, "08[Create](name=\"garden gate\")")
    execute_seed(p, "51[Select]")
    for n, term, seed, probe in TYPED_NEW:
        sig = get_signature(n)
        _rec(f"{n}_signature_registered",
             sig is not None and sig.failures.strip() != "UNKNOWN"
             and sig.derived_from.endswith(f"(n=={n})"),
             f"sig={sig}")
        r = execute_seed(p, seed)
        _rec(f"{n}_{term}_typed_executes", bool(r.get("ok"))
             and probe(st),
             f"ok={r.get('ok')} err={r.get('error')}")
        bogus = seed[:-1] + ', bogus="1")'
        r = execute_seed(p, bogus)
        _rec(f"{n}_{term}_unknown_role_refuses",
             not r.get("ok")
             and "UNKNOWN_ROLE" in str(r.get("error", "")),
             f"ok={r.get('ok')} err={r.get('error')}")
    # Required-role refusals for the two required new roles.
    for seed in ('72[Limit](bogus="5")', '76[Resolve](bogus="x")'):
        r = execute_seed(p, seed)
        _rec(f"required_role_gate_{seed[:2]}",
             not r.get("ok")
             and ("UNKNOWN_ROLE" in str(r.get("error", ""))
                  or "MISSING_REQUIRED" in str(r.get("error", ""))),
             f"ok={r.get('ok')} err={r.get('error')}")
    # Typed/legacy conflict refuses (whole-label lowering).
    r = execute_seed(p, '80[Context](name="harbor") :: other')
    _rec("80_typed_legacy_conflict_refuses",
         not r.get("ok") and r.get("error") == "ARGUMENT_CONFLICT"
         and st.context == "harbor",
         f"ok={r.get('ok')} err={r.get('error')} ctx={st.context}")
    _cleanup(OWNER)


def main():
    _notes()
    _standing_and_manifest()
    _transform_and_test()
    _typed()
    passed = sum(1 for _, ok, _ in RESULTS if ok)
    for name, ok, detail in RESULTS:
        print(("PASS " if ok else "FAIL ") + name
              + ("" if ok else " :: " + detail[:200]))
    print(f"registry_truth_test: {passed}/{len(RESULTS)}")
    return 0 if passed == len(RESULTS) else 1


def smoke():
    return main() == 0


if __name__ == "__main__":
    raise SystemExit(main())
