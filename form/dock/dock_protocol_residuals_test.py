#!/usr/bin/env python3
"""Tranche 18 — dock protocol residuals (R01/R02/R10/R14, DOCK-11/12/14,
A15-08/09).

Failing-first rows for: MCP initialize negotiation never echoes an
unsupported protocolVersion (read + guest surfaces, one shared
negotiator); list pagination cursors refuse typed instead of being
silently ignored; MCP stdio lines are byte-bounded with the stream
resynchronized for the next message; execute chain text is
char-bounded before hash/parse; the A2A card never contradicts its
own skills (execute manifest vs peer card), names which skills are
invocable via A2A reception, and carries spec-shaped fields beside
the Mandellamatrix dialect fields; A2A task-id replay with different
text is an idempotency conflict, not a second proposal; one dock
refusal constructor (duplicate _refusal definitions combined, grant
message shape preserved); grant/latitude stores reject traversal
owners like every other dock store; malformed nested grant records
refuse state_unreadable instead of crashing; HTTP CLI can bind the
filesystem adapter and its honesty text matches the execute routes
that exist.

Isolated state only (tempfile under TMPDIR); no canonical form/state,
no live Nursery. Confirm/grant/learn stay never-tools throughout.
"""
from __future__ import annotations

import io
import json
import os
import sys
import tempfile

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

RESULTS = []


def _rec(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))


def _kind(out):
    return ((out or {}).get("refusal") or {}).get("kind")


def main():
    from form.dock.a2a import build_agent_card, receive_task
    from form.dock.grants import GRANTS_SCHEMA, GrantStore
    from form.dock.manifest import MAX_CHAIN_CHARS, build_manifest
    from form.dock.mcp_server import (MAX_STDIO_LINE_BYTES,
                                      PROTOCOL_VERSION,
                                      SUPPORTED_PROTOCOL_VERSIONS,
                                      ReadOnlyDock)
    from form.dock.psalm_latitude import LatitudeEnvelopeStore
    from form.dock.session import GuestDock

    tmp = tempfile.mkdtemp(prefix="t18_dock_")
    owner = "ace"

    # -- R01: initialize negotiation, never echo unchecked -------------
    dock = ReadOnlyDock(owner, tmp)
    for label, params in (
            ("known", {"protocolVersion": PROTOCOL_VERSION}),
            ("future", {"protocolVersion": "2099-01-01"}),
            ("garbage", {"protocolVersion": "garbage"}),
            ("int", {"protocolVersion": 123}),
            ("missing", {})):
        reply = dock.handle({"jsonrpc": "2.0", "id": 1,
                             "method": "initialize", "params": params})
        got = (reply.get("result") or {}).get("protocolVersion")
        _rec(f"mcp.initialize_negotiates_{label}",
             got in SUPPORTED_PROTOCOL_VERSIONS
             and got == PROTOCOL_VERSION, repr(got))
    reply = dock.handle({"id": 1, "method": "initialize",
                         "params": {"protocolVersion": "2099-01-01"}})
    caps = reply["result"]["capabilities"]
    _rec("mcp.capabilities_listchanged_false",
         caps.get("tools", {}).get("listChanged") is False
         and caps.get("resources", {}).get("listChanged") is False
         and caps.get("prompts", {}).get("listChanged") is False,
         repr(caps))
    guest = GuestDock(owner, "peer1", tmp)
    reply = guest.handle({"id": 2, "method": "initialize",
                          "params": {"protocolVersion": "garbage"}})
    _rec("mcp.guest_initialize_negotiates",
         reply["result"]["protocolVersion"] == PROTOCOL_VERSION,
         repr(reply["result"].get("protocolVersion")))
    _rec("mcp.guest_initialize_still_propose_tier",
         "PENDING" in reply["result"]["instructions"],
         reply["result"]["instructions"][:80])

    # -- R01: pagination cursor is not silently ignored ---------------
    for method in ("tools/list", "resources/list",
                   "resources/templates/list", "prompts/list"):
        bad = dock.handle({"id": 3, "method": method,
                           "params": {"cursor": "bogus"}})
        _rec(f"mcp.cursor_refused_{method}",
             (bad.get("error") or {}).get("code") == -32602, repr(bad)[:160])
        good = dock.handle({"id": 4, "method": method, "params": {}})
        _rec(f"mcp.no_cursor_ok_{method}", "result" in good,
             repr(good)[:120])

    # -- DOCK-14: stdio line bound + resync ----------------------------
    big = ('{"id":1,"method":"ping","params":{"x":"'
           + "A" * (MAX_STDIO_LINE_BYTES + 100) + '"}}\n')
    out = io.StringIO()
    dock.serve(io.StringIO(big + '{"id":2,"method":"ping"}\n'), out)
    lines = [json.loads(x) for x in out.getvalue().splitlines() if x]
    _rec("mcp.stdio_oversize_line_refused",
         len(lines) == 2
         and (lines[0].get("error") or {}).get("code") == -32600
         and "bound" in lines[0]["error"]["message"],
         repr(lines)[:200])
    _rec("mcp.stdio_resyncs_next_message",
         len(lines) == 2 and lines[1].get("id") == 2
         and lines[1].get("result") == {}, repr(lines)[:200])

    # -- DOCK-14: execute chain char bound before anything else -------
    from form.dock.execute import OwnerExecuteDock
    ex = OwnerExecuteDock(owner, owner, tmp, grant_id="grt_fake")
    over = ex.execute_chain("08[Note] " + "x" * MAX_CHAIN_CHARS)
    _rec("execute.chain_chars_bounded",
         _kind(over) == "bound_exceeded", repr(over)[:200])
    under = ex.execute_chain("08[Note]")
    _rec("execute.under_bound_unchanged_path",
         _kind(under) == "state_dir_unbindable", repr(under)[:200])

    # -- A15-09/R02: card never contradicts its skills -----------------
    man = build_manifest(owner, propose_exposed=True, guest="peer1")
    card = build_agent_card(man)
    _rec("a2a.peer_card_execution_not_offered",
         "execution are human-sovereign" in card["description"]
         or "execution is not offered" in card["description"],
         card["description"])
    _rec("a2a.peer_card_lifecycle_not_offered",
         card["task_lifecycle"]["working"].startswith("not offered")
         and card["task_lifecycle"]["completed"].startswith("not offered"),
         repr(card["task_lifecycle"]))
    invocable = [s["id"] for s in card["skills"]
                 if s.get("invocable_via_a2a")]
    _rec("a2a.only_propose_invocable_via_reception",
         invocable == ["dellmatrix_propose"], repr(invocable))
    _rec("a2a.skills_spec_shaped",
         all(s.get("name") and s.get("description")
             and isinstance(s.get("tags"), list) for s in card["skills"])
         and card.get("defaultInputModes") == ["text/plain"]
         and card.get("defaultOutputModes") == ["text/plain"]
         and "bearer" in (card.get("securitySchemes") or {}),
         repr(card["skills"][:1]))
    _rec("a2a.card_skills_parity_ids_tiers",
         [(s["id"], s["tier"]) for s in card["skills"]]
         == [(t["name"], t["tier"]) for t in man["tools_exposed"]],
         repr(card["skills"]))

    exec_man = dict(man)
    exec_man["tools_exposed"] = list(man["tools_exposed"]) + [
        {"name": "dellmatrix_execute_chain", "tier": "execute"},
        {"name": "dellmatrix_adapter_read_file", "tier": "read"}]
    ecard = build_agent_card(exec_man)
    _rec("a2a.execute_card_description_consistent",
         "execution is not offered" not in ecard["description"]
         and "circuits and are not offered"
         not in ecard["description"]
         and "owner" in ecard["description"].lower(),
         ecard["description"])
    _rec("a2a.execute_card_lifecycle_consistent",
         not ecard["task_lifecycle"]["working"].startswith("not offered")
         and "PENDING" in ecard["task_lifecycle"]["submitted"],
         repr(ecard["task_lifecycle"]))
    _rec("a2a.execute_card_scopes_consistent",
         "execute" in ecard["security"][0]["scopes"]
         and "execute" not in card["security"][0]["scopes"],
         repr(ecard["security"]))
    _rec("a2a.execute_skill_not_peer_invocable",
         [s["id"] for s in ecard["skills"] if s.get("invocable_via_a2a")]
         == ["dellmatrix_propose"], repr(ecard["skills"]))

    # -- R14: A2A task-id idempotency ----------------------------------
    g2 = GuestDock(owner, "peer2", tempfile.mkdtemp(prefix="t18_a2a_"))
    first = receive_task(g2, {"id": "t1", "message": {"text": "first"}})
    _rec("a2a.task_first_submitted",
         first.get("ok") and first.get("created") is True, repr(first)[:160])
    replay = receive_task(g2, {"id": "t1", "message": {"text": "first"}})
    _rec("a2a.task_exact_replay_suppressed",
         replay.get("ok") and replay.get("created") is False
         and replay.get("pid") == first.get("pid"), repr(replay)[:160])
    conflict = receive_task(
        g2, {"id": "t1", "message": {"text": "second different"}})
    _rec("a2a.task_id_conflict_refused",
         not conflict.get("ok")
         and _kind(conflict) == "idempotency_conflict"
         and conflict.get("task_state") == "rejected",
         repr(conflict)[:200])
    listed = g2.call_tool("dellmatrix_nursery_list", {})
    _rec("a2a.conflict_zero_mutation",
         len(listed.get("proposals", [])) == 1,
         repr(len(listed.get("proposals", []))))
    other = receive_task(g2, {"id": "t2", "message": {"text": "first"}})
    _rec("a2a.different_id_still_files",
         other.get("ok") and other.get("created") is True,
         repr(other)[:160])

    # -- R10: one refusal constructor ----------------------------------
    from form.dock import a2a as a2a_mod
    from form.dock import http_api as http_mod
    from form.dock import mcp_server as mcp_mod
    from form.dock import common as refusal_mod
    from form.dock import tokens as tokens_mod
    _rec("refusal.one_constructor",
         a2a_mod._refusal is refusal_mod.dock_refusal
         and http_mod._refusal is refusal_mod.dock_refusal
         and tokens_mod._refusal is refusal_mod.dock_refusal
         and mcp_mod._refusal is refusal_mod.dock_refusal, "")
    long_detail = "y" * 500
    for label, fn in (("a2a", a2a_mod._refusal),
                      ("http", http_mod._refusal)):
        out_r = fn("k", "r", detail=long_detail)
        _rec(f"refusal.detail_bound_disclosed_{label}",
             out_r["refusal"].get("detail_truncated") is True
             and out_r["refusal"].get("detail_original_chars") == 500,
             repr(out_r)[:160])
    from form.dock import grants as grants_mod
    gout = grants_mod._refusal("k", "msg", detail=long_detail)
    _rec("refusal.grant_message_shape_preserved",
         gout["refusal"].get("message") == "msg"
         and gout["refusal"].get("detail_truncated") is True,
         repr(gout)[:160])
    for mod_name in ("a2a", "http_api", "tokens", "mcp_server", "grants"):
        src = open(os.path.join(_ROOT, "form", "dock",
                                mod_name + ".py")).read()
        _rec(f"refusal.no_duplicate_def_{mod_name}",
             "\ndef _refusal(" not in src, "")

    # -- DOCK-12: traversal owners refuse in grant/latitude stores ----
    for label, cls in (("grants", GrantStore),
                       ("latitude", LatitudeEnvelopeStore)):
        for bad_owner in ("../escape", "a/b", "a..b", ""):
            try:
                cls(bad_owner, tmp)
                _rec(f"owner.{label}_rejects_{bad_owner!r}", False,
                     "accepted")
            except ValueError as exc:
                _rec(f"owner.{label}_rejects_{bad_owner!r}",
                     "owner" in str(exc), str(exc))
        _rec(f"owner.{label}_accepts_slug",
             cls("ace-1.x_y", tmp).owner == "ace-1.x_y")

    # -- DOCK-11: malformed nested grant records refuse typed ----------
    gdir = tempfile.mkdtemp(prefix="t18_grants_")
    gs = GrantStore(owner, gdir)
    with open(gs._path(), "w") as fh:
        json.dump({"schema": GRANTS_SCHEMA, "owner": owner,
                   "grants": {"g1": {"bogus": 1}, "g2": "junk"}}, fh)
    for label, call in (
            ("check", lambda: gs.check("g2", tool="execute_chain")),
            ("describe", lambda: gs.describe())):
        try:
            out_g = call()
            _rec(f"grants.nested_malformed_{label}",
                 _kind(out_g) == "state_unreadable", repr(out_g)[:160])
        except Exception as exc:  # crash is the defect
            _rec(f"grants.nested_malformed_{label}", False,
                 f"CRASH {type(exc).__name__}: {exc}")

    # -- A15-08: HTTP CLI adapter binding + honesty text ---------------
    import contextlib
    help_out = io.StringIO()
    try:
        with contextlib.redirect_stdout(help_out):
            http_mod.main(["--help"])
    except SystemExit:
        pass
    _rec("http.cli_fs_root_bindable",
         "--fs-root" in help_out.getvalue(), help_out.getvalue()[:200])
    _rec("http.docstring_execute_honest",
         "execute routes do not exist" not in (http_mod.__doc__ or "")
         and "/execute" in (http_mod.__doc__ or ""),
         (http_mod.__doc__ or "")[:200])

    failed = [r for r in RESULTS if not r[1]]
    for name, ok, detail in RESULTS:
        print(f"{'PASS' if ok else 'FAIL'} {name}"
              + (f" :: {detail}" if detail and not ok else ""))
    print(f"{len(RESULTS) - len(failed)}/{len(RESULTS)}")
    return 1 if failed else 0


def smoke():
    return main() == 0


if __name__ == "__main__":
    sys.exit(main())
