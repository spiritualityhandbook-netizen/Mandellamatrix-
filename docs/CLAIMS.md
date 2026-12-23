# Mandellamatrix — Claim ledger

> Evidence paths naming trees not in this repository
> (`director-reports/`, `src/`, `preform/`, old README sections)
> refer to the predecessor repo; see MANIFEST.md provenance.

Status: adopted for prerelease, 2026-12-23. This file is the ledger the
README, repo description, and About text answer to.

## Rules

1. **Every public claim is ledgered here** with its evidence (file path in
   the repo, or the dated owner decision) and an expiry date.
2. **Expiry: 45 days.** A kept claim expires 45 days after the date it was
   last verified. On expiry it is not automatically false — it is
   automatically *unverified*, and must be re-verified against the code and
   re-dated, or downgraded/removed from every public surface.
3. **Unledgered = downgrade.** Any public claim found in the README, repo
   description, About text, launcher output, or docs that is not in this
   ledger gets downgraded to the weakest accurate wording (or removed)
   without debate, until someone ledgers it with evidence. The burden of
   proof is on the claim, not on the downgrade.
4. **CHECKED vs CERTIFY.** An AI review or AI-run check suite marks work
   CHECKED. Only the named human owner CERTIFIES. "Certified" may not appear
   in any public claim until the owner has certified, whatever any AI seat
   (Director, Keeper, or other) has said historically.
5. **Merged ≠ certified.** A merge, a green CI run, or a landed PR is
   evidence of presence, never of certification or acceptance.
6. Retired claims stay retired: they may remain in historical records
   (`director-reports/`, `src/`, `preform/`) as history, but may not be
   reintroduced into current-status surfaces. Reinstating one requires an
   owner decision plus fresh evidence, ledgered here first.

All kept claims below were verified 2026-12-23 (text-read of the audit
clone; no code executed) unless another date is stated, and therefore
**expire 2027-02-06** (45 days) unless re-verified sooner.

## Retired claims

| Retired claim | Where it appears (evidence) | Replacement wording |
|---|---|---|
| "Mandell OS" (an operating system / OS-grade surface) | `form/__init__.py:1` ("Mandell OS language + Dell Matrix…"); `preform/FOUNDATION.md:9`; `preform/pages/20_DUOBETA_OS_CAPABILITIES.md`; `src/trio_beta_builder.js` ("evolution of Mandell OS") | "a local-first idea environment with a structured language — Mandell" (README title line). Mandellamatrix is a program you run in a terminal, not an OS. |
| "Human DNA Structural Mapping" | `src/core/dna_profile.js:2` (header comment, frozen `src/`) | None. No DNA mapping is claimed, supported, or in the live runtime (`form/`). Historical/frozen material only. |
| "Duo Beta DNA Evolution Core" | Exact phrase **not found** in a text search of the audit clone on 2026-12-23; nearest hits are "Duo Beta Mandell Execution Report" (`src/execute_preform.js:166`, frozen) and the live, plainly-named `form/duobeta/` (observation + policy-gated learning). Retired on owner instruction regardless; see unverified note in the delivery report. | "DuoBeta: observation with policy-gated learning" (predecessor README verified-working list), Experimental/Internal tier only. No DNA, no "evolution core". |
| "Manellody Apex" | `src/master_delta.js:3` ("Manellody Apex \| DNA Profile v2 \| 10 Discoveries Locked", frozen `src/`) | None. Persona names in `AGENTS.md` are method lenses, not product claims. |
| "Ready for anyone" / ready-for-anyone | `launch.py:18`; `Launch Mandellamatrix.bat:5`; `Launch Mandellamatrix.command:4`; pinned by `form/mandell/launchers_test.py:97,118-119` | "Prerelease — public and experimental." Launcher strings and their pinning test are a known follow-up edit, not done by this text draft. |
| December work is certified | Contradicted by the repo itself: predecessor README December update (main `53a5984`) — "Merged ≠ certified: December certification is outstanding; Ace's final acceptance has no record in the repo at this head (UNKNOWN)"; also README lines 21–22. | "`main` is uncertified; December merges included. Owner acceptance pending." |
| "Certified by the Director / Keeper" (any AI seat certifies) | predecessor README ("the Director issued his final disposition… certifying the integrated Mandellamatrix release", 2026-11-27, snapshot `7e573307`; Keeper discharged credits same day); README plan map FINISH row ("certified by the Director"); `director-reports/GRAND_PLAN_DIRECTOR_EDITION1_2026-11-18/07_UNI_INDEPENDENT_REVIEW_PROTOCOL.md` ("Keeper certifies") | "AI-checked (CHECKED) snapshot `7e573307`, 2026-11-27." Only the human owner certifies, and has not yet. Historical reports keep original wording as history. |
| "Certified release code" as a current-status phrase | README lines 14, 17 (how-to-read block); predecessor README/§7 ("certified release code `7e573307`", "the integrated release is certified") | "AI-checked snapshot `7e573307` (2026-11-27)" — see README_PATCH.md (b). |

## Kept claims

| Kept claim | Evidence | Verified | Expires |
|---|---|---|---|
| Prerelease, public, experimental; `main` uncertified; owner acceptance pending | Owner decisions 2026-12-23; predecessor README December update (merged≠certified, Ace acceptance UNKNOWN/pending) | 2026-12-23 | 2027-02-06 |
| Last AI-checked snapshot is `7e573307`, 2026-11-27; §6 examples re-executed against it, outputs real, trimmed for length | README lines 13–15; predecessor README (full hash `7e57330712ad66cea7e9fa252b6681d23a08a621`, three hosted full-regression passes 358/358 at that code) — reworded from "certified" to "AI-checked" per owner decision | 2026-12-23 (claim as recorded 2026-11-27) | 2027-02-06 |
| Local-first / offline core: terminal program, no account, no network required, plain JSON state on disk | README lines 5–10 and §1; `form/persist.py`, `form/persist_rest.py` (predecessor README table) | 2026-12-23 | 2027-02-06 |
| Supported surface is the terminal REPL: plain-English commands + Mandell seeds; create/grow/review/confirm; save/reload | predecessor README verified-working list ("the full English REPL loop… save/load across processes"); `form/repl.py`, `launch.py` (predecessor README) | 2026-12-23 | 2027-02-06 |
| Mandell has 101 numbered operators (Dells), 00 Nova–100 Omega | predecessor README, §11 glossary; `form/mandell/registry.py` (predecessor README) | 2026-12-23 | 2027-02-06 |
| Suggestion ≠ acceptance: AI/system proposals land PENDING in the Nursery; only a human confirms, commits, or teaches (learning gate) | README loop + JOIN model; `form/dell_matrix/` acceptance policy (predecessor README) | 2026-12-23 | 2027-02-06 |
| Studio (`gui/`) is Preview: local-only visual front-end, proposal-only, cannot confirm/commit; sovereign steps stay in the REPL; browser acceptance open | `gui/README.md` (127.0.0.1 local only; execute-door closure 2026-12-22; "sovereign steps (Commit, Lock, the learning gate) stay yours, outside Studio execution"); predecessor README (Studio local-only, browser acceptance still open) | 2026-12-23 | 2027-02-06 |
| Visual export exists (interactive offline HTML) — Preview tier | predecessor README verified-working list (DOM-logic tests; named-browser pixel render explicitly not claimed, §7 not-claimed list) | 2026-12-23 | 2027-02-06 |
| Dock / HCN / Psalm December work is Experimental: propose-tier doors, confirm/grant/learn never guest tools, Simulate withheld; HCN/Psalm halves landed-but-orphaned, not reachable capability | predecessor README December update (predecessor-repo PRs 552–567; "landed-but-orphaned (zero production callers at this head)"); predecessor README rows for `form/dock/`, `form/hcn/` | 2026-12-23 | 2027-02-06 |
| Python API is Internal: same executor the REPL routes to, no stability promise in prerelease | predecessor README (`form.open.open_program`, `form.mandell.executor.execute_seed`); stability caveat is new prerelease wording, owner decision 2026-12-23 | 2026-12-23 | 2027-02-06 |
| `src/` and `preform/` are Frozen in the predecessor repo (not present in this staging snapshot, checked 2026-12-23): legacy/history, do not extend | `src/README.md` ("LEGACY (frozen)… Do not extend"); `preform/README.md` ("LEGACY · frozen · not live Form"); predecessor README rows | 2026-12-23 | 2027-02-06 |
| Not a finished consumer product; not "user-ready"; no live third-party AI dock session, sustained real-world use, or two-physical-machine Exchange claimed | README line 23; predecessor README "Explicitly not claimed" list | 2026-12-23 | 2027-02-06 |
| Contributor model: anybody may contribute/maintain; named human + their AIs; sign up, name yourself, bring your AIs; AI = CHECKED, owner = CERTIFY | Owner decisions 2026-12-23 (new policy, not a code claim) | 2026-12-23 | 2027-02-06 (policy review) |
| MIT licensed code; CC BY-SA 4.0 Wikipedia-derived data | `LICENSE`, `NOTICE` | 2026-12-23 | 2027-02-06 |

## How to use this ledger

- Before publishing any surface (README, description, About, launcher,
  release notes), check each claim against the kept table. Not there?
  Downgrade it or ledger it with evidence first (Rule 3).
- On or before 2027-02-06, re-verify every kept claim against the then-
  current code (executed evidence, not memory), update Verified/Expires, and
  downgrade anything that no longer holds.
- When the owner certifies, that act — date, scope, snapshot hash — gets its
  own ledger row, and only then may "certified" re-enter public wording,
  scoped exactly as certified.

## Wave4-docs refresh (2026-12-23)

Verified this wave by sandboxed execution or direct text-read of the
staging tree; same expiry, **2027-02-06**, unless re-verified sooner.

| Claim | Evidence | Verified | Expires |
|---|---|---|---|
| First-success loop + reopen persistence work in staging (ideas=3, `test` present after restart) | Sandboxed run 2026-12-23, exit 0: `docs/captures/first-success-transcript.txt`; `VERIFICATION.md` | 2026-12-23 | 2027-02-06 |
| Install smoke passes; `--help` safe; unknown flags exit 2 (both entry points) | `VERIFICATION.md` results table | 2026-12-23 | 2027-02-06 |
| Regression is **not** green: partial run 268 OK / 20 RED, interrupted, no summary | `VERIFICATION.md` (counts from per-entry lines) | 2026-12-23 | 2027-02-06 |
| Principal registry, AI seats, permission matrix, Sybil `can_check` implemented; 30/30 sandboxed checks | `FRONT_DOOR.md`; `form/principals.py`, `form/principals_test.py` | 2026-12-23 | 2027-02-06 |
| Local registry is not authentication; typed-owner paths remain | `FRONT_DOOR.md` remaining gaps; `LIMITATIONS.md` | 2026-12-23 | 2027-02-06 |
| Live-visual auth: foreign Host 403, no token 401, token 200, wrong type 415, oversized 413 | `VERIFICATION.md` | 2026-12-23 | 2027-02-06 |
| 101 operators, 00 Nova–100 Omega, registry present in staging | `form/mandell/registry.py` text-read 2026-12-23 | 2026-12-23 | 2027-02-06 |
| Beginner vocabulary ≤12 core terms + alias layer + starter-12 list (docs rule; output still says "Nursery") | `docs/VOCABULARY.md`; transcript output | 2026-12-23 | 2027-02-06 |
| No real screenshots exist; only a labeled text transcript | `docs/SCREENSHOTS.md`; `docs/captures/` contains only the transcript | 2026-12-23 | 2027-02-06 |
| Version is 0.5.0a1 prerelease | `pyproject.toml` (`version = "0.5.0a1"`) | 2026-12-23 | 2027-02-06 |
| Prerelease gate open: owner certification, clean-machine, launcher, full-regression, screenshot items unchecked | `PRERELEASE_GATE.md` | 2026-12-23 | 2027-02-06 |

Downgrades applied this wave: identity wording (registry exists but
is not authentication), CLI unknown-flag limitation (now fixed for
both entry points), test status (explicitly not green), and the
`src/`/`preform/` claim scoped to the predecessor repo.
