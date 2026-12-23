# Receipt — old-repo PR 577 Merge-Gate Debt (and 9-PR Named-Checker Debt)

> Predecessor-repo history: paths and PR numbers below refer to
> the old repository, not Mandellamatrix. Kept as provenance.

> DRAFT — for owner adoption. This receipt records a debt; it does not discharge it, and it certifies nothing. Only the human owner certifies; this is a `DEBT` record.

## Receipt Envelope v1

```yaml
envelope: receipt-envelope-v1
receipt_id: RECEIPT_577_GATE_DEBT
principal: Ace                      # named human owner; accountable for this record
recorded_by: "Muse (AI) via: Ace"  # AI seat under the named human; CHECKED-class work, not certification
subject:
  type: pull-request-debt
  pr: 577
  also_covers: named-checker debt on 9 further PRs (numbers to be enumerated below before adoption)
verdict: DEBT                       # closed enum: CHECKED | DEBT | VOID | DECISION | CERTIFIED(owner-only)
issued_at: 2026-12-23               # date of drafting; set exact ISO-8601 UTC at adoption
evidence_refs:
  - "form/merge_gate.py module docstring: 'named-checker debt on 9 PRs; old-repo PR 577 merged with the gate entirely owed; old-repo PR 570 verdicts attached to a superseded head'"
  - "form/merge_gate.py docstring, residuals: checker names/verdicts are self-asserted in the PR body; the gate proves presence, distinctness, independence from proposer/actor, and exact-head binding — not that a named checker actually checked"
  - ".github/workflows/merge-gate.yml header: 'Prevention completes when branch protection marks this check required (repository settings, outside this workflow)'"
  - "Mandellamatrix Fix Plan: First-10 item 5 (retroactive DEBT receipt for old-repo PR 577 + 9 checker-debt PRs); GOV-34; completion criterion 5 (debt explicit/expiring; old-repo PR 577 dispositioned)"
prev_receipt_hash: GENESIS          # first receipt in the new hash chain; no retroactive trust claim over pre-chain history
self_hash: "sha256:<PLACEHOLDER — compute at adoption, see instruction below>"
```

**Self-hash computation instruction:** At adoption, (1) finalize every field above and the body below, including enumerating the 9 PR numbers and old-repo PR 577's merge commit SHA; (2) set `self_hash` to the empty string `""`; (3) compute SHA-256 over the exact UTF-8 bytes of this file in that state; (4) write the result as `sha256:<hex>` in `self_hash`. Any later edit to this file invalidates the hash and must instead be a new receipt that references this one (corrections are appended, never rewritten). The next receipt in the chain sets its `prev_receipt_hash` to this `self_hash` value.

## What happened

- **old-repo PR 577 merged with the merge gate entirely owed.** The checker law in force at the time — two named independent checkers (neither proposer nor actor) plus one other-AI CONFIRM, bound to the exact head that merges — was not satisfied for this PR. The merge happened anyway.
- **9 further PRs carry named-checker debt**: checker verdicts were named/recorded without the full gate being satisfied as specified. *(Before adoption: enumerate the 9 PR numbers here, with one line each on what was owed — missing checker, non-independent checker, or verdict bound to a superseded head. Do not adopt this receipt with the list still anonymous; an unnamed debt is an unpayable one. old-repo PR 570, whose verdicts attached to a superseded head, is named in the same docstring and should be explicitly included or excluded with a reason.)*
- The mechanism that now exists (`form/merge_gate.py` + `.github/workflows/merge-gate.yml`) was built in response, and its own docstring labels its residuals honestly: names are **self-asserted**, and a red check prevents merging only once branch protection marks `merge-gate` required. Until the owner applies branch protection (see `BRANCH_PROTECTION_CHECKLIST.md`), the same shape of merge remains possible.

## What this receipt does and does not claim

- It **does** put the debt on the record, in the open, under the owner's name, as the genesis-anchored start of a hash-chained receipt ledger (GOV-32). Pre-chain history — including the Mandell-Ledger (last entry 2026-12-21, index 0023/0055, no hash chain, no signatures) — is **not** retroactively trusted, verified, or certified by this receipt.
- It does **not** claim old-repo PR 577's changes were checked, correct, or safe. It does not certify `main`, any snapshot, or the 9 PRs. No AI seat certifies; only the human owner certifies, and this receipt is not that act.
- It does **not** assign blame to any checker, proposer, or persona. The failure was structural: a gate that records but cannot prevent, plus self-asserted names. The fix is structural too.

## Discharge conditions (debt is explicit and expiring)

This debt is discharged when **all** of the following are receipted:

1. Branch protection/ruleset on `main` is Active with `merge-gate` (plus `smoke`, `build (3.10)`, `build (3.11)`) as required checks, empty bypass list, and a filed settings receipt proving a gate-less PR is blocked from merging (First-10 item 1).
2. The changes merged in old-repo PR 577 (and, proportionately, the 9 named-checker-debt PRs) receive a scoped **CHECKED** review at a named exact head — two independent checkers, not same-family, neither proposer nor actor of the original PRs — or are explicitly accepted as-is by an owner **DECISION** receipt naming the risk accepted. Silence is not discharge.
3. A closing receipt referencing this receipt's `self_hash` records discharge, or, if conditions 1–2 are not met within **45 days** of adoption, a renewal receipt restates the debt with a new expiry. Expired-and-unrenewed debt blocks any owner certification of a release snapshot.

Until discharge, this receipt stays on the debt board (GOV-34 acceptance: "debt board shows #577").
