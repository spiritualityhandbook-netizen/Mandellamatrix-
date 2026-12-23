"""Lane B — PSALM-03/04/10 + Trace D8-01/02/04/05 re-verification.

PSALM-03: Dell-less act (dell_numbers None/[]) must refuse typed,
never counted; typed Dell numbers only (no float/bool laundering).
PSALM-04: act_id dedupe across the whole grant chain — parent,
child, and sibling replay of one act_id count once total.
PSALM-10: one shared SOVEREIGN_DELLS authority (common leaf).
Trace D8 core was already closed at base main by tranche 7
(form.trace_disclosure_t7_test, 24/24); adapter rows pinned here
so this PR carries the disclosure contract it labels closed.
Isolated temp state only.
"""
import json, os, tempfile
from datetime import datetime, timedelta, timezone

R = []
def ck(n, c, detail=""):
    R.append((n, bool(c), str(detail)[:200]))

def future(h=24):
    return (datetime.now(timezone.utc) + timedelta(hours=h)).isoformat()

def main():
    from form.dock.psalm_latitude import LatitudeEnvelopeStore, LatitudeSession
    with tempfile.TemporaryDirectory() as d:
        s = LatitudeEnvelopeStore("ace", d)
        base = dict(subject="psalm-groq", verbs=["study", "create"],
                    dell_allowlist=[8, 51], expires_at=future(),
                    reason="lane b", max_acts=10)
        i = s.issue(**base)
        sess = LatitudeSession(s, i["grant_id"], "psalm-groq")

        # PSALM-03 rows a1/a2: Dell-less act refused, zero consume
        a1 = sess.act("study", None, act_id="a1")
        ck("psalm03_none_refused", not a1["ok"]
           and a1["refusal"]["kind"] == "dell_numbers_required", a1)
        a2 = sess.act("study", [], act_id="a2")
        ck("psalm03_empty_refused", not a2["ok"]
           and a2["refusal"]["kind"] == "dell_numbers_required", a2)
        ck("psalm03_check_none_refused",
           not sess.act_check("study", None)["ok"])
        ck("psalm03_check_empty_refused",
           not sess.act_check("study", [])["ok"])
        ck("psalm03_zero_consume",
           sess.act_check("study", [8])["acts_used"] == 0)
        # typed numbers only: float/bool/str never launder into a Dell
        for bad in ([8.0], [True], ["8"], [8, 8], "8", 8):
            out = sess.act("study", bad, act_id="bad")
            ck(f"psalm03_typed_{bad!r}", not out["ok"]
               and out["refusal"]["kind"] in
               ("dell_numbers_invalid", "dell_not_allowlisted"), out)
        ck("psalm03_typed_zero_consume",
           sess.act_check("study", [8])["acts_used"] == 0)

        # present_to_policy is envelope liveness, not an act: still works
        class FakePolicy:
            def issue_grant(self, **kw):
                return {"grant_id": "pol1", "descriptor": {"kw": sorted(kw)}}
        ck("psalm03_present_to_policy_liveness",
           s.present_to_policy(FakePolicy(), i["grant_id"])["ok"] is True)

        # PSALM-04: dedupe across chain (parent/child/sibling)
        child = s.issue(**{**base, "verbs": ["study"], "dell_allowlist": [8],
                           "max_acts": 5, "parent_grant_id": i["grant_id"]})
        sib = s.issue(**{**base, "verbs": ["study"], "dell_allowlist": [8],
                         "max_acts": 5, "parent_grant_id": i["grant_id"]})
        cs = LatitudeSession(s, child["grant_id"], "psalm-groq")
        ss = LatitudeSession(s, sib["grant_id"], "psalm-groq")
        ck("psalm04_parent_act", sess.act("study", [8], act_id="x1")["ok"])
        dup = cs.act("study", [8], act_id="x1")
        ck("psalm04_child_replay_of_parent_duplicate",
           dup["ok"] and dup.get("duplicate") is True
           and sess.act_check("study", [8])["acts_used"] == 1, dup)
        ck("psalm04_child_act", cs.act("study", [8], act_id="c1")["ok"])
        dup2 = sess.act("study", [8], act_id="c1")
        ck("psalm04_parent_replay_of_child_duplicate",
           dup2["ok"] and dup2.get("duplicate") is True
           and sess.act_check("study", [8])["acts_used"] == 2, dup2)
        dup3 = ss.act("study", [8], act_id="c1")
        ck("psalm04_sibling_replay_duplicate",
           dup3["ok"] and dup3.get("duplicate") is True
           and ss.act_check("study", [8])["acts_used"] == 0, dup3)
        ck("psalm04_sibling_distinct_counts",
           ss.act("study", [8], act_id="s1")["ok"]
           and sess.act_check("study", [8])["acts_used"] == 3)
        # retention bound: act_ids per grant never exceed its max_acts,
        # and max_acts itself is bounded at issue
        data = json.load(open(os.path.join(d, "latitude_ace.json")))
        ck("psalm04_retention_bounded_by_max_acts",
           all(len(g.get("act_ids", [])) <= g["scope"]["max_acts"]
               for g in data["grants"].values()),
           {g["scope"]["max_acts"]: len(g.get("act_ids", []))
            for g in data["grants"].values()})
        huge = s.issue(**{**base, "max_acts": 10 ** 9})
        ck("psalm04_max_acts_bounded_at_issue", not huge["ok"]
           and huge["refusal"]["kind"] == "caps_invalid", huge)

    # PSALM-04 legacy persisted shape (pre-#603): record_act appended
    # act_id ONLY to the acting grant while incrementing ancestors.
    # Replay of that child act at parent/sibling must still dedupe.
    def legacy_store(d):
        s = LatitudeEnvelopeStore("ace", d)
        base = dict(subject="psalm-groq", verbs=["study"],
                    dell_allowlist=[8], expires_at=future(),
                    reason="legacy", max_acts=10)
        root = s.issue(**base)
        kid = dict(base, max_acts=5, parent_grant_id=root["grant_id"])
        child, sib = s.issue(**kid), s.issue(**kid)
        p = os.path.join(d, "latitude_ace.json")
        data = json.load(open(p))
        g = data["grants"]
        g[root["grant_id"]].update(acts_used=1, act_ids=[])
        g[child["grant_id"]].update(acts_used=1, act_ids=["legacy1"])
        json.dump(data, open(p, "w"))
        sess = lambda r: LatitudeSession(s, r["grant_id"], "psalm-groq")
        return s, sess(root), sess(child), sess(sib), p, root["grant_id"]

    with tempfile.TemporaryDirectory() as d:
        s, rs, cs, ss, p, root_id = legacy_store(d)
        dup = rs.act("study", [8], act_id="legacy1")
        ck("psalm04_legacy_parent_first_duplicate",
           dup["ok"] and dup.get("duplicate") is True
           and rs.act_check("study", [8])["acts_used"] == 1, dup)
        dup = ss.act("study", [8], act_id="legacy1")
        ck("psalm04_legacy_sibling_duplicate",
           dup["ok"] and dup.get("duplicate") is True
           and ss.act_check("study", [8])["acts_used"] == 0
           and rs.act_check("study", [8])["acts_used"] == 1, dup)
        dup = cs.act("study", [8], act_id="legacy1")
        ck("psalm04_legacy_child_self_duplicate",
           dup["ok"] and dup.get("duplicate") is True, dup)
        # next counted act persists the migration, retention bounded
        ck("psalm04_legacy_distinct_counts",
           rs.act("study", [8], act_id="new1")["ok"])
        g = json.load(open(p))["grants"][root_id]
        ck("psalm04_legacy_backfill_persisted_bounded",
           sorted(g["act_ids"]) == ["legacy1", "new1"]
           and len(g["act_ids"]) <= g["acts_used"] == 2
           <= g["scope"]["max_acts"], g)

    with tempfile.TemporaryDirectory() as d:
        s, rs, cs, ss, p, root_id = legacy_store(d)
        dup = ss.act("study", [8], act_id="legacy1")
        ck("psalm04_legacy_sibling_first_duplicate",
           dup["ok"] and dup.get("duplicate") is True
           and ss.act_check("study", [8])["acts_used"] == 0
           and rs.act_check("study", [8])["acts_used"] == 1, dup)
        dup = rs.act("study", [8], act_id="legacy1")
        ck("psalm04_legacy_parent_after_sibling_duplicate",
           dup["ok"] and dup.get("duplicate") is True
           and rs.act_check("study", [8])["acts_used"] == 1, dup)

    # PSALM-10: single shared sovereign authority, mis-cased copy gone
    import form.dock.psalm_latitude as pl
    import form.dock.execute as ex
    import form.dock.common as common
    ck("psalm10_shared_identity",
       pl.SOVEREIGN_DELLS is ex.SOVEREIGN_DELLS is common.SOVEREIGN_DELLS
       and pl.SOVEREIGN_DELLS == frozenset({1, 23, 27, 28, 31, 37, 95}))
    ck("psalm10_miscased_duplicate_gone",
       not hasattr(pl, "SOVEREIGN_DEllS"))

    # Trace D8-04/05 pins (closed at base by tranche 7; carried here)
    with tempfile.TemporaryDirectory() as d:
        from form.dock.adapters import AdapterRegistry
        reg = AdapterRegistry("laneowner", d)
        with open(reg._receipts_path(), "w") as fh:
            for n in range(60):
                fh.write(json.dumps({"receipt_id": str(n)}) + "\n")
        rec = reg.receipts(limit=50)
        ck("d8_04_adapter_total_returned_truncated",
           rec.get("total") == 60 and rec.get("returned") == 50
           and rec.get("truncated") is True, rec)
        ck("d8_05_adapter_limit_validated",
           reg.receipts(limit=0).get("ok") is False
           and reg.receipts(limit=-1).get("ok") is False
           and reg.receipts(limit=True).get("ok") is False)

    bad = [n for n, c, _ in R if not c]
    for n, c, detail in R:
        print(("PASS " if c else "FAIL ") + n + ("" if c else f" :: {detail}"))
    print(f"{len(R) - len(bad)}/{len(R)}")
    return 0 if not bad else 1

def smoke():
    return main() == 0

if __name__ == "__main__":
    raise SystemExit(main())
