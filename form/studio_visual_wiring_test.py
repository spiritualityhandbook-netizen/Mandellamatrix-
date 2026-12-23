#!/usr/bin/env python3
"""Studio/GUI wiring for the #617 representation catalog (E1).

Drives the REAL Studio server (gui.server) over HTTP on an
ephemeral port. The catalog/payload data surface is
form.dock.visual_toolbox (former-repo PR 617); this suite pins its Studio
wiring only: read-only GET endpoints, plain-English panel in the
frontend, English box stays center, no RUN SEED, no write door,
unknown/oversize/extra-parameter refusals are honest.

Regress entry: smoke() -> True, final line prints n/m.
"""
from __future__ import annotations

import json
import os
import re
import sys
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))

import gui.server as studio  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHECKS = []


def check(name, cond):
    CHECKS.append((name, bool(cond)))
    print(f"[{'PASS' if cond else 'FAIL'}] {name}")


def _req(base, method, path, headers=None):
    req = urllib.request.Request(base + path, method=method,
                                 headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=30) as res:
            return res.status, res.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8")


def _json(base, path):
    status, text = _req(base, "GET", path)
    try:
        return status, json.loads(text)
    except ValueError:
        return status, {"ok": False, "error": "not json: " + text[:120]}


def run_all():
    server = ThreadingHTTPServer(("127.0.0.1", 0), studio._Handler)
    base = "http://127.0.0.1:%d" % server.server_address[1]
    thread = threading.Thread(target=server.serve_forever,
                              daemon=True)
    thread.start()
    try:
        status, cat = _json(base, "/api/representations")
        check("catalog 200 ok", status == 200 and cat.get("ok"))
        reps = cat.get("representations") or []
        check("catalog 14 entries", len(reps) == 14)
        check("catalog ids exact", {r["id"] for r in reps} == {
            "flower_of_life", "sacred_geometry", "verita",
            "harmonic_plane", "harmonic_core", "graph_harmony",
            "graph_tree", "room", "sky", "psalm_matrix",
            "plane_svg", "fourier", "sonification", "live_visual"})
        check("catalog all resolved real modules",
              len(reps) == 14 and all(r.get("resolved") for r in reps))
        check("catalog plain-English labels",
              len(reps) == 14 and all(r.get("label") and r.get("description")
                  for r in reps))
        status2, cat2 = _json(base, "/api/representations")
        check("catalog read-only repeat identical",
              status2 == 200 and cat2 == cat)

        status, flower = _json(
            base, "/api/representation?id=flower_of_life&rings=1")
        check("flower payload real geometry",
              status == 200 and flower.get("ok")
              and flower["data"]["kind"] == "flower_of_life"
              and flower["data"]["center_count"] == 7)
        status, harm = _json(
            base, "/api/representation?id=harmonic_plane&size=4")
        check("harmonic plane payload",
              status == 200 and harm.get("ok")
              and len(harm["data"]["cells"]) == 16)
        for rep_id in ("room", "sky", "verita", "graph_tree",
                       "plane_svg", "live_visual"):
            status, payload = _json(
                base, "/api/representation?id=" + rep_id)
            check("payload ok: " + rep_id,
                  status == 200 and payload.get("ok"))
        status, psalm = _json(
            base, "/api/representation?id=psalm_matrix"
                  "&owner=Operator")
        check("psalm payload read-only roster",
              status == 200 and psalm.get("ok"))

        status, bad = _json(base, "/api/representation?id=nope")
        check("unknown representation refused",
              status == 404 and not bad.get("ok"))
        status, bad = _json(
            base, "/api/representation?id=flower_of_life&rings=99")
        check("oversize rings refused not clamped",
              status == 400 and not bad.get("ok"))
        status, bad = _json(
            base, "/api/representation?id=flower_of_life&rings=abc")
        check("non-integer rings refused",
              status == 400 and not bad.get("ok"))
        status, bad = _json(
            base, "/api/representation?id=room&execute=1")
        check("extra parameter refused (no smuggled opts)",
              status == 400 and not bad.get("ok"))
        status, bad = _json(base, "/api/representations?x=1")
        check("catalog extra parameter refused",
              status == 400 and not bad.get("ok"))
        status, bad = _json(base, "/api/representation")
        check("missing id refused",
              status == 400 and not bad.get("ok"))
        status, _ = _req(base, "POST", "/api/representations")
        check("no write door on catalog (POST refused)",
              status in (400, 401, 403, 404, 415))
        status, _ = _req(base, "GET", "/api/representations",
                         headers={"Host": "evil.example"})
        check("host guard covers catalog", status == 403)

        status, index = _req(base, "GET", "/")
        check("index serves ways-to-see panel",
              status == 200 and 'id="representations"' in index
              and 'id="representation-view"' in index
              and "WAYS TO SEE IT" in index)
        check("english box stays center",
              "SAY IT IN ENGLISH" in index
              and 'id="english-input"' in index)
        check("no RUN SEED in index", "RUN SEED" not in index)
        status, app = _req(base, "GET", "/app.js")
        check("app.js loads catalog endpoint",
              status == 200 and "/api/representations" in app
              and "/api/representation?id=" in app)
        check("no RUN SEED in app.js", "RUN SEED" not in app)
        section = app[app.find("async function loadRepresentations"):]
        check("payload rendered textContent-only",
              "textContent" in section
              and "innerHTML" not in section)
        with open(os.path.join(ROOT, "gui", "server.py"),
                  encoding="utf-8") as fh:
            server_src = fh.read()
        check("server wires visual_toolbox catalog",
              "visual_toolbox" in server_src
              and "representation_catalog" in server_src
              and "representation_payload" in server_src)
        check("no RUN SEED in server", "RUN SEED" not in server_src)
    finally:
        server.shutdown()
        server.server_close()


def smoke() -> bool:
    CHECKS.clear()
    try:
        run_all()
    except Exception as exc:  # a crash is a failure, never a pass
        print("STUDIO-VISUAL-WIRING SMOKE FAILED: %s: %s"
              % (type(exc).__name__, exc))
        return False
    passed = sum(1 for _, ok in CHECKS if ok)
    print("STUDIO-VISUAL-WIRING: %d/%d %s"
          % (passed, len(CHECKS),
             "GREEN" if passed == len(CHECKS) else "FAIL"))
    return passed == len(CHECKS) and bool(CHECKS)


if __name__ == "__main__":
    sys.exit(0 if smoke() else 1)
