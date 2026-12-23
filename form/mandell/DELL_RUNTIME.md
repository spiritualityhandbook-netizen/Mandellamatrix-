> STATUS: prerelease reference — carried over from the predecessor project; verify against current code before relying on details.

# Dell runtime coverage

Authoritative namespaces on Form:

- CORE_I `00-50` — locked action spine. Executor leaf path (`execute_seed(..., _leaf=True)`).
- CORE_II `51-99` — instruction architecture. `core_ii_exec.py` + `chain_exec.py`.
- TERMINAL `100` Omega bound/completion; ADDRESS `101-999` — reserved. Not production-active.

Front door: `form.mandell.executor.execute_seed`.
If the seed has more than one atom, or the primary Dell is 51-100, `execute_seed` dispatches to `execute_chain`.
`execute_chain` runs every atom in order. CORE_I atoms use the leaf executor. CORE_II atoms use `execute_core_ii`.
Registering a number is not completion. Branch presence is not completion.

## CORE_I 00-50

Single-atom CORE_I seeds take the original `execute_seed` leaf path.
Multi-atom seeds that include CORE_I still execute those CORE_I atoms via `_leaf=True`.

## CORE_II 51-99 — FORMALIZED runtime

| Dell | Name | Runtime |
|------|------|---------|
| 51 | Select | scope selection set |
| 52 | Filter | reduce selected |
| 53 | Scope | set execution boundary |
| 54 | Query | read selected/store |
| 55 | Set | assign store key |
| 56 | Get | read store key |
| 57 | Compare | structured compare |
| 58 | Match | pattern filter |
| 59 | Route | set route |
| 60 | Branch | record conditional |
| 61 | Join | rejoin marker |
| 62 | Parallel | declare concurrent set |
| 63 | Sequence | declare order |
| 64 | Until | condition marker |
| 65 | While | condition marker |
| 66 | ForEach | iterate selected |
| 67 | Any | existential |
| 68 | All | universal |
| 69 | None | absence |
| 70 | Count | cardinality |
| 71 | Measure | quantify selected |
| 72 | Limit | bound |
| 73 | Threshold | boundary marker |
| 74 | Weight | relative influence |
| 75 | Normalize | scale weights |
| 76 | Resolve | manifest resolver |
| 77 | Infer | labeled PROJECTED_NOT_FACT |
| 78 | Cause | causal edge |
| 79 | Depend | dependency edge |
| 80 | Context | semantic frame |
| 81 | Reference | address without copy |
| 82 | Group | collect |
| 83 | Ungroup | inverse of group |
| 84 | Copy | duplicate, original intact |
| 85 | Move | relocate (overwrites an existing destination) |
| 86 | Delete | controlled remove |
| 87 | Replace | key rename (refuses an occupied destination) |
| 88 | Patch | partial update |
| 89 | Diff | change-set snapshot |
| 90 | Trace | provenance log |
| 91 | Assert | invariant |
| 92 | Guard | block/allow |
| 93 | Try | snapshot + depth |
| 94 | Catch | consume last_error |
| 95 | Commit | stage snap |
| 96 | Revert | restore snapshot |
| 97 | Define | reusable definition |
| 98 | Alias | name bind |
| 99 | Compose | reusable chain body |

Status: FORMALIZED executable state on `program.core_ii`.
Not a 15-layer full-operator claim. Persistence/UI/hardware still open.
Until/While/Parallel/Branch are real control records, not a full scheduler.

## ADDRESS 101-999 — FROZEN

Frozen/reserved. See `address_space.py`. Do not execute as active
operators, and do not allocate or promote a new Dell in 101-999:
`registry.validate_registry()` (run at registry import) refuses a
`DELLS` entry in that band. Historical aliases there are
`RESERVED_NOT_ACTIVE` labels only.

## Honest "101 Dells" breakdown

101 is the registry count (00-100), not 101 equally substantive
operators. Per `registry.py`'s machine-readable labels
(`registry_honesty_summary()` derives the counts): 9 Dells are
`MESSAGE_ONLY_BARE` (bare form is messages only), 7 are
`OPERAND_THIN_ECHO` (labeled form echoes/thins its operand), 2 are
honest refusals (44 Bridge, 47 Embed — `ok=False` with a named
error), and only a subset has a typed signature. Quote the
breakdown wherever the 101 number appears.
