#!/usr/bin/env python3
"""Dock composition fences (eiy-147 E3-E1). Run:
python3 -m form.dock.composition_test

Data-class registry at perception, 12-seat manager/sections/loadouts,
skill registry + clash classes + lease ledger, sandbox rooms with
knowledge-only egress, Demand Beat allocator. Authority never
increases by docking/perceiving/leasing/allocating.
"""
from form.dock.composition import (
    DATA_CLASSES, MAX_SEATS, DockComposition, data_class_registry,
)

fails = []
_total = [0]
def rec(name, ok, detail=""):
    _total[0] += 1
    print(("PASS " if ok else "FAIL ") + name + (f" {detail}" if detail else ""))
    if not ok: fails.append(name)

def seat(i, **kw):
    s = {"system": f"sys{i}", "provider": f"prov{i % 3}",
         "model": f"m{i}", "tier": "propose",
         "perceives": ["capability_manifest", "own_proposals", "receipts"],
         "offers": ["read", "propose"]}
    s.update(kw); return s

def main():
    reg = data_class_registry()
    rec("registry_covers_never_classes",
        reg["credential"]["perception"] == "never"
        and reg["grant_handle"]["perception"] == "never"
        and set(reg) == set(DATA_CLASSES))
    rec("registry_copy_isolated",
        (reg.__setitem__("x", {}), "x" not in data_class_registry())[1])

    c = DockComposition("Ace")
    rec("seat_docks_no_authority",
        c.dock_seat(seat(1))["ok"]
        and c.seats()["sys1"]["authority_granted"] == "none")
    rec("unknown_data_class_refused",
        c.dock_seat(seat(2, perceives=["telepathy"]))["reason"]
        == "unknown_data_class:telepathy")
    rec("never_class_perception_refused",
        "never_data_class" in c.dock_seat(
            seat(2, perceives=["credential"]))["reason"])
    rec("owner_state_needs_read_tier",
        "data_class_tier" in c.dock_seat(seat(
            2, tier="none", perceives=["owner_state"]))["reason"])
    rec("perception_grants_no_act_tier",
        c.perceive("sys1", "receipts")["ok"]
        and c.perceive("sys1", "receipts")["authority_granted"] == "none"
        and not c.perceive("sys1", "owner_state")["ok"]
        and not c.perceive("ghost", "receipts")["ok"])
    rec("never_tier_offer_refused",
        "never_tier" in c.dock_seat(seat(2, offers=["confirm"]))["reason"])
    rec("execute_tier_refused_at_composition",
        "authority_increase" in c.dock_seat(seat(2, tier="execute"))["reason"])
    rec("duplicate_seat_refused", not c.dock_seat(seat(1))["ok"])

    # 12-seat bound: fill to 12, 13th refused typed, undock frees.
    for i in range(2, 13):
        assert c.dock_seat(seat(i))["ok"], i
    rec("twelve_seats_max", len(c.seats()) == MAX_SEATS == 12
        and c.dock_seat(seat(99))["reason"] == "omega_max_seats")
    rec("undock_frees_seat_and_leases",
        c.lease_skill("sys1", "read", "exclusive")["ok"]
        and c.undock_seat("sys1")["ok"]
        and c.lease_skill("sys2", "read", "exclusive")["ok"])

    # Skill clash classes + lease ledger.
    rec("exclusive_vs_exclusive_clash",
        c.lease_skill("sys3", "read", "exclusive")["clash"]
        == "exclusive_vs_exclusive")
    rec("exclusive_vs_shared_clash",
        c.lease_skill("sys3", "read", "shared")["clash"]
        == "exclusive_vs_shared")
    rec("shared_leases_coexist",
        c.lease_skill("sys3", "propose", "shared")["ok"]
        and c.lease_skill("sys4", "propose", "shared")["ok"]
        and c.lease_skill("sys5", "propose", "exclusive")["clash"]
        == "shared_vs_exclusive")
    rec("lease_unoffered_skill_refused",
        not c.lease_skill("sys3", "geometry", "shared")["ok"])
    rec("lease_never_skill_refused",
        "never_tier" in c.lease_skill("sys3", "grant", "shared")["reason"])
    rec("release_then_exclusive_ok",
        c.release_skill("sys2", "read")["ok"]
        and c.lease_skill("sys3", "read", "exclusive")["ok"]
        and any(r["act"] == "lease_release" for r in c.receipts))

    # Sections + loadouts: named groupings, validated, no authority.
    rec("loadout_validated",
        c.define_loadout("trio", ["sys2", "sys3", "sys4"],
                         section="review")["ok"]
        and c.loadouts()["trio"]["authority_granted"] == "none"
        and not c.define_loadout("bad", ["sys2", "ghost"])["ok"]
        and not c.define_loadout("dup", ["sys2", "sys2"])["ok"])

    # Sandbox rooms: knowledge-only egress.
    rec("sandbox_room_knowledge_egress_only",
        c.open_room("room1", ["sys2", "sys3"])["ok"]
        and c.room_egress("room1", "own_proposals")["ok"]
        and c.room_egress("room1", "receipts")["ok"]
        and not c.room_egress("room1", "owner_state")["ok"]
        and not c.room_egress("room1", "credential")["ok"]
        and not c.room_egress("ghost-room", "receipts")["ok"])
    rec("room_member_must_be_docked",
        not c.open_room("room2", ["ghost"])["ok"])

    # Demand Beat allocator: deterministic plan, bounded, no authority.
    plan = c.demand_beat({"sys2": 5, "sys3": 5, "sys4": 1, "ghost": 9})
    rec("demand_beat_deterministic_bounded",
        plan["ok"] and plan["allocation"][0]["system"] == "sys2"
        and plan["unknown_systems"] == ["ghost"]
        and plan["authority_granted"] == "none"
        and c.demand_beat({"sys3": 5, "sys2": 5})["allocation"]
        == c.demand_beat({"sys2": 5, "sys3": 5})["allocation"])
    rec("demand_beat_bad_signal_refused",
        not c.demand_beat({"sys2": -1})["ok"]
        and not c.demand_beat({"sys2": float("nan")})["ok"])

    seqs = [r["seq"] for r in c.receipts]
    rec("receipts_monotonic", seqs == sorted(seqs)
        and len(set(seqs)) == len(seqs))
    print(f"composition: {_total[0] - len(fails)}/{_total[0]} "
          f"{'GREEN' if not fails else 'RED ' + str(fails)}")
    return 0 if not fails else 1

def smoke():
    return main() == 0

if __name__ == "__main__":
    raise SystemExit(main())
