> STATUS: prerelease. Supported path: `python3 launch.py YourName` (Python 3.10+). Verify with `python3 scripts/install_smoke.py`.

# Install — Mandellamatrix 

> **PRERELEASE — public and experimental.** Supported path: `python3 launch.py YourName`. See [LIMITATIONS.md](../LIMITATIONS.md).


Offline. No account. No network required for the core loop.

---

## What you need

- **Python 3.10+** installed and on your PATH  
  Check: open a terminal and run `python --version` or `python3 --version`

If Python is missing:

- Windows: https://www.python.org/downloads/ (check “Add Python to PATH”)
- Mac: usually `python3` is available, or install from python.org / Homebrew
- Linux: `sudo apt install python3` (or your distro equivalent)

---

## Get the project

1. Download or clone this repository onto your computer.
2. Open the project folder (the one that contains `launch.py`).

---

## Start

**Any system** — in a terminal, from the project folder:

```bash
python3 launch.py YourName
```

Windows/macOS double-click launchers
(`Launch Mandellamatrix.bat` / `.command`) are included but not
yet proven on clean machines; the terminal path above is the
supported one. Verify with `python3 scripts/install_smoke.py`.

Or install the command: `pip install .` then `mandellamatrix
YourName` — the same entry point as `python3 launch.py`.
Your data is kept outside the code in `~/.mandellamatrix/state`
(set `MANDELLAMATRIX_STATE_DIR` to choose another folder; a
legacy `form/state/` folder is copied there once, intact, on
first run and left untouched for you to verify and remove).

---

## First minute

When the program starts you will see a prompt like `you>`.

Type:

```
help
```

Then try:

```
create an idea called test
grow ideas 2
proposals
confirm all
look
save
quit
```

Full walkthrough: [`docs/START_HERE.md`](START_HERE.md)

Acceptance path (offline, no AI):

```
create → grow → proposals → confirm → look → save
```

---

## If it does not start

| Symptom | Fix |
|---------|-----|
| `python` not found | Install Python and ensure PATH; try `python3` |
| Window opens then closes | Run from a terminal so you can read the error |
| Import errors | Run from the project root (folder with `launch.py`) |

Core never needs internet, API keys, or extra packages for the acceptance path.

---

## Not core (ignore for first use)

- `form/llm/` — SIDE (optional experiments)

Live path is **`form/`** only.
