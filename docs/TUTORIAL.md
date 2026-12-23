> STATUS: prerelease reference — carried over from the predecessor project; verify against current code before relying on details.

# Tutorial — Mandellamatrix 

> **PRERELEASE — public and experimental.** Supported path: `python3 launch.py YourName`. See [LIMITATIONS.md](../LIMITATIONS.md).


Offline. About 2 minutes.

---

## Start the program

See [`INSTALL.md`](INSTALL.md) if you have not opened it yet.

```bash
python3 launch.py YourName
```

At the `you>` prompt type:

```
tutorial
```

(or `start`) — the program will walk you through the acceptance path.

---

## Manual path (same steps)

| Step | Type this | What you should see |
|------|-----------|---------------------|
| 1 | `create an idea called test` | Created idea: "test" |
| 2 | `grow ideas 2` | Ringed growth · Nursery pending |
| 3 | `proposals` | List of pending proposals |
| 4 | `confirm all` | Confirmed N proposal(s) |
| 5 | `sphere` | Form → sphere |
| 6 | `save` | Session saved · file path |
| 7 | `load` | Session loaded · render |
| 8 | `visual` | Path to HTML — open in browser offline |

That is the full acceptance path:

```
create → grow → proposals → confirm → look → save
```

---

## Top commands

```
help          short list
help more     full list
help you      whoami · seat · signup — you and your AIs
help words    plain meanings (docs/GLOSSARY.md)
whoami        who you are running as
status        where you are
lattice       structure view
rank          sort nursery
lang list     EN · LA · ES · FR
```

---

## Tips

- Growth never writes the live matrix until you **confirm**.
- Quitting with unsaved work asks first, or autosaves and says so;
  only `quit discard` throws unsaved work away.
- `visual` is offline HTML — open the printed path in any browser.
- No internet, no API keys, no AI required for this path.
