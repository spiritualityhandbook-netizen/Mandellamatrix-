#!/usr/bin/env python3
"""Registry REG-05/07/08 + REG-03 partial (studio audit dept 5).

REG-05: 21 Dells were reported publishing no last_result cell, so a
later atom reading last_result consumed a STALE previous cell.
First-hand probe at main ab305bb2 (sentinel cell, then execute):
22 Core II Dells left the sentinel untouched on the probed paths
(53, 60-66, 80, 81, 82, 83-refusal, 89, 91, 92, 93, 94, 95, 96, 97,
98, 99) and Dell 55 Set success publishes none either. Repair is
central in core_ii_exec: a handler that publishes no cell gets an
honest outcome-only cell (matched=False, cell_kind="outcome_only",
outcome_ok=<atom ok>) — the stale cell never survives, and no
query-hit is fabricated. Handlers that publish a real cell keep it.

REG-07/08: operand-thin/echo Dells named in former-repo PR 575 (Link/Bind/Map;
Route/Context/Infer/Measure) get a guest-visible operand_effect
dimension in registry standing + manifest known_limits, mirroring
REG-02's bare_effect. Unnamed Dells are NOT_FLAGGED, which is not a
proof of operand depth.

REG-03 partial: typed count stays 37/101 (signatures.py is owned by
open former-repo PR 618 this run; no fake signatures). Every untyped Dell gets
a machine-readable typed_debt_reason: Dell 50 director_decision
(owed, not invented here), 60-66 control_frame, 70/75/90/93-96
zero_operand, remaining Core I core_i_leaf_unwired.

Labels: Core II execution via execute_core_ii on an isolated state
(direct executor path); manifest read is the guest surface itself.
"""
from __future__ import annotations

RESULTS = []


def _rec(name, cond, detail=""):
    RESULTS.append((name, bool(cond), str(detail)))


# (dell, label) paths that published no cell at base ab305bb2.
NO_CELL = [
    (53, "plane"), (55, "k=v"), (60, "true"), (61, "all"),
    (62, "a,b"), (63, "ordered"), (64, ""), (65, "true"),
    (66, "identity"), (80, "alpha"), (81, "alpha"), (82, "alpha"),
    (83, "alpha"), (89, "alpha"), (91, "alpha"), (92, "alpha"),
    (93, "alpha"), (94, "alpha"), (95, "alpha"), (96, "alpha"),
    (97, "alpha"), (98, "alpha"), (99, "alpha"),
]


def _run(n, label):
    from form.mandell.core_ii_exec import attach, execute_core_ii
    from form.mandell.registry import DELLS

    class _P:
        pass

    p = _P()
    st = attach(p)
    st.last_result = {"value": "SENTINEL", "matched": True,
                      "source": "sentinel", "trace": "00"}
    st.selected = ["alpha"]
    st.store = {"k": "v"}
    msgs = []
    out = execute_core_ii(p, n, DELLS[n]["name"], label, msgs)
    return st, out


def _cells():
    for n, label in NO_CELL:
        st, out = _run(n, label)
        cell = st.last_result or {}
        _rec(f"reg05_{n}_no_stale_cell",
             cell.get("source") != "sentinel"
             and cell.get("trace") == str(n)
             and cell.get("cell_kind") == "outcome_only"
             and cell.get("matched") is {60: True, 61: True,
                                         64: True,
                                         65: True}.get(n, False)
             and cell.get("outcome_ok") is bool(out.get("ok"))
             and cell.get("error", "") == (out.get("error") or ""),
             f"cell={cell} out_ok={out.get('ok')} err={out.get('error')}")
    st, out = _run(55, "k=hunter2secret")
    _rec("reg05_outcome_cell_no_label_echo",
         "hunter2secret" not in str(st.last_result),
         f"cell={st.last_result}")
    # A handler that publishes a real cell keeps it untouched.
    st, out = _run(70, "")
    cell = st.last_result or {}
    _rec("reg05_70_real_cell_kept",
         cell.get("source") == "count" and cell.get("value") == 1
         and cell.get("matched") is True
         and cell.get("cell_kind") != "outcome_only",
         f"cell={cell}")


def _chain_inverted():
    # Checker Lane B: eq:last_result false must not flip when the
    # chain layer consumes the head verdict (REG-05 outcome cell).
    import glob
    import os
    import shutil
    from form.mandell.core_ii_exec import attach
    from form.mandell.executor import execute_seed
    from form.open import Program
    state_dir = os.path.join(os.path.dirname(
        os.path.abspath(__file__)), "..", "state")
    cases = [
        # (dell, prior matched, body should run)
        (60, True, False), (60, False, True),
        (64, True, True), (64, False, False),
        (65, True, False), (65, False, True),
    ]
    for n, prior, should in cases:
        owner = f"RegCells{n}{int(prior)}"
        for pat in (f"program_{owner}.json",
                    f"nursery_{owner}.json",
                    f"checkpoint_{owner}_*",
                    f"confirm_{owner}.journal.json",
                    f"checkpoint_{owner}.journal.json",
                    f"gen_{owner}_*", f"current_{owner}.json"):
            for f in glob.glob(os.path.join(state_dir, pat)):
                os.remove(f)
        d = os.path.join(state_dir, f"ideas_{owner}")
        if os.path.isdir(d):
            shutil.rmtree(d)
        prog = Program(owner)
        st = attach(prog)
        st.last_result = {"value": prior, "matched": prior,
                          "source": "preset", "trace": "00"}
        execute_seed(prog, "72[Limit] :: 2")
        st.last_result = {"value": prior, "matched": prior,
                          "source": "preset", "trace": "00"}
        name = {60: "Branch", 64: "Until", 65: "While"}[n]
        out = execute_seed(
            prog, f"{n}[{name}] :: eq:last_result false "
                  "> 55[Set] :: hit=yes > 61[Join]")
        ran = st.store.get("hit") == "yes"
        _rec(f"reg05_chain_{n}_inverted_prior_{prior}",
             ran is should,
             f"ran={ran} should={should} ok={out.get('ok')} "
             f"err={out.get('error')} store={st.store}")


def _operand_effect():
    from form.dock.manifest import build_manifest, dell_row
    from form.mandell.registry import execution_standing
    echo = {7, 14, 15, 59, 71, 77, 80}
    for n in sorted(echo):
        st = execution_standing(n)
        row = dell_row(n)
        _rec(f"reg0708_{n}_operand_thin_echo_disclosed",
             st.get("operand_effect") == "OPERAND_THIN_ECHO"
             and bool(st.get("operand_effect_evidence"))
             and row.get("operand_effect") == "OPERAND_THIN_ECHO"
             and "OPERAND_THIN_ECHO" in row.get("known_limits", ""),
             f"standing={st.get('operand_effect')} "
             f"row={row.get('operand_effect')} "
             f"limits={row.get('known_limits')!r}")
    st = execution_standing(51)
    _rec("reg0708_unnamed_not_flagged_not_proof",
         st.get("operand_effect") == "NOT_FLAGGED"
         and "not a proof" in st.get("operand_effect_evidence", ""),
         f"standing={st}")
    man = build_manifest("RegCellsT")
    counts = man["registry_summary"].get("operand_effect_counts", {})
    _rec("reg0708_manifest_counts",
         counts.get("OPERAND_THIN_ECHO") == len(echo)
         and sum(counts.values()) == 101,
         f"counts={counts}")


def _deep_notes():
    from form.dock.manifest import dell_row
    for n in (55, 80, 81, 82, 83, 97, 98):
        note = dell_row(n).get("deep_note", "")
        _rec(f"reg05_{n}_deep_note_corrected",
             "outcome-only" in note and "REG-05" in note,
             f"note tail={note[-160:]!r}")


def _typed_debt():
    from form.dock.manifest import build_manifest, dell_row
    from form.mandell.registry import execution_standing
    expect = {50: "director_decision", 60: "control_frame",
              66: "control_frame", 70: "zero_operand",
              75: "zero_operand", 90: "zero_operand",
              93: "zero_operand", 96: "zero_operand",
              7: "core_i_leaf_unwired", 0: "core_i_leaf_unwired"}
    for n, reason in sorted(expect.items()):
        st = execution_standing(n)
        row = dell_row(n)
        _rec(f"reg03_{n}_typed_debt_reason",
             st.get("typed_debt_reason") == reason
             and row.get("typed_debt_reason") == reason,
             f"standing={st.get('typed_debt_reason')} "
             f"row={row.get('typed_debt_reason')}")
    st = execution_standing(8)
    _rec("reg03_typed_dell_no_debt_reason",
         not st.get("typed_debt_reason"), f"standing={st}")
    man = build_manifest("RegCellsT")
    summary = man["registry_summary"]
    counts = summary.get("typed_debt_reason_counts", {})
    _rec("reg03_manifest_debt_counts_sum_64",
         summary.get("typed_signatures") == 37
         and sum(counts.values()) == 64
         and counts.get("director_decision") == 1
         and counts.get("control_frame") == 7
         and counts.get("zero_operand") == 7
         and counts.get("core_i_leaf_unwired") == 49,
         f"typed={summary.get('typed_signatures')} counts={counts}")


def main():
    _cells()
    _chain_inverted()
    _operand_effect()
    _deep_notes()
    _typed_debt()
    passed = sum(1 for _, ok, _ in RESULTS if ok)
    for name, ok, detail in RESULTS:
        print(("PASS " if ok else "FAIL ") + name
              + ("" if ok else " :: " + detail[:200]))
    print(f"registry_result_cells_test: {passed}/{len(RESULTS)}")
    return 0 if passed == len(RESULTS) else 1


def smoke():
    return main() == 0


if __name__ == "__main__":
    raise SystemExit(main())
