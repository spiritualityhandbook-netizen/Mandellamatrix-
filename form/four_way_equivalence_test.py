#!/usr/bin/env python3
"""72-60 — Four-way equivalence: Python API / GUI-API / REPL / Python.

Register row 72-60: identical executable semantics across all four
surfaces for a representative program set. Prior evidence proved
GUI/API through public paths (gui_api_test); the register's named
remaining gap was the REPL leg. Grounding + probe:
hidden_files/72-60_ground.md, 72-60_probe.py (main 16c50bf).

RESCOPED 2026-12-22 (execute-door closure): Studio execution is
proposal-only — plain English lands PENDING, RUN PROPOSAL runs by
landed pid, allowlist + non-sovereign only. The four-way claim is
therefore honestly narrower: equivalence holds for the
English-expressible allowlisted subset (Create/Set/Get/Set>>Set);
sovereign (37 Nurture, labelled and bare) and reserved (151)
seeds are NOT Studio-executable — the GUI leg must refuse them
403 proposal-only with zero mutation while Python/REPL still run
them. That divergence is pinned here, not papered over. Snapshot
equivalence likewise excludes nursery_pending on the GUI leg:
landed proposals stay PENDING after running (4 pending), and
the refused reserved chain's Create (EqBeta) exists only on the
Python/REPL legs — both divergences pinned exactly.

Contract under test (like-for-like law from the grounding):
- Receipts are compared Python vs GUI/API directly for the
  allowlisted subset (normalized: ok, error, any_skipped,
  per-atom dell/ok/skipped); refused GUI legs compare as typed
  403 + zero mutation.
- The REPL leg (literal `python3 -m form.repl` subprocess,
  REAL_USER_PATH) is compared on (a) stdout-visible per-seed
  effects and (b) the final snapshot AFTER save+reload against
  the Python/GUI legs ALSO put through save+reload — never
  in-memory vs reloaded. last_result is excluded from the
  reloaded comparison: probe2 proved it is non-persistent through
  save/load on ALL surfaces (a common save/load property, not a
  surface divergence).

Representative seeds (same set as the probe): Create, Set, Get,
labelled Nurture, bare Nurture (failure honesty), a Create >>
reserved-151 chain (skipped honesty), and a Set >> Set chain
(state accumulation). GUI English equivalents exist only for
indices 0,1,2,6 (ENGLISH_FOR below).

Run: python3 -m form.four_way_equivalence_test
"""

import glob
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import urllib.error
import urllib.request
import uuid
from http.server import ThreadingHTTPServer

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import gui.server as studio
from form.mandell.executor import execute_seed
from form.open import open_program
from form.persist import _STATE_DIR, _safe_owner, load as persist_load

RESULTS = []
_CLEANUP_ERRORS = []
RUN = uuid.uuid4().hex[:8]
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

# Studio-executable subset: seed index -> plain English that
# compiles to the same chain and lands through /api/english.
ENGLISH_FOR = {
    0: "create EqAlpha",
    1: "set tempo to 120",
    2: "what is tempo?",
    6: "set mode to probe and then set tempo to 99",
}

SEEDS = [
    "08[Create] :: EqAlpha",
    "55[Set] :: tempo=120",
    "56[Get] :: tempo",
    "37[Nurture] :: EqIdeaOne",
    "37[Nurture]",
    "08[Create] :: EqBeta >> 151[Harmonic] :: x",
    "55[Set] :: mode=probe >> 55[Set] :: tempo=99",
]


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print(f"{'PASS' if ok else 'FAIL'} {name} {detail}")


def cleanup(owner):
    safe = _safe_owner(owner)
    state = _STATE_DIR
    if not os.path.isdir(state):
        return
    for name in os.listdir(state):
        if safe in name:
            p = os.path.join(state, name)
            try:
                shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
            except OSError as e:
                _CLEANUP_ERRORS.append(f"{p}: {e}")


def snap_core(program):
    s = studio._state_snapshot(program)
    return {
        "store": s.get("store"),
        "nursery_pending": program.nursery.summary().get("pending"),
        "plane_labels": sorted(n.get("label") for n in program.nodes_payload()),
    }


def norm(result):
    atoms = [(r.get("dell"), r.get("ok"), r.get("skipped"))
             for r in (result.get("atom_results") or [])]
    return {"ok": result.get("ok"), "error": result.get("error"),
            "any_skipped": result.get("any_skipped"), "atoms": atoms}


_TOKEN = None


def req(base, method, path, body=None):
    global _TOKEN
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json"} if data else {}
    if method == "POST":
        if _TOKEN is None:
            page = urllib.request.urlopen(base + "/", timeout=30).read().decode()
            _TOKEN = re.search(r'name="studio-token"\s+content="([^"]+)"', page).group(1)
        headers["X-Studio-Token"] = _TOKEN
    r = urllib.request.Request(base + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(r, timeout=30) as res:
            return res.status, json.loads(res.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode())


def main():
    # Studio identity is a registered principal handle now (typed
    # 'owner' is retired); register the GUI leg's principal first.
    from form.principals import Registry, RegistryError
    owners = {"py": f"eq60py{RUN}", "gui": f"eq60gui{RUN}",
              "repl": f"eq60repl{RUN}"}
    for handle in owners.values():
        try:
            Registry().signup(handle, f"Eq60 {handle}")
        except RegistryError:
            pass  # already registered by an earlier run in this copy
    for o in owners.values():
        cleanup(o)
    try:
        # --- Python leg ---
        prog_py = open_program(owners["py"])
        receipts_py = [norm(execute_seed(prog_py, s)) for s in SEEDS]
        snap_py_mem = snap_core(prog_py)

        # --- GUI/API leg (real Studio HTTP) ---
        server = ThreadingHTTPServer(("127.0.0.1", 0), studio._Handler)
        base = "http://127.0.0.1:%d" % server.server_address[1]
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            receipts_gui = []
            refusals_gui = {}
            for i, s_ in enumerate(SEEDS):
                if i in ENGLISH_FOR:
                    _, landed = req(base, "POST", "/api/english",
                                    {"english": ENGLISH_FOR[i],
                                     "principal": owners["gui"]})
                    if not landed.get("seed") or not (
                            landed.get("nursery") or {}).get("pid"):
                        # Root-cause note (Wave1-tests): this used to
                        # KeyError 'seed' when /api/english 500'd
                        # (excluded form.census_standdown broke the
                        # Studio import chain). Record the server's
                        # actual error as a failed check instead.
                        check(f"A0.english_lands_seed_{i}", False,
                              f"landed={landed!r}")
                        receipts_gui.append(None)
                        continue
                    _, payload = req(base, "POST", "/api/execute", {
                        "seed": landed["seed"],
                        "pid": landed["nursery"]["pid"],
                        "principal": owners["gui"],
                        "origin": "ai_proposal"})
                    receipts_gui.append(
                        norm(payload.get("result") or {}))
                else:
                    # Sovereign/reserved: no Studio door. Arbitrary
                    # seed refuses 403 proposal-only, zero mutation
                    # (store snapshot compared in A2).
                    status, payload = req(
                        base, "POST", "/api/execute",
                        {"seed": s_, "principal": owners["gui"]})
                    refusals_gui[i] = (status, payload.get(
                        "refusal_kind"))
                    receipts_gui.append(None)
            prog_gui = studio._get_program(owners["gui"])
            snap_gui_mem = snap_core(prog_gui)
        finally:
            server.shutdown(); server.server_close()
            studio._PROGRAMS.pop(owners["gui"], None)
            for key in [k for k in studio._EXECUTED_PIDS
                        if k[0] == owners["gui"]]:
                studio._EXECUTED_PIDS.discard(key)

        subset = sorted(ENGLISH_FOR)
        check("A1.receipts_py_gui_identical_allowlisted_subset",
              all(receipts_py[i] == receipts_gui[i] for i in subset),
              f"py={[receipts_py[i] for i in subset]} "
              f"gui={[receipts_gui[i] for i in subset]}")
        check("A2.snapshot_py_gui_identical_except_landed_pending",
              snap_py_mem["store"] == snap_gui_mem["store"]
              and snap_gui_mem["plane_labels"]
              == [x for x in snap_py_mem["plane_labels"]
                  if x != "EqBeta"]
              and snap_gui_mem["nursery_pending"] == len(subset),
              f"{snap_py_mem} vs {snap_gui_mem}")
        check("A3.sovereign_nurture_gui_refused_py_honest",
              receipts_py[3]["ok"] is True
              and receipts_py[4]["ok"] is False
              and refusals_gui.get(3)
              == (403, "proposal_only_execute")
              and refusals_gui.get(4)
              == (403, "proposal_only_execute"),
              f"refusals={refusals_gui}")
        check("A4.reserved_chain_gui_refused_py_skipped_honest",
              receipts_py[5]["any_skipped"] is True
              and any(a[2] for a in receipts_py[5]["atoms"])
              and refusals_gui.get(5)
              == (403, "proposal_only_execute"),
              f"refusals={refusals_gui}")
        check("A5.final_store_expected",
              snap_py_mem["store"] == {"tempo": 99, "mode": "probe"}
              or snap_py_mem["store"] == {"tempo": "99", "mode": "probe"},
              f"store={snap_py_mem['store']}")

        # --- Save+reload both in-process legs (like-for-like basis) ---
        prog_py.save()
        snap_py_rel = snap_core(persist_load(owners["py"]))
        prog_gui.save()
        snap_gui_rel = snap_core(persist_load(owners["gui"]))
        check("B1.reloaded_py_gui_identical_except_landed_pending",
              snap_py_rel["store"] == snap_gui_rel["store"]
              and snap_gui_rel["plane_labels"]
              == [x for x in snap_py_rel["plane_labels"]
                  if x != "EqBeta"]
              and snap_gui_rel["nursery_pending"] == len(subset),
              f"{snap_py_rel} vs {snap_gui_rel}")
        check("B2.reloaded_store_survives",
              snap_py_rel["store"] == snap_py_mem["store"],
              f"reloaded={snap_py_rel['store']} mem={snap_py_mem['store']}")

        # --- REPL leg (REAL_USER_PATH subprocess) ---
        inp = "\n".join(SEEDS + ["save", "quit"]) + "\n"
        proc = subprocess.run(
            [sys.executable, "-m", "form.repl", "--owner", owners["repl"]],
            input=inp, capture_output=True, text=True, cwd=ROOT, timeout=300)
        out = proc.stdout or ""
        check("C1.repl_exit_clean", proc.returncode == 0,
              f"rc={proc.returncode} err={(proc.stderr or '')[-200:]}")
        check("C2.repl_stdout_shows_created_labels",
              "EqAlpha" in out and "EqBeta" in out,
              "")
        check("C3.repl_stdout_shows_nurtured_idea", "EqIdeaOne" in out, "")
        check("C4.repl_stdout_bare_nurture_failure_visible",
              "add idea requires a label" in out,
              f"tail={out[-300:]!r}" if "add idea requires a label" not in out else "")
        check("C5.repl_stdout_reserved_honesty_visible",
              "151" in out and ("reserved" in out.lower() or "skipped" in out.lower()),
              f"tail={out[-300:]!r}" if "151" not in out else "")
        snap_repl_rel = snap_core(persist_load(owners["repl"]))
        check("C6.repl_reloaded_equals_py_gui_except_landed_pending",
              snap_repl_rel == snap_py_rel
              and snap_gui_rel["store"] == snap_py_rel["store"]
              and snap_gui_rel["plane_labels"]
              == [x for x in snap_py_rel["plane_labels"]
                  if x != "EqBeta"],
              f"repl={snap_repl_rel} py={snap_py_rel} gui={snap_gui_rel}")
    finally:
        for o in owners.values():
            cleanup(o)

    check("Z.cleanup", not _CLEANUP_ERRORS, "; ".join(_CLEANUP_ERRORS))
    failed = [n for n, ok, _ in RESULTS if not ok]
    print(f"four_way_equivalence: {len(RESULTS) - len(failed)}/{len(RESULTS)} PASS")
    if failed:
        print("FAILURES:", ", ".join(failed))
    return 1 if failed else 0


def smoke():
    return main() == 0


if __name__ == "__main__":
    sys.exit(main())
