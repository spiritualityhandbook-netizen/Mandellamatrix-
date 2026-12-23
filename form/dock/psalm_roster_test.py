"""Psalm P1 roster falsification suite."""
import copy, sys
from form.dell_matrix import dock_session
from form.dock.psalm_roster import psalm_roster

def main():
    checks = []
    def ck(name, cond): checks.append((name, bool(cond)))
    live = dock_session.new_record("ace", "groq-guest", "groq", "m1",
                                   "propose", "snap")
    dock_session.append_proposal(live, {"pid": "p1"})
    hist = dock_session.new_record("ace", "old-guest", "x", "m2",
                                   "propose", "snap")
    dock_session.close_record(hist)
    foreign = dock_session.new_record("mallory", "evil", "x", "m",
                                      "propose", "s")
    sessions = {r["session_id"]: r for r in (live, hist, foreign)}
    sessions["bad"] = {"nope": 1}
    before = copy.deepcopy(sessions)
    r = psalm_roster("ace", sessions,
                     {"ok": True, "grants": [{"grant_ref": "g1",
                      "subject": "ace", "scope": {"tools": []}}]})
    ck("live_one", r["counts"]["live"] == 1 and
       r["live"][0]["subject"] == "groq-guest")
    ck("history_one", r["counts"]["history"] == 1)
    ck("foreign_counted_not_shown", r["counts"]["foreign_owner"] == 1
       and all(x["subject"] != "evil" for x in r["live"]+r["history"]))
    ck("malformed_counted", r["counts"]["malformed"] == 1)
    ck("pids_shown", r["live"][0]["proposal_pids"] == ["p1"])
    ck("no_mutation", sessions == before)
    ck("no_authority", r["authority"] == "none_read_only"
       and r["confirm"] == "never_exposed")
    ck("grants_refs_only", r["counts"]["grants"] == 1
       and "grant_id" not in str(r["grants"]))
    ck("empty_ok", psalm_roster("ace", None)["counts"]["live"] == 0)
    sec = {"sessions": [live], "history": [hist]}
    ck("section_shape", psalm_roster("ace", sec)["counts"]["live"] == 1
       and psalm_roster("ace", sec)["counts"]["history"] == 1)
    # --- Tranche 11: guest visibility + grant projection + standing ---
    props = [
        {"id": "p9", "status": "pending",
         "origin": "mcp:edda-olawale:0960743f9dac46b3"},
        {"id": "p10", "status": "confirmed",
         "origin": "mcp:edda-olawale:0960743f9dac46b3"},
        {"id": "p11", "status": "pending", "origin": "growth:token"},
        {"id": "p12", "status": "pending", "origin": "mcp:bad origin:x"},
    ]
    r2 = psalm_roster("ace", None, proposals=props)
    gp = r2.get("guest_persons", [])
    ck("guest_person_visible", len(gp) == 1
       and gp[0]["guest"] == "edda-olawale"
       and gp[0]["sessions"][0]["session_id"] == "0960743f9dac46b3"
       and gp[0]["sessions"][0]["proposal_pids"] == ["p9", "p10"])
    ck("guest_presence_not_live_claim", gp and gp[0]["live"] is False
       and gp[0]["presence_evidence"] == "nursery_origin")
    ck("guest_counts", r2["counts"].get("guest_persons") == 1
       and r2["counts"].get("guest_sessions") == 1)
    raw = {"ok": True, "grants": [
        {"grant_id": "grt_RAWSECRET", "issued_by": "mallory",
         "owner": "mallory", "subject": "evil", "scope": {}},
        {"grant_id": "grt_OWNSECRET", "issued_by": "ace",
         "subject": "edda-olawale", "scope": {"verbs": ["study"]},
         "evil_extra": "leak"}]}
    r3 = psalm_roster("ace", None, raw)
    ck("grant_projection_filtered", r3["counts"]["grants"] == 1
       and "RAWSECRET" not in str(r3) and "OWNSECRET" not in str(r3)
       and "leak" not in str(r3)
       and r3["grants"][0]["subject"] == "edda-olawale")
    try:
        from form.dock.psalm_standing import PsalmStanding
        import tempfile, os
        from datetime import datetime, timedelta, timezone
        from form.dock.psalm_latitude import LatitudeEnvelopeStore
        td = tempfile.mkdtemp(prefix="t11-")
        store = LatitudeEnvelopeStore("ace", td)
        exp = (datetime.now(timezone.utc)
               + timedelta(days=1)).isoformat()
        issued = store.issue(subject="edda-olawale", verbs=["study"],
                             dell_allowlist=[2], expires_at=exp,
                             reason="t11 test", max_acts=3)
        ck("latitude_issued_for_standing", issued.get("ok") is True)
        class FakeDock:
            owner = "ace"; guest = "edda-olawale"
            session_id = "0960743f9dac46b3"; docked = True
            origin = "mcp:edda-olawale:0960743f9dac46b3"
        st = PsalmStanding("ace", proposals=props,
                           latitude_store=store)
        entered = st.enter(FakeDock())
        ck("enter_visible", entered.get("ok") is True
           and entered["guest"] == "edda-olawale"
           and entered["live"] is True
           and entered["roster"]["counts"]["guest_persons"] == 1
           and entered["authority"] == "none_read_only"
           and entered["confirm"] == "never_exposed")
        ck("enter_envelope_refs_only",
           len(entered.get("latitude", [])) == 1
           and "grant_id" not in str(entered["latitude"]))
        class Undocked(FakeDock): docked = False
        ck("enter_undocked_refused",
           st.enter(Undocked()).get("ok") is False)
        class Foreign(FakeDock): owner = "mallory"
        ck("enter_foreign_refused",
           st.enter(Foreign()).get("ok") is False)
        obs = st.observe()
        ck("observe_hcn_standdown_named",
           obs.get("ok") is True
           and "heartbeat" in str(obs.get("hcn", {}))
           and obs["hcn"].get("ledger_spine") == "wired")
        res = st.resume("edda-olawale", "0960743f9dac46b3")
        ck("resume_honest_not_live", res.get("ok") is True
           and res["live"] is False
           and res["presence_evidence"] == "nursery_origin"
           and len(res.get("latitude", [])) == 1)
        ck("resume_unknown_refused",
           st.resume("nobody", "nope").get("ok") is False)
        ck("resume_subject_mismatch_refused",
           st.resume("edda-olawale", "0960743f9dac46b3",
                     latitude_subject="someone-else").get("ok") is False)
        # Real GuestDock integration (isolated state): docked guest
        # person becomes roster-visible; census wired in observe.
        from form.dock.session import GuestDock
        gd_dir = tempfile.mkdtemp(prefix="t11-guest-")
        dock = GuestDock("ace", "edda-olawale", state_dir=gd_dir)
        filed = dock.propose("t11 standing probe", "guest visible",
                             "tranche 11 integration")
        ck("guestdock_propose_pending", filed.get("ok") is True)
        listed = dock.nursery_list()
        st2 = PsalmStanding(
            "ace", proposals=listed.get("proposals", []),
            nursery_path=os.path.join(gd_dir, "nursery_ace.json"))
        entered2 = st2.enter(dock)
        ck("real_guest_enter_visible", entered2.get("ok") is True
           and entered2["in_roster_from_nursery"] is True
           and entered2["roster"]["counts"]["guest_persons"] == 1)
        obs2 = st2.observe()
        ck("observe_census_wired", obs2["hcn"].get("census_read", {})
           .get("flows", {}).get("total") == 1
           and obs2["hcn"]["census_read"]["band"]["ace_confirmed"]
           is False)
        res2 = st2.resume("edda-olawale", dock.session_id)
        ck("real_guest_resume", res2.get("ok") is True
           and res2["live"] is False and len(res2["proposal_pids"]) == 1)

    except Exception as exc:
        ck(f"standing_surface_present:{type(exc).__name__}:{exc}", False)

    bad = [n for n, ok in checks if not ok]
    for n, ok in checks:
        print(("PASS " if ok else "FAIL ") + n)
    print(f"psalm_roster {len(checks)-len(bad)}/{len(checks)}")
    return 1 if bad else 0

def smoke(): return main() == 0
if __name__ == "__main__": sys.exit(main())
