# Freeze and Coordination — Phase 0/1

**Status:** adopted for prerelease (owner decisions 2026-12-23).
**Authority:** Owner decisions 2026-12-23; Mandellamatrix Fix Plan Phase 0/1, First-10 item 4, GOV-31..35.
**Scope:** This repository, until the Phase 2 verification gates exist and the owner lifts this freeze by a recorded decision receipt. This file does not certify anything. Only the human owner certifies; AI work is **CHECKED** at most (see `CONTRIBUTING.md`).

Mandellamatrix is a **public, prerelease** project. Its description must be accurate: a local-first Python idea environment — not an OS, not DNA mapping/evolution, not "ready for anyone." Anyone may maintain it under the contributor-seat rules below; in practice it is mostly AI-maintained, and every AI acts under a named human.

---

## 1. The freeze

Until Phase 2 gates exist (structured verdict protocol, test registry/census, mutation fixtures that must go red, coverage baseline — Fix Plan Phase 2), the following are **frozen**. Do not open, merge, or bulk-commit them:

1. **No new subsystems.** No new top-level package, module family, or subsystem lane (no new Dells beyond the current set, no new AI providers, no cloud/hosted/mobile/multiplayer work).
2. **No new entry points.** No new launcher, CLI door, script entry, or `python -m` surface. Existing doors may be documented, fixed for safety/truth, or retired — not multiplied.
3. **No new feature lanes.** No new user-facing feature, surface tier promotion (e.g. Experimental → Supported), or vision item (Psalm page, walkable Plane, TreeView, U7, live third-party AI dock, two-machine Exchange) started as product work. Vision items stay honorably in the Post-Completion Backlog; they are never marketed as present.
4. **No bulk evidence/report commits.** No mass evidence/report dumps into the repo. Evidence belongs in CI artifacts or a single indexed manifest, not in hundreds of new files. A PR whose main content is reports/evidence files is out of freeze scope and will be closed or split.
5. **No new public claims.** No new capability/maturity claim on any public surface unless it is entered in the claim ledger with surface, SHA, date, evidence, and expiry (First-10 item 9). Unledgered claim = downgraded wording.

### What is allowed during the freeze

Work that makes the project truthful, safe, and verifiable:

- Phase 0/1 items: branch protection, README/storefront truth, maturity label (**prerelease**), CONTRIBUTING/SECURITY/JOIN, `.gitignore` credential patterns, secret scanning, licensing notices, claim ledger, archive moves (move-only, with manifest).
- Safety fixes (e.g. loopback-auth parity for network surfaces), data-loss fixes, and bug fixes with a regression check.
- Phase 2 verification foundation work itself (that is what ends the freeze).
- Governance receipts: debt receipts, decision receipts, settings receipts (hash-chained from genesis; no retroactive trust claim).
- This repository is the fresh clean public home (route C, done as a scrubbed snapshot; predecessor repo to be made private by the owner). **Do not add personal data to this repo** — no real names beyond chosen contributor names, no emails, home paths, tokens, or private lore. Treat every commit as permanent and public.

### Freeze exceptions

An exception requires, **before** work starts: (a) a named human owner decision recorded as a receipt or ADR, naming scope and expiry; (b) a merge-ready PR slot under §2. "An AI seat decided it was needed" is not an exception. Chat rulings alone are not governance law.

## 2. WIP limit and serial shepherd

- **WIP ≤ 3 merge-ready PRs** at any time. "Merge-ready" means: CI green at the exact head, independent CHECKED review recorded, conversations resolved, and a named human accountable for it. Draft/exploratory PRs do not count, but they also do not get checker time ahead of merge-ready ones.
- **One serial shepherd.** A single named human (the owner, or a deputy the owner names in writing) merges PRs **one at a time, in queue order**. No parallel merges, no "merge while CI is still running on the next one and hope." After each merge, the next PR is updated to the new `main`, its head moves, and its review verdicts are **re-earned at the new exact head** before it merges. This is deliberate: verdicts bound to a superseded head are how old-repo PR 570-style debt happened.
- The shepherd does not merge their own PR without the same gate everyone else gets (two independent checkers + other-AI CONFIRM, §3). Admin bypass is off once branch protection is enabled in settings, or every bypass is logged in a receipt within 24 hours.
- If the queue is full (3 merge-ready), new work waits or replaces a queued PR by shepherd decision. Do not open a fourth merge-ready PR to jump the queue.
- Debt is explicit and expiring: if a PR truly must merge with the gate owed, that is a **DEBT receipt first** (Receipt Envelope v1, verdict `DEBT`, named owner, expiry/discharge condition), never a silent merge. old-repo PR 577 merged with the gate entirely owed and 9 PRs carry named-checker debt; that shape is what this rule exists to prevent from recurring.

## 3. Contributor seats: named human + their AIs

Anybody can maintain Mandellamatrix. The unit of accountability is a **named human**; AIs are welcome and expected, but they sit **under** a human's name, never instead of one.

1. **Name yourself.** Before your first PR, register a seat: a chosen name/handle, your GitHub account, and the AI tools/models you work through. (Until the principals registry of GOV-31 lands, registration is a PR adding your seat line; see `CONTRIBUTING.md`.) A persona name is not an identity: "Director," "Keeper," "Nova," etc. are roles/personas, not principals.
2. **Label your AIs with `via:`.** Every AI-authored or AI-checked artifact names its human: `via: <human-name>` plus the AI/model family, e.g. `checker: Sam via: Claude (Anthropic) | PASS`. Shared-account work must carry the `via:` label of the human responsible for that session. Unlabeled AI output has no seat and does not count toward any gate.
3. **Checker independence.** A checker must be neither the proposer nor the actor of the PR, and must be a registered principal (named human, with their AI labeled if one did the checking).
4. **Same-family checker pairs are rejected.** The two checkers on a PR may not both be the same AI model family (e.g. two Claude-family seats, or two GPT-family seats), even under different humans/personas — that is one viewpoint wearing two name tags. At least one checker must be a different model family or a human checking without AI assistance. The proposer/actor's own model family also cannot supply both checkers. When in doubt, the shepherd rejects the pair and asks for a genuinely independent check.
   - Rationale, stated plainly: checker names are **self-asserted** — no software in this repo proves a named checker actually checked. Seat discipline above is what makes a PASS mean anything. (The predecessor repo's merge-gate software was deliberately not carried over.)
5. **CHECKED vs CERTIFY.** AI seats (and human contributors other than the owner) issue **CHECKED** verdicts: scoped, dated, bound to an exact head/SHA, with evidence. Only the **human owner** may **CERTIFY**, and only a named snapshot/scope with exceptions stated. No AI, persona, or checker pair certifies Mandellamatrix, a release, or `main`. The word "certified" in new text by anyone but the owner, about anything but an owner-certified snapshot, will be edited out.
6. **Ledger honesty.** Historical records stay historical. The Mandell-Ledger's last entry is 2026-12-21, its index reads 0023/0055, and it has no hash chain or signatures; Nova filed 6 entries and N.O.V.A.369 filed nothing. Do not paper over that: new receipts start a hash chain at a genesis anchor and claim **no retroactive trust** over pre-chain history (GOV-32/35).

## 4. Lifting the freeze

The freeze lifts when Phase 2 acceptance is met at one exact head (structured verdicts, registry census reconciles, mutation spot-checks go red, coverage published) **and** the owner records the lift as a decision receipt. Partial lifts (one lane, one subsystem) follow the exception rule in §1. Until then: truth, safety, verification, receipts — in that order.
