#!/usr/bin/env python3
"""R5 tranche A — stale-program-save guard mirrors Nursery.save.

P5 (pair-save timing evidence): two live instances, winner saves,
stale instance's persist_rest.save silently overwrote winner.
Contract: stamped (loaded/saved canonical) instance whose file
changed since stamp refuses typed ProgramConflictError, zero
mutation; normal save/resave/reload-save work; unstamped fresh
instance over corrupt/absent file keeps repair posture.
"""
from __future__ import annotations
import hashlib, json, os, shutil, tempfile, uuid
_TMPDIRS = []
def _tmpfile(name):
    d = tempfile.mkdtemp()
    _TMPDIRS.append(d)
    return os.path.join(d, name)
_RESULTS = []
def check(name, ok, detail=""):
    _RESULTS.append((name, bool(ok)))
    print(f"{'PASS' if ok else 'FAIL'} {name} {detail}".rstrip())

def _smoke_body() -> bool:
    from form import persist_rest
    from form.open import Program
    from form.persist import _path
    owner = f"R5A{uuid.uuid4().hex[:10]}"
    path = _path(owner)
    def digest():
        return hashlib.sha256(open(path, "rb").read()).hexdigest() if os.path.isfile(path) else None
    # fresh unstamped save works (no false positive)
    p0 = Program(owner=owner); p0.avatar.name = "base"
    persist_rest.save(p0); check("fresh_save_works", os.path.isfile(path))
    # P5 replay
    stale = persist_rest.load(owner); winner = persist_rest.load(owner)
    winner.avatar.name = "winner"; persist_rest.save(winner)
    wd = digest(); stale.avatar.name = "stale"
    try:
        persist_rest.save(stale); check("p5_stale_refused", False, "stale save succeeded")
    except Exception as exc:
        check("p5_stale_refused", type(exc).__name__ == "ProgramConflictError", f"got {type(exc).__name__}: {exc}")
    check("p5_zero_mutation", digest() == wd)
    check("winner_state_intact", persist_rest.load(owner).avatar.name == "winner")
    # A-T2/A-T3 resave + reload-save work
    winner.avatar.name = "winner2"; persist_rest.save(winner)
    check("resave_works", persist_rest.load(owner).avatar.name == "winner2")
    again = persist_rest.load(owner); again.avatar.name = "again"; persist_rest.save(again)
    check("reload_save_works", persist_rest.load(owner).avatar.name == "again")
    # A-T4 stamped instance, file corrupted externally -> refuse, bytes untouched
    victim = persist_rest.load(owner)
    with open(path, "wb") as f: f.write(b"{corrupt")
    cd = digest()
    try:
        persist_rest.save(victim); check("corrupt_changed_refused", False, "save succeeded")
    except Exception as exc:
        check("corrupt_changed_refused", type(exc).__name__ == "ProgramConflictError", f"got {type(exc).__name__}")
    check("corrupt_bytes_untouched", digest() == cd)
    # repair posture: unstamped fresh instance may save over corrupt
    repair = Program(owner=owner); repair.avatar.name = "repaired"
    persist_rest.save(repair)
    check("unstamped_repair_works", persist_rest.load(owner).avatar.name == "repaired")
    # stamped instance, file deleted externally -> refuse (no silent recreate over loss)
    gone = persist_rest.load(owner); os.remove(path)
    try:
        persist_rest.save(gone); check("deleted_changed_refused", False, "save succeeded")
    except Exception as exc:
        check("deleted_changed_refused", type(exc).__name__ == "ProgramConflictError", f"got {type(exc).__name__}")
    check("deleted_stays_deleted", not os.path.isfile(path))
    # non-canonical explicit path unaffected
    tmp = _tmpfile("x.json")
    persist_rest.save(gone, tmp); check("noncanonical_unaffected", os.path.isfile(tmp))
    # cross-target stamp poisoning (PR559 pass2): tmp-save stamps
    # instance, then canonical save over pre-existing divergent
    # canonical file must be ordinary write, not merge/refuse
    owner2 = f"R5B{uuid.uuid4().hex[:10]}"; path2 = _path(owner2)
    seed = Program(owner=owner2); seed.avatar.name = "canonical-old"
    persist_rest.save(seed)
    p = Program(owner=owner2); p.avatar.name = "tmp-authored"
    tmp2 = _tmpfile("y.json")
    persist_rest.save(p, tmp2)
    p.avatar.name = "canonical-new"
    try:
        persist_rest.checkpoint(p)
        check("tmp_stamp_no_poison", persist_rest.load(owner2).avatar.name == "canonical-new")
    except Exception as exc:
        check("tmp_stamp_no_poison", False, f"got {type(exc).__name__}: {exc}")
    # snapshot-load stamp poisoning: load from non-canonical file,
    # then canonical save over divergent canonical = ordinary write
    owner3 = f"R5C{uuid.uuid4().hex[:10]}"
    seed3 = Program(owner=owner3); seed3.avatar.name = "canonical-old3"
    persist_rest.save(seed3)
    snap_src = Program(owner=owner3); snap_src.avatar.name = "snapshot"
    tmp3 = _tmpfile("z.json")
    persist_rest.save(snap_src, tmp3)
    try:
        snap = persist_rest.load(owner3, tmp3)
    except TypeError:
        snap = None
    if snap is not None:
        snap.avatar.name = "from-snapshot"
        try:
            persist_rest.save(snap)
            check("snapshot_stamp_no_poison", persist_rest.load(owner3).avatar.name == "from-snapshot")
        except Exception as exc:
            check("snapshot_stamp_no_poison", False, f"got {type(exc).__name__}: {exc}")
    # Director audit 2026-12-20 defect 1: repeated saves after a
    # merged save must not erase the other writer's adopted change
    owner4 = f"R5D{uuid.uuid4().hex[:10]}"
    seed4 = Program(owner=owner4); seed4.avatar.name = "base4"
    persist_rest.save(seed4)
    a4 = persist_rest.load(owner4); b4 = persist_rest.load(owner4)
    b4.avatar.name = "winner4"; persist_rest.save(b4)
    a4.avatar.body.pos = (5, 5); persist_rest.save(a4)
    check("merged_save_adopts_winner", persist_rest.load(owner4).avatar.name == "winner4")
    a4.avatar.body.pos = (6, 6); persist_rest.save(a4)
    check("repeated_save_preserves_winner", persist_rest.load(owner4).avatar.name == "winner4",
          f"got {persist_rest.load(owner4).avatar.name}")
    a4.avatar.body.pos = (7, 7); persist_rest.save(a4)
    check("third_save_preserves_winner", persist_rest.load(owner4).avatar.name == "winner4")
    # Director audit defect 2: conflicting position changes refuse
    owner5 = f"R5E{uuid.uuid4().hex[:10]}"
    seed5 = Program(owner=owner5); persist_rest.save(seed5)
    a5 = persist_rest.load(owner5); b5 = persist_rest.load(owner5)
    b5.avatar.body.pos = (9, 9); persist_rest.save(b5)
    a5.avatar.body.pos = (3, 3)
    try:
        persist_rest.save(a5); check("pos_conflict_refused", False, "save succeeded")
    except Exception as exc:
        check("pos_conflict_refused", type(exc).__name__ == "ProgramConflictError", f"got {type(exc).__name__}")
    check("pos_winner_intact", persist_rest.load(owner5).avatar.body.pos == (9, 9))
    # ARGUS Entry 0012: exporting a separate copy must not destroy
    # the canonical stamp/baseline — next ordinary save still
    # refuses a same-field lost update, winner bytes intact
    owner6 = f"R5F{uuid.uuid4().hex[:10]}"; path6 = _path(owner6)
    seed6 = Program(owner=owner6); seed6.avatar.name = "base6"
    persist_rest.save(seed6)
    stale6 = persist_rest.load(owner6); winner6 = persist_rest.load(owner6)
    winner6.avatar.name = "winner6"; persist_rest.save(winner6)
    wd6 = hashlib.sha256(open(path6, "rb").read()).hexdigest()
    stale6.avatar.name = "stale6"
    tmp6 = _tmpfile("export.json")
    persist_rest.save(stale6, tmp6)
    check("export_copy_written", os.path.isfile(tmp6))
    check("export_canonical_intact",
          hashlib.sha256(open(path6, "rb").read()).hexdigest() == wd6)
    check("export_preserves_canonical_stamp",
          getattr(stale6, "_r5_stamp_target", None) == os.path.abspath(path6),
          f"got {getattr(stale6, '_r5_stamp_target', None)}")
    try:
        persist_rest.save(stale6)
        check("export_then_stale_refused", False, "stale save succeeded")
    except Exception as exc:
        check("export_then_stale_refused",
              type(exc).__name__ == "ProgramConflictError",
              f"got {type(exc).__name__}: {exc}")
    check("export_winner_bytes_intact",
          hashlib.sha256(open(path6, "rb").read()).hexdigest() == wd6)
    # disjoint edit after export still merges/adopts winner
    stale6.avatar.name = "base6"; stale6.avatar.body.pos = (4, 4)
    persist_rest.save(stale6, tmp6)
    persist_rest.save(stale6)
    check("export_then_disjoint_merges",
          persist_rest.load(owner6).avatar.name == "winner6"
          and persist_rest.load(owner6).avatar.body.pos == (4, 4))

    # R5 tranche B: pair manifest/intent + live_pair classification
    try:
        from form import pair_state
    except Exception:
        pair_state = None
    check("bt_module_exists", pair_state is not None)
    if pair_state is not None:
        from form.dell_matrix.nursery import Nursery, owner_nursery_path
        ob = f"R5BT{uuid.uuid4().hex[:10]}"
        pb = Program(owner=ob); pb.avatar.name = "pairbase"
        persist_rest.save(pb)
        nb = Nursery.load(owner_nursery_path(ob), owner=ob); nb.save()
        # B-T2 coherent only with byte evidence (manifest match)
        check("bt2_coherent_with_manifest",
              pair_state.classify_live_pair(ob) == "coherent",
              pair_state.classify_live_pair(ob))
        # B-T1 nursery ahead (propose auto-save, program not saved)
        nb2 = Nursery.load(owner_nursery_path(ob), owner=ob)
        nb2.add("bt proposal", reason="r5b", origin="test")
        check("bt1_hybrid_nursery_ahead",
              pair_state.classify_live_pair(ob) == "hybrid_nursery_ahead",
              pair_state.classify_live_pair(ob))
        loaded_b = persist_rest.load(ob)
        check("bt1_load_names_hybrid",
              getattr(loaded_b, "_live_pair_classification", None)
              == "hybrid_nursery_ahead",
              str(getattr(loaded_b, "_live_pair_classification", None)))
        # classify-only: classification mutates nothing
        h_before = pair_state.live_pair_hashes(ob)
        pair_state.classify_live_pair(ob)
        check("bt4_classify_no_mutation",
              pair_state.live_pair_hashes(ob) == h_before)
        # program save converges manifest -> coherent again
        persist_rest.save(loaded_b)
        check("bt_program_save_coherent",
              pair_state.classify_live_pair(ob) == "coherent",
              pair_state.classify_live_pair(ob))
        # B-T4 intent journal crash stages: intent present, writer
        # file unchanged -> intent_unresolved, never coherent
        pair_state.write_pair_intent(ob, "nursery")
        check("bt4_intent_unresolved_named",
              pair_state.classify_live_pair(ob) == "intent_unresolved",
              pair_state.classify_live_pair(ob))
        pair_state.clear_pair_intent(ob)
        # diverged: both files changed outside manifest
        with open(_path(ob), "ab") as f: f.write(b" ")
        with open(owner_nursery_path(ob), "ab") as f: f.write(b" ")
        check("bt_diverged_named",
              pair_state.classify_live_pair(ob) == "diverged",
              pair_state.classify_live_pair(ob))
        # no manifest -> unsealed_unknown, never coherent (B-T2)
        oc = f"R5BU{uuid.uuid4().hex[:10]}"
        pc = Program(owner=oc); persist_rest.save(pc)
        import glob as _g
        for mf in _g.glob(os.path.join(os.path.dirname(_path(oc)),
                                       f"pair_manifest_*{oc}*")):
            os.remove(mf)
        check("bt2_no_manifest_unknown",
              pair_state.classify_live_pair(oc) == "unsealed_unknown",
              pair_state.classify_live_pair(oc))
        # ARGUS0017: unreadable member is NOT absence. Null manifest
        # digest + directory at nursery path must not read coherent
        # (None == None); unreadable => unsealed_unknown.
        _np = owner_nursery_path(oc)
        if os.path.exists(_np):
            os.remove(_np)
        os.makedirs(_np)
        try:
            with open(pair_state.manifest_path(oc), "w") as _mf:
                json.dump({"owner": oc, "generation": 1,
                           "program_sha256":
                               pair_state.live_pair_hashes(oc)["program"],
                           "nursery_sha256": None}, _mf)
            check("argus0017_unreadable_not_coherent",
                  pair_state.classify_live_pair(oc) == "unsealed_unknown",
                  pair_state.classify_live_pair(oc))
            check("argus0017_unreadable_hash_not_none",
                  pair_state.live_pair_hashes(oc)["nursery"] is not None,
                  str(pair_state.live_pair_hashes(oc)))
        finally:
            os.rmdir(_np)
        # Canonical-target scoping (c9189d3 reds): non-canonical /
        # export / simulate-clone saves write NO pair files and
        # leave canonical pair files bit-identical.
        od = f"R5BS{uuid.uuid4().hex[:10]}"
        pd_ = Program(owner=od); pd_.avatar.name = "scopebase"
        persist_rest.save(pd_)
        nd = Nursery.load(owner_nursery_path(od), owner=od); nd.save()
        persist_rest.save(pd_)
        _mp = pair_state.manifest_path(od)
        _mbytes = open(_mp, "rb").read()
        # export program save: pair files untouched, no intent minted
        _exp = _tmpfile("export.json")
        persist_rest.save(pd_, path=_exp)
        check("bt_scope_export_program_pair_untouched",
              open(_mp, "rb").read() == _mbytes
              and not os.path.exists(pair_state.intent_path(od)))
        # nursery saved to non-canonical path (simulate clone shape:
        # owner retained, path rebound) writes no pair files
        _clone_path = _tmpfile("clone_nursery.json")
        from form.dell_matrix.nursery import _disk_sig
        nc = Nursery.load(owner_nursery_path(od), owner=od)
        nc.path = _clone_path
        nc._seen = _disk_sig(_clone_path)
        nc.save()
        check("bt_scope_clone_nursery_pair_untouched",
              open(_mp, "rb").read() == _mbytes
              and not os.path.exists(pair_state.intent_path(od)))
        # clone of an owner with NO pair files yet must mint none
        of = f"R5BN{uuid.uuid4().hex[:10]}"
        nf = Nursery.load(owner_nursery_path(of), owner=of)
        nf.path = _tmpfile("clone2.json")
        nf._seen = _disk_sig(nf.path)
        nf.save()
        check("bt_scope_clone_mints_no_pair_files",
              not os.path.exists(pair_state.manifest_path(of))
              and not os.path.exists(pair_state.intent_path(of)))
        # cross-owner: other owner's canonical save mints only its
        # own pair files, this owner's stay bit-identical
        oe = f"R5BX{uuid.uuid4().hex[:10]}"
        pe = Program(owner=oe); persist_rest.save(pe)
        check("bt_scope_cross_owner_untouched",
              open(_mp, "rb").read() == _mbytes
              and os.path.exists(pair_state.manifest_path(oe)))
    # ARGUS Entry 0027: JSON type convergence — Python False==0 /
    # True==1 must not let a disk-side type change be silently
    # erased by a disjoint saver edit (lost-update class), nor
    # converge a true-vs-1 same-field change without conflict.
    _c = []
    _m = persist_rest._r5_merge(
        {"x": 0, "y": 0}, {"x": 0, "y": 0},
        {"x": False, "y": 0}, {"x": 0, "y": 1}, "$", _c)
    check("argus0027_disk_bool_adopted",
          _m.get("x") is False and _m.get("y") == 1 and not _c,
          f"merged={_m} conflicts={_c}")
    _c2 = []
    persist_rest._r5_merge(
        {"x": 0}, {"x": 0}, {"x": True}, {"x": 1}, "$", _c2)
    check("argus0027_true_vs_one_conflicts", bool(_c2),
          f"conflicts={_c2}")
    _c3 = []
    _m3 = persist_rest._r5_merge(
        {"x": [0]}, {"x": [0]}, {"x": [False]}, {"x": [0, 2]},
        "$", _c3)
    check("argus0027_list_bool_not_member",
          (bool(_m3.get("x")) and _m3["x"][0] is False) or bool(_c3),
          f"merged={_m3} conflicts={_c3}")
    # real-save row: external disk edit flips an int leaf to
    # false; disjoint saver rename must adopt false, not erase it
    import json as _json
    owner7 = f"R5G{uuid.uuid4().hex[:10]}"; path7 = _path(owner7)
    seed7 = Program(owner=owner7); seed7.avatar.name = "base7"
    persist_rest.save(seed7)
    stale7 = persist_rest.load(owner7)
    _disk7 = _json.loads(open(path7, "rb").read().decode("utf-8"))
    _disk7["resonance"]["pulse_count"] = False
    with open(path7, "w", encoding="utf-8") as _f:
        _json.dump(_disk7, _f)
    stale7.avatar.name = "renamed7"
    persist_rest.save(stale7)
    _after7 = _json.loads(open(path7, "rb").read().decode("utf-8"))
    check("argus0027_real_save_adopts_disk_bool",
          _after7["resonance"]["pulse_count"] is False
          and _after7["avatar"]["name"] == "renamed7",
          f"pulse_count={_after7['resonance']['pulse_count']!r} "
          f"name={_after7['avatar']['name']!r}")
    # T32 sync pins: authorship equality (main volatile-strip)
    # composed with ARGUS0027 type sensitivity, incl. the T31
    # list-overlay multiset classes. Failing-first on pre-sync
    # main: 3/9 probe rows (auth_eq False/0, True/1, int/float
    # conflated; overlay remove-False dropped int 0; overlay
    # append-False beside disk 0-copies never landed).
    check("t32_auth_eq_false_ne_0",
          not persist_rest._auth_eq({"x": False}, {"x": 0}))
    check("t32_auth_eq_true_ne_1",
          not persist_rest._auth_eq({"x": True}, {"x": 1}))
    check("t32_auth_eq_int_ne_float",
          not persist_rest._auth_eq({"x": 1}, {"x": 1.0}))
    check("t32_auth_eq_volatile_ignored",
          persist_rest._auth_eq({"x": 1, "saved": 1, "ts": 2},
                                {"x": 1, "saved": 9, "ts": 8}))
    _ov = persist_rest._overlay_authored(
        [False, "a"], [0, False, "a", "unseen"], ["a"])
    check("t32_overlay_remove_false_keeps_int0",
          len(_ov) == 3 and type(_ov[0]) is int
          and _ov[1:] == ["a", "unseen"], f"out={_ov!r}")
    _ov2 = persist_rest._overlay_authored(
        [0, "a"], [0, 0, "a"], [0, "a", False])
    check("t32_overlay_append_false_beside_0",
          len(_ov2) == 4 and type(_ov2[0]) is int
          and type(_ov2[1]) is int and _ov2[2] == "a"
          and _ov2[3] is False, f"out={_ov2!r}")
    _c4 = []
    _m4 = persist_rest._r5_merge(
        {"x": 0}, {"x": 0}, {"x": False}, {"x": 5}, "$", _c4)
    check("t32_r5_disk_bool_not_overlay_erased",
          bool(_c4) or _m4.get("x") is False,
          f"merged={_m4} conflicts={_c4}")
    return all(v for _, v in _RESULTS)

def smoke() -> bool:
    # ARGUS Entry 0018: every mkdtemp fixture dir is removed,
    # on success and on exception, never left as residue.
    try:
        _smoke_body()
    finally:
        for d in _TMPDIRS:
            shutil.rmtree(d, ignore_errors=True)
    check("temp_dirs_cleaned", all(not os.path.exists(d) for d in _TMPDIRS),
          f"{len(_TMPDIRS)} dirs")
    ok = all(v for _, v in _RESULTS)
    print(f"program_save_guard: {sum(v for _,v in _RESULTS)}/{len(_RESULTS)}")
    return ok

if __name__ == "__main__":
    raise SystemExit(0 if smoke() else 1)
