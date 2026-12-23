"""python -m form  ->  open the program (status render).

For the interactive REPL use: python3 launch.py [YourName]
"""
import sys

if len(sys.argv) > 1 and sys.argv[1] in ("-h", "--help"):
    print("Usage: python3 -m form [--smoke]")
    print("Renders program status. Interactive REPL:")
    print("  python3 launch.py [YourName]")
else:
    from form.open import main

    main()
