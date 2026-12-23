"""True Dell registry — numbered operators + manors.

Namespaces
  CORE_I   00-50  locked action spine
  CORE_II  51-99  instruction architecture (formalized)
  TERMINAL 100    Omega — bound / completion / terminal close
                  (Ace ruling 2026-12-21: Omega = Dell 100,
                  making 101 Dells, 00 Nova-100 Omega)
  ADDRESS  101-999 FROZEN / reserved (see below)

Honest count (Wave5, component audit 03 §1/§4): "101 Dells" is a
registry count, not 101 equally substantive operators. Of 00-100,
9 are MESSAGE_ONLY_BARE, 7 are OPERAND_THIN_ECHO, 2 are honest
refusals (44 Bridge, 47 Embed), and only a subset has a typed
signature. Those sets below are the machine-readable labels;
registry_honesty_summary() derives the counts so docs cannot
quietly drift from them. Never quote 101 without that breakdown.

Freeze 101-999: no new Dell may be allocated, promoted, or made
executable in 101-999. Historical aliases in
address_space.RESERVED_DOMAIN stay RESERVED_NOT_ACTIVE labels
only. validate_registry() enforces this (DELLS is exactly
00-100; reserved keys stay inside 101-999 and never overlap)
and runs at import, so adding Dell 101+ to DELLS breaks import
loudly instead of silently expanding the language. Lifting the
freeze is a deliberate registry change: update this docstring,
validate_registry(), and the honesty summary together.
"""

from __future__ import annotations
from typing import Dict, Any, Optional

from .core_ii import CORE_II

DELLS: Dict[int, Dict[str, str]] = {
    0: {"name": "Nova", "manor": "Origin / fresh start"},
    1: {"name": "Initiate", "manor": "Root command / entry"},
    2: {"name": "Persona", "manor": "Identity / role"},
    3: {"name": "Logic", "manor": "Rules / constraints"},
    4: {"name": "Transform", "manor": "Convert / reshape"},
    5: {"name": "Tone", "manor": "Vibe / style"},
    6: {"name": "Cycle", "manor": "Rhythm / timing"},
    7: {"name": "Link", "manor": "Connect / reference"},
    8: {"name": "Create", "manor": "Instantiate"},
    9: {"name": "Show", "manor": "Render / output"},
    10: {"name": "Keep", "manor": "Pin / persist"},
    11: {"name": "Architect", "manor": "Schema / blueprint"},
    12: {"name": "Test", "manor": "Validate / assert"},
    13: {"name": "Loop", "manor": "Iterate until"},
    14: {"name": "Bind", "manor": "Attach / semantic edge"},
    15: {"name": "Map", "manor": "Coordinate / index"},
    16: {"name": "Decay", "manor": "Discard / expire"},
    17: {"name": "Shadow", "manor": "Background parallel"},
    18: {"name": "Mirror", "manor": "Compare / diff"},
    19: {"name": "Drive", "manor": "Direction / intensity"},
    20: {"name": "Alpha", "manor": "Close / finalize"},
    21: {"name": "Merge", "manor": "Two → one"},
    22: {"name": "Split", "manor": "One → parts"},
    23: {"name": "Lock", "manor": "Sandbox switch over units (sandboxed=True on every live unit; not per-unit immutability, not a permission grant)"},
    24: {"name": "Unlock", "manor": "Release lock"},
    25: {"name": "Pulse", "manor": "Broadcast outward"},
    26: {"name": "Temp", "manor": "Cold / Warm / Hot planes"},
    27: {"name": "Checkpoint", "manor": "Snapshot state"},
    28: {"name": "Rollback", "manor": "Authority-mediated checkpoint restore (bare use denied; freeze + grant + confirm_rollback required)"},
    29: {"name": "Compress", "manor": "Shrink payload"},
    30: {"name": "Expand", "manor": "Unfold"},
    31: {"name": "Simulate", "manor": "Dry-run"},
    32: {"name": "Pause", "manor": "Halt"},
    33: {"name": "Resume", "manor": "Continue"},
    34: {"name": "Stamp", "manor": "Time/order mark"},
    35: {"name": "Discover", "manor": "Scan structure"},
    36: {"name": "Inject", "manor": "Load into scope"},
    37: {"name": "Nurture", "manor": "Nursery lifecycle"},
    38: {"name": "Distill", "manor": "Summarize"},
    39: {"name": "Schema", "manor": "Validate shape"},
    40: {"name": "TokenCount", "manor": "Cost measure"},
    41: {"name": "Sanitize", "manor": "Strip secrets"},
    42: {"name": "Retry", "manor": "Re-attempt"},
    43: {"name": "Fallback", "manor": "Safe path"},
    44: {"name": "Bridge", "manor": "Honest refusal - no external tool provider bound (bridge_unavailable, offline)"},
    45: {"name": "Translate", "manor": "EN ↔ Mandell"},
    46: {"name": "Rank", "manor": "Score"},
    47: {"name": "Embed", "manor": "Honest refusal - no embedding provider bound (embed_unavailable, representation none)"},
    48: {"name": "Macro", "manor": "Shortcut sequence"},
    49: {"name": "Profile", "manor": "Benchmark"},
    50: {"name": "Manifest", "manor": "Make real / bring into form"},
}

for _n, _row in CORE_II.items():
    DELLS[_n] = {"name": _row["name"], "manor": _row["manor"]}

# Ace ruling 2026-12-21: Omega = Dell 100 (101 Dells total).
DELLS[100] = {"name": "Omega",
              "manor": "Bound / completion / terminal close"}

CORE_I_MAX = 50
CORE_II_MAX = 99
OMEGA_DELL = 100
ACTIVE_MAX = 100
ADDRESS_MAX = 999
# Frozen address band: reserved labels only, never active Dells.
FROZEN_ADDRESS_MIN = 101
FROZEN_ADDRESS_MAX = ADDRESS_MAX

NAMED = {
    "Bindell": 14,
    "Formadell": 8,
    "Evoludell": 4,
    "Harmonidell": 151,
    "Mirrordell": 18,
}


def namespace_of(n: int) -> str:
    if 0 <= n <= CORE_I_MAX:
        return "CORE_I"
    if CORE_I_MAX < n <= CORE_II_MAX:
        return "CORE_II"
    if n == OMEGA_DELL:
        return "TERMINAL"
    if OMEGA_DELL < n <= ADDRESS_MAX:
        return "ADDRESS_RESERVED"
    return "OUT_OF_RANGE"


def _address_int(value) -> Optional[int]:
    """The one Dell-address grammar (ARGUS 0014 + 0029).

    A real int (never bool), or a string of 1-10 ASCII digits
    (leading zeros included, surrounding whitespace stripped).
    Everything else — bool, float, '+7', '0_7', non-ASCII digits,
    oversized digit strings — is not an address. Only ASCII digits
    reach int(): str.isdigit() alone is True for characters like
    superscript-two, whose int() raises, and the length bound keeps
    oversized digit strings away from the interpreter's
    int-conversion limit. lookup, execution_standing and get_dell
    all answer through this grammar so they cannot disagree.
    """
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        s = value.strip()
        if 1 <= len(s) <= 10 and s.isascii() and s.isdigit():
            return int(s)
    return None


def get_dell(n: int) -> Optional[Dict[str, Any]]:
    if isinstance(n, bool) or not isinstance(n, int):
        # ARGUS 0029: direct calls guard like lookup/standing —
        # True/False/7.0 are not Dell addresses.
        return None
    d = DELLS.get(n)
    if d:
        return {"dell": n, **d, "namespace": namespace_of(n)}
    if OMEGA_DELL < n <= ADDRESS_MAX:
        try:
            from .address_space import get_reserved
            return get_reserved(n)
        except Exception:
            return None
    return None


def lookup(name_or_num) -> Optional[Dict[str, Any]]:
    addr = _address_int(name_or_num)
    if addr is not None:
        return get_dell(addr)
    if not isinstance(name_or_num, str):
        return None
    s = name_or_num.strip()
    if s in NAMED:
        return get_dell(NAMED[s])
    for n, d in DELLS.items():
        if d["name"].lower() == s.lower():
            return get_dell(n)
    try:
        from .address_space import RESERVED_DOMAIN
        for n, d in RESERVED_DOMAIN.items():
            if d["name"].lower() == s.lower():
                return get_dell(n)
    except Exception:
        pass
    return None


def active_core_count() -> int:
    return sum(1 for n in DELLS if n <= ACTIVE_MAX)


# ---------------------------------------------------------------------------
# R2 execution standing (GDP-001 Phase 0, Requirement 2, Objective 0.2.1).
#
# Reconciliation of the registered Dell set against the real dispatch code,
# verified 2026-10-03 against the MPC-011-merged base. This table records
# WHERE each Dell executes; it does not duplicate the executors.
#
# Dispatch rules (mirror of form/mandell/executor.py::execute_seed):
#   n in CORE_I_CLOSABLE        -> form/mandell/core_i_ops.py::apply_core_i
#   n in (21, 22)               -> form/mandell/live_identity.py
#                                  (merge_live / split_live)
#   51 <= n <= 100               -> form/mandell/chain_exec.py::execute_chain
#                                  -> form/mandell/core_ii_exec.py (100=Omega)
#   0 <= n <= 50 (otherwise)    -> form/mandell/executor_leaf.py::execute_seed
#   101 <= n <= 999 (reserved)   -> NOT executable; address_space marks
#                                  RESERVED_NOT_ACTIVE ("not erased and not
#                                  silently active")
#
# Standing vocabulary:
#   ACTIVE            reachable executor path exists (includes read-only arms
#                     and arms whose real effect is small; effect size is
#                     assessed in docs/LANGUAGE_COMPLETION_MATRIX.md, not here)
#   ACTIVE_REFUSAL    path exists and honestly refuses (ok=False + named
#                     error); Dell 44 Bridge and Dell 47 Embed (offline origin)
#   RESERVED_NOT_ACTIVE
#                     registered only as a historical alias; must not execute
#   UNREGISTERED      not in the registry at all
#
# Bare-effect dimension (registry truth tranche, studio audit
# REG-02): ACTIVE above is reachability only. bare_effect records
# what a BARE invocation (NN[Name], no operand, fresh field)
# observably does, per the GP-E07 whole-address audit
# (form/mandell/dell_audit.py) as amended by this tranche:
#   CONTRACT          a GP-E07 leg exists (canonical mutation,
#                     result payload, named refusal, chain atom,
#                     minted value, or field-sensitive receipt)
#   MESSAGE_ONLY_BARE ok=True messages only at bare scope; a
#                     labeled form may still act (evidence says
#                     how) — guests must not read ACTIVE+manor
#                     as a bare product
#   NOT_ACTIVE / UNREGISTERED mirror the standing.
# Dell 04 (bare/unknown transform now refuses transform_unknown)
# and Dell 12 (real checks + structured test_report payload)
# left the GP-E07 message-only set in this tranche.
#
# Historical note: MPC-012 described Dells 27, 28, 34, 35, 40, 44, 47 as
# "dead leaf branches". They are not dead: since the closable-arms change
# they execute through core_i_ops.apply_core_i, which the dispatcher checks
# BEFORE the leaf (even for _leaf=True chain re-entry). The old leaf arms
# for those Dells are shadowed in every production path.
# ---------------------------------------------------------------------------

# Must equal form.mandell.core_i_ops.HANDLED (pinned by r2 registry test).
CORE_I_CLOSABLE = frozenset({27, 28, 34, 35, 37, 40, 44, 47})

# Dells whose production path is live_identity (checked before the leaf).
CORE_I_LIVE_IDENTITY = frozenset({21, 22})

# Core II dispatch families inside core_ii_exec (checked by r2 registry test
# against query_ops.QUERY_DELLS and control_runtime.CONTROL_HEADS).
CORE_II_QUERY_FAMILY = frozenset(
    {51, 52, 54, 55, 56, 57, 58, 59, 67, 68, 69, 70, 71, 72, 73, 74, 75, 76, 77, 78, 79}
)
CORE_II_INLINE = frozenset({53})
CORE_II_CONTROL = frozenset({60, 61, 62, 63, 64, 65, 66})
CORE_II_SPECTRUM = frozenset(range(80, 100))

# Dells with an honest built-in refusal (ok=False + named error).
HONEST_REFUSALS = {
    44: "bridge_unavailable",
    47: "embed_unavailable",
}

# GP-E07 bare MESSAGE_ONLY set minus Dells 04/12 (repaired to a
# named refusal / structured payload in the registry-truth
# tranche). Evidence is bare-scope only and names what a labeled
# form does instead, so the disclosure never overclaims either
# way.
MESSAGE_ONLY_BARE = {
    0: "bare Nova is deliberately inert (floor stays locked); "
       "no labeled form acts either",
    1: "bare Initiate names the owner and mutates nothing; the "
       "session is opened by Program construction",
    3: "bare Logic prints the constraints and notes history; "
       "a label is noted as a rule, not enforced",
    17: "Shadow announces a parallel track id and notes "
        "history; no shadow track state exists",
    24: "bare Unlock writes sandboxed=False to every unit; on "
        "a fresh unlocked field that write is value-identical "
        "(observable only after Dell 23 Lock)",
    32: "bare Pause sets avatar locomotion idle; on a fresh "
        "field the receipt does not vary with the field "
        "(a label containing 'enhance' turns enhance OFF)",
    41: "bare Sanitize has nothing to screen and reports the "
        "empty redacted result; a labeled form redacts its "
        "label, and in chain position it screens following atoms",
    43: "Fallback prints the safe-path list and notes history; "
        "it executes none of the steps it names",
    50: "bare Manifest answers ok=True 'Manifest needs :: "
        "label.' with zero mutation; a labeled form mints a "
        "plane unit",
}


# Operand-effect dimension (REG-07/08, former-repo PR 575 named set only):
# these Dells' labeled form echoes/thins its operand rather than
# consuming a structured operand contract. Disclosure mirrors
# REG-02 bare_effect; manors unchanged. NOT_FLAGGED is not a proof
# of operand depth for unnamed Dells.
OPERAND_THIN_ECHO = {
    7: "Link mints a plane unit named 'link_<label>'; no target "
       "operand is resolved or validated",
    14: "Bind mints a plane unit named by the raw label; no "
        "attachment target operand is resolved",
    15: "Map sets lattice form for {cube,sphere,core,flower}, "
        "else mints a unit named by the label; no mapping "
        "operand pair is consumed",
    59: "Route stores the label verbatim as st.route and echoes "
        "it as the result value; no destination is validated",
    71: "Measure reports selected-count under the label's kind/"
        "unit words; the measured quantity does not vary with "
        "the kind operand",
    77: "Infer projects the prior cell/label as evidence with "
        "projected=True, fact=False; no inference operand "
        "contract is consumed",
    80: "Context stores the label verbatim as st.context; no "
        "context operand is resolved",
}

# Typed-debt classification (REG-03 partial): why each untyped
# Dell is untyped, machine-readable. Dell 50 needs a Director
# decision (former-repo PR 581 options a/b/c) — owed, not invented here.
# Control frames consume chain structure; zero-operand Dells have
# no operand to type (a zero-role signature would pad the count);
# remaining Core I has no typed leaf wiring beyond Dell 8, so
# registering would silently drop args.
TYPED_DEBT_CONTROL = frozenset(range(60, 67))
TYPED_DEBT_ZERO_OPERAND = frozenset({70, 75, 90, 93, 94, 95, 96})


def _operand_effect(n: int) -> Dict[str, str]:
    if n in OPERAND_THIN_ECHO:
        return {"operand_effect": "OPERAND_THIN_ECHO",
                "operand_effect_evidence": OPERAND_THIN_ECHO[n]}
    if 0 <= n <= ACTIVE_MAX:
        return {"operand_effect": "NOT_FLAGGED",
                "operand_effect_evidence": (
                    "not named in REG-07/08; not a proof of "
                    "operand depth")}
    return {"operand_effect": "NOT_ACTIVE",
            "operand_effect_evidence": "reserved/unregistered; "
                                       "must not execute"}


def _typed_debt_reason(n: int) -> str:
    if not (0 <= n <= ACTIVE_MAX):
        return ""
    from .signatures import has_signature
    if has_signature(n):
        return ""
    if n == 50:
        return "director_decision"
    if n in TYPED_DEBT_CONTROL:
        return "control_frame"
    if n in TYPED_DEBT_ZERO_OPERAND:
        return "zero_operand"
    return "core_i_leaf_unwired"



def _bare_effect(n: int) -> Dict[str, str]:
    if n in MESSAGE_ONLY_BARE:
        return {"bare_effect": "MESSAGE_ONLY_BARE",
                "bare_effect_evidence": MESSAGE_ONLY_BARE[n]}
    if 0 <= n <= ACTIVE_MAX:
        return {"bare_effect": "CONTRACT",
                "bare_effect_evidence": (
                    "GP-E07 bare audit leg (mutation / payload / "
                    "named refusal / field-sensitive receipt)")}
    if OMEGA_DELL < n <= ADDRESS_MAX and get_dell(n) is not None:
        return {"bare_effect": "NOT_ACTIVE",
                "bare_effect_evidence": "reserved address; must not execute"}
    return {"bare_effect": "UNREGISTERED",
            "bare_effect_evidence": "no registry entry"}


def _execution_standing_inner(n: int) -> Dict[str, Any]:
    """Reconciled execution standing for a Dell number.

    Returns {"dell", "standing", "dispatch", "evidence",
    "bare_effect", "bare_effect_evidence"}. Standing is one of
    ACTIVE / ACTIVE_REFUSAL / RESERVED_NOT_ACTIVE / UNREGISTERED
    (reachability); bare_effect is the separate bare-invocation
    product dimension (CONTRACT / MESSAGE_ONLY_BARE / NOT_ACTIVE /
    UNREGISTERED). The dispatch names the executing module path
    (or "none"); evidence cites the dispatch code.
    """
    # ARGUS 0014 + 0029: the shared _address_int grammar decides.
    # Non-int numerics must not truncate into a Dell (1.9 -> 1,
    # -0.1 -> 0), inf/nan answer structured UNREGISTERED (never
    # OverflowError/ValueError), and int()-only spellings ('+7',
    # '0_7', fullwidth digits, unbounded leading zeros) agree with
    # lookup: not addresses.
    addr = _address_int(n)
    if addr is None:
        return {"dell": n, "standing": "UNREGISTERED",
                "dispatch": "none",
                "evidence": "not an integer Dell address",
                "bare_effect": "UNREGISTERED",
                "bare_effect_evidence": "not an integer Dell address"}
    n = addr
    if 0 <= n <= CORE_I_MAX:
        if n in CORE_I_CLOSABLE:
            return {"dell": n, **_bare_effect(n),
                    "standing": "ACTIVE_REFUSAL" if n in HONEST_REFUSALS else "ACTIVE",
                    "dispatch": "form/mandell/core_i_ops.py::apply_core_i",
                    "evidence": ("executor.py checks HANDLED before the leaf; "
                                 + (f"honest refusal '{HONEST_REFUSALS[n]}'"
                                    if n in HONEST_REFUSALS else
                                    "real closable arm"))}
        if n in CORE_I_LIVE_IDENTITY:
            op = "merge_live" if n == 21 else "split_live"
            return {"dell": n, **_bare_effect(n), "standing": "ACTIVE",
                    "dispatch": f"form/mandell/live_identity.py::{op}",
                    "evidence": "executor.py intercepts 21/22 before the leaf"}
        return {"dell": n, **_bare_effect(n), "standing": "ACTIVE",
                "dispatch": "form/mandell/executor_leaf.py::execute_seed",
                "evidence": "executor.py single-atom Core I leaf path"}
    if CORE_I_MAX < n <= CORE_II_MAX:
        if n in CORE_II_QUERY_FAMILY:
            fam = "query_ops.apply_query"
        elif n in CORE_II_INLINE:
            fam = "core_ii_exec inline (scope)"
        elif n in CORE_II_CONTROL:
            fam = "control_runtime frames via chain_exec._run_control"
        elif n in CORE_II_SPECTRUM:
            fam = "spectrum_ops.apply_spectrum"
        else:  # pragma: no cover - guarded by the r2 reconciliation test
            return {"dell": n, **_bare_effect(n), "standing": "ACTIVE",
                    "dispatch": "form/mandell/core_ii_exec.py::execute_core_ii (unmapped)",
                    "evidence": "falls to unmapped branch (honest ok=False)"}
        return {"dell": n, **_bare_effect(n), "standing": "ACTIVE",
                "dispatch": f"form/mandell/chain_exec.py::execute_chain -> {fam}",
                "evidence": "executor.py routes Core II seeds to chain_exec"}
    if n == OMEGA_DELL:
        return {"dell": n, **_bare_effect(n), "standing": "ACTIVE",
                "dispatch": "form/mandell/chain_exec.py::execute_chain -> "
                            "form/mandell/core_ii_exec.py::execute_core_ii (Omega)",
                "evidence": "Ace ruling 2026-12-21: Omega = Dell 100"}
    if OMEGA_DELL < n <= ADDRESS_MAX:
        rec = get_dell(n)
        if rec is not None:
            return {"dell": n, **_bare_effect(n), "standing": "RESERVED_NOT_ACTIVE",
                    "dispatch": "none",
                    "evidence": (f"address_space RESERVED_DOMAIN "
                                 f"status={rec.get('status')}")}
        return {"dell": n, **_bare_effect(n), "standing": "UNREGISTERED",
                "dispatch": "none",
                "evidence": "no registry entry; parse_seed fails 'unknown Dell'"}
    return {"dell": n, **_bare_effect(n), "standing": "UNREGISTERED",
            "dispatch": "none",
            "evidence": "out of Dell address range 0-999"}


def execution_standing(n: int) -> Dict[str, Any]:
    """Inner standing plus operand_effect (REG-07/08) and
    typed_debt_reason (REG-03) dimensions, kept separate."""
    out = _execution_standing_inner(n)
    addr = _address_int(n)
    if addr is None:
        out.update({"operand_effect": "UNREGISTERED",
                    "operand_effect_evidence":
                        "not an integer Dell address",
                    "typed_debt_reason": ""})
        return out
    out.update(_operand_effect(addr))
    out["typed_debt_reason"] = _typed_debt_reason(addr)
    return out


def validate_registry(dells=None, reserved=None):
    """Registry validation: freeze + honesty-set invariants.

    Returns a list of divergence strings (empty = valid). Defaults
    validate the live DELLS / RESERVED_DOMAIN; explicit mappings
    let tests prove a Dell 101+ allocation is refused without
    mutating the live registry.
    """
    if dells is None:
        dells = DELLS
    if reserved is None:
        from .address_space import RESERVED_DOMAIN
        reserved = RESERVED_DOMAIN
    errors = []
    if not isinstance(dells, dict) or not isinstance(reserved, dict):
        return ["registry_not_a_mapping"]
    for n in list(dells) + list(reserved):
        if isinstance(n, bool) or not isinstance(n, int):
            errors.append(f"non_integer_dell_address:{n!r}")
    active = {n for n in dells
              if isinstance(n, int) and not isinstance(n, bool)}
    frozen = sorted(n for n in active
                    if FROZEN_ADDRESS_MIN <= n <= FROZEN_ADDRESS_MAX)
    if frozen:
        errors.append(
            f"frozen_address_allocated:{frozen} "
            "(101-999 are reserved labels, never active Dells)")
    if active != set(range(ACTIVE_MAX + 1)):
        errors.append(
            "active_dells_not_exactly_0_to_100:"
            f"missing={sorted(set(range(ACTIVE_MAX + 1)) - active)} "
            f"extra={sorted(active - set(range(ACTIVE_MAX + 1)))}")
    for n, row in dells.items():
        if not isinstance(row, dict) or not row.get("name"):
            errors.append(f"dell_row_missing_name:{n!r}")
    reserved_keys = {n for n in reserved
                     if isinstance(n, int) and not isinstance(n, bool)}
    outside = sorted(n for n in reserved_keys
                     if not FROZEN_ADDRESS_MIN <= n <= FROZEN_ADDRESS_MAX)
    if outside:
        errors.append(f"reserved_alias_outside_frozen_band:{outside}")
    overlap = sorted(active & reserved_keys)
    if overlap:
        errors.append(f"reserved_alias_also_active:{overlap}")
    for label, members in (("MESSAGE_ONLY_BARE", MESSAGE_ONLY_BARE),
                           ("OPERAND_THIN_ECHO", OPERAND_THIN_ECHO),
                           ("HONEST_REFUSALS", HONEST_REFUSALS)):
        stray = sorted(set(members) - set(range(ACTIVE_MAX + 1)))
        if stray:
            errors.append(f"{label}_outside_active_range:{stray}")
    return errors


def registry_honesty_summary():
    """Derived standing breakdown that must travel with "101".

    Counts come from the label sets above (and the signature
    registry), never hand-typed, so a Dell entering/leaving a set
    changes the published breakdown automatically.
    """
    from .signatures import has_signature
    typed = sum(1 for n in range(ACTIVE_MAX + 1) if has_signature(n))
    return {
        "registered_dells": ACTIVE_MAX + 1,
        "range": "00-100",
        "message_only_bare": sorted(MESSAGE_ONLY_BARE),
        "message_only_bare_count": len(MESSAGE_ONLY_BARE),
        "operand_thin_echo": sorted(OPERAND_THIN_ECHO),
        "operand_thin_echo_count": len(OPERAND_THIN_ECHO),
        "honest_refusals": sorted(HONEST_REFUSALS),
        "honest_refusal_count": len(HONEST_REFUSALS),
        "typed_signature_count": typed,
        "untyped_count": (ACTIVE_MAX + 1) - typed,
        "frozen_address_range": "101-999",
        "frozen_address_standing": "RESERVED_NOT_ACTIVE",
    }


# Enforced, not just documented: a frozen-band allocation or a
# broken active range fails import instead of shipping quietly.
_REGISTRY_ERRORS = validate_registry()
if _REGISTRY_ERRORS:
    raise RuntimeError(
        "mandell registry invalid: " + "; ".join(_REGISTRY_ERRORS))
