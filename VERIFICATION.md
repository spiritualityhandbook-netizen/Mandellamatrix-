# Mandellamatrix runtime verification — 2026-12-23

Method: all execution inside `/opt/hatch/bin/run-sandboxed` (no network,
private home/tmp, credential env vars stripped), staging copied to a
scratch tree per run. Nothing ran on the host; no real keys/state.

## Results

| Check | Result |
|---|---|
| Install smoke (`scripts/install_smoke.py`) | PASS (Python 3.12.3, launch --help, imports) |
| `launch.py --help` / `-m form --help` | PASS exit 0, usage, no state created |
| Unknown flag `launch.py --bogus` | PASS exit 2 |
| Unknown flag `-m form --bogus` | FAIL → FIXED (was exit 0 status render; now exit 2) |
| First-success loop (create→grow→proposals→confirm all→look→save→quit) | PASS, saved ideas=3 |
| Reopen persistence | FAIL → FIXED (was ideas=1, saved idea lost; `launch.py` now auto-loads saved state; reopen ideas=3, test idea present) |
| live_visual auth (loopback in sandbox) | PASS: foreign Host 403, no token 401, with token 200, wrong Content-Type 415, oversized 413, cmd without token 401 |
| `start_live(port=0)` reporting | FAIL → FIXED (reported port 0; now reports actual bound port) |
| give_blank refusal | PASS exit 2, state bytes unchanged (hash-verified) |
| give_blank `--yes-reset` | PASS |
| Test baseline (`python -m form.regress`, single pass) | PARTIAL: 268 OK / 20 RED when the run was interrupted by a runtime restart near the end (no summary line); counts are from per-entry OK/RED lines in the log |

## Fixes applied in staging (not yet pushed)

1. `form/__main__.py` — unknown options exit 2 instead of rendering status.
2. `launch.py` — auto-load saved owner state when it exists (README promise).
3. `form/dell_matrix/live_visual.py` — report actual bound port.
4. `form/regress.py` — removed 9 phantom registry entries for excluded
   modules (accept, invariants, step3_security, regress_capture, ancient,
   muse_space ×2, census ×2); deleted orphan `census_standdown_test.py`
   and `census_unify_test.py`; launcher `.command` exec bit restored.

## Remaining test failures (20 RED, triaged) — SUPERSEDED

Superseded by "Final verification" below: Wave1-tests resolved this
triage per-entry. Kept for provenance.

- Orphan tests importing excluded modules (worldwide, accept,
  census_standdown): lineage_semantic_closure, cdpc_i, program_strength,
  p11_satellites, p12_closure, pp2b_rulings, trace_disclosure_t7.
  Decision needed: restore the excluded component or delete its tests.
  Severity: medium (test-tree coherence, not product runtime).
- Auth-era tests predating the token lock: live_response_integrity (401),
  cmd_hardening (expects missing-Origin allowed), show_render_directive
  (HTTP 500 — investigate). Severity: medium; update tests to present the
  token, root-cause the 500.
- Missing excluded doc: fcnd_i (form/SISTER_SETUP.md). Low.
- four_way_equivalence KeyError 'seed'. Medium, unexplained.
- daf09_timeout_tree: pidfd/process-tree assertions fail inside the
  sandbox environment; may pass on a normal host/CI. Low (environment).
- regress_coverage: phantom/allowlist lists now partly cleaned by fix 4;
  re-run to confirm. launchers_test: exec bit fixed in staging; note the
  contents-API push may not preserve git mode 100755 — verify after push.

## Not verified

Windows/macOS launchers, clean-machine install, GUI Studio browser flow,
full regress completion (interrupted), `--twice`/reverse-order passes.

## Final verification (partition C) — 2026-12-23

Re-ran the public-door battery on the post-wave tree, sandboxed only
(`/opt/hatch/bin/run-sandboxed`, scratch copy, fresh
`MANDELLAMATRIX_STATE_DIR` per group, no network/credentials):
**46/47 checks pass, 1 FAIL** (below).

| Group | Result |
|---|---|
| Install smoke (`scripts/install_smoke.py`) | PASS 6/6 lines (Python 3.12.3, --help/--version, unknown flag exit 2, imports) |
| First-success loop | PASS 5/5 (create→grow→proposals→confirm all→look→save→quit, ideas=3, state outside package) |
| Reopen persistence | PASS 4/4 (loaded session, ideas=3, test idea present) |
| live_visual auth matrix | PASS 12/12 (page 200 + token injected; foreign Host 403; /state no/wrong token 401, with token 200; /cmd no token 401, wrong Content-Type 415, oversized 413, foreign Origin 403, with token 200; port=0 reports actual bound port) |
| Principals (`form.principals_test`) | PASS 30/30 |
| Front-door seat flow (CLI) | PASS 13/14 — signup owner+peer, seat add proposer/checker, seat list, whoami, duplicate/reserved signup refused, seat remove; 1 FAIL in REPL (below) |
| give_blank guard | PASS 10/10 (no --yes-reset exit 2 + state hash unchanged; no owner/guest exit 2 + unchanged; unregistered owner refused + unchanged; --yes-reset succeeds and state changes) |
| `form.journey_crash_test` (spot re-run) | PASS 30/30 |

### Wave results consolidated (from WAVE_LOG.md, all sandboxed)

- Wave1-tests: all 20 originally-RED entries dispositioned and green
  per-entry (orphans restored minimally or tests updated; auth-era
  tests present the token; structured `REGRESS_ENTRY_VERDICT_JSON`
  verdicts replace output-scraping, pinned 5/5; daf09 13/13 run +
  18 explicit SKIP, no /proc in sandbox). Coverage slice baseline
  31.9% (stdlib trace, representative slice only).
- Wave2-identity-core: `identity_core_test` 36/36, principals 30/30;
  owner must be registered principal or explicit guest.
  Final-integration-A: launch/repl guest fallback (no typed
  "Operator"), gui_api 35/35, journey_views 29/29, journey_crash
  30/30. Regress harness now sets `MANDELLAMATRIX_STATE_DIR` per
  child (isolation flag from Wave3 closed in code).
- Wave2-gui-seats: Studio seats panel + principal-only identity in
  gui, `gui/seats_panel_test.py` 28/28; not browser-verified.
- Wave3-packaging: one CLI door, state in `~/.mandellamatrix/state`,
  42/42 checks incl. offline pip install + wheel contents.
- Wave4-repl-ux: autosave/dirty-quit guard, plain receipts, unified
  help; `repl_ux_wave4_test` 92/92.
- Wave4-visual: design tokens/contrast/a11y, `design_tokens_test`
  15/15. Wave5-components: registry freeze, hcn/llm/duobeta honesty;
  r2_registry 370/370, compositional_ledger 27/27, i04 14/14,
  organ_health 21/21.

## Remaining RED / blockers (honest, current)

1. **REPL `whoami`/`seat` broken for a registered principal whose
   display name ≠ handle** (the 1 FAIL above, reproduced twice).
   `launch.py fvowner` welcomes "FV Owner (fvowner)", but REPL
   `whoami` says "running as 'FV Owner', not a registered
   principal" and `seat list` refuses ("Sign up first… relaunch
   with your handle"). Cause: `form/repl.py` looks up
   `reg.get(p.owner)` where `p.owner` is the display name, not the
   handle. CLI signup/seat/whoami all work; only the REPL identity
   commands are affected. Severity: medium (front-door promise in
   README/JOIN). Not fixed here — read-mostly partition.
2. **Full regression has never completed end-to-end** (multi-hour
   serial gate). Evidence is per-entry/per-suite greens above plus
   the original partial 268 OK / 20 RED run; there is no full-run
   summary line, and `--twice`/reverse-order passes are unrun.
   The suite must not be called green.
3. **Clean-machine install, Windows/macOS launchers, and Studio
   GUI browser flow remain unverified** (no clean OS account, no
   live browser run; seats panel is test-verified only). No real
   screenshots exist, only the labeled text transcript.
4. **Identity is still a local registry, not authentication**, and
   display-name owners still key state files (handle
   canonicalization would orphan existing state; not done). A
   principal whose display name is literally `guest`/`guest:x` is
   shadowed by guest resolution.
5. **Wheel still ships in-package `*_test.py` files** (~3.5 MB);
   wheel allowlist is Phase 7 work, not done.
6. **Owner certification pending** — nothing here is certified;
   "prerelease, public and experimental" remains the strongest
   accurate claim (PRERELEASE_GATE.md).
