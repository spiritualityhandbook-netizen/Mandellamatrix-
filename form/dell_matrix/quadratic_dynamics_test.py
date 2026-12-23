#!/usr/bin/env python3
"""QD-1 pinned tests (plan director-reports/QUADRATIC_DYNAMICS_CORE_PLAN_2026-12-21.md §3.1)
+ pure read-only QD-2..5 instruments. Component, not foundational; labels budget-stamped."""
import math

from form.dell_matrix.quadratic_dynamics import (
    QuadraticRefusal, basin_map, classify, classify_logistic,
    logistic_equivalence, state_hash_chain, sweep_c, x7_receipt,
    zoom_viewport,
)


def _refused(fn):
    try:
        fn()
    except QuadraticRefusal:
        return True
    return False


def smoke() -> bool:
    print("=== QUADRATIC DYNAMICS QD-1 SMOKE ===")
    r = []

    def rec(name, ok, detail=""):
        print(f"[{len(r)+1}] {name}: {'PASS' if ok else 'FAIL'}"
              + (f" | {detail}" if detail else ""))
        r.append(bool(ok))

    # Pinned 1-3
    a = classify(0, 0)
    rec("pin1 c=0 settle", a["label"] == "settle" and a["period"] == 1
        and a["mode"] == "mandelbrot" and a["budget"] == 200, str(a["label"]))
    a = classify(-1, 0)
    rec("pin2 c=-1 cycle-2", a["label"] == "cycle-2" and a["period"] == 2)
    a = classify(-1.7548776662466927, 0)
    rec("pin3 period-3 center cycle-3", a["label"] == "cycle-3", a["label"])
    # Pinned 4
    a = classify(-1.4011551890920505, 0, budget=500)
    rec("pin4 feigenbaum bounded-wander@500",
        a["label"] == "bounded-wander" and a["budget"] == 500
        and "not a proof" in a["note"], a["label"])
    a = classify(-1.4011551890920505, 0, budget=50)
    rec("pin4b feigenbaum budget50 undecided",
        a["label"] == "undecided-within-budget", a["label"])
    # Pinned 5-6
    a = classify(0.3, 0)
    rec("pin5 c=0.3 escape step12",
        a["label"] == "escape" and a["escape_step"] == 12, str(a))
    rec("pin6 budget25 undecided",
        classify(-0.4 + 0.6j, 0, budget=25)["label"] == "undecided-within-budget")
    a = classify(-0.4 + 0.6j, 0, budget=26)
    rec("pin6b budget26 escape step26",
        a["label"] == "escape" and a["escape_step"] == 26)
    rec("pin6c budget10 undecided not bounded",
        classify(-0.4 + 0.6j, 0, budget=10)["label"] == "undecided-within-budget")
    # Pinned 7-8
    a = classify(0, 0.5)
    rec("pin7 julia z0=0.5 settle", a["label"] == "settle" and a["mode"] == "julia")
    a = classify(0, 1.1)
    rec("pin7b julia z0=1.1 escape step3",
        a["label"] == "escape" and a["escape_step"] == 3 and a["mode"] == "julia")
    a = classify(3, 0)
    rec("pin8 |c|>2 escape not refusal",
        a["label"] == "escape" and a["escape_step"] <= 2)
    rec("escape at z0 step0", classify(0, 3)["escape_step"] == 0)
    # Pinned 9 refusals
    rec("pin9 refusals named, no label",
        _refused(lambda: classify(complex(float("nan"), 0)))
        and _refused(lambda: classify(0, complex(float("inf"), 0)))
        and _refused(lambda: classify(0, 0, budget=0))
        and _refused(lambda: classify(0, 0, budget=100001))
        and _refused(lambda: classify(0, 0, budget=2.5))
        and _refused(lambda: classify(0, 0, tol=0))
        and _refused(lambda: classify(0, 0, kmax=0)))
    # Pinned 10 logistic adapter
    eq = logistic_equivalence()
    rec("pin10 logistic equivalence horizons",
        eq["pointwise_max_nonchaotic_100"] <= 1e-9
        and eq["pointwise_max_chaotic_20"] <= 1e-9
        and eq["one_step_residual_max_100"] <= 1e-12, str(eq))
    a = classify_logistic(3.2, 0.5)
    rec("pin10b r=3.2 cycle-2 via c=-0.96, legacy label only legacy",
        a["label"] == "cycle-2" and abs(a["c"][0] + 0.96) < 1e-12
        and a["legacy_label"] == "period_2")
    rec("pin10c r=0 and r=4.5 refused",
        _refused(lambda: classify_logistic(0, 0.5))
        and _refused(lambda: classify_logistic(4.5, 0.5)))
    # Pinned 11 monotonicity
    labels = [classify(-0.4 + 0.6j, 0, budget=b)["label"]
              for b in (10, 25, 26, 200)]
    rec("pin11 honesty monotone", labels == [
        "undecided-within-budget", "undecided-within-budget",
        "escape", "escape"], str(labels))
    # Stamps complete
    a = classify(-1, 0, budget=123, tol=1e-8, kmax=8)
    rec("receipt stamps complete",
        all(k in a for k in ("label", "c", "z0", "mode", "budget",
                             "iterations_run", "escape_step", "period",
                             "tol", "kmax", "escape_radius"))
        and a["budget"] == 123 and a["tol"] == 1e-8 and a["kmax"] == 8
        and a["escape_radius"] == 2.0)
    # QD-2 instrument: X7 state-hash + classifier, disagreement honest
    chain = state_hash_chain(["s0", "s1", "s0", "s1", "s0", "s1", "s0", "s1"])
    rec("x7 hash chain period2", chain["hash_period"] == 2
        and len(chain["hashes"]) == 8)
    x = x7_receipt(["s0", "s1"] * 4, c=-1, z0=0)
    rec("x7 agree cycle-2", x["verdict"] == "agree" and x["hash_period"] == 2
        and x["classifier"]["label"] == "cycle-2")
    x = x7_receipt(["s0", "s1"] * 4, c=0, z0=0)
    rec("x7 disagreement undecided",
        x["verdict"] == "disagreement — undecided")
    # QD-3 instrument: sweep with pre-declared cap
    s = sweep_c(center=0, width=4, nx=9, ny=9, per_point_budget=50)
    rec("sweep cells budget-labeled + cap stamped",
        len(s["cells"]) == 81 and s["per_point_budget"] == 50
        and s["total_cap"] == 10_000_000 and s["total_spent"] <= 81 * 50
        and all("label" in c for c in s["cells"])
        and s["boundary_cells"] == sum(
            1 for c in s["cells"] if c["label"] == "undecided-within-budget"))
    rec("sweep over cap refused pre-run",
        _refused(lambda: sweep_c(center=0, width=4, nx=100, ny=100,
                                 per_point_budget=2000)))
    # QD-4 instrument: basin map, evidence fence
    b = basin_map(c=0, width=3, nx=7, ny=7, per_point_budget=50)
    rec("basin map clusters + fence",
        len(b["cells"]) == 49 and b["clusters"]
        and "not evidence about truth" in b["note"])
    # QD-5 instrument: zoom data, NO hierarchy labels
    z = zoom_viewport(center=-0.5, scale=0.5, nx=5, ny=5, per_point_budget=50)
    rec("zoom unlabeled data only",
        len(z["cells"]) == 25 and z["level_labels"] is None
        and not any(w in str(z).lower() for w in
                    ("paragraph", "sentence", "morpheme", "script")))
    # Wrappers: bounded_orbit classification unclamped; display preserved
    from form.mandell.bounded_orbit import classify_orbit, coherence_report
    a = classify_orbit(delta=0.3, budget=200)
    rec("bounded_orbit wrapper unclamped escape",
        a["label"] == "escape" and a["display_only"] is False)
    rep = coherence_report(0.3, 0.2, 6)
    rec("coherence_report display preserved + marked",
        rep["series"] and rep.get("display_only") is True)
    # sacred_geometry complex_orbit display wrapper, same shape
    from form.dell_matrix.sacred_geometry import complex_orbit
    co = complex_orbit(c_real=-0.4, c_imag=0.6, steps=10)
    rec("complex_orbit wrapper shape preserved",
        co["kind"] == "complex_orbit" and co["path"][0] == [0.0, 0.0]
        and co["escaped"] is False and "final_mag" in co)
    co = complex_orbit(c_real=0.3, c_imag=0.0, steps=50)
    rec("complex_orbit escape step12 via classifier math",
        co["escaped"] is True and co["escape_step"] == 12)
    # Checker holes 2026-12-22: wander label cannot be minted small,
    # sweep cap refused before allocation, huge finite inputs escape.
    import inspect
    from form.dell_matrix.quadratic_dynamics import classify as _cl
    rec("wander_threshold not caller-settable",
        "wander_threshold" not in inspect.signature(_cl).parameters
        and classify(-1.4011551890920505, 0, budget=1)["label"]
        == "undecided-within-budget")
    rec("sweep huge grid refused pre-allocation + bad types named",
        _refused(lambda: sweep_c(nx=2000, ny=2000, per_point_budget=50))
        and _refused(lambda: sweep_c(nx=2.5, ny=2))
        and _refused(lambda: sweep_c(nx=2, ny=2, total_cap=20_000_000))
        and sweep_c(nx=2, ny=2, total_cap=20_000_000,
                    total_cap_ruling="test ruling")["total_cap_ruling"]
        == "test ruling")
    rec("huge finite c/z0 escape, no unnamed crash",
        classify(complex(1.5e308, 1.5e308), 0)["label"] == "escape"
        and classify(0, complex(1.5e308, 1.5e308))["escape_step"] == 0
        and classify(-1, 0, kmax=10**9)["label"] == "cycle-2")
    # Logistic header honesty (G-13 outcome 2b)
    import form.dell_matrix.logistic_map as lm
    rec("logistic header corrected, no ForceField drive claim",
        "does not drive" in (lm.__doc__ or ""))
    print(f"=== RESULT: {sum(r)}/{len(r)} PASS ===")
    return all(r)


if __name__ == "__main__":
    import sys
    sys.exit(0 if smoke() else 1)
