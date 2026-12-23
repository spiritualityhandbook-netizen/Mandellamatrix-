#!/usr/bin/env python3
"""Install smoke check for Mandellamatrix (prerelease).

Run after cloning, on a clean machine:
    python3 scripts/install_smoke.py

Checks (importing core modules may create local state dirs):
  1. Python >= 3.10
  2. `python3 launch.py --help` prints usage and exits 0
     (it must NOT start the REPL)
  3. Core modules import (form.repl, gui.server)
Prints PASS/FAIL per check; exit code 0 only if all pass.
This script is part of the prerelease gate; it is verified at
first-run time on a clean machine, not assumed.
"""

import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def check(name, ok, detail=""):
    print("%s %s %s" % ("PASS" if ok else "FAIL", name, detail))
    return ok


def main():
    results = []
    results.append(check(
        "python>=3.10", sys.version_info >= (3, 10),
        "found %s" % sys.version.split()[0]))
    proc = subprocess.run(
        [sys.executable, "launch.py", "--help"],
        capture_output=True, text=True, timeout=30, cwd=ROOT)
    results.append(check(
        "launch.py --help exits 0 with usage",
        proc.returncode == 0 and "Usage:" in proc.stdout))
    for mod in ("form.repl", "gui.server"):
        proc = subprocess.run(
            [sys.executable, "-c", "import %s" % mod],
            capture_output=True, text=True, timeout=60, cwd=ROOT)
        results.append(check("import %s" % mod, proc.returncode == 0,
                             proc.stderr.strip()[-200:]))
    print("SMOKE %s" % ("PASS" if all(results) else "FAIL"))
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
