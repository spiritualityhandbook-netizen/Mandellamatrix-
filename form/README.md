# form/ — Mandellamatrix core package

> **PRERELEASE — public and experimental.** See
> [LIMITATIONS.md](../LIMITATIONS.md).

Internal package map. The supported door is
`python3 launch.py YourName` from the repository root; the
modules below are Internal tier (no stability promise).

| Area | What it is |
|---|---|
| `form/repl.py`, `form/open.py` | Terminal REPL and program open/render |
| `form/mandell/` | Mandell language: registry of 101 Dells, executor, diagnostics |
| `form/dell_matrix/` | Live visual (Preview), blank/give flows, acceptance policy |
| `form/dock/` | AI-seat dock machinery (Experimental) |
| `form/hcn/` | HCN experimental surfaces |
| `form/avatar/`, `form/duobeta/`, `form/llm/` | Small optional packages; llm needs your own provider keys |
| `form/*_test.py` | Legacy test harness; structured verdicts are planned |

Historical identifiers (`form/`, `dell_matrix/`, `DellMatrixDock`,
`dellmatrix_*` tool names) keep their spelling for stability —
see the naming map in the [README](../README.md).
