"""python -m form  ->  open the program (status render).

For the interactive REPL use: python3 launch.py [YourName]
"""
import sys

_args = sys.argv[1:]
if _args and _args[0] in ("-h", "--help"):
    print("Usage: python3 -m form [--smoke]")
    print("Renders program status. Interactive REPL:")
    print("  python3 launch.py [YourName]")
elif any(a != "--smoke" for a in _args):
    print("Unknown option: %s (try --help)"
          % next(a for a in _args if a != "--smoke"), file=sys.stderr)
    raise SystemExit(2)
else:
    from form.open import main

    main()
