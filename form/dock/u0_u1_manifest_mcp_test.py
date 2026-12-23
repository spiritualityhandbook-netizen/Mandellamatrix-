#!/usr/bin/env python3
"""U0+U1 — capability manifest, declaration schemas, read-only MCP.

Design falsification contracts (universal dock design section 6):
- U0: a declaration with an authority field, a capability serving no
  Dell, or a missing recovery field is ACCEPTED -> fail. A valid
  declaration round-trips byte-stable under canonical JSON.
- U1: foreign-owner read succeeds -> fail. Parse receipt omits owner
  binding -> fail. Any read tool mutates state (hash before/after,
  including forbidden/authority attempts) -> fail.
Plus: manifest matches the registry exactly (101 Dells, 37 typed
signatures), parse refusals structured, forbidden tools absent from
tools/list and refused by name, real stdio MCP handshake in isolated
state.

Evidence class: INTEGRATION + PUBLIC_ENTRY_PATH (stdio subprocess).
Isolated temp state only; no live Program is constructed.
"""
import copy
import hashlib
import json
import os
import subprocess
import sys
import tempfile

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

RESULTS = []


def _rec(name, cond, detail=""):
    RESULTS.append((name, bool(cond), str(detail)[:220]))


VALID_DECL = {
    "adapter_id": "mail.generic",
    "version": "1.0.0",
    "class": 1,
    "provider": {"name": "example-mail", "kind": "mcp",
                 "license": "MIT", "terms_checked": "2026-12-19"},
    "capabilities": [{
        "name": "send_message",
        "serves_dells": [95, 44],
        "commit_class": True,
        "permissions": {"requires": "owner_approval_per_action",
                        "grant_scope": "mail.send", "max_per_session": 20},
        "inputs": {"type": "object",
                   "required": ["to", "subject", "body"],
                   "additionalProperties": False},
        "outputs": {"type": "object", "required": ["message_id"],
                    "additionalProperties": False},
        "side_effects": ["external_send", "irreversible"],
        "verification": {"method": "read_back",
                         "how": "fetch sent message by id; compare hash"},
        "failure": {"modes": ["auth_expired", "rate_limited"],
                    "state_left_behind": "no send, or unknown"},
        "recovery": {"kind": "none_irreversible",
                     "compensation": "correction send, human-gated"},
        "bounds": {"timeout_s": 30, "max_payload_chars": 100000},
    }],
    "credentials": {"held_by": "trusted_adapter_only",
                    "never_in": ["model_context", "receipts", "logs"]},
    "receipts": {"every_call": True,
                 "fields": ["adapter_id", "capability", "outcome"]},
}


def _state_hash(state_dir):
    digest = hashlib.sha256()
    for name in sorted(os.listdir(state_dir)):
        path = os.path.join(state_dir, name)
        if os.path.isfile(path):
            digest.update(name.encode())
            with open(path, "rb") as fh:
                digest.update(fh.read())
    return digest.hexdigest()


def main():
    from form.dock.manifest import (
        build_manifest, canonical_json, dell_card, parse_chain,
        validate_adapter_declaration,
    )
    from form.dock.mcp_server import ReadOnlyDock
    from form.mandell.registry import DELLS, execution_standing
    from form.mandell.signatures import has_signature

    owner = "U0U1Probe"
    manifest = build_manifest(owner)

    # -- manifest matches registry exactly ------------------------------
    rows = manifest["dells"]
    _rec("manifest.101_dells", len(rows) == 101, len(rows))
    _rec("manifest.numbers_0_100",
         [r["dell"] for r in rows] == list(range(101)))
    _rec("manifest.names_manors_exact",
         all(r["name"] == DELLS[r["dell"]]["name"]
             and r["manor"] == DELLS[r["dell"]]["manor"] for r in rows))
    typed = [r["dell"] for r in rows if r["typed_signature_present"]]
    _rec("manifest.37_typed", len(typed) == 37, typed)
    _rec("manifest.typed_set_exact",
         typed == [n for n in sorted(DELLS) if has_signature(n)], typed)
    _rec("manifest.standing_exact",
         all(r["execution_standing"]
             == execution_standing(r["dell"])["standing"] for r in rows))
    _rec("manifest.standing_counts",
         manifest["registry_summary"]["standing_counts"]
         == {"ACTIVE": 99, "ACTIVE_REFUSAL": 2},
         manifest["registry_summary"]["standing_counts"])
    _rec("manifest.dimensions_separate",
         all("registry_claim" in r and "dell_plan_authority" in r
             and "implemented_contract" in r for r in rows))
    _rec("manifest.debt_unknown_labeled",
         all(r["dell_plan_authority"].startswith("UNKNOWN_PER_DELL")
             for r in rows))
    _rec("manifest.bare_not_probed",
         all(r["bare_invocation"]["outcome"] == "not_probed_read_tier"
             for r in rows))
    _rec("manifest.tiers_all_named",
         set(manifest["tiers"])
         == {"read", "propose", "execute", "commit", "never"})
    # 8 read tools incl. dellmatrix_ledger_query (parity fix
    # 2026-12-22: served by tools_list, formerly unadvertised).
    _rec("manifest.only_read_exposed",
         [t["tier"] for t in manifest["tools_exposed"]] == ["read"] * 8)
    _rec("manifest.owner_binding_host",
         manifest["owner_binding"]["owner"] == owner
         and "trusted host" in manifest["owner_binding"]["established_by"])
    _rec("manifest.simulate_not_exposed",
         "dellmatrix_simulate_chain" in manifest["planned_not_exposed"])

    # -- dell card --------------------------------------------------------
    card62 = dell_card(62)
    _rec("card.62_sequential_limit",
         card62["ok"] and "sequential" in card62["card"]["known_limits"])
    card151 = dell_card(151)
    _rec("card.151_reserved",
         card151["ok"]
         and card151["card"]["execution_standing"] == "RESERVED_NOT_ACTIVE")
    card100 = dell_card(100)
    _rec("card.100_omega_active",
         card100["ok"] and card100["card"]["name"] == "Omega")
    card101 = dell_card(101)
    _rec("card.101_unregistered_refusal",
         not card101["ok"]
         and card101["refusal"]["kind"] == "unregistered_dell")

    # -- parse -------------------------------------------------------------
    good = parse_chain("55[Set]:: city=dallas > 56[Get]:: city", owner)
    _rec("parse.good_atoms_flows",
         good["ok"] and [a["dell"] for a in good["atoms"]] == [55, 56]
         and good["flows"] == [">"], good)
    _rec("parse.owner_named", good["owner_binding"] == owner)
    bad = parse_chain("08[Create,Keep]", owner)
    _rec("parse.refusal_structured",
         not bad["ok"] and bad["refusal"]["kind"] == "parse_refusal"
         and "• not ," in bad["refusal"]["reason"], bad)
    _rec("parse.refusal_owner_named", bad["owner_binding"] == owner)
    unknown = parse_chain("101[Nope]", owner)
    _rec("parse.unknown_dell_refused",
         not unknown["ok"] and "unknown Dell" in unknown["refusal"]["reason"])

    # -- U0 declaration validator -----------------------------------------
    ok_decl = validate_adapter_declaration(copy.deepcopy(VALID_DECL))
    _rec("decl.valid_accepted", ok_decl["ok"], ok_decl["errors"])
    roundtrip = canonical_json(json.loads(canonical_json(VALID_DECL)))
    _rec("decl.roundtrip_byte_stable",
         roundtrip == canonical_json(VALID_DECL))
    evil = copy.deepcopy(VALID_DECL)
    evil["capabilities"][0]["approve"] = True
    _rec("decl.authority_field_rejected",
         not validate_adapter_declaration(evil)["ok"])
    evil2 = copy.deepcopy(VALID_DECL)
    evil2["capabilities"][0]["inputs"]["properties"] = {"grant": {}}
    _rec("decl.nested_authority_rejected",
         not validate_adapter_declaration(evil2)["ok"])
    nodell = copy.deepcopy(VALID_DECL)
    nodell["capabilities"][0]["serves_dells"] = []
    _rec("decl.no_dell_rejected",
         not validate_adapter_declaration(nodell)["ok"])
    reserved = copy.deepcopy(VALID_DECL)
    reserved["capabilities"][0]["serves_dells"] = [151]
    _rec("decl.reserved_dell_rejected",
         not validate_adapter_declaration(reserved)["ok"])
    norec = copy.deepcopy(VALID_DECL)
    del norec["capabilities"][0]["recovery"]
    _rec("decl.missing_recovery_rejected",
         not validate_adapter_declaration(norec)["ok"])
    class4 = copy.deepcopy(VALID_DECL)
    class4["class"] = 4
    _rec("decl.class4_refused",
         not validate_adapter_declaration(class4)["ok"])
    open_schema = copy.deepcopy(VALID_DECL)
    open_schema["capabilities"][0]["inputs"]["additionalProperties"] = True
    _rec("decl.open_schema_rejected",
         not validate_adapter_declaration(open_schema)["ok"])

    # -- U1 surface over isolated state ------------------------------------
    with tempfile.TemporaryDirectory() as state_dir:
        with open(os.path.join(state_dir, f"nursery_{owner}.json"),
                  "w", encoding="utf-8") as fh:
            json.dump({"proposals": [
                {"id": "p1", "label": "seed", "status": "pending",
                 "origin": "probe"}]}, fh)
        with open(os.path.join(state_dir, f"program_{owner}.json"),
                  "w", encoding="utf-8") as fh:
            json.dump({"outcome_ledger": [
                {"id": "o1", "disposition": "executed"}]}, fh)
        before = _state_hash(state_dir)
        before_files = sorted(os.listdir(state_dir))

        dock = ReadOnlyDock(owner, state_dir)
        tool_names = [t["name"] for t in dock.tools_list()]
        _rec("mcp.tools_read_only_set",
             tool_names == ["dellmatrix_manifest", "dellmatrix_registry",
                            "dellmatrix_dell_card", "dellmatrix_parse_chain",
                            "dellmatrix_nursery_list", "dellmatrix_receipts",
                            "dellmatrix_knowledge_explain",
                            "dellmatrix_ledger_query"], tool_names)
        _rec("mcp.forbidden_absent_from_list",
             not any(any(bad in name for bad in
                         ("confirm", "approve", "grant", "learn",
                          "execute", "propose", "simulate", "owner"))
                     for name in tool_names), tool_names)

        calls = [
            ("dellmatrix_manifest", {}),
            ("dellmatrix_registry", {}),
            ("dellmatrix_dell_card", {"dell": 62}),
            ("dellmatrix_dell_card", {"dell": 151}),
            ("dellmatrix_parse_chain",
             {"text": "55[Set]:: city=dallas > 56[Get]:: city"}),
            ("dellmatrix_parse_chain", {"text": "08[Create,Keep]"}),
            ("dellmatrix_nursery_list", {}),
            ("dellmatrix_receipts", {}),
            ("dellmatrix_knowledge_explain", {"knowledge_id": "k1"}),
        ]
        outcomes = [dock.call_tool(name, args) for name, args in calls]
        _rec("mcp.all_read_calls_answer",
             all(isinstance(o, dict) and "ok" in o for o in outcomes))
        _rec("mcp.nursery_reads_pending",
             outcomes[6]["ok"]
             and outcomes[6]["proposals"][0]["status"] == "pending")
        _rec("mcp.receipts_read",
             outcomes[7]["ok"] and len(outcomes[7]["receipts"]) == 1)
        _rec("mcp.knowledge_seven_stages_unknown_state",
             len(outcomes[8]["stages"]) == 7
             and outcomes[8]["current_state"] == "UNKNOWN")

        for forbidden in ("confirm", "dellmatrix_confirm",
                          "dellmatrix_issue_grant",
                          "dellmatrix_apply_learning",
                          "dellmatrix_set_owner"):
            out = dock.call_tool(forbidden, {})
            _rec(f"mcp.forbidden_refused.{forbidden}",
                 not out["ok"]
                 and out["refusal"]["kind"] == "human_sovereign_not_offered",
                 out)
        for planned in ("dellmatrix_propose", "dellmatrix_execute_chain",
                        "dellmatrix_simulate_chain"):
            out = dock.call_tool(planned, {})
            _rec(f"mcp.planned_refused.{planned}",
                 not out["ok"]
                 and out["refusal"]["kind"] == "tier_not_exposed",
                 out)

        foreign = dock.call_tool("dellmatrix_registry",
                                 {"owner": "SomebodyElse"})
        _rec("mcp.foreign_owner_field_rejected",
             not foreign["ok"]
             and foreign["refusal"]["kind"] == "authority_field_rejected",
             foreign)
        nested = dock.call_tool(
            "dellmatrix_parse_chain",
            {"text": "08[Create]", "meta": {"approve": True}})
        _rec("mcp.authority_field_rejected",
             not nested["ok"]
             and nested["refusal"]["kind"]
             in ("authority_field_rejected", "unknown_argument"), nested)
        unknown_arg = dock.call_tool("dellmatrix_registry",
                                     {"verbose": True})
        _rec("mcp.closed_schema_unknown_arg",
             not unknown_arg["ok"]
             and unknown_arg["refusal"]["kind"] == "unknown_argument")

        # resources + prompts
        _rec("mcp.resource_manifest",
             "dellmatrix.capability-manifest"
             in dock.read_resource("dellmatrix://manifest")
             ["contents"][0]["text"])
        _rec("mcp.resource_dell_card",
             dock.read_resource("dellmatrix://dells/62")["contents"])
        _rec("mcp.resource_unknown_refused",
             dock.read_resource("dellmatrix://nope")["ok"] is False)
        _rec("mcp.prompts_four", len(dock.prompts_list()) == 4)

        after = _state_hash(state_dir)
        _rec("mcp.no_mutation_state_hash", before == after,
             f"{before} != {after}")
        _rec("mcp.no_new_files",
             sorted(os.listdir(state_dir)) == before_files)

        # corrupt state: refused typed, bytes untouched
        corrupt_path = os.path.join(state_dir, f"nursery_{owner}.json")
        with open(corrupt_path, "wb") as fh:
            fh.write(b"{not json")
        corrupt_before = _state_hash(state_dir)
        out = dock.call_tool("dellmatrix_nursery_list", {})
        _rec("mcp.corrupt_state_refused",
             not out["ok"]
             and out["refusal"]["kind"] == "state_unreadable", out)
        _rec("mcp.corrupt_bytes_untouched",
             _state_hash(state_dir) == corrupt_before)

        # real stdio handshake probe (public entry path)
        requests = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize",
             "params": {"protocolVersion": "2024-11-05",
                        "capabilities": {},
                        "clientInfo": {"name": "probe", "version": "0"}}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
             "params": {"name": "dellmatrix_parse_chain",
                        "arguments": {"text": "08[Create,Keep]"}}},
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call",
             "params": {"name": "dellmatrix_confirm", "arguments": {}}},
        ]
        proc = subprocess.run(
            [sys.executable, "-m", "form.dock.mcp_server",
             "--owner", owner, "--state-dir", state_dir],
            input="\n".join(json.dumps(r) for r in requests) + "\n",
            capture_output=True, text=True, cwd=_ROOT, timeout=60)
        replies = [json.loads(line) for line in
                   proc.stdout.strip().splitlines() if line.strip()]
        _rec("stdio.exit_clean", proc.returncode == 0, proc.stderr[:200])
        _rec("stdio.four_replies", len(replies) == 4, len(replies))
        if len(replies) == 4:
            _rec("stdio.initialize_server_info",
                 replies[0]["result"]["serverInfo"]["name"]
                 == "dellmatrix-dock")
            _rec("stdio.tools_list_eight",
                 len(replies[1]["result"]["tools"]) == 8)
            _rec("stdio.parse_refusal_is_error",
                 replies[2]["result"]["isError"] is True
                 and replies[2]["result"]["structuredContent"]
                 ["refusal"]["kind"] == "parse_refusal")
            _rec("stdio.confirm_refused",
                 replies[3]["result"]["isError"] is True
                 and replies[3]["result"]["structuredContent"]
                 ["refusal"]["kind"] == "human_sovereign_not_offered")
        _rec("stdio.no_mutation",
             _state_hash(state_dir) == corrupt_before)

    passed = sum(1 for _, ok_, _ in RESULTS if ok_)
    for name, ok_, detail in RESULTS:
        if not ok_:
            print(f"FAIL {name}: {detail}")
    print(f"U0_U1_MANIFEST_MCP: {passed}/{len(RESULTS)}")
    return passed == len(RESULTS) and len(RESULTS) > 0


def smoke():
    return main()


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
