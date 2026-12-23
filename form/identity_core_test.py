"""Identity-core tests: owner = registered principal or guest.

Standalone: python3 -m form.identity_core_test
Isolates all state in a fresh temp dir via
MANDELLAMATRIX_STATE_DIR, set before any form import (persist /
state_paths resolve the state dir at import). Never touches real
state. Prints n/m and exits nonzero on any failure.
"""
from __future__ import annotations

import os
import sys
import tempfile

_STATE = tempfile.mkdtemp(prefix="dm_identity_test_")
os.environ["MANDELLAMATRIX_STATE_DIR"] = _STATE
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from form.principals import (  # noqa: E402
    Registry, RegistryError, actor_can, require_permission,
    resolve_owner)
from form.open import Program, open_program  # noqa: E402
from form.persist import _safe_owner, list_checkpoints, load  # noqa: E402
from form.give_blank import give_blank  # noqa: E402
from form.seed_strong_ideas import plant  # noqa: E402

RESULTS = []


def _rec(name, cond, detail=""):
    RESULTS.append((name, bool(cond), detail))


def _raises(fn, exc=RegistryError):
    try:
        fn()
    except exc:
        return True
    return False


def main() -> int:
    # -- pre-registry migration path (no principals yet) ----------
    _rec("pre-registry unregistered owner allowed, labelled",
         resolve_owner("LegacyName")["identity_status"]
         == "unregistered")
    legacy = open_program("LegacyName")
    _rec("pre-registry program holds no permissions",
         legacy.identity_status == "unregistered"
         and not legacy.can("merge") and not legacy.can("propose"))
    default = open_program()
    _rec("default owner is explicit guest, not a typed name",
         default.owner == "guest" and default.is_guest
         and default.identity_status == "guest")

    # -- register principals + seats --------------------------------
    reg = Registry()
    reg.signup("ace", "Ace", claim_owner=True)
    reg.signup("bea", "Bea")
    reg.add_seat("bea", "Uni", "example/model-1", "proposer")
    reg.add_seat("ace", "Muse", "anthropic/muse", "checker")
    _rec("guest handle is reserved",
         _raises(lambda: reg.signup("guest", "Guest")))

    # -- enforcement once a principal exists -------------------------
    bea = open_program("bea")
    _rec("registered handle opens as principal",
         bea.principal_handle == "bea"
         and bea.identity_status == "principal" and not bea.is_guest)
    _rec("human can merge, cannot certify (via can())",
         bea.can("merge") and bea.can("propose")
         and not bea.can("certify"))
    _rec("owner principal can certify",
         open_program("ace").can("certify"))
    by_display = open_program("Bea")
    _rec("unique display name resolves to its principal",
         by_display.principal_handle == "bea"
         and by_display.owner == "Bea")
    _rec("typed Operator refused once registry exists",
         _raises(lambda: open_program("Operator")))
    _rec("unregistered typed name refused",
         _raises(lambda: open_program("Stranger")))
    _rec("empty owner refused once registry exists",
         _raises(lambda: open_program("")))
    _rec("Program(owner=..., guest=True) contradiction refused",
         _raises(lambda: Program(owner="bea", guest=True)))

    guest = open_program("guest:visitor")
    _rec("labelled guest opens with own namespace",
         guest.is_guest and guest.owner == "guest:visitor")
    _rec("guest holds no permissions",
         not any(guest.can(a) for a in
                 ("propose", "check", "merge", "certify"))
         and _raises(lambda: guest.require("merge")))
    _rec("guest=True with no owner is plain guest",
         open_program(guest=True).owner == "guest")

    # -- seat permissions via can() -----------------------------------
    _rec("proposer seat can propose, not merge/check",
         bea.can("propose", seat="Uni")
         and not bea.can("merge", seat="Uni")
         and not bea.can("check", seat="Uni"))
    ace = open_program("ace")
    _rec("checker seat can check only",
         ace.can("check", seat="Muse")
         and not ace.can("propose", seat="Muse"))
    _rec("unknown seat refused",
         _raises(lambda: bea.can("propose", seat="Nope")))
    _rec("actor_can: guest none, seat merge refused",
         not actor_can("guest", "propose")
         and not actor_can(("seat", "bea", "Uni"), "merge")
         and actor_can("bea", "merge"))
    _rec("require_permission refuses guest",
         _raises(lambda: require_permission("guest", "certify")))

    # -- persist paths --------------------------------------------------
    bea.save(reset=True)
    loaded = load("bea")
    _rec("persist save/load round-trips principal identity",
         loaded.owner == "bea" and loaded.principal_handle == "bea")
    _rec("persist load default is guest",
         load().owner == "guest")
    _rec("persist load of unregistered owner refused",
         _raises(lambda: load("Stranger")))
    _rec("list_checkpoints gated by identity",
         isinstance(list_checkpoints("bea"), list)
         and _raises(lambda: list_checkpoints("Stranger")))
    swapped = open_program("bea")
    swapped.owner = "ace"
    _rec("save under swapped identity refused",
         _raises(lambda: swapped.save()))
    _rec("Program.load default is guest",
         Program.load().owner == "guest")
    _rec("guest file stem distinct from legacy empty-owner stem",
         _safe_owner("guest") == "guest"
         and _safe_owner("") == "operator")

    # -- give_blank ------------------------------------------------------
    _rec("give_blank to unregistered recipient refused",
         _raises(lambda: give_blank("Stranger", confirm_reset=True)))
    _rec("give_blank by AI seat actor refused (merge-level)",
         _raises(lambda: give_blank(
             "bea", confirm_reset=True,
             actor=("seat", "bea", "Uni"))))
    given = give_blank("bea", confirm_reset=True, actor="ace")
    _rec("give_blank to principal by human actor works",
         given["identity_status"] == "principal"
         and given["principal_handle"] == "bea"
         and os.path.isfile(given["save"]))
    given_guest = give_blank(guest=True, confirm_reset=True)
    _rec("give_blank explicit guest works",
         given_guest["owner"] == "guest" and given_guest["is_guest"])

    # -- seed_strong_ideas ------------------------------------------------
    _rec("plant into unregistered owner refused",
         _raises(lambda: plant("Stranger", persist=False)))
    _rec("plant by checker seat refused (needs propose)",
         _raises(lambda: plant(
             "bea", persist=False, actor=("seat", "ace", "Muse"))))
    planted = plant("bea", persist=False, actor=("seat", "bea", "Uni"))
    _rec("plant by proposer seat works",
         planted["ok"] and len(planted["planted"]) >= 4
         and planted["principal_handle"] == "bea")
    _rec("plant default is guest",
         plant(persist=False)["owner"] == "guest")

    # -- ambiguous display names never guessed ---------------------------
    reg.signup("cy", "Shared Name")
    reg.signup("dee", "Shared Name")
    _rec("ambiguous display name refused, handle still works",
         _raises(lambda: open_program("Shared Name"))
         and open_program("cy").principal_handle == "cy")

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
