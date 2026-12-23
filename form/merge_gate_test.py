"""Merge-gate by construction — failing-first suite (Tier A item 2).

Contract: ``form.merge_gate.validate(body, head_sha)`` judges the
``merge-gate`` block in a PR body. A mergeable PR must carry, bound to
the EXACT head being merged: a proposer, an actor, two named checker
verdicts (PASS, distinct, neither proposer nor actor), and one
other-AI verdict (Director/Keeper/Fast Checker seat, CONFIRM or PASS).
Anything missing, stale, duplicated, malformed, or self-checked is
REFUSED (fail-closed, never raises). The CI job in
``.github/workflows/merge-gate.yml`` runs this on every PR event
including body edits, so a head move after verdicts turns the check
red until the gate is re-earned at the new head.

Failing-first shapes replayed here: the former-repo PR 577 shape (merged with
checker gate entirely owed) and the former-repo PR 570 shape (verdicts attached
to a superseded head after sync).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print(("PASS " if cond else "FAIL ") + name +
          ((": " + detail) if (detail and not cond) else ""), flush=True)


try:
    from form.merge_gate import validate
except Exception:
    validate = None

HEAD = "a" * 40
STALE = "b" * 40


def block(head=HEAD, proposer="Uni Δ", actor="Uni Δ",
          checkers=(("Zoe Ashby", "PASS"), ("Lola Marini", "PASS")),
          other=("Keeper (Gemini API)", "CONFIRM"), extra=()):
    lines = ["```merge-gate",
             "proposer: " + proposer,
             "actor: " + actor,
             "head: " + head]
    lines += ["checker: %s | %s" % c for c in checkers]
    if other is not None:
        lines.append("other-ai: %s | %s" % other)
    lines += list(extra)
    lines.append("```")
    return "Some PR prose.\n\n" + "\n".join(lines) + "\n"


def refused(body, head=HEAD):
    if validate is None:
        return False
    ok, refusals = validate(body, head)
    return (not ok) and bool(refusals)


def smoke():
    check("validator exists", validate is not None)
    if validate is None:
        print("0/%d" % len(RESULTS))
        return False

    ok, refusals = validate(block(), HEAD)
    check("complete gate at exact head passes", ok and not refusals,
          str(refusals))

    # former-repo PR 577 shape: no gate evidence at all.
    check("no gate block refused (577 shape)",
          refused("Merged on discipline alone."))
    check("empty body refused", refused(""))
    check("None body refused, no raise", refused(None))

    # former-repo PR 570 shape: verdicts bound to a superseded head.
    check("stale head refused (570 shape)", refused(block(head=STALE)))
    check("short head refused", refused(block(head="abc123")))
    check("head case must be exact lowercase hex",
          refused(block(head=HEAD.upper())))

    check("one checker refused",
          refused(block(checkers=(("Zoe Ashby", "PASS"),))))
    check("three checkers refused",
          refused(block(checkers=(("Zoe Ashby", "PASS"),
                                  ("Lola Marini", "PASS"),
                                  ("Rosa Lindholm", "PASS")))))
    check("same checker twice refused",
          refused(block(checkers=(("Zoe Ashby", "PASS"),
                                  ("zoe  ashby", "PASS")))))
    check("proposer as checker refused",
          refused(block(checkers=(("Uni Δ", "PASS"),
                                  ("Lola Marini", "PASS")))))
    check("actor as checker refused",
          refused(block(actor="Lane Worker",
                        checkers=(("lane worker", "PASS"),
                                  ("Lola Marini", "PASS")))))
    check("checker HOLD refused",
          refused(block(checkers=(("Zoe Ashby", "HOLD"),
                                  ("Lola Marini", "PASS")))))
    check("checker UNKNOWN refused",
          refused(block(checkers=(("Zoe Ashby", "UNKNOWN"),
                                  ("Lola Marini", "PASS")))))
    check("checker verdict lowercase refused (exact token)",
          refused(block(checkers=(("Zoe Ashby", "pass"),
                                  ("Lola Marini", "PASS")))))
    check("blank checker name refused",
          refused(block(checkers=(("", "PASS"), ("Lola Marini", "PASS")))))

    check("missing other-ai refused", refused(block(other=None)))
    check("other-ai HOLD refused",
          refused(block(other=("Director (OpenRouter)", "HOLD"))))
    check("other-ai non-seat refused",
          refused(block(other=("Some Chatbot", "CONFIRM"))))
    check("other-ai PASS accepted",
          validate(block(other=("Fast Checker (Groq)", "PASS")), HEAD)[0])
    check("other-ai seat substring trick refused",
          refused(block(other=("ex-Director fan club", "CONFIRM"))))
    check("other-ai same person as checker refused",
          refused(block(other=("Keeper Zoe Ashby", "CONFIRM"))))

    check("duplicate gate block refused",
          refused(block() + "\n" + block()))
    check("unknown field refused",
          refused(block(extra=("waiver: trust me",))))
    check("malformed line refused",
          refused(block(extra=("this is not a field",))))
    check("duplicate proposer field refused",
          refused(block(extra=("proposer: Someone Else",))))
    check("CRLF body (GitHub) accepted",
          validate(block().replace("\n", "\r\n"), HEAD)[0])
    check("verdict smuggling refused",
          refused(block(checkers=(("Zoe Ashby", "PASS | HOLD"),
                                  ("Lola Marini", "PASS")))))
    check("blank proposer refused", refused(block(proposer="")))
    check("blank actor refused", refused(block(actor=" ")))

    n = sum(1 for _, v in RESULTS if v)
    print("%d/%d" % (n, len(RESULTS)))
    return n == len(RESULTS)


if __name__ == "__main__":
    sys.exit(0 if smoke() else 1)
