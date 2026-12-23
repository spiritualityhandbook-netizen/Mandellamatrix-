#!/usr/bin/env python3
"""R5 tranche B — pair manifest/intent + live_pair classification.

The live pair (program_<owner>.json + nursery_<owner>.json) is
per-file atomic, never pair-atomic. Tranche A closed silent
program-side lost update; tranche B closes false certainty:
hybrid is a NAMED state everywhere, classify-only, no auto-repair,
no authority change (confirm/rollback untouched).

Mechanism: every canonical save of either member writes a small
intent journal (pair_intent_<owner>.json, atomic) before writing,
then updates the pair manifest (pair_manifest_<owner>.json:
generation + both member sha256) and clears intent after.
Classification compares live bytes to the manifest — coherent
ONLY with byte evidence (positive evidence law); no manifest =
unsealed_unknown, never coherent. Intent present with writer
unchanged = intent_unresolved (crash between intent and write).
"""
from __future__ import annotations

import hashlib
import json
import os
from typing import Any, Dict, Optional


def _state_dir() -> str:
    from form.persist import _STATE_DIR
    return _STATE_DIR


def _safe(owner: str) -> str:
    from form.persist import _safe_owner
    return _safe_owner(owner)


def manifest_path(owner: str) -> str:
    return os.path.join(_state_dir(),
                        f"pair_manifest_{_safe(owner)}.json")


def intent_path(owner: str) -> str:
    return os.path.join(_state_dir(),
                        f"pair_intent_{_safe(owner)}.json")


# ARGUS0017: unreadable is not absence. A member that exists but
# cannot be read (directory, permission) hashes to this marker,
# never None, so it can never equal a null manifest digest.
_UNREADABLE = "unreadable:"


def _hash(path: str) -> Optional[str]:
    try:
        with open(path, "rb") as fh:
            return hashlib.sha256(fh.read()).hexdigest()
    except FileNotFoundError:
        return None
    except OSError as exc:
        return f"{_UNREADABLE}{type(exc).__name__}"


def live_pair_hashes(owner: str) -> Dict[str, Optional[str]]:
    from form.persist import _path
    from form.dell_matrix.nursery import owner_nursery_path
    return {"program": _hash(_path(owner)),
            "nursery": _hash(owner_nursery_path(owner))}


def _read_json(path: str) -> Optional[Dict[str, Any]]:
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def _atomic_json(path: str, data: Dict[str, Any]) -> None:
    # Own atomic write (temp + fsync + replace), deliberately NOT
    # atomic_write_json: pair bookkeeping is classify-only metadata
    # and must not consume member-save fault-injection slots or
    # otherwise perturb the save paths it describes (dcc_xvii M1/M2
    # count member saves; c9189d3 reds).
    import tempfile
    blob = json.dumps(data, sort_keys=True).encode("utf-8")
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path),
                               prefix=".pair_", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(blob)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def write_pair_intent(owner: str, writer: str) -> None:
    """Journal intent before a canonical member save. Best-effort:
    intent failure never fails the save it describes."""
    try:
        manifest = _read_json(manifest_path(owner)) or {}
        _atomic_json(intent_path(owner), {
            "owner": owner, "writer": writer,
            "generation": manifest.get("generation", 0),
            "before": live_pair_hashes(owner),
        })
    except Exception:
        pass


def clear_pair_intent(owner: str) -> None:
    try:
        os.remove(intent_path(owner))
    except OSError:
        pass


def record_pair_coherence(owner: str, writer: str) -> None:
    """After a canonical member save: stamp manifest with current
    live hashes, clear intent. Best-effort, never fails the save."""
    try:
        existing = _read_json(manifest_path(owner))
        if writer == "nursery" and existing is not None and existing.get("nursery_sha256") is not None:
            # Nursery-only save is nursery-ahead until the program
            # side saves: manifest stays at last joint coherence.
            clear_pair_intent(owner)
            return
        manifest = existing or {}
        hashes = live_pair_hashes(owner)
        _atomic_json(manifest_path(owner), {
            "owner": owner,
            "generation": int(manifest.get("generation", 0)) + 1,
            "program_sha256": hashes["program"],
            "nursery_sha256": hashes["nursery"],
            "updated_by": writer,
        })
        clear_pair_intent(owner)
    except Exception:
        pass


def classify_live_pair(owner: str) -> str:
    """coherent | hybrid_nursery_ahead | hybrid_program_ahead |
    diverged | intent_unresolved | unsealed_unknown.
    Observation only: reads bytes, mutates nothing."""
    manifest = _read_json(manifest_path(owner))
    if manifest is None:
        return "unsealed_unknown"
    live = live_pair_hashes(owner)
    if any(isinstance(v, str) and v.startswith(_UNREADABLE)
           for v in live.values()):
        # No byte evidence for an unreadable member: unknown,
        # never coherent/hybrid/diverged (ARGUS0017).
        return "unsealed_unknown"
    prog_same = live["program"] == manifest.get("program_sha256")
    nurs_same = live["nursery"] == manifest.get("nursery_sha256")
    intent = _read_json(intent_path(owner))
    if intent is not None and prog_same and nurs_same:
        return "intent_unresolved"
    if prog_same and nurs_same:
        return "coherent"
    if prog_same and not nurs_same:
        return "hybrid_nursery_ahead"
    if nurs_same and not prog_same:
        return "hybrid_program_ahead"
    return "diverged"
