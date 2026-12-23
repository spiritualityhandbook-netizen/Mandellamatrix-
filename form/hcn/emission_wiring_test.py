"""Ledger emission wiring: real executor/dock/nursery paths emit
derived receipts, fail-open named, zero authority change.
Dell health_test mapped from real regress suites."""
import importlib.util, tempfile

def main():
    rows = []
    def check(name, cond, detail=""):
        rows.append((name, bool(cond), str(detail)[:200]))

    from form.hcn.compositional_ledger import component_catalog, emit_safe, last_emission
    cat = {c["id"]: c for c in component_catalog()}
    dells = [cat[f"dell:{n}"] for n in range(100)]
    check("dell_health_all_mapped",
          all(c["health_test"] for c in dells),
          [c["id"] for c in dells if not c["health_test"]][:10])
    check("dell_health_modules_exist", all(
        importlib.util.find_spec(c["health_test"]) is not None
        for c in dells if c["health_test"]))
    check("executor_health_mapped", bool(cat["executor:executor"]["health_test"]))

    bad = emit_safe("organ:nope", "x")
    check("emit_safe_fail_open_named",
          bad.get("emission_failed") == "component_unknown:organ:nope"
          and bad.get("authority") == "none_derived_receipt", bad)

    # Executor real path: isolated Program, simple seed.
    from form.open import Program
    from form.mandell.executor import execute_seed
    prog = Program(owner="EmissionProbe")
    out = execute_seed(prog, "10[Probe]")
    rec = last_emission("executor:executor", "execute_seed") or {}
    check("executor_emits", rec.get("component") == "executor:executor"
          and rec.get("kind") == "execute_seed"
          and rec.get("authority") == "none_derived_receipt"
          and rec.get("payload", {}).get("dells") == [10], rec)
    check("executor_no_seed_text_leak",
          "Probe" not in str(rec.get("payload")), rec.get("payload"))

    # Dock propose real path.
    from form.dock.session import GuestDock
    state = tempfile.mkdtemp(prefix="emission-dock-")
    dock = GuestDock("EmissionOwner", "guest-emission", state)
    filed = dock.propose("Emission idea", "words here", "evidence")
    rec = last_emission("dock:dock", "propose") or {}
    check("dock_propose_emits", filed.get("ok")
          and rec.get("component") == "dock:dock"
          and rec.get("payload", {}).get("pid") == filed.get("pid")
          and rec.get("payload", {}).get("status") == "pending", rec)
    dup = dock.propose("Emission idea", "words here", "evidence")
    check("dock_duplicate_emits_named",
          dup.get("disposition") == "duplicate_suppressed"
          and (last_emission("dock:dock", "propose") or {}).get("payload", {})
              .get("disposition") == "duplicate_suppressed", dup)

    # Nursery confirm denied path: receipt, still denied (no authority).
    denied = prog.confirm_proposal("no-such-pid", _producer="probe")
    rec = last_emission("nursery:nursery", "confirm") or {}
    check("nursery_confirm_emits_denied_stays_denied",
          denied.get("ok") is False
          and rec.get("component") == "nursery:nursery"
          and rec.get("payload", {}).get("ok") is False, denied)

    failed = [r for r in rows if not r[1]]
    for name, ok, detail in rows:
        print(f"[{'PASS' if ok else 'FAIL'}] {name} {detail if not ok else ''}")
    print(f"emission_wiring: {len(rows)-len(failed)}/{len(rows)}")
    return 0 if not failed else 1

def smoke():
    return main() == 0

if __name__ == "__main__":
    raise SystemExit(main())
