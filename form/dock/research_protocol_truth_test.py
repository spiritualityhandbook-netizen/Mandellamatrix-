#!/usr/bin/env python3
"""Tranche 19 — research protocol truth (dept9 R01 + R06 slice + R10 slice).

R01: MCP initialize echoed any client protocolVersion unchecked,
claiming compatibility never tested. Negotiation must answer only a
version this server actually supports (the client then decides
whether it can speak that version); an unsupported, missing, or
non-string version is never echoed back as if agreed.

R10 slice: the guest session carried a second hardcoded copy of the
protocol version; both surfaces must negotiate through one authority.

R06 slice: ProviderResult.to_dict silently cut text at 8000 chars.
A cut must be disclosed with counts, never silent (same law as the
dock refusal detail bound).

Evidence class: INTEGRATION (direct handle() / to_dict()).
Isolated temp state only; no live Nursery touched.
"""
import json
import os
import sys
import tempfile

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

RESULTS = []


def _rec(name, cond, detail=""):
    RESULTS.append((name, bool(cond), str(detail)[:220]))


def _initialize(dock, params):
    reply = dock.handle({"jsonrpc": "2.0", "id": 1,
                         "method": "initialize", "params": params})
    return (reply or {}).get("result", {}).get("protocolVersion")


def main():
    from form.dock.mcp_server import PROTOCOL_VERSION, ReadOnlyDock
    from form.dock.session import GuestDock
    from form.llm.bridge import ProviderResult

    state = tempfile.mkdtemp(prefix="t19-state-")
    read_dock = ReadOnlyDock("T19ProbeOwner", state)
    guest_dock = GuestDock("T19ProbeOwner", "guest-ai-1", state)

    # -- R01: supported version is agreed as-is ------------------------
    _rec("read.supported_version_agreed",
         _initialize(read_dock, {"protocolVersion": PROTOCOL_VERSION})
         == PROTOCOL_VERSION)
    _rec("guest.supported_version_agreed",
         _initialize(guest_dock, {"protocolVersion": PROTOCOL_VERSION})
         == PROTOCOL_VERSION)

    # -- R01: unsupported version is never echoed ----------------------
    for label, dock in (("read", read_dock), ("guest", guest_dock)):
        got = _initialize(dock, {"protocolVersion": "2099-01-01"})
        _rec(f"{label}.unsupported_not_echoed",
             got == PROTOCOL_VERSION, got)
        got = _initialize(dock, {"protocolVersion": "2025-06-18"})
        _rec(f"{label}.newer_not_echoed",
             got == PROTOCOL_VERSION, got)
        # missing / empty / non-string: answer our supported version,
        # never echo the malformed value into the wire reply.
        for bad in ({}, {"protocolVersion": ""},
                    {"protocolVersion": 20241105},
                    {"protocolVersion": {"v": 1}},
                    {"protocolVersion": ["2024-11-05"]}):
            got = _initialize(dock, bad)
            _rec(f"{label}.malformed_{type(bad.get('protocolVersion')).__name__}",
                 got == PROTOCOL_VERSION, got)

    # -- R10 slice: one negotiation authority, no second literal -------
    import form.dock.session as session_mod
    with open(session_mod.__file__, encoding="utf-8") as fh:
        session_src = fh.read()
    _rec("session.no_hardcoded_protocol_version",
         '"2024-11-05"' not in session_src)
    from form.dock import mcp_server
    negotiate = getattr(mcp_server, "negotiate_protocol_version", None)
    _rec("mcp.negotiate_authority_exists", callable(negotiate))
    if callable(negotiate):
        _rec("mcp.negotiate_supported",
             negotiate(PROTOCOL_VERSION) == PROTOCOL_VERSION)
        _rec("mcp.negotiate_unsupported",
             negotiate("2099-01-01") == PROTOCOL_VERSION)
        _rec("mcp.negotiate_nonstring",
             negotiate(12345) == PROTOCOL_VERSION
             and negotiate(None) == PROTOCOL_VERSION)

    # -- R06 slice: bridge truncation disclosed, never silent ----------
    short = ProviderResult("fake", True, text="hello").to_dict()
    _rec("bridge.short_not_truncated",
         short["text"] == "hello"
         and short.get("text_truncated") is False, short)
    exact = ProviderResult("fake", True, text="x" * 8000).to_dict()
    _rec("bridge.exact_bound_not_truncated",
         len(exact["text"]) == 8000
         and exact.get("text_truncated") is False)
    over = ProviderResult("fake", True, text="y" * 8001).to_dict()
    _rec("bridge.over_bound_disclosed",
         len(over["text"]) == 8000
         and over.get("text_truncated") is True
         and over.get("text_original_chars") == 8001
         and over.get("text_retained_chars") == 8000, over.keys())
    _rec("bridge.reply_json_serializable",
         bool(json.dumps(over)))

    failed = [r for r in RESULTS if not r[1]]
    for name, ok, detail in RESULTS:
        print(f"{'PASS' if ok else 'FAIL'} {name}"
              + (f" :: {detail}" if not ok else ""))
    print(f"{len(RESULTS) - len(failed)}/{len(RESULTS)}")
    return 0 if not failed else 1


def smoke():
    return main() == 0


if __name__ == "__main__":
    sys.exit(main())
