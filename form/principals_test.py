"""Front-door principal registry tests (signup, seats, permissions).

Standalone: python3 -m form.principals_test  (uses a temp dir;
never touches real state). Prints n/m for the legacy harness and
exits nonzero on any failure.
"""
from __future__ import annotations

import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from form.principals import Registry, RegistryError  # noqa: E402

RESULTS = []


def _rec(name, cond, detail=""):
    RESULTS.append((name, bool(cond), detail))


def _raises(fn):
    try:
        fn()
    except RegistryError:
        return True
    return False


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "principals.json")
        reg = Registry(path)

        ace = reg.signup("Ace", "Ace", claim_owner=True)
        _rec("signup normalizes handle", ace["handle"] == "ace")
        _rec("first principal can claim owner", ace["is_owner"] is True)
        _rec("created date recorded", bool(ace["created"]))
        _rec("duplicate handle refused",
             _raises(lambda: reg.signup("ace", "Other")))
        _rec("reserved handle refused",
             _raises(lambda: reg.signup("operator", "Op")))
        _rec("bad handle refused",
             _raises(lambda: reg.signup("9bad handle!", "Bad")))
        _rec("empty display name refused",
             _raises(lambda: reg.signup("bea", "  ")))

        bea = reg.signup("bea", "Bea")
        _rec("second principal not owner", bea["is_owner"] is False)
        _rec("owner cannot be re-claimed",
             _raises(lambda: reg.signup("cy", "Cy", claim_owner=True)))
        _rec("returning principal recognized",
             reg.get("BEA")["display_name"] == "Bea")
        _rec("unknown principal is None", reg.get("nobody") is None)

        seat = reg.add_seat("bea", "Uni", "example/model-1", "proposer")
        _rec("seat added", seat["role"] == "proposer")
        reg.add_seat("ace", "Muse", "anthropic/muse", "checker")
        _rec("duplicate seat refused",
             _raises(lambda: reg.add_seat("bea", "uni", "x/y")))
        _rec("bad seat role refused",
             _raises(lambda: reg.add_seat("bea", "Zed", "x/y", "merger")))
        _rec("seat for unknown principal refused",
             _raises(lambda: reg.add_seat("nobody", "Zed", "x/y")))
        _rec("seats listed", len(reg.seats("bea")) == 1)

        _rec("human can merge", reg.can(("human", "bea"), "merge"))
        _rec("human cannot certify",
             not reg.can(("human", "bea"), "certify"))
        _rec("owner can certify", reg.can(("human", "ace"), "certify"))
        _rec("proposer seat can propose",
             reg.can(("seat", "bea", "Uni"), "propose"))
        _rec("proposer seat cannot check/merge/certify",
             not reg.can(("seat", "bea", "Uni"), "check")
             and not reg.can(("seat", "bea", "Uni"), "merge")
             and not reg.can(("seat", "bea", "Uni"), "certify"))
        _rec("checker seat can check only",
             reg.can(("seat", "ace", "Muse"), "check")
             and not reg.can(("seat", "ace", "Muse"), "propose")
             and not reg.can(("seat", "ace", "Muse"), "merge"))
        _rec("unknown actor refused",
             _raises(lambda: reg.can(("human", "ghost"), "merge")))
        _rec("unknown action refused",
             _raises(lambda: reg.can(("human", "bea"), "delete")))

        _rec("sybil: self-check refused", not reg.can_check("bea", "bea"))
        _rec("distinct principal can check", reg.can_check("bea", "ace"))
        _rec("unregistered checker refused",
             _raises(lambda: reg.can_check("bea", "ghost")))

        removed = reg.remove_seat("bea", "Uni")
        _rec("seat removed", removed["name"] == "Uni"
             and reg.seats("bea") == [])
        _rec("removing missing seat refused",
             _raises(lambda: reg.remove_seat("bea", "Uni")))

        reg2 = Registry(path)
        _rec("registry persists across reload",
             [p["handle"] for p in reg2.principals()] == ["ace", "bea"]
             and reg2.owner()["handle"] == "ace"
             and len(reg2.seats("ace")) == 1)

    passed = sum(1 for _, ok, _ in RESULTS if ok)
    for name, ok, detail in RESULTS:
        print("%s %s %s" % ("PASS" if ok else "FAIL", name, detail))
    print("%d/%d" % (passed, len(RESULTS)))
    return 0 if passed == len(RESULTS) else 1



def smoke() -> bool:
    """Regress entry (form.regress): True iff every check passes."""
    RESULTS.clear()
    return main() == 0


if __name__ == "__main__":
    raise SystemExit(main())
