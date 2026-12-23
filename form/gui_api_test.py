#!/usr/bin/env python3
"""Mandellamatrix Studio GUI API regression (P5).

Drives the REAL Studio server (gui.server) over HTTP on an
ephemeral port, against throwaway registered principals
(unique handles per run; typed-owner identity is retired —
no --owner, ?owner=, {"owner": ...} or state.owner anywhere)
whose state files are removed exactly afterwards
(program_/nursery_/ideas_). The
server is a front-end, so every check goes through the public
paths it wraps: open_program, execute_seed, parse_seed, the
canonical DELLS registry and the view_rooms growth lens.

Contract coverage:
  * static assets 200 + content markers; unknown path 404
  * /api/dells == the canonical registry (100, fidelity per Dell)
  * /api/parse: real atoms for a valid seed; honest refusal
  * /api/execute is proposal-only (execute-door closure
    2026-12-22): plain English lands PENDING via /api/english,
    RUN PROPOSAL executes by landed pid; Set store round-trip
    visible in /api/state, receipt names pid/origin/pending
  * arbitrary seeds refuse 403 proposal-only with zero mutation
    — including a reserved Dell (151[Harmonic]) chain, which
    Studio can no longer run at all (skipped-honesty for reserved
    Dells remains an executor/REPL property, not a Studio one)
  * every plain-English example shipped in index.html lands and
    executes ok=True through the proposal door
  * /api/growth: lens stages equal the fixture plants' own
    stages, attributed by the growth force (canonical authority)
  * /api/owner: principal isolation by handle (B empty, A
    intact on return); state.principal names the handle
  * error states: empty/arbitrary seed is a typed 403 refusal,
    non-JSON body a 400, never a crash

Regress entry: smoke() -> True, final line prints n/m.
"""
from __future__ import annotations

import html as html_mod
import json
import os
import re
import shutil
import sys
import threading
import urllib.error
import uuid
import urllib.request
from http.server import ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import gui.server as studio  # noqa: E402
from form.mandell.registry import DELLS  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_RUN = uuid.uuid4().hex[:8]
# Registered-principal handles (unique per run, valid handle
# shape); the program/nursery state key is the handle itself.
PRINCIPALS = (f"guiapi{_RUN}a", f"guiapi{_RUN}b", f"guiapi{_RUN}ex")
CHECKS = []


def check(name, cond):
    CHECKS.append((name, bool(cond)))
    print(f"[{'PASS' if cond else 'FAIL'}] {name}")
    if not cond:
        raise AssertionError(name)


def _cleanup(handle):
    # State lives outside the package (form/state_paths.py).
    from form.state_paths import state_dir
    state = state_dir()
    for name in (f"program_{handle}.json", f"nursery_{handle}.json"):
        path = os.path.join(state, name)
        if os.path.exists(path):
            os.remove(path)
    ideas = os.path.join(state, f"ideas_{handle}")
    if os.path.isdir(ideas):
        shutil.rmtree(ideas)


def _register(handle, display):
    from form.principals import Registry, RegistryError
    try:
        Registry().signup(handle, display)
    except RegistryError:
        pass  # already registered (re-run in the same state dir)


_TOKEN = None


def _req(base, method, path, body=None, raw=None):
    # Harness transport speaks the legitimate client's protocol
    # (Studio security circuit): POSTs carry the per-launch session
    # token served inside the index page, exactly as the browser
    # does. All checks and assertions below are unchanged.
    global _TOKEN
    data = raw
    headers = {}
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if raw is not None:
        headers["Content-Type"] = "application/json"
    if method == "POST":
        if _TOKEN is None:
            _, page0 = _req(base, "GET", "/")
            found = re.search(
                r'name="studio-token"\s+content="([^"]+)"', page0)
            _TOKEN = found.group(1) if found else ""
        headers["X-Studio-Token"] = _TOKEN
    req = urllib.request.Request(base + path, data=data, headers=headers,
                                 method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as res:
            return res.status, res.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8")


def _json(base, method, path, body=None, raw=None):
    status, text = _req(base, method, path, body=body, raw=raw)
    try:
        return status, json.loads(text)
    except ValueError:
        return status, text


def _land_and_run(base, english, handle):
    """The only Studio execution path: land PENDING via
    /api/english, then execute by landed pid."""
    status, landed = _json(base, "POST", "/api/english",
                           {"english": english, "principal": handle})
    assert status == 200 and landed.get("ok"), landed
    return _json(base, "POST", "/api/execute",
                 {"seed": landed["seed"],
                  "pid": landed["nursery"]["pid"],
                  "principal": handle, "origin": "ai_proposal"})


def run_all():
    for handle in PRINCIPALS:
        _cleanup(handle)
        _register(handle, f"Gui Api {handle}")
    saved_principal = studio._ACTIVE_PRINCIPAL
    studio._ACTIVE_PRINCIPAL = PRINCIPALS[0]
    server = ThreadingHTTPServer(("127.0.0.1", 0), studio._Handler)
    base = "http://127.0.0.1:%d" % server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        a, b, ex = PRINCIPALS

        # --- static assets -------------------------------------
        status, page = _req(base, "GET", "/")
        check("GET / 200", status == 200)
        check("index carries the Studio wordmark",
              "DELLMATRIX" in page and "STUDIO" in page
              and 'class="brand"' in page)
        status, js = _req(base, "GET", "/app.js")
        check("GET /app.js 200 + outcome-painting code shipped",
              status == 200 and "buildOutcome" in js
              and "groupByStage" in js)
        status, css = _req(base, "GET", "/style.css")
        check("GET /style.css 200 + studio theme shipped",
              status == 200 and ".canvas-empty" in css)
        status, payload = _json(base, "GET", "/no-such-path")
        check("unknown path is an honest 404",
              status == 404 and payload.get("ok") is False)

        # --- /api/dells registry fidelity ----------------------
        status, payload = _json(base, "GET", "/api/dells")
        dells = payload.get("dells") or []
        check("/api/dells 200 with exactly 101 Dells",
              status == 200 and len(dells) == 101)
        check("dell numbers are 0..100 in order",
              [d["num"] for d in dells] == list(range(101)))
        check("every dell name matches the canonical registry",
              all(d["name"] == (DELLS.get(d["num"]) or {}).get("name", "")
                  for d in dells))
        check("core split is I for 00-50, II for 51-100",
              all(d["core"] == ("I" if d["num"] <= 50 else "II")
                  for d in dells))

        # --- /api/parse ----------------------------------------
        status, payload = _json(base, "POST", "/api/parse",
                                {"seed": "55[Set] :: k=1"})
        parse = payload.get("parse") or {}
        atoms = parse.get("atoms") or []
        check("parse of a valid seed is ok with the real atom",
              parse.get("ok") is True and len(atoms) == 1
              and atoms[0]["num"] == 55 and atoms[0]["name"] == "Set")
        status, payload = _json(base, "POST", "/api/parse",
                                {"seed": "garbage text"})
        parse = payload.get("parse") or {}
        check("unparseable seed is an honest refusal, not a guess",
              parse.get("ok") is False and bool(parse.get("error"))
              and parse.get("atoms") == [])
        status, payload = _json(base, "POST", "/api/parse", {"seed": 42})
        check("non-string seed is a 400 with an error",
              status == 400 and payload.get("ok") is False)

        # --- proposal-only execute + /api/state round-trip -----
        status, payload = _land_and_run(base, "set tempo to 120", a)
        check("execute landed proposal ok",
              payload.get("result", {}).get("ok") is True)
        check("execute receipt names nursery pid/origin/pending",
              bool((payload.get("nursery") or {}).get("pid"))
              and (payload.get("nursery") or {}).get(
                  "origin", "").startswith("mcp:studio-")
              and (payload.get("nursery") or {}).get("status")
              == "pending")
        check("execute response state shows the stored value",
              (payload.get("state") or {}).get("store", {}).get("tempo")
              == "120")
        status, payload = _json(base, "GET", f"/api/state?principal={a}")
        state = payload.get("state") or {}
        check("/api/state round-trips the store for the principal",
              (state.get("principal") or {}).get("handle") == a
              and "owner" not in state
              and state.get("store", {}).get("tempo") == "120"
              and state.get("store_count") == 1)

        # --- arbitrary-seed refusal (reserved leg rescoped) -----
        # Studio cannot run a reserved Dell chain at all now: the
        # whole arbitrary seed refuses 403 before validation, zero
        # mutation. (Executor skipped-honesty is pinned elsewhere.)
        status, payload = _json(
            base, "POST", "/api/execute",
            {"seed": "08[Create] :: Alpha >> 151[Harmonic] :: x",
             "principal": a})
        check("arbitrary reserved chain refused 403 proposal-only",
              status == 403
              and payload.get("refusal_kind")
              == "proposal_only_execute")
        status, payload = _json(base, "GET", f"/api/state?principal={a}")
        check("refused arbitrary chain mutated nothing",
              (payload.get("state") or {}).get("store")
              == {"tempo": "120"})
        # The growth fixture's Alpha arrives the lawful way:
        # plain English, landed, run by pid.
        status, payload = _land_and_run(base, "create Alpha", a)
        check("english create Alpha executes ok",
              payload.get("result", {}).get("ok") is True)

        # --- shipped English examples all land + execute --------
        # Scope to the english-examples select: the page's other
        # selects (principal, seat handle/role) carry option
        # values that are not English examples.
        _ex_block = re.search(
            r'<select id="english-examples"[^>]*>(.*?)</select>',
            page, re.S)
        examples = [html_mod.unescape(v) for v in
                    re.findall(r'<option value="([^"]*)"',
                               _ex_block.group(1) if _ex_block else "")
                    if v]
        check("index ships plain-English examples, no seed examples",
              len(examples) >= 7
              and all("[" not in v for v in examples))
        bad = []
        for english in examples:
            _, payload = _land_and_run(base, english, ex)
            if (payload.get("result") or {}).get("ok") is not True:
                bad.append(english)
        check("every shipped English example executes ok=True",
              not bad)

        # --- /api/growth truthfulness (SM-54, DIR-SUS-WAKE P1) ---
        # Nodes are the canonical plane units (Program.nodes_payload)
        # through the view_rooms lens — never fabricated from plants.
        # The pre-SM-54 payload invented one node per plant, so an
        # unplanted plane idea could never appear and a plant with no
        # plane unit appeared as a node. Both directions are pinned
        # here. (The earlier "honestly empty for a plantless owner"
        # check encoded the fabricated behavior and is replaced: a
        # plantless owner still HAS plane units, and truthfulness
        # shows them as unplanted instead of hiding them. Genuinely
        # empty means zero plane units.)
        prog = studio._get_program(a)
        growth = prog.forces.growth
        canonical = {n["label"]: n for n in prog.nodes_payload()}
        check("fixture unit Alpha is a canonical plane node",
              "Alpha" in canonical)
        growth.plant("Alpha")
        for _ in range(4):
            growth.grow_all(2.0)
        alpha_rec = [p for p in growth.plants
                     if p.get("idea_full") == "Alpha"][-1]
        plant_stage = alpha_rec["stage"]
        check("fixture plant actually grew past seed",
              plant_stage != "seed")
        growth.plant("GhostPlantNoUnit")
        status, payload = _json(base, "GET", f"/api/growth?principal={a}")
        nodes = (payload.get("growth") or {}).get("nodes") or []
        by_label = {n.get("label"): n for n in nodes}
        check("growth nodes are exactly the canonical plane units",
              {n.get("id") for n in nodes}
              == {n["id"] for n in prog.nodes_payload()})
        mine = by_label.get("Alpha")
        check("/api/growth node stage equals the plant's own stage",
              mine is not None and mine.get("stage") == plant_stage
              and mine.get("stage_source") == "growth_force")
        check("plant without a plane unit fabricates no node",
              "GhostPlantNoUnit" not in by_label)
        unplanted = [n for n in nodes if n.get("label") != "Alpha"]
        check("unplanted plane units appear with no stage claim",
              len(unplanted) >= 1 and all(
                  n.get("stage") is None
                  and n.get("stage_source") == "unplanted"
                  for n in unplanted))
        status, payload = _json(base, "GET", f"/api/growth?principal={b}")
        bprog = studio._get_program(b)
        bnodes = (payload.get("growth") or {}).get("nodes") or []
        check("plantless principal's units appear unplanted, not hidden",
              {n.get("id") for n in bnodes}
              == {n["id"] for n in bprog.nodes_payload()}
              and len(bnodes) >= 1 and all(
                  n.get("stage") is None
                  and n.get("stage_source") == "unplanted"
                  for n in bnodes)
              and (payload.get("growth") or {}).get("plant_count") == 0)

        # --- _growth_payload three-state honesty (unit level) ----
        import types as _types

        class _Stub:
            def __init__(self, nodes, forces):
                self._nodes = nodes
                self.forces = forces

            def nodes_payload(self):
                return [dict(n) for n in self._nodes]

        one = [{"id": "u1", "label": "L1", "score": 0.0}]
        p_unavail = studio._growth_payload(_Stub(one, None))
        check("growth force unavailable reads unavailable, "
              "not unplanted",
              len(p_unavail["nodes"]) == 1
              and p_unavail["nodes"][0].get("stage") is None
              and p_unavail["nodes"][0].get("stage_source")
              == "unavailable")
        empty_forces = _types.SimpleNamespace(
            growth=_types.SimpleNamespace(plants=[]))
        p_empty = studio._growth_payload(_Stub([], empty_forces))
        check("zero plane units is genuinely empty",
              p_empty["nodes"] == [] and p_empty["plant_count"] == 0)
        p_unpl = studio._growth_payload(_Stub(one, empty_forces))
        check("force present with no matching plant reads unplanted",
              len(p_unpl["nodes"]) == 1
              and p_unpl["nodes"][0].get("stage_source") == "unplanted")

        # --- /api/owner principal isolation ----------------------
        status, payload = _json(base, "POST", "/api/owner",
                                {"handle": b})
        state = payload.get("state") or {}
        check("switching to principal B shows B's own empty store",
              (state.get("principal") or {}).get("handle") == b
              and "owner" not in state
              and state.get("store_count") == 0)
        status, payload = _json(base, "POST", "/api/owner",
                                {"handle": a})
        state = payload.get("state") or {}
        check("switching back to A keeps A's store intact",
              (state.get("principal") or {}).get("handle") == a
              and "owner" not in state
              and state.get("store", {}).get("tempo") == "120")

        # --- error states ---------------------------------------
        status, payload = _json(base, "POST", "/api/execute",
                                {"seed": "   ", "principal": a})
        check("empty arbitrary seed is a typed 403, not a crash",
              status == 403 and payload.get("ok") is False
              and payload.get("refusal_kind")
              == "proposal_only_execute")
        status, payload = _json(base, "POST", "/api/execute",
                                raw=b"this is not json")
        check("non-JSON body is a 400 with an error, not a crash",
              status == 400 and payload.get("ok") is False)
    finally:
        server.shutdown()
        server.server_close()
        studio._ACTIVE_PRINCIPAL = saved_principal
        for handle in PRINCIPALS:
            studio._PROGRAMS.pop(handle, None)
            for key in [k for k in studio._EXECUTED_PIDS
                        if k[0] == handle]:
                studio._EXECUTED_PIDS.discard(key)
            _cleanup(handle)

    print(f"GUI-API: {sum(1 for _, c in CHECKS if c)}/{len(CHECKS)} GREEN")


def smoke() -> bool:
    """Regress entry point: run all checks, return True on success."""
    try:
        run_all()
        return True
    except Exception as e:
        print(f"GUI-API SMOKE FAILED: {e}")
        return False


if __name__ == "__main__":
    run_all()
