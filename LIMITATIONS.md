# Limitations (prerelease, honest list)

What does not work yet, stated plainly. If you hit something not on
this list, it is a bug — please report it.

- **Uncertified.** Main has not been certified by the owner. The last
  AI-checked snapshot is from 2026-11-27. Treat prerelease builds as
  experimental; keep your own backups of any state you care about.
- **Studio GUI cannot confirm/commit.** The preview Studio can show
  proposals but the confirm path lives in the terminal REPL.
- **Identity is a local registry, not authentication.** Principals
  and AI seats exist (`form/principals.py`; see JOIN.md) and the
  program/GUI doors resolve owners against the registry (or explicit
  guest), but the registry records who you claim to be on your
  machine. Known bug: REPL `whoami`/`seat` look you up by display
  name instead of handle, so they refuse a registered principal
  whose display name differs from their handle — use the
  `launch.py signup|seat|whoami` CLI until fixed (VERIFICATION.md).
  Public identity is your GitHub account; never treat a typed name
  as proof.
- **Windows/macOS launchers are unproven** on clean machines. The
  documented path is `python3 launch.py YourName` with
  Python 3.10+.
- **Autosave covers quit, not crashes.** Quitting with unsaved work
  prompts (terminal) or autosaves and says so (scripted/EOF); only
  explicit `quit discard` throws work away. A crash or power loss
  between saves can still lose work — `save` before anything risky.
- **One CLI door.** `mandellamatrix` (installed) and
  `python3 launch.py` (source checkout) are the same entry point;
  `--help`/`--version` exit 0 without touching state, unknown
  flags exit 2. Deeper internal entry points (`python -m form.*`)
  are not a supported surface and not all audited yet.
- **State lives outside the package** in `~/.mandellamatrix/state`
  (or `$MANDELLAMATRIX_STATE_DIR`); legacy `form/state/` is copied
  there once, intact and never overwritten, on first run — verify
  the copy before deleting the old directory yourself.
- **The full test suite has never completed end-to-end.** Structured
  verdicts now replace output-scraping, and every originally-RED
  entry was dispositioned and re-run green per-entry, but there is
  no full-regression summary line (multi-hour serial gate), so the
  suite must not be called green (VERIFICATION.md).
- **Vocabulary is larger than it should be.** The full operator canon
  is reference material; new users should stick to the six-verb loop
  in the README.
- **Network surfaces are optional and separate.** The core loop is
  offline. LLM/dock features need your own provider keys and are
  experimental; never commit keys.
- **No hosted service.** Mandellamatrix is local-only. There is no cloud
  account, sync, or multiplayer in prerelease.
- **No real screenshots yet.** Only a labeled text transcript of the
  first-success loop exists; placeholders and exact capture
  instructions are in docs/SCREENSHOTS.md.
- **Vocabulary budget is a docs rule, not yet output reality.**
  Beginner docs use ≤12 core terms with an alias layer
  (docs/VOCABULARY.md), but program output still says e.g. "Nursery"
  for the review queue.
- **Prerelease gate is open.** PRERELEASE_GATE.md lists every
  blocker with evidence; until it closes, "prerelease, public and
  experimental" is the strongest accurate claim.
