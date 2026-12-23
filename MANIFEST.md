# MANIFEST — Mandellamatrix provenance (staging record)

Built 2026-12-23 outside DellMatrix workflow/checking rules, per owner directive: normal engineering, allowlist only.

## Provenance
- Source: `spiritualityhandbook-netizen/DellMatrix` (old repo; to be made private by owner).
- Source snapshot: local audit clone taken 2026-12-23 (HEAD at clone time: merge of former-repo PR 634; exact SHA not recorded in clone metadata available to this build). Last known main head observed 2026-12-23: `640efb104f005b91985bcffd0c88273846853b74` (branch point for phase01-truth-preventive). Roster/doc verification commit in tree: `53a5984` (2026-12-20).
- Staging tree hash (sha256 over sorted path+file hashes, computed before this MANIFEST.md was added): `e533799c9cf08f6af9f77f510aea3f54b5cace6eafdcfca0bf7bf0dd2a553a1e`
- No retroactive trust claim: receipts/hashes from the old repo prove provenance of statements, not that this snapshot works. Verification starts fresh in the new repo.
- Reference rewrite DONE in pristine pass: former-repo PR/issue refs de-autolinked in docs and code comments (238 code occurrences, 110 files); no old-repo URLs, remotes, submodules, or dependency pointers remain. This file is the single provenance note.

## Counts
- Files in staging before MANIFEST.md: 738 (13566316 bytes, ~12.9 MiB); 739 with this file
- By top-level: .env.example 1, .github 4, .gitignore 1, CONTRIBUTING.md 1, CREDITS.md 1, JOIN.md 1, LICENSE 1, LIMITATIONS.md 1, Launch Mandellamatrix.bat 1, Launch Mandellamatrix.command 1, NOTICE 1, README.md 1, SECURITY.md 1, docs 6, form 699, governance 3, gui 11, launch.py 1, pyproject.toml 1, scripts 1
- Scan of staging: 0 files matching email pattern, 0 files matching API-key patterns (openai/google/github/xai/aws/private-key shapes). Counts only; no values reproduced anywhere.

## Included (allowlist)
- `form/` top-level product+test modules except governance/LM instruments (below); `form/README.md` only from package docs.
- Subpackages keep/fix per component audit: `form/mandell`, `form/dell_matrix` (+assets), `form/dock`, `form/hcn`, `form/avatar`, `form/duobeta`, `form/llm` (minus key-bearing setup doc).
- `gui/` (Studio preview), selected current docs (INSTALL, TUTORIAL, START_HERE, LIVE_VISUAL, WHAT_A_NEW_USER_CAN_DO_TODAY), root LICENSE/CREDITS/launch.py/launchers, CI: form-smoke, python-package, studio-browser-acceptance.
- Phase 0/1 portable files: SECURITY.md, CONTRIBUTING.md, NOTICE, docs/CLAIMS.md, governance freeze note + 2 receipts, .env.example, .github/workflows/secret-scan.yml.
- New: README.md (101 lines, prerelease 0.5.0a1/accurate/install-early, naming map), JOIN.md, LIMITATIONS.md, pyproject.toml (name mandellamatrix, version 0.5.0a1 single authority), scripts/install_smoke.py wired into form-smoke CI, .gitignore = source + credential/state hardening (blanket *.html/*.svg removed so product assets ship).
- CC BY-SA data INCLUDED with attribution: `form/mandell/lm_table_v1.json`, `lm_table_v2.json`, both `.collisions.json` — carve-out in NOTICE. `lm0_census_v1.json` also carried (product data; provenance to confirm).
- Patch applied as text: live_visual auth (per-launch X-Live-Token on /state+/cmd, Host allowlist, body cap 65536, JSON content-type, meta-tag injection) + JS fetch headers in assets/js/core.js and assets/fp_world.html. NOT runtime-tested (no code executed); verify on first run. launch.py banner claim corrected to prerelease.

## Excluded
- Whole trees never copied: director-reports (evidence landfill), docs bulk/archive/directives, .phase2/3/4, src/, preform/, ledger/, ops/, personal/ (absent in clone), state dirs, logs, root packets/audit HTML/CHECK_*.md/AGENTS.md/package.json/requirements.txt/workspace_manifest.json, verify-72-* and merge-gate workflows.
- `form/accept.py` — governance/LM instrument freeze-move (audit C7/C8)
- `form/census.py` — governance/LM instrument freeze-move (audit C7/C8)
- `form/census_standdown.py` — governance/LM instrument freeze-move (audit C7/C8)
- `form/grand_sync_rehearsal.py` — governance/LM instrument freeze-move (audit C7/C8)
- `form/invariants.py` — governance/LM instrument freeze-move (audit C7/C8)
- `form/lm1_harvest.py` — governance/LM instrument freeze-move (audit C7/C8)
- `form/lm1_import.py` — governance/LM instrument freeze-move (audit C7/C8)
- `form/lm2_census_build.py` — governance/LM instrument freeze-move (audit C7/C8)
- `form/merge_gate.py` — governance/LM instrument freeze-move (audit C7/C8)
- `form/muse_space_snapshot.py` — governance/LM instrument freeze-move (audit C7/C8)
- `form/muse_space_test.py` — scan:email
- `form/muse_space_views.py` — governance/LM instrument freeze-move (audit C7/C8)
- `form/muse_space_views_pin_test.py` — scan:email
- `form/regress_capture_test.py` — scan:aws
- `form/step3_security_test.py` — scan:email
- `form/track_d_td1_r2_child.py` — governance/LM instrument freeze-move (audit C7/C8)
- `form/CORE_SCOPE.md` — package lore/status doc not in allowlist
- `form/FORM_1_00.md` — package lore/status doc not in allowlist
- `form/FORM_COMPLETE.md` — package lore/status doc not in allowlist
- `form/FOUNDATION_PLANE.md` — package lore/status doc not in allowlist
- `form/FOUNDATION_STATUS.md` — package lore/status doc not in allowlist
- `form/IDEA_LAW.md` — package lore/status doc not in allowlist
- `form/LEGACY.md` — package lore/status doc not in allowlist
- `form/MATRIX_ARCHITECTURE.md` — package lore/status doc not in allowlist
- `form/MODE_FORM.md` — package lore/status doc not in allowlist
- `form/MODE_LUPE.md` — package lore/status doc not in allowlist
- `form/NBD_LOG.md` — package lore/status doc not in allowlist
- `form/SISTER_SETUP.md` — package lore/status doc not in allowlist
- `form/SUS_AUDIT_X10000.md` — package lore/status doc not in allowlist
- `form/SUS_STAMP.md` — package lore/status doc not in allowlist
- `form/persist_patch_note.md` — package lore/status doc not in allowlist
- `form/llm/WINDOWS_AI_SETUP.md` — named-exclude
- `form/ancient/README.md` — excluded per task/audit
- `form/ancient/STONEHENGE_MAP.md` — excluded per task/audit
- `form/ancient/__init__.py` — excluded per task/audit
- `form/ancient/stonehenge_seed.py` — excluded per task/audit
- `form/ancient/stonehenge_seed_test.py` — excluded per task/audit
- `form/matrices/README.md` — excluded per task/audit
- `form/worldwide/CODE_EVOLUTION_IDEA.md` — demoted personal-profile (audit)
- `form/worldwide/WORLDWIDE_IDEAS.py` — demoted personal-profile (audit)
- `form/worldwide/__init__.py` — demoted personal-profile (audit)


## Pristine / decoupling pass (2026-12-23)
- Product rename DellMatrix -> Mandellamatrix: 232 standalone occurrences in 102 files + launcher filenames + pyproject name + generated UI filename (Mandellamatrix_UI.html) + local key path (~/.mandellamatrix_ai_key; re-enter key) + state ignore dir (.mandellamatrix/). Internal identifiers kept for stability and documented in README/JOIN naming map: form/, mandell (language), Dells (operators), dell_matrix/, DellMatrixDock, dellmatrix_* tool names, dellmatrix:// URIs.
- Clash-proof: 0 old-repo GitHub URLs, 0 remotes/.gitmodules, 0 dependency pointers, 0 absolute local paths, ~/workspace paths scrubbed (7), former-repo tracker refs de-autolinked, stale commit stamps removed (24 docs).
- Governance simplified to normal engineering: merge-gate software/workflow not carried; CONTRIBUTING/FREEZE rewritten (CI green + independent CHECKED review + humans merge); SECURITY/CLAIMS adopted (draft/TODO/route-C-pending text removed, route C recorded as done).
- Docs canonicalized: prerelease banners on user docs, one install path (python3 launch.py YourName), one first-success loop with confirm, START_HERE and form/README rewritten, dead pointers to excluded trees removed/predecessor-labelled, surface tiers aligned, LIVE_VISUAL Preview + token.
- S0/S1 text patches: gui --allow-remote DELETED (non-loopback bind refused, no override); give_blank confirm guard + owner sanitization + --yes-reset CLI + help; launch.py/repl/python -m form/seed_strong_ideas/llm cli --help and unknown-flag handling; seed planting requires --yes-plant; launchers say prerelease (test pins updated).
- Dangling predecessor-evidence tests removed (4 files + regress registry entries): dag_edge_ledger, gate_reconciliation, gpe07_audit, morning_reconciliation — they required the excluded director-reports tree. lm2/psalm/cdpc checks repointed to in-tree evidence.
- Rescan after pass: 0 email-pattern files, 0 API-key-pattern files, 0 standalone DellMatrix outside this MANIFEST, 0 old-repo URLs. Workflows parse as YAML (text validation only; no product code executed).

## Blockers / owner actions before push
1. Rotate the apparent live API keys formerly in form/llm/WINDOWS_AI_SETUP.md (excluded here; still in old repo history until it is private — rotation is the fix, not deletion).
2. Old repo -> private; verify unauthenticated fetch 404s.
3. Create public repo Mandellamatrix (name chosen by owner) with prerelease description; enable private vulnerability reporting; branch protection + required CI in new repo only; add only the new origin remote and verify before first push.
4. First-run verification (nothing was executed in staging): install smoke, live_visual auth accept checks (foreign Host 403, no token 401, oversized 413), test harness baseline.
5. Confirm lm0_census provenance; pin gitleaks action to a full SHA; Studio GET-token parity patch (server + JS together) as an early PR.
