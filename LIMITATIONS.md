# Limitations (prerelease, honest list)

What does not work yet, stated plainly. If you hit something not on
this list, it is a bug — please report it.

- **Uncertified.** Main has not been certified by the owner. The last
  AI-checked snapshot is from 2026-11-27. Treat prerelease builds as
  experimental; keep your own backups of any state you care about.
- **Studio GUI cannot confirm/commit.** The preview Studio can show
  proposals but the confirm path lives in the terminal REPL.
- **Identity is not yet bound to accounts in the product.** The
  `--owner` name in the REPL is a label, not proof. The named-principal
  and AI-seats build is planned (see JOIN.md for the model); until it
  lands, do not treat a typed name as authentication.
- **Windows/macOS launchers are unproven** on clean machines. The
  documented path is `python3 launch.py YourName` with
  Python 3.10+.
- **Save/quit traps exist.** Quitting can discard unsaved work in some
  paths; autosave and dirty-quit prompts are planned. Use `save`
  before `quit`.
- **CLI unification is in progress.** `launch.py --help` and
  `python3 -m form --help` print usage; some deeper entry points
  may still ignore unknown flags instead of erroring.
- **State lives inside the package tree** in places; a state-directory
  move outside the package is planned before packaging.
- **Test verdicts are being rebuilt.** The legacy harness scrapes
  pass counts from output; a structured verdict protocol is planned.
  A green legacy run is weaker evidence than it looks.
- **Vocabulary is larger than it should be.** The full operator canon
  is reference material; new users should stick to the six-verb loop
  in the README.
- **Network surfaces are optional and separate.** The core loop is
  offline. LLM/dock features need your own provider keys and are
  experimental; never commit keys.
- **No hosted service.** Mandellamatrix is local-only. There is no cloud
  account, sync, or multiplayer in prerelease.
