"""Typed Operator Argument Model (TOAM-I).

Minimal typed signatures for Dell operations with established runtime behavior.

LAW: Signatures derived from ACTUAL executable code, not from Dell names.
UNKNOWN stays UNKNOWN. Do not signature Dells without established contracts.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class Role:
    """A semantic role in an operator signature."""
    name: str
    type: str = "string"  # "string" | "integer" | "boolean" | "enum" | "unknown"
    required: bool = False
    description: str = ""
    # For enum types, the allowed values if established
    values: Optional[List[str]] = None
    # Delimiter this role's value must not contain. For
    # two-role forms whose handler partitions the lowered lab
    # on the first delimiter (and does not read roles), a
    # delimiter in the first role would silently retarget the
    # operation; validate() refuses it before any mutation
    # instead of lowering it (registry typed-debt tranche 2).
    forbid: str = ""


@dataclass
class OperatorSignature:
    """Typed signature for a Dell operation."""
    dell: int
    name: str
    roles: List[Role] = field(default_factory=list)
    # Source of this signature: code reference, not name inference
    derived_from: str = ""
    # What happens on success (from code)
    output: str = ""
    # Known failure modes (from code), UNKNOWN if not established
    failures: str = "UNKNOWN"

    def required_roles(self) -> List[Role]:
        return [r for r in self.roles if r.required]

    def optional_roles(self) -> List[Role]:
        return [r for r in self.roles if not r.required]

    def validate(self, args: Dict[str, str]) -> List[str]:
        """Validate arguments against signature. Returns list of errors."""
        errors = []
        role_names = {r.name for r in self.roles}
        # Missing required
        for r in self.required_roles():
            if r.name not in args:
                errors.append(f"MISSING_REQUIRED: {r.name}")
        # Unknown roles
        for k in args:
            if k not in role_names:
                errors.append(f"UNKNOWN_ROLE: {k}")
        # Enum membership: a role declaring values (type "enum")
        # accepts exactly those values — anything else is
        # refused here, before any mutation (D1 reconciliation
        # R4, Director ruling: the accepted set derives from
        # the canonical enum; no silent substitution).
        for r in self.roles:
            if r.type == "enum" and r.values and r.name in args:
                if args[r.name] not in r.values:
                    errors.append(
                        f"INVALID_VALUE: {r.name}={args[r.name]} "
                        f"not in {r.values}")
        # Delimiter-bearing first roles: refused, never lowered
        # into a retargeted operation (see Role.forbid).
        for r in self.roles:
            if r.forbid and r.name in args and r.forbid in args[r.name]:
                errors.append(
                    f"INVALID_VALUE: {r.name} must not contain "
                    f"{r.forbid!r} (delimiter would retarget "
                    f"the operation)")
            # An empty/whitespace-only first role would be
            # stripped by the handler into its legacy coercion
            # ('target'/'def'/'alias'/'compose') or a malformed
            # refusal; the typed contract names its operand, so
            # refuse it here instead (checker note, tranche 2).
            if r.forbid and r.name in args \
                    and not args[r.name].strip():
                errors.append(
                    f"INVALID_VALUE: {r.name} must not be empty")
        # Duplicate roles (can't happen in dict, but check for safety)
        return errors


# Registry of signatures with ESTABLISHED runtime behavior.
# Derived from form/mandell/executor_leaf.py, NOT from Dell names.
_SIGNATURES: Dict[int, OperatorSignature] = {}


def _register(sig: OperatorSignature) -> None:
    _SIGNATURES[sig.dell] = sig


# Dell 8 (Create) — derived from executor_leaf.py:place_idea
# def place_idea(name: str, skin: Skin = Skin.CUBE) -> None:
#     uid = unique_unit_id(units, name)  # canonical slug + dedup
#     program.place(uid, name.replace("_", " "), words=name, skin=skin)
# slug rules live in form/idea_create.py (slug_id: lowercase,
# non-alnum runs -> "_", 40-char cap, fallback "idea";
# unique_unit_id suffixes _1, _2, ... on collision).
# Skin role values derive from the canonical Skin enum
# (form/dell_matrix/plane.py) — the enum has NO UNKNOWN
# member; the accepted set is exactly its member names
# (D1 reconciliation R4, Director ruling).
from form.dell_matrix.plane import Skin as _Skin  # noqa: E402

_register(OperatorSignature(
    dell=8,
    name="Create",
    roles=[
        Role(name="name", type="string", required=True,
             description="Name of the idea to create"),
        Role(name="skin", type="enum", required=False,
             description="Visual skin for the idea",
             values=[s.name for s in _Skin]),
    ],
    derived_from="form/mandell/executor_leaf.py:execute_seed (n==8) via place_idea",
    output="Creates a plane unit: id = canonical slug of the "
           "name (form/idea_create.slug_id), collision-deduped "
           "(_1, _2, ...) — an existing unit is never "
           "overwritten; label = name with '_' -> ' ', "
           "words = the name as passed. A typed skin is "
           "resolved against the canonical Skin enum and "
           "passed to place_idea, so the unit carries the "
           "requested skin; the untyped label path defaults "
           "to Skin.CUBE.",
    failures="ARGUMENT_CONFLICT (typed name vs a differing "
             "legacy label); MISSING_REQUIRED: name; "
             "UNKNOWN_ROLE; INVALID_VALUE: skin=<value> not "
             "in the canonical Skin enum names — refused by "
             "validate() BEFORE any mutation, with no silent "
             "CUBE substitution (D1 reconciliation R4).",
))


# Dell 84 (Copy) — derived from spectrum_ops.py:apply_spectrum (n==84)
#   src = lab or (st.selected[0] if st.selected else "object")
#   dest = f"copy_{src}"  # DERIVED, not caller-controlled
#   st.store[dest] = copy.deepcopy(st.store.get(src, src))
_register(OperatorSignature(
    dell=84,
    name="Copy",
    roles=[
        Role(name="source", type="string", required=False,
             description="Source key to copy (falls back to selected[0]; T30: no stated source and empty selection refuses operand_unspecified)"),
    ],
    derived_from="form/mandell/spectrum_ops.py:apply_spectrum (n==84)",
    output="Creates st.store['copy_'+src] as deepcopy of source; original intact",
    failures="operand_unspecified (T30: bare Copy with empty selection — no invented 'object'); a stated missing src copies the string itself",
))
# NOTE: destination is runtime-derived as "copy_{src}", NOT a caller argument.
# Signature must NOT claim caller-controlled destination.

# Dell 85 (Move) — derived from spectrum_ops.py:apply_spectrum (n==85)
#   src, _, dest = lab.partition(">")
#   if not src or not dest: ok=False, err="malformed_move"
#   elif src not in st.store: ok=False, err="move_missing"
#   elif dest != src: st.store[dest] = st.store.pop(src)
_register(OperatorSignature(
    dell=85,
    name="Move",
    roles=[
        Role(name="source", type="string", required=True,
             description="Source key to move"),
        Role(name="destination", type="string", required=True,
             description="Destination key"),
    ],
    derived_from="form/mandell/spectrum_ops.py:apply_spectrum (n==85)",
    output="Moves st.store[src] to st.store[dest]; identity preserved",
    failures="malformed_move (missing src/dest), move_missing (src not in store), "
             "ambiguous_move (legacy label only: two or more existing keys are valid "
             "splits — refuses before mutation; typed roles are lossless)",
))
# Existing encoding: lab = "source>destination"

# Dell 86 (Delete) — derived from spectrum_ops.py:apply_spectrum (n==86)
#   key = lab
#   if key in st.store: st.store.pop(key)
#   elif key in st.groups: st.groups.pop(key)
#   else: ok=False, err=f"delete_missing:{key or 'empty'}"
_register(OperatorSignature(
    dell=86,
    name="Delete",
    roles=[
        Role(name="key", type="string", required=True,
             description="Key to delete from store or groups"),
    ],
    derived_from="form/mandell/spectrum_ops.py:apply_spectrum (n==86)",
    output="Removes key from st.store or st.groups",
    failures="delete_missing:{key} (key not found); empty key "
             "reports delete_missing:empty",
))
# NOTE: No selected/default fallback in code. Key is required for typed invocation.

# Dell 87 (Replace) — derived from spectrum_ops.py:apply_spectrum (n==87)
#   old, _, new = lab.partition(">")
#   if old not in st.store: ok=False, err=f"replace_missing:{old}"
#   elif new and new != old and new in st.store:
#       ok=False, err=f"replace_occupied:{new}"  (zero mutation)
#   else: st.store[new or old] = st.store.pop(old)
_register(OperatorSignature(
    dell=87,
    name="Replace",
    roles=[
        Role(name="old", type="string", required=True,
             description="Existing key to replace"),
        Role(name="new", type="string", required=False,
             description="New key (if empty, uses old — legacy no-op fallback)"),
    ],
    derived_from="form/mandell/spectrum_ops.py:apply_spectrum (n==87)",
    output="Renames st.store[old] to st.store[new or old] (identity "
           "preserved); an occupied destination refuses with zero mutation",
    failures="replace_missing:{old} (old not in store), "
             "replace_occupied:{new} (destination occupied — refuses, "
             "zero mutation), ambiguous_replace (legacy label only: two or "
             "more existing keys are valid splits — refuses before mutation; "
             "typed roles are lossless)",
))
# NOTE: Empty new → uses old (st.store[old] = st.store.pop(old), effectively no-op).
# This is legacy fallback behavior, not meaningful optionality.

# Dell 88 (Patch) — derived from spectrum_ops.py:apply_spectrum (n==88)
#   key, _, val = lab.partition("=")
#   if key not in st.store: ok=False, err=f"patch_miss:{key}"
#   else: st.store[key] = val
_register(OperatorSignature(
    dell=88,
    name="Patch",
    roles=[
        Role(name="key", type="string", required=True,
             description="Key to patch"),
        Role(name="value", type="string", required=True,
             description="New value (may be empty string)"),
    ],
    derived_from="form/mandell/spectrum_ops.py:apply_spectrum (n==88)",
    output="Sets st.store[key] = value (partial targeted modification; "
           "update-only — an absent key fails, it is never created)",
    failures="patch_miss:{key} (key not in store), ambiguous_patch "
             "(legacy label only: two or more existing keys are valid splits "
             "— refuses before mutation; typed roles are lossless)",
))
# NOTE: Empty value is allowed (st.store[key] = ""). Value must be present
# in the partition but can be empty string.
# Existing encoding: lab = "key=value"


# Dell 55 (Set) — derived from query_ops.py:apply_query (n==55)
#   key, val = partition(lab, "="); st.store[key] = val
#   (creation AND update: an absent key is created)
# Registered by DAF-01 (Director order step 4): Set is a
# delimiter consumer like Patch, so its typed roles must be
# carried losslessly too — before this registration typed Set
# args were silently dropped by chain_exec's signature gate.
_register(OperatorSignature(
    dell=55,
    name="Set",
    roles=[
        Role(name="key", type="string", required=True,
             description="Store key to set (created if absent)"),
        Role(name="value", type="string", required=False,
             description="Value to store (may be empty string)"),
    ],
    derived_from="form/mandell/query_ops.py:apply_query (n==55)",
    output="Sets st.store[key] = value (create or overwrite). "
           "T30 (M-05): a legacy label with no '=' (bare or "
           "key-only Set) and an empty key (legacy '=v' or a "
           "typed empty key) refuse operand_unspecified with "
           "zero mutation — no invented '1', no invented "
           "\"value\" key; the legacy path strips key and "
           "value whitespace, while typed roles are stored "
           "losslessly (no strip); a typed call with key only "
           "stores '' (the stated key, empty value)",
    failures="operand_unspecified (missing key or value "
             "operand — refused before mutation); "
             "ambiguous_set (legacy label only: two or more "
             "existing keys are valid splits of the label — "
             "refuses before mutation; typed roles are lossless)",
))
# Existing encoding: lab = "key=value"

# Dell 51 (Select) — derived from query_ops.py:apply_query (n==51)
#   ids, scope_err = scope_universe(st, program)  # R1: scope-bound
#   st.selected = list(ids) if not lab else [i for i in ids if pred_fn(lab, i)]
#   st.last_result = result_cell(value=list(st.selected), ...)
_register(OperatorSignature(
    dell=51,
    name="Select",
    roles=[
        Role(name="predicate", type="string", required=False,
             description="Selection predicate (empty selects all)"),
    ],
    derived_from="form/mandell/query_ops.py:apply_query (n==51)",
    output="Sets st.selected to matching IDs; publishes to last_result. "
           "An empty match is a successful empty selection "
           "(matched=False, count=0) — predicate outcomes never fail. "
           "The universe is scope-bound (R1): the whole plane under "
           "scope 'plane', or the named group's membership under a "
           "group scope set by Dell 53. Select's one failure mode is "
           "a dangling/unknown scope state (scope_unknown refusal)",
    failures="scope_unknown:{scope} when the scope state names "
             "no supported scope (the only refusal; empty "
             "predicate selects all of the scoped universe)",
))
# Existing encoding: lab = predicate (or "" for all)

# Dell 52 (Filter) — derived from query_ops.py:apply_query (n==52)
#   before = list(st.selected)
#   st.selected = [i for i in before if pred_fn(lab, i)] if lab else list(before)
#   st.last_result = result_cell(..., source="filter", predicate=lab or "*")
# Registered by D1-TYPED-52-53 (Director wake review 2026-11-03):
# before this registration typed Filter args were silently
# dropped by chain_exec's signature gate — the predicate never
# reached the handler and the selection passed through
# un-narrowed under ok=True (same defect class DAF-01 repaired
# for Dell 55). The handler consumes the WHOLE label via the
# shared predicate engine and never re-splits it, so lowering
# is lossless and no roles transport is required.
_register(OperatorSignature(
    dell=52,
    name="Filter",
    roles=[
        Role(name="predicate", type="string", required=False,
             description="Filter predicate (empty keeps the whole selection)"),
    ],
    derived_from="form/mandell/query_ops.py:apply_query (n==52)",
    output="Sets st.selected to the subset of the current "
           "selection matching the predicate (shared predicate "
           "engine); publishes to last_result (source='filter'). "
           "An empty match is a successful empty narrowing "
           "(matched=False, count=0); an empty predicate is the "
           "identity filter",
    failures="None established at the handler (predicate "
             "outcomes never fail). Typed invocation adds the "
             "gate's refusals before mutation: UNKNOWN_ROLE, "
             "ARGUMENT_CONFLICT (typed predicate vs a differing "
             "legacy label)",
))
# Existing encoding: lab = predicate (or "" for identity)

# Dell 53 (Scope) — derived from core_ii_exec.py:execute_core_ii (n==53)
#   name = lab or "plane"
#   if name == "plane" or name in st.groups: st.scope = name
#   else: ok=False, err=f"scope_unknown:{name}"
# Registered by D1-TYPED-52-53 (Director wake review 2026-11-03):
# before this registration typed Scope args were silently
# dropped by the gate — 53[Scope](name="greens") executed as a
# bare Scope (scope stayed "plane", ok=True) and a typed Scope
# to a missing group silently succeeded instead of meeting the
# handler's fail-closed refusal. The handler consumes the
# WHOLE label as the scope name and never re-splits it, so
# lowering is lossless and no roles transport is required.
_register(OperatorSignature(
    dell=53,
    name="Scope",
    roles=[
        Role(name="name", type="string", required=False,
             description="Scope name: 'plane' or an existing group (empty = 'plane')"),
    ],
    derived_from="form/mandell/core_ii_exec.py:execute_core_ii (n==53)",
    output="Sets st.scope to the named scope. The scope is a "
           "real selection boundary for later atoms (R1): "
           "'plane' (or an empty name) is the whole plane; a "
           "group name restricts the universe to that group's "
           "membership",
    failures="scope_unknown:{name} — fail-closed (R1): a name "
             "that is neither 'plane' nor an existing group "
             "refuses BEFORE the scope changes. Typed "
             "invocation adds the gate's UNKNOWN_ROLE / "
             "ARGUMENT_CONFLICT refusals before mutation",
))
# Existing encoding: lab = scope name (or "" for "plane")

# Dell 54 (Query) — derived from query_ops.py:apply_query (n==54)
#   ids = list(st.selected)
#   hits = [i for i in ids if pred_fn(lab, i)] if lab else list(ids)
#   st.last_result = result_cell(value=hits, ...)
_register(OperatorSignature(
    dell=54,
    name="Query",
    roles=[
        Role(name="predicate", type="string", required=False,
             description="Query predicate (empty queries all selected)"),
    ],
    derived_from="form/mandell/query_ops.py:apply_query (n==54)",
    output="Publishes matching IDs to last_result; st.selected unchanged. "
           "The universe is the current selection only — never the "
           "plane. matched is a Boolean (bool of the hits; R2 "
           "standardization) — the IDs live in value, the quantity "
           "in count; confidence is 1.0 when hits exist, else 0.0",
    failures="None established (empty result is valid)",
))
# Existing encoding: lab = predicate (or "" for all)

# Dell 56 (Get) — derived from query_ops.py:apply_query (n==56)
#   key = lab or (list(st.store)[-1] if st.store else "")
#   if key not in st.store: matched=False, error="missing"
#   else: val = st.store[key]; publishes to last_result
_register(OperatorSignature(
    dell=56,
    name="Get",
    roles=[
        Role(name="key", type="string", required=True,
             description="Store key to retrieve"),
    ],
    derived_from="form/mandell/query_ops.py:apply_query (n==56)",
    output="Publishes st.store[key] to last_result; read-only. "
           "Three-state read: ok (matched=True), empty (stored "
           "\"\" — matched=False, error=\"empty\"), missing (key "
           "absent — matched=False, error=\"missing\"). The atom "
           "itself returns ok=True in all three states; the miss "
           "lives in the result cell",
    failures="missing (key not in store), empty (stored value is "
             "\"\"), both reported in the result cell with "
             "matched=False; no mutation",
))
# NOTE: The seed path falls back to the last inserted store key
# when lab is empty; the typed role stays required.
# Existing encoding: lab = key
# NOTE: Read-only. Never mutates store.

# Dell 58 (Match) — derived from query_ops.py:apply_query (n==58)
#   pat = lab.lower()
#   st.selected = [i for i in ids if pat in str(i).lower()] if pat else list(ids)
#   st.last_result = result_cell(value=list(st.selected), ...)
_register(OperatorSignature(
    dell=58,
    name="Match",
    roles=[
        Role(name="pattern", type="string", required=False,
             description="Substring pattern (empty matches all)"),
    ],
    derived_from="form/mandell/query_ops.py:apply_query (n==58)",
    output="Sets st.selected to pattern matches; publishes to "
           "last_result (matched is a Boolean, as Dell 54; the "
           "IDs live in value). "
           "DESTRUCTIVE narrowing: dropped ids leave the "
           "selection. The pattern test is the SHARED predicate "
           "engine (as Select/Query): case-insensitive substring "
           "OR underscore-prefix, so a spaced pattern "
           "('garden gate') matches the underscored id "
           "(unified by reconciliation R3)",
    failures="None established (empty result is valid)",
))
# Existing encoding: lab = pattern (or "" for all)


# Dell 57 (Compare) — derived from query_ops.py:apply_query (n==57)
#   head = lab.lower().split(":")[0].split(" ")[0]
#   expr = lab if head in (...) else ("eq:" + ...)
#   cmpd = eval_predicate(st, program, expr)
_register(OperatorSignature(
    dell=57,
    name="Compare",
    roles=[
        Role(name="expression", type="string", required=True,
             description="Predicate expression (e.g., 'eq: x 5')"),
    ],
    derived_from="form/mandell/query_ops.py:apply_query (n==57)",
    output="Publishes comparison result to last_result (value = "
           "the bool, plus a mode field: number / string / "
           "boolean / missing / type_mismatch). Operands resolve "
           "from literals, store keys (bare or store:), count "
           "(the selection size), selected, context, and "
           "last_result (the previous cell's matched)",
    failures="type_mismatch (incompatible operand types — the "
             "atom FAILS, ok=False); condition_extra_operand "
             "(more than two shorthand tokens — the atom FAILS, "
             "ok=False, R25/GP-E04); a missing operand is soft: "
             "the atom stays ok=True and the cell carries "
             "error=\"missing\"",
))
# Existing encoding: lab = expression

# Dell 67 (Any) — derived from query_ops.py:apply_query (n==67)
#   ids = list(st.selected)
#   hit = any(pred_fn(lab, i) for i in ids) if ids else False
_register(OperatorSignature(
    dell=67,
    name="Any",
    roles=[
        Role(name="predicate", type="string", required=False,
             description="Predicate (empty checks non-empty selection)"),
    ],
    derived_from="form/mandell/query_ops.py:apply_query (n==67)",
    output="Publishes boolean to last_result (value = matched = "
           "the hit; count = selection size). Read-only. T30 "
           "(M-14): on an empty selection Any refuses "
           "vacuous_verdict (UNKNOWN, never a verdict)",
    failures="vacuous_verdict (empty selection)",
))
# Existing encoding: lab = predicate (or "")

# Dell 68 (All) — derived from query_ops.py:apply_query (n==68)
#   hit = all(pred_fn(lab, i) for i in ids) if ids else True
_register(OperatorSignature(
    dell=68,
    name="All",
    roles=[
        Role(name="predicate", type="string", required=False,
             description="Predicate (empty checks all)"),
    ],
    derived_from="form/mandell/query_ops.py:apply_query (n==68)",
    output="Publishes boolean to last_result (value = matched = "
           "the hit; count = selection size). Read-only. T30 "
           "(M-14): on an empty selection All refuses "
           "vacuous_verdict (no vacuous truth stamp)",
    failures="vacuous_verdict (empty selection)",
))
# Existing encoding: lab = predicate (or "")

# Dell 69 (None) — derived from query_ops.py:apply_query (n==69)
#   hit = not any(pred_fn(lab, i) for i in ids)
_register(OperatorSignature(
    dell=69,
    name="None",
    roles=[
        Role(name="predicate", type="string", required=False,
             description="Predicate (empty checks empty selection)"),
    ],
    derived_from="form/mandell/query_ops.py:apply_query (n==69)",
    output="Publishes boolean to last_result (value = matched = "
           "the hit; count = selection size). Read-only. None is "
           "exactly not-Any on the same state (De Morgan pair "
           "with Dell 67); T30 (M-14): on an empty selection "
           "None refuses vacuous_verdict",
    failures="vacuous_verdict (empty selection)",
))
# Existing encoding: lab = predicate (or "")


# --- Registry-truth tranche (studio audit REG-03): 12 whole-label
# Core II signatures. Each handler consumes the WHOLE label and
# never re-splits it, so the single typed role lowers losslessly
# to that label (the 52/53 precedent); no roles transport is
# required and no delimiter can retarget the operation. Typed
# coverage 17 -> 29 of 100; the remaining 71 stay honestly
# untyped (typed args refuse UNSUPPORTED_ARGS, never dropped).

_register(OperatorSignature(
    dell=59, name="Route",
    roles=[Role(name="destination", type="string", required=False,
                description="Route destination (T30: empty refuses operand_unspecified unless flow-bound by :>)")],
    derived_from="form/mandell/query_ops.py:apply_query (n==59)",
    output="Sets st.route to the stated destination and "
           "publishes a matched route cell; T30 (M-05) a bare "
           "Route refuses operand_unspecified (no invented "
           "'primary'), while a flow-bound Route "
           "(59[Route] :> 70[Count]) takes its destination "
           "from the :> operator. In a "
           "Branch chain the 59 atom is consumed as the Else "
           "marker and never executes as Route",
    failures="operand_unspecified (bare Route, no stated or "
             "flow-bound destination). Typed invocation adds "
             "UNKNOWN_ROLE / ARGUMENT_CONFLICT refusals "
             "before mutation",
))

_register(OperatorSignature(
    dell=71, name="Measure",
    roles=[Role(name="label", type="string", required=False,
                description="'unit:kind' label (empty = count)")],
    derived_from="form/mandell/query_ops.py:apply_query (n==71)",
    output="Publishes a measure cell whose value is ALWAYS "
           "float(len(selected)) whatever the kind says — "
           "cardinality with a unit/kind label echo, never a "
           "property measurement",
    failures="None established (a bogus kind still reports "
             "cardinality). Typed gate refusals as Dell 59",
))

_register(OperatorSignature(
    dell=72, name="Limit",
    roles=[Role(name="bound", type="string", required=True,
                description="Stated bound: integer 0..64 or 'max' (64)")],
    derived_from="form/mandell/query_ops.py:apply_query (n==72)",
    output="Installs st.limit to the stated bound and publishes "
           "a matched limit cell; 'max' states 64; a float "
           "label truncates ('8.5' -> 8)",
    failures="limit_unspecified (bare legacy form manufactures "
             "no value, DD-44); invalid_limit (outside 0..64 or "
             "unparseable, st.limit unchanged); typed gate "
             "refusals as Dell 59",
))

_register(OperatorSignature(
    dell=73, name="Threshold",
    roles=[Role(name="expression", type="string", required=False,
                description="Predicate expression (T30: empty refuses operand_unspecified)")],
    derived_from="form/mandell/query_ops.py:apply_query (n==73)",
    output="Evaluates the predicate over the shared engine and "
           "publishes a threshold cell; a miss is matched=False "
           "in the cell while the atom stays ok=True; a plain "
           "number becomes 'gte:count N'; T30 (M-14) a bare "
           "Threshold refuses operand_unspecified (no "
           "invented 'gte:count 0' vacuous match)",
    failures="operand_unspecified (bare Threshold); "
             "condition_unparseable / condition_extra_operand "
             "(malformed or surplus-token forms refuse, atom "
             "fails); typed gate refusals as Dell 59",
))

_register(OperatorSignature(
    dell=76, name="Resolve",
    roles=[Role(name="target", type="string", required=True,
                description="Dell name or number to resolve")],
    derived_from="form/mandell/query_ops.py:apply_query (n==76)",
    output="Resolves the target against the active registry "
           "and publishes a resolve cell: hit = Dell name, "
           "matched=True, confidence 1.0",
    failures="Cell-level only (atom stays ok=True): "
             "error='missing' for unknown/reserved targets, "
             "error='target_required' for a bare legacy form; "
             "typed gate refusals as Dell 59",
))

_register(OperatorSignature(
    dell=77, name="Infer",
    roles=[Role(name="evidence", type="string", required=False,
                description="Evidence text; the conclusion is it verbatim")],
    derived_from="form/mandell/query_ops.py:apply_query (n==77)",
    output="Publishes a projected cell: matched=False, "
           "projected=True, fact=False on every call — Infer "
           "is never a fact; confidence inherits the previous "
           "cell, else 0.6 explicit / 0.0 bare",
    failures="None established. Typed gate refusals as Dell 59",
))

_register(OperatorSignature(
    dell=80, name="Context",
    roles=[Role(name="name", type="string", required=False,
                description="Context name (empty = current scope)")],
    derived_from="form/mandell/spectrum_ops.py:apply_spectrum (n==80)",
    output="Sets st.context (empty falls back to the scope "
           "name). Publishes NO result cell — last_result "
           "keeps the previous Dell's cell",
    failures="None established. Typed gate refusals as Dell 59",
))

_register(OperatorSignature(
    dell=82, name="Group",
    roles=[Role(name="name", type="string", required=False,
                description="Group name (T30: empty refuses operand_unspecified; a named group with empty selection is created EMPTY)")],
    derived_from="form/mandell/spectrum_ops.py:apply_spectrum (n==82)",
    output="Stores a snapshot copy of the current selection "
           "under the stated name; T30: a named Group with "
           "no selection creates that named EMPTY group "
           "(members never invented from all plane ids); "
           "re-grouping overwrites. Groups are the scopes "
           "Dell 53 binds. Publishes NO result cell",
    failures="operand_unspecified (bare unnamed Group). "
             "Typed gate refusals as Dell 59",
))

_register(OperatorSignature(
    dell=83, name="Ungroup",
    roles=[Role(name="name", type="string", required=False,
                description="Group to release (empty = last group)")],
    derived_from="form/mandell/spectrum_ops.py:apply_spectrum (n==83)",
    output="Pops the group; members land in the selection "
           "only when it is empty; ungrouping the active "
           "scope group leaves the scope dangling (Select "
           "refuses until reset). Publishes NO result cell",
    failures="ungroup_missing:{name} (named group absent, "
             "zero mutation); ungroup_missing:empty (bare "
             "with no groups); typed gate refusals as Dell 59",
))

_register(OperatorSignature(
    dell=89, name="Diff",
    roles=[Role(name="scope", type="string", required=False,
                description="Diff scope word (empty/'store' = store)")],
    derived_from="form/mandell/spectrum_ops.py:apply_spectrum (n==89)",
    output="Records st.last_diff: the change-set against the "
           "active transaction checkpoint or the pre-mutation "
           "baseline of the most recent writer; reading Diff "
           "never captures or clears a baseline. Publishes "
           "no last_result cell",
    failures="diff_scope_unknown:{word} (unmatched scope "
             "refuses, no last_diff written); baseline_missing "
             "recorded in last_diff when no baseline exists "
             "(changed=None, no change-set claimed); typed "
             "gate refusals as Dell 59",
))

_register(OperatorSignature(
    dell=91, name="Assert",
    roles=[Role(name="condition", type="string", required=False,
                description="Condition (empty = 'true')")],
    derived_from="form/mandell/spectrum_ops.py:apply_spectrum (n==91)",
    output="Evaluates the condition via the shared control "
           "runtime and records st.last_assert PASS/FAIL. "
           "Advisory verdict (M-04 ruling C): FAIL does not "
           "halt the chain; '>' successors still run. "
           "Publishes no last_result cell",
    failures="assert_fail (condition false — atom fails and "
             "marks an open transaction frame failed; "
             "successors still run); "
             "condition_unparseable and sibling engine errors "
             "refuse with no verdict stamp; typed gate "
             "refusals as Dell 59",
))

_register(OperatorSignature(
    dell=92, name="Guard",
    roles=[Role(name="condition", type="string", required=False,
                description="Condition (empty = 'true'; 'block'/'deny' force BLOCK)")],
    derived_from="form/mandell/spectrum_ops.py:apply_spectrum (n==92)",
    output="Gate: asks 'may this proceed?': records "
           "st.last_guard ALLOW/BLOCK. BLOCK halts ordinary "
           "'>' successors (receipted skipped, reason "
           "guard_block) until a Catch handles it; Join "
           "settlement and Catch still dispatch (M-04 "
           "ruling C). Publishes no last_result cell",
    failures="guard_block (BLOCK — atom fails, marks an "
             "open frame failed, and halts '>' successors); "
             "engine condition errors "
             "refuse with no ALLOW/BLOCK stamp; typed gate "
             "refusals as Dell 59",
))


# --- Registry typed-debt tranche 2: 7 more Core II signatures.
# 81 is whole-label (52/53 precedent). 74/78/79/97/98/99 are
# two-role delimiter forms: their handlers partition the lab on
# the first delimiter and do not read roles, so the first role
# carries forbid=<delimiter> and validate() refuses a
# delimiter-bearing value before mutation rather than lowering
# it into a retargeted operation. The second role may contain
# the delimiter (partition keeps the remainder intact).
# Typed coverage 29 -> 36 of 100; the remaining 64 stay honestly
# untyped (typed args refuse UNSUPPORTED_ARGS, never dropped):
# zero-operand Dells (70, 75, 90, 93-96) have no operand to
# type, control frames (60-66) consume chain structure not a
# label operand, and Core I (except 8) has no typed wiring in
# the leaf path — registering those would pass the gate and
# silently drop the args.

_register(OperatorSignature(
    dell=74, name="Weight",
    roles=[Role(name="key", type="string", required=True,
                description="Weight key (must not contain '=')",
                forbid="="),
           Role(name="value", type="string", required=False,
                description="Weight value, parsed as float "
                            "(T30: empty refuses operand_unspecified)")],
    derived_from="form/mandell/query_ops.py:apply_query (n==74)",
    output="Sets st.weights[key] to the float value and "
           "publishes a matched weight cell; the handler "
           "strips the key; T30 (M-05) a bare/key-only Weight "
           "refuses operand_unspecified (no invented "
           "target=1.0)",
    failures="operand_unspecified (missing key or value); "
             "nonfinite_weight (unparseable, NaN, or infinite "
             "value — refused, weights unchanged); typed gate "
             "refusals as Dell 59, plus INVALID_VALUE for an "
             "empty or '='-bearing key",
))

_register(OperatorSignature(
    dell=78, name="Cause",
    roles=[Role(name="source", type="string", required=True,
                description="Causing term (must not contain '>')",
                forbid=">"),
           Role(name="target", type="string", required=True,
                description="Effect term")],
    derived_from="form/mandell/query_ops.py:apply_query (n==78)",
    output="Records the (source, target) pair in st.causes and "
           "publishes a cause cell; the handler strips both "
           "terms; a duplicate pair is ok=True, matched=False, "
           "error='duplicate_relation', and records nothing new",
    failures="malformed_relation (empty source or target), "
             "self_relation (source == target) — atom fails, "
             "nothing recorded; typed gate refusals as Dell "
             "59, plus INVALID_VALUE for an "
             "empty or '>'-bearing source",
))

_register(OperatorSignature(
    dell=79, name="Depend",
    roles=[Role(name="source", type="string", required=True,
                description="Dependent term (must not contain '>')",
                forbid=">"),
           Role(name="target", type="string", required=True,
                description="Prerequisite term")],
    derived_from="form/mandell/query_ops.py:apply_query (n==79)",
    output="Records the (source, target) pair in st.deps and "
           "publishes a depend cell; the handler strips both "
           "terms; a duplicate pair is ok=True, matched=False, "
           "error='duplicate_relation', and records nothing new",
    failures="malformed_relation (empty source or target), "
             "self_relation (source == target) — atom fails, "
             "nothing recorded; typed gate refusals as Dell "
             "59, plus INVALID_VALUE for an "
             "empty or '>'-bearing source",
))

_register(OperatorSignature(
    dell=81, name="Reference",
    roles=[Role(name="target", type="string", required=False,
                description="Object/state to reference (empty = "
                            "first selected; T30: empty selection refuses operand_unspecified)")],
    derived_from="form/mandell/spectrum_ops.py:apply_spectrum (n==81)",
    output="Records st.refs[target] = target without copying; "
           "an empty target falls back to the first selected "
           "id; T30 (M-05) with no selection it refuses "
           "operand_unspecified (no invented refs['ref']). "
           "Publishes NO result cell",
    failures="operand_unspecified (no target, empty "
             "selection). Typed gate refusals as Dell 59",
))

_register(OperatorSignature(
    dell=97, name="Define",
    roles=[Role(name="name", type="string", required=True,
                description="Definition name (must not contain '=')",
                forbid="="),
           Role(name="meaning", type="string", required=False,
                description="Meaning text (empty stores the "
                            "lowered lab itself)")],
    derived_from="form/mandell/spectrum_ops.py:apply_spectrum (n==97)",
    output="Sets st.defs[name] = meaning (redefinition "
           "overwrites); the handler strips the name; T30 "
           "(M-05) a bare Define refuses "
           "operand_unspecified (no invented 'def'). "
           "Publishes NO result cell",
    failures="operand_unspecified (bare Define). Typed gate "
             "refusals as Dell 59, plus INVALID_VALUE for an "
             "empty or '='-bearing name",
))

_register(OperatorSignature(
    dell=98, name="Alias",
    roles=[Role(name="name", type="string", required=True,
                description="Alias name (must not contain '=')",
                forbid="="),
           Role(name="target", type="string", required=True,
                description="Existing semantic identity to bind")],
    derived_from="form/mandell/spectrum_ops.py:apply_spectrum (n==98)",
    output="Sets st.aliases[name] = target after resolving the "
           "target through the alias chain; the handler strips "
           "both terms and coerces an empty name to 'alias'. "
           "Publishes NO result cell",
    failures="alias_missing (empty or unresolvable target), "
             "alias_cycle — atom fails, nothing recorded; "
             "typed gate refusals as Dell 59, plus "
             "INVALID_VALUE for a name containing '='",
))

_register(OperatorSignature(
    dell=99, name="Compose",
    roles=[Role(name="name", type="string", required=True,
                description="Composition name (must not contain '=')",
                forbid="="),
           Role(name="body", type="string", required=False,
                description="Seed body to run and publish "
                            "(empty resolves/runs the named "
                            "composition instead)")],
    derived_from="form/mandell/spectrum_ops.py:apply_spectrum (n==99)",
    output="Runs the body seed first and publishes "
           "st.compositions[name] = body only when the run "
           "succeeds (a failed run publishes nothing and "
           "retains any previous definition; the run's own "
           "effects persist). The handler strips name and "
           "body. Publishes NO result cell",
    failures="malformed_composition and the body run's own "
             "error (not published); typed gate refusals as "
             "Dell 59, plus INVALID_VALUE for a name "
             "containing '='",
))

_register(OperatorSignature(
    dell=100, name="Omega",
    roles=[Role(name="bound", type="string", required=False,
                description="Definition of done, or max=<positive int> bound (empty = complete)")],
    derived_from="form/mandell/core_ii_exec.py::execute_core_ii (n==100); Ace ruling 2026-12-21",
    output="Records st.omega={bound, closed=True, traces_at_close} and publishes last_result",
    failures="omega_bound_invalid:<bound> for max= with non-positive/non-integer value; zero mutation",
))

# Whole-label typed roles (registry-truth tranche): dell -> the
# one role whose value is the handler's whole label.
_WHOLE_LABEL_ROLES = {
    59: "destination", 71: "label", 72: "bound",
    73: "expression", 76: "target", 77: "evidence",
    80: "name", 81: "target", 82: "name", 83: "name",
    89: "scope", 91: "condition", 92: "condition", 100: "bound",
}

# Two-role delimiter forms (typed-debt tranche 2): dell ->
# (first role, delimiter, second role). The first role forbids
# the delimiter, so joining is lossless for every value
# validate() accepts.
_DELIMITER_ROLES = {
    74: ("key", "=", "value"),
    78: ("source", ">", "target"),
    79: ("source", ">", "target"),
    97: ("name", "=", "meaning"),
    98: ("name", "=", "target"),
    99: ("name", "=", "body"),
}


def get_signature(dell: int) -> Optional[OperatorSignature]:
    """Get signature for a Dell, or None if not established."""
    return _SIGNATURES.get(dell)


def has_signature(dell: int) -> bool:
    """Whether a Dell has an established signature."""
    return dell in _SIGNATURES


def lower_args_to_lab(dell: int, args: Dict[str, str]) -> str:
    """Lower typed SeedAtom.args to the existing lab representation.

    This is the canonical bridge between TOAM-I typed syntax and the
    existing spectrum_ops.py executor contracts. It does NOT create
    a second executor — it produces the lab string that apply_spectrum
    already understands.

    Raises ValueError if required args are missing (validate first).
    """
    if dell == 84:
        # Copy: lab = source (or "" for fallback chain)
        return args.get("source", "")
    elif dell == 85:
        # Move: lab = "source>destination"
        src = args.get("source", "")
        dst = args.get("destination", "")
        return f"{src}>{dst}"
    elif dell == 86:
        # Delete: lab = key
        return args.get("key", "")
    elif dell == 87:
        # Replace: lab = "old>new"
        old = args.get("old", "")
        new = args.get("new", "")
        return f"{old}>{new}"
    elif dell == 88:
        # Patch: lab = "key=value"
        key = args.get("key", "")
        val = args.get("value", "")
        return f"{key}={val}"
    elif dell == 55:
        # Set: lab = "key=value"
        return f"{args.get('key', '')}={args.get('value', '')}"
    elif dell == 51:
        # Select: lab = predicate (or "" for all)
        return args.get("predicate", "")
    elif dell == 52:
        # Filter: lab = predicate (or "" for identity)
        return args.get("predicate", "")
    elif dell == 53:
        # Scope: lab = scope name (or "" for "plane")
        return args.get("name", "")
    elif dell == 54:
        # Query: lab = predicate (or "" for all)
        return args.get("predicate", "")
    elif dell == 56:
        # Get: lab = key
        return args.get("key", "")
    elif dell == 58:
        # Match: lab = pattern (or "" for all)
        return args.get("pattern", "")
    elif dell == 57:
        # Compare: lab = expression
        return args.get("expression", "")
    elif dell == 67:
        # Any: lab = predicate (or "")
        return args.get("predicate", "")
    elif dell == 68:
        # All: lab = predicate (or "")
        return args.get("predicate", "")
    elif dell == 69:
        # None: lab = predicate (or "")
        return args.get("predicate", "")
    elif dell in _WHOLE_LABEL_ROLES:
        # Registry-truth tranche: the handler consumes the whole
        # label, so the single role IS the lab, losslessly.
        return args.get(_WHOLE_LABEL_ROLES[dell], "")
    elif dell in _DELIMITER_ROLES:
        # Typed-debt tranche 2: join on the handler's delimiter.
        # validate() has already refused a delimiter in the
        # first role, so the handler's first-delimiter
        # partition recovers both roles exactly.
        first, delim, second = _DELIMITER_ROLES[dell]
        return f"{args.get(first, '')}{delim}{args.get(second, '')}"
    else:
        # Dell 8 uses place_idea (different executor); others have no lab contract
        raise ValueError(f"No lab lowering for Dell {dell}")
