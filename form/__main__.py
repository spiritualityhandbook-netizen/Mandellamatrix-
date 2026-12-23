"""python -m form — alias for the one CLI door (launch.main).

Same arguments as `mandellamatrix` / `python3 launch.py`; there is
no separate status-render entry point anymore.
"""
import sys

try:
    from launch import main
except ImportError:  # source tree not on sys.path
    print("Run from the project root: python3 launch.py [YourName]",
          file=sys.stderr)
    raise SystemExit(2)

raise SystemExit(main())
