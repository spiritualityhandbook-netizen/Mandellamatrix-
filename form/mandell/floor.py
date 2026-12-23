"""Floor — immutable. More foundational than Mandellamatrix.

Ace ruling 2026-12-21 (floor synchronicity model):
  Alpha  beyond beginning/end — infinity both ways, everything that
         could possibly exist; fractal down to a finite thought with
         entry AND seal (one door both ways; reconciles source/beginning
         with Dell 20 Alpha close/finalize)
  Delta  change — every change checkpointed and receipted
  Omega  bound — limit / definition of done, checkable
  Omni   whole field — one is all, all is one, synchronicity
  Like attracts like — resonance/harmony (affinity/pulse scoring in resonance; verita coherence is a parallel check)
Functional only: mapping the realm of thought. Nothing above the floor
may override it; everything snaps in and out of it.
"""

FLOOR = ("Alpha", "Delta", "Omega", "Omni")
NOVA_MODE = "Cheat only"  # Nova is not Floor; cheat-only edge

FLOOR_MEANINGS = {
    "Alpha": "beyond beginning/end — infinity both ways, fractal to a finite thought, entry and seal",
    "Delta": "change — checkpointed and receipted",
    "Omega": "bound — limit / definition of done",
    "Omni": "whole field — one is all, all is one, synchronicity",
}


_UNSET = object()


def assert_floor_intact(candidates=_UNSET) -> bool:
    """Floor integrity. With no argument, checks the locked FLOOR.
    With candidates (e.g. a pack/manifest floor), checks THAT against
    the locked floor — a mismatched candidate is a failure, never
    silently ignored."""
    if list(FLOOR) != ["Alpha", "Delta", "Omega", "Omni"]:
        raise RuntimeError("Floor integrity failure")
    if candidates is not _UNSET:
        if not isinstance(candidates, (list, tuple)):
            raise RuntimeError(
                f"Floor integrity failure: candidate floor {candidates!r} "
                f"is not a list/tuple")
        cand = list(candidates)
        if cand != list(FLOOR):
            raise RuntimeError(
                f"Floor integrity failure: candidate floor {cand!r} "
                f"!= locked floor {list(FLOOR)!r}")
    return True


def floor_status():
    assert_floor_intact()
    return {"floor": list(FLOOR), "nova": NOVA_MODE, "locked": True,
            "meanings": dict(FLOOR_MEANINGS)}
