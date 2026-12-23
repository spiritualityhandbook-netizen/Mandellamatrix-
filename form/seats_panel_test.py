#!/usr/bin/env python3
"""Studio seats panel + principal identity checks (gui partition).

Sandboxed, no network: identity resolution is exercised against a
throwaway registry in a temp dir; the static page is checked for
the seats panel wiring (add/remove forms -> token-checked
POST /api/seats) and accessibility invariants (labels, aria-live,
contrast, reduced-motion).

    python3 -B form/seats_panel_test.py
    (moved from gui/ so regress discovery + the coverage census,
    both form/-scoped, register it; gui/seats_panel_test.py is a
    shim at the old path, the english_dock precedent.)
"""
from __future__ import annotations

import contextlib
import io
import os
import re
import sys
import tempfile

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

CHECKS = []


def check(name, cond):
    CHECKS.append((name, bool(cond)))
    print(("PASS " if cond else "FAIL ") + name)


def _read(rel):
    with open(os.path.join(_ROOT, rel), encoding="utf-8") as fh:
        return fh.read()


def _contrast(fg, bg):
    def lum(h):
        chans = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        chans = [c / 12.92 if c <= 0.03928
                 else ((c + 0.055) / 1.055) ** 2.4 for c in chans]
        return 0.2126 * chans[0] + 0.7152 * chans[1] + 0.0722 * chans[2]
    hi, lo = sorted((lum(fg), lum(bg)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def main():
    import gui.server as server
    from form.principals import Registry

    tmp = tempfile.mkdtemp(prefix="seats-panel-test-")
    reg_path = os.path.join(tmp, "principals.json")
    server._REGISTRY_PATH = reg_path
    server._ACTIVE_PRINCIPAL = None

    # --- identity: no invented principal -------------------------
    principal, status, _ = server._principal_from({})
    check("no registry + none active refuses 409 (no invented Operator)",
          principal is None and status == 409)
    principal, status, error = server._principal_from({}, {"owner": "Ace"})
    check("typed owner field refuses 400 naming the retirement",
          principal is None and status == 400 and "retired" in error)
    principal, status, _ = server._principal_from({"owner": ["Ace"]})
    check("typed owner query refuses 400",
          principal is None and status == 400)
    principal, status, _ = server._select_principal("ghost")
    check("selecting an unregistered handle refuses 404",
          principal is None and status == 404)
    principal, status, _ = server._select_principal("")
    check("selecting an empty handle refuses 400",
          principal is None and status == 400)
    with contextlib.redirect_stderr(io.StringIO()):
        rc = server.main(["--principal", "ghost"])
    check("--principal with unknown handle refuses to start (rc 2)",
          rc == 2)
    try:
        with contextlib.redirect_stderr(io.StringIO()):
            server.main(["--owner", "Ace"])
        rc = None
    except SystemExit as exc:
        rc = exc.code
    check("--owner flag is gone (argparse refuses, rc 2)", rc == 2)

    reg = Registry(reg_path)
    reg.signup("ace", "Ace", claim_owner=True)
    reg.signup("bea", "Bea")
    reg.add_seat("ace", "Keeper", "Anthropic / Muse", "proposer")

    principal, status, _ = server._select_principal("ace")
    check("registered owner principal selects",
          principal["handle"] == "ace" and status == 200
          and server._ACTIVE_PRINCIPAL == "ace")
    principal, status, _ = server._principal_from({})
    check("active principal applies when none is named",
          principal["handle"] == "ace")
    principal, status, _ = server._principal_from(
        {}, {"principal": "bea"})
    check("explicit registered principal resolves per-request",
          principal["handle"] == "bea")
    principal, status, _ = server._principal_from(
        {"principal": ["ghost"]})
    check("explicit unknown principal refuses 404",
          principal is None and status == 404)
    view = server._principal_view(server._active_principal())
    check("principal view carries handle/display/is_owner only",
          view == {"handle": "ace", "display_name": "Ace",
                   "is_owner": True})

    class _Prog:
        core_ii = None
        forces = None
        history = []
    snap = server._state_snapshot(_Prog(), server._active_principal())
    check("state snapshot names the principal, not a typed owner",
          snap["principal"]["handle"] == "ace" and "owner" not in snap)

    # --- seats data the panel renders ----------------------------
    principals = server._registry().principals()
    check("seats payload lists principals with seats",
          [p["handle"] for p in principals] == ["ace", "bea"]
          and principals[0]["seats"][0]["role"] == "proposer")

    # --- static page: panel, forms, a11y -------------------------
    html = _read("gui/static/index.html")
    js = _read("gui/static/app.js")
    css = _read("gui/static/style.css")
    server_src = _read("gui/server.py")

    check("seats panel + add form + status live region in page",
          all(x in html for x in ('id="seats-list"',
                                  'id="seat-add-form"',
                                  'id="seats-status"',
                                  'aria-live="polite"')))
    check("principal selector replaces typed owner input",
          'id="principal-select"' in html
          and "owner-input" not in html and "owner-apply" not in js)
    ids = re.findall(r'<(?:input|select|textarea)[^>]*\bid="([^"]+)"',
                     html)
    labelled = set(re.findall(r'<label[^>]*\bfor="([^"]+)"', html))
    check("every form control has a <label for> (%s)" % ", ".join(ids),
          bool(ids) and all(i in labelled for i in ids))
    check("aria-live regions: status, reading, verdict, seats",
          html.count('aria-live="polite"') >= 4)
    check("tabs carry tablist/tab/tabpanel semantics",
          'role="tablist"' in html and html.count('role="tab"') == 3
          and html.count('role="tabpanel"') == 3
          and 'aria-selected' in js)
    check("skip link present", 'class="skip-link"' in html)
    check("add/remove seat forms POST /api/seats via token api()",
          'api("/api/seats"' in js and "submitSeatAdd" in js
          and "submitSeatRemove" in js
          and '"X-Studio-Token": STUDIO_TOKEN' in js
          and 'action: "add"' in js and 'action: "remove"' in js)
    check("registry text rendered via textContent (no innerHTML names)",
          "name.textContent = p.display_name" in js
          and "label.textContent = seat.name" in js)
    check("no typed-string identity left in gui server/page/js",
          "--owner" not in server_src and '"Operator"' not in js
          and "_ACTIVE_OWNER" not in server_src)
    check("reduced-motion media query disables animation/transition",
          "@media (prefers-reduced-motion: reduce)" in css
          and "animation: none !important" in css)
    check("global visible focus ring", ":focus-visible" in css)

    vars_ = dict(re.findall(r"--([\w-]+):\s*(#[0-9a-fA-F]{6});", css))
    for fg in ("faint", "dim", "ink"):
        ratio = _contrast(vars_[fg], vars_["panel"])
        check("--%s on --panel contrast %.2f:1 >= 4.5" % (fg, ratio),
              ratio >= 4.5)

    failed = [n for n, ok in CHECKS if not ok]
    print("\n%d/%d checks pass" % (len(CHECKS) - len(failed),
                                   len(CHECKS)))
    return 1 if failed else 0



def smoke() -> bool:
    """Regress entry (form.regress): True iff every check passes."""
    CHECKS.clear()
    return main() == 0


if __name__ == "__main__":
    sys.exit(main())
