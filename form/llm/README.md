> STATUS: prerelease reference — carried over from the predecessor project; verify against current code before relying on details.

# form/llm/ — SIDE PACKAGE (not core Origin)

**Not required for Mandell Origin or offline acceptance.**

| Rule | Detail |
|------|--------|
| Scope | Local model bridge experiments |
| Import into open/repl | **Forbidden for core path** |
| Models / network | Optional; Origin must not depend |
| Acceptance path | Must work with this package absent |

See `form/CORE_SCOPE.md`.

Core loop stays offline:

`create → grow → confirm → sphere → save → load → visual`

## Provider honesty (Wave5)

Implemented: `gemini`, `grok`, `claude`, `ollama` (local).
Aliases, not separate providers: `aistudio` = `gemini` (same
endpoint/key) and `local` = `ollama`; fan-out (`call_all`,
`enhance_matrix`, `--all`) dedupes aliases so one key is never
billed twice as two providers. `copilot` is **not implemented**:
no model call is made, `detect()` reports it unavailable, and
calling it returns `ok=False` / `copilot_not_implemented` —
never a fake success.
