#!/usr/bin/env python3
"""Registry typed-debt tranche 2 (studio audit REG-03 residual).

Failing-first contract, written against main 36a5211 before the
repair. Typed signatures stand at 29/100. Seven more Core II
Dells have real label-consuming handlers and can be typed
honestly without touching their handlers:

- 74 Weight, 78 Cause, 79 Depend, 97 Define, 98 Alias,
  99 Compose: two-role delimiter forms. The handlers partition
  the lab on the first delimiter and do not read roles, so a
  delimiter inside the FIRST role would silently retarget the
  operation on lowering. The signature must therefore refuse a
  delimiter-bearing first role in validate(), before mutation
  (INVALID_VALUE), never lower it.
- 81 Reference: whole-label target (52/53 precedent).

Typed coverage 29 -> 36 of 100. Zero-operand Dells (70, 75, 90,
93-96), control frames (60-66), and Core I (except 8) stay
honestly untyped: typed args refuse UNSUPPORTED_ARGS, never
dropped. Dell 50 stays untyped pending the Director/Ace
decision (bare form is MESSAGE_ONLY_BARE; labeled form mints).

Labels: seed execution PUBLIC_ENTRY_PATH (execute_seed on a real
Program, isolated owner, loud cleanup).
"""
from __future__ import annotations

import glob
import os
import shutil

RESULTS = []
STATE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                         "..", "state")
OWNER = "RegTyped2T15"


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


# (dell, term, valid typed seed, state probe)
TYPED_NEW = [
    (74, "Weight", '74[Weight](key="focus", value="2.5")',
     lambda st: st.weights.get("focus") == 2.5),
    (78, "Cause", '78[Cause](source="rain", target="growth")',
     lambda st: ("rain", "growth") in
     [(str(a), str(b)) for a, b in st.causes]),
    (79, "Depend", '79[Depend](source="roof", target="walls")',
     lambda st: ("roof", "walls") in
     [(str(a), str(b)) for a, b in st.deps]),
    (81, "Reference", '81[Reference](target="garden_gate")',
     lambda st: st.refs.get("garden_gate") == "garden_gate"),
    (97, "Define", '97[Define](name="harbor", meaning="safe water")',
     lambda st: st.defs.get("harbor") == "safe water"),
    (98, "Alias", '98[Alias](name="haven", target="harbor")',
     lambda st: st.aliases.get("haven") == "harbor"),
    (99, "Compose",
     '99[Compose](name="greet", body="80[Context] :: harbor")',
     lambda st: st.compositions.get("greet") ==
     "80[Context] :: harbor"),
]

# Delimiter in the first role must refuse before mutation.
DELIMITER_REFUSALS = [
    (74, '74[Weight](key="a=b", value="1")',
     lambda st: "a" not in st.weights),
    (78, '78[Cause](source="a>b", target="c")',
     lambda st: ("a", "b>c") not in
     [(str(a), str(b)) for a, b in st.causes]),
    (79, '79[Depend](source="a>b", target="c")',
     lambda st: ("a", "b>c") not in
     [(str(a), str(b)) for a, b in st.deps]),
    (97, '97[Define](name="a=b", meaning="x")',
     lambda st: "a" not in st.defs),
    (98, '98[Alias](name="a=b", target="harbor")',
     lambda st: "a" not in st.aliases),
    (99, '99[Compose](name="a=b", body="80[Context] :: harbor")',
     lambda st: "a" not in st.compositions),
]


def _typed():
    from form.mandell.core_ii_exec import attach
    from form.mandell.executor import execute_seed
    from form.mandell.signatures import get_signature
    p = _fresh()
    st = attach(p)
    execute_seed(p, '08[Create](name="garden gate")')
    execute_seed(p, "51[Select]")
    for n, term, seed, probe in TYPED_NEW:
        sig = get_signature(n)
        _rec(f"{n}_signature_registered",
             sig is not None and sig.failures.strip() != "UNKNOWN"
             and sig.derived_from.endswith(f"(n=={n})"),
             f"sig={sig}")
        r = execute_seed(p, seed)
        _rec(f"{n}_{term}_typed_executes",
             bool(r.get("ok")) and probe(st),
             f"ok={r.get('ok')} err={r.get('error')}")
        bogus = seed[:-1] + ', bogus="1")'
        r = execute_seed(p, bogus)
        _rec(f"{n}_{term}_unknown_role_refuses",
             not r.get("ok")
             and "UNKNOWN_ROLE" in str(r.get("error", "")),
             f"ok={r.get('ok')} err={r.get('error')}")
    for n, seed, probe in DELIMITER_REFUSALS:
        r = execute_seed(p, seed)
        _rec(f"{n}_delimiter_first_role_refuses",
             not r.get("ok")
             and "INVALID_VALUE" in str(r.get("error", ""))
             and probe(st),
             f"ok={r.get('ok')} err={r.get('error')}")
    # Empty/whitespace-only first role refuses (no silent
    # legacy coercion to 'target'/'def'/etc. on the typed path).
    for seed in ('74[Weight](key="  ", value="1")',
                 '97[Define](name="", meaning="x")'):
        r = execute_seed(p, seed)
        _rec(f"empty_first_role_refuses_{seed[:2]}",
             not r.get("ok")
             and "INVALID_VALUE" in str(r.get("error", "")),
             f"ok={r.get('ok')} err={r.get('error')}")
    # Required-role refusal: Cause without target.
    r = execute_seed(p, '78[Cause](source="rain")')
    _rec("78_missing_required_refuses",
         not r.get("ok")
         and "MISSING_REQUIRED" in str(r.get("error", "")),
         f"ok={r.get('ok')} err={r.get('error')}")
    # Typed/legacy conflict refuses (whole-label lowering).
    r = execute_seed(p, '81[Reference](target="garden_gate") :: other')
    _rec("81_typed_legacy_conflict_refuses",
         not r.get("ok") and r.get("error") == "ARGUMENT_CONFLICT",
         f"ok={r.get('ok')} err={r.get('error')}")
    # Honest residuals stay untyped and refuse typed args.
    for seed in ('70[Count](bogus="1")', '50[Manifest](name="x")',
                 '93[Try](bogus="1")'):
        r = execute_seed(p, seed)
        _rec(f"untyped_refuses_{seed[:2]}",
             not r.get("ok")
             and "UNSUPPORTED_ARGS" in str(r.get("error", "")),
             f"ok={r.get('ok')} err={r.get('error')}")
    # Resolved-args re-validation (former-repo PR 581 gate, tranche 22):
    # chain_exec validated atom_args BEFORE last_result/store:
    # resolution and lowered resolved_args unvalidated, so a
    # delimiter-bearing or whitespace-only resolved first role
    # silently retargeted Define/Cause or minted an empty Weight
    # key. Resolved values must face the same validate() contract
    # as literals: INVALID_VALUE refusal, zero mutation.
    import copy as _copy
    for dest, seed, leg in (
            ("a=b", '97[Define](name="last_result", meaning="x")',
             "resolved_eq_first_role_refuses"),
            ("a>b", '78[Cause](source="last_result", target="c")',
             "resolved_gt_first_role_refuses"),
            ("  ", '74[Weight](key="last_result", value="3")',
             "resolved_empty_first_role_refuses")):
        if dest.strip():
            execute_seed(p, f'59[Route](destination="{dest}")')
        else:
            # T30: a blank Route destination now refuses
            # operand_unspecified, so it can no longer seed
            # a whitespace last_result cell. Seed the same
            # whitespace value through Set+Get instead —
            # the resolved-role refusal under test is
            # unchanged.
            execute_seed(p, '55[Set](key="sp", value="  ")')
            execute_seed(p, "56[Get] :: sp")
        _before = (_copy.deepcopy(st.defs), _copy.deepcopy(st.causes),
                   _copy.deepcopy(st.weights))
        r = execute_seed(p, seed)
        _after = (st.defs, st.causes, st.weights)
        _rec(leg,
             not r.get("ok")
             and "INVALID_VALUE" in str(r.get("error", ""))
             and _before == _after,
             f"ok={r.get('ok')} err={r.get('error')} "
             f"defs={st.defs} causes={st.causes} weights={st.weights}")
    # A lawful resolved value still executes (no over-refusal).
    execute_seed(p, '59[Route](destination="lighthouse")')
    r = execute_seed(p, '97[Define](name="last_result", meaning="beacon")')
    _rec("resolved_valid_first_role_executes",
         bool(r.get("ok")) and st.defs.get("lighthouse") == "beacon",
         f"ok={r.get('ok')} err={r.get('error')} defs={st.defs}")
    # Count pin: 37 typed of 101 (Omega Dell 100).
    from form.mandell.signatures import has_signature
    typed = [n for n in range(101) if has_signature(n)]
    _rec("typed_count_37", len(typed) == 37, f"typed={typed}")
    _cleanup(OWNER)


def main():
    _typed()
    passed = sum(1 for _, ok, _ in RESULTS if ok)
    for name, ok, detail in RESULTS:
        print(("PASS " if ok else "FAIL ") + name
              + ("" if ok else " :: " + detail[:200]))
    print(f"registry_typed2_test: {passed}/{len(RESULTS)}")
    return 0 if passed == len(RESULTS) else 1


def smoke():
    return main() == 0


if __name__ == "__main__":
    raise SystemExit(main())
