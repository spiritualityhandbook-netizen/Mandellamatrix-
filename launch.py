#!/usr/bin/env python3
"""Simple launcher — double-click or: python launch.py [OwnerName]"""

import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
os.chdir(ROOT)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def main():
    if len(sys.argv) > 1 and sys.argv[1] in ("-h", "--help"):
        print("Usage: python3 launch.py [YourName]")
        print("Starts the Mandellamatrix terminal REPL (prerelease).")
        print("YourName names your local owner plane; default: Operator.")
        return
    owner = "Operator"
    if len(sys.argv) > 1 and sys.argv[1].startswith("-"):
        print("Unknown option: %s (try --help)" % sys.argv[1],
              file=sys.stderr)
        raise SystemExit(2)
    if len(sys.argv) > 1:
        owner = sys.argv[1]
    print()
    print("  Mandellamatrix — prerelease (experimental)")
    print("  Offline. Type help for examples, or:")
    print("  create an idea called test")
    print()
    from form.repl import run
    run(owner=owner)


if __name__ == "__main__":
    main()
