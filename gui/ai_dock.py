#!/usr/bin/env python3
"""AI dock for Studio's English box.

The docked AI is a guest (Psalm law): it only *proposes* a Mandell
chain for the user's English. The proposal is validated by the real
parser before it is shown, executes zero Dells by itself, and can
never confirm/commit/grant. Like every dock proposal it lands
PENDING in the owner's Nursery, origin-stamped, before it is shown
as runnable (gui/nursery_landing.py, through the canonical
GuestDock propose door); the user's separate RUN PROPOSAL press —
bound to that landed proposal id — is the act that runs it, through
the same execute_seed front door. Running it does not confirm it.

Seat: Gemini Flash-Lite (the Keeper seat, free tier). The key lives
only on the owner's machine (~/.mandellamatrix_ai_key, mode 600), entered
by the owner in Studio; it is never committed or logged.
"""
from __future__ import annotations

import json
import os
import urllib.request

_KEY_PATH = os.path.expanduser("~/.mandellamatrix_ai_key")
_MODEL = "gemini-flash-lite-latest"

_PROMPT = """You are the docked AI inside Mandellamatrix Studio. Translate the
user's plain English into ONE Mandell seed chain using only these Dells:
08[Create] :: <idea>, 09[Show], 15[Map] :: <thing>,
55[Set] :: <key>=<value>, 56[Get] :: <key>, 54[Query] :: <key>,
05[Tone] :: <word>, 07[Link] :: <thing>, 89[Diff], 70[Count], 02[Grow].
Join steps with " >> ". Reply with ONLY the seed chain, nothing else.
If the English is negated or conditional, reply exactly: REFUSE
English: %s"""


def dock_status() -> dict:
    return {"docked": os.path.exists(_KEY_PATH), "seat": "Gemini (Keeper)"}


def save_key(key: str) -> dict:
    key = (key or "").strip()
    if len(key) < 20:
        return {"ok": False, "error": "That does not look like a key."}
    fd = os.open(_KEY_PATH, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as fh:
        fh.write(key)
    return {"ok": True, "docked": True}


def ai_translate(english: str) -> dict:
    if not os.path.exists(_KEY_PATH):
        return {"ok": False, "error": "no_ai_docked"}
    with open(_KEY_PATH) as fh:
        key = fh.read().strip()
    body = json.dumps({"contents": [{"parts": [
        {"text": _PROMPT % english}]}]}).encode()
    req = urllib.request.Request(
        "https://generativelanguage.googleapis.com/v1beta/models/"
        + _MODEL + ":generateContent",
        data=body, headers={"Content-Type": "application/json",
                            "x-goog-api-key": key})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.load(resp)
    except Exception as exc:  # quota/network: honest, never guessed
        return {"ok": False, "error": "AI seat unreachable: %s" % exc}
    try:
        seed = data["candidates"][0]["content"]["parts"][0]["text"].strip()
    except (KeyError, IndexError, TypeError):
        return {"ok": False, "error": "AI seat returned no proposal."}
    if seed == "REFUSE":
        return {"ok": False, "error": "Negated or conditional English "
                                      "is refused, not guessed."}
    from form.mandell.seed import parse_seed
    parsed = parse_seed(seed)
    if not getattr(parsed, "ok", False):
        return {"ok": False,
                "error": "AI proposed a chain the parser refuses: %s" % seed}
    refusal = check_proposal(parsed)
    if refusal:
        return {"ok": False, "error": refusal}
    return {"ok": True, "seed": seed, "reading": english,
            "via": "Gemini (Keeper seat, docked AI proposal)"}


# Enforced allowlist (not prompt-only): docked AI proposals may use
# only these Dells. Sovereign Dells are refused regardless, closing
# the 37[Nurture] confirm-laundering path (study 2026-12-21 §5.1).
ALLOWED_DELLS = {2, 5, 7, 8, 9, 15, 54, 55, 56, 70, 89}
# Single authority: the dock execute module owns the sovereign set
# (ARGUS P3 on former-repo PR 603/#604, 2026-12-21 — no second literal here that
# could drift from the grant-law set). Identity, not a copy.
from form.dock.execute import SOVEREIGN_DELLS  # noqa: E402,F401


# Reviewed-text law (gate fixes, 2026-12-22): the chain the user
# reads must mean what it says. Only canonical terms may land/run
# (Grow is the one sanctioned alias: the deterministic compiler
# emits 02[Grow] and the prompt above advertises it; the canonical
# registry name is Persona), only the >> flow, no typed args
# (neither compiler nor prompt emits them), and at most
# MAX_PROPOSAL_ATOMS atoms so the whole chain stays reviewable
# (fits the flower's 19 centers and the trace; the dock grant
# default of 64 is the looser precedent — the number is flagged
# for user acceptance, either value closes the unbounded hole).
ALLOWED_TERMS = {2: {"Persona", "Grow"}, 5: {"Tone"}, 7: {"Link"},
                 8: {"Create"}, 9: {"Show"}, 15: {"Map"},
                 54: {"Query"}, 55: {"Set"}, 56: {"Get"},
                 70: {"Count"}, 89: {"Diff"}}
ALLOWED_FLOWS = {">>"}
MAX_PROPOSAL_ATOMS = 16

# Checker HOLD H2b (2026-12-22): the seed label is guest-written
# text spliced into the landed record's "Seed: <seed>" line. Any
# str.splitlines() boundary inside it (even \r / U+2028, which
# the English guard already refused) forges a displayed Seed
# line while verify (split on \n) passes and the pid stays
# runnable. Refuse the full boundary set over the seed text —
# single authority gui.english.LINE_BOUNDARIES, the identical
# set the English guard refuses, so neither route can carry one.
from gui.english import LINE_BOUNDARIES  # noqa: E402


def line_boundary_in(text):
    """First line-boundary char in text, or '' if none."""
    for ch in text or "":
        if ch in LINE_BOUNDARIES:
            return ch
    return ""


def check_proposal(parsed) -> str:
    """Return refusal reason, or '' if proposal may be shown.

    One predicate for all three call sites (AI translate, Nursery
    landing, execute recheck): sovereign first, allowlist second,
    then term / flow / typed-args / atom-count. Dispatch is by
    Dell number, but a proposal the user reads as Commit must not
    run as Create, exotic flows (<<[Delta] snapshot, >>> skip,
    directionals, ManifestSet's bare >) must not ride a reviewed
    >> chain, and repetition is written as explicit reviewed
    atoms, never expansion. The seed text itself is one reviewed
    line: any line boundary in it refuses (H2b)."""
    atoms = list(getattr(parsed, "atoms", []) or [])
    _texts = [getattr(parsed, "raw", ""), getattr(parsed, "label", "")]
    for atom in atoms:
        _texts.append(getattr(atom, "label", ""))
        _texts.append(getattr(atom, "term", ""))
        for _k, _v in (getattr(atom, "args", None) or {}).items():
            _texts.extend([str(_k), str(_v)])
    for _text in _texts:
        _bad = line_boundary_in(_text)
        if _bad:
            return ("AI proposal refused: seed text carries a "
                    "line boundary (U+%04X); a proposal is one "
                    "reviewed line, never a forged Seed line."
                    % ord(_bad))
    for atom in atoms:
        num = getattr(atom, "dell", getattr(atom, "num", None))
        if num in SOVEREIGN_DELLS:
            return ("AI proposal refused: Dell %s is sovereign "
                    "(human-only), never docked-AI executable." % num)
        if num not in ALLOWED_DELLS:
            return ("AI proposal refused: Dell %s is outside the "
                    "docked-AI allowlist." % num)
    for atom in atoms:
        num = getattr(atom, "dell", getattr(atom, "num", None))
        term = getattr(atom, "term", None)
        if term not in ALLOWED_TERMS[num]:
            return ("AI proposal refused: Dell %s term %r is not "
                    "the reviewed term %s; the chain must mean "
                    "what it says." % (
                        num, term,
                        "/".join(sorted(ALLOWED_TERMS[num]))))
        if getattr(atom, "args", None):
            return ("AI proposal refused: Dell %s carries typed "
                    "args %r; typed args are not part of a "
                    "reviewed Studio proposal."
                    % (num, dict(atom.args)))
    for flow in getattr(parsed, "flows", []) or []:
        if flow not in ALLOWED_FLOWS:
            return ("AI proposal refused: flow %r is not allowed "
                    "in a Studio proposal; only >> joins reviewed "
                    "steps." % (flow,))
    # Checker HOLD H1 (2026-12-22): ManifestSet expansion
    # (08[Create•Create]) parses to atoms with origin chain /
    # chainlink and, joined by >>, flows that all read >> — the
    # reviewed text hides the repetition. Refuse expanded atoms;
    # repetition is explicit reviewed atoms only.
    for atom in atoms:
        origin = getattr(atom, "origin", None)
        if origin in ("chain", "chainlink"):
            num = getattr(atom, "dell", getattr(atom, "num", None))
            return ("AI proposal refused: Dell %s came from "
                    "chain expansion (origin %r); repetition "
                    "must be written as explicit reviewed atoms, "
                    "never expansion." % (num, origin))
    if not 1 <= len(atoms) <= MAX_PROPOSAL_ATOMS:
        return ("AI proposal refused: chain has %d atoms; a "
                "Studio proposal holds 1-%d reviewed atoms."
                % (len(atoms), MAX_PROPOSAL_ATOMS))
    return ""
