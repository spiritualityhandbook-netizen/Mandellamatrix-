#!/usr/bin/env python3
"""Shared dock primitives: one refusal constructor, one owner rule
(R10/DOCK-12 duplicate-authority combine).

Before tranche 18, ``_refusal`` was defined separately in a2a,
grants, http_api, mcp_server, and tokens — same shape, drifting
detail bounds (a2a/http copies never bounded diagnostic detail).
This module is the single authority; dock modules import it as
``_refusal`` so call sites and wire shapes are unchanged.

Shape: ``{"ok": False, "refusal": {"kind": ..., "reason": ...}}``.
The grant store's historical wire shape names the text ``message``
instead of ``reason``; that difference is preserved explicitly via
``message_key="message"`` at its import site, not by a second
constructor. Psalm standing keeps its own envelope
(``error``/``authority``/``confirm`` fields) — a different contract,
named there, not a copy of this one.

Diagnostic ``detail`` is bounded here, once, with counts — callers
pass it whole; a cut is disclosed, never silent (T7 law).
"""
from __future__ import annotations

import re
from typing import Any, Dict

_DETAIL_MAX = 300

# Sovereign Dells: atoms that must never run through a dock
# execute chain or enter Psalm latitude, whatever an allowlist
# says (root command, Lock, Checkpoint/Rollback, Simulate,
# Nursery lifecycle, Commit). Single authority (PSALM-10);
# execute.py and psalm_latitude.py import this exact object.
SOVEREIGN_DELLS = frozenset({1, 23, 27, 28, 31, 37, 95})

# One owner-slug rule for every dock store (DOCK-12): host-established
# owners become filename components, so traversal shapes refuse at
# construction everywhere, not only in some stores. ``..`` is refused
# even though the slug charset allows dots (adapter-registry law).
OWNER_OK = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")


def owner_slug_ok(owner: Any) -> bool:
    return isinstance(owner, str) and bool(OWNER_OK.match(owner)) \
        and ".." not in owner


def dock_refusal(kind: str, reason: str, *,
                 message_key: str = "reason",
                 **extra: Any) -> Dict[str, Any]:
    detail = extra.get("detail")
    if isinstance(detail, str) and len(detail) > _DETAIL_MAX:
        extra["detail"] = detail[:_DETAIL_MAX]
        extra["detail_truncated"] = True
        extra["detail_original_chars"] = len(detail)
        extra["detail_retained_chars"] = _DETAIL_MAX
    return {"ok": False,
            "refusal": {"kind": kind, message_key: reason, **extra}}
