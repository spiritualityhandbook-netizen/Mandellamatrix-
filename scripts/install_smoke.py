#!/usr/bin/env python3
"""Install smoke check for Mandellamatrix (prerelease).

Run after cloning, on a clean machine:
    python3 scripts/install_smoke.py

Checks (all subprocesses run with MANDELLAMATRIX_STATE_DIR pointed
at a throwaway temp directory, so the smoke never touches real
user state and never writes inside the package tree):
  1. Python >= 3.10
  2. `python3 launch.py --help` prints usage and exits 0
     (it must NOT start the REPL or create state)
  3. `python3 launch.py --version` exits 0 and prints the version
  4. An unknown flag exits 2
  5. Core modules import (form.repl, gui.server)
Prints PASS/FAIL per check; exit code 0 only if all pass.
This script is part of the prerelease gate; it is verified at
first-run time on a clean machine, not assumed.
"""

import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def check(name, ok, detail=""):
    print("%s %s %s" % ("PASS" if ok else "FAIL", name, detail))
    return ok


def main():
    results = []
    results.append(check(
        "python>=3.10", sys.version_info >= (3, 10),
        "found %s" % sys.version.split()[0]))
    with tempfile.TemporaryDirectory(prefix="mandellamatrix-smoke-") as td:
        env = dict(os.environ,
                   MANDELLAMATRIX_STATE_DIR=os.path.join(td, "state"))
        proc = subprocess.run(
            [sys.executable, "launch.py", "--help"],
            capture_output=True, text=True, timeout=30, cwd=ROOT, env=env)
        results.append(check(
            "launch.py --help exits 0 with usage, no state created",
            proc.returncode == 0 and "Usage:" in proc.stdout
            and not os.path.exists(env["MANDELLAMATRIX_STATE_DIR"])))
        proc = subprocess.run(
            [sys.executable, "launch.py", "--version"],
            capture_output=True, text=True, timeout=30, cwd=ROOT, env=env)
        results.append(check(
            "launch.py --version exits 0",
            proc.returncode == 0
            and proc.stdout.strip().startswith("mandellamatrix "),
            proc.stdout.strip()))
        proc = subprocess.run(
            [sys.executable, "launch.py", "--no-such-flag"],
            capture_output=True, text=True, timeout=30, cwd=ROOT, env=env)
        results.append(check(
            "unknown flag exits 2", proc.returncode == 2))
        for mod in ("form.repl", "gui.server"):
            proc = subprocess.run(
                [sys.executable, "-c", "import %s" % mod],
                capture_output=True, text=True, timeout=60, cwd=ROOT,
                env=env)
            results.append(check("import %s" % mod, proc.returncode == 0,
                                 proc.stderr.strip()[-200:]))
    print("SMOKE %s" % ("PASS" if all(results) else "FAIL"))
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
