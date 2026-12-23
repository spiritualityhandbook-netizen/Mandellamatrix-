#!/usr/bin/env python3
"""Indirect-execution grant law (EXEC-01/02, DOCK-01). INTEGRATION.

Grant-level rows through OwnerExecuteDock: Compose 99 bodies
(inline, Define/Alias/composition-stored, same-chain bindings,
nested) and Macro 48 replay term/label forms must be rechecked
against the grant allowlist + sovereign set BEFORE any atom runs.
Refusal is typed indirect_execution with zero program/nursery
mutation. Lawful allowlisted Compose bodies and non-replay Macro
display still run. Uuid owner in canonical state dir, cleaned up;
never a live owner.
"""
import glob, hashlib, json, os, shutil, sys, uuid
from datetime import datetime, timedelta, timezone
_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, _ROOT)
STATE = os.path.join(_ROOT, "form", "state")
TAG = uuid.uuid4().hex[:8]
OWNER = f"indirect{TAG}"
RESULTS = []
def _rec(n, c, d=""): RESULTS.append((n, bool(c), str(d)[:400]))
def _future(): return (datetime.now(timezone.utc)+timedelta(days=7)).isoformat()
def _cleanup():
    for pat in (f"*{OWNER}*", f"*indirect_{TAG}*"):
        for f in glob.glob(os.path.join(STATE, pat)):
            shutil.rmtree(f) if os.path.isdir(f) else os.remove(f)
        for f in glob.glob(os.path.join(STATE, ".locks", pat)):
            os.remove(f)
def _hashes():
    out = {}
    for kind in ("program", "nursery"):
        p = os.path.join(STATE, f"{kind}_{OWNER}.json")
        out[kind] = (hashlib.sha256(open(p, "rb").read()).hexdigest()
                     if os.path.exists(p) else None)
    return out
def _run(allow, text):
    """One grant-bound chain; returns (out, hashes_before, hashes_after)."""
    from form.dock.grants import GrantStore
    from form.dock.library import DellMatrixDock
    store = GrantStore(OWNER, STATE)
    issued = store.issue(tools=["execute_chain"], dell_allowlist=allow,
        expires_at=_future(), reason="indirect grant law probe",
        max_chains_per_session=5, max_atoms_per_chain=8)
    dock = DellMatrixDock.open(OWNER, guest=OWNER, state_dir=STATE,
                               grant_id=issued["grant_id"])
    before = _hashes()
    try:
        out = dock.call_tool("dellmatrix_execute_chain", {"text": text})
    finally:
        dock.call_tool("dellmatrix_undock", {})
    return out, before, _hashes()
def _kind(out): return (out.get("refusal") or {}).get("kind")
def _refused(name, allow, text):
    out, before, after = _run(allow, text)
    _rec(name + " refused indirect_execution",
         not out.get("ok") and _kind(out) == "indirect_execution", out)
    _rec(name + " zero program/nursery mutation", before == after,
         f"{before} -> {after}")
    return out
def main():
    _cleanup()
    try:
        # Seed an open transaction + history (Try/Set) lawfully.
        out, _, _ = _run([93, 55], "93[Try] > 55[Set] :: a=1")
        _rec("seed Try/Set executed", out.get("ok"), out)

        # EXEC-01: inline Compose body, sovereign + non-allowlisted.
        _refused("compose x=95 allow{93,99}", [93, 99],
                 "99[Compose] :: x=95")
        _refused("compose x=95 allow{99,95} sovereign beats allowlist",
                 [99, 95], "99[Compose] :: x=95")
        _refused("compose x=55 allow{99} non-allowlisted body", [99],
                 "99[Compose] :: x=55")
        _refused("compose raw x=95[Commit] allow{99}", [99],
                 "99[Compose] :: x=95[Commit]")
        _refused("compose nested x=42 allow{99,42}", [99, 42],
                 "99[Compose] :: x=42")
        _refused("compose nested x=48[replay] allow{99,48}", [99, 48],
                 "99[Compose] :: x=48[replay]")
        _refused("same-chain Try+compose x=95 allow{93,99}", [93, 99],
                 "93[Try] > 99[Compose] :: x=95")
        _refused("chain-embedded compose after Set allow{55,99}",
                 [55, 99], "55[Set] :: b=2 > 99[Compose] :: x=95")

        # EXEC-02/DOCK-01: Macro replay term form + chain-embedded.
        _refused("macro 48[replay] allow{48}", [48], "48[replay]")
        _refused("macro 48[Replay] allow{48}", [48], "48[Replay]")
        _refused("macro chain-embedded 48[replay] allow{70,48}",
                 [70, 48], "70[Count] > 48[replay]")
        _refused("retry 42 allow{42} still refused whole", [42],
                 "42[Retry]")

        # Define-stored body invoked in a later chain.
        out, _, _ = _run([97], "97[Define] :: d=95")
        _rec("define d=95 stored (inert)", out.get("ok"), out)
        _refused("compose invoke Define-stored d=95 allow{99}", [99],
                 "99[Compose] :: d")
        # Alias to the stored body, invoked later.
        out, _, _ = _run([98], "98[Alias] :: e=d")
        _rec("alias e=d stored", out.get("ok"), out)
        _refused("compose invoke Alias e->d=95 allow{99}", [99],
                 "99[Compose] :: e")
        # Same-chain Define then invoke: binding simulated pre-check.
        _refused("same-chain define+invoke g=95 allow{97,99}",
                 [97, 99], "97[Define] :: g=95 > 99[Compose] :: g")
        _refused("same-chain alias+invoke allow{98,99}", [98, 99],
                 "98[Alias] :: h=d > 99[Compose] :: h")

        # Lawful rows: allowlisted non-sovereign body runs; Macro
        # non-replay display runs; stored lawful body runs.
        out, _, _ = _run([99, 70], "99[Compose] :: x=70")
        _rec("lawful compose x=70 allow{99,70} executed",
             out.get("ok"), out)
        out, _, _ = _run([97], "97[Define] :: okd=70")
        _rec("define okd=70 stored", out.get("ok"), out)
        out, _, _ = _run([99, 70], "99[Compose] :: okd")
        _rec("lawful invoke Define-stored okd=70 executed",
             out.get("ok"), out)
        # Dell 96 Revert restores stored bindings from a snapshot,
        # so a later invoke in the same chain is unprovable from
        # pre-chain bindings and must refuse whole.
        _refused("revert+invoke okd allow{96,99,70}", [96, 99, 70],
                 "96[Revert] > 99[Compose] :: okd")
        out, _, _ = _run([48], "48[Macro] :: 3")
        _rec("lawful macro display allow{48} executed",
             out.get("ok"), out)
    finally:
        _cleanup()
    passed = sum(1 for _, c, _ in RESULTS if c)
    for n, c, d in RESULTS:
        print(("PASS " if c else "FAIL ") + n + ("" if c else f" :: {d}"))
    print(f"{passed}/{len(RESULTS)}")
    return 0 if passed == len(RESULTS) else 1
def smoke():
    return main() == 0
if __name__ == "__main__":
    raise SystemExit(main())
