#!/usr/bin/env python3
"""Wave4-visual pinned tests: one design language across app.css,
fp_world.html and visual.py — token parity, >=4.5:1 text contrast,
CSS validity smoke, labels/aria-live/reduced-motion, responsive steps.
Pure text checks; imports no application code."""
import pathlib
import re

_HERE = pathlib.Path(__file__).resolve().parent
_ASSETS = _HERE / "assets"

TEXT_TOKENS = ["--text", "--muted", "--heading", "--accent", "--accent2",
               "--ok", "--warn", "--danger", "--code"]
SURFACE_TOKENS = ["--bg", "--panel", "--panel2", "--surface", "--surface2",
                  "--surface-hover", "--surface-active", "--inset", "--code-bg"]
SHARED_TOKENS = TEXT_TOKENS + SURFACE_TOKENS + [
    "--line", "--primary", "--primary2", "--on-primary"]


def _read(p):
    return p.read_text(encoding="utf-8")


def _tokens(css):
    return dict(re.findall(r"(--[a-z0-9-]+)\s*:\s*(#[0-9a-fA-F]{6})\s*;", css))


def _lum(hex6):
    r, g, b = (int(hex6[i:i + 2], 16) / 255 for i in (1, 3, 5))
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def _contrast(a, b):
    x, y = _lum(a), _lum(b)
    return (max(x, y) + 0.05) / (min(x, y) + 0.05)


def smoke() -> bool:
    print("=== DESIGN TOKENS (Wave4-visual) SMOKE ===")
    r = []

    def rec(name, ok, detail=""):
        print(f"[{len(r) + 1}] {name}: {'PASS' if ok else 'FAIL'}"
              + (f" | {detail}" if detail else ""))
        r.append(bool(ok))

    app = _read(_ASSETS / "css" / "app.css")
    fp = _read(_ASSETS / "fp_world.html")
    visual = _read(_HERE / "visual.py")
    core = _read(_ASSETS / "js" / "core.js")
    pages = {p.name: _read(p) for p in sorted((_ASSETS / "pages").glob("*.html"))}
    pages["menu.html"] = _read(_ASSETS / "menu.html")

    app_t, fp_t, vis_t = _tokens(app), _tokens(fp), _tokens(visual)
    rec("shared tokens defined in app.css",
        all(k in app_t for k in SHARED_TOKENS),
        ",".join(k for k in SHARED_TOKENS if k not in app_t))
    rec("fp_world tokens identical to app.css",
        all(fp_t.get(k) == app_t[k] for k in SHARED_TOKENS))
    rec("visual.py tokens identical to app.css",
        all(vis_t.get(k) == app_t[k] for k in SHARED_TOKENS
            if k not in ("--surface", "--surface2", "--surface-hover",
                         "--surface-active", "--inset", "--code-bg",
                         "--panel2", "--heading"))
        and vis_t.get("--card") == app_t["--surface"])

    worst = min((_contrast(app_t[t], app_t[s]), t, s)
                for t in TEXT_TOKENS for s in SURFACE_TOKENS)
    rec("every text token >=4.5:1 on every surface", worst[0] >= 4.5,
        f"worst {worst[1]} on {worst[2]} = {worst[0]:.2f}:1")
    prim = min(_contrast(app_t["--on-primary"], app_t[k])
               for k in ("--primary", "--primary2"))
    rec("primary button text >=4.5:1 on both gradient stops", prim >= 4.5,
        f"{prim:.2f}:1")
    rec("placeholder uses muted token (not UA default)",
        "::placeholder{color:var(--muted)" in app
        and "::placeholder{color:var(--muted)" in fp)

    for name, css in (("app.css", app), ("fp_world", fp)):
        body = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
        rec(f"{name} braces balanced, no glued declarations",
            body.count("{") == body.count("}")
            and not re.search(r"margin:0[a-z-]+\s*:", body)
            and "0max-height" not in body)
    loops = (_read(_HERE / "visual_evolve_loop.py")
             + _read(_HERE / "page_enhance_loop.py"))
    rec("no retired low-contrast hexes in assets/visual/enhance loops",
        not re.search(r"#(8b97ab|5b9dff|4f8fff|6d7f9c|5c6575|9aa3b2)\b",
                      app + fp + core + visual + loops
                      + "".join(pages.values()),
                      re.I))

    rec("prefers-reduced-motion in app.css, fp_world, visual.py",
        all("prefers-reduced-motion" in x for x in (app, fp, visual)))
    rec("forced-colors guard in app.css and fp_world",
        "forced-colors" in app and "forced-colors" in fp)

    unlabeled = []
    for name, html in list(pages.items()) + [("fp_world.html", fp)]:
        labels = set(re.findall(r'<label[^>]+for="([^"]+)"', html))
        for tag in re.findall(r"<(?:input|select|textarea)\b[^>]*>", html):
            m = re.search(r'id="([^"]+)"', tag)
            if "aria-label=" not in tag and not (m and m.group(1) in labels):
                unlabeled.append(f"{name}:{tag[:60]}")
    rec("every input/select/textarea has a label", not unlabeled,
        "; ".join(unlabeled))

    rec("toast + command output are live regions",
        "aria-live" in core and 'id="toast" role="status" aria-live="polite"' in fp
        and all('aria-live="polite"' in h for n, h in pages.items()
                if 'id="out"' in h))
    rec("canvases named for assistive tech",
        all('role="img" aria-label=' in h
            for h in list(pages.values()) + [fp] if "<canvas" in h))

    rec("grids step down instead of cliff-collapsing",
        "@media(max-width:1024px){.grid-3" in app
        and "@media(max-width:560px){.grid-3" in app
        and "minmax(min(240px,100%),1fr)" in app
        and "@media(max-width:1280px)" in fp
        and "grid-template-rows:auto minmax(0,1fr) auto" in fp
        and "grid-template-rows:auto 1fr auto" in app
        and "position:fixed;inset:52px" not in pages["walk.html"]
        and "@media (max-width: 1100px)" in visual
        and "@media (max-width: 700px)" in visual)

    print(f"design_tokens: {sum(r)}/{len(r)} passed")
    return all(r)


if __name__ == "__main__":
    raise SystemExit(0 if smoke() else 1)
