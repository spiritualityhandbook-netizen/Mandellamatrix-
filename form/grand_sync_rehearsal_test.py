#!/usr/bin/env python3
"""Grand Synchronization rehearsal re-assessment instrument suite.

Pins: J-01..J-25 board derived from harness-family suites actually
registered in form/regress.py (never asserted), uncovered journeys
named NOT_RUN, SEQ readiness NOT YET ASSESSED preserved, evidence
packet grade law (file 06): FULL_SCOPE_PASS only with every packet
field + public path + cold restart; a claimed FULL that lacks them
is downgraded PARTIAL_SCOPE with the holes named. The instrument
never certifies and mutates nothing.
"""
import os

RESULTS = []


def _rec(name, cond, detail=""):
    RESULTS.append((name, bool(cond), str(detail)[:300]))


def smoke():
    from form.grand_sync_rehearsal import (
        JOURNEYS, SEQ_ROWS, board, grade_packet, PACKET_FIELDS)

    _rec("25 journeys J-01..J-25 exactly",
         [j[0] for j in JOURNEYS] ==
         ["J-%02d" % n for n in range(1, 26)], JOURNEYS[:2])
    _rec("SEQ rows SEQ1..SEQ6+Far preserved",
         [r[0] for r in SEQ_ROWS] ==
         ["SEQ1", "SEQ1.5", "SEQ2", "SEQ3", "SEQ4", "SEQ5", "SEQ6",
          "FAR"], SEQ_ROWS)

    b = board()
    _rec("board never certifies",
         b["certification"] == "never_from_this_instrument"
         and b["rehearsal_status"] == "REHEARSAL_NOT_RUN", b)
    _rec("all SEQ rows NOT YET ASSESSED",
         all(r["status"] == "NOT YET ASSESSED" for r in b["seq_rows"]),
         b["seq_rows"])
    covered = [j for j in b["journeys"] if j["harness_suite"]]
    uncovered = [j for j in b["journeys"] if not j["harness_suite"]]
    _rec("covered+uncovered = 25, counts named",
         len(covered) + len(uncovered) == 25
         and b["counts"] == {"journeys": 25, "harness_covered":
                             len(covered), "not_run": len(uncovered)},
         b["counts"])
    _rec("uncovered are NOT_RUN with reason, never passed",
         all(j["grade"] == "NOT_RUN" and j["reason"]
             for j in uncovered), uncovered)
    _rec("known uncovered set exact at this head",
         [j["journey_id"] for j in uncovered] ==
         ["J-11", "J-15", "J-18", "J-19", "J-20", "J-24", "J-25"],
         [j["journey_id"] for j in uncovered])
    _rec("covered suites exist on disk and are regress-registered",
         all(os.path.isfile(j["harness_suite"].replace(".", "/") + ".py")
             and j["regress_registered"] for j in covered), covered)
    _rec("covered grade is BASELINE_HARNESS_ONLY, not rehearsal pass",
         all(j["grade"] == "BASELINE_HARNESS_ONLY" for j in covered),
         covered[:2])

    # Derivation, not assertion: a board over an empty registry
    # covers nothing.
    empty = board(registered=set(), suite_exists=lambda s: False)
    _rec("empty registry => 0 covered, 25 NOT_RUN",
         empty["counts"]["harness_covered"] == 0
         and empty["counts"]["not_run"] == 25, empty["counts"])
    # Suite file present but unregistered does not count.
    unreg = board(registered=set(), suite_exists=lambda s: True)
    _rec("unregistered suite does not count as covered",
         unreg["counts"]["harness_covered"] == 0, unreg["counts"])

    full = {f: "x" for f in PACKET_FIELDS}
    full.update({"journey_id": "J-01", "cold_restart": "YES",
                 "public_action": "REPL subprocess PUBLIC_ENTRY_PATH",
                 "completion_status": "FULL_SCOPE_PASS"})
    g = grade_packet(full)
    _rec("complete packet keeps FULL_SCOPE_PASS",
         g["grade"] == "FULL_SCOPE_PASS" and not g["holes"], g)

    for hole in ("cold_restart", "public_action", "checker",
                 "observed_state_diff", "uncovered_cases"):
        p = dict(full)
        p[hole] = "" if hole != "cold_restart" else "NO"
        g = grade_packet(p)
        _rec("claimed FULL missing %s downgraded, hole named" % hole,
             g["grade"] == "PARTIAL_SCOPE"
             and any(hole in h for h in g["holes"]), g)

    p = dict(full, public_action="unit fixture only")
    g = grade_packet(p)
    _rec("unit-fixture-only FULL downgraded",
         g["grade"] == "PARTIAL_SCOPE"
         and any("public" in h for h in g["holes"]), g)

    _rec("non-dict packet refused whole",
         grade_packet("nope")["grade"] == "REFUSED", grade_packet("nope"))
    _rec("unknown journey refused",
         grade_packet(dict(full, journey_id="J-99"))["grade"] == "REFUSED",
         grade_packet(dict(full, journey_id="J-99")))
    _rec("BLOCKED_BY_AUTHORITY passes only with blocker named",
         grade_packet(dict(full, completion_status="BLOCKED_BY_AUTHORITY",
                           uncovered_cases=""))["grade"] == "PARTIAL_SCOPE"
         and grade_packet(dict(
             full, completion_status="BLOCKED_BY_AUTHORITY",
             uncovered_cases="blocker: Ace ruling owed"))["grade"]
         == "BLOCKED_BY_AUTHORITY")
    _rec("invented grade refused",
         grade_packet(dict(full, completion_status="CERTIFIED"))["grade"]
         == "REFUSED")

    failed = [r for r in RESULTS if not r[1]]
    for name, ok, detail in RESULTS:
        print(("PASS " if ok else "FAIL ") + name +
              ("" if ok else " :: " + detail))
    print("grand_sync_rehearsal_test: %d/%d" %
          (len(RESULTS) - len(failed), len(RESULTS)))
    return not failed


if __name__ == "__main__":
    raise SystemExit(0 if smoke() else 1)
