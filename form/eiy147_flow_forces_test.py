"""eiy-147 lane C: flow/forces honesty repairs (RED-first).

Pins: resonance cap-80 dropped receipt + stated bound; counts-only
labeling in status(); restore fail-closed (typed refusal for malformed
scalars / invalid weather / phase, receipted skips for malformed
records, unknown active preserved-but-receipted per loadfirst law);
DC-6 vesica token rename + resonance log bound/dropped counter;
F-N4 hidden-flow audit instrument; F-N5 watermark receipt field
(explicit None + finding, never fabricated).

Run: python3 -m form.eiy147_flow_forces_test
"""
from __future__ import annotations

import copy

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print(f"[{'PASS' if cond else 'FAIL'}] {name}"
          + (f" — {detail}" if detail and not cond else ""))
    if not cond:
        raise AssertionError(name)


def main():
    RESULTS.clear()
    from form.dell_matrix.forces import (
        ForceField, ForceMatrix, ForceRestoreError, RESONANCE_LOG_BOUND)

    # --- cap-80: no silent loss -------------------------------------
    f = ForceMatrix()
    for i in range(100):
        f.record({"type": "probe", "i": i})
    d = f.to_dict()
    check("cap.bound_stated", d["resonance_bound"] == 80 == RESONANCE_LOG_BOUND)
    check("cap.count_kept", d["resonance_count"] == 80)
    check("cap.dropped_receipt", d["resonance_dropped"] == 20, str(d))
    check("cap.truncated_flag", d["resonance_truncated"] is True)
    check("cap.newest_kept", f.resonance_log[-1]["i"] == 99
          and f.resonance_log[0]["i"] == 20)
    f2 = ForceMatrix()
    f2.record({"type": "x"})
    check("cap.under_bound_not_truncated",
          f2.to_dict()["resonance_dropped"] == 0
          and f2.to_dict()["resonance_truncated"] is False)

    # dropped receipt survives ForceField save/restore
    ff = ForceField()
    for i in range(90):
        ff.water.record({"type": "probe", "i": i})
    rt = ForceField.from_dict(copy.deepcopy(ff.to_dict()))
    check("cap.receipt_roundtrip", rt.water.resonance_dropped == 10,
          str(rt.water.to_dict()))

    # --- counts-only labeling ---------------------------------------
    ff.water.flow("Alpha")
    st = ff.status()
    check("counts.legacy_keys_kept", st["water_streams"] == 1)
    c = st["counts"]
    for key in ("water_streams", "water_pools", "growth_plants", "resonance"):
        check(f"counts.{key}_labeled", c[key]["counts_only"] is True
              and isinstance(c[key]["count"], int), str(c))
    # 10 dropped from the 90 probes + 1 from flow()'s own record.
    check("counts.resonance_truncated", c["resonance"]["truncated"] is True
          and c["resonance"]["dropped"] == 11, str(c["resonance"]))

    # --- restore fail-closed ----------------------------------------
    def refuses(name, payload):
        try:
            ForceField.from_dict(copy.deepcopy(payload))
        except ForceRestoreError as e:
            check(name, isinstance(e, ForceRestoreError))
            return
        except Exception as e:  # raw error type is not typed refusal
            check(name, False, f"raw {type(e).__name__}: {e}")
            return
        check(name, False, "restored without refusal")

    refuses("restore.bad_intensity_string",
            {"water": {"intensity": "bad"}})
    refuses("restore.string_number_not_coerced",
            {"water": {"intensity": "0.7"}})
    refuses("restore.bool_scalar", {"growth": {"intensity": True}})
    refuses("restore.nan_scalar",
            {"water": {"evolution_level": float("nan")}})
    refuses("restore.inf_scalar",
            {"space": {"evolution_level": float("inf")}})
    refuses("restore.float_cycle_truncation", {"breath": {"cycle": 1.5}})
    refuses("restore.negative_tick", {"time": {"tick": -1}})
    refuses("restore.invalid_weather", {"weather": {"condition": "hail"}})
    refuses("restore.invalid_phase", {"breath": {"phase": "hold"}})
    refuses("restore.active_string_not_charsplit", {"active": "growth"})
    refuses("restore.section_not_object", {"water": "x"})
    refuses("restore.dropped_receipt_malformed",
            {"resonance_receipts": {"water": {"dropped": "many"}}})

    # malformed records: receipted skips, valid siblings restore
    messy = {"water": {"stream_records": [
                 {"id": "stream-1", "idea": "One", "form": "stream"},
                 "not-a-dict", {"idea": "no id"},
                 {"id": "stream-1", "idea": "DUP", "form": "stream"}],
               "pool_ids": ["stream-missing"]},
             "growth": {"plant_records": [
                 {"idea": "Ok", "idea_full": "Ok"}, 42]},
             "gravity": {"wells": [{"id": "a"}, "junk"]},
             "active": ["growth", "unseenforce"]}
    ff4 = ForceField.from_dict(copy.deepcopy(messy))
    check("restore.valid_siblings_kept",
          [s["id"] for s in ff4.water.streams] == ["stream-1"]
          and len(ff4.growth.plants) == 1
          and [w["id"] for w in ff4.gravity.wells] == ["a"])
    rec = ff4.restore_receipt
    check("restore.skips_receipted", rec["skipped_count"] == 6, str(rec))
    check("restore.skip_reasons_named",
          all(s.get("section") and s.get("reason") for s in rec["skipped"]))
    check("restore.unknown_active_preserved_and_receipted",
          ff4.active == ["growth", "unseenforce"]
          and rec["unknown_active"] == ["unseenforce"], str(rec))
    check("restore.receipt_in_status",
          ff4.status()["restore_receipt"]["skipped_count"] == 6)
    clean = ForceField.from_dict(ForceField().to_dict())
    check("restore.clean_receipt_empty",
          clean.restore_receipt["skipped_count"] == 0
          and clean.restore_receipt["unknown_active"] == [])

    # --- DC-6: vesica token rename + log bound -----------------------
    from form.dell_matrix import resonance as R
    from form.dell_matrix.blank_cube import give
    from form.dell_matrix.plane import Skin
    cube = give("R", clean=True)
    cube.place_idea("biz", "Business", words="crm", skin=Skin.BUILDING, x=1)
    cube.place_idea("music", "Music", words="song", skin=Skin.SEED, x=-1)
    state = R.ResonanceState()
    h = R.harmonize_pair(cube.session.plane, "biz", "music", state)
    check("dc6.harmonize_ok", h.get("ok") is True)
    check("dc6.no_vesica_token_in_log",
          not any("vesica" in line for line in state.log), str(state.log))
    check("dc6.resonance_meet_token",
          any("resonance-meet" in line for line in state.log), str(state.log))
    for i in range(R.LOG_BOUND + 25):
        state.append_log(f"probe {i}")
    sst = R.status(state)
    check("dc6.log_bound_stated", sst["log_bound"] == R.LOG_BOUND)
    check("dc6.log_never_exceeds_bound", len(state.log) <= R.LOG_BOUND)
    check("dc6.log_dropped_receipted", sst["log_dropped"] >= 25
          and sst["log_truncated"] is True, str(sst))
    check("dc6.log_tail_kept", len(sst["log_tail"]) == 12)

    # --- F-N4 hidden-flow audit + F-N5 watermark ---------------------
    from form.mandell.hidden_flow_audit import (
        audit_hidden_flow, make_flow_receipt)
    good = {"output": "dock-result", "legs": [
        {"source": "intake", "gate": "admission", "receipt": "r1"},
        {"source": "branch", "kind": "branch", "gate": "selector",
         "legs": [{"source": "timing", "kind": "timing",
                   "receipt": "t1"}]}]}
    a = audit_hidden_flow(copy.deepcopy(good))
    check("fn4.clean_flow_no_findings", a["ok"] is True
          and a["findings"] == [] and a["legs_walked"] == 3, str(a))
    bad = {"output": "dock-result", "legs": [
        {"source": "intake", "gate": "admission", "receipt": "r1"},
        {"source": "shadow", "kind": "branch",
         "legs": [{"source": "clock", "kind": "timing"}]},
        {"gate": None, "receipt": ""}]}
    b = audit_hidden_flow(copy.deepcopy(bad))
    reasons = {(x["source"], x["reason"]) for x in b["findings"]}
    check("fn4.ungated_unreceipted_legs_found", b["ok"] is False
          and ("shadow", "no_gate_no_receipt") in reasons
          and ("clock", "no_gate_no_receipt") in reasons, str(b))
    check("fn4.malformed_leg_found",
          any(x["reason"] == "missing_source" for x in b["findings"]))
    check("fn4.read_only_input", bad["legs"][1]["source"] == "shadow")
    check("fn4.non_dict_refused_honestly",
          audit_hidden_flow("nope")["ok"] is False)

    r1 = make_flow_receipt("out", good["legs"])
    check("fn5.watermark_field_present_none",
          "computed_at_watermark" in r1
          and r1["computed_at_watermark"] is None)
    check("fn5.missing_watermark_finding",
          any(x["reason"] == "missing_watermark" for x in r1["findings"]))
    r2 = make_flow_receipt("out", good["legs"],
                           computed_at_watermark="ledger@123")
    check("fn5.watermark_kept_verbatim",
          r2["computed_at_watermark"] == "ledger@123"
          and not any(x["reason"] == "missing_watermark"
                      for x in r2["findings"]))
    a2 = audit_hidden_flow({"output": "x", "ledger_reading": True,
                            "legs": good["legs"]})
    check("fn5.ledger_reading_without_watermark_found",
          any(x["reason"] == "missing_watermark" for x in a2["findings"])
          and a2["computed_at_watermark"] is None)

    print(f"=== RESULT: {sum(1 for _, ok in RESULTS if ok)}/"
          f"{len(RESULTS)} PASS ===")
    return all(ok for _, ok in RESULTS)


def smoke():
    """Regress entry point (form/regress.py defaults to :smoke)."""
    return main()


if __name__ == "__main__":
    import sys
    sys.exit(0 if main() else 1)
