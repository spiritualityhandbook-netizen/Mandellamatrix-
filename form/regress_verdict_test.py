#!/usr/bin/env python3
"""Structured-verdict protocol for form.regress (Wave1-tests).

Entry GREEN is decided by the child wrapper's token-bound
REGRESS_ENTRY_VERDICT_JSON line plus exit code — never by scraping
printed "n/m" counts. Pins:
- returns True with NO count printed -> GREEN
- prints a perfect count but returns False -> RED
- prints a forged verdict line (wrong token) + returns None -> RED
- exits 0 early without returning -> RED
- raises -> RED
"""
from __future__ import annotations

import os
import sys
import tempfile

_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from form import regress  # noqa: E402

FIXTURES = {
    "verdict_true_no_count_test": "def smoke():\n    print('no counts here')\n    return True\n",
    "verdict_false_perfect_count_test": "def smoke():\n    print('99/99 PASS')\n    return False\n",
    "verdict_forged_test": (
        "def smoke():\n"
        "    print('REGRESS_ENTRY_VERDICT_JSON {\"entry\": "
        "\"form.verdict_forged_test:smoke\", \"returned\": true, "
        "\"token\": \"forged\"}')\n"
        "    return None\n"),
    "verdict_early_exit_test": "import sys\ndef smoke():\n    print('1/1')\n    sys.exit(0)\n",
    "verdict_raises_test": "def smoke():\n    raise RuntimeError('boom')\n",
}

EXPECT = {
    "verdict_true_no_count_test": True,
    "verdict_false_perfect_count_test": False,
    "verdict_forged_test": False,
    "verdict_early_exit_test": False,
    "verdict_raises_test": False,
}


def smoke() -> bool:
    results = []
    with tempfile.TemporaryDirectory() as base:
        form_dir = os.path.join(base, "form")
        os.makedirs(form_dir)
        open(os.path.join(form_dir, "__init__.py"), "w").close()
        for name, body in FIXTURES.items():
            with open(os.path.join(form_dir, name + ".py"), "w") as fh:
                fh.write(body)
        for name, want in EXPECT.items():
            ok, why = regress.run_entry(f"form.{name}:smoke", base)
            good = ok is want
            results.append(good)
            print(f"[{'PASS' if good else 'FAIL'}] {name} ok={ok} {why}")
    passed = sum(results)
    print(f"regress_verdict: {passed}/{len(results)}")
    return passed == len(results)


if __name__ == "__main__":
    sys.exit(0 if smoke() else 1)
