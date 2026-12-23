#!/usr/bin/env python3
"""English box: plain English -> Mandell seed (the AI chain of thought).

Ruling (Ace, 2026-12-21): everything the user does is plain English;
the seed chain is the AI's chain of thought made visible on demand,
never a language the user must write.

This translator is deliberately honest and small: it compiles only
clauses it can prove, refuses negated/conditional input (the queue's
intake guard), and refuses anything it does not understand instead of
guessing. Translation executes zero Dells; running the seed stays the
user's explicit RUN press in Studio.
"""
from __future__ import annotations

import re

_NEGATED = re.compile(
    r"\b(not|never|no|don't|do not|if|unless|maybe|perhaps)\b", re.I)
# Seed-syntax guard (gate fixes, 2026-12-22): the English box is
# plain English only. Free captures below splice into seed text,
# so seed syntax typed as "English" (create x >> 55[Set] ::
# pwned=1) used to compile an authored chain. Whole-input refusal
# before clause splitting; the error contains "refused" so the
# server never falls through to the AI dock with it. Capability
# loss, named: legitimate English containing ::, brackets or >>
# (e.g. "create plan [draft]") now refuses with a plain-English
# explanation instead of compiling. Checker HOLD H2/H2b
# (2026-12-22): every Python str.splitlines() boundary spliced
# into a capture forges a displayed "Seed:" line while the real
# Seed line differs, so the full boundary set refuses like \n —
# not only \r/U+2028/U+2029 (H2) but also VT/FF/FS/GS/RS/NEL
# (H2b bypass). LINE_BOUNDARIES is the single authority for the
# set; gui.ai_dock.check_proposal and gui.nursery_landing import
# it so the AI-seed-label route refuses the identical set.
LINE_BOUNDARIES = frozenset(
    "\n\r\v\f\x1c\x1d\x1e\x85\u2028\u2029")
_SEED_SYNTAX = re.compile(
    r">>>|>>|<<\[Delta\]|<:>|:>|<:|::|\d{1,3}\s*\[|\]|•"
    r"|[\n\r\v\f\x1c\x1d\x1e\x85\u2028\u2029]")
_CLAUSE_SEP = re.compile(r"\s*(?:,?\s+and then|,?\s+then|;|\.)\s*", re.I)

_PATTERNS = [
    (re.compile(r"^(?:create|make|plant|start)\s+(?:an?\s+|the\s+)?(.+)$", re.I),
     lambda m: ("08[Create] :: " + m.group(1).strip(),
                "Create " + m.group(1).strip())),
    # "nurture it" compiles to 02[Grow], never 37[Nurture]: Dell 37
    # is sovereign (human-only confirm path) and a proposal chain
    # containing it can neither land as runnable nor execute as an
    # AI proposal (Codex P2 on former-repo PR 604). Grow is the allowlisted
    # growth Dell the docked-AI prompt also uses.
    (re.compile(r"^(?:nurture|grow)\s+(?:it|that|.+)$", re.I),
     lambda m: ("02[Grow]", "Grow it")),
    (re.compile(r"^(?:show|display|render)\s*(?:it|that|me)?$", re.I),
     lambda m: ("09[Show]", "Show it")),
    (re.compile(r"^(?:set|remember)\s+([\w ]+?)\s+(?:to|is|=)\s+(.+)$", re.I),
     lambda m: ("55[Set] :: %s=%s" % (
         m.group(1).strip().replace(" ", "_"), m.group(2).strip()),
         "Remember %s is %s" % (m.group(1).strip(), m.group(2).strip()))),
    (re.compile(r"^(?:get|fetch|what is|what's)\s+([\w ]+?)\??$", re.I),
     lambda m: ("56[Get] :: " + m.group(1).strip().replace(" ", "_"),
                "Fetch " + m.group(1).strip())),
    (re.compile(r"^(?:query|inspect)\s+([\w ]+)$", re.I),
     lambda m: ("54[Query] :: " + m.group(1).strip().replace(" ", "_"),
                "Inspect " + m.group(1).strip())),
    (re.compile(r"^(?:set\s+the\s+)?tone\s+(?:to\s+)?(\w+)$", re.I),
     lambda m: ("05[Tone] :: " + m.group(1), "Tone " + m.group(1))),
    (re.compile(r"^link\s+(?:to\s+)?(.+)$", re.I),
     lambda m: ("07[Link] :: " + m.group(1).strip(),
                "Link to " + m.group(1).strip())),
    (re.compile(r"^(?:map|open the map)$", re.I),
     lambda m: ("15[Map]", "Map it")),
    (re.compile(r"^map\s+(?:my\s+|the\s+)?(.+)$", re.I),
     lambda m: ("08[Create] :: " + m.group(1).strip()
                + " >> 15[Map] :: " + m.group(1).strip().replace(" ", "_")
                + " >> 09[Show]",
                "Map " + m.group(1).strip())),
    (re.compile(r"^(?:diff|what changed)\??$", re.I),
     lambda m: ("89[Diff]", "What changed")),
    (re.compile(r"^(?:count|how many)\??$", re.I),
     lambda m: ("70[Count]", "Count")),
]


def english_to_seed(english: str) -> dict:
    """Compile plain English to a seed. Zero Dells executed."""
    text = re.sub(r"^i (?:want|would like|need) to\s+", "", (english or "").strip(), flags=re.I)
    if not text:
        return {"ok": False, "error": "Say something in English first."}
    if _NEGATED.search(text):
        return {"ok": False,
                "error": "Negated or conditional English is refused, "
                         "not guessed. Say what you want directly."}
    if _SEED_SYNTAX.search(text):
        return {"ok": False,
                "error": "Seed syntax in the English box is refused, "
                         "not compiled. Say it in plain English — "
                         "the chain is built for you."}
    clauses = [c.strip(" ,") for c in _CLAUSE_SEP.split(text) if c.strip(" ,")]
    seeds, readings = [], []
    for clause in clauses:
        for pattern, build in _PATTERNS:
            m = pattern.match(clause)
            if m:
                seed, reading = build(m)
                seeds.append(seed)
                readings.append(reading)
                break
        else:
            return {"ok": False,
                    "error": "I don't understand %r yet, so I won't "
                             "guess. Try: create X, then nurture it, "
                             "then show it. Or: set price to 49." % clause}
    return {"ok": True, "seed": " >> ".join(seeds),
            "reading": " then ".join(readings), "clauses": clauses,
            "via": "deterministic English compiler"}
