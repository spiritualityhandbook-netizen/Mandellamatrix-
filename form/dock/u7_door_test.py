"""U7 computer-use door falsification suite (Tranche 17).

The door is an honest standing + typed-refusal surface, not a GUI:
no live Class-3 driver exists, Show/Commit are not built, Simulate
stays withheld, and nothing here may inject input, mutate state, or
expose confirm/grant/learn. Every claim below must be able to fail.
"""
import copy
import sys
import tempfile

from form.dock.adapters import AdapterRegistry, filesystem_declaration
from form.dock.library import DellMatrixDock
from form.dock.manifest import build_manifest
from form.dock.u7_door import (computer_use_door,
                               preflight_door_declaration,
                               request_gui_act)


def main():
    checks = []

    def ck(name, cond, detail=""):
        checks.append((name, bool(cond), detail))

    # --- standing with no registry bound: absence labeled, not dressed
    door = computer_use_door("ace")
    ck("door.ok", door["ok"] is True, door)
    ck("door.no_live_driver", door["standing"] == "no_live_driver"
       and door["live_class3_adapters"] == [], door)
    ck("door.show_not_exposed", door["show"]["exposed"] is False
       and door["show"]["input_injection"] == "none_exists", door)
    ck("door.commit_not_exposed", door["commit"]["exposed"] is False
       and "show_receipt_for_exact_plan_hash"
       in door["commit"]["requires"], door)
    ck("door.commit_human_gate_irreversible",
       "human_gate_per_irreversible_act"
       in door["commit"]["requires"], door)
    ck("door.not_listed_to_guests",
       door["guest_listing"] == "not_listed", door)
    ck("door.no_authority", door["authority"] == "none_read_only"
       and door["confirm"] == "never_exposed"
       and door["grant"] == "never_exposed"
       and door["learn"] == "never_exposed", door)
    # Simulate standing is DERIVED from the manifest authority, and
    # today that authority withholds it.
    manifest = build_manifest("ace")
    ck("door.simulate_derived_withheld",
       door["simulate"]["standing"] == "withheld"
       and door["simulate"]["reason"]
       == manifest["planned_not_exposed"]["dellmatrix_simulate_chain"],
       door["simulate"])
    ck("door.owner_bound", door["owner_binding"] == "ace", door)

    # --- standing over a real registry listing (Class-1 only):
    # a filesystem adapter must never read as a computer-use door.
    with tempfile.TemporaryDirectory() as td:
        reg = AdapterRegistry("ace", td + "/state")
        out = reg.register_filesystem(td)
        ck("setup.fs_registered", out["ok"] is True, out)
        listing = reg.list_adapters()
        before = copy.deepcopy(listing)
        door2 = computer_use_door("ace", listing)
        ck("door.fs_is_not_class3",
           door2["standing"] == "no_live_driver"
           and door2["registered_adapters"] == 1
           and door2["class3_adapters"] == [], door2)
        ck("door.listing_not_mutated", listing == before)

        # library facade verb derives the same standing host-side
        dock = DellMatrixDock.open("ace", adapter_registry=reg)
        door3 = dock.computer_use_door()
        ck("door.library_verb", door3["ok"] is True
           and door3["standing"] == "no_live_driver"
           and door3["registered_adapters"] == 1, door3)
        # ...and it is NOT a guest tool on any transport dispatch
        tools = {t["name"] for t in dock.tools_list()}
        ck("door.not_a_guest_tool",
           not any("gui" in t or "computer" in t or "show" in t
                   or "simulate" in t for t in tools), tools)
        refused = dock.call_tool("dellmatrix_gui_show", {})
        ck("door.guest_call_refused", refused["ok"] is False, refused)

    # --- foreign / malformed listings refuse or count, never dress up
    foreign = {"ok": True, "owner_binding": "mallory", "adapters": [
        {"adapter_id": "computer.use", "class": 3, "live_driver": True,
         "status": "registered"}]}
    door4 = computer_use_door("ace", foreign)
    ck("door.foreign_listing_refused", door4["ok"] is False
       and door4["refusal"]["kind"] == "foreign_owner_listing", door4)
    malformed = {"ok": True, "owner_binding": "ace", "adapters": [
        {"adapter_id": "x"}, "junk",
        {"adapter_id": "computer.use", "class": 3,
         "live_driver": False,
         "status": "unavailable_no_live_driver"}]}
    door5 = computer_use_door("ace", malformed)
    ck("door.malformed_counted_not_live",
       door5["ok"] is True
       and door5["standing"] == "no_live_driver"
       and door5["malformed_rows"] == 2
       and len(door5["class3_adapters"]) == 1
       and door5["live_class3_adapters"] == [], door5)
    unreadable = {"ok": False,
                  "refusal": {"kind": "state_unreadable"}}
    door6 = computer_use_door("ace", unreadable)
    ck("door.unreadable_listing_named",
       door6["ok"] is True
       and door6["standing"] == "listing_unreadable"
       and door6["live_class3_adapters"] == [], door6)

    # --- typed refusal surface: Show/Commit cannot honestly run
    show = request_gui_act("ace", "show", plan={"target": "app"})
    ck("act.show_refused_no_driver", show["ok"] is False
       and show["refusal"]["kind"] == "no_live_driver"
       and show["input_injected"] is False
       and show["mutated"] is False, show)
    commit = request_gui_act("ace", "commit", plan={"target": "app"})
    ck("act.commit_without_show_refused", commit["ok"] is False
       and commit["refusal"]["kind"]
       == "show_before_commit_required"
       and commit["input_injected"] is False, commit)
    commit2 = request_gui_act(
        "ace", "commit",
        plan={"target": "app", "show_receipt_ref": "rcpt-1",
              "irreversible": True})
    ck("act.commit_with_receipt_still_refused",
       commit2["ok"] is False
       and commit2["refusal"]["kind"] == "no_live_driver"
       and "human_gate" in commit2["refusal"]["reason"], commit2)
    bad = request_gui_act("ace", "click", plan={"target": "app"})
    ck("act.unknown_act_refused", bad["ok"] is False
       and bad["refusal"]["kind"] == "invalid_act", bad)
    auth = request_gui_act("ace", "show",
                           plan={"target": "app", "confirm": True})
    ck("act.authority_field_refused", auth["ok"] is False
       and auth["refusal"]["kind"] == "authority_field_rejected",
       auth)
    extra = request_gui_act("ace", "show",
                            plan={"target": "app", "steps": []})
    ck("act.undeclared_plan_field_refused", extra["ok"] is False
       and extra["refusal"]["kind"] == "invalid_argument", extra)
    for act in ("confirm", "grant", "learn"):
        r = request_gui_act("ace", act)
        ck(f"act.{act}_never", r["ok"] is False
           and r["refusal"]["kind"] == "invalid_act", r)

    # --- declaration preflight: schema-valid != registrable door
    gui = filesystem_declaration(max_bytes=5, max_entries=5)
    gui["adapter_id"] = "computer.use"
    gui["class"] = 3
    gui["provider"] = {"name": "gui", "kind": "gui-profile",
                       "license": "x", "terms_checked": "2026-01-01"}
    pre = preflight_door_declaration(gui)
    ck("preflight.class3_schema_checked",
       pre["ok"] is True and pre["errors"] == []
       and pre["adapter_id"] == "computer.use" and pre["class"] == 3,
       pre)
    # a (future) live Class-3 listing flips standing by derivation,
    # but Show still refuses: driver alone builds no receipts
    live_listing = {"ok": True, "owner_binding": "ace", "adapters": [
        {"adapter_id": "computer.use", "class": 3,
         "live_driver": True, "status": "registered",
         "version": "1.0.0"}]}
    door7 = computer_use_door("ace", live_listing)
    ck("door.live_listing_flips_standing",
       door7["standing"]
       == "live_driver_present_show_commit_not_built"
       and door7["live_class3_adapters"] == ["computer.use"]
       and door7["show"]["exposed"] is False, door7)
    show2 = request_gui_act("ace", "show", plan={"target": "app"},
                            adapter_listing=live_listing)
    ck("act.live_driver_show_still_refused",
       show2["ok"] is False
       and show2["refusal"]["kind"] == "show_commit_not_built"
       and show2["input_injected"] is False, show2)
    ck("preflight.not_registrable_today",
       pre["registrable"] is False
       and pre["live_driver"] is False
       and "no_live_driver" in pre["binding"], pre)
    fs = preflight_door_declaration(filesystem_declaration())
    ck("preflight.class1_not_a_door", fs["ok"] is False
       and any("not_class_3" in e for e in fs["errors"]), fs)
    closed = copy.deepcopy(gui)
    closed["class"] = 4
    pre4 = preflight_door_declaration(closed)
    ck("preflight.class4_closed", pre4["ok"] is False
       and any("class_4_closed" in e for e in pre4["errors"]), pre4)

    # --- Tranche 25 (Adaeze HOLD #583): host-malformed values and
    # unhashable-enum declarations refuse typed, never raise.
    bad_pre = copy.deepcopy(gui)
    bad_pre["capabilities"][0]["permissions"]["requires"] = []
    pre_bad = preflight_door_declaration(bad_pre)
    ck("preflight.unhashable_requires_refused_not_raised",
       pre_bad["ok"] is False
       and any("permissions" in e for e in pre_bad["errors"]), pre_bad)
    bad_rec = copy.deepcopy(gui)
    bad_rec["capabilities"][0]["recovery"]["kind"] = []
    pre_rec = preflight_door_declaration(bad_rec)
    ck("preflight.unhashable_recovery_kind_refused_not_raised",
       pre_rec["ok"] is False
       and any("recovery" in e for e in pre_rec["errors"]), pre_rec)
    for label, adapters in (("int", 42), ("str", "abc"),
                            ("dict", {"a": 1})):
        r = computer_use_door(
            "ace", {"ok": True, "owner_binding": "ace",
                    "adapters": adapters})
        ck(f"door.adapters_{label}_typed_refusal",
           r["ok"] is False
           and r["refusal"]["kind"] == "invalid_argument"
           and r["mutated"] is False, r)
    mixed = request_gui_act("ace", "show", plan={1: "a", "zz": "b"})
    ck("act.mixed_type_plan_keys_typed_refusal",
       mixed["ok"] is False
       and mixed["refusal"]["kind"] == "invalid_argument"
       and mixed["input_injected"] is False, mixed)

    failed = [(n, d) for n, ok, d in checks if not ok]
    for name, ok, detail in checks:
        print(("PASS " if ok else "FAIL ") + name
              + ("" if ok else f" :: {detail!r}"))
    print(f"u7_door_test: {len(checks) - len(failed)}/{len(checks)}")
    return 1 if failed else 0



def smoke():
    return main() == 0


if __name__ == "__main__":
    sys.exit(main())
