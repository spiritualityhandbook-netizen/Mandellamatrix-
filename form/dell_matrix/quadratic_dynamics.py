#!/usr/bin/env python3
"""Quadratic dynamics component — one unclamped orbit classifier (QD-1).

Plan: director-reports/QUADRATIC_DYNAMICS_CORE_PLAN_2026-12-21.md (§3.1
semantics, placement QD-1..QD-5 in C-WEB-D, user-confirmed 2026-12-22).
This is a COMPONENT, not foundational: it describes how a state behaves
under z -> z^2 + c where that rule has been admitted for a loop; it is
never evidence about truth, never gates/confirms/certifies, and no
floor-stone mapping is asserted. Every label is budget-stamped; a label
without its budget is not a valid result.

QD-2..5 here are pure read-only instruments only (state-hash receipts,
capped sweep, basin map, unlabeled zoom data). Admissions that would
let them classify real Nursery/knob/idea state are NOT invented here;
they remain receipted remainders in the QD-1 receipt.
"""
from __future__ import annotations

import hashlib
import math
from typing import Any, Dict, List, Optional, Sequence

DEFAULT_BUDGET = 200
WANDER_THRESHOLD = 500
BUDGET_CAP = 100_000
SWEEP_TOTAL_CAP = 10_000_000
DEFAULT_TOL = 1e-9
DEFAULT_KMAX = 16


class QuadraticRefusal(ValueError):
    """Named refusal: no label is emitted for refused inputs."""


def _finite_complex(name: str, v: Any) -> complex:
    if isinstance(v, bool):
        raise QuadraticRefusal(f"{name} bool not a number: {v!r}")
    try:
        z = complex(v)
    except (TypeError, ValueError):
        raise QuadraticRefusal(f"{name} not a complex number: {v!r}")
    if not (math.isfinite(z.real) and math.isfinite(z.imag)):
        raise QuadraticRefusal(f"{name} non-finite: {v!r}")
    return z


def _check_budget(budget: Any) -> int:
    if isinstance(budget, bool) or not isinstance(budget, int):
        raise QuadraticRefusal(f"budget non-integer: {budget!r}")
    if budget <= 0:
        raise QuadraticRefusal(f"budget <= 0: {budget}")
    if budget > BUDGET_CAP:
        raise QuadraticRefusal(
            f"budget {budget} above per-call cap {BUDGET_CAP}; "
            "refused, not silently truncated")
    return budget


def iterate(c: complex, z0: complex, steps: int):
    """Yield z0, z1, ..., z_steps under z -> z^2 + c (one implementation)."""
    z = z0
    yield z
    for _ in range(max(0, int(steps))):
        z = z * z + c
        yield z


def classify(c: Any, z0: Any = 0, *, budget: int = DEFAULT_BUDGET,
             tol: float = DEFAULT_TOL, kmax: int = DEFAULT_KMAX) -> Dict[str, Any]:
    """Classify one orbit per plan §3.1. Receipt stamps every parameter."""
    c = _finite_complex("c", c)
    z0 = _finite_complex("z0", z0)
    budget = _check_budget(budget)
    if isinstance(tol, bool) or not (isinstance(tol, (int, float))
                                     and math.isfinite(tol) and tol > 0):
        raise QuadraticRefusal(f"tol <= 0 or non-finite: {tol!r}")
    if isinstance(kmax, bool) or not isinstance(kmax, int) or kmax < 1:
        raise QuadraticRefusal(f"Kmax < 1 or non-integer: {kmax!r}")
    radius = max(2.0, math.hypot(c.real, c.imag))  # may be inf for huge c
    mode = "mandelbrot" if z0 == 0 else "julia"
    orbit: List[complex] = []
    escape_step: Optional[int] = None
    for step, z in enumerate(iterate(c, z0, budget)):
        orbit.append(z)
        # checked incl. z0 at step 0; non-finite iterate has diverged
        if not (math.isfinite(z.real) and math.isfinite(z.imag)) \
                or math.hypot(z.real, z.imag) > radius:
            escape_step = step
            break
    iterations_run = len(orbit) - 1
    period: Optional[int] = None
    if escape_step is not None:
        label = "escape"  # final: |z| > max(2,|c|) provably diverges
    else:
        transient = min(100, budget // 4)
        n = len(orbit) - 1
        for k in range(1, min(kmax, max(0, (n - transient) // 3)) + 1):
            # sustained: |z_m - z_{m-k}| <= tol for 3 consecutive checks
            # spaced k apart, all after the transient discard
            idx = [n, n - k, n - 2 * k]
            if idx[-1] - k < transient:
                continue
            if all(abs(orbit[m] - orbit[m - k]) <= tol for m in idx):
                period = k
                break
        if period == 1:
            label = "settle"
        elif period is not None:
            label = f"cycle-{period}"
        elif budget >= WANDER_THRESHOLD:
            label = "bounded-wander"
        else:
            label = "undecided-within-budget"
    return {
        "label": label,
        "c": [c.real, c.imag],
        "z0": [z0.real, z0.imag],
        "mode": mode,
        "budget": budget,
        "iterations_run": iterations_run,
        "escape_step": escape_step,
        "period": period,
        "tol": tol,
        "kmax": kmax,
        "escape_radius": radius if math.isfinite(radius) else "inf",
        "wander_threshold": WANDER_THRESHOLD,
        "note": ("budget-relative label; bounded-wander/undecided are "
                 "not a proof of boundedness or chaos"
                 if label in ("bounded-wander", "undecided-within-budget")
                 else "escape is final once |z| > max(2,|c|)"
                 if label == "escape" else
                 "cycle sustained 3 checks spaced k apart within tol"),
    }


# ---------------------------------------------------------------------------
# Logistic adapter (plan §2 conjugacy; G-13 outcome 2b in logistic_map.py)
# ---------------------------------------------------------------------------

def logistic_to_quadratic(r: float, x: float):
    """z = r(1/2 - x), c = r/2 - r^2/4. Refuses r=0 / r outside [0,4]."""
    if isinstance(r, bool) or not (isinstance(r, (int, float))
                                   and math.isfinite(r)):
        raise QuadraticRefusal(f"logistic r non-finite: {r!r}")
    if r == 0:
        raise QuadraticRefusal("logistic r=0 refused: conjugacy undefined")
    if r < 0 or r > 4:
        raise QuadraticRefusal(f"logistic r outside [0,4]: {r}")
    if isinstance(x, bool) or not (isinstance(x, (int, float))
                                   and math.isfinite(x)):
        raise QuadraticRefusal(f"logistic x non-finite: {x!r}")
    return r / 2 - r * r / 4, r * (0.5 - x)


def classify_logistic(r: float, x0: float = 0.5, *,
                      budget: int = DEFAULT_BUDGET) -> Dict[str, Any]:
    from form.dell_matrix.logistic_map import classify_regime
    c, z0 = logistic_to_quadratic(r, x0)
    out = classify(c, z0, budget=budget)
    out["logistic_r"] = r
    out["logistic_x0"] = x0
    out["legacy_label"] = classify_regime(r)  # legacy only, not verdict
    out["agreement_horizon"] = (
        "pointwise 100 steps non-chaotic / 20 steps chaotic r=3.9; "
        "one-step residual <=1e-12 over 100 steps (plan §3.1 pin 10)")
    return out


def logistic_equivalence() -> Dict[str, float]:
    """Pin-10 measurements, recomputed live (not hard-coded results)."""
    pw_nonchaotic = pw_chaotic = residual = 0.0
    for r in (2.5, 3.2, 3.9):
        for x0 in (0.1, 0.5, 0.9):
            c, z = logistic_to_quadratic(r, x0)
            x = x0
            for n in range(100):
                x_next = r * x * (1 - x)
                zm = r * (0.5 - x)  # mapped z_n, per plan pin 10(b)
                residual = max(residual,
                               abs(r * (0.5 - x_next) - (zm * zm + c)))
                z = z * z + c
                x = x_next
                err = abs(z - r * (0.5 - x))
                if r == 3.9:
                    if n < 20:
                        pw_chaotic = max(pw_chaotic, err)
                else:
                    pw_nonchaotic = max(pw_nonchaotic, err)
    return {"pointwise_max_nonchaotic_100": pw_nonchaotic,
            "pointwise_max_chaotic_20": pw_chaotic,
            "one_step_residual_max_100": residual}


# ---------------------------------------------------------------------------
# QD-2 instrument: X7 state-hash receipts (identity layer kept, plan §3 QD-2)
# ---------------------------------------------------------------------------

def state_hash_chain(states: Sequence[Any]) -> Dict[str, Any]:
    hashes = [hashlib.sha256(repr(s).encode()).hexdigest() for s in states]
    period = None
    n = len(hashes)
    for k in range(1, n // 2 + 1):
        if all(hashes[i] == hashes[i - k] for i in range(n - 3 * k, n)
               if i - k >= 0) and n >= 4 * k:
            period = k
            break
    return {"hashes": hashes, "hash_period": period, "states": n}


def x7_receipt(states: Sequence[Any], *, c: Any = None, z0: Any = 0,
               budget: int = DEFAULT_BUDGET) -> Dict[str, Any]:
    """Hash-period verdict + classifier verdict; disagreement is honest.
    Pure read-only: classifies nothing real without an admitted z/c."""
    chain = state_hash_chain(states)
    out: Dict[str, Any] = {"hash_period": chain["hash_period"],
                           "hashes": chain["hashes"],
                           "classifier": None, "verdict": "hash-only"}
    if c is not None:
        verdict = classify(c, z0, budget=budget)
        out["classifier"] = verdict
        hp, cp = chain["hash_period"], verdict["period"]
        out["verdict"] = ("agree" if hp is not None and hp == cp
                          else "disagreement — undecided")
    return out


# ---------------------------------------------------------------------------
# QD-3/4/5 instruments: capped sweeps, basin map, unlabeled zoom data
# ---------------------------------------------------------------------------

def _sweep(points, *, vary: str, fixed_c=None, per_point_budget: int,
           total_cap: int, total_cap_ruling=None) -> Dict[str, Any]:
    per_point_budget = _check_budget(per_point_budget)
    declared = len(points) * per_point_budget
    if declared > total_cap:
        raise QuadraticRefusal(
            f"sweep declared {declared} iterations above total cap "
            f"{total_cap}; refused before running")
    cells, spent = [], 0
    for p in points:
        r = (classify(p, 0, budget=per_point_budget) if vary == "c"
             else classify(fixed_c, p, budget=per_point_budget))
        spent += r["iterations_run"]
        cells.append({"point": [p.real, p.imag], "label": r["label"],
                      "escape_step": r["escape_step"],
                      "period": r["period"], "budget": per_point_budget})
    return {"cells": cells, "per_point_budget": per_point_budget,
            "total_cap": total_cap, "total_cap_ruling": total_cap_ruling,
            "declared_iterations": declared,
            "total_spent": spent,
            "boundary_cells": sum(
                1 for c in cells
                if c["label"] == "undecided-within-budget"),
            "note": ("boundary/budget-exhausted = not yet decided; "
                     "escape_step = how long before we know; "
                     "no cell is bare 'stable'")}


def _check_grid(nx: Any, ny: Any, width: Any, per_point_budget: Any,
                total_cap: Any, total_cap_ruling: Any) -> int:
    """All sweep validation BEFORE any grid allocation (no unbounded sweep)."""
    for name, v in (("nx", nx), ("ny", ny)):
        if isinstance(v, bool) or not isinstance(v, int) or v < 1:
            raise QuadraticRefusal(f"grid {name} not a positive int: {v!r}")
    if isinstance(width, bool) or not (isinstance(width, (int, float))
                                       and math.isfinite(width) and width > 0):
        raise QuadraticRefusal(f"bad grid width={width!r}")
    budget = _check_budget(per_point_budget)
    if isinstance(total_cap, bool) or not isinstance(total_cap, int) \
            or total_cap < 1:
        raise QuadraticRefusal(f"total_cap not a positive int: {total_cap!r}")
    if total_cap_ruling is not None and not (
            isinstance(total_cap_ruling, str) and total_cap_ruling.strip()):
        raise QuadraticRefusal(
            f"total_cap_ruling not a named ruling: {total_cap_ruling!r}")
    if total_cap > SWEEP_TOTAL_CAP and not total_cap_ruling:
        raise QuadraticRefusal(
            f"total_cap {total_cap} above default {SWEEP_TOTAL_CAP} "
            "requires a named ruling (plan S3.1)")
    declared = nx * ny * budget
    if declared > total_cap:
        raise QuadraticRefusal(
            f"sweep declared {declared} iterations above total cap "
            f"{total_cap}; refused before running")
    return budget


def _grid(center: complex, width: float, nx: int, ny: int) -> List[complex]:
    pts = []
    for j in range(ny):
        for i in range(nx):
            x = center.real + (i / max(1, nx - 1) - 0.5) * width if nx > 1 \
                else center.real
            y = center.imag + (j / max(1, ny - 1) - 0.5) * width if ny > 1 \
                else center.imag
            pts.append(complex(x, y))
    return pts


def sweep_c(*, center: Any = 0, width: float = 4.0, nx: int = 9, ny: int = 9,
            per_point_budget: int = 50,
            total_cap: int = SWEEP_TOTAL_CAP,
            total_cap_ruling: Optional[str] = None) -> Dict[str, Any]:
    """QD-3 instrument: vary c (Mandelbrot view). Knob admission owed."""
    _check_grid(nx, ny, width, per_point_budget, total_cap, total_cap_ruling)
    center = _finite_complex("center", center)
    out = _sweep(_grid(center, width, nx, ny), vary="c",
                 per_point_budget=per_point_budget, total_cap=total_cap,
                 total_cap_ruling=total_cap_ruling)
    out.update({"kind": "sweep_c", "center": [center.real, center.imag],
                "width": width, "nx": nx, "ny": ny})
    return out


def basin_map(*, c: Any = 0, width: float = 3.0, nx: int = 7, ny: int = 7,
              per_point_budget: int = 50,
              total_cap: int = SWEEP_TOTAL_CAP,
              total_cap_ruling: Optional[str] = None) -> Dict[str, Any]:
    """QD-4 instrument: fix c, vary z0, cluster by attractor signature.
    Basin membership is evidence about dynamics, not evidence about truth.
    Idea-z0 admission owed before any real idea is mapped."""
    _check_grid(nx, ny, width, per_point_budget, total_cap, total_cap_ruling)
    c = _finite_complex("c", c)
    out = _sweep(_grid(0j, width, nx, ny), vary="z0", fixed_c=c,
                 per_point_budget=per_point_budget, total_cap=total_cap,
                 total_cap_ruling=total_cap_ruling)
    clusters: Dict[str, int] = {}
    for cell in out["cells"]:
        key = cell["label"]
        clusters[key] = clusters.get(key, 0) + 1
    out.update({"kind": "basin_map", "c": [c.real, c.imag],
                "clusters": clusters,
                "note": "basin membership is evidence about dynamics, "
                        "not evidence about truth; may inform a PENDING "
                        "proposal, never confirm one"})
    return out


def zoom_viewport(*, center: Any = 0, scale: float = 1.0, nx: int = 5,
                  ny: int = 5, per_point_budget: int = 50,
                  total_cap: int = SWEEP_TOTAL_CAP,
                  total_cap_ruling: Optional[str] = None) -> Dict[str, Any]:
    """QD-5 instrument: pure navigation data over classifier output.
    No hierarchy/level labels (unproven, PENDING per plan QD-5)."""
    _check_grid(nx, ny, scale, per_point_budget, total_cap, total_cap_ruling)
    center = _finite_complex("center", center)
    out = _sweep(_grid(center, scale, nx, ny), vary="c",
                 per_point_budget=per_point_budget, total_cap=total_cap,
                 total_cap_ruling=total_cap_ruling)
    out.update({"kind": "zoom_viewport",
                "center": [center.real, center.imag], "scale": scale,
                "level_labels": None})
    return out


def smoke() -> bool:
    ok = (classify(-1)["label"] == "cycle-2"
          and classify(0.3)["escape_step"] == 12)
    print("[PASS]" if ok else "[FAIL]", "quadratic_dynamics classifier")
    return ok


if __name__ == "__main__":
    import sys
    sys.exit(0 if smoke() else 1)
