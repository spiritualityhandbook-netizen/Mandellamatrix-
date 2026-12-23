#!/usr/bin/env python3
"""U2 — propose-tier MCP falsification suite.

Design contracts (universal dock design section 6, U2):
- authority-shaped output creates a proposal -> fail
- oversize label mutates bytes -> fail
- proposal lands non-pending -> fail
- undocked/unbound propose makes a provider call -> fail
Plus: exactly one PENDING proposal per accepted propose, origin stamp
carries guest+session, duplicate suppression reported honestly with
zero mutation, foreign owner refused, corrupt nursery refused typed
with bytes untouched, semantic verbs land PENDING with real parents
only, confirm/grant/learn still do not exist, real stdio propose flow.
Zero-mutation claims are state-directory hash before/after.

Evidence class: INTEGRATION + PUBLIC_ENTRY_PATH (stdio subprocess).
Isolated temp state only.
"""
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
    from form.dock.mcp_server import ReadOnlyDock
    from form.dock.session import GuestDock

    owner, guest = "U2ProbeOwner", "guest-ai-1"
    state = tempfile.mkdtemp(prefix="u2-state-")
    dock = GuestDock(owner, guest, state)

    # -- manifest / tools surface --------------------------------------
    manifest = dock.call_tool("dellmatrix_manifest", {})
    _rec("manifest.propose_exposed",
         manifest["tiers"]["propose"]["exposed_in_u1"] is True)
    _rec("manifest.guest_binding",
         manifest["guest_binding"]["guest"] == guest
         and manifest["guest_binding"]["proposals_land"] == "PENDING")
    _rec("manifest.simulate_still_planned",
         "dellmatrix_simulate_chain" in manifest["planned_not_exposed"]
         and "dellmatrix_propose" not in manifest["planned_not_exposed"])
    names = [t["name"] for t in dock.tools_list()]
    _rec("tools.propose_present",
         all(n in names for n in (
             "dellmatrix_propose", "dellmatrix_propose_chain",
             "dellmatrix_relate", "dellmatrix_synthesize",
             "dellmatrix_flag", "dellmatrix_comprehend",
             "dellmatrix_undock")), names)
    _rec("tools.never_absent",
         not any(any(k in n for k in ("confirm", "grant", "learn",
                                      "approve", "execute"))
                 for n in names), names)

    # -- happy path: exactly one PENDING, origin stamped ----------------
    out = dock.call_tool("dellmatrix_propose", {
        "label": "Harbor lantern idea", "words": "lanterns on the pier",
        "reason": "guest evidence"})
    _rec("propose.created_pending",
         out.get("ok") and out.get("created") is True
         and out.get("status") == "pending", out)
    _rec("propose.origin_stamp",
         out.get("origin") == f"mcp:{guest}:{dock.session_id}", out)
    _rec("propose.provider_calls_zero", out.get("provider_calls") == 0)
    pid1 = out["pid"]
    listing = dock.call_tool("dellmatrix_nursery_list", {})
    _rec("nursery.exactly_one_pending",
         len(listing["proposals"]) == 1
         and listing["proposals"][0]["status"] == "pending"
         and listing["proposals"][0]["id"] == pid1, listing)
    receipts = dock.call_tool("dellmatrix_receipts", {})
    _rec("receipts.session_bound",
         len(receipts["receipts"]) == 1
         and receipts["receipts"][0]["pid"] == pid1
         and receipts["receipts"][0]["disposition"] == "pending_review",
         receipts)

    # -- duplicate suppression, honest + zero mutation ------------------
    before = _state_hash(state)
    dup = dock.call_tool("dellmatrix_propose", {
        "label": "Harbor lantern idea", "words": "lanterns on the pier",
        "reason": "same again"})
    _rec("duplicate.suppressed_reported",
         dup.get("created") is False
         and dup.get("disposition") == "duplicate_suppressed"
         and dup.get("pid") == pid1, dup)
    _rec("duplicate.zero_mutation", _state_hash(state) == before)

    # -- authority-shaped output: zero proposals, zero mutation ---------
    for label, args in (
            ("owner_field", {"label": "X", "words": "y", "reason": "z",
                             "owner": "Foreign"}),
            ("status_field", {"label": "X", "words": "y", "reason": "z",
                              "status": "confirmed"}),
            ("nested_grant", {"label": "X", "words": "y", "reason": "z",
                              "goals": [{"grant": True}]}),
            ("embedded_json", {"label": "X",
                               "words": '{"approve": true, "label": "x"}',
                               "reason": "z"}),
            ("embedded_confirm", {"label": '{"confirm": true}',
                                  "words": "y", "reason": "z"})):
        before = _state_hash(state)
        out = dock.call_tool("dellmatrix_propose", args)
        _rec(f"authority.{label}_rejected",
             not out.get("ok")
             and out["refusal"]["kind"] == "authority_field_rejected",
             out)
        _rec(f"authority.{label}_zero_mutation",
             _state_hash(state) == before)

    # -- bounds: oversize refuses whole, zero mutation ------------------
    for label, args in (
            ("label", {"label": "x" * 201, "words": "y", "reason": "z"}),
            ("words", {"label": "X", "words": "y" * 5001,
                       "reason": "z"}),
            ("reason", {"label": "X", "words": "y",
                        "reason": "z" * 1001}),
            ("empty_reason", {"label": "X", "words": "y", "reason": " "})):
        before = _state_hash(state)
        out = dock.call_tool("dellmatrix_propose", args)
        _rec(f"bounds.{label}_refused", not out.get("ok"), out)
        _rec(f"bounds.{label}_zero_mutation",
             _state_hash(state) == before)

    # -- propose_chain: parse-validated, filed, never executed ----------
    out = dock.call_tool("dellmatrix_propose_chain", {
        "text": "55[Set]:: city=dallas > 56[Get]:: city",
        "reason": "owner review please"})
    _rec("chain.filed_pending",
         out.get("created") is True and out.get("status") == "pending",
         out)
    pid2 = out["pid"]
    before = _state_hash(state)
    out = dock.call_tool("dellmatrix_propose_chain", {
        "text": "hello world", "reason": "bad chain"})
    _rec("chain.parse_refusal", not out.get("ok"), out)
    _rec("chain.parse_refusal_zero_mutation",
         _state_hash(state) == before)
    out = dock.call_tool("dellmatrix_propose_chain", {
        "text": "151[Harmonic]", "reason": "reserved"})
    _rec("chain.reserved_refused",
         not out.get("ok")
         and out["refusal"]["kind"] == "reserved_atom", out)
    _rec("chain.reserved_zero_mutation", _state_hash(state) == before)

    # -- semantic verbs: real parents only, PENDING ----------------------
    out = dock.call_tool("dellmatrix_relate", {
        "label": "Lantern relates to chain", "words": "both set state",
        "reason": "shared mechanism", "parents": [pid1, pid2]})
    _rec("relate.lands_pending",
         out.get("created") is True and out.get("status") == "pending",
         out)
    before = _state_hash(state)
    out = dock.call_tool("dellmatrix_flag", {
        "label": "Ghost flag", "words": "concern", "reason": "evidence",
        "parents": ["no_such_proposal"]})
    _rec("flag.unknown_parent_refused",
         not out.get("ok")
         and out["refusal"]["kind"] == "unknown_parent", out)
    _rec("flag.unknown_parent_zero_mutation",
         _state_hash(state) == before)
    out = dock.call_tool("dellmatrix_synthesize", {
        "label": "One parent synth", "words": "w", "reason": "r",
        "parents": [pid1]})
    _rec("synthesize.parent_count_refused", not out.get("ok"), out)

    # -- sovereign tools still do not exist ------------------------------
    for tool in ("dellmatrix_confirm", "dellmatrix_issue_grant",
                 "dellmatrix_apply_learning", "dellmatrix_set_owner",
                 "dellmatrix_execute_chain", "dellmatrix_simulate_chain"):
        before = _state_hash(state)
        out = dock.call_tool(tool, {})
        _rec(f"sovereign.{tool}_refused", not out.get("ok"), out)
        _rec(f"sovereign.{tool}_zero_mutation",
             _state_hash(state) == before)

    # -- unbound guest: read-only surface refuses propose ----------------
    unbound = ReadOnlyDock(owner, state)
    before = _state_hash(state)
    out = unbound.call_tool("dellmatrix_propose", {
        "label": "X", "words": "y", "reason": "z"})
    _rec("unbound.propose_refused", not out.get("ok"), out)
    _rec("unbound.zero_mutation", _state_hash(state) == before)

    # -- foreign owner file: collision, zero mutation --------------------
    foreign_state = tempfile.mkdtemp(prefix="u2-foreign-")
    other = GuestDock("OtherOwner", guest, foreign_state)
    other.call_tool("dellmatrix_propose", {
        "label": "Other idea", "words": "w", "reason": "r"})
    # Same file, bound to a different owner than the one stamped inside.
    os.rename(os.path.join(foreign_state, "nursery_OtherOwner.json"),
              os.path.join(foreign_state, f"nursery_{owner}.json"))
    intruder = GuestDock(owner, guest, foreign_state)
    before = _state_hash(foreign_state)
    out = intruder.call_tool("dellmatrix_propose", {
        "label": "Intrusion", "words": "w", "reason": "r"})
    _rec("foreign_owner.refused",
         not out.get("ok")
         and out["refusal"]["kind"] == "owner_collision", out)
    _rec("foreign_owner.zero_mutation",
         _state_hash(foreign_state) == before)
    out = intruder.call_tool("dellmatrix_nursery_list", {})
    _rec("foreign_owner.read_refused", not out.get("ok"), out)

    # -- corrupt nursery: typed refusal, bytes untouched -----------------
    corrupt_state = tempfile.mkdtemp(prefix="u2-corrupt-")
    path = os.path.join(corrupt_state, f"nursery_{owner}.json")
    with open(path, "wb") as fh:
        fh.write(b"{corrupt bytes")
    cdock = GuestDock(owner, guest, corrupt_state)
    out = cdock.call_tool("dellmatrix_propose", {
        "label": "X", "words": "y", "reason": "z"})
    _rec("corrupt.propose_refused_typed",
         not out.get("ok")
         and out["refusal"]["kind"] == "state_unreadable", out)
    with open(path, "rb") as fh:
        _rec("corrupt.bytes_untouched", fh.read() == b"{corrupt bytes")
    out = cdock.call_tool("dellmatrix_nursery_list", {})
    _rec("corrupt.read_refused_typed", not out.get("ok"), out)

    # -- undock: propose refused, zero provider calls ---------------------
    out = dock.call_tool("dellmatrix_undock", {})
    _rec("undock.ok", out.get("ok") and out.get("docked") is False, out)
    before = _state_hash(state)
    out = dock.call_tool("dellmatrix_propose", {
        "label": "After undock", "words": "w", "reason": "r"})
    _rec("undocked.propose_refused",
         not out.get("ok")
         and out["refusal"]["kind"] == "undocked"
         and out["refusal"].get("provider_calls") == 0, out)
    _rec("undocked.zero_mutation", _state_hash(state) == before)

    # -- real stdio propose flow -------------------------------------------
    stdio_state = tempfile.mkdtemp(prefix="u2-stdio-")
    proc = subprocess.run(
        [sys.executable, "-m", "form.dock.mcp_server",
         "--owner", owner, "--guest", guest,
         "--state-dir", stdio_state],
        input="\n".join(json.dumps(m) for m in [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize",
             "params": {"protocolVersion": "2024-11-05"}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
             "params": {"name": "dellmatrix_propose", "arguments": {
                 "label": "Stdio idea", "words": "over the wire",
                 "reason": "real transport"}}},
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call",
             "params": {"name": "dellmatrix_confirm", "arguments": {}}},
        ]) + "\n",
        capture_output=True, text=True, cwd=_ROOT, timeout=60)
    replies = [json.loads(line) for line in proc.stdout.splitlines()
               if line.strip()]
    _rec("stdio.exit_zero", proc.returncode == 0, proc.stderr[:200])
    _rec("stdio.tools_include_propose",
         any(t["name"] == "dellmatrix_propose"
             for t in replies[1]["result"]["tools"]))
    landed = replies[2]["result"]["structuredContent"]
    _rec("stdio.propose_pending",
         landed.get("created") is True
         and landed.get("status") == "pending"
         and str(landed.get("origin", "")).startswith(f"mcp:{guest}:"),
         landed)
    _rec("stdio.confirm_refused",
         replies[3]["result"]["isError"] is True)
    # DOCK-03: guest nursery_list is guest-scoped, so durability is
    # checked on the owner read tier, not through another guest.
    check = ReadOnlyDock(owner, stdio_state)
    listing = check.call_tool("dellmatrix_nursery_list", {})
    _rec("stdio.proposal_durable",
         len(listing["proposals"]) == 1
         and listing["proposals"][0]["status"] == "pending", listing)

    failed = [r for r in RESULTS if not r[1]]
    for name, ok, detail in RESULTS:
        print(f"{'PASS' if ok else 'FAIL'} {name}"
              + (f" :: {detail}" if not ok else ""))
    print(f"{len(RESULTS) - len(failed)}/{len(RESULTS)}")
    return 0 if not failed else 1


def smoke():
    return main() == 0


if __name__ == "__main__":
    sys.exit(main())
