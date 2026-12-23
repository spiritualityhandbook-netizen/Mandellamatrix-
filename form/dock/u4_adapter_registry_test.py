#!/usr/bin/env python3
"""U4 — adapter registry + first Class-1 adapter falsification suite.

Design contracts (universal dock design section 6, U4):
- swapping adapter version silently widens permissions -> fail
- verification trusts app say-so (fake success accepted) -> fail
Plus: Class 4 refused at the registry, traversal/symlink/bounds
refusals with zero mutation, adapter reads receipted and version-
pinned, findings land PENDING only via the propose path (never
direct state), unregister unwind receipted with past receipts
readable, corrupt/foreign registry refused bytes-untouched, real
stdio flow with --fs-root.

Evidence class: INTEGRATION + PUBLIC_ENTRY_PATH (stdio subprocess).
Isolated temp root/state only.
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


def _hash_tree(path):
    digest = hashlib.sha256()
    for dirpath, dirnames, filenames in os.walk(path):
        dirnames.sort()
        for name in sorted(filenames):
            full = os.path.join(dirpath, name)
            digest.update(os.path.relpath(full, path).encode())
            if os.path.islink(full):
                digest.update(b"link:" + os.readlink(full).encode())
            else:
                with open(full, "rb") as fh:
                    digest.update(fh.read())
    return digest.hexdigest()


def _kind(out):
    return (out.get("refusal") or {}).get("kind")


def main():
    from form.dock.adapters import (
        AdapterRegistry, FilesystemReadOnlyAdapter,
        filesystem_declaration, widening_changes)
    from form.dock.manifest import validate_adapter_declaration
    from form.dock.mcp_server import ReadOnlyDock
    from form.dock.session import GuestDock

    owner, guest = "U4ProbeOwner", "guest-ai-1"
    root = tempfile.mkdtemp(prefix="u4-root-")
    outside = tempfile.mkdtemp(prefix="u4-outside-")
    state = tempfile.mkdtemp(prefix="u4-state-")
    os.makedirs(os.path.join(root, "docs"))
    with open(os.path.join(root, "note.txt"), "w") as fh:
        fh.write("hello dock\n")
    with open(os.path.join(root, "docs", "deep.txt"), "w") as fh:
        fh.write("deep finding\n")
    with open(os.path.join(root, "big.txt"), "w") as fh:
        fh.write("x" * 5000)
    with open(os.path.join(root, "binary.bin"), "wb") as fh:
        fh.write(b"\xff\xfe\x00\x01")
    with open(os.path.join(outside, "secret.txt"), "w") as fh:
        fh.write("outside\n")
    os.symlink(os.path.join(outside, "secret.txt"),
               os.path.join(root, "escape.txt"))
    os.symlink(outside, os.path.join(root, "escape_dir"))
    os.symlink(os.path.join(root, "note.txt"),
               os.path.join(root, "inside_link.txt"))

    # -- declaration passes the U0 validator; Class 4 refused ---------
    decl = filesystem_declaration(max_bytes=4096, max_entries=50)
    _rec("decl.validates", validate_adapter_declaration(decl)["ok"])
    _rec("decl.class1_readonly",
         decl["class"] == 1 and all(
             cap["side_effects"] == ["read_only"]
             and cap["permissions"]["requires"] == "read_only"
             and cap["recovery"]["kind"] == "none_needed_read_only"
             for cap in decl["capabilities"]))
    reg = AdapterRegistry(owner, state)
    class4 = copy.deepcopy(decl)
    class4["class"] = 4
    class4["adapter_id"] = "closed.app"
    out = reg.register(class4)
    _rec("registry.class4_refused",
         not out["ok"] and _kind(out) in (
             "declaration_rejected", "class_4_closed"), out)
    bad = copy.deepcopy(decl)
    bad["capabilities"][0]["serves_dells"] = []
    out = reg.register(bad)
    _rec("registry.invalid_decl_refused",
         not out["ok"] and _kind(out) == "declaration_rejected", out)
    _rec("registry.nothing_registered_yet",
         reg.list_adapters()["adapters"] == [])

    # -- register the filesystem adapter (host act) ---------------------
    out = reg.register_filesystem(root, max_bytes=4096, max_entries=50)
    _rec("registry.register_fs", out["ok"] and out["created"], out)
    _rec("registry.register_receipted",
         out["receipt"]["capability"] == "register"
         and out["receipt"]["version"] == "2.0.0")
    again = reg.register_filesystem(root, max_bytes=4096,
                                    max_entries=50)
    _rec("registry.idempotent",
         again["ok"] and again["created"] is False
         and again["disposition"] == "already_registered", again)
    listed = reg.list_adapters()["adapters"]
    _rec("registry.listed_no_root_published",
         len(listed) == 1
         and listed[0]["adapter_id"] == "filesystem.readonly"
         and root not in json.dumps(listed), listed)

    # -- adapter read: content, hash, verification, receipt -------------
    root_hash = _hash_tree(root)
    read = reg.call("filesystem.readonly", "read_file",
                    {"path": "note.txt"}, guest=guest,
                    session_id="sess1")
    expect = hashlib.sha256(b"hello dock\n").hexdigest()
    _rec("read.ok_content", read["ok"]
         and read["content"] == "hello dock\n", read)
    _rec("read.hash_verified", read["sha256"] == expect
         and read["verification"]["result"] == "hash_match")
    _rec("read.version_pinned_receipted",
         read["adapter_version"] == "2.0.0"
         and read["receipt"]["outcome"] == "ok"
         and read["receipt"]["guest_binding"] == guest
         and read["receipt"]["input_hash"])
    listing = reg.call("filesystem.readonly", "list_directory",
                       {"path": "."})
    names = {e["name"]: e for e in listing["entries"]}
    _rec("list.ok_symlink_marked_not_followed",
         listing["ok"] and names["escape.txt"]["kind"] == "symlink"
         and names["escape.txt"]["followed"] is False, listing)
    deep = reg.call("filesystem.readonly", "read_file",
                    {"path": "docs/deep.txt"})
    _rec("read.nested_ok", deep["ok"]
         and deep["content"] == "deep finding\n")

    # -- refusals: traversal / symlink / bounds, zero mutation ----------
    for label, path, kind in (
            ("traversal_parent", "../secret.txt",
             "path_traversal_refused"),
            ("traversal_nested", "docs/../../secret.txt",
             "path_traversal_refused"),
            ("absolute", "/etc/passwd", "path_traversal_refused"),
            ("symlink_escape_file", "escape.txt", "symlink_refused"),
            ("symlink_escape_dir", "escape_dir/secret.txt",
             "symlink_refused"),
            ("symlink_inside", "inside_link.txt", "symlink_refused"),
            ("oversize", "big.txt", "bound_exceeded"),
            ("binary", "binary.bin", "not_utf8"),
            ("missing", "nope.txt", "not_found"),
            ("directory_as_file", "docs", "not_regular_file")):
        out = reg.call("filesystem.readonly", "read_file",
                       {"path": path})
        _rec(f"refuse.{label}",
             not out["ok"] and _kind(out) == kind
             and "content" not in out, out)
        _rec(f"refuse.{label}_receipted",
             out["receipt"]["outcome"] == kind)
    _rec("refuse.root_zero_mutation", _hash_tree(root) == root_hash)
    undeclared = reg.call("filesystem.readonly", "write_file",
                          {"path": "note.txt"})
    _rec("refuse.undeclared_capability",
         not undeclared["ok"]
         and _kind(undeclared) == "capability_not_declared")

    # -- verification cannot be faked: racing second read withheld ------
    adapter = FilesystemReadOnlyAdapter(root, max_bytes=4096)
    real_read = adapter._read_bytes
    calls = {"n": 0}

    def racing(fd):
        calls["n"] += 1
        data = real_read(fd)
        return data if calls["n"] == 1 else data + b"tamper"

    adapter._read_bytes = racing
    out = adapter.read_file("note.txt")
    _rec("verify.fake_success_withheld",
         not out["ok"] and _kind(out) == "verification_failed"
         and "content" not in out, out)

    # -- attenuation-only versioning --------------------------------------
    narrower = reg.register_filesystem(root, max_bytes=1024,
                                       max_entries=50, version="1.1.0")
    _rec("attenuation.narrow_ok_no_grant",
         narrower["ok"] and narrower["widened"] == [], narrower)
    widen = reg.register_filesystem(root, max_bytes=8192,
                                    max_entries=50, version="1.2.0")
    _rec("attenuation.widen_refused",
         not widen["ok"] and _kind(widen) == "attenuation_violation"
         and widen["refusal"]["widened"], widen)
    _rec("attenuation.registry_unchanged_after_refusal",
         reg.list_adapters()["adapters"][0]["version"] == "1.1.0")
    wrong_grant = {"grant_id": "g1", "issued_by": "SomeoneElse",
                   "scope": "filesystem.readonly", "version": "1.2.0",
                   "reason": "widen bounds"}
    out = reg.register_filesystem(root, max_bytes=8192, max_entries=50,
                                  version="1.2.0",
                                  owner_grant=wrong_grant)
    _rec("attenuation.wrong_owner_grant_refused",
         not out["ok"] and _kind(out) == "attenuation_violation", out)
    grant = dict(wrong_grant, issued_by=owner)
    out = reg.register_filesystem(root, max_bytes=8192, max_entries=50,
                                  version="1.2.0", owner_grant=grant)
    _rec("attenuation.widen_with_owner_grant",
         out["ok"] and out["widened"]
         and "grant" in out["receipt"]["detail"], out)
    same_version = reg.register_filesystem(
        root, max_bytes=2048, max_entries=50, version="1.2.0")
    _rec("attenuation.same_version_change_refused",
         not same_version["ok"]
         and _kind(same_version) == "version_pinned", same_version)

    # widening dimensions beyond bounds, checked as pure comparison
    base_decl = filesystem_declaration(max_bytes=4096, max_entries=50)
    wider_decl = copy.deepcopy(base_decl)
    wider_decl["capabilities"][1]["side_effects"] = ["read_only",
                                                     "external_send"]
    _rec("widening.side_effects_seen",
         any("side_effects" in w for w in widening_changes(
             base_decl, wider_decl)))
    wider_decl = copy.deepcopy(base_decl)
    wider_decl["capabilities"][1]["permissions"]["requires"] = \
        "standing_rule"
    _rec("widening.permissions_seen",
         any("permissions" in w for w in widening_changes(
             base_decl, wider_decl)))
    wider_decl = copy.deepcopy(base_decl)
    extra = copy.deepcopy(base_decl["capabilities"][0])
    extra["name"] = "delete_file"
    wider_decl["capabilities"].append(extra)
    _rec("widening.capability_added_seen",
         any("capability added" in w for w in widening_changes(
             base_decl, wider_decl)))
    _rec("widening.identical_is_none",
         widening_changes(base_decl, copy.deepcopy(base_decl)) == [])

    # side-effecting first registration needs owner approval
    mail = copy.deepcopy(decl)
    mail["adapter_id"] = "mail.generic"
    mail["capabilities"] = [dict(
        decl["capabilities"][1], name="send_message",
        commit_class=True,
        permissions={"requires": "owner_approval_per_action"},
        side_effects=["external_send", "irreversible"])]
    out = reg.register(mail)
    _rec("registry.side_effecting_needs_owner_approval",
         not out["ok"]
         and _kind(out) == "registration_requires_owner_approval", out)

    # -- MCP read tier + propose path --------------------------------------
    dock = GuestDock(owner, guest, state, adapter_registry=reg)
    names = [t["name"] for t in dock.tools_list()]
    _rec("mcp.adapter_tools_present",
         all(n in names for n in (
             "dellmatrix_adapters",
             "dellmatrix_adapter_list_directory",
             "dellmatrix_adapter_read_file",
             "dellmatrix_adapter_propose_finding")), names)
    _rec("mcp.no_register_tool",
         not any("register" in n or "unregister" in n for n in names),
         names)
    manifest = dock.call_tool("dellmatrix_manifest", {})
    _rec("mcp.manifest_lists_adapter",
         [a["adapter_id"] for a in manifest["adapters_registered"]]
         == ["filesystem.readonly"]
         and any(t["name"] == "dellmatrix_adapter_read_file"
                 for t in manifest["tools_exposed"]))
    out = dock.call_tool("dellmatrix_adapter_read_file",
                         {"adapter_id": "filesystem.readonly",
                          "path": "note.txt", "owner": "Mallory"})
    _rec("mcp.authority_field_refused",
         not out["ok"] and _kind(out) == "authority_field_rejected",
         out)
    # snapshot nursery bytes only (adapter receipts legitimately grow)
    nursery_path = os.path.join(state, f"nursery_{owner}.json")
    finding = dock.call_tool(
        "dellmatrix_adapter_propose_finding",
        {"adapter_id": "filesystem.readonly", "path": "docs/deep.txt",
         "label": "deep finding", "reason": "adapter evidence"})
    _rec("propose.finding_pending",
         finding["ok"] and finding["created"] is True
         and finding["status"] == "pending"
         and finding["sha256"] == hashlib.sha256(
             b"deep finding\n").hexdigest(), finding)
    listed_nursery = dock.call_tool("dellmatrix_nursery_list", {})
    mine = [p for p in listed_nursery["proposals"]
            if p["id"] == finding["pid"]]
    _rec("propose.finding_in_nursery_pending_only",
         len(mine) == 1 and mine[0]["status"] == "pending"
         and "sha256=" in mine[0]["words"]
         and mine[0]["origin"].startswith(f"mcp:{guest}:"), mine)
    nursery_bytes_after_finding = open(nursery_path, "rb").read()
    bad_finding = dock.call_tool(
        "dellmatrix_adapter_propose_finding",
        {"adapter_id": "filesystem.readonly", "path": "../secret.txt",
         "label": "escape", "reason": "trying"})
    _rec("propose.traversal_files_nothing",
         not bad_finding["ok"]
         and _kind(bad_finding) == "path_traversal_refused"
         and open(nursery_path, "rb").read()
         == nursery_bytes_after_finding, bad_finding)
    confirm = dock.call_tool("dellmatrix_confirm", {"pid": finding["pid"]})
    _rec("propose.confirm_still_absent",
         not confirm["ok"]
         and _kind(confirm) == "human_sovereign_not_offered")
    unbound = ReadOnlyDock(owner, state)
    out = unbound.call_tool("dellmatrix_adapter_read_file",
                            {"adapter_id": "filesystem.readonly",
                             "path": "note.txt"})
    _rec("mcp.unbound_adapter_refused",
         not out["ok"] and _kind(out) == "tier_not_exposed_in_u4", out)
    _rec("mcp.unbound_tools_absent",
         "dellmatrix_adapter_read_file" not in
         [t["name"] for t in unbound.tools_list()])

    # undock unwind receipted; propose after undock refused
    undock = dock.call_tool("dellmatrix_undock", {})
    _rec("undock.receipted",
         undock["ok"] and undock["receipt"]["outcome"] == "undocked",
         undock)
    out = dock.call_tool(
        "dellmatrix_adapter_propose_finding",
        {"adapter_id": "filesystem.readonly", "path": "note.txt",
         "label": "late", "reason": "after undock"})
    _rec("undock.finding_refused",
         not out["ok"] and _kind(out) == "undocked", out)

    # -- unregister unwind ---------------------------------------------------
    receipts_before = len(reg.receipts()["receipts"])
    out = reg.unregister("filesystem.readonly", reason="test unwind")
    _rec("unregister.ok_receipted",
         out["ok"] and out["receipt"]["outcome"] == "unregistered",
         out)
    _rec("unregister.unlisted",
         reg.list_adapters()["adapters"] == [])
    out = reg.call("filesystem.readonly", "read_file",
                   {"path": "note.txt"})
    _rec("unregister.calls_refuse",
         not out["ok"] and _kind(out) == "adapter_not_registered", out)
    out = reg.unregister("filesystem.readonly")
    _rec("unregister.again_refused_typed",
         not out["ok"] and _kind(out) == "adapter_not_registered")
    receipts_after = reg.receipts()["receipts"]
    _rec("unregister.past_receipts_readable",
         len(receipts_after) > receipts_before
         and any(r["capability"] == "read_file"
                 and r["outcome"] == "ok" for r in receipts_after))


    # -- Tranche 4: confinement, binding, receipt-every-call ----------
    # (Dept 15 A15-01/02/04, Dept 11 DOCK-07/08/09)
    t4_root = tempfile.mkdtemp(prefix="u4-t4-root-")
    t4_out = tempfile.mkdtemp(prefix="u4-t4-out-")
    t4_state = tempfile.mkdtemp(prefix="u4-t4-state-")
    with open(os.path.join(t4_out, "secret.txt"), "w") as fh:
        fh.write("OUTSIDE_SECRET")
    os.link(os.path.join(t4_out, "secret.txt"),
            os.path.join(t4_root, "linked.txt"))
    # Claimed shapes (.env*, id_*, credentials*) plus the variants
    # the Checker/Keeper HOLD named: .envrc, id_rsa_backup,
    # .git-credentials, token/auth/private.key.txt/.aws-credentials.
    t4_denied = (".env", ".env.local", ".envrc", "prod.env",
                 "server.pem", "server.pem.bak", "id_rsa",
                 "id_rsa_backup", "credentials.json",
                 "my-credentials.json", ".git-credentials",
                 ".aws-credentials", "token.txt",
                 "access_token.json", "auth.json",
                 "private.key.txt", "private_key.txt",
                 "api-key.json", "secrets.yaml",
                 "client_secret.json", "password.txt")
    for name in t4_denied:
        with open(os.path.join(t4_root, name), "w") as fh:
            fh.write("credential material")
    # Allow side: plain secret.txt is the deliberate host-scoping
    # exception (argus_01_05 row02); keyword lookalikes that are
    # ordinary words stay readable (component-wise matching).
    for name in ("secret.txt", "authentication.md", "author.txt",
                 "tokenomics.md"):
        with open(os.path.join(t4_root, name), "w") as fh:
            fh.write("host scoped this in")
    os.makedirs(os.path.join(t4_root, ".ssh"))
    with open(os.path.join(t4_root, ".ssh", "config"), "w") as fh:
        fh.write("host x")
    with open(os.path.join(t4_root, "note.txt"), "w") as fh:
        fh.write("hello world hello")
    t4 = AdapterRegistry(owner, t4_state)
    _rec("t4.register_fs", t4.register_filesystem(t4_root)["ok"])
    out = t4.call("filesystem.readonly", "read_file",
                  {"path": "linked.txt"})
    _rec("t4.hardlink_refused",
         not out["ok"] and _kind(out) == "hardlink_refused"
         and "content" not in out
         and out["receipt"]["outcome"] == "hardlink_refused", out)
    for name in t4_denied + (".ssh/config",):
        out = t4.call("filesystem.readonly", "read_file",
                      {"path": name})
        _rec(f"t4.secret_denied.{name}",
             not out["ok"] and _kind(out) == "secret_file_refused"
             and "content" not in out, out)
    for name in ("secret.txt", "authentication.md", "author.txt",
                 "tokenomics.md"):
        out = t4.call("filesystem.readonly", "read_file",
                      {"path": name})
        _rec(f"t4.host_scoped_readable.{name}",
             out["ok"]
             and out["content"] == "host scoped this in", out)
    listing = t4.call("filesystem.readonly", "list_directory",
                      {"path": "."})
    listed_names = {e["name"]: e for e in listing["entries"]}
    _rec("t4.listing_withholds_credential_names",
         listing["ok"]
         and all(name not in listed_names for name in t4_denied)
         and ".ssh" not in listed_names
         and "secret.txt" in listed_names
         and listed_names["linked.txt"]["kind"] == "hardlink"
         and listed_names["linked.txt"]["followed"] is False,
         listing)
    try:
        FilesystemReadOnlyAdapter("/")
        root_refused = False
    except ValueError:
        root_refused = True
    _rec("t4.filesystem_root_refused", root_refused)
    try:
        AdapterRegistry("x/../../escape", t4_state)
        owner_refused = False
    except ValueError:
        owner_refused = True
    _rec("t4.owner_traversal_refused", owner_refused)

    # declaration/driver binding: a computer-use label must not
    # front the filesystem driver; declared bounds must equal
    # enforced bounds; declaration-only doors are not published.
    gui = filesystem_declaration(max_bytes=5, max_entries=5)
    gui["adapter_id"] = "computer.use"
    gui["class"] = 3
    gui["provider"] = {"name": "gui", "kind": "gui-profile",
                       "license": "x", "terms_checked": "2026-01-01"}
    fs_driver = FilesystemReadOnlyAdapter(
        t4_root, max_bytes=100000, max_entries=100)
    out = t4.register(gui, adapter=fs_driver)
    _rec("t4.computer_use_label_refused",
         not out["ok"]
         and _kind(out) == "declaration_driver_mismatch"
         and out["receipt"]["outcome"]
         == "declaration_driver_mismatch", out)
    out = t4.call("computer.use", "read_file", {"path": "note.txt"})
    _rec("t4.computer_use_serves_nothing",
         not out["ok"] and _kind(out) == "adapter_not_registered"
         and "content" not in out, out)
    loose = filesystem_declaration(max_bytes=5, max_entries=5,
                                   version="9.0.0")
    out = t4.register(loose, adapter=fs_driver)
    _rec("t4.declared_bound_must_equal_enforced",
         not out["ok"]
         and _kind(out) == "declaration_driver_mismatch", out)
    decl_only = copy.deepcopy(decl)
    decl_only["adapter_id"] = "mail.readonly"
    out = t4.register(decl_only)
    _rec("t4.declaration_only_refused",
         not out["ok"] and _kind(out) == "no_live_driver", out)
    _rec("t4.declaration_only_unpublished",
         [a["adapter_id"] for a in t4.list_adapters()["adapters"]]
         == ["filesystem.readonly"]
         and t4.list_adapters()["adapters"][0]["live_driver"] is True)

    # every call receipted, including refusals before dispatch
    before = len(t4.receipts(limit=10000)["receipts"])
    probes = [
        t4.call("nope", "read_file", {"path": "note.txt"}),
        t4.call("filesystem.readonly", "write_file",
                {"path": "note.txt"}),
        t4.call("filesystem.readonly", "read_file",
                {"path": "../secret.txt"}),
        t4.call("filesystem.readonly", "read_file", None),
        t4.call("filesystem.readonly", "list_directory",
                {"path": ""}),
        t4.unregister("never.registered"),
    ]
    after = len(t4.receipts(limit=10000)["receipts"])
    _rec("t4.every_call_receipted",
         after - before == len(probes)
         and all(not o["ok"] and o["receipt"]["outcome"]
                 == _kind(o) for o in probes),
         (before, after, probes))
    _rec("t4.empty_list_path_refused_not_root",
         _kind(probes[4]) == "invalid_argument", probes[4])
    _rec("t4.receipts_limit_validated",
         not t4.receipts(0)["ok"] and not t4.receipts(-1)["ok"]
         and t4.receipts(1)["ok"])

    # widening: verification/provider/receipts changes are widening
    swapped = copy.deepcopy(base_decl)
    swapped["capabilities"][1]["verification"]["method"] = \
        "app_say_so"
    _rec("t4.widening.verification_method_seen",
         any("verification.method" in w for w in widening_changes(
             base_decl, swapped)))
    swapped = copy.deepcopy(base_decl)
    swapped["provider"]["name"] = "someone else"
    swapped["receipts"]["fields"] = []
    changes = widening_changes(base_decl, swapped)
    _rec("t4.widening.provider_and_receipt_fields_seen",
         any("provider.name" in w for w in changes)
         and any("receipts.fields" in w for w in changes), changes)


    # persisted records that no longer bind are not servable doors
    t4b_state = tempfile.mkdtemp(prefix="u4-t4b-state-")
    t4b = AdapterRegistry(owner, t4b_state)
    t4b.register_filesystem(t4_root)
    reg_file = os.path.join(t4b_state, f"adapters_{owner}.json")
    data = json.load(open(reg_file))
    data["adapters"]["filesystem.readonly"]["config"]["max_bytes"] = \
        100000
    data["adapters"]["mail.readonly"] = {
        "declaration": decl_only, "config": {},
        "status": "registered"}
    json.dump(data, open(reg_file, "w"))
    fresh = AdapterRegistry(owner, t4b_state)
    out = fresh.call("filesystem.readonly", "read_file",
                     {"path": "note.txt"})
    _rec("t4.persisted_bound_tamper_refused_receipted",
         not out["ok"] and _kind(out) == "adapter_unavailable"
         and out["receipt"]["outcome"] == "adapter_unavailable"
         and "content" not in out, out)
    listed = {a["adapter_id"]: a
              for a in fresh.list_adapters()["adapters"]}
    _rec("t4.persisted_unbound_published_unavailable",
         listed["filesystem.readonly"]["live_driver"] is False
         and listed["mail.readonly"]["live_driver"] is False
         and listed["mail.readonly"]["status"]
         == "unavailable_no_live_driver", listed)
    out = fresh.call("mail.readonly", "read_file",
                     {"path": "note.txt"})
    _rec("t4.legacy_decl_only_call_refused_receipted",
         not out["ok"] and _kind(out) == "adapter_unavailable"
         and "receipt" in out, out)
    # FIFO refuses typed instead of blocking the read
    fifo = os.path.join(t4_root, "pipe")
    if not os.path.exists(fifo):
        os.mkfifo(fifo)
    out = t4.call("filesystem.readonly", "read_file",
                  {"path": "pipe"})
    _rec("t4.fifo_refused_not_blocking",
         not out["ok"] and _kind(out) == "not_regular_file", out)

    # -- corrupt / foreign registry fail-closed ------------------------------
    reg_path = os.path.join(state, f"adapters_{owner}.json")
    with open(reg_path, "wb") as fh:
        fh.write(b"{not json")
    corrupt_bytes = open(reg_path, "rb").read()
    out = reg.list_adapters()
    _rec("registry.corrupt_refused_untouched",
         not out["ok"] and _kind(out) == "state_unreadable"
         and open(reg_path, "rb").read() == corrupt_bytes, out)
    with open(reg_path, "w") as fh:
        json.dump({"schema": "dellmatrix.adapter-registry/1",
                   "owner": "ForeignOwner", "adapters": {}}, fh)
    out = reg.list_adapters()
    _rec("registry.foreign_owner_refused",
         not out["ok"] and _kind(out) == "owner_collision", out)

    # -- real stdio entry path ------------------------------------------------
    state2 = tempfile.mkdtemp(prefix="u4-state2-")
    proc = subprocess.run(
        [sys.executable, "-m", "form.dock.mcp_server",
         "--owner", owner, "--guest", guest, "--state-dir", state2,
         "--fs-root", root, "--fs-max-bytes", "4096"],
        input="\n".join(json.dumps(m) for m in [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize",
             "params": {"protocolVersion": "2024-11-05"}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
             "params": {"name": "dellmatrix_adapter_read_file",
                        "arguments": {
                            "adapter_id": "filesystem.readonly",
                            "path": "note.txt"}}},
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call",
             "params": {"name": "dellmatrix_adapter_propose_finding",
                        "arguments": {
                            "adapter_id": "filesystem.readonly",
                            "path": "note.txt", "label": "stdio finding",
                            "reason": "entry path proof"}}},
            {"jsonrpc": "2.0", "id": 5, "method": "tools/call",
             "params": {"name": "dellmatrix_confirm",
                        "arguments": {}}},
        ]) + "\n",
        capture_output=True, text=True, cwd=_ROOT, timeout=60)
    replies = {}
    for line in proc.stdout.splitlines():
        if line.strip():
            msg = json.loads(line)
            replies[msg.get("id")] = msg
    tool_names = [t["name"] for t in
                  replies.get(2, {}).get("result", {}).get("tools", [])]
    read_out = replies.get(3, {}).get("result", {}).get(
        "structuredContent", {})
    finding_out = replies.get(4, {}).get("result", {}).get(
        "structuredContent", {})
    confirm_out = replies.get(5, {}).get("result", {}).get(
        "structuredContent", {})
    _rec("stdio.tools_include_adapter",
         "dellmatrix_adapter_read_file" in tool_names
         and "dellmatrix_adapter_propose_finding" in tool_names,
         tool_names)
    _rec("stdio.read_ok", read_out.get("ok") is True
         and read_out.get("content") == "hello dock\n", read_out)
    _rec("stdio.finding_pending", finding_out.get("ok") is True
         and finding_out.get("status") == "pending", finding_out)
    _rec("stdio.confirm_refused",
         _kind(confirm_out) == "human_sovereign_not_offered",
         confirm_out)
    nursery2 = json.load(open(os.path.join(
        state2, f"nursery_{owner}.json")))
    proposals = [v for v in nursery2.values()
                 if isinstance(v, dict) and "status" in v]
    _rec("stdio.finding_durable_pending",
         any(p.get("status") == "pending"
             and "sha256=" in str(p.get("words", ""))
             for p in proposals), proposals)

    passed = sum(1 for _, ok, _ in RESULTS if ok)
    for name, ok, detail in RESULTS:
        print(f"{'PASS' if ok else 'FAIL'} {name}"
              + ("" if ok else f" :: {detail}"))
    print(f"{passed}/{len(RESULTS)}")
    return 0 if passed == len(RESULTS) else 1


def smoke():
    return main() == 0


if __name__ == "__main__":
    sys.exit(main())
