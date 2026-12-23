"""Psalm sync surface falsification suite (Grand Plan packet).

Pins the host-side wiring of the landed PsalmStanding authority
(enter / observe / resume) into the U5 library facade
(form/dock/library.py), mirroring the U7 door law: host-side only,
read-only, never a guest tool, no new store/authority, confirm
never exposed. Evidence class: INTEGRATION (facade over real
GuestDock/Nursery in isolated tmp state); not REAL_USER_PATH,
not CROSS_PROCESS.
"""
import hashlib
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone

OWNER = "ace"
GUEST = "edda-olawale"


def _tmp():
    return tempfile.mkdtemp(prefix="psalm-sync-")


def _open(**kw):
    from form.dock.library import DellMatrixDock
    return DellMatrixDock.open(OWNER, **kw)


def _execute_facade(state_dir):
    from form.dock.grants import GrantStore
    store = GrantStore(OWNER, state_dir)
    issued = store.issue(
        tools=["execute_chain"], dell_allowlist=[8, 70],
        expires_at=(datetime.now(timezone.utc)
                    + timedelta(days=1)).isoformat(),
        reason="psalm sync execute-tier probe")
    assert issued.get("ok"), issued
    return _open(guest=OWNER, state_dir=state_dir,
                 grant_id=issued["grant_id"])


def _snapshot(root):
    out = {}
    for dirpath, _dirs, files in os.walk(root):
        for name in files:
            path = os.path.join(dirpath, name)
            with open(path, "rb") as fh:
                out[os.path.relpath(path, root)] = \
                    hashlib.sha256(fh.read()).hexdigest()
    return out


def _keys(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield k, v
            yield from _keys(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _keys(v)


def t01_observe_read_tier():
    dock = _open(state_dir=_tmp())
    out = dock.psalm_observe()
    assert out.get("ok") is True, out
    assert out["authority"] == "none_read_only"
    assert out["confirm"] == "never_exposed"
    assert "guest_persons" in out["roster"]
    hcn = out["hcn"]
    assert "heartbeat" in hcn["stood_down"], hcn
    assert "anatomy" in hcn["stood_down"]
    census = hcn["census_read"]
    assert census["state"] == "absent", census
    assert census["band"]["label"] == "UNKNOWN"
    assert census["band"]["ace_confirmed"] is False


def t02_enter_guest_tier_live():
    dock = _open(guest=GUEST, state_dir=_tmp())
    out = dock.psalm_enter()
    assert out.get("ok") is True, out
    assert out["live"] is True
    assert out["presence_evidence"] == "host_session"
    assert out["guest"] == GUEST
    session_id = out["session_id"]
    assert session_id
    assert out["origin"] == f"mcp:{GUEST}:{session_id}"


def t03_enter_read_tier_refuses():
    dock = _open(state_dir=_tmp())
    out = dock.psalm_enter()
    assert out.get("ok") is False, out
    assert out["error"] == "session_absent", out
    assert "live" not in out


def t04_enter_undocked_refuses():
    dock = _open(guest=GUEST, state_dir=_tmp())
    dock.undock()
    out = dock.psalm_enter()
    assert out.get("ok") is False, out
    assert out["error"] == "undocked", out


def t05_resume_from_nursery_evidence():
    state = _tmp()
    guest = _open(guest=GUEST, state_dir=state)
    filed = guest.propose("psalm sync probe", "guest visible",
                          "psalm sync integration")
    assert filed.get("ok") is True, filed
    assert filed["status"] == "pending", filed
    session_id = guest.psalm_enter()["session_id"]
    reader = _open(state_dir=state)
    out = reader.psalm_resume(GUEST, session_id)
    assert out.get("ok") is True, out
    assert out["live"] is False
    assert out["presence_evidence"] == "nursery_origin"
    assert filed["pid"] in out["proposal_pids"]


def t06_resume_unknown_refuses():
    dock = _open(state_dir=_tmp())
    out = dock.psalm_resume("nobody", "0123456789abcdef")
    assert out.get("ok") is False, out
    assert out["error"] == "resume_unknown", out


def t07_resume_subject_mismatch_refuses():
    dock = _open(state_dir=_tmp())
    out = dock.psalm_resume(GUEST, "0123456789abcdef",
                            latitude_subject="someone-else")
    assert out.get("ok") is False, out
    assert out["error"] == "subject_mismatch", out


def t08_latitude_refs_subject_bound():
    from form.dock.psalm_latitude import LatitudeEnvelopeStore
    state = _tmp()
    store = LatitudeEnvelopeStore(OWNER, state)
    exp = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    mine = store.issue(subject=GUEST, verbs=["study"],
                       dell_allowlist=[2], expires_at=exp,
                       reason="psalm sync test", max_acts=3)
    other = store.issue(subject="someone-else", verbs=["study"],
                        dell_allowlist=[2], expires_at=exp,
                        reason="psalm sync test", max_acts=3)
    assert mine.get("ok") and other.get("ok"), (mine, other)
    dock = _open(guest=GUEST, state_dir=state)
    out = dock.psalm_enter(latitude_store=store)
    assert out.get("ok") is True, out
    assert len(out["latitude"]) == 1, out["latitude"]
    assert out["latitude"][0]["subject"] == GUEST
    assert "grant_id" not in str(out)
    assert mine["grant_id"] not in str(out)
    assert other["grant_id"] not in str(out)


def t09_not_a_guest_tool():
    facades = [_open(state_dir=_tmp()),
               _open(guest=GUEST, state_dir=_tmp()),
               _execute_facade(_tmp())]
    for dock in facades:
        # Host-side verb exists on the facade; guest listing must
        # still never carry it (failing-first pin).
        assert callable(getattr(dock, "psalm_observe", None))
        names = [t["name"] for t in dock.tools_list()]
        assert not any("psalm" in n for n in names), names
        out = dock.call_tool("dellmatrix_psalm_observe", {})
        assert out.get("ok") is False, out


def t10_zero_mutation():
    state = _tmp()
    dock = _open(guest=GUEST, state_dir=state)
    filed = dock.propose("psalm sync probe", "guest visible",
                         "psalm sync zero mutation")
    assert filed.get("ok") is True, filed
    before = _snapshot(state)
    entered = dock.psalm_enter()
    assert entered.get("ok") is True, entered
    assert dock.psalm_observe().get("ok") is True
    resumed = dock.psalm_resume(GUEST, entered["session_id"])
    assert resumed.get("ok") is True, resumed
    assert _snapshot(state) == before
    listed = dock.nursery_list()
    assert [p["status"] for p in listed["proposals"]] == ["pending"]


def t11_foreign_nursery_refusal_propagates():
    state = _tmp()
    with open(os.path.join(state, f"nursery_{OWNER}.json"), "w") as fh:
        json.dump({"__owner__": {"owner": "mallory"},
                   "p1": {"id": "p1", "label": "foreign",
                          "status": "pending",
                          "origin": f"mcp:{GUEST}:0123456789abcdef"}},
                  fh)
    dock = _open(state_dir=state)
    for out in (dock.psalm_observe(),
                dock.psalm_resume(GUEST, "0123456789abcdef")):
        assert out.get("ok") is False, out
        assert out["error"] == "owner_collision", out
        assert "roster" not in out, out


def t12_execute_tier_enter_owner_only():
    dock = _execute_facade(_tmp())
    assert dock.scope == "execute"
    out = dock.psalm_enter()
    assert out.get("ok") is True, out
    assert out["guest"] == OWNER
    assert out["live"] is True
    assert out["presence_evidence"] == "host_session"
    for key, value in _keys(out):
        assert key not in ("grant_id", "learn"), (key, out)
        if key == "confirm":
            assert value == "never_exposed", out


def t13_roster_grants_subject_bound_enter_resume():
    # Lane A Hole 1: embedded roster.grants in the guest standing
    # view must be subject-bound like top-level latitude (PSALM-08);
    # another subject's grant_ref must not ride along.
    from form.dock.psalm_latitude import LatitudeEnvelopeStore
    state = _tmp()
    store = LatitudeEnvelopeStore(OWNER, state)
    exp = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    for subj in (GUEST, "someone-else"):
        issued = store.issue(subject=subj, verbs=["study"],
                             dell_allowlist=[2], expires_at=exp,
                             reason="psalm sync test", max_acts=3)
        assert issued.get("ok"), issued
    dock = _open(guest=GUEST, state_dir=state)
    filed = dock.propose("psalm sync probe", "guest visible",
                         "psalm sync roster binding")
    assert filed.get("ok") is True, filed
    entered = dock.psalm_enter(latitude_store=store)
    assert entered.get("ok") is True, entered
    subjects = [g.get("subject")
                for g in entered["roster"]["grants"]]
    assert subjects == [GUEST], subjects
    assert entered["roster"]["counts"]["grants"] == 1, entered["roster"]
    assert "someone-else" not in str(entered["roster"]["grants"])
    resumed = dock.psalm_resume(GUEST, entered["session_id"],
                                latitude_store=store)
    assert resumed.get("ok") is True, resumed
    subjects = [g.get("subject")
                for g in resumed["roster"]["grants"]]
    assert subjects == [GUEST], subjects
    assert resumed["roster"]["counts"]["grants"] == 1, resumed["roster"]


def t14_corrupt_latitude_refusal_propagates_all_verbs():
    # Lane A Hole 2: a corrupt latitude store refuses typed; no
    # verb may dress an empty roster as truth over that refusal
    # (ARGUS-04), and the refusal shape is flat+aliased like the
    # nursery refusal.
    from form.dock.psalm_latitude import LatitudeEnvelopeStore
    state = _tmp()
    store = LatitudeEnvelopeStore(OWNER, state)
    exp = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    issued = store.issue(subject=GUEST, verbs=["study"],
                         dell_allowlist=[2], expires_at=exp,
                         reason="psalm sync test", max_acts=3)
    assert issued.get("ok"), issued
    dock = _open(guest=GUEST, state_dir=state)
    filed = dock.propose("psalm sync probe", "guest visible",
                         "psalm sync corrupt latitude")
    assert filed.get("ok") is True, filed
    session_id = dock.psalm_enter()["session_id"]
    lat_path = os.path.join(state, f"latitude_{OWNER}.json")
    with open(lat_path, "wb") as fh:
        fh.write(b"{corrupt latitude")
    with open(lat_path, "rb") as fh:
        corrupt_bytes = fh.read()
    for out in (dock.psalm_observe(latitude_store=store),
                dock.psalm_enter(latitude_store=store),
                dock.psalm_resume(GUEST, session_id,
                                  latitude_store=store)):
        assert out.get("ok") is False, out
        assert out.get("error") == "state_unreadable", out
        assert out.get("authority") == "none_read_only", out
        assert out.get("confirm") == "never_exposed", out
        assert "roster" not in out, out
        nested = out.get("refusal")
        assert isinstance(nested, dict), out
        assert nested.get("kind") == "state_unreadable", out
    with open(lat_path, "rb") as fh:
        assert fh.read() == corrupt_bytes


def t15_hcn_receipt_not_aliased():
    # Lane A Hole 3: mutating a returned HCN stand-down receipt
    # must not corrupt the module global or later observations.
    from form.dock.psalm_standing import HCN_STANDDOWN
    dock = _open(state_dir=_tmp())
    first = dock.psalm_observe()
    assert first.get("ok") is True, first
    first["hcn"]["stood_down"].append("MUTATED-BY-CALLER")
    first["hcn"]["ledger_spine_callers"].append("MUTATED-BY-CALLER")
    second = _open(state_dir=_tmp()).psalm_observe()
    assert "MUTATED-BY-CALLER" not in second["hcn"]["stood_down"], second
    assert "MUTATED-BY-CALLER" not in \
        second["hcn"]["ledger_spine_callers"], second
    assert "MUTATED-BY-CALLER" not in HCN_STANDDOWN["stood_down"]
    assert "MUTATED-BY-CALLER" not in \
        HCN_STANDDOWN["ledger_spine_callers"]


TESTS = [
    ("observe_read_tier", t01_observe_read_tier),
    ("enter_guest_tier_live", t02_enter_guest_tier_live),
    ("enter_read_tier_refuses", t03_enter_read_tier_refuses),
    ("enter_undocked_refuses", t04_enter_undocked_refuses),
    ("resume_from_nursery_evidence", t05_resume_from_nursery_evidence),
    ("resume_unknown_refuses", t06_resume_unknown_refuses),
    ("resume_subject_mismatch_refuses",
     t07_resume_subject_mismatch_refuses),
    ("latitude_refs_subject_bound", t08_latitude_refs_subject_bound),
    ("not_a_guest_tool", t09_not_a_guest_tool),
    ("zero_mutation", t10_zero_mutation),
    ("foreign_nursery_refusal_propagates",
     t11_foreign_nursery_refusal_propagates),
    ("execute_tier_enter_owner_only", t12_execute_tier_enter_owner_only),
    ("roster_grants_subject_bound_enter_resume",
     t13_roster_grants_subject_bound_enter_resume),
    ("corrupt_latitude_refusal_propagates_all_verbs",
     t14_corrupt_latitude_refusal_propagates_all_verbs),
    ("hcn_receipt_not_aliased", t15_hcn_receipt_not_aliased),
]


def main():
    bad = 0
    for name, fn in TESTS:
        try:
            fn()
        except Exception as exc:
            bad += 1
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
        else:
            print(f"PASS {name}")
    print(f"psalm_sync_surface {len(TESTS) - bad}/{len(TESTS)}")
    return 1 if bad else 0


def smoke():
    return main() == 0


if __name__ == "__main__":
    sys.exit(main())
