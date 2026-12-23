#!/usr/bin/env python3
"""Blocker-fix tests: docked-AI allowlist + sovereign refusal +
Nursery PENDING origin-stamped landing (former-repo PR 604 remainder) +
pid-bound RUN PROPOSAL verification + proposal-only execute door
(2026-12-22: arbitrary-seed refusal matrix, pid replay pin,
tampered-seed and planted-sovereign HTTP refusals, RUN SEED
absence) + gate fixes (2026-12-22: stamp-before-run durable
marker, executor-raise consumption, marker fail-closed,
cross-process lock, English seed-injection guard,
check_proposal flow/term/args/count, exact Seed line, UI
review-integrity pins) + checker HOLD fixes (2026-12-22:
chain/chainlink expansion origin refused, full splitlines
line-boundary set refused in English and in AI seed labels). Unit legs use an isolated temp
state_dir; HTTP legs use
throwaway owners whose state files are removed exactly afterwards.

Moved gui/ -> form/ 2026-12-22 so regress discovery and the
coverage census (both form/-scoped) register it; gui/ keeps a shim.
Regress entry: smoke() -> True, final line prints n/m."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from form.mandell.seed import parse_seed
from gui.ai_dock import check_proposal, SOVEREIGN_DELLS as STUDIO_SOVEREIGN
from form.dock.execute import SOVEREIGN_DELLS as DOCK_SOVEREIGN
from gui.english import english_to_seed
fails = []
_total = [0]
def check(name, cond):
    _total[0] += 1
    print(("PASS " if cond else "FAIL ") + name)
    if not cond: fails.append(name)


def run_all():
    check("sovereign 37 refused", "sovereign" in check_proposal(parse_seed("37[Nurture] :: confirm x")))
    # ARGUS P3 (former-repo PR 603/#604): Studio predicate must be the dock authority
    # itself, and refuse every shared sovereign member, not only 37.
    check("sovereign set is dock authority (identity)", STUDIO_SOVEREIGN is DOCK_SOVEREIGN)
    for _n in sorted(DOCK_SOVEREIGN):
        check("sovereign %d refused" % _n,
              "sovereign" in check_proposal(parse_seed("%02d[X]" % _n)))
    check("allowed chain ok", check_proposal(parse_seed("08[Create] :: Alpha >> 09[Show]")) == "")
    check("non-allowlist refused", "allowlist" in check_proposal(parse_seed("62[Parallel]")))
    check("english map dreams", english_to_seed("I want to map my dreams")["ok"])
    check("negation refused", not english_to_seed("do not create Alpha")["ok"])

    # --- check_proposal hardening (gate fixes §4, +11) ----------
    # Reviewed text must mean what it says: only >> flow, only
    # canonical terms (Grow the one alias), no typed args, 1-16
    # atoms. Each refusal names the offending flow/term/count.
    check("delta snapshot flow refused",
          "flow" in check_proposal(parse_seed(
              "08[Create] :: x <<[Delta] 09[Show]")))
    check("skip flow refused",
          "flow" in check_proposal(parse_seed(
              "08[Create] >>> 09[Show]")))
    check("directional flow refused",
          "flow" in check_proposal(parse_seed(
              "08[Create] :> 09[Show]")))
    check("manifestset expansion refused",
          "flow" in check_proposal(parse_seed("08[Create•Create]")))
    # Checker HOLD H1: expansion joined by >> reads as plain >>
    # flows; the chainlink origin must still refuse, naming
    # expansion / explicit reviewed atoms.
    _h1 = check_proposal(parse_seed(
        "08[Create•Create] >> 09[Show•Show]"))
    check("chainlink expansion refused explicit",
          "expansion" in _h1 and "explicit" in _h1)
    check("term variant Commit refused",
          "term" in check_proposal(parse_seed("08[Commit]")))
    check("term variant Embed refused",
          "term" in check_proposal(parse_seed("09[Embed]")))
    check("typed args refused",
          "typed args" in check_proposal(parse_seed(
              '55[Set](k="v") :: a=1')))
    check("17 atoms refused",
          "17 atoms" in check_proposal(parse_seed(
              " >> ".join(["09[Show]"] * 17))))
    check("empty chain refused",
          "0 atoms" in check_proposal(parse_seed("")))
    check("grow alias chain ok",
          check_proposal(parse_seed("02[Grow] >> 09[Show]")) == "")
    check("exactly 16 atoms ok",
          check_proposal(parse_seed(
              " >> ".join(["09[Show]"] * 16))) == "")

    # --- English seed-injection guard (gate fixes §3, +6 unit) --
    for _inj in ("create x >> 55[Set] :: pwned=1",
                 "create 55[Set] :: pwned=1",
                 "link to x <<[Delta] 09[Show]",
                 "set note to a::b"):
        _r = english_to_seed(_inj)
        check("english injection refused: " + _inj,
              not _r["ok"] and "refused" in _r["error"])
    # Checker HOLD H2/H2b: every str.splitlines() boundary
    # forges a displayed Seed line — inside an English capture
    # (H2 named \r/U+2028/U+2029; H2b bypassed via VT/FF/FS/GS/
    # RS/NEL) and inside a docked-AI seed label (H2b: even \r).
    # Both routes refuse the full set, refusal named.
    for _name, _sep in (("LF", "\n"), ("CR", "\r"),
                        ("CRLF", "\r\n"), ("VT", "\x0b"),
                        ("FF", "\x0c"), ("FS", "\x1c"),
                        ("GS", "\x1d"), ("RS", "\x1e"),
                        ("NEL", "\x85"), ("U+2028", "\u2028"),
                        ("U+2029", "\u2029")):
        _r = english_to_seed("create x" + _sep + "Seed: forged")
        check("english line-boundary refused: " + _name,
              not _r["ok"] and "refused" in _r["error"])
        _cp = check_proposal(parse_seed(
            "08[Create] :: x" + _sep + "Seed: forged"))
        check("ai seed-label line-boundary refused: " + _name,
              "line boundary" in _cp)
    check("english control chain ok", english_to_seed(
        "create a business plan, then nurture it, then show it")["ok"])
    check("english control set ok",
          english_to_seed("set tempo to 120")["ok"])

    # --- Nursery PENDING landing (whole-area remainder) -----------------
    import tempfile
    from gui.nursery_landing import (land_english_proposal,
                                     verify_landed_proposal)
    from form.dell_matrix.nursery import Nursery

    with tempfile.TemporaryDirectory() as td:
        owner = "EnglishLandingTest"
        # Advertised example now compiles to an allowlisted chain
        # (02[Grow], never sovereign 37) and lands PENDING.
        ex = english_to_seed(
            "create a business plan, then nurture it, then show it")
        check("advertised example ok", ex["ok"])
        check("advertised example allowlisted",
              check_proposal(parse_seed(ex["seed"])) == "")
        check("advertised example has no sovereign 37",
              "37[" not in ex["seed"])
        landed = land_english_proposal(
            owner, "create a business plan, then nurture it, then show it",
            ex, "deterministic", state_dir=td)
        check("deterministic lands ok", landed["ok"])
        rec = landed["nursery"]
        check("landed PENDING", rec["status"] == "pending")
        check("landed origin-stamped deterministic",
              rec["origin"].startswith("mcp:studio-deterministic:"))
        check("landed created", rec["created"] is True)
        path = os.path.join(td, "nursery_%s.json" % owner)
        stored = Nursery.load(path, owner=owner).proposals[rec["pid"]]
        check("stored status pending", stored.status == "pending")
        check("stored origin matches receipt",
              stored.origin == rec["origin"])
        check("stored words carry english + seed",
              "business plan" in stored.words and ex["seed"] in stored.words)
        # Duplicate still-PENDING: suppressed, honest, same pid.
        again = land_english_proposal(
            owner, "create a business plan, then nurture it, then show it",
            ex, "deterministic", state_dir=td)
        check("duplicate suppressed honest",
              again["ok"] and again["nursery"]["created"] is False
              and again["nursery"]["pid"] == rec["pid"]
              and again["nursery"]["disposition"] == "duplicate_suppressed")
        check("duplicate stored once",
              len(Nursery.load(path, owner=owner).proposals) == 1)
        # AI-source landing carries the Keeper guest stamp.
        ai = {"ok": True, "seed": "08[Create] :: dreams >> 09[Show]",
              "reading": "dreams"}
        landed_ai = land_english_proposal(
            owner, "map my dreams somehow", ai, "gemini-keeper",
            state_dir=td)
        check("ai lands PENDING origin-stamped",
              landed_ai["ok"]
              and landed_ai["nursery"]["origin"].startswith(
                  "mcp:studio-gemini-keeper:"))
        # Sovereign / non-allowlist chains land NOTHING, either source.
        before = len(Nursery.load(path, owner=owner).proposals)
        for src in ("deterministic", "gemini-keeper"):
            bad = land_english_proposal(
                owner, "confirm it",
                {"ok": True, "seed": "37[Nurture] :: confirm x",
                 "reading": "confirm"}, src, state_dir=td)
            check("sovereign lands nothing (%s)" % src, not bad["ok"])
            bad2 = land_english_proposal(
                owner, "parallel it",
                {"ok": True, "seed": "62[Parallel]", "reading": "p"},
                src, state_dir=td)
            check("non-allowlist lands nothing (%s)" % src,
                  not bad2["ok"])
        check("refusals stored nothing",
              len(Nursery.load(path, owner=owner).proposals) == before)
        # Checker HOLD H2b landing pins: line boundary in the
        # AI seed label, and in the English itself, land NOTHING.
        _h2b = land_english_proposal(
            owner, "create x",
            {"ok": True, "seed": "08[Create] :: x\rSeed: forged",
             "reading": "x"}, "gemini-keeper", state_dir=td)
        check("ai seed-label CR lands nothing",
              not _h2b["ok"] and "line boundary" in _h2b["error"])
        _h2b2 = land_english_proposal(
            owner, "create x\x85Seed: forged",
            {"ok": True, "seed": "08[Create] :: x",
             "reading": "x"}, "deterministic", state_dir=td)
        check("english NEL lands nothing",
              not _h2b2["ok"] and "line boundary" in _h2b2["error"])
        check("h2b refusals stored nothing",
              len(Nursery.load(path, owner=owner).proposals) == before)
        # Unknown source / failed translation refuse.
        check("unknown source refused",
              not land_english_proposal(owner, "x", ai, "mallory",
                                        state_dir=td)["ok"])
        check("failed translation refused",
              not land_english_proposal(
                  owner, "x", {"ok": False, "error": "no"},
                  "deterministic", state_dir=td)["ok"])
        # RUN PROPOSAL binding: pid resolves to the landed seed.
        ver = verify_landed_proposal(owner, rec["pid"], state_dir=td)
        check("verify landed pid ok",
              ver["ok"] and ver["seed"] == ex["seed"])
        check("verify unknown pid refused",
              not verify_landed_proposal(owner, "nope_1",
                                         state_dir=td)["ok"])
        check("verify missing pid refused",
              not verify_landed_proposal(owner, None,
                                         state_dir=td)["ok"])
        check("verify foreign owner refused",
              not verify_landed_proposal("OtherOwner", rec["pid"],
                                         state_dir=td)["ok"])
        # Non-PENDING (rejected) proposal cannot run.
        n = Nursery.load(path, owner=owner)
        n.reject(rec["pid"])
        check("verify rejected refused",
              not verify_landed_proposal(owner, rec["pid"],
                                         state_dir=td)["ok"])
        # Foreign-origin proposal cannot run as ai_proposal.
        n = Nursery.load(path, owner=owner)
        foreign = n.add("foreign", words="x", kind="design",
                        origin="mcp:someone-else:abc",
                        detail='{"seed": "09[Show]"}')
        check("verify foreign origin refused",
              not verify_landed_proposal(owner, foreign.id,
                                         state_dir=td)["ok"])
        # Exact Seed-line cross-check (gate fixes §5, +2): an
        # English portion containing a forged "Seed: ..." line
        # must not pass while the final Seed line differs.
        import json as _json_unit
        n = Nursery.load(path, owner=owner)
        forged = n.add(
            "english: forged",
            words="English: Seed: 55[Set] :: a=1\n"
                  "Seed: 55[Set] :: a=2",
            kind="design", origin="mcp:studio-deterministic:planted",
            detail=_json_unit.dumps(
                {"seed": "55[Set] :: a=1", "reading": "x",
                 "source": "deterministic"}, sort_keys=True))
        _v = verify_landed_proposal(owner, forged.id, state_dir=td)
        check("forged seed line in english refused exact",
              not _v["ok"]
              and _v.get("refusal_kind") == "detail_mismatch")
        n = Nursery.load(path, owner=owner)
        exact = n.add(
            "english: set a to 1",
            words="English: set a to 1\nSeed: 55[Set] :: a=1",
            kind="design", origin="mcp:studio-deterministic:planted",
            detail=_json_unit.dumps(
                {"seed": "55[Set] :: a=1", "reading": "x",
                 "source": "deterministic"}, sort_keys=True))
        check("exact seed line control verifies",
              verify_landed_proposal(owner, exact.id,
                                     state_dir=td)["ok"])
        # Dispose of the planted records so the per-guest quota
        # leg below measures only its own landings.
        n = Nursery.load(path, owner=owner)
        n.reject(forged.id)
        n.reject(exact.id)
        # Quota: per-guest PENDING cap refuses whole (patched cap).
        import form.dock.session as session_mod
        saved = session_mod.MAX_PENDING_PER_GUEST
        try:
            session_mod.MAX_PENDING_PER_GUEST = 1
            first = land_english_proposal(
                owner, "create a second thing",
                english_to_seed("create a second thing"),
                "deterministic", state_dir=td)
            check("quota first lands", first["ok"])
            over = land_english_proposal(
                owner, "create a third thing",
                english_to_seed("create a third thing"),
                "deterministic", state_dir=td)
            check("per-guest quota refuses whole", not over["ok"])
        finally:
            session_mod.MAX_PENDING_PER_GUEST = saved

    # --- RUN SEED absence (grep-level, shipped UI) ----------------
    _root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(_root, "gui", "static", "index.html")) as fh:
        _index = fh.read()
    with open(os.path.join(_root, "gui", "static", "app.js")) as fh:
        _app = fh.read()
    with open(os.path.join(_root, "gui", "static", "style.css")) as fh:
        _css = fh.read()
    check("no RUN SEED affordance shipped",
          "RUN SEED" not in _index and "RUN SEED" not in _app
          and "execute-btn" not in _index
          and "execute-btn" not in _app
          and "clear-btn" not in _index)
    check("no seed-writing affordance (drag/insert/Ctrl+Enter)",
          "draggable" not in _app and "insertDell" not in _app
          and "ctrlKey" not in _app and "storeGetSeed" not in _app)
    check("seed trace is readonly display",
          'id="seed-editor" rows="3" readonly' in _index)
    # UI review integrity pins (gate fixes §6, +5; grep-level,
    # named weak — real proof is browser acceptance).
    check("ui owner captured at think",
          "owner: ownerAtThink" in _app
          and "owner: pending.owner" in _app)
    check("ui clear-on-english-edit wired",
          '#english-input").addEventListener("input"' in _app)
    check("ui store expand stops propagation",
          "e.stopPropagation()" in _app)
    check("ui trace scrollable, no dead drag css",
          "#seed-editor { pointer-events" not in _css
          and 'id="seed-editor" rows="3" readonly' in _index
          and "draggable" not in _css)
    check("ui flower rings scale, no modulo overlap",
          "atoms.length <= 19 ? 2" in _app
          and "i % centers.length" not in _app)
    check("plain-English examples fill input only (shipped)",
          'id="english-examples"' in _index
          and "fillEnglishBox(e.target.value)" in _app)
    check("rack is inspect-only (shipped)",
          "click to inspect" in _app
          and "click to insert" not in _app)

    # --- Proposal-only execute door over real HTTP ----------------
    # Refusals assert status + typed refusal_kind + zero mutation
    # (store snapshot equality); a landed-pid positive control
    # proves the door still runs what it should.
    import json as _json
    import re as _re
    import shutil as _shutil
    import threading as _threading
    import urllib.error as _uerr
    import urllib.request as _ureq
    from http.server import ThreadingHTTPServer as _THS
    import gui.server as _studio

    _owners = ("EnglishDoorA", "EnglishDoorB", "EnglishDoorC")

    def _cleanup(owner):
        state = os.path.join(_root, "form", "state")
        for name in ("program_%s.json" % owner,
                     "nursery_%s.json" % owner):
            path = os.path.join(state, name)
            if os.path.exists(path):
                os.remove(path)
        ideas = os.path.join(state, "ideas_%s" % owner)
        if os.path.isdir(ideas):
            _shutil.rmtree(ideas)
        _studio._PROGRAMS.pop(owner, None)
        for key in [k for k in _studio._EXECUTED_PIDS
                    if k[0] == owner]:
            _studio._EXECUTED_PIDS.discard(key)

    for _o in _owners:
        _cleanup(_o)
    _server = _THS(("127.0.0.1", 0), _studio._Handler)
    _base = "http://127.0.0.1:%d" % _server.server_address[1]
    _threading.Thread(target=_server.serve_forever,
                      daemon=True).start()
    _tok = [None]

    def _req(method, path, body=None):
        headers = {}
        data = None
        if body is not None:
            data = _json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if method == "POST":
            if _tok[0] is None:
                _, page = _req("GET", "/")
                _tok[0] = _re.search(
                    r'name="studio-token"\s+content="([^"]+)"',
                    page).group(1)
            headers["X-Studio-Token"] = _tok[0]
        req = _ureq.Request(_base + path, data=data,
                            headers=headers, method=method)
        try:
            with _ureq.urlopen(req, timeout=30) as res:
                status, text = res.status, res.read().decode("utf-8")
        except _uerr.HTTPError as e:
            status, text = e.code, e.read().decode("utf-8")
        try:
            return status, _json.loads(text)
        except ValueError:
            return status, text

    def _store(owner):
        _, payload = _req("GET", "/api/state?owner=" + owner)
        return (payload.get("state") or {}).get("store") or {}

    def _land(owner, english):
        status, payload = _req("POST", "/api/english",
                               {"english": english, "owner": owner})
        assert status == 200 and payload.get("ok"), payload
        return payload

    try:
        a, b, c = _owners
        # Positive control: land PENDING, run by pid, receipt names
        # pid/origin/status pending.
        landed = _land(a, "set tempo to 120")
        pid_a = landed["nursery"]["pid"]
        check("english lands PENDING before run",
              landed["nursery"]["status"] == "pending"
              and landed["nursery"]["origin"].startswith(
                  "mcp:studio-deterministic:"))
        status, payload = _req("POST", "/api/execute", {
            "seed": landed["seed"], "pid": pid_a, "owner": a,
            "origin": "ai_proposal"})
        check("landed pid executes (positive control)",
              status == 200
              and (payload.get("result") or {}).get("ok") is True
              and _store(a).get("tempo") == "120")
        check("execute receipt names nursery pid/origin/pending",
              (payload.get("nursery") or {}).get("pid") == pid_a
              and (payload.get("nursery") or {}).get(
                  "origin", "").startswith(
                      "mcp:studio-deterministic:")
              and (payload.get("nursery") or {}).get(
                  "status") == "pending")
        # Durable marker pinned (gate fixes §7D, +2): the stamp
        # is on disk, and replay still refuses after the
        # process-local set is cleared (simulated restart) —
        # the leg whose absence hid the crash-window hole.
        _npath_a = os.path.join(_root, "form", "state",
                                "nursery_%s.json" % a)
        _detail_a = _json.loads(Nursery.load(
            _npath_a, owner=a).proposals[pid_a].detail)
        check("durable executed_once stamped on disk",
              _detail_a.get("executed_once") is True
              and (payload.get("nursery") or {}).get(
                  "marker") == "durable")
        _studio._EXECUTED_PIDS.discard((a, pid_a))
        _before_a = _store(a)
        status, payload = _req("POST", "/api/execute", {
            "seed": landed["seed"], "pid": pid_a, "owner": a,
            "origin": "ai_proposal"})
        check("replay after restart refused by durable stamp",
              status == 403
              and payload.get("refusal_kind")
              == "pid_already_executed"
              and _store(a) == _before_a)
        # Replay pin: same pid again refuses typed, zero mutation.
        before = _store(a)
        status, payload = _req("POST", "/api/execute", {
            "seed": landed["seed"], "pid": pid_a, "owner": a,
            "origin": "ai_proposal"})
        check("pid replay refused typed, zero mutation",
              status == 403
              and payload.get("refusal_kind")
              == "pid_already_executed"
              and _store(a) == before)
        # Duplicate-suppressed re-landing returns the same pid and
        # must not resurrect runnability.
        relanded = _land(a, "set tempo to 120")
        check("re-landing same english is duplicate-suppressed",
              relanded["nursery"]["pid"] == pid_a
              and relanded["nursery"]["created"] is False)
        status, payload = _req("POST", "/api/execute", {
            "seed": relanded["seed"], "pid": pid_a, "owner": a,
            "origin": "ai_proposal"})
        check("re-landed pid does not resurrect execution",
              status == 403
              and payload.get("refusal_kind")
              == "pid_already_executed"
              and _store(a) == before)

        # Arbitrary-seed refusal matrix (fresh owner B): every
        # non-proposal shape refuses 403 before seed validation,
        # zero mutation — allowlisted, sovereign, reserved,
        # non-allowlist, garbage and empty alike.
        matrix = [
            ("allowlisted arbitrary seed",
             {"seed": "55[Set] :: pwned=1", "owner": b}),
            ("sovereign arbitrary seed",
             {"seed": "37[Nurture] :: confirm x", "owner": b}),
            ("reserved arbitrary seed",
             {"seed": "151[Harmonic] :: x", "owner": b}),
            ("non-allowlist arbitrary seed",
             {"seed": "62[Parallel]", "owner": b}),
            ("garbage seed", {"seed": "garbage text", "owner": b}),
            ("empty seed", {"seed": "   ", "owner": b}),
            ("non-string seed", {"seed": 42, "owner": b}),
            ("wrong origin marker",
             {"seed": "55[Set] :: pwned=1", "owner": b,
              "origin": "user"}),
        ]
        for name, body in matrix:
            status, payload = _req("POST", "/api/execute", body)
            check("refused 403 proposal-only: " + name,
                  status == 403
                  and payload.get("refusal_kind")
                  == "proposal_only_execute")
        check("arbitrary-seed matrix mutated nothing",
              _store(b) == {})
        # Marker-is-not-auth: the ai_proposal marker alone, with no
        # pid or an unknown pid, authorizes nothing.
        status, payload = _req("POST", "/api/execute", {
            "seed": "55[Set] :: pwned=1", "owner": b,
            "origin": "ai_proposal"})
        check("marker without pid refused",
              status == 403
              and payload.get("refusal_kind") == "pid_required"
              and _store(b) == {})
        status, payload = _req("POST", "/api/execute", {
            "seed": "55[Set] :: pwned=1", "owner": b,
            "pid": "nope_1", "origin": "ai_proposal"})
        check("marker with unknown pid refused",
              status == 403
              and payload.get("refusal_kind") == "unknown_pid"
              and _store(b) == {})
        # Valid pid + tampered client seed refuses; the refusal
        # does not consume the pid (positive control after).
        landed_b = _land(b, "set mode to probe")
        status, payload = _req("POST", "/api/execute", {
            "seed": "55[Set] :: mode=pwned",
            "pid": landed_b["nursery"]["pid"], "owner": b,
            "origin": "ai_proposal"})
        check("tampered client seed refused, zero mutation",
              status == 403
              and payload.get("refusal_kind") == "seed_mismatch"
              and _store(b) == {})
        status, payload = _req("POST", "/api/execute", {
            "pid": landed_b["nursery"]["pid"], "owner": b,
            "origin": "ai_proposal"})
        check("refusal did not consume pid; seed read back runs",
              status == 200
              and (payload.get("result") or {}).get("ok") is True
              and _store(b).get("mode") == "probe")

        # Tampered landed record over HTTP: detail.seed edited on
        # disk so it no longer matches the landed words.
        landed_c = _land(c, "set alpha to 1")
        pid_c = landed_c["nursery"]["pid"]
        npath = os.path.join(_root, "form", "state",
                             "nursery_%s.json" % c)
        nursery = Nursery.load(npath, owner=c)
        detail = _json.loads(nursery.proposals[pid_c].detail)
        detail["seed"] = "55[Set] :: alpha=999"
        nursery.proposals[pid_c].detail = _json.dumps(
            detail, sort_keys=True)
        nursery.save()
        status, payload = _req("POST", "/api/execute", {
            "pid": pid_c, "owner": c, "origin": "ai_proposal"})
        check("tampered landed detail refused over HTTP",
              status == 403
              and payload.get("refusal_kind") == "detail_mismatch"
              and "alpha" not in _store(c))
        # Sovereign-at-execute planted record: Studio origin stamp,
        # consistent detail/words/kind/source, sovereign chain —
        # the allowlist/sovereign check at execute still refuses.
        nursery = Nursery.load(npath, owner=c)
        planted = nursery.add(
            "english: confirm it",
            words="English: confirm it\n"
                  "Seed: 37[Nurture] :: confirm x",
            kind="design", origin="mcp:studio-deterministic:planted",
            detail=_json.dumps(
                {"seed": "37[Nurture] :: confirm x",
                 "reading": "confirm", "source": "deterministic"},
                sort_keys=True))
        before_c = _store(c)
        status, payload = _req("POST", "/api/execute", {
            "pid": planted.id, "owner": c, "origin": "ai_proposal"})
        check("planted sovereign record refused at execute",
              status == 403
              and payload.get("refusal_kind")
              == "landed_chain_refused"
              and _store(c) == before_c)

        # English injection over HTTP (gate fixes §7B, +1):
        # refused, no proposal landed, store unchanged.
        _npath_b = os.path.join(_root, "form", "state",
                                "nursery_%s.json" % b)
        _count_b = len(Nursery.load(_npath_b, owner=b).proposals)
        _store_b = _store(b)
        status, payload = _req("POST", "/api/english", {
            "english": "create x >> 55[Set] :: pwned=1",
            "owner": b})
        check("english injection refused over http, nothing landed",
              not payload.get("ok")
              and "refused" in payload.get("error", "")
              and len(Nursery.load(_npath_b, owner=b).proposals)
              == _count_b
              and _store(b) == _store_b)

        # Executor raise consumes (gate fixes §7E, +3):
        # stamp-before-run means mutate-then-raise returns a
        # performed receipt (not 500), the stamp is durable, and
        # replay cannot mutate a second time.
        landed_e = _land(b, "set raiseprobe to 1")
        pid_e = landed_e["nursery"]["pid"]
        _real_execute = _studio.execute_seed

        def _mutate_then_raise(program, seed):
            program.core_ii.store["raiseprobe"] = "mutated"
            raise RuntimeError("probe raise")

        try:
            _studio.execute_seed = _mutate_then_raise
            status, payload = _req("POST", "/api/execute", {
                "pid": pid_e, "owner": b, "origin": "ai_proposal"})
        finally:
            _studio.execute_seed = _real_execute
        check("executor raise returns performed receipt",
              status == 200 and payload.get("performed") is True
              and payload.get("result_ok") is False
              and (payload.get("result") or {}).get("ok") is False
              and (payload.get("nursery") or {}).get(
                  "marker") == "durable")
        _detail_e = _json.loads(Nursery.load(
            _npath_b, owner=b).proposals[pid_e].detail)
        check("executor raise stamp durable on disk",
              _detail_e.get("executed_once") is True)
        status, payload = _req("POST", "/api/execute", {
            "pid": pid_e, "owner": b, "origin": "ai_proposal"})
        check("executor raise replay refused, single mutation",
              status == 403
              and payload.get("refusal_kind")
              == "pid_already_executed"
              and _store(b).get("raiseprobe") == "mutated")

        # Stamp failure fail-closed (gate fixes §7F, +2): marker
        # refusal runs nothing and does not consume the pid.
        landed_f = _land(b, "set markerprobe to 1")
        pid_f = landed_f["nursery"]["pid"]
        _real_mark = _studio.mark_proposal_executed
        try:
            _studio.mark_proposal_executed = \
                lambda owner, pid: "executed marker: probe refusal"
            status, payload = _req("POST", "/api/execute", {
                "pid": pid_f, "owner": b, "origin": "ai_proposal"})
        finally:
            _studio.mark_proposal_executed = _real_mark
        check("marker failure refused, nothing ran",
              status == 403
              and payload.get("refusal_kind") == "marker_refused"
              and "markerprobe" not in _store(b))
        status, payload = _req("POST", "/api/execute", {
            "pid": pid_f, "owner": b, "origin": "ai_proposal"})
        check("marker failure did not consume pid; retry runs",
              status == 200
              and _store(b).get("markerprobe") == "1")

        # Cross-process lock (gate fixes §7G, +3): a child
        # process holding owner+Nursery locks (same order) makes
        # execute refuse 409 typed, pid unconsumed; after the
        # child exits the same pid runs. Then concurrent
        # duplicate executes: exactly one 200, one 403.
        import subprocess as _subprocess
        import tempfile as _tempfile
        import time as _time
        landed_g = _land(c, "set lockprobe to 1")
        pid_g = landed_g["nursery"]["pid"]
        _ready = os.path.join(_tempfile.mkdtemp(), "ready")
        _child_code = (
            "import time\n"
            "from form.owner_state_lock import "
            "owner_state_lock, file_transaction_lock\n"
            "from form.dell_matrix.nursery import "
            "owner_nursery_path\n"
            "with owner_state_lock(%r):\n"
            "    with file_transaction_lock("
            "owner_nursery_path(%r)):\n"
            "        open(%r, 'w').write('ready')\n"
            "        time.sleep(30)\n" % (c, c, _ready))
        _child = _subprocess.Popen(
            [sys.executable, "-c", _child_code], cwd=_root)
        try:
            for _ in range(250):
                if os.path.exists(_ready):
                    break
                _time.sleep(0.02)
            _saved_timeout = _studio._EXECUTE_LOCK_TIMEOUT_S
            _studio._EXECUTE_LOCK_TIMEOUT_S = 0.2
            try:
                status, payload = _req("POST", "/api/execute", {
                    "pid": pid_g, "owner": c,
                    "origin": "ai_proposal"})
            finally:
                _studio._EXECUTE_LOCK_TIMEOUT_S = _saved_timeout
            check("cross-process lock busy refused 409 typed",
                  status == 409
                  and payload.get("refusal_kind")
                  == "execute_lock_busy"
                  and "lockprobe" not in _store(c))
        finally:
            _child.kill()
            _child.wait()
        status, payload = _req("POST", "/api/execute", {
            "pid": pid_g, "owner": c, "origin": "ai_proposal"})
        check("lock busy did not consume pid; retry runs",
              status == 200 and _store(c).get("lockprobe") == "1")
        landed_h = _land(b, "set concprobe to 1")
        _results = []
        _barrier = _threading.Barrier(2)

        def _concurrent():
            _barrier.wait()
            _results.append(_req("POST", "/api/execute", {
                "pid": landed_h["nursery"]["pid"], "owner": b,
                "origin": "ai_proposal"})[0])

        _threads = [_threading.Thread(target=_concurrent)
                    for _ in range(2)]
        for _t in _threads:
            _t.start()
        for _t in _threads:
            _t.join()
        check("concurrent duplicate exactly one runs",
              sorted(_results) == [200, 403]
              and _store(b).get("concprobe") == "1")
    finally:
        _server.shutdown()
        _server.server_close()
        for _o in _owners:
            _cleanup(_o)


def smoke() -> bool:
    """Regress entry point: run all checks, return True iff green."""
    fails.clear()
    _total[0] = 0
    try:
        run_all()
    except Exception as exc:  # a crash is a failure, never a pass
        print("ENGLISH-DOCK SMOKE FAILED: %s: %s"
              % (type(exc).__name__, exc))
        return False
    passed = _total[0] - len(fails)
    print("ENGLISH-DOCK: %d/%d %s"
          % (passed, _total[0],
             "GREEN" if not fails else "FAIL %s" % fails))
    return not fails


if __name__ == "__main__":
    sys.exit(0 if smoke() else 1)
