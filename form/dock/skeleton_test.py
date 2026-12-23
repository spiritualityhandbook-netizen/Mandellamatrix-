#!/usr/bin/env python3
"""Blank Matrix skeleton fences. Run: python3 -m form.dock.skeleton_test"""
from form.dock.skeleton import BlankMatrix, KINDS
from form.mandell.floor import FLOOR

fails = []
def rec(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (f" {detail}" if detail else ""))
    if not ok: fails.append(name)

def good(**kw):
    m = {"id": "flower", "kind": "component", "entry": "dock",
         "seal": "undock", "receipts": True, "bounds": {"nodes": 19},
         "visible": True, "offers": ["geometry"], "affinity": ["harmony"]}
    m.update(kw); return m

def main():
    bm = BlankMatrix("Ace")
    rec("floor_locked", bm.floor == list(FLOOR) == ["Alpha","Delta","Omega","Omni"])
    rec("starts_empty", bm.assembly()["plane_units"] == 0
        and all(not v for v in bm.assembly()["ports"].values()))
    rec("five_kinds", set(bm.ports) == set(KINDS))
    rec("dock_component", bm.dock(good())["ok"])
    rec("duplicate_refused", not bm.dock(good())["ok"])
    rec("floor_mismatch_refused", bm.dock(good(id="x", floor=["Alpha"]))["reason"] == "floor_mismatch")
    rec("alpha_entry_required", bm.dock(good(id="x", entry=""))["reason"] == "alpha_entry_undeclared")
    rec("alpha_seal_required", bm.dock(good(id="x", seal=""))["reason"] == "alpha_seal_undeclared")
    rec("delta_receipts_required", bm.dock(good(id="x", receipts=False))["reason"] == "delta_receipts_undeclared")
    rec("omega_bounds_required", bm.dock(good(id="x", bounds={}))["reason"] == "omega_bounds_undeclared")
    rec("omega_bound_positive", "omega_bound_invalid" in bm.dock(good(id="x", bounds={"n": 0}))["reason"])
    rec("omni_visible_required", bm.dock(good(id="x", visible=False))["reason"] == "omni_visibility_undeclared")
    rec("never_tier_refused", "never_tier" in bm.dock(good(id="x", offers=["confirm"]))["reason"])
    rec("authority_increase_refused", "authority_increase" in bm.dock(good(id="x", authority="execute"))["reason"])
    rec("ai_lands_pending", bm.dock(good(id="g1", kind="ai", offers=["propose"]))["status"] == "pending")
    rec("ai_direct_landing_refused", bm.dock(good(id="g2", kind="ai", landing="plane"))["reason"] == "ai_info_adapter_must_land_pending")
    rec("unknown_kind_refused", not bm.dock(good(id="x", kind="weapon"))["ok"])
    # real persona + real AI guest through the one standard
    p = bm.dock_persona("logic", "manny")
    rec("real_persona_docks", p["ok"], str(p.get("reason","")))
    rec("persona_no_authority", bm.ports["persona"][p["id"]]["authority_granted"] == "none")
    a = bm.dock_ai_guest("gemini-keeper")
    rec("real_ai_guest_docks_pending", a["ok"] and a["status"] == "pending")
    rec("ai_no_confirm_tool", a.get("confirm_tool_exists") is False)
    rec("like_attracts_like", bm.resonate("harmony") == ["flower"])  # pending g1 does not resonate until confirmed/docked
    rec("omni_whole_field", bm.assembly()["receipts"] == len(bm.receipts)
        and "flower" in bm.assembly()["ports"]["component"])
    rec("undock_receipted", bm.undock("component", "flower")["ok"]
        and bm.receipts[-1]["act"] == "undock")
    rec("undock_missing_refused", not bm.undock("component", "flower")["ok"])
    seqs = [r["seq"] for r in bm.receipts]
    rec("delta_receipt_seq", seqs == list(range(1, len(seqs)+1)))
    # --- full-sweep fences (2026-12-21) ---
    from form.mandell.floor import assert_floor_intact
    try:
        assert_floor_intact(["Alpha"]); rec("floor_candidates_validated", False)
    except RuntimeError:
        rec("floor_candidates_validated", assert_floor_intact(list(FLOOR)))
    rec("offers_string_bypass_refused", not bm.dock(good(id="y1", offers="confirm"))["ok"])
    rec("offers_spaced_never_refused", not bm.dock(good(id="y2", offers=[" Confirm "]))["ok"])
    rec("offers_nonlist_refused", not bm.dock(good(id="y3", offers=123))["ok"])
    rec("affinity_int_refused_no_poison", not bm.dock(good(id="y4", affinity=123))["ok"] and bm.resonate("harmony") == [])
    rec("affinity_string_refused", not bm.dock(good(id="y5", affinity="harmony"))["ok"])
    rec("bounds_nan_refused", not bm.dock(good(id="y6", bounds={"n": float("nan")}))["ok"])
    rec("bounds_inf_refused", not bm.dock(good(id="y7", bounds={"n": float("inf")}))["ok"])
    rec("entry_nonstring_refused", not bm.dock(good(id="y8", entry=123))["ok"])
    rec("reserved_keys_refused", not bm.dock(good(id="y9", session_origin="fake", owner="evil"))["ok"])
    rec("y9_docks_clean", bm.dock(good(id="y9"))["ok"])
    r0 = bm.dock(good(id="y9"))
    rec("duplicate_receipted", not r0["ok"] and bm.receipts[-1]["reason"] == "already_docked")
    rec("undock_unhashable_refused", not bm.undock("component", ["x"])["ok"])
    # receipt aliasing: mutating returned receipt must not rewrite log
    rr = bm.dock(good(id="y10"))["receipt"]; rr["act"] = "HACKED"
    rec("receipt_not_aliased", bm.receipts[-1]["act"] == "dock")
    # persona slot normalization + replacement seals old + undock cleans BIMO
    rec("persona_slot_normalized", bm.dock_persona(" LOGIC ", "melody")["ok"]
        and "persona:logic:manny" not in bm.ports["persona"]
        and bm._bimo.slots["logic"] == "melody")
    rec("persona_undock_cleans_bimo", bm.undock("persona", "persona:logic:melody")["ok"]
        and bm._bimo.slots["logic"] is None)
    rec("persona_bad_input_refused", not bm.dock_persona(123, "manny")["ok"])
    # AI session retained + closed on undock; double-dock no orphan
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        a2 = bm.dock_ai_guest("sweep-guest", state_dir=td)
        sess = bm._ai_sessions.get("ai:sweep-guest")
        rec("ai_session_retained", a2["ok"] and sess is not None and sess.docked)
        rec("ai_double_dock_refused", not bm.dock_ai_guest("sweep-guest", state_dir=td)["ok"]
            and bm._ai_sessions["ai:sweep-guest"] is sess)
        rec("ai_undock_closes_session", bm.undock("ai", "ai:sweep-guest")["ok"]
            and not sess.docked and "ai:sweep-guest" not in bm._ai_sessions)
    total = 47
    print(f"skeleton_test: {total-len(fails)}/{total} "
          f"{'GREEN' if not fails else 'RED '+str(fails)}")
    return 1 if fails else 0

def smoke():
    return main() == 0

if __name__ == "__main__":
    raise SystemExit(main())
