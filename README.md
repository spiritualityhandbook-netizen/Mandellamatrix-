# Mandellamatrix

> **PRERELEASE 0.5.0a1 — public and experimental.** Main is uncertified; owner
> acceptance is pending. The last AI-checked snapshot was `7e573307`
> (2026-11-27). AI review is labeled CHECKED; only the human owner
> certifies. See [docs/CLAIMS.md](docs/CLAIMS.md) for what we claim and
> [LIMITATIONS.md](LIMITATIONS.md) for what does not work yet.

Mandellamatrix is a local-first idea environment with Mandell, a structured
language for thinking with a computer and AI. You create ideas, grow
them, and review proposals — AI proposals stay pending until a human
confirms. The core loop runs offline with no account and no network.

The loop, in six verbs:

```text
create → grow → proposals → confirm → look → save
```

## Install (2 minutes)

You need Python 3.10 or newer. Check with `python3 --version`.

```bash
git clone https://github.com/spiritualityhandbook-netizen/Mandellamatrix.git
cd Mandellamatrix
python3 launch.py YourName
```

No dependencies to install: the core is standard-library only.
Verify the install with `python3 scripts/install_smoke.py`.
Alternatively `pip install .` installs the same door as the
`mandellamatrix` command (`mandellamatrix YourName`,
`mandellamatrix --help`, `mandellamatrix --version`).
Your state lives outside the code, in `~/.mandellamatrix/state`
(or `$MANDELLAMATRIX_STATE_DIR` if you set it); a legacy in-tree
`form/state/` is copied there once, intact, on first run.
Windows and macOS launchers (`Launch Mandellamatrix.bat` /
`Launch Mandellamatrix.command`) are included but not yet proven on clean
machines — see [LIMITATIONS.md](LIMITATIONS.md).

## First success

At the `you>` prompt:

```text
create an idea called test
grow ideas 2
proposals
confirm all
look
save
quit
```

Expected: `grow` leaves 1 proposal in the review queue (output calls
it the Nursery), `confirm all` confirms it, `save` reports
`ideas=3`. A real sandboxed text capture of exactly this loop —
labeled as a transcript, not a screenshot — is in
[docs/captures/first-success-transcript.txt](docs/captures/first-success-transcript.txt);
screenshot placeholders and capture instructions are in
[docs/SCREENSHOTS.md](docs/SCREENSHOTS.md).

Then run `python3 launch.py YourName` again — your idea should still
be there. If it is not, that is a bug; please report it (see
[SECURITY.md](SECURITY.md) for private reporting of security issues,
and the issue tracker for everything else).

Type `help` in the REPL for the command list. Longer guides:
[docs/INSTALL.md](docs/INSTALL.md) ·
[docs/TUTORIAL.md](docs/TUTORIAL.md) ·
[docs/START_HERE.md](docs/START_HERE.md) ·
[docs/VOCABULARY.md](docs/VOCABULARY.md) (12 core terms, alias layer,
starter-12 operators) · [PRERELEASE_GATE.md](PRERELEASE_GATE.md)
(what still blocks a non-prerelease claim, with evidence)

## Naming map

One product, three names with distinct jobs — intentional, not
scattered:

| Name | What it is |
|---|---|
| **Mandellamatrix** | The product and this repository |
| **Mandell** | The structured language inside it |
| **Dells** | The operators of Mandell (internal identifiers such as `form/`, `dell_matrix/`, `DellMatrixDock`, and `dellmatrix_*` tool names keep their historical spelling for stability) |

## Surfaces and maturity

| Surface | Tier | Notes |
|---|---|---|
| Terminal REPL (`launch.py`) | Supported | The core loop above |
| Studio GUI (`gui/`) | Preview | Cannot confirm/commit yet — disclosed, not hidden |
| Live visual (`form/dell_matrix/`) | Preview | Localhost only, per-launch token required |
| Dock / HCN | Experimental | AI-seat machinery, still being unified |
| Internal APIs | Internal | No stability promise in prerelease |

## Join and maintain

Anybody can maintain Mandellamatrix; mostly AI maintains it, sponsored by
named humans. Humans sign up, name themselves, and bring their own
AIs. Humans merge; AIs propose; only the owner certifies.

    python3 launch.py signup <handle> <Display Name>
    python3 launch.py seat add <handle> <seat> <provider/model> [proposer|checker]
    python3 launch.py whoami

In the REPL the same commands act on you and take no handle:
`signup <handle> <Display Name>`, `whoami`, `seat list`,
`seat add <name> <provider/model> [proposer|checker]`,
`seat remove <name>` (`help you` in the REPL). Known prerelease bug:
REPL `whoami`/`seat` currently refuse a registered principal whose
display name differs from their handle — the CLI commands above
work; see [LIMITATIONS.md](LIMITATIONS.md). Plain meanings for
every technical word: `help words` or
[docs/GLOSSARY.md](docs/GLOSSARY.md).

Start here: [JOIN.md](JOIN.md) and [CONTRIBUTING.md](CONTRIBUTING.md).

## Honest status

This is a fresh, scrubbed snapshot of a long-running project (see
[MANIFEST.md](MANIFEST.md) for provenance: what was carried over, what
was excluded, and why). Earlier descriptions of this project as an
"OS", a "DNA evolution core", or similar were retired — they described
a vision, not the shipped product. The vision may return as roadmap;
it is not marketed as present.

## License

MIT for code. Wikipedia-derived roots-table data
(`form/mandell/lm_table_*.json`) is CC BY-SA 4.0 — see
[NOTICE](NOTICE) for the carve-out and attribution.
