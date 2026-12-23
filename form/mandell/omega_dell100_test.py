#!/usr/bin/env python3
"""Omega = Dell 100 (Ace ruling 2026-12-21): 101 Dells 00-100."""
from form.mandell.registry import DELLS, execution_standing, lookup, namespace_of, active_core_count
from form.mandell.seed import parse_seed
from form.mandell.signatures import get_signature
from form.mandell.address_space import RESERVED_DOMAIN, family_of

fails = []
def rec(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (f" {detail}" if detail else ""))
    if not ok: fails.append(name)

def main():
    rec("101_dells", len(DELLS) == 101 and sorted(DELLS) == list(range(101)))
    rec("omega_100", DELLS[100]["name"] == "Omega" and namespace_of(100) == "TERMINAL")
    rec("nova_00_compose_99", DELLS[0]["name"] == "Nova" and DELLS[99]["name"] == "Compose")
    rec("active_101", active_core_count() == 101)
    rec("999_retired", 999 not in RESERVED_DOMAIN and execution_standing(999)["standing"] == "UNREGISTERED")
    rec("101_reserved_range", family_of(100) == "TERMINAL_OMEGA")
    rec("lookup_omega", (lookup("Omega") or {}).get("dell") == 100)
    rec("parse_omega", parse_seed("100[Omega] :: max=3").ok)
    rec("standing_active", execution_standing(100)["standing"] == "ACTIVE")
    rec("typed_bound", get_signature(100) is not None)
    # execution: bare, labeled, invalid bound zero-mutation
    from form.open import Program
    from form.mandell.executor import execute_seed
    p = Program(owner="OmegaTest")
    out = execute_seed(p, "100[Omega]")
    rec("exec_bare", out.get("ok") is True, str(out.get("messages"))[-120:])
    rec("state_closed", getattr(p.core_ii, "omega", {}).get("closed") is True)
    out2 = execute_seed(p, "100[Omega] :: max=0")
    rec("invalid_bound_refused", out2.get("ok") is False)
    rec("zero_mutation_on_refusal", p.core_ii.omega.get("bound") == "complete")
    out3 = execute_seed(p, "08[Create] :: OmegaOak >> 100[Omega] :: done")
    rec("chain_close", out3.get("ok") is True, str(out3.get("messages"))[-120:])
    print(f"OMEGA100: {14-len(fails)}/14")
    return not fails

def smoke():
    return main()

if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
