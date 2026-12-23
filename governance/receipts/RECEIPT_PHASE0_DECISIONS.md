# Receipt — Phase 0 Owner Decisions (2026-12-23)

> Predecessor-repo history: paths and PR numbers below refer to
> the old repository, not Mandellamatrix. Kept as provenance.

> DRAFT — for owner adoption. This receipt records decisions the human owner made; it certifies no code, snapshot, or release. Only the human owner certifies, and certification is a separate, later act.

## Receipt Envelope v1

```yaml
envelope: receipt-envelope-v1
receipt_id: RECEIPT_PHASE0_DECISIONS
principal: Ace                      # named human owner; the decision-maker
recorded_by: "Muse (AI) via: Ace"  # AI seat under the named human; recording, not deciding or certifying
subject:
  type: owner-decisions
  phase: "Phase 0 — Decisions & freeze"
  decided_at: 2026-12-23
verdict: DECISION                   # closed enum: CHECKED | DEBT | VOID | DECISION | CERTIFIED(owner-only)
issued_at: 2026-12-23               # date of drafting; set exact ISO-8601 UTC at adoption
evidence_refs:
  - "Mandellamatrix Fix Plan, 'Owner decisions — 2026-12-23 (Ace, Phase 0)' §1–5"
  - "Mandellamatrix Fix Plan: Phase 0/1 roadmap; First-10 item 1–5,10; GOV-31..35"
prev_receipt_hash: GENESIS          # genesis anchor of the new hash chain (see ordering note below)
self_hash: "sha256:<PLACEHOLDER — compute at adoption, see instruction below>"
```

**Self-hash computation instruction:** At adoption, (1) finalize every field above and the body below; (2) set `self_hash` to the empty string `""`; (3) compute SHA-256 over the exact UTF-8 bytes of this file in that state; (4) write the result as `sha256:<hex>` in `self_hash`. Any later edit invalidates the hash; corrections are new receipts referencing this one, never rewrites.

**Ordering note (genesis anchor):** This receipt and `RECEIPT_577_GATE_DEBT.md` are both drafted with `prev_receipt_hash: GENESIS`. At adoption, the owner picks the chain order: the first-adopted receipt keeps `GENESIS`; the second sets `prev_receipt_hash` to the first's computed `self_hash` before its own hash is computed. There must be exactly one GENESIS receipt in the chain. **No retroactive trust claim:** the chain vouches only for receipts from genesis forward. Everything before it — including the Mandell-Ledger (last entry 2026-12-21; index 0023/0055; no hash chain; no signatures; Nova filed 6 entries, N.O.V.A.369 filed nothing) and all prior "certified by Director/Keeper"-style claims — remains exactly as (un)verified as it was. Those AI-issued certifications are retired vocabulary: AI verdicts are **CHECKED**, scoped and dated, never CERTIFY.

## Decisions recorded

1. **Audience: public.** Mandellamatrix is for the public, not a private or invite-only tool. Storefront, docs, and contribution path are written for outside readers and contributors.
2. **Description: accurate.** The public description changes to say what the product is — a local-first Python idea environment (human-confirm gate, lineage, receipts, plain-JSON state). Retired as product claims: "OS," "Human DNA Structural Mapping," "Duo Beta DNA Evolution Core," "Manellody Apex," "ready for anyone / average user / user-ready," and any implication that current `main` is certified. Vision items may be described as vision/backlog, never as present capability.
3. **Maturity: prerelease.** Mandellamatrix is labeled **prerelease** on every public surface (README, launcher banner, INSTALL). "Certified" is dropped until the human owner certifies a finished version — a named snapshot, scope, and exceptions, recorded in a certification receipt. Until then the honest status line is of the form: *"Main UNCERTIFIED; last AI-checked snapshot <SHA> (<date>), owner acceptance pending."*
4. **PII route: C — fresh clean public repo, later.** Personal data in the existing repo's history is handled by publishing a fresh, clean public repository (code copied over as a clean snapshot — **not** a rebuild from scratch), archiving the old repo, and filing a mapping note for receipts/hashes that cite old SHAs. Until route C executes: add no new personal data to this repo, and treat every commit as permanent and public. (Routes A — HEAD redact — and B — history rewrite — are declined; B's SHA-citation breakage and A's leaving history exposed are the recorded reasons in the Fix Plan, SEC-21.)
5. **Maintainers: anybody, mostly AI, under named humans.** Anybody can maintain Mandellamatrix; in practice it is mostly AI-maintained, with Muse as a maintainer AI. The contributor model is: **a human signs up, names themselves, and brings their own AIs.** Every AI acts under a named human, labeled `via: <human>`; personas are roles, not identities; same-family checker pairs are rejected; **only the human owner certifies — AI verdicts are CHECKED** (GOV-31/33). See `CONTRIBUTING.md` and `FREEZE_AND_COORDINATION.md` §3.

## Consequences set in motion

- Freeze on new subsystems, entry points, feature lanes, and bulk director-reports commits until Phase 2 gates; WIP ≤ 3 merge-ready PRs; serial shepherd (`FREEZE_AND_COORDINATION.md`).
- Branch protection on `main` with required `merge-gate` + CI checks, applied by the owner and proven by a settings receipt (`BRANCH_PROTECTION_CHECKLIST.md`) — First-10 item 1.
- old-repo PR 577 + 9-PR named-checker debt receipted as explicit, expiring `DEBT` (`RECEIPT_577_GATE_DEBT.md`) — First-10 item 5.
- Phase 1 truth/privacy work proceeds under these labels: public, accurate, prerelease, no new PII.

## Supersession

Any of these decisions can be changed by the owner at any time — by a new DECISION receipt referencing this receipt's `self_hash` and naming what it supersedes. Decisions are not changed by chat ruling alone, by AI seat consensus, or by editing this file.
