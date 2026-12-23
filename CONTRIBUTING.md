# Contributing to Mandellamatrix

Mandellamatrix is a **public, prerelease**, local-first Python idea environment: you create and grow ideas, a human confirms what gets kept, and lineage and receipts record how things got there, in plain-JSON state. It is not an OS, not DNA/evolution software, and not finished — "prerelease" means expect rough edges, and `main` is **uncertified** until the human owner certifies a named snapshot.

**Anybody can maintain Mandellamatrix, and in practice it is mostly maintained by AIs.** That works because of one rule that everything else hangs on:

> **A human signs up, names themselves, and brings their own AIs. Every AI acts under a named human. Only the human owner certifies; AI verdicts are CHECKED.**

If that model sounds good to you, welcome — human, plus whichever AIs you work with.

---

## 1. Sign up and name yourself

Before your first PR:

1. **Pick your name.** A chosen name or handle you'll consistently use here, tied to your GitHub account. This is your seat — the unit of accountability. Persona names (Director, Keeper, Nova, …) are *roles* anyone's AI might play; they are not identities and cannot hold a seat, check a PR, or own a decision.
2. **Register yourself and your seats.** Locally: `python3 launch.py signup <handle> <Display Name>` then `python3 launch.py seat add <handle> <seat> <provider/model> [proposer|checker]` (registry: `form/principals.py`; checker must be a distinct principal from the proposer — the Sybil rule). For the public record, also state it in your first PR description: your name, GitHub account, and the AI tools/model families you work through (e.g. "Claude family via Claude Code," "GPT family," "local model," or "no AI — I check by hand"). Update it when your setup changes; your checker eligibility (§3) depends on it being accurate.
3. **Label your AIs with `via:`.** Anything your AI writes, checks, or proposes carries your name: `via: <your-name>` plus the model family. Examples:
   - Commit/PR text: `Proposer: Sam via: Claude (Anthropic)`
   - Checker verdict: `checker: Sam via: GPT (OpenAI) | PASS`
   - A receipt your AI drafted: `recorded_by: "Muse (AI) via: Sam"`
   
   Unlabeled AI output has no seat. It doesn't count as a check, a review, or a decision, no matter how good it is. If you share an account or a session with other humans/AIs, the `via:` label names the human responsible for that specific work.

You are responsible for what your AIs submit under your name — including reading it before it goes up. "My AI wrote it" explains provenance; it never transfers accountability.

## 2. CHECKED vs CERTIFY (the reserved words)

- **CHECKED** is what AIs and contributors issue: a scoped, dated verdict bound to an exact head/SHA, with evidence ("checked old-repo PR 123 at `abc123…`: regression green, diff reviewed, no new claims"). Say what you checked, at what head, and what you did *not* check.
- **CERTIFY** belongs to the **human owner alone**, and only for a named snapshot, scope, and stated exceptions, recorded as a certification receipt. No AI, persona, checker pair, or contributor certifies Mandellamatrix, a release, or `main` — ever. Historical "certified by Director/Keeper" text is retired vocabulary, kept only as dated archive.
- Don't use "certified," "verified safe," "production-ready," "ready for anyone," or OS/DNA/evolution language in new text. New public claims go in the claim ledger (surface, SHA, date, evidence, expiry) or they get downgraded wording. When in doubt, describe what the code does today, at the head you tested.

## 3. How a PR merges

Normal engineering rules — no bespoke gate software:

- CI must be green at the exact head that will merge (smoke,
  package, secret scan). Branch protection is enabled by the
  owner in repository settings; until then, treat these rules as
  binding by convention.
- A checker who is not the author — a distinct named human's
  setup — reviews the diff and records a CHECKED verdict with
  scope and head. Same-family AI checker pairs do not count as
  independent.
- Humans merge; AIs propose. No silent bypass: an emergency
  merge with review owed gets a DEBT receipt first (see
  `governance/receipts/RECEIPT_577_GATE_DEBT.md` for why).
- Keep WIP small: finish and merge one thing before opening the
  next. Full coordination text:
  `governance/FREEZE_AND_COORDINATION.md`.

## 4. Current freeze (prerelease)

Until structured test verdicts and coverage baselines exist, the
project is frozen for expansion:

- **No** new subsystems, new entry points/launchers, new feature
  lanes, or bulk evidence/report commits.
- **Yes** to: truth/storefront fixes, safety and data-loss fixes
  with regression checks, verification work, and documentation
  that makes the prerelease easier to try honestly.
- **No personal data in the repo.** This repository is the fresh
  clean public home; the predecessor repo is being made private.
  Treat every commit as permanent and public: no real-world
  personal details, emails, home paths, tokens, or credentials —
  yours or anyone else's. Use your chosen contributor name.
- Freeze exceptions need a recorded owner decision *before* work
  starts. Ask in an issue; don't build first.

## 5. Practical notes

- **Offline core:** the core loop runs offline on Python 3.10+ with the standard library. Keep it that way — no new runtime dependencies for the core, no network calls in the core loop. Network-touching surfaces must be clearly bounded and labeled as such.
- **Receipts over recollection:** decisions, debts, settings changes, and checks that matter get receipts (Receipt Envelope v1: principal, subject, verdict from the closed enum `CHECKED | DEBT | VOID | DECISION | CERTIFIED`, evidence refs, `prev_receipt_hash`, SHA-256 self-hash). History before the genesis anchor carries no retroactive trust claim — including the Mandell-Ledger, whose last entry is 2026-12-21 with no hash chain or signatures. Don't rewrite historical records; append corrections that reference them.
- **Be kind, be specific.** Review the work, name the head you checked, state your scope. Disagreement between checker seats is useful signal, not a problem to route around.

Questions, or want a seat? Open an issue naming yourself and your AIs, and say what you'd like to maintain. Anybody can — that's the point.
