#!/usr/bin/env python3
"""Visual/toolbox/multi-dock/flow E1-E4 fences.
Run: python3 -m form.dock.visual_toolbox_test"""
import json

from form.dock.skeleton import BlankMatrix
from form.dock.visual_toolbox import (
    MultiAIDockRegistry, annotate_flow, export_assembly,
    export_assembly_json, flow_directions, flow_operators,
    import_assembly, representation_catalog, representation_payload,
)
from form.mandell.control_runtime import FLOW_CONTRACT
from form.mandell.floor import FLOOR

fails = []
total = 0


def rec(name, ok, detail=""):
    global total
    total += 1
    print(("PASS " if ok else "FAIL ") + name + (f" {detail}" if detail else ""))
    if not ok:
        fails.append(name)


def good(**kw):
    m = {"id": "flower", "kind": "component", "entry": "dock",
         "seal": "undock", "receipts": True, "bounds": {"nodes": 19},
         "visible": True, "offers": ["geometry"], "affinity": ["harmony"]}
    m.update(kw)
    return m


def main():
    # ---- E1 visual representation data surface ----
    cat = representation_catalog()
    ids = {e["id"] for e in cat}
    rec("e1_catalog_covers_named_surfaces",
        {"flower_of_life", "sacred_geometry", "verita", "harmonic_plane",
         "harmonic_core", "graph_harmony", "graph_tree", "room", "sky",
         "psalm_matrix", "plane_svg", "fourier", "sonification"} <= ids,
        str(sorted(ids)))
    rec("e1_every_entry_resolves_to_real_module",
        all(e["resolved"] and e["module"] and e["symbol"] for e in cat),
        str([e["id"] for e in cat if not e["resolved"]]))
    rec("e1_plain_english_labels",
        all(e["label"] and e["description"] for e in cat))
    rec("e1_no_seed_writing_surface",
        all("seed" not in e["id"] and "run_seed" not in e["id"] for e in cat))
    flower = representation_payload("flower_of_life", rings=1)
    rec("e1_flower_payload_real_geometry",
        flower["ok"] and flower["data"]["kind"] == "flower_of_life"
        and flower["data"]["center_count"] == 7)
    rooms = representation_payload("room")
    rec("e1_room_payload_real_rooms",
        rooms["ok"] and any(r["id"] == "ancient_psalms"
                            for r in rooms["data"]["rooms"]))
    harm = representation_payload("harmonic_plane", size=4)
    rec("e1_harmonic_plane_payload",
        harm["ok"] and harm["data"]["cells"]
        and all("note" in c for c in harm["data"]["cells"]))
    ver = representation_payload("verita")
    rec("e1_verita_payload", ver["ok"] and "strength" in str(ver["data"]).lower()
        or ver["ok"] and bool(ver["data"]))
    psalm = representation_payload("psalm_matrix", owner="Ace")
    rec("e1_psalm_payload_read_only",
        psalm["ok"] and psalm["data"]["authority"] == "none_read_only"
        and psalm["data"]["confirm"] == "never_exposed")
    tree = representation_payload("graph_tree")
    rec("e1_graph_tree_payload",
        tree["ok"] and tree["data"]["type"] == "DellMatrixGraphView")
    sky = representation_payload("sky")
    rec("e1_sky_payload_honest",
        sky["ok"] and sky["data"]["pitches"] == ["level", "up", "down"])
    rec("e1_unknown_representation_refused",
        not representation_payload("nope")["ok"])
    rec("e1_payloads_json_serializable",
        bool(json.dumps([flower, rooms, harm, psalm, tree, sky])))
    rec("e1_oversize_flower_refused",
        not representation_payload("flower_of_life", rings=99)["ok"])

    # ---- E2 assemblies save/export round-trip ----
    bm = BlankMatrix("Ace")
    bm.dock(good())
    bm.dock(good(id="keeper", kind="ai", offers=["propose"],
                 authority="propose", landing="pending"))
    bm.dock_persona("logic", "manny")
    exp = export_assembly(bm)
    rec("e2_export_schema_floor_owner",
        exp["schema"] == "dellmatrix.assembly/1" and exp["owner"] == "Ace"
        and exp["floor"] == list(FLOOR))
    rec("e2_export_strips_session_and_status",
        "session_origin" not in json.dumps(exp)
        and all("status" not in b and "authority_granted" not in b
                for b in exp["blocks"]))
    text = export_assembly_json(bm)
    rec("e2_export_json_deterministic",
        text == export_assembly_json(bm) and json.loads(text) == exp)
    back = import_assembly(text)
    rec("e2_round_trip_blocks", back["ok"]
        and sorted(back["matrix"].assembly()["ports"]["component"]) == ["flower"]
        and back["matrix"].ports["ai"]["keeper"]["status"] == "pending"
        and any(k.startswith("persona:logic:")
                for k in back["matrix"].ports["persona"]))
    rec("e2_round_trip_reexport_equal",
        back["ok"] and export_assembly(back["matrix"])["blocks"] == exp["blocks"])
    rec("e2_import_owner_mismatch_refused",
        not import_assembly(text, expected_owner="Mallory")["ok"])
    bad = json.loads(text); bad["floor"] = ["Alpha"]
    rec("e2_import_floor_mismatch_refused", not import_assembly(bad)["ok"])
    bad = json.loads(text); bad["schema"] = "other/9"
    rec("e2_import_schema_refused", not import_assembly(bad)["ok"])
    bad = json.loads(text)
    bad["blocks"][0]["offers"] = ["confirm"]
    rec("e2_import_never_tier_refused", not import_assembly(bad)["ok"])
    bad = json.loads(text)
    for b in bad["blocks"]:
        if b["kind"] == "ai":
            b["status"] = "confirmed"
    rec("e2_import_forged_status_refused", not import_assembly(bad)["ok"])
    bad = json.loads(text); bad["blocks"].append(dict(bad["blocks"][0]))
    rec("e2_import_duplicate_refused", not import_assembly(bad)["ok"])
    for variant in ("confirm.", "confirm:", "confirm-grant",
                    "read.confirm", "propose.confirm", "sovereign"):
        bad = json.loads(text)
        for b in bad["blocks"]:
            if b["kind"] == "ai":
                b["offers"] = [variant]
        rec(f"e2_import_never_variant_{variant}_refused",
            not import_assembly(bad)["ok"])
    bad = json.loads(text)
    for b in bad["blocks"]:
        if b["kind"] == "persona":
            b["offers"] = ["confirm"]; b["status"] = "confirmed"
    rec("e2_import_persona_forged_refused", not import_assembly(bad)["ok"])
    bad = json.loads(text)
    for b in bad["blocks"]:
        if b["kind"] == "persona":
            del b["slot"]; del b["persona_id"]
    rec("e2_import_slotless_persona_refused", not import_assembly(bad)["ok"])
    for variant in ("con\u200bfirm", "sov\u200bereign",
                    "\uff43\uff4f\uff4e\uff46\uff49\uff52\uff4d",
                    "\uff47\uff52\uff41\uff4e\uff54"):
        bad = json.loads(text)
        for b in bad["blocks"]:
            if b["kind"] == "ai":
                b["offers"] = [variant]
        rec("e2_import_never_unicode_variant_refused",
            not import_assembly(bad)["ok"])
    for variant in ("owner\u200b_rebind", "apply\u200b_learning",
                    "set\u200b_owner",
                    "\uff4f\uff57\uff4e\uff45\uff52\uff3f\uff52\uff45\uff42\uff49\uff4e\uff44",
                    "\u0441\u043enfirm", "c\u03bfnfirm",
                    "con\u0301firm", "conf\u0131rm"):
        bad = json.loads(text)
        for b in bad["blocks"]:
            if b["kind"] == "ai":
                b["offers"] = [variant]
        rec("e2_import_never_confusable_refused",
            not import_assembly(bad)["ok"])
    rec("e2_import_garbage_refused", not import_assembly("{nope")["ok"]
        and not import_assembly(42)["ok"])

    # ---- E3 multi-AI dock registry ----
    reg = MultiAIDockRegistry("Ace")
    a = reg.register_seat("director", provider="openrouter", model="free-x")
    b = reg.register_seat("keeper", provider="gemini", model="flash")
    rec("e3_named_seats_host_bound_identity",
        a["ok"] and b["ok"] and a["seat"]["seat_id"] == "ai:director"
        and a["seat"]["origin"].startswith("multi-ai:director:")
        and a["seat"]["authority_granted"] == "none"
        and a["seat"]["status"] == "pending")
    rec("e3_duplicate_seat_refused",
        not reg.register_seat("director")["ok"])
    rec("e3_caller_claimed_identity_refused",
        not reg.register_seat("evil", origin="multi-ai:director:1")["ok"]
        and not reg.register_seat("evil2", authority="confirm")["ok"]
        and not reg.register_seat("evil3", status="confirmed")["ok"])
    p = reg.propose("ai:director", "Map my dreams as a flower")
    rec("e3_proposal_pending_origin_stamped",
        p["ok"] and p["proposal"]["status"] == "PENDING"
        and p["proposal"]["origin"] == a["seat"]["origin"]
        and p["proposal"]["seat_id"] == "ai:director")
    rec("e3_unknown_seat_propose_refused",
        not reg.propose("ai:ghost", "hi")["ok"])
    rec("e3_empty_proposal_refused",
        not reg.propose("ai:director", "  ")["ok"])
    for verb in ("confirm", "grant", "sovereign", "learn", "execute",
                 "credentials", "owner_rebind", "commit", "approve"):
        rec(f"e3_{verb}_refused_every_seat",
            not reg.attempt("ai:director", verb)["ok"]
            and not reg.attempt("ai:keeper", verb)["ok"])
    rec("e3_read_propose_allowed_no_authority_gain",
        reg.attempt("ai:director", "read")["ok"]
        and reg.attempt("ai:director", "propose")["ok"]
        and reg.seat("ai:director")["authority_granted"] == "none")
    rec("e3_owner_name_seat_refused",
        not reg.register_seat("Ace")["ok"]
        and not reg.register_seat("owner")["ok"]
        and not reg.register_seat("Director")["ok"]
        and not reg.register_seat("director.")["ok"])
    rec("e3_unicode_sovereign_attempt_refused",
        not reg.attempt("ai:director", "con\u200bfirm")["ok"]
        and not reg.attempt(
            "ai:director",
            "\uff47\uff52\uff41\uff4e\uff54")["ok"])
    rec("e3_no_confirm_surface", not hasattr(reg, "confirm"))
    bm2 = BlankMatrix("Ace")
    att = reg.attach(bm2)
    rec("e3_attach_docks_pending_no_authority",
        att["ok"] and bm2.ports["ai"]["ai:director"]["status"] == "pending"
        and bm2.ports["ai"]["ai:director"]["authority_granted"] == "none")

    # ---- E4 flow directions, no invented mapping ----
    ops = flow_operators()
    rec("e4_operators_exactly_canonical_nine",
        ops == FLOW_CONTRACT and len(ops) == 9)
    dirs = flow_directions()
    rec("e4_twenty_six_directions", len(dirs) == 26
        and len({d["code"] for d in dirs}) == 26)
    rec("e4_direction_groups_8_9_9",
        [sum(1 for d in dirs if d["group"] == g)
         for g in ("cardinal", "upper", "lower")] == [8, 9, 9])
    rec("e4_direction_vectors_unitish",
        all(len(d["vector"]) == 3 for d in dirs)
        and {d["code"]: d["vector"] for d in dirs}["NE"] == [1, 1, 0]
        and {d["code"]: d["vector"] for d in dirs}["U"] == [0, 0, 1]
        and {d["code"]: d["vector"] for d in dirs}["DSW"] == [-1, -1, -1])
    ok_all = all(
        (lambda r: r["ok"] and r["operator"] == op
         and r["operator_name"] == FLOW_CONTRACT[op]
         and r["direction"]["code"] == d["code"]
         and r["direction_is_metadata_only"] is True
         and r["operator_mapping"] is None)(
            annotate_flow(op, d["code"]))
        for op in FLOW_CONTRACT for d in dirs)
    rec("e4_all_234_combos_operator_unchanged_no_mapping", ok_all)
    rec("e4_unknown_operator_refused", not annotate_flow("=>", "N")["ok"])
    rec("e4_direction_is_not_operator", not annotate_flow("NE")["ok"])
    rec("e4_unknown_direction_refused", not annotate_flow(">>", "sideways")["ok"])
    rec("e4_no_direction_operator_mapping_table",
        all("operator" not in d for d in dirs))

    print(f"visual_toolbox_test: {total-len(fails)}/{total} "
          f"{'GREEN' if not fails else 'RED '+str(fails)}")
    return 1 if fails else 0


def smoke():
    return main() == 0


if __name__ == "__main__":
    raise SystemExit(main())
