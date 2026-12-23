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

## Remaining test failures (20 RED, triaged)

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
