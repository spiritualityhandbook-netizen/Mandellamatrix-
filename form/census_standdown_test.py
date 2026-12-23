#!/usr/bin/env python3
"""Census stand-down receipts — Director ruling4 (2026-12-19).

Contract: 6 orphans stood down with receipts, no deletion;
organ_atlas inline-registry authority (false docstring corrected);
meta_runtime ownerless default cell store neutralized (explicit
test path preserved); auto_growth kept-authority claim retired.
"""
from __future__ import annotations

import hashlib
import importlib
import os
import shutil
import tempfile

_RESULTS = []

ORPHANS = [
    "form.dell_matrix.dynamic_view_switch",
    "form.dell_matrix.procedural_assets",
    "form.dell_matrix.visual_terminal",
    "form.mandell.nature_english",
    "form.dell_matrix.organ_atlas",
    "form.dell_matrix.allwhere",
]


def check(name, ok, detail=""):
    _RESULTS.append((name, bool(ok)))
    print(f"{'PASS' if ok else 'FAIL'} {name} {detail}".rstrip())


def smoke() -> bool:
    from form.census_standdown import STANDDOWN_RECEIPTS, is_stood_down

    for mod in ORPHANS:
        r = STANDDOWN_RECEIPTS.get(mod) or {}
        check(f"receipt_{mod.rsplit('.', 1)[-1]}",
              r.get("status") == "stood-down" and bool(r.get("evidence"))
              and bool(r.get("revisit")) and is_stood_down(mod))
        m = importlib.import_module(mod)  # no deletion: still importable
        check(f"preserved_{mod.rsplit('.', 1)[-1]}",
              "STOOD DOWN" in (m.__doc__ or ""))

    meta = STANDDOWN_RECEIPTS.get("form.mandell.meta_runtime") or {}
    check("receipt_meta_runtime", meta.get("status") == "stood-down"
          and "cell" in meta.get("evidence", ""))
    auto = STANDDOWN_RECEIPTS.get("form.dell_matrix.auto_growth") or {}
    check("receipt_auto_growth", auto.get("status") == "claim-retired")

    organ = importlib.import_module("form.dell_matrix.organ_atlas")
    check("organ_atlas_claim_corrected",
          "MatrixBody imports this catalog" not in (organ.__doc__ or "")
          and "inline" in (organ.__doc__ or "").lower())
    ag = importlib.import_module("form.dell_matrix.auto_growth")
    check("auto_growth_claim_retired",
          "KEPT AUTHORITY" not in (ag.__doc__ or "")
          and "canonical auto-propose" not in (ag.__doc__ or "")
          and "RETIRED" in (ag.__doc__ or ""))

    from form.mandell import meta_runtime as mr
    from form.mandell.seed import CELLS
    before = None
    if os.path.isfile(mr.CELL_FILE):
        before = hashlib.sha256(open(mr.CELL_FILE, "rb").read()).hexdigest()
    for fn_name in ("persist_cell_graph", "load_cell_graph"):
        try:
            getattr(mr, fn_name)()
            check(f"meta_default_{fn_name}_refused", False, "no refusal")
        except mr.CellStoreStoodDownError:
            check(f"meta_default_{fn_name}_refused", True)
        except Exception as e:  # wrong refusal shape
            check(f"meta_default_{fn_name}_refused", False, repr(e))
    after = None
    if os.path.isfile(mr.CELL_FILE):
        after = hashlib.sha256(open(mr.CELL_FILE, "rb").read()).hexdigest()
    check("meta_default_zero_mutation", before == after)

    saved = dict(CELLS)
    tmpd = tempfile.mkdtemp(prefix="dm_standdown_")
    try:
        CELLS.clear(); CELLS["Flow"] = "08[Create] >> 12[Test]"
        p = mr.persist_cell_graph(os.path.join(tmpd, "cells.json"))
        CELLS.clear()
        n = mr.load_cell_graph(p)
        check("meta_explicit_path_preserved", n == 1 and "Flow" in CELLS)
    finally:
        CELLS.clear(); CELLS.update(saved)
        shutil.rmtree(tmpd, ignore_errors=True)

    # Meta unify (Director CONFIRM stand-down both): activation default
    # store stood down like meta; explicit loads validated, bound-owner
    # refusal, invalid-entry refusal, zero mutation on refusal.
    from form.mandell import activation as act
    import json as _json
    saved2 = dict(CELLS)
    tmpd2 = tempfile.mkdtemp(prefix="dm_meta_unify_")
    try:
        for fn_name in ("persist_cells", "load_cells"):
            try:
                getattr(act, fn_name)()
                check(f"activation_default_{fn_name}_refused", False, "no refusal")
            except act.CellStoreStoodDownError:
                check(f"activation_default_{fn_name}_refused", True)
            except Exception as e:
                check(f"activation_default_{fn_name}_refused", False, repr(e))
        # explicit-path validated load, both modules, merge semantics
        CELLS.clear(); CELLS["Keep"] = "90[Trace]"
        good = os.path.join(tmpd2, "good.json")
        with open(good, "w", encoding="utf-8") as f:
            _json.dump({"Flow": "08[Create] >> 12[Test]",
                        "Ref": "__cell__:Flow"}, f)
        n = mr.load_cell_graph(good)
        check("meta_explicit_validated_load",
              n == 2 and CELLS.get("Keep") == "90[Trace]"
              and CELLS.get("Ref") == "__cell__:Flow")
        CELLS.clear(); CELLS["Keep"] = "90[Trace]"
        n = act.load_cells(good)
        check("activation_explicit_validated_load",
              n == 2 and CELLS.get("Keep") == "90[Trace]")
        # invalid entry: whole load refused, zero mutation
        bad = os.path.join(tmpd2, "bad.json")
        with open(bad, "w", encoding="utf-8") as f:
            _json.dump({"Good": "90[Trace]", "Bad": "not a seed !!!"}, f)
        for mod, fn in ((mr, "load_cell_graph"), (act, "load_cells")):
            CELLS.clear(); CELLS["Keep"] = "90[Trace]"
            try:
                getattr(mod, fn)(bad)
                check(f"{mod.__name__.rsplit('.',1)[-1]}_invalid_load_refused",
                      False, "no refusal")
            except Exception:
                check(f"{mod.__name__.rsplit('.',1)[-1]}_invalid_load_refused",
                      CELLS == {"Keep": "90[Trace]"})
        # bound owner: load refused, working copy untouched
        from form.mandell import language as lang
        class _P:
            owner = "meta-unify-probe"
            language = None
        CELLS.clear(); CELLS["Keep"] = "90[Trace]"
        lang.bind(_P())
        try:
            for mod, fn in ((mr, "load_cell_graph"), (act, "load_cells")):
                before_cells = dict(CELLS)
                try:
                    getattr(mod, fn)(good)
                    check(f"{mod.__name__.rsplit('.',1)[-1]}_bound_load_refused",
                          False, "no refusal")
                except Exception:
                    check(f"{mod.__name__.rsplit('.',1)[-1]}_bound_load_refused",
                          dict(CELLS) == before_cells)
        finally:
            lang._BINDING["program"] = None
        # cell_define delegates to seed.link_cell (one spelling)
        import inspect
        check("cell_define_delegates_link_cell",
              "link_cell" in inspect.getsource(mr.cell_define))
        act_receipt = None
        from form.census_standdown import class_receipt as _cr
        act_receipt = _cr("form.mandell.activation") or {}
        check("receipt_activation_store",
              act_receipt.get("status") == "store-stood-down")
    finally:
        CELLS.clear(); CELLS.update(saved2)
        shutil.rmtree(tmpd2, ignore_errors=True)

    # Census residual receipts — Director ruling12 CONFIRM x2.
    from form.census_standdown import CLASS_RECEIPTS, class_receipt
    lk = class_receipt("form.mandell.limitation_knowledge") or {}
    check("receipt_limitation_knowledge",
          lk.get("status") == "participating-knowledge"
          and "LIMITATIONS" in lk.get("evidence", "")
          and bool(lk.get("revisit"))
          and not is_stood_down("form.mandell.limitation_knowledge"))
    asm = class_receipt(
        "form.mandell.diagnostics.asm_i_cap_counterfactual") or {}
    check("receipt_asm_i_cap_counterfactual",
          asm.get("status") == "instrument"
          and "ASM-I" in asm.get("evidence", "")
          and "cap" in asm.get("revisit", ""))
    check("class_receipts_exactly_three", len(CLASS_RECEIPTS) == 3)
    lk_mod = importlib.import_module("form.mandell.limitation_knowledge")
    check("limitation_knowledge_preserved",
          bool(lk_mod.LIMITATIONS)
          and "KNOWLEDGE-CLASS RECEIPT" in open(
              lk_mod.__file__, encoding="utf-8").read())
    asm_mod = importlib.import_module(
        "form.mandell.diagnostics.asm_i_cap_counterfactual")
    check("asm_instrument_marked",
          "INSTRUMENT-CLASS RECEIPT" in (asm_mod.__doc__ or ""))

    passed = sum(1 for _, ok in _RESULTS if ok)
    print(f"{passed}/{len(_RESULTS)}")
    return passed == len(_RESULTS)


if __name__ == "__main__":
    raise SystemExit(0 if smoke() else 1)
