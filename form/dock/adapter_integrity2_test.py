#!/usr/bin/env python3
"""Tranche 20 — adapter integrity part 2 (A15-05 remainder).

Contracts pinned:
- Persisted adapter record is anchored to the host register act:
  editing config.root (or declaration+config bounds) in
  adapters_<owner>.json after registration refuses typed at call
  time and lists unavailable; the outside secret is never served.
  Recomputing the record's own integrity hash does not help: the
  anchor lives in the hash-chained receipt log, a second file.
- Adapter receipts are hash-chained (prev_hash/hash); editing a
  receipt row breaks chain verification visibly, and serving
  refuses until the host re-anchors by identical re-register.
- Legacy (pre-anchor) records refuse unanchored, never silently
  serve; identical host re-register re-anchors (migration path).
- dellmatrix_receipts surfaces adapter receipts + chain status.
- Receipt-append disk failure is a typed refusal everywhere
  (call/register/unregister/refusal paths), content withheld,
  and register/unregister leave no partial mutation.

Evidence class: INTEGRATION. Isolated temp root/state only.
Tamper-evidence, not tamper-proof: a writer who coherently
rewrites registry + receipt chain defeats unkeyed hashes; that
residual is stated in adapters.py, not hidden here.
"""
import hashlib
import json
import os
import shutil
import sys
import tempfile

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

RESULTS = []


def _rec(name, cond, detail=""):
    RESULTS.append((name, bool(cond), str(detail)[:260]))


def _kind(out):
    return (out.get("refusal") or {}).get("kind")


def _setup():
    base = tempfile.mkdtemp(prefix="t20-")
    root = os.path.join(base, "root")
    outside = os.path.join(base, "outside")
    state = os.path.join(base, "state")
    for d in (root, outside, state):
        os.makedirs(d)
    with open(os.path.join(root, "ok.txt"), "w") as fh:
        fh.write("OK-CONTENT")
    with open(os.path.join(outside, "secret.txt"), "w") as fh:
        fh.write("TAMPERED_ROOT_SECRET")
    return base, root, outside, state


def _registry_path(state, owner="ace"):
    return os.path.join(state, f"adapters_{owner}.json")


def _receipts_path(state, owner="ace"):
    return os.path.join(state, f"adapter_receipts_{owner}.jsonl")


def _edit_registry(state, fn, owner="ace"):
    path = _registry_path(state, owner)
    with open(path) as fh:
        data = json.load(fh)
    fn(data["adapters"]["filesystem.readonly"])
    with open(path, "w") as fh:
        json.dump(data, fh)
    return data


def main():
    from form.dock.adapters import AdapterRegistry
    from form.dock.manifest import canonical_json
    from form.dock.mcp_server import ReadOnlyDock

    # -- control: register, read, chained receipts, visibility ----
    base, root, outside, state = _setup()
    reg = AdapterRegistry("ace", state)
    out = reg.register_filesystem(root)
    _rec("control.register_ok", out.get("ok") is True, out)
    read = AdapterRegistry("ace", state).call(
        "filesystem.readonly", "read_file", {"path": "ok.txt"})
    _rec("control.read_ok", read.get("ok") is True
         and read.get("content") == "OK-CONTENT", read)
    rows = reg.receipts(limit=100)
    _rec("control.receipts_chained",
         rows.get("ok") is True
         and all("hash" in r and "prev_hash" in r
                 for r in rows["receipts"])
         and rows["receipts"][0]["prev_hash"] is None
         and rows["receipts"][1]["prev_hash"]
         == rows["receipts"][0]["hash"], rows)
    _rec("control.chain_verifies",
         (rows.get("chain") or {}).get("ok") is True, rows.get("chain"))
    dock = ReadOnlyDock("ace", state_dir=state)
    seen = dock.call_tool("dellmatrix_receipts", {"limit": 50})
    _rec("visibility.adapter_receipts_surfaced",
         seen.get("ok") is True
         and len(seen.get("adapter_receipts") or []) >= 2
         and (seen.get("adapter_chain") or {}).get("ok") is True,
         {k: seen.get(k) for k in
          ("ok", "state", "adapter_receipts_total", "adapter_chain")})

    # -- A15-05: persisted root tamper, single-file edit ----------
    _edit_registry(state, lambda rec: rec["config"].update(root=outside))
    r = AdapterRegistry("ace", state).call(
        "filesystem.readonly", "read_file", {"path": "secret.txt"})
    _rec("tamper.root_refused", r.get("ok") is not True
         and _kind(r) == "adapter_integrity_failed"
         and "TAMPERED" not in json.dumps(r), r)
    listed = AdapterRegistry("ace", state).list_adapters()
    row = (listed.get("adapters") or [{}])[0]
    _rec("tamper.listed_unavailable",
         row.get("live_driver") is False
         and "integrity" in str(row.get("status")), row)
    # Informed editor recomputes the record's own integrity hash.
    def _recompute(rec):
        payload = {"adapter_id": "filesystem.readonly",
                   "version": rec["declaration"]["version"],
                   "declaration": rec["declaration"],
                   "config": rec["config"]}
        rec["integrity"] = {"config_hash": hashlib.sha256(
            canonical_json(payload).encode()).hexdigest()}
    _edit_registry(state, _recompute)
    r = AdapterRegistry("ace", state).call(
        "filesystem.readonly", "read_file", {"path": "secret.txt"})
    _rec("tamper.recomputed_record_hash_still_refused",
         r.get("ok") is not True
         and _kind(r) == "adapter_integrity_failed"
         and "TAMPERED" not in json.dumps(r), r)
    # Host recovery: unregister (allowed on tampered record) +
    # fresh register of the real root serves again.
    un = AdapterRegistry("ace", state).unregister("filesystem.readonly")
    re_reg = AdapterRegistry("ace", state).register_filesystem(root)
    r = AdapterRegistry("ace", state).call(
        "filesystem.readonly", "read_file", {"path": "ok.txt"})
    _rec("tamper.host_recovery_unregister_register",
         un.get("ok") is True and re_reg.get("ok") is True
         and r.get("content") == "OK-CONTENT", (un, re_reg, r))
    shutil.rmtree(base, ignore_errors=True)

    # -- bounds widening in persisted record ----------------------
    base, root, outside, state = _setup()
    AdapterRegistry("ace", state).register_filesystem(root)
    def _widen(rec):
        rec["config"]["max_bytes"] = 10 ** 9
        for cap in rec["declaration"]["capabilities"]:
            if cap["name"] == "read_file":
                cap["bounds"]["max_payload_chars"] = 10 ** 9
    _edit_registry(state, _widen)
    r = AdapterRegistry("ace", state).call(
        "filesystem.readonly", "read_file", {"path": "ok.txt"})
    _rec("tamper.bounds_widen_refused",
         r.get("ok") is not True
         and _kind(r) == "adapter_integrity_failed", r)
    shutil.rmtree(base, ignore_errors=True)

    # -- receipt-row tamper breaks chain + serving ----------------
    base, root, outside, state = _setup()
    AdapterRegistry("ace", state).register_filesystem(root)
    AdapterRegistry("ace", state).call(
        "filesystem.readonly", "read_file", {"path": "ok.txt"})
    with open(_receipts_path(state)) as fh:
        lines = [json.loads(l) for l in fh if l.strip()]
    lines[0]["outcome"] = "forged_outcome"
    with open(_receipts_path(state), "w") as fh:
        for row in lines:
            fh.write(json.dumps(row, sort_keys=True) + "\n")
    rows = AdapterRegistry("ace", state).receipts(limit=100)
    _rec("chain.receipt_edit_detected",
         (rows.get("chain") or {}).get("ok") is False, rows.get("chain"))
    r = AdapterRegistry("ace", state).call(
        "filesystem.readonly", "read_file", {"path": "ok.txt"})
    _rec("chain.broken_chain_refuses_serving",
         r.get("ok") is not True
         and _kind(r) == "adapter_integrity_failed"
         and "OK-CONTENT" not in json.dumps(r), r)
    # Host identical re-register re-anchors; history break stays
    # visible in chain status, serving resumes.
    again = AdapterRegistry("ace", state).register_filesystem(root)
    r = AdapterRegistry("ace", state).call(
        "filesystem.readonly", "read_file", {"path": "ok.txt"})
    rows = AdapterRegistry("ace", state).receipts(limit=100)
    _rec("chain.host_reanchor_resumes_history_visible",
         again.get("ok") is True and r.get("content") == "OK-CONTENT"
         and (rows.get("chain") or {}).get("ok") is False,
         (again.get("ok"), r.get("ok"), rows.get("chain")))
    shutil.rmtree(base, ignore_errors=True)

    # -- legacy unanchored record: refuse, host re-register fixes -
    base, root, outside, state = _setup()
    AdapterRegistry("ace", state).register_filesystem(root)
    _edit_registry(state, lambda rec: rec.pop("integrity", None))
    with open(_receipts_path(state)) as fh:
        lines = [json.loads(l) for l in fh if l.strip()]
    for row in lines:
        for key in ("hash", "prev_hash", "config_hash"):
            row.pop(key, None)
    with open(_receipts_path(state), "w") as fh:
        for row in lines:
            fh.write(json.dumps(row, sort_keys=True) + "\n")
    r = AdapterRegistry("ace", state).call(
        "filesystem.readonly", "read_file", {"path": "ok.txt"})
    _rec("legacy.unanchored_refused",
         r.get("ok") is not True
         and _kind(r) == "adapter_integrity_failed", r)
    again = AdapterRegistry("ace", state).register_filesystem(root)
    r = AdapterRegistry("ace", state).call(
        "filesystem.readonly", "read_file", {"path": "ok.txt"})
    _rec("legacy.host_reregister_reanchors",
         again.get("ok") is True and r.get("content") == "OK-CONTENT",
         (again, r))
    shutil.rmtree(base, ignore_errors=True)

    # -- receipt-append disk failure: typed, no partial mutation --
    base, root, outside, state = _setup()
    os.makedirs(_receipts_path(state))  # directory where log belongs
    reg = AdapterRegistry("ace", state)
    try:
        r = reg.call("filesystem.readonly", "read_file",
                     {"path": "ok.txt"})
        _rec("disk.call_typed_refusal",
             r.get("ok") is not True
             and _kind(r) == "receipt_append_failed"
             and "OK-CONTENT" not in json.dumps(r), r)
    except Exception as exc:  # noqa: BLE001 - pinning no-raise
        _rec("disk.call_typed_refusal", False,
             f"raised {type(exc).__name__}: {exc}")
    try:
        r = reg.register_filesystem(root)
        _rec("disk.register_typed_no_partial",
             r.get("ok") is not True
             and _kind(r) == "receipt_append_failed"
             and not os.path.exists(_registry_path(state)), r)
    except Exception as exc:  # noqa: BLE001
        _rec("disk.register_typed_no_partial", False,
             f"raised {type(exc).__name__}: {exc} persisted="
             f"{os.path.exists(_registry_path(state))}")
    shutil.rmtree(base, ignore_errors=True)

    base, root, outside, state = _setup()
    AdapterRegistry("ace", state).register_filesystem(root)
    saved = _receipts_path(state) + ".saved"
    os.rename(_receipts_path(state), saved)
    os.makedirs(_receipts_path(state))
    try:
        r = AdapterRegistry("ace", state).call(
            "filesystem.readonly", "read_file", {"path": "ok.txt"})
        _rec("disk.serving_call_withholds_content",
             r.get("ok") is not True
             and _kind(r) == "receipt_append_failed"
             and "OK-CONTENT" not in json.dumps(r), r)
    except Exception as exc:  # noqa: BLE001
        _rec("disk.serving_call_withholds_content", False,
             f"raised {type(exc).__name__}: {exc}")
    try:
        r = AdapterRegistry("ace", state).unregister(
            "filesystem.readonly")
        still = AdapterRegistry("ace", state).list_adapters()
        _rec("disk.unregister_typed_no_partial",
             r.get("ok") is not True
             and _kind(r) == "receipt_append_failed"
             and len(still.get("adapters") or []) == 1, (r, still))
    except Exception as exc:  # noqa: BLE001
        _rec("disk.unregister_typed_no_partial", False,
             f"raised {type(exc).__name__}: {exc}")
    os.rmdir(_receipts_path(state))
    os.rename(saved, _receipts_path(state))
    r = AdapterRegistry("ace", state).call(
        "filesystem.readonly", "read_file", {"path": "ok.txt"})
    _rec("disk.recovery_after_restore",
         r.get("content") == "OK-CONTENT", r)
    shutil.rmtree(base, ignore_errors=True)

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
