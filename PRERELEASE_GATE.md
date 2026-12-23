# Prerelease gate checklist

Gate for calling any build more than "prerelease, public and
experimental". Every item needs evidence linked here; an unchecked
item is a blocker, not a detail. AI checks mark CHECKED; only the
human owner certifies ([docs/CLAIMS.md](docs/CLAIMS.md) rule 4).
Last reviewed: 2026-12-23 (Final-verification partition C; evidence in VERIFICATION.md "Final verification", 46/47 public-door checks pass).

## Product loop
- [x] First-success loop passes sandboxed (create→grow→proposals→confirm all→look→save→quit, ideas=3) — [VERIFICATION.md](VERIFICATION.md), [docs/captures/first-success-transcript.txt](docs/captures/first-success-transcript.txt)
- [x] Reopen persistence passes (saved idea present after restart) — [VERIFICATION.md](VERIFICATION.md), transcript above
- [x] Install smoke passes; `--help` safe; unknown flags exit 2 — [VERIFICATION.md](VERIFICATION.md)
- [ ] Clean-machine install proven (fresh OS account, no dev tools) — not verified, [VERIFICATION.md](VERIFICATION.md) "Not verified"
- [ ] Windows launcher proven on a clean machine — [LIMITATIONS.md](LIMITATIONS.md)
- [ ] macOS launcher proven on a clean machine (incl. exec bit surviving push, mode 100755) — [VERIFICATION.md](VERIFICATION.md)

## Tests
- [ ] Full regression completes with a summary line (still never run end-to-end; per-entry/per-suite greens only, no full-run summary; `--twice`/reverse-order unrun) — [VERIFICATION.md](VERIFICATION.md)
- [ ] Originally-20 RED confirmed zero in a full run or each waived in writing by owner (Wave1 dispositioned all 20 and re-ran each green per-entry; full-run confirmation still missing, and final verification found 1 new RED: REPL whoami/seat for registered principals) — [VERIFICATION.md](VERIFICATION.md)
- [x] Structured test verdicts replace output-scraping (`REGRESS_ENTRY_VERDICT_JSON`, token-bound, pinned 5/5; printed counts informational only) — [VERIFICATION.md](VERIFICATION.md), WAVE_LOG.md Wave1-tests

## Surfaces
- [ ] Studio GUI browser flow verified end-to-end, or Studio stays labeled Preview everywhere (seats panel added and test-verified 28/28, but no live browser run; Preview label stands) — [README.md](README.md) surfaces table, [LIMITATIONS.md](LIMITATIONS.md)
- [x] Live visual auth checked (foreign Host 403, no/wrong token 401, token 200, wrong type 415, oversized 413, foreign Origin 403; re-run 12/12 at final verification) — [VERIFICATION.md](VERIFICATION.md)
- [ ] Real screenshots captured per instructions (only a text transcript exists) — [docs/SCREENSHOTS.md](docs/SCREENSHOTS.md)

## Identity and governance
- [x] Principal registry + seats + Sybil rule implemented and tested 30/30 sandboxed — [FRONT_DOOR.md](FRONT_DOOR.md), [JOIN.md](JOIN.md)
- [ ] Program/GUI owner wired to registered principal (mostly done: identity core, gui principal-only, launch/repl guest fallback; remaining: REPL whoami/seat lookup uses display name not handle — broken when they differ, final-verification RED; display-name state-file keys) — [VERIFICATION.md](VERIFICATION.md), [FRONT_DOOR.md](FRONT_DOOR.md)
- [ ] Branch protection + 2FA-for-merge confirmed on the host repo — [JOIN.md](JOIN.md) (process claim, needs host evidence)

## Claims and docs
- [x] Claim ledger current with dates/evidence/expiry — [docs/CLAIMS.md](docs/CLAIMS.md)
- [x] Vocabulary budget ≤12 core terms with alias layer — [docs/VOCABULARY.md](docs/VOCABULARY.md)
- [ ] Every public surface (README, About, launchers, release notes) re-checked against the ledger at release time — [docs/CLAIMS.md](docs/CLAIMS.md) rule 3
- [x] State directory moved out of the package tree (`~/.mandellamatrix/state` or `$MANDELLAMATRIX_STATE_DIR`, legacy `form/state/` migrated copy-intact; Wave3 42/42, final verification confirms state outside package) — [LIMITATIONS.md](LIMITATIONS.md)

## Certification (owner only)
- [ ] Owner acceptance recorded (date, scope, snapshot hash) in the claim ledger — currently pending, [docs/CLAIMS.md](docs/CLAIMS.md)
- [ ] "Certified" wording used only after the item above, scoped exactly as certified — [docs/CLAIMS.md](docs/CLAIMS.md) rule 4
