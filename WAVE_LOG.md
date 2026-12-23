# Wave log

## Wave4-docs — 2026-12-23
Docs only, no code edited. Added docs/VOCABULARY.md (≤12 core terms,
alias layer Nursery=review queue etc., starter-12 operators grounded
in form/mandell/registry.py), docs/SCREENSHOTS.md (honest placeholders
+ exact capture instructions; no real screenshots), and a real
sandboxed first-success text capture at
docs/captures/first-success-transcript.txt (exit 0, reopen ideas=3).
Added PRERELEASE_GATE.md checklist with evidence links per item.
Refreshed README.md, LIMITATIONS.md, JOIN.md, docs/CLAIMS.md
(Wave4 rows dated 2026-12-23, expiry 2027-02-06; identity/CLI/test
claims downgraded or corrected to match VERIFICATION.md/FRONT_DOOR.md).

## Wave4-visual — form/dell_matrix design system

- **CSS validity:** rewrote `assets/css/app.css` clean (was: duplicated header/rules and a malformed `pre,.mono-out` block — nested `::selection` plus glued `margin:0max-height:55vh` that silently dropped declarations). Deduped fp_world focus rules. Brace/declaration checks pinned in test.
- **One design language:** single token set in `app.css :root` (bg/panel/surface×5/inset/code-bg/line/text/muted/heading/accent/accent2/ok/warn/danger/code/primary/on-primary/radius/font/mono), mirrored byte-identical in `fp_world.html` and `visual.py` (its divergent `#0a0b0e/#5b8def/#3cb371` palette and skin colors aligned to core.js SKIN). Hardcoded text colors replaced with tokens where they duplicated them.
- **Contrast ≥4.5:1:** muted `#8b97ab→#a9b6c9`, accent `#5b9dff→#8fbcff`, danger `#f87171→#fca5a5`, wall coord `#6d7f9c` (3.3–4.4:1) → muted, visual.py credit/SVG `#5c6575` (~2.9:1) → muted, primary button white-on-`#4f8fff` (3.13:1) → gradient `#3568c9→#2b57ad` (worst stop 5.28:1), copy-btn likewise, `::placeholder` pinned to muted, opacity-dimmed hint/stats → muted, disabled opacity .45→.65. Worst text-token/surface pair now 6.29:1.
- **Labels / aria-live / reduced-motion:** every input/select in assets now has an sr-only `<label>` (was placeholder-only); toast (core.js + fp_world) `role=status aria-live=polite`, offline banner `role=alert`, all `#out`/detail/page-body outputs, sync-adjacent counts, lattice selection, menu stats, visual.py cmd-text/filter-status are polite live regions; canvases `role=img` + aria-label; dialogs `aria-labelledby`; nav `aria-label` + `aria-current=page`; icon-only dpad buttons get sr-only names, spacers removed from tab order. `prefers-reduced-motion` (incl. fp step/turn/pulse/breathe animations) and `forced-colors` guards in app.css + fp_world (+ reduced-motion in visual.py).
- **Responsive cliff fix:** shell/topbar rows `52px→auto` and fp app `48px/32px→auto` (wrapped nav/actions were clipped by fixed rows + `overflow:hidden`); walk.html fixed `inset:52px` frame → flex column; `.grid-3` 3→2→1 (1024/560px) instead of 3→1 at 900px, `.grid-2` at 720px; menu `minmax(min(240px,100%),1fr)` (no overflow <276px); fp side columns narrow at 1280px before hiding at 1100px, ≤640px HUD/minimap/compass shrink; lattice layout 320→260→1col steps; visual.py layout 3→2+span→1; cmdbar/fields `min-width:0` + wrap; nature canvas aspect-ratio instead of fixed 420px height.
- **Verify:** new `form/dell_matrix/design_tokens_test.py` (pure text checks, no app imports) — 15/15 PASS via `/opt/hatch/bin/run-sandboxed`; `visual.py` compile OK (pre-existing `SyntaxWarning` line 643 untouched), `core.js` `node --check` OK, both sandboxed. No gui/, repl, launch, or live_visual auth touched.
- **Residual (out of partition / noted):** `visual_evolve_loop.py`/`page_enhance_loop.py` patch-strings still embed retired hexes (`#5b9dff` etc.) and could reintroduce them if re-run; nature_code canvas shape fills (`#9cf/#7f8/#6f6`) are decorative non-text on dark, left as-is; border `--line` is decorative (not ≥3:1 non-text) — text contrast only per brief.

## Wave2-gui-seats — 2026-12-23
gui/ only. Studio seats panel: static page renders GET /api/seats
(principals, owner/active badges, seats with role + provider/model
label, textContent-only) with add-seat form and per-seat remove
forms POSTing /api/seats through the token-checked api() path;
empty registry names `launch.py signup` instead of faking signup.
Typed-string identity removed from gui: `--owner`/`_ACTIVE_OWNER`/
owner text input gone; `--principal HANDLE` (unknown handle refuses
to start, default = registry owner principal else none selected),
transport principal selector, and `/api/owner` (GET active+list,
POST {handle}) resolve only against form.principals; legacy typed
`owner` field/query refuses 400, unknown principal 404, none-active
409. Program/Nursery/lock key is now the unique handle (display
names are not unique); pre-registry typed-name programs are NOT
silently adopted — migration is an open item for form/. Breaking
for form/ callers: `--owner`, `?owner=`/{"owner":…}, and
state.owner (now state.principal{handle,display_name,is_owner})
need updating (gui_api_test, journey_views_test seen using them).
A11y: labels for every control, aria-live status/reading/verdict/
seats, tablist semantics + aria-selected, skip link, h1/h2 panel
headings, role=button+labels on clickable rows/cards, global
:focus-visible ring, contrast --faint #626574 (3.07:1) -> #959bb0
(6.41:1 on panel), --dim -> #aeb3c2 (8.47:1), opacity-dimmed text
removed, prefers-reduced-motion block. Verified sandboxed only
(run-sandboxed, no network): new gui/seats_panel_test.py 28/28
pass; all gui/*.py compile; node --check app.js. No live browser
run — panel interaction not browser-verified.

## Wave5-components — mandell/hcn/llm/duobeta honesty
- **mandell:** 101-999 freeze documented + enforced: `registry.validate_registry()` (run at import) refuses any `DELLS` allocation in 101-999, reserved/active overlap, or active range != 00-100. `registry_honesty_summary()` derives the breakdown that must travel with "101": 9 MESSAGE_ONLY_BARE, 7 OPERAND_THIN_ECHO, 2 honest refusals (44/47), 37 typed / 64 untyped. Same breakdown in registry docstring + `DELL_RUNTIME.md`; checks added to `r2_registry_reconciliation_test.py`.
- **hcn:** wired-half truth in `__init__.py` + new `form/hcn/README.md` (wired: census/compositional_ledger/ledger_query + contracts/ledger_index deps; stood-down/test-only: heartbeat/anatomy/organ_ledger/ledger_projection). `contracts.py` audit row corrected: organ_ledger hand-off/ledger now UNKNOWN (zero production importers), tests updated. `verify_whole` now checks parent hash, child hashes, Merkle root, declared child id/hash lists (missing/extra/duplicate/malformed), and parts/orphan counts vs catalog; verdict carries `anchored: False` / unkeyed-hash consistency-only. `compose` refuses duplicate/missing child ids. `ledger_query` doc: six fixed questions, 130 parts.
- **llm:** fake Copilot success removed — `_copilot` always `ok=False copilot_not_implemented`, `detect()["copilot"]` is False. Gemini double-billing guard: `PROVIDER_ALIASES` (aistudio=gemini, local=ollama) + `_dedupe_providers` in `call_all`/`enhance_matrix` (explicit lists too), so one Google key is one call.
- **duobeta:** counter honesty in docs/docstrings/mode string + new `form/duobeta/README.md`: generation-stamped activity ledger (counter + append-only entries), no selection/learning/evolution in this package; selfgrow = 12-seed cycler. Names kept for persistence compatibility.
- **Verify (sandboxed only, `/opt/hatch/bin/run-sandboxed`):** custom Wave5 script ALL PASS (registry freeze/summary, copilot, dedupe call counts, verify_whole tamper/extra/duplicate, duobeta counter/mode); `r2_registry_reconciliation_test` 370/370; `compositional_ledger_test` 27/27; `i04_organ_contracts_test` 14/14; `organ_health_test` 21/21. No gui/repl/launch/open/principals edited.

## Wave4-repl-ux

Partition: `form/repl.py` + help text files only (launch.py/gui/open.py untouched).

- Autosave/dirty-quit guard: dirty = hash of everything `save` would
  persist (minus timestamps/history/outcome ledger) vs baseline at
  start/last save/load. Quit at a terminal prompts save/discard/cancel;
  scripted quit and EOF/Ctrl-D autosave and say so; only explicit
  `quit discard` (or answering "no") throws work away. Declined and
  read-only lines do not trigger autosave. Autosave failure is loud and
  a failed prompt-save stays in the REPL.
- Plain-language receipts: route/flow/composite receipts now lead with
  a plain headline ("Done — Saved your work." / "I did not run that,
  so nothing changed.") and keep the technical receipt verbatim below
  under "Details (technical receipt — words explained by: help words)".
- Unified help: one source (`HELP_CATEGORIES` + `GLOSSARY` in repl.py);
  `HELP_SHORT`/`HELP_MORE` are derived, so they cannot drift. New
  `help you` (whoami/seat/signup, REPL vs CLI handle syntax) and
  `help words`/`glossary`; aliases `help whoami|seat|signup|glossary|quit`;
  bare `signup` now shows usage instead of "not understood".
- Help files aligned: new `docs/GLOSSARY.md` (mirrors `help words`,
  test-enforced), JOIN.md (REPL seat commands take no handle — the old
  "same commands" claim was wrong), README, docs/START_HERE.md,
  docs/TUTORIAL.md.
- Tests (sandboxed via run-sandboxed on a tree copy):
  `form/repl_ux_wave4_test.py` 92/92 GREEN (transcripts: dirty quit,
  EOF, discard, save-then-quit, plain receipt order, help/glossary
  consistency, tty prompt cancel/no/yes). Neighbors green:
  cn_ii_nav 20/20, semantic_route 59/59, journey_language 19/19,
  fd_consistency 24/24, repl_seed_error_visibility 13/13.
- Known intentional break: `form/journey_crash_test.py` pins "quit does
  not save; no program file" for a first session that creates+grows —
  that behavior is exactly what this wave removes; the pin needs
  updating by its owner (outside this partition).

## Wave2-identity-core — 2026-12-23

Partition: `form/open.py`, `form/give_blank.py`,
`form/seed_strong_ideas.py`, persist paths (`form/persist.py`,
`form/persist_rest.py`), registry helpers in `form/principals.py`,
new `form/identity_core_test.py`. gui/, launch.py, form/repl.py
untouched.

- Owner must be a registered principal or explicit guest:
  `principals.resolve_owner()` (handle or unique display name;
  ambiguous display refused) + `guest` / `guest:<label>` /
  `guest=True` (no permissions; `guest` handle now reserved).
  Defaults Operator/Sister/Worldwide removed everywhere in this
  partition: `Program`/`open_program`/`Program.load`/
  `persist.load`/`plant` default to guest; give_blank CLI
  requires `--owner HANDLE` or `--guest`. Smokes use labelled
  guest namespaces (`guest:smoke`, `guest:persist-v7`,
  `guest:seed-smoke`).
- Migration gate (honest): while NO principal is registered,
  unregistered owners still open (fresh installs, scripts,
  regression copy which excludes state) as
  `identity_status="unregistered"` with no permissions.
  Registering the first principal turns enforcement on: typed
  names incl. `Operator` and `""` are then refused with
  signup/guest guidance. Owner string preserved as state-file
  key (no orphaning); `principal_handle`/`is_guest`/
  `identity_status` recorded on Program and in `status()`.
- Permission checks via `principals.can()`: `Program.can/
  require(action, seat=None)`, `actor_can`/`require_permission`
  (guest = none). give_blank named actor needs `merge`
  (seats refuse); plant named actor needs `propose` (proposer
  seat ok, checker/guest refuse). Persist: load resolves
  identity before any recovery; save re-resolves and refuses
  swapped identity before writing; `list_checkpoints` gated.
- Legacy file stem kept: `_safe_owner("") == "operator"`
  (on-disk pair compatibility, pinned by
  critic_owner_collision_fixture_test) — a stem, not an
  identity/default; guest stem is distinct (`"guest"`).
- Tests (sandboxed only, run-sandboxed on a tree copy, fresh
  state): new `form.identity_core_test` 36/36;
  `form.principals_test` 30/30; open smoke 7/7; persist smoke
  12/12; seed smoke planted 4; give_blank --help/--guest ok,
  no-owner CLI exits 2; critic_owner_collision 27/27;
  owner_namespace_collision 12/12; persist_full_roundtrip
  114/114; program_save_guard 52/52.
- Remaining typed-string spots (outside partition):
  launch.py `_resolve_owner` fallback returns "Operator" and
  repl.py `run(owner="Operator")` + `getattr(p,"owner",
  "Operator")` fallbacks — once a principal is registered
  these now refuse at open/load; launch/repl owners should
  switch the fallback to explicit guest. Display-name owners
  still key state files (handle canonicalization would orphan
  existing state; not done). A principal whose display name is
  literally "guest"/"guest:x" is shadowed by guest resolution.

## Wave3-packaging — 2026-12-23
One CLI door, state out of the package, version single authority.
- CLI: `mandellamatrix` console script (pyproject [project.scripts])
  -> `launch:main`; `python3 launch.py` is the same door from a
  source checkout, `python -m form` now aliases it (old status-render
  door retired), .bat/.command launchers call launch.py (no more
  `--owner Operator`). main(argv)->int; --help/--version exit 0 and
  touch no state; unknown flags/extra args exit 2; signup/whoami/seat
  preserved. Installed runs no longer chdir into site-packages.
- State: new form/state_paths.py is the only authority —
  $MANDELLAMATRIX_STATE_DIR or ~/.mandellamatrix/state. All 17
  independent in-package definers routed through it (persist,
  nursery, principals, boards, ambient/auto-growth, blank_cube,
  visual, selfgrow, activation, meta_runtime, give_blank, exchange,
  3 enhance loops, dock http/mcp defaults); import-time makedirs
  removed from persist/nursery/blank_cube/visual/selfgrow/auto_growth
  (writers create dirs; blank_cube/visual got write-site makedirs).
  Legacy form/state migrates copy-intact on first real run via
  launch.ensure_state_dir(): never overwrites, never deletes legacy,
  marker prevents recopy; explicit env dir gets no migration.
- Version: pyproject 0.5.0a1 is the authority; form.__version__
  reads installed metadata (source fallback literal, grep-matched).
  Product-version literals now only pyproject + form/__init__
  fallback + README banner + CLAIMS row, all 0.5.0a1. Dock component
  versions (0.1.0-u6 etc.) left: protocol versions, not product.
- Packaging: launch.py ships as py-module; package-data for
  gui/static, mandell lm_table json/md, dell_matrix assets;
  MANIFEST.in prunes form/state from sdist. Wheel still ships the
  in-package *_test.py files (3.5 MB) — wheel allowlist remains
  Phase 7 work, not done here.
- Docs truth-updated minimally: README, docs/INSTALL.md,
  LIMITATIONS.md (CLI/state bullets); scripts/install_smoke.py now
  isolates state in a temp dir and checks --version/unknown-flag.
- Verified sandboxed only (run-sandboxed, clean copy, Python
  3.12.3): 42/42 checks — py_compile all files; help/version/bad-args
  create no state; migration copy-intact/no-overwrite/marker;
  env override + signup/seat/whoami; install_smoke PASS; REPL
  first-success saves outside package and reopens (idea=3);
  pip install into venv (offline, --no-build-isolation +
  system-site-packages for setuptools; a networked clean machine
  fetches the declared setuptools>=61 build backend instead),
  console script --version/--help/signup/whoami from a foreign cwd,
  no form/state in site-packages, wheel mandellamatrix-0.5.0a1 with
  entry point launch:main and no form/state.
- COORDINATION FLAG (tests harness, not edited here): form/regress.py
  isolates via a temp copy's fresh form/state, which no longer
  isolates anything — state now resolves to ~/.mandellamatrix/state
  unless MANDELLAMATRIX_STATE_DIR is set. Harness owner: set
  MANDELLAMATRIX_STATE_DIR=<temp-copy>/form/state (or a fresh temp
  dir) in the child env (regress.py env=dict(os.environ, ...) site)
  before trusting regression isolation; several suites also hardcode
  form/state paths (r3_permanent_regressions, p4_acceptance_circuit,
  confirm_crash_matrix) and need the same treatment.
- Noted, untouched (other partitions): form/dell_matrix/visual.py
  EASY_UI still writes Mandellamatrix_UI.html at repo root.

## Wave1-tests — 2026-12-23

Honest-green resolution of the VERIFICATION.md RED triage (orphan /
auth-era / harness). All execution sandboxed via
`/opt/hatch/bin/run-sandboxed`, scratch copy per run, no network.

### Dispositions (orphans)
- **Restored minimal `form/census_standdown.py`** (justified: shipped
  production code imports it — matrix_body, hcn/contracts,
  dock/psalm_standing — so exclusion broke runtime, e.g. Studio
  `/api/english` HTTP 500, not just tests). Receipts only where
  shipped headers evidence them (neuroevo, ruling4 stand-downs, HCN
  organ half); `CLASS_RECEIPTS={}`, `PARTICIPATING_WEAK=∅` honestly
  unrestored. No census instrument restored.
- **Restored minimal `form/worldwide/`** (`__init__` +
  `WORLDWIDE_IDEAS` with only code_evolution/decision_shells, fields
  mirroring code_evolution's own fallback). plant_to_dev and
  personal-profile data stay retired/excluded.
- **`form.accept` NOT restored** (vacuous door per audit):
  lineage_semantic_closure drops accept_process checks, keeps
  select_confirmable_proposal + lineage coverage.
- p11: ancient archive excluded in staging → absence is disposition,
  ARCHIVED pointer required if it ships again; `_absent` crash-proof.
  p12: stood-down organ_atlas preform.*/src legacy refs are named
  exclusions; any other missing registry module still fails.
- fcnd_i: SISTER_SETUP.md excluded (MANIFEST) → phantom-command
  checks now scan all shipped markdown instead of crashing.
- regress LIST: 3 phantom `ops.swarm.*` registrations removed.
  regress_coverage: invariants dispositioned (present⇔registered),
  stale allowlist/exemptions pruned, compositional_ledger
  except-branch exemptions added, organ_health/daf09 line shifts
  tracked; repl_ux_wave4 stub `or True` rewritten as a real stub.

### Auth-era / root causes
- live_response_integrity + cmd_hardening: fetch per-launch token
  from served page meta (as UI does), send `X-Live-Token`; added
  no-token 401 checks. Origin rules unchanged.
- show_render_directive HTTP 500 root cause: excluded
  census_standdown breaking Studio import chain (fixed by restore);
  test now surfaces server error bodies as failed checks, and uses
  registered-principal identity (`--principal`, `principal` field).
- four_way_equivalence KeyError 'seed' root cause: same 500, then
  typed-owner retirement; test registers principal handles for all
  legs and records landed errors as checks instead of KeyError.
- pp2b: state paths via `form.persist._STATE_DIR`, not hardcoded
  form/state. launchers: hermetic temp state dir, first-run signup
  flow, launch.py entry/banner expectations updated.

### Structured verdicts (form/regress.py)
- Child wrapper emits one token-bound
  `REGRESS_ENTRY_VERDICT_JSON {entry, returned, token}` line and
  exits 0 only on returned True. Entry GREEN = rc 0 + exactly one
  verdict JSON with this run's token and `returned:true`. Printed
  n/m counts are informational, never scraped. CLI prints final
  `REGRESS_VERDICT_JSON {mode, green, exit_code, ...}`; human
  OK/RED/FINAL lines and exit codes 0/1/2 unchanged (backward
  compat). New `form/regress_verdict_test.py` pins: True-without-
  count GREEN; perfect-count-but-False RED; forged verdict RED;
  early exit(0) RED; raise RED (5/5).

### daf09 pidfd sandbox disposition
- Sandbox has no /proc at all (verified), so identity/starttime
  checks cannot run there. They now record explicit SKIP (never
  vacuous pass, never code failure); `_pid_alive` falls back to
  kill(pid,0). Sandboxed: **13/13 run, 18 skipped**. On a host/CI
  with /proc all 31 run.

### Coverage baseline
- `coverage` module unavailable; stdlib `trace` on a representative
  slice (open/create/grow/confirm/render/save/reload + verdict
  parse) in scratch copy: **9,488/29,756 lines = 31.9%** across 103
  touched form/ production modules. Slice baseline only, not a
  full-regress coverage number.

### Sandboxed re-runs (affected, isolated per entry)
lineage_semantic_closure PASS · cdpc_i 27/27 · program_strength
PASS (issues=0) · p11_satellites 9/9 · p12_closure 8/8 ·
pp2b_rulings 18/18 · trace_disclosure_t7 PASS · fcnd_i 18/18 ·
live_response_integrity 7/7 · cmd_hardening 8/8 ·
show_render_directive 16/16 · four_way_equivalence 14/14 ·
regress_coverage 7/7 · launchers 14/14 · regress_verdict 5/5 ·
passk PASS · daf09 13/13 run + 18 SKIP (no /proc).
Regress CLI: `--passk form.regress_verdict_test 1` rc 0 with
REGRESS_VERDICT_JSON green; `--bogus` rc 2; `--help` rc 0.
Full regress not run (multi-hour serial gate; other waves in
flight changed identity/state surfaces mid-run — counts above are
per-entry at time of run).

### Files changed
form/regress.py, form/regress_verdict_test.py (new),
form/census_standdown.py (new), form/worldwide/__init__.py (new),
form/worldwide/WORLDWIDE_IDEAS.py (new),
form/lineage_semantic_closure_test.py,
form/mandell/{p11_satellites,p12_closure,fcnd_i,live_response_integrity,cmd_hardening,regress_coverage,launchers}_test.py,
form/show_render_directive_test.py, form/four_way_equivalence_test.py,
form/dell_matrix/pp2b_rulings_test.py, form/daf09_timeout_tree_test.py,
form/repl_ux_wave4_test.py (stub or-True fix only), WAVE_LOG.md.
No test files deleted; no registry entries deleted except the 3
phantom ops.swarm registrations.

## Final-integration-A — 2026-12-23

Integration fixes partition A (launch/repl guest fallback,
journey_crash autosave pin, gui principal API in tests).
All execution sandboxed only (`/opt/hatch/bin/run-sandboxed`,
tree copy in /tmp, fresh `MANDELLAMATRIX_STATE_DIR` per suite).

- `launch.py`: `_resolve_owner` fallback returns explicit
  `guest` (`GUEST_OWNER`) with a printed notice instead of
  typed `"Operator"` (which the identity core refuses once a
  principal is registered); `guest` / `guest:<label>` as the
  launch name passes through as explicit guest, no signup
  offer. Single-principal welcome-back and named-principal
  paths unchanged.
- `form/repl.py`: all five `owner="Operator"` defaults /
  `getattr(p, "owner", "Operator")` fallbacks now `"guest"`
  (`run()` default, `main()` default, health, containment
  subject, whoami display). Explicit `--owner NAME` unchanged.
- `form/journey_crash_test.py`: fresh-owner pin updated to
  autosave behavior — scripted `quit` with unsaved create+grow
  autosaves and says so (program file present, alpha/beta/
  welcome + proposals survive restart;
  `j12_fresh_owner_quit_autosaves_and_reopens`). The old
  nursery-only boundary control is preserved via explicit
  `quit discard` (`j12_fresh_owner_quit_discard_still_opens`,
  +1 check). Docstring grounded-behavior/Defect-2 notes updated.
- `form/gui_api_test.py` + `form/journey_views_test.py`:
  gui principal API throughout — unique registered handles
  per run, `--principal HANDLE`, `{"principal": …}` /
  `{"handle": …}` for `/api/owner`, `?principal=`,
  `state.principal.handle` with `"owner" not in state`;
  no gui `--owner` / `?owner=` / `{"owner": …}` / `state.owner`
  / `_ACTIVE_OWNER` (REPL `--owner` legs unchanged).
  gui_api cleanup now resolves state via
  `form.state_paths.state_dir()`; its English-examples
  extraction is scoped to `#english-examples` (seat-role
  `<option>` values were being landed as English and failing).
  journey_views isolation check renamed
  `j13_studio_principal_isolation` (foreign principal empty,
  first intact).
- Verified sandboxed: launch/repl guest probes — fresh-state
  launch as guest, signup ace (owner) + bea, multi-principal
  no-name launch falls back to guest (whoami: running as
  'guest'), `launch.py guest:probe`, `python3 -m form.repl`
  default guest — all exit 0, no Operator identity;
  `form.gui_api_test` 35/35; `form.journey_views_test` 29/29;
  `form.journey_crash_test` 30/30; py_compile of all five
  changed code/test files OK.

## Final-verification — 2026-12-23

Partition C, read-mostly (docs only: VERIFICATION.md,
PRERELEASE_GATE.md, LIMITATIONS.md, README.md, this log). All
execution sandboxed via `/opt/hatch/bin/run-sandboxed`, scratch copy
of the post-wave tree, fresh `MANDELLAMATRIX_STATE_DIR` per group,
no network/credentials. Public-door battery **46/47 pass**:
install smoke 6/6 lines; first-success 5/5 (ideas=3, state outside
package); reopen 4/4; live_visual auth matrix 12/12 (foreign Host
403, no/wrong token 401, token 200, wrong Content-Type 415,
oversized 413, foreign Origin 403, port=0 reports actual port);
principals 30/30; front-door CLI seat flow 13/14 (signup owner+peer,
seat add/list/remove, whoami, duplicate/reserved refused);
give_blank guard 10/10 (refusals exit 2 with state hash unchanged,
--yes-reset succeeds); journey_crash spot re-run 30/30.

- **1 FAIL (new RED, not fixed here):** REPL `whoami`/`seat list`
  refuse a registered principal whose display name ≠ handle
  (`launch.py fvowner` welcomes "FV Owner (fvowner)", REPL says
  running as 'FV Owner', not registered). Cause: `form/repl.py`
  `reg.get(p.owner)` with display name instead of handle. CLI flow
  unaffected. Recorded in VERIFICATION.md remaining-RED list,
  PRERELEASE_GATE.md, LIMITATIONS.md, README.md.
- VERIFICATION.md: final-verification table + consolidated wave
  results + honest remaining RED/blocker list (full regress never
  completed end-to-end — per-entry greens only; clean-machine /
  Windows / macOS / Studio browser flow unverified; no real
  screenshots; local-registry identity; wheel ships *_test.py;
  owner certification pending). Original 20-RED triage marked
  superseded.
- PRERELEASE_GATE.md evidence refreshed: structured verdicts and
  state-dir items checked with evidence; full-regress, RED-zero,
  Studio-browser, and identity-wiring items stay unchecked with
  current reasons (9 checked / 12 unchecked). LIMITATIONS.md
  stale bullets corrected (autosave shipped, structured verdicts
  shipped, identity wiring mostly done + REPL bug).

## Final-integration-B — 2026-12-23
State isolation after the state-dir move, retired-hex cleanup in the
enhance loops, and registry-suite registration. All execution
sandboxed via `/opt/hatch/bin/run-sandboxed` on a tree copy.

- `form/regress.py`: every child now runs with
  `MANDELLAMATRIX_STATE_DIR` set to a fresh empty temp state dir
  (overriding any inherited value, so real `~/.mandellamatrix/state`
  is never touched and legacy `form/state` migration never fires).
  `run()`/`--twice` share one fresh state dir beside the private
  tree copy (coupling semantics preserved); `--passk` gets fresh
  copy + fresh state per run; direct `run_entry()` without an
  explicit `state_dir` gets its own fresh temp dir, removed after.
  Legacy `form/state` still excluded from the copy. Failure-capture
  state counts now read the child's actual state dir, not
  `cwd/form/state`.
- Hardcoded `form/state` suites routed through `form/state_paths`:
  `r3_permanent_regressions` (parent clean/corrupt paths + embedded
  subprocess scripts via `state_path`), `p4_acceptance_circuit`
  (`state_path`/`ensure_state_dir`; phase subprocesses inherit the
  env), `confirm_crash_matrix` (`state_dir()`). No hardcoded
  `form/state` remains in the three (comments aside). Other suites
  still hardcode it (outside this partition; they now write into
  the regress copy's tree, not real state, but their cleanups miss
  the real state dir).
- `visual_evolve_loop`/`page_enhance_loop`: retired hexes
  (`#5b9dff`, `#4f8fff`) and token-equivalent hexes replaced with
  design tokens (`var(--accent/--primary/--primary2/--surface/
  --code/--text/--heading/--surface-active/--surface2/--bg/
  --line/--accent2/--danger/--on-primary)`; alpha variants via
  `color-mix`). Remaining hexes are needles that must match current
  asset text (`#122038`, `#0a0e16`, `#0c1522`), the skin palette in
  core.js, and neutral `#0008` shadow. `design_tokens_test` now
  also scans both loops for retired hexes.
- Registry suites registered in regress LIST (419 entries, 0 dups,
  intended == LIST): `principals_test`, `identity_core_test`,
  `regress_verdict_test`, `dell_matrix.design_tokens_test`,
  `seats_panel_test`, `repl_ux_wave4_test` (all `:smoke`).
  `principals`/`identity_core`/`repl_ux_wave4` gained `smoke()`
  wrappers (they had only `main()->int`; discovery defaulted to a
  missing `:smoke`). Seats suite moved `gui/` -> `form/` with a
  gui shim (english_dock precedent: discovery + coverage census
  are form/-scoped, a `gui.*` entry reads as phantom).
- `regress_coverage_test`: journey_views vacuous-exemption line
  659 -> 680 (site shifted by another partition; same receipt).
- Sandboxed spot tests (tree copy, poisoned inherited
  `MANDELLAMATRIX_STATE_DIR` untouched, no `~/.mandellamatrix`,
  no `form/state` created): py_compile 12/12 changed files;
  regress run of 11 entries (6 registry + r3/p4/confirm +
  coverage + passk) — first pass 10/11 (coverage exemption line,
  fixed above), then per-suite fresh-process counts all GREEN:
  principals 30/30, identity_core 36/36, regress_verdict 5/5,
  design_tokens 15/15, seats_panel 28/28, repl_ux_wave4 92/92,
  r3 19/19, p4 13/13, confirm_crash 21/21, regress_coverage 7/7,
  passk 8/8. `--passk form.seats_panel_test 2` GREEN; gui shim
  28/28. Full regress not run.

## Final-whoami-fix — 2026-12-23

Fixes the Final-verification RED: REPL `whoami`/`seat list`
refused a registered principal whose display name ≠ handle
(`launch.py fvowner` welcomed "FV Owner (fvowner)", REPL said
running as 'FV Owner', not registered), because `form/repl.py`
looked up `reg.get(p.owner)` (handle-only) with the display
name launch passes as the owner namespace.

- `form/repl.py` `_front_door_repl`: whoami and seat paths now
  resolve via `Registry.find()` (handle or unique display
  name); ambiguous display names raise `RegistryError` and
  surface as "Refused: … use the handle instead", never guessed.
- `launch.py`: CLI `whoami` and `seat add|list|remove` resolve
  handle-or-unique-display-name via `reg.find()` (seat target
  normalized to the handle; unknown names keep the usual
  "no principal" refusal). `_resolve_owner` also uses `find()`,
  so launching by display name is recognized (never re-offered
  signup) and an ambiguous display name is refused with an
  explicit-guest fallback instead of a guessed identity.
  Registry seat/permission methods stay handle-keyed; callers
  resolve to the handle first.
- Regression: `form/repl_ux_wave4_test.py` +10 checks — fresh
  state, `signup fvowner "FV Owner" --owner`, launch by handle,
  REPL whoami (0 seats) / seat list / seat add / seat list /
  whoami (1 seat), plus CLI whoami and seat list by display
  name.
- Verified sandboxed only (`/opt/hatch/bin/run-sandboxed`,
  scratch copy, fresh `MANDELLAMATRIX_STATE_DIR`):
  `form.repl_ux_wave4_test` **102/102 GREEN** (was 92/92);
  explicit probe signup→launch→whoami/seat all rc 0, launch by
  display name recognized, ambiguous "Shared Name" refused to
  guest; `form.principals_test` 30/30; `form.identity_core_test`
  36/36. Full regress not run.
