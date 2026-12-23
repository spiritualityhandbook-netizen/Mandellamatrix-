# Glossary — plain meanings

Every technical word the program prints, in plain words. The same
list is available inside the program: type `help words` (or
`glossary`). Receipts print a plain result first and technical
details after; this page explains the details.

- **idea** — one thing you are thinking about, kept in your space
- **proposal** — a suggested new idea; it changes nothing until you confirm it
- **confirm** — say yes to a proposal, making it a real idea
- **nursery** — the waiting room where proposals sit until you confirm or reject them
- **grow** — ask the program to suggest new ideas from the ones you have
- **Mandell** — the program's own structured language, shown so you can see exactly what ran
- **seed** — a short Mandell instruction, like 35[Discover] :: inventory
- **Dell** — one numbered Mandell operator (a built-in capability), 00-100
- **route / routed** — which capability your words were sent to, and whether it actually ran
- **semantic** — the meaning the program understood from your words
- **receipt** — the record printed after a command: plain result first, technical details after
- **checkpoint** — a sealed snapshot of your work you can restore later
- **generation** — one sealed snapshot in a sequence; restoring picks one generation
- **principal** — a registered person in this program (see: whoami)
- **handle** — your short unique name, like ace; used to recognize you
- **seat** — one AI you bring, recorded by name and provider/model (never a key)
- **proposer / checker** — seat roles: a proposer suggests, a checker reviews; they must be different people
- **owner** — the one principal who can certify a release; humans merge, AIs propose
- **autosave** — saving for you when you quit with unsaved work, so nothing is silently lost

## You and your AIs

```text
signup <handle> <Display Name>   register yourself, once (in the REPL)
whoami                           show who you are running as
seat list                        list your AI seats
seat add <name> <provider/model> [proposer|checker]
seat remove <name>
```

In the REPL these act on you, so `seat add` takes no handle. On the
command line they take one:
`python3 launch.py seat add <handle> <seat> <provider/model> [proposer|checker]`.
See [JOIN.md](../JOIN.md).

## Saving and quitting

`save` saves now. `quit` with unsaved work asks first; in a script,
and when the input closes (EOF / Ctrl-D), it autosaves and says so.
The only way to throw unsaved work away is typing `quit discard`
(or answering "no" at the prompt). Nothing is silently lost.
