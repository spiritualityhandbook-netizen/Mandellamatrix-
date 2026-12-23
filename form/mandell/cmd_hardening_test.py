#!/usr/bin/env python3
"""Live /cmd hardening regression (MPC-011 close, §0).

Bounded hardening: default-deny unauthorized cross-origin command
execution, preserve localhost operation, no wildcard ACAO, no oversized
auth system. No browser exploit is claimed.

- missing Origin (curl/local scripts) + live token -> allowed (200)
- no live token -> 401 denied (token lock), whatever the Origin
- server's own origin -> allowed (200)
- foreign origin -> 403 denied
- other localhost port -> 403 denied
- no Access-Control-Allow-Origin: * on responses
"""
from __future__ import annotations

import sys
import os
import json
import re
import urllib.request
import urllib.error

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from form.open import open_program
from form.dell_matrix import live_visual

CHECKS = []


def check(name, cond):
    CHECKS.append((name, bool(cond)))
    print(f"[{'PASS' if cond else 'FAIL'}] {name}")
    if not cond:
        raise AssertionError(name)


def _token(port):
    """Per-launch live token from the served page meta, as the UI
    obtains it; /cmd requires it as X-Live-Token (token lock)."""
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=10) as r:
        html = r.read().decode()
    m = re.search(r'name="live-token"\s+content="([^"]+)"', html)
    assert m, "live-token meta not found on served page"
    return m.group(1)


def _post(port, origin, token=None):
    data = json.dumps({"cmd": "create an idea called hz_probe"}).encode()
    headers = {"Content-Type": "application/json"}
    if token:
        headers["X-Live-Token"] = token
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/cmd", data=data, headers=headers,
    )
    if origin:
        req.add_header("Origin", origin)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, r.headers.get("Access-Control-Allow-Origin")
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Access-Control-Allow-Origin")


def run_all():
    p = open_program("HZReg")
    info = live_visual.start_live(p, port=18773, background=True)
    port = info["port"]
    try:
        token = _token(port)
        s, _ = _post(port, None)
        check("no token denied 401 (token lock)", s == 401)
        s, _ = _post(port, f"http://127.0.0.1:{port}")
        check("own origin without token denied 401", s == 401)
        s, _ = _post(port, None, token)
        check("missing Origin allowed with token (localhost operation)", s == 200)
        s, _ = _post(port, f"http://127.0.0.1:{port}", token)
        check("own origin allowed", s == 200)
        s, _ = _post(port, f"http://localhost:{port}", token)
        check("localhost origin allowed", s == 200)
        s, _ = _post(port, "http://evil.example", token)
        check("foreign origin denied 403", s == 403)
        s, _ = _post(port, "http://127.0.0.1:19999", token)
        check("other-port origin denied 403", s == 403)
        _, acao = _post(port, None, token)
        check("no wildcard ACAO", acao != "*")
    finally:
        try:
            live_visual._LIVE_SERVER.shutdown()
        except Exception:
            pass

    print(f"CMD-HARDENING: {sum(1 for _, c in CHECKS if c)}/{len(CHECKS)} GREEN")


def smoke() -> bool:
    """Regress entry point: run all checks, return True on success."""
    try:
        run_all()
        return True
    except Exception as e:
        print(f"CMD-HARDENING SMOKE FAILED: {e}")
        return False


if __name__ == "__main__":
    run_all()
