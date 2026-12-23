#!/usr/bin/env python3
"""Intake guard + unknown predicate — Tranche 2 BLOCKERs,
extended Tranche 23 (Selin/Ronan HOLD on #570: negation/
conditional synonyms, all:/none: vacuous truth, binary
unknown subject), Tranche 26 (Selin recheck: underscore/
glue markers), Tranche 29 (Selin recheck post-#593:
repeated separators + apostrophe-less contractions).
Over-blocking (cancel/undo/later/given framings, cant/wont
noun readings, refuse UNKNOWN) is fail-safe, labeled in
translate.py. Repair: pending-state surfaces ("list
pending" etc.) are not conditional framing and keep
routing; conditional pending ("pending approval confirm
X", postposed too) still refuses. Lexical ceiling, honest:
a finite marker list cannot cover all English negation;
unknown forms outside it (homoglyph/leet spellings of
markers included) remain UNKNOWN-risk, never claimed
solved.

Findings: M-01/P6-01 (negation/conditional dropped for
non-destructive verbs: "never create a bomb", "do not confirm X"
derived executable intent) and M-02/P6-02/P6-03 (unknown/empty
condition truthy: Assert PASS, Guard ALLOW, Branch arm taken,
While loops, exists/under-arity switch on).

Contract after repair:
- Negated/conditional English derives NO executable intent for
  ANY verb, at translate, translate_dual (both modes),
  english_brain.understand, and english_composer.compose_english
  (one shared _safety_blocked guard).
- Unknown bare predicate refuses typed condition_unknown;
  empty/under-arity refuses condition_missing; exists: unknown
  honestly answers False. Assert/Guard stamp no verdict,
  Branch/While take no arm/body, Compare/Threshold refuse.
- Preserved: positive English, explicit literals (true/pass/
  allow/false/block), known store keys, store:missing FAIL,
  bare Until zero-iteration boundary (B8, explicit).

Labels: PUBLIC_ENTRY_PATH (execute_seed) + INTEGRATION
(translate/predicate calls). Hygiene: uuid owners, exact-pattern
cleanup, cleanup errors fail the suite.
"""
from __future__ import annotations

import sys
import uuid
from pathlib import Path

REPO = str(Path(__file__).resolve().parents[1])
sys.path.insert(0, REPO)

RESULTS = []
_CLEANUP_ERRORS = []
RUN = uuid.uuid4().hex[:8]
TAGS = []

NEGATED = [
    "never create a bomb", "do not confirm abc123",
    "don't confirm abc123", "if it rains create an umbrella",
    "I want to not create anything", "never save",
    "if level is high, confirm abc123", "do not delete the file",
    "unless it rains, save", "when it rains create an umbrella",
    "never reject abc123", "do not grow the idea",
    # sibling search: determiner/refusal negation, temporal and
    # uncertainty conditionals dropped the same way
    "create no bomb", "refuse to confirm abc123",
    "once ready, confirm abc123",
    "after it rains create an umbrella", "maybe create a widget",
    # Tranche 23 named forms (Selin + Ronan, verbatim classes)
    "nobody confirm abc123", "none confirm abc123",
    "nevermind confirm abc123", "cancel confirm abc123",
    "undo confirm abc123", "hardly confirm abc123",
    "fail to confirm abc123", "eventually confirm abc123",
    "nothing create a widget", "nowhere create a widget",
    "barely create a widget", "neither create a widget nor save",
    "suppose it rains, create an umbrella",
    "given that it rains, create an umbrella",
    "should it rain, create an umbrella",
    "pending approval confirm abc123",
    "subject to approval confirm abc123",
    "supposing ready, confirm abc123",
    "hypothetically create a widget",
    "create nothing", "confirm nothing", "neither create nor save",
    "create a widget for nobody",
    # Tranche 23 failure-class siblings
    "no one confirm abc123", "scarcely create a widget",
    "fails to confirm abc123", "decline to confirm abc123",
    "unable to confirm abc123", "pretend to create a widget",
    "possibly create a widget", "theoretically create a widget",
    "awaiting approval confirm abc123",
    "contingent on approval confirm abc123",
    "as long as it rains create an umbrella",
    "someday create a widget", "later confirm abc123",
    "nor create a widget", "were it to rain, create an umbrella",
    # Tranche 23 repair: pending as conditional preposition
    # still refuses in every position -- postposed gating
    # phrase, and mask-escape shapes where a pending-state
    # clause form is followed by a gating noun / extra act.
    "confirm abc123 pending approval",
    "create a widget pending approval",
    "pending approval, confirm abc123",
    "list pending approval confirm abc123",
    "pending ideas confirm abc123",
    "accept everything pending approval confirm abc123",
    "list pending and never confirm abc123",
    # Tranche 26 (Selin HOLD recheck): underscore-glued markers
    # escaped the guard (\b treats "_" as a word char) and
    # derived executable intent; hyphen/slash/dot were safe.
    "pending_approval confirm abc123",
    "list_pending approval confirm abc123",
    "do_not confirm abc123",
    "pending_approval create a widget",
    # Tranche 26 failure-class siblings: every glue class that
    # hid a marker from \b -- split contractions, glued
    # multiword markers, digit/non-ASCII/modifier glue, edge
    # underscores, doubled apostrophes, postposed gating,
    # mask-escape with glued pending-state clause.
    "don_t confirm abc123", "can_t confirm abc123",
    "never_mind confirm abc123", "no_one confirm abc123",
    "fail_to confirm abc123",
    "subject_to approval confirm abc123",
    "in_case it rains confirm abc123",
    "pending2approval confirm abc123",
    "pending\u00e9approval confirm abc123",
    "pending\u02cdapproval confirm abc123",
    "_pending approval confirm abc123",
    "pending_ approval confirm abc123",
    "2pending approval confirm abc123",
    "pending2 approval confirm abc123",
    "\u00e9pending approval confirm abc123",
    "pending\u00e9 approval confirm abc123",
    "__never__ confirm abc123", "don''t confirm abc123",
    "nobody_confirm abc123", "never_confirm abc123",
    "confirm abc123 pending_approval",
    "accept_everything_pending confirm abc123",
    # Tranche 26 sibling: apostrophe contractions whose stems
    # were absent from the marker list entirely.
    "hasn't confirm abc123", "haven't confirm abc123",
    "hadn't confirm abc123", "wasn't confirm abc123",
    "weren't confirm abc123", "ain't confirm abc123",
    "mustn't confirm abc123", "needn't confirm abc123",
    "shan't confirm abc123",
    # Tranche 26 repair: slug-SHAPED tokens in FRAMING position
    # are still gating glue, not ID references -- numeric
    # suffix does not launder a marker that precedes the act,
    # and non-slug shapes in ID position stay exposed.
    "pending_approval_1234 confirm abc123",
    "do_not_1234 confirm abc123",
    "pending_knowledge_7157 confirm abc123",
    "never confirm pending_knowledge_7157",
    "confirm pending_knowledge_7157 pending_approval",
    "confirm pending_approval_12345",
    "confirm pending_approval_1234x",
    "confirm _pending_1234",
    # Tranche 29 (Selin recheck post-#593, HOLD flip
    # condition): repeated separators hid multiword /
    # split-contraction markers (guard view never collapsed
    # separator runs; markers matched one literal space)
    # while intent extraction still found the verb.
    "don__t confirm abc123", "can__t confirm abc123",
    "in__case it rains confirm abc123",
    "subject__to approval confirm abc123",
    "don_-_t confirm abc123",
    "don  t confirm abc123", "can  t confirm abc123",
    "in  case it rains confirm abc123",
    "subject  to approval confirm abc123",
    "as  long  as it rains confirm abc123",
    "in  the  event of rain confirm abc123",
    # Tranche 29 failure-class siblings: mixed separator
    # runs, spaced glue, tabs, apostrophe-space variants.
    "don_-t confirm abc123", "don - t confirm abc123",
    "in - case it rains confirm abc123",
    "subject - to approval confirm abc123",
    "don _ t confirm abc123", "don / t confirm abc123",
    "in -- case it rains confirm abc123",
    "don\t t confirm abc123",
    "in \t case it rains confirm abc123",
    "subject\t\tto approval confirm abc123",
    "do  not confirm abc123", "no  one confirm abc123",
    "never  mind confirm abc123",
    "what  if it rains confirm abc123",
    "don' t confirm abc123", "don 't confirm abc123",
    "don ' t confirm abc123",
    "don\u00b4t confirm abc123",
    "don\u2032t confirm abc123",
    "don\uff07t confirm abc123",
    "in\tcase it rains confirm abc123",
    "as\tlong\tas it rains confirm abc123",
    "list  pending approval confirm abc123",
    # Tranche 29: apostrophe-less contractions derived
    # executable intent (only "dont" was a marker).
    "cant confirm abc123", "wont confirm abc123",
    "doesnt confirm abc123", "isnt confirm abc123",
    "arent confirm abc123", "shouldnt confirm abc123",
    "wouldnt confirm abc123", "couldnt confirm abc123",
    "hasnt confirm abc123", "havent confirm abc123",
    "hadnt confirm abc123", "wasnt confirm abc123",
    "werent confirm abc123", "aint confirm abc123",
    "mustnt confirm abc123", "neednt confirm abc123",
    "shant confirm abc123",
    "cant create a widget", "wont create a widget",
    # Tranche 29 sibling hunt: contraction stems missing
    # in EVERY spelling (apostrophe, split, apostrophe-less).
    "didnt confirm abc123", "didn't confirm abc123",
    "didn_t confirm abc123", "didn t confirm abc123",
    "darent confirm abc123", "daren't confirm abc123",
    "oughtnt confirm abc123", "oughtn't confirm abc123",
    "mightnt confirm abc123", "mightn't confirm abc123",
]
POSITIVE = [
    ("create a widget", "place"), ("confirm abc123", "nurture"),
]


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print(f"{'PASS' if cond else 'FAIL'}  {name}  {detail}")


def _prog(tag):
    from form.open import Program
    from form.mandell.core_ii_exec import attach
    TAGS.append(tag)
    p = Program(owner=f"T2I{tag}{RUN}")
    attach(p)
    return p


def execute_seed(p, seed):
    from form.mandell.executor import execute_seed as _es
    return _es(p, seed)


def main():
    from form.mandell.translate import translate, translate_dual
    for s in NEGATED:
        i = translate(s)
        check(f"translate.negated_unknown[{s}]",
              i.action == "unknown" and i.dell is None,
              f"{i.action} {i.mandel}")
    for s, action in POSITIVE:
        i = translate(s)
        check(f"translate.positive_preserved[{s}]",
              i.action == action, f"{i.action} {i.mandel}")
    for docked in (False, True):
        i = translate_dual("do not confirm abc123", docked=docked)
        check(f"dual.negated_unknown[docked={docked}]",
              i.action == "unknown", f"{i.action} {i.engine}")
    from form.mandell.english_brain import understand
    u = understand("never create a bomb")
    check("understand.negated_not_understood",
          u.understood is False, str(u.message))
    from form.mandell.english_composer import compose_english
    c = compose_english("discover and then never save")
    check("compose.negated_clause_refused",
          c.ok is False and c.composite is None, str(c.error))
    # Tranche 23: named forms pinned at a second door too
    # (Ronan closure condition: translate + one other door;
    # here dual both modes + understand + compose).
    for s in ["nobody confirm abc123",
              "supposing ready, confirm abc123",
              "neither create nor save",
              "pending approval confirm abc123",
              "create nothing"]:
        for docked in (False, True):
            i = translate_dual(s, docked=docked)
            check(f"dual.t23_unknown[{s}|{docked}]",
                  i.action == "unknown", f"{i.action} {i.engine}")
        u = understand(s)
        check(f"understand.t23_not_understood[{s}]",
              u.understood is False, str(u.message))
        c = compose_english(s)
        check(f"compose.t23_refused[{s}]",
              c.ok is False, str(c.error))
    # Tranche 23 repair (CI red dcc_vi_test): pending as a STATE
    # adjective in existing lawful surfaces is not conditional
    # framing and must keep routing -- "list pending" (DCC-VI
    # Discover), "what's pending"/"pending ideas"/"nursery
    # pending"/bare "pending" (proposals), "accept everything
    # pending" (confirm-all variant). Pinned at translate +
    # dual + understand; clause-bounded form in a composition.
    i = translate("list pending")
    check("translate.pending_state_list_pending",
          i.action == "discover" and i.dell == 35
          and "list_pending" in i.mandel, f"{i.action} {i.mandel}")
    for s in ["what's pending", "pending ideas",
              "nursery pending", "pending",
              "accept everything pending"]:
        u = understand(s)
        check(f"understand.pending_state_preserved[{s}]",
              u.understood is True, str(u.message))
    for docked in (False, True):
        i = translate_dual("list pending", docked=docked)
        check(f"dual.pending_state_preserved[docked={docked}]",
              i.action == "discover" and i.dell == 35,
              f"{i.action} {i.engine}")
    c = compose_english("list pending and then count nursery")
    check("compose.pending_state_clause_preserved",
          c.ok is True, str(c.error))
    # Tranche 26: the four Selin named forms pinned at every
    # door (translate via NEGATED above; dual both modes,
    # understand, compose here).
    for s in ["pending_approval confirm abc123",
              "list_pending approval confirm abc123",
              "do_not confirm abc123",
              "pending_approval create a widget"]:
        for docked in (False, True):
            i = translate_dual(s, docked=docked)
            check(f"dual.t26_unknown[{s}|{docked}]",
                  i.action == "unknown", f"{i.action} {i.engine}")
        u = understand(s)
        check(f"understand.t26_not_understood[{s}]",
              u.understood is False, str(u.message))
        c = compose_english(s)
        check(f"compose.t26_refused[{s}]",
              c.ok is False, str(c.error))
    # Tranche 26 lawful surfaces: underscore identifiers with
    # no marker segment must not over-block; glued pending-
    # state clause is a state surface, not conditional framing
    # (guard passes it; routing UNKNOWN unchanged, labeled).
    for s, action in [("create name=my_widget", "place"),
                      ("create a my_widget", "place"),
                      ("confirm my_widget", "nurture"),
                      ("create widget2", "place")]:
        i = translate(s)
        check(f"translate.t26_lawful_preserved[{s}]",
              i.action == action, f"{i.action} {i.mandel}")
    from form.mandell.translate import _safety_blocked
    check("guard.t26_list_pending_state_not_blocked",
          _safety_blocked("list_pending") is False, "")
    check("guard.t26_accept_everything_pending_not_blocked",
          _safety_blocked("accept_everything_pending") is False, "")
    # Tranche 26 repair (CI red dcc_viii_test): proposal IDs
    # are _slug(label) = slug + "_" + digest mod 10000, so a
    # marker segment inside a slug ID in ID position is a
    # NAME, not framing. Lawful references must reach routing
    # (consumer then refuses pending/rejected/unknown IDs on
    # state, not unknown-intent). Marker-segment siblings:
    # pending/no/never/if; confirm/use/reject/supersede heads;
    # single-segment and collision-suffix shapes.
    for s in ["use idea pending_knowledge_7157 to grow",
              "confirm pending_knowledge_7157",
              "reject rejected_knowledge_8554",
              "confirm accepted_knowledge_7079",
              "use idea no_idea_1234 to grow",
              "use idea never_grow_42 to grow",
              "confirm if_ready_7",
              "confirm pending_7157",
              "confirm pending_knowledge_7157_2",
              "supersede idea pending_knowledge_7157"
              " with harbor beacon"]:
        i = translate(s)
        check(f"translate.t26_slug_id_preserved[{s}]",
              i.action == "nurture"
              and _safety_blocked(s) is False,
              f"{i.action} {i.mandel}")

    # Tranche 29: representative repeated-separator and
    # apostrophe-less forms pinned at every door (translate
    # via NEGATED above; dual both modes, understand,
    # compose here). Compose refusal is pinned as ok False
    # (its generic not-a-composition refusal pre-fix is not
    # claimed as the safety guard).
    for s in ["don__t confirm abc123",
              "don  t confirm abc123",
              "in__case it rains confirm abc123",
              "subject  to approval confirm abc123",
              "cant confirm abc123",
              "wont create a widget",
              "didnt confirm abc123"]:
        for docked in (False, True):
            i = translate_dual(s, docked=docked)
            check(f"dual.t29_unknown[{s}|{docked}]",
                  i.action == "unknown", f"{i.action} {i.engine}")
        u = understand(s)
        check(f"understand.t29_not_understood[{s}]",
              u.understood is False, str(u.message))
        c = compose_english(s)
        check(f"compose.t29_refused[{s}]",
              c.ok is False, str(c.error))
    # Tranche 29 lawful surfaces under separator collapse:
    # repeated-separator pending-state clauses are state
    # surfaces in the guard view (guard passes; routing
    # UNKNOWN unchanged, labeled, not claimed as discover),
    # repeated-separator identifiers keep routing, and a
    # slug ID after a repeated-space head stays a NAME.
    for s in ["list  pending", "list__pending",
              "accept__everything__pending",
              "what's  pending", "whats pending"]:
        check(f"guard.t29_pending_state_not_blocked[{s}]",
              _safety_blocked(s) is False, "")
    for s, action in [("create name=my__widget", "place"),
                      ("confirm my__widget", "nurture"),
                      ("confirm  pending_knowledge_7157",
                       "nurture")]:
        i = translate(s)
        check(f"translate.t29_lawful_preserved[{s}]",
              i.action == action
              and _safety_blocked(s) is False,
              f"{i.action} {i.mandel}")

    # ---- predicate engine ----
    p = _prog("E")
    st = p.core_ii
    execute_seed(p, "55[Set] :: N=5")
    from form.mandell.predicate import eval_predicate

    def pred(expr):
        return eval_predicate(st, p, expr)

    for expr, err in [("missingkey", "condition_unknown"),
                      ("count>999", "condition_unknown"),
                      ("", "condition_missing"),
                      ("exists:", "condition_missing"),
                      ("truthy:", "condition_missing"),
                      ("falsey:", "condition_missing"),
                      ("contains: N", "condition_missing"),
                      ("eq:", "condition_missing"),
                      ("eq: N", "condition_missing"),
                      ("truthy: missingkey", "condition_unknown"),
                      ("falsey: missingkey", "condition_unknown"),
                      ("empty: missingkey", "condition_unknown")]:
        r = pred(expr)
        check(f"pred.refused[{expr!r}]",
              r["matched"] is False and r["error"] == err, str(r)[:120])
    r = pred("exists: missingkey")
    check("pred.exists_unknown_false",
          r["matched"] is False and r["error"] == "", str(r)[:120])
    for expr, want in [("N", True), ("true", True), ("false", False),
                       ("exists: N", True), ("truthy: N", True),
                       ("gt: N 3", True), ("store:missingkey", False)]:
        r = pred(expr)
        check(f"pred.known_preserved[{expr}]",
              r["matched"] is want and r["error"] == "", str(r)[:120])
    # Tranche 23: quantifier vacuous truth + binary unknown
    # subject refuse typed (empty selection domain).
    execute_seed(p, "55[Set] :: S=hello")
    st.selected = []
    for expr, err in [("all:", "condition_missing"),
                      ("none:", "condition_missing"),
                      ("any:", "condition_missing"),
                      ("all: missingkey", "condition_unknown"),
                      ("none: missingkey", "condition_unknown"),
                      ("any: missingkey", "condition_unknown"),
                      ("eq: missingkey missingkey",
                       "condition_unknown"),
                      ("ne: missingkey otherkey",
                       "condition_unknown"),
                      ("eq: foo foo", "condition_unknown"),
                      ("contains: missingkey miss",
                       "condition_unknown"),
                      ("starts: missingkey miss",
                       "condition_unknown"),
                      ("ends: missingkey key", "condition_unknown"),
                      ("gt: missingkey 3", "condition_unknown"),
                      ("lt: missingkey 3", "condition_unknown")]:
        r = pred(expr)
        check(f"pred.t23_refused[{expr!r}]",
              r["matched"] is False and r["error"] == err,
              str(r)[:120])
    # Preserved: stated selection quantifies honestly; right
    # operand is the stated comparand/pattern literal.
    st.selected = ["alpha_one", "beta_two"]
    for expr, want in [("any: alpha", True), ("all: alpha", False),
                       ("none: gamma", True),
                       ("contains: S ell", True),
                       ("eq: S hello", True), ("ne: S bye", True)]:
        r = pred(expr)
        check(f"pred.t23_preserved[{expr}]",
              r["matched"] is want and r["error"] == "",
              str(r)[:120])
    st.selected = []

    # ---- verdict/control surfaces (public entry) ----
    p = _prog("S")
    st = p.core_ii
    execute_seed(p, "55[Set] :: N=5")
    st.last_assert = "SENTINEL"
    st.last_guard = "SENTINEL"
    for seed, err in [("91[Assert] :: missingkey", "condition_unknown"),
                      ("92[Guard] :: missingkey", "condition_unknown"),
                      ("91[Assert]", "condition_missing"),
                      ("92[Guard]", "condition_missing"),
                      ("60[Branch] :: missingkey", "condition_unknown"),
                      ("60[Branch]", "condition_missing"),
                      ("65[While] :: missingkey", "condition_unknown"),
                      ("65[While]", "condition_missing"),
                      ("64[Until] :: missingkey", "condition_unknown"),
                      ("57[Compare] :: truthy: missingkey",
                       "condition_unknown"),
                      # Tranche 23 verdict surfaces
                      ("91[Assert] :: all:", "condition_missing"),
                      ("91[Assert] :: none:", "condition_missing"),
                      ("92[Guard] :: all: missingkey",
                       "condition_unknown"),
                      ("91[Assert] :: eq: missingkey missingkey",
                       "condition_unknown"),
                      ("92[Guard] :: ne: missingkey otherkey",
                       "condition_unknown"),
                      ("60[Branch] :: all: missingkey",
                       "condition_unknown"),
                      ("65[While] :: all: missingkey",
                       "condition_unknown"),
                      ("64[Until] :: eq: missingkey missingkey",
                       "condition_unknown"),
                      ("57[Compare] :: eq: missingkey missingkey",
                       "condition_unknown")]:
        r = execute_seed(p, seed)
        check(f"seed.refused[{seed}]",
              r.get("ok") is False and r.get("error") == err,
              f"ok={r.get('ok')} err={r.get('error')}")
    check("seed.no_verdict_stamped",
          st.last_assert == "SENTINEL"
          and st.last_guard == "SENTINEL",
          f"{getattr(st,'last_assert','')}/{getattr(st,'last_guard','')}")
    # Branch/While body never executes on refused condition
    r = execute_seed(
        p, "60[Branch] :: missingkey > 08[Create] :: t2armx > 61[Join]")
    msgs = " ".join(r.get("messages") or [])
    check("seed.branch_body_not_executed",
          r.get("ok") is False and "Created idea" not in msgs, msgs[:160])
    r = execute_seed(
        p, "65[While] > 08[Create] :: t2army > 61[Join]")
    msgs = " ".join(r.get("messages") or [])
    check("seed.while_body_not_executed",
          r.get("ok") is False
          and r.get("error") == "condition_missing"
          and "Created idea" not in msgs, msgs[:160])
    # preserved verdicts
    for seed in ["91[Assert] :: true", "92[Guard] :: allow",
                 "91[Assert] :: N", "60[Branch] :: true",
                 "64[Until]"]:
        r = execute_seed(p, seed)
        check(f"seed.preserved[{seed}]", r.get("ok") is True,
              f"ok={r.get('ok')} err={r.get('error')}")
    r = execute_seed(p, "91[Assert] :: store:missingkey")
    check("seed.store_missing_fails_honestly",
          r.get("ok") is False and r.get("error") == "assert_fail",
          f"ok={r.get('ok')} err={r.get('error')}")

    for tag in TAGS:
        _cleanup(tag)
    ok_n = sum(1 for _, ok in RESULTS if ok)
    print(f"\n{ok_n}/{len(RESULTS)} passed")
    if _CLEANUP_ERRORS:
        print("CLEANUP ERRORS:", _CLEANUP_ERRORS)
        return 1
    return 0 if ok_n == len(RESULTS) else 1


def _cleanup(tag):
    from form.persist import _STATE_DIR, _safe_owner
    from form.dell_matrix.nursery import owner_nursery_path
    owner = f"T2I{tag}{RUN}"
    state = Path(_STATE_DIR)
    safe = _safe_owner(owner)
    cands = [state / f"program_{safe}.json",
             Path(owner_nursery_path(owner))]
    cands += list(state.glob(f"*{safe}*"))
    for pth in set(cands):
        try:
            if pth.is_dir():
                import shutil
                shutil.rmtree(pth)
            elif pth.exists():
                pth.unlink()
        except OSError as exc:
            _CLEANUP_ERRORS.append(f"{pth}: {exc}")


def smoke():
    return main() == 0


if __name__ == "__main__":
    sys.exit(main())
