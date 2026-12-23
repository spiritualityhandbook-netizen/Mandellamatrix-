#!/usr/bin/env python3
"""Mandellamatrix — the one CLI entry point.

Usage:
  mandellamatrix [YourName]        start the REPL as a principal
  mandellamatrix signup <handle> <Display Name> [--owner]
  mandellamatrix whoami [handle]
  mandellamatrix seat add <handle> <seat> <provider/model> [proposer|checker]
  mandellamatrix seat list <handle>
  mandellamatrix seat remove <handle> <seat>
  mandellamatrix --help            this usage (exit 0, no state touched)
  mandellamatrix --version         version (exit 0, no state touched)

From a source checkout, `python3 launch.py ...` is the same door
with the same arguments; installed, the `mandellamatrix` console
script (pyproject.toml [project.scripts]) calls this module's
main(). There is no second supported entry point.

State lives outside the package: $MANDELLAMATRIX_STATE_DIR, or
~/.mandellamatrix/state by default (legacy form/state is copied
there once, intact, on first run; see form/state_paths.py).

A human signs up, names themselves, and brings their own AIs
(seats). Humans merge, AIs propose, only the owner certifies.
See JOIN.md. A typed name alone is not identity: unregistered
names are offered signup, never silently treated as a principal.
"""

import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
# Source checkout only: run from the tree so relative data paths
# resolve as before. Installed (site-packages, no pyproject.toml
# beside this file), never chdir into the package directory.
_SOURCE_TREE = os.path.isfile(os.path.join(ROOT, "pyproject.toml"))
if _SOURCE_TREE:
    os.chdir(ROOT)
    if ROOT not in sys.path:
        sys.path.insert(0, ROOT)

USAGE = __doc__.strip()


def _version():
    try:
        from form import __version__
        return __version__
    except Exception:
        from importlib.metadata import version
        return version("mandellamatrix")


def _registry():
    from form.principals import Registry
    return Registry()


def _front_door(argv):
    """Handle signup/whoami/seat commands. Returns exit code or None."""
    if not argv or argv[0] not in ("signup", "whoami", "seat"):
        return None
    from form.principals import RegistryError
    reg = _registry()
    try:
        if argv[0] == "signup":
            args = [a for a in argv[1:] if a != "--owner"]
            if len(args) < 2:
                print("Usage: mandellamatrix signup <handle> <Display Name> "
                      "[--owner]", file=sys.stderr)
                return 2
            principal = reg.signup(args[0], " ".join(args[1:]),
                                   claim_owner="--owner" in argv)
            print("Signed up: %s (%s)%s" % (
                principal["display_name"], principal["handle"],
                " — owner, certify rights" if principal["is_owner"]
                else ""))
            print("Bring your AIs: mandellamatrix seat add %s <seat> "
                  "<provider/model> [proposer|checker]"
                  % principal["handle"])
            return 0
        if argv[0] == "whoami":
            if len(argv) > 1:
                # Handle or unique display name (quoted, or split
                # across argv: whoami FV Owner). Ambiguous display
                # names raise RegistryError -> "Refused:" below.
                who = " ".join(argv[1:])
                principal = reg.find(who)
                if principal is None:
                    print("No principal %r. Sign up: mandellamatrix signup "
                          "%s <Display Name>" % (who, argv[1]))
                    return 1
                targets = [principal]
            else:
                targets = reg.principals()
                if not targets:
                    print("No principals yet. Sign up: mandellamatrix signup "
                          "<handle> <Display Name>")
                    return 0
            for p in targets:
                print("%s (%s)%s — %d AI seat(s)" % (
                    p["display_name"], p["handle"],
                    " [owner]" if p["is_owner"] else "", len(p["seats"])))
                for s in p["seats"]:
                    print("  seat %s: %s (%s)" % (s["name"],
                                                  s["provider_model"],
                                                  s["role"]))
            return 0
        # seat add|list|remove
        if len(argv) < 3:
            print("Usage: mandellamatrix seat add|list|remove <handle> ...",
                  file=sys.stderr)
            return 2
        verb, handle = argv[1], argv[2]
        # The seat target may be a handle or a unique display name
        # (quoted); resolve to the handle the registry keys on.
        # Unknown names fall through so seats/add/remove raise
        # their usual "no principal" refusal; ambiguous display
        # names raise RegistryError -> "Refused:" below.
        principal = reg.find(handle)
        if principal is not None:
            handle = principal["handle"]
        if verb == "list":
            seats = reg.seats(handle)
            if not seats:
                print("No AI seats for %s yet." % handle)
            for s in seats:
                print("seat %s: %s (%s)" % (s["name"],
                                            s["provider_model"], s["role"]))
            return 0
        if verb == "add" and len(argv) >= 5:
            seat = reg.add_seat(handle, argv[3], argv[4],
                                argv[5] if len(argv) > 5 else "proposer")
            print("Seat added: %s (%s, %s) for %s" % (
                seat["name"], seat["provider_model"], seat["role"],
                handle))
            return 0
        if verb == "remove" and len(argv) >= 4:
            seat = reg.remove_seat(handle, argv[3])
            print("Seat removed: %s" % seat["name"])
            return 0
        print(USAGE, file=sys.stderr)
        return 2
    except RegistryError as exc:
        print("Refused: %s" % exc, file=sys.stderr)
        return 1


def _resolve_owner(name):
    """Map a launch name to a registered principal when possible.

    Returning principals are recognized. A new name is offered
    signup (interactive) instead of silently becoming a principal;
    non-interactive runs proceed with a plain notice so scripts
    and tests keep working. With no name and no single principal
    to welcome back (and no first-run signup), the fallback is
    explicit guest — never a typed "Operator" identity, which
    the identity core refuses once any principal is registered.
    """
    from form.principals import GUEST_OWNER, RegistryError, is_guest_owner
    reg = _registry()
    if name and is_guest_owner(name):
        print("  Running as explicit guest (%s) — no principal, "
              "no permissions. Sign up: mandellamatrix signup "
              "<handle> <Display Name>" % name)
        return name
    if name:
        # Handle or unique display name: a returning principal is
        # recognized either way and never re-offered signup. An
        # ambiguous display name is refused, never guessed —
        # fall back to explicit guest and say to use the handle.
        try:
            principal = reg.find(name)
        except RegistryError as exc:
            print("  Refused: %s" % exc)
            print("  Running as explicit guest (%s) — relaunch with "
                  "your handle to sign in as yourself." % GUEST_OWNER)
            return GUEST_OWNER
        if principal is not None:
            print("  Welcome back, %s (%s)." % (principal["display_name"],
                                                principal["handle"]))
            return principal["display_name"]
        if sys.stdin.isatty():
            print("  No principal named %r yet." % name)
            answer = input("  Sign up as %s? [y/N] " % name).strip().lower()
            if answer in ("y", "yes"):
                try:
                    principal = reg.signup(
                        name, name,
                        claim_owner=reg.owner() is None
                        and not reg.principals())
                    print("  Signed up: %s (%s). Bring your AIs with "
                          "'seat add' in the REPL or mandellamatrix seat add."
                          % (principal["display_name"],
                             principal["handle"]))
                    return principal["display_name"]
                except RegistryError as exc:
                    print("  Signup refused: %s" % exc)
        else:
            print("  Note: %r is not a registered principal. "
                  "Sign up: python3 mandellamatrix signup %s <Display Name>"
                  % (name, name))
        return name
    principals = reg.principals()
    if len(principals) == 1:
        p = principals[0]
        print("  Welcome back, %s (%s)." % (p["display_name"], p["handle"]))
        return p["display_name"]
    if not principals and sys.stdin.isatty():
        print("  First run: sign up and name yourself (see JOIN.md).")
        handle = input("  Handle (lowercase, e.g. ace): ").strip()
        if handle:
            display = input("  Display name: ").strip() or handle
            try:
                principal = reg.signup(handle, display, claim_owner=True)
                print("  Signed up: %s (%s) — owner."
                      % (principal["display_name"], principal["handle"]))
                return principal["display_name"]
            except RegistryError as exc:
                print("  Signup refused: %s" % exc)
    print("  Running as explicit guest (%s) — no principal, "
          "no permissions. Sign up: mandellamatrix signup "
          "<handle> <Display Name>" % GUEST_OWNER)
    return GUEST_OWNER


def main(argv=None):
    """The one CLI entry point. Returns an exit code.

    --help/--version exit 0 and touch no state. Unknown flags and
    extra arguments exit 2. signup/whoami/seat are subcommands;
    anything else is at most one principal name for the REPL.
    """
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] in ("-h", "--help"):
        print(USAGE)
        return 0
    if argv and argv[0] in ("-V", "--version"):
        print("mandellamatrix %s (prerelease)" % _version())
        return 0
    if argv and argv[0] not in ("signup", "whoami", "seat"):
        if argv[0].startswith("-"):
            print("Unknown option: %s (try --help)" % argv[0],
                  file=sys.stderr)
            return 2
        if len(argv) > 1:
            print("Unexpected extra arguments: %s (try --help)"
                  % " ".join(argv[1:]), file=sys.stderr)
            return 2
    # Real run from here: create/migrate state outside the package
    # before anything reads it (registry, program, nursery).
    from form.state_paths import ensure_state_dir
    ensure_state_dir()
    code = _front_door(argv)
    if code is not None:
        return code
    print()
    print("  Mandellamatrix %s — prerelease (experimental)" % _version())
    owner = _resolve_owner(argv[0] if argv else None)
    print("  Offline. Type help for examples, or:")
    print("  create an idea called test")
    print()
    from form.repl import run
    # Resume saved state when it exists (README first-success promise:
    # run again and your idea is still there). Fresh owners start blank.
    do_load = False
    try:
        from form.persist import _path as _persist_path
        do_load = os.path.isfile(_persist_path(owner))
    except Exception:
        do_load = False
    run(owner=owner, do_load=do_load)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
