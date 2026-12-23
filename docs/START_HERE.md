# Start here — Mandellamatrix

> **PRERELEASE — public and experimental.** Supported path:
> `python3 launch.py YourName`. See
> [LIMITATIONS.md](../LIMITATIONS.md).

Mandellamatrix is a local-first idea environment. Mandell is its
structured language; Dells are Mandell's operators. AI proposals
stay pending until a human confirms — that gate is the product.

## The loop

```text
create → grow → proposals → confirm → look → save
```

```bash
python3 launch.py YourName
```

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

Run it again with the same name — your idea should still be
there. Type `help` for commands, `tutorial` for the guided path,
`whoami` to see who you are running as, and `help words` for plain
meanings of every technical word ([GLOSSARY.md](GLOSSARY.md)).
Forgot `save`? Quitting with unsaved work asks first (in a script
it autosaves and says so); only `quit discard` throws work away.

## Where next

- [INSTALL.md](INSTALL.md) — install and troubleshooting
- [TUTORIAL.md](TUTORIAL.md) — two-minute walkthrough
- [LIVE_VISUAL.md](LIVE_VISUAL.md) — Preview visual surface
- [../JOIN.md](../JOIN.md) — sign up, name yourself, bring your AIs
- [../LIMITATIONS.md](../LIMITATIONS.md) — what does not work yet

Surfaces and maturity tiers are listed in the
[README](../README.md). Internal entry points (`python -m form.*`)
are not supported doors in prerelease.
