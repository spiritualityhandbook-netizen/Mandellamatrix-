#!/usr/bin/env python3
"""Load-first closure suite (Tranche 21).

Director HOLD on former-repo PR 577 scope: an AUTHORED fresh instance
(payload != blank constructor payload) could save over loadable
canonical state it never loaded, wiping units/history — the
authored exemption in the PERSIST-01 guard. Keeper
CONFIRM_WITH_NOTES: known limitation pending load-first
migration.

Contract closed here, without breaking authored reset/seed:
  * authored fresh save over loadable canonical state PRESERVES
    every section the saver never authored (authored delta is
    overlaid onto the disk payload at the save boundary);
    unseen units/history survive, authored edits land.
  * true replacement requires explicit intent: save(...,
    reset=True) (also Program.save(reset=True) and
    checkpoint(reset=True)) replaces canonical state whole,
    including an untouched blank reset.
  * untouched fresh save still refuses typed, bytes preserved.
  * a second save from the same (now stamped) instance does not
    drop the preserved state (merged-baseline re-merge).
  * first save for a new owner and repair over unloadable bytes
    stay lawful; loaded instances unchanged.
  * generic list nodes three-way merge (Tranche 31, Rosa/Nora
    HOLD flip on the #577 gate): a fresh saver removing a
    blank-default list item honors the removal without dropping
    unseen disk additions to that list — result is disk items
    minus the blank/baseline items the saver removed, plus
    saver-appended items — on the fresh-overlay, checkpoint,
    and R5 merged-baseline re-save paths alike. Numeric lists
    are positional values (velocities/rng_state/pos), not
    collections: authored numeric value wins whole, unauthored
    keeps disk — multiset union would corrupt their arity.
"""
from __future__ import annotations

import hashlib

from form.open import open_program
from form import persist_rest as pr
from form.persist import _path

RESULTS = []


def rec(name, ok, detail=""):
    print(f"[{'PASS' if ok else 'FAIL'}] {name}"
          + (f" | {detail}" if detail and not ok else ""))
    RESULTS.append((name, bool(ok)))


def _sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def _seed(owner, history=("seed-history",)):
    p = open_program(owner)
    p.place("a", "AlphaIdea", words="one")
    p.history = list(history)
    pr.save(p, reset=True)
    return p


def smoke():
    owner = "T21LoadFirst01"
    _seed(owner)

    # authored fresh instance that never loaded: places a new
    # unit, saves. Unseen unit "a" and history must survive.
    fresh = open_program(owner)
    fresh.place("b", "BetaIdea", words="two")
    try:
        pr.save(fresh)
        q = pr.load(owner, activate=False)
        units = q.cube.session.plane.units
        rec("authored fresh save preserves unseen unit+history",
            "a" in units and "b" in units
            and "seed-history" in list(q.history),
            f"units={sorted(units)} history={list(q.history)}")
    except Exception as e:
        rec("authored fresh save preserves unseen unit+history",
            False, f"{type(e).__name__}: {e}")

    # second save from same instance must not drop preserved state
    try:
        fresh.place("c", "GammaIdea", words="three")
        pr.save(fresh)
        q = pr.load(owner, activate=False)
        units = q.cube.session.plane.units
        rec("re-save after overlay keeps preserved state",
            {"a", "b", "c"} <= set(units)
            and "seed-history" in list(q.history),
            f"units={sorted(units)} history={list(q.history)}")
    except Exception as e:
        rec("re-save after overlay keeps preserved state", False,
            f"{type(e).__name__}: {e}")

    # authored history append on fresh handle: disk history kept,
    # appended entry lands (no wipe).
    _seed(owner)
    fresh = open_program(owner)
    fresh.history = list(fresh.history) + ["authored-note"]
    try:
        pr.save(fresh)
        q = pr.load(owner, activate=False)
        rec("authored history append preserves disk history",
            "seed-history" in list(q.history)
            and "authored-note" in list(q.history),
            f"history={list(q.history)}")
    except Exception as e:
        rec("authored history append preserves disk history", False,
            f"{type(e).__name__}: {e}")

    # explicit reset: authored fresh replaces whole canonical state
    _seed(owner, history=("seed-history", "loaded-edit"))
    fresh = open_program(owner)
    fresh.place("z", "ZetaIdea", words="zed")
    fresh.history = ["reset-history"]
    try:
        pr.save(fresh, reset=True)
        q = pr.load(owner, activate=False)
        units = q.cube.session.plane.units
        rec("explicit reset replaces canonical state whole",
            "z" in units and "a" not in units
            and list(q.history) == ["reset-history"],
            f"units={sorted(units)} history={list(q.history)}")
    except Exception as e:
        rec("explicit reset replaces canonical state whole", False,
            f"{type(e).__name__}: {e}")

    # explicit blank reset via Program.save(reset=True)
    _seed(owner)
    try:
        open_program(owner).save(reset=True)
        q = pr.load(owner, activate=False)
        rec("untouched blank reset lawful only with reset intent",
            "a" not in q.cube.session.plane.units
            and "seed-history" not in list(q.history),
            f"history={list(q.history)}")
    except Exception as e:
        rec("untouched blank reset lawful only with reset intent",
            False, f"{type(e).__name__}: {e}")

    # untouched fresh without reset still refuses, bytes preserved
    _seed(owner)
    before = _sha(_path(owner))
    try:
        pr.save(open_program(owner))
        rec("untouched fresh save still refused", False, "SAVED")
    except pr.ProgramConflictError:
        rec("untouched fresh save still refused",
            _sha(_path(owner)) == before)
    except Exception as e:
        rec("untouched fresh save still refused", False,
            f"{type(e).__name__}: {e}")

    # authored fresh checkpoint: canonical preserved+authored,
    # no blank-ish clobber through the checkpoint door
    _seed(owner)
    fresh = open_program(owner)
    fresh.place("b", "BetaIdea", words="two")
    try:
        pr.checkpoint(fresh)
        q = pr.load(owner, activate=False)
        units = q.cube.session.plane.units
        rec("authored fresh checkpoint preserves unseen state",
            "a" in units and "b" in units
            and "seed-history" in list(q.history),
            f"units={sorted(units)} history={list(q.history)}")
    except Exception as e:
        rec("authored fresh checkpoint preserves unseen state",
            False, f"{type(e).__name__}: {e}")

    # Rosa HOLD probes (former-repo PR 577 gate): trivial authored mutation
    # is not reset intent — tags-only and history-only fresh
    # saves must not wipe unseen units/history.
    for label, mutate in (
            ("tags-only", lambda f: setattr(
                f.main, "tags", {"t": 1.5})),
            ("history-only", lambda f: setattr(
                f, "history", ["only-this"]))):
        _seed(owner)
        fresh = open_program(owner)
        mutate(fresh)
        try:
            pr.save(fresh)
            q = pr.load(owner, activate=False)
            rec(f"trivial {label} authored save preserves unseen",
                "a" in q.cube.session.plane.units
                and "seed-history" in list(q.history),
                f"units={sorted(q.cube.session.plane.units)} "
                f"history={list(q.history)}")
        except Exception as e:
            rec(f"trivial {label} authored save preserves unseen",
                False, f"{type(e).__name__}: {e}")

    # first save new owner + repair over corrupt bytes lawful
    try:
        p = open_program("T21LoadFirstNew")
        p.place("a", "AlphaIdea", words="one")
        pr.save(p)
        rec("first save for new owner lawful",
            "a" in pr.load("T21LoadFirstNew", activate=False)
            .cube.session.plane.units)
    except Exception as e:
        rec("first save for new owner lawful", False,
            f"{type(e).__name__}: {e}")
    _seed(owner)
    with open(_path(owner), "wb") as f:
        f.write(b"{not json")
    try:
        fresh = open_program(owner)
        fresh.place("b", "BetaIdea", words="two")
        pr.save(fresh)
        rec("authored repair over corrupt bytes lawful",
            "b" in pr.load(owner, activate=False)
            .cube.session.plane.units)
    except Exception as e:
        rec("authored repair over corrupt bytes lawful", False,
            f"{type(e).__name__}: {e}")

    # Adopted-node authoring (wo51/52/54 CI): overlay adopts an
    # unseen lattice cell into the disk baseline; the same
    # instance then authors that coordinate. Disk unmoved since
    # the merged write — authored delta lands, no false
    # lost-update conflict at the cell node.
    p = open_program(owner)
    p.place("seed", "SeedIdea", words="seed", x=-1, y=0)
    pr.save(p, reset=True)
    fresh = open_program(owner)
    fresh.place("other", "OtherIdea", words="other", x=5, y=5)
    try:
        pr.save(fresh)
        fresh.place("seed2", "SeedTwo", words="seed two",
                    x=-1, y=0)
        pr.save(fresh)
        q = pr.load(owner, activate=False)
        rec("authoring adopted coordinate re-saves clean",
            "seed2" in q.cube.session.plane.units
            and "other" in q.cube.session.plane.units,
            f"units={sorted(q.cube.session.plane.units)}")
    except Exception as e:
        rec("authoring adopted coordinate re-saves clean",
            False, f"{type(e).__name__}: {e}")

    # Monotonic-ledger merge (p0 P2 / dbel_i CI): fresh authored
    # confirm+outcomes over canonical state with its own
    # outcome/duo sequences. Union must re-stamp saver-only
    # entries above disk stamps, never refuse unloadable.
    from form.mandell.translate import translate
    from form.mandell.semantic_router import route_intent

    def _confirm_outcomes(owner_, label, words):
        p_ = open_program(owner_)
        prop = p_.nursery.add(label, words=words, parents=[])
        ctx = p_.make_review_context(prop.id, "t21")
        r_ = p_.confirm_proposal(prop.id, _producer="t21",
                                 _review_context=ctx)
        assert r_.get("ok"), r_
        for _ in range(3):
            route_intent(p_, translate(
                f"grow using knowledge about {words}"),
                raw_line="x")
        return p_

    try:
        seed = _confirm_outcomes(owner, "ledger_seed",
                                 "ledger seed knowledge")
        pr.save(seed, reset=True)
        fresh = _confirm_outcomes(owner, "ledger_fresh",
                                  "ledger fresh knowledge")
        pr.save(fresh)
        pr.save(fresh)
        q = pr.load(owner, activate=False)
        seqs = [r["outcome_seq"]
                for r in q.outcome_records.values()]
        gens = [e.gen for e in q.duo.ledger]
        rec("merged outcome/duo ledgers loadable, stamps unique",
            len(seqs) == len(set(seqs))
            and q.outcome_seq >= max(seqs)
            and gens == sorted(set(gens)),
            f"seqs={sorted(seqs)} counter={q.outcome_seq} "
            f"gens={gens}")
    except Exception as e:
        rec("merged outcome/duo ledgers loadable, stamps unique",
            False, f"{type(e).__name__}: {e}")

    # Seen-node deletion honored, adopted unseen preserved
    # (repair_r1 dock close): after overlay adoption, removing
    # a unit the saver itself authored lands; the unseen seed
    # unit the saver never held survives the same save.
    _seed(owner)
    fresh = open_program(owner)
    fresh.place("b", "BetaIdea", words="two")
    try:
        pr.save(fresh)
        fresh.cube.session.plane.units.pop("b", None)
        pr.save(fresh)
        q = pr.load(owner, activate=False)
        rec("seen-node deletion honored, unseen preserved",
            "b" not in q.cube.session.plane.units
            and "a" in q.cube.session.plane.units,
            f"units={sorted(q.cube.session.plane.units)}")
    except Exception as e:
        rec("seen-node deletion honored, unseen preserved",
            False, f"{type(e).__name__}: {e}")

    # Unmodified stale saver keeps TD-1-R2 whole-state
    # semantics deterministically (track_d_td1_r2 check 0b):
    # volatile saved/ts re-stamps must not turn an unmodified
    # stale save into a merge that preserves the ephemeral
    # unit another instance added meanwhile.
    _seed(owner)
    try:
        inst_a = pr.load(owner, activate=False)
        inst_b = pr.load(owner, activate=False)
        inst_b._r5_baseline["saved"] = "2000-01-01T00:00:00Z"
        inst_a.place("ephemeral", "Ephemeral", words="gone")
        pr.save(inst_a)
        pr.save(inst_b)
        q = pr.load(owner, activate=False)
        rec("unmodified stale save whole-state, stamp-proof",
            "ephemeral" not in q.cube.session.plane.units
            and "a" in q.cube.session.plane.units,
            f"units={sorted(q.cube.session.plane.units)}")
    except Exception as e:
        rec("unmodified stale save whole-state, stamp-proof",
            False, f"{type(e).__name__}: {e}")

    # ---- Tranche 31: generic list-node overlay three-way.
    # Rosa/Nora HOLD flip: removing one blank-default list item
    # on a fresh (never-loaded) handle must honor the removal
    # without dropping unseen disk additions to that list.
    from form.dell_matrix.internet_gate import DEFAULT_HOSTS

    def _seed_hosts(owner_):
        p_ = open_program(owner_)
        p_.place("a", "AlphaIdea", words="one")
        p_.history = ["seed-history"]
        p_.internet.allowed_hosts = (
            list(DEFAULT_HOSTS) + ["unseen.example.com"])
        pr.save(p_, reset=True)

    # Repro 1: internet.allowed_hosts removal drops unseen host.
    owner_h = "T31ListHosts"
    _seed_hosts(owner_h)
    fresh = open_program(owner_h)
    fresh.internet.allowed_hosts.remove("en.wikipedia.org")
    try:
        pr.save(fresh)
        hosts = pr.load(owner_h, activate=False) \
            .internet.allowed_hosts
        rec("list removal preserves unseen disk addition (hosts)",
            "unseen.example.com" in hosts
            and "en.wikipedia.org" not in hosts
            and len(hosts) == len(DEFAULT_HOSTS),
            f"hosts={hosts}")
    except Exception as e:
        rec("list removal preserves unseen disk addition (hosts)",
            False, f"{type(e).__name__}: {e}")

    # Repro 2: forces.active removal drops unseen force.
    owner_f = "T31ListForces"
    p = open_program(owner_f)
    p.place("a", "AlphaIdea", words="one")
    p.forces.active = ["growth", "water", "breath", "unseenforce"]
    pr.save(p, reset=True)
    fresh = open_program(owner_f)
    fresh.forces.active.remove("breath")
    try:
        pr.save(fresh)
        active = pr.load(owner_f, activate=False).forces.active
        rec("list removal preserves unseen disk addition (forces)",
            active == ["growth", "water", "unseenforce"],
            f"active={active}")
    except Exception as e:
        rec("list removal preserves unseen disk addition (forces)",
            False, f"{type(e).__name__}: {e}")

    # Checkpoint door inherits the overlay: same removal through
    # checkpoint() must preserve the unseen host in canonical.
    _seed_hosts(owner_h)
    fresh = open_program(owner_h)
    fresh.internet.allowed_hosts.remove("en.wikipedia.org")
    try:
        pr.checkpoint(fresh)
        hosts = pr.load(owner_h, activate=False) \
            .internet.allowed_hosts
        rec("checkpoint list removal preserves unseen addition",
            "unseen.example.com" in hosts
            and "en.wikipedia.org" not in hosts,
            f"hosts={hosts}")
    except Exception as e:
        rec("checkpoint list removal preserves unseen addition",
            False, f"{type(e).__name__}: {e}")

    # R5 merged-baseline re-save: overlay adoption first (place a
    # unit; unseen host adopted into the disk baseline), then the
    # same instance removes a default host and re-saves — the
    # adopted unseen host must survive the second save.
    _seed_hosts(owner_h)
    fresh = open_program(owner_h)
    fresh.place("b", "BetaIdea", words="two")
    try:
        pr.save(fresh)
        adopted = pr.load(owner_h, activate=False) \
            .internet.allowed_hosts
        fresh.internet.allowed_hosts.remove("en.wikipedia.org")
        pr.save(fresh)
        hosts = pr.load(owner_h, activate=False) \
            .internet.allowed_hosts
        rec("R5 re-save list removal preserves adopted unseen",
            "unseen.example.com" in adopted
            and "unseen.example.com" in hosts
            and "en.wikipedia.org" not in hosts,
            f"adopted={adopted} hosts={hosts}")
    except Exception as e:
        rec("R5 re-save list removal preserves adopted unseen",
            False, f"{type(e).__name__}: {e}")

    # Append-only sibling: fresh appends a host, removes nothing;
    # unseen disk addition and the append both land.
    _seed_hosts(owner_h)
    fresh = open_program(owner_h)
    fresh.internet.allowed_hosts.append("mine.example.com")
    try:
        pr.save(fresh)
        hosts = pr.load(owner_h, activate=False) \
            .internet.allowed_hosts
        rec("list append-only unions with unseen disk addition",
            "unseen.example.com" in hosts
            and "mine.example.com" in hosts
            and "en.wikipedia.org" in hosts,
            f"hosts={hosts}")
    except Exception as e:
        rec("list append-only unions with unseen disk addition",
            False, f"{type(e).__name__}: {e}")

    # Remove+append sibling: both authored deltas land, unseen
    # disk addition preserved.
    _seed_hosts(owner_h)
    fresh = open_program(owner_h)
    fresh.internet.allowed_hosts.remove("en.wikipedia.org")
    fresh.internet.allowed_hosts.append("mine.example.com")
    try:
        pr.save(fresh)
        hosts = pr.load(owner_h, activate=False) \
            .internet.allowed_hosts
        rec("list remove+append lands both, unseen preserved",
            "unseen.example.com" in hosts
            and "mine.example.com" in hosts
            and "en.wikipedia.org" not in hosts,
            f"hosts={hosts}")
    except Exception as e:
        rec("list remove+append lands both, unseen preserved",
            False, f"{type(e).__name__}: {e}")

    # Duplicate items: disk carries a second copy of a blank item
    # (unseen addition) plus an unseen item; the saver removes
    # its one blank copy. Exactly one copy is removed — the
    # unseen second copy and the unseen item survive.
    p = open_program(owner_f)
    p.place("a", "AlphaIdea", words="one")
    p.forces.active = ["growth", "water", "breath", "breath",
                       "unseenforce"]
    pr.save(p, reset=True)
    fresh = open_program(owner_f)
    fresh.forces.active.remove("breath")
    try:
        pr.save(fresh)
        active = pr.load(owner_f, activate=False).forces.active
        rec("duplicate list item removal removes one copy only",
            active == ["growth", "water", "breath", "unseenforce"],
            f"active={active}")
    except Exception as e:
        rec("duplicate list item removal removes one copy only",
            False, f"{type(e).__name__}: {e}")

    # Nested list in dict: plane.units.welcome.goals is a list
    # inside a unit dict inside the units dict. Disk adds an
    # unseen goal; fresh removes one blank goal.
    owner_n = "T31ListNested"
    p = open_program(owner_n)
    p.place("a", "AlphaIdea", words="one")
    welcome = p.cube.session.plane.units["welcome"]
    blank_goals = list(welcome.goals)
    welcome.goals = blank_goals + ["unseen-goal"]
    pr.save(p, reset=True)
    fresh = open_program(owner_n)
    fresh.cube.session.plane.units["welcome"].goals.remove(
        blank_goals[0])
    try:
        pr.save(fresh)
        goals = pr.load(owner_n, activate=False) \
            .cube.session.plane.units["welcome"].goals
        rec("nested list-in-dict removal preserves unseen item",
            goals == blank_goals[1:] + ["unseen-goal"],
            f"goals={goals}")
    except Exception as e:
        rec("nested list-in-dict removal preserves unseen item",
            False, f"{type(e).__name__}: {e}")

    # Ledger lists unchanged: dropping the blank duo_ledger entry
    # on a fresh handle is still a typed pre-byte refusal (the
    # saver payload itself is unloadable), disk gens intact; the
    # merged-ledger renumber pin above covers renumber behavior.
    _seed(owner)
    before = _sha(_path(owner))
    fresh = open_program(owner)
    fresh.duo.ledger = []
    try:
        pr.save(fresh)
        rec("duo ledger blank-entry removal refused pre-byte",
            False, "SAVED")
    except pr.UnloadableSaveError:
        rec("duo ledger blank-entry removal refused pre-byte",
            _sha(_path(owner)) == before)
    except Exception as e:
        rec("duo ledger blank-entry removal refused pre-byte",
            False, f"{type(e).__name__}: {e}")

    # Numeric lists are positional VALUES (velocity pair,
    # rng_state, avatar/companion pos), not collections: a
    # three-way multiset union corrupts arity (program_strength
    # regress crash: velocities.s1 merged to a 4-list, typed
    # refusal at checkpoint seal). Authored numeric value wins
    # whole; unseen numeric disk value stands when unauthored.
    ov = pr._overlay_authored
    rec("numeric value list blank-missing saver wins whole",
        ov(pr._FRESH_MISSING, [-0.12, -0.31], [0.4, 0.9])
        == [0.4, 0.9])
    rec("numeric value list authored replacement wins whole",
        ov([0, 0], [1.5, -2.5], [3.5, 4.5]) == [3.5, 4.5])
    rec("numeric value list unauthored keeps disk",
        ov([0, 0], [1.5, -2.5], [0, 0]) == [1.5, -2.5])
    owner_v = "T31VelocityValue"
    p = open_program(owner_v)
    p.place("s1", "StrongSeed", words="usable strong", x=0, y=2)
    pr.save(p, reset=True)
    fresh = open_program(owner_v)
    fresh.place("s1", "StrongSeed", words="usable strong", x=0, y=2)
    fresh.enhance.turn_on()
    fresh.grow_ideas(1)
    fresh.spatial.velocities["s1"] = [0.4, 0.9]
    try:
        pr.save(fresh)
        q = pr.load(owner_v, activate=False)
        vel = q.spatial.velocities.get("s1")
        rec("fresh authored save over disk velocity loadable",
            isinstance(vel, (list, tuple)) and len(vel) == 2,
            f"vel={vel}")
    except Exception as e:
        rec("fresh authored save over disk velocity loadable",
            False, f"{type(e).__name__}: {e}")

    # Loaded control: a loaded saver that saw the unseen host
    # removes a default — unseen preserved (the behavior the
    # fresh overlay must match).
    _seed_hosts(owner_h)
    try:
        loaded = pr.load(owner_h, activate=False)
        loaded.internet.allowed_hosts.remove("en.wikipedia.org")
        pr.save(loaded)
        hosts = pr.load(owner_h, activate=False) \
            .internet.allowed_hosts
        rec("loaded list removal preserves seen addition",
            "unseen.example.com" in hosts
            and "en.wikipedia.org" not in hosts,
            f"hosts={hosts}")
    except Exception as e:
        rec("loaded list removal preserves seen addition",
            False, f"{type(e).__name__}: {e}")

    passed = sum(1 for _, ok in RESULTS if ok)
    print(f"{passed}/{len(RESULTS)}")
    return passed == len(RESULTS) and len(RESULTS) > 0


if __name__ == "__main__":
    raise SystemExit(0 if smoke() else 1)
