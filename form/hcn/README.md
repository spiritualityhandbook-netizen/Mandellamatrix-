# form/hcn/ — experimental measurement / derived ledger

HCN is half wired, half stood down. Describe it that way.

| Module | Standing |
|---|---|
| `census.py` | Wired: dock psalm standing reads nursery flows. Bands are derived; confirmation flag cannot currently be set true by any code path, so bands are advisory. |
| `compositional_ledger.py` | Wired: `emit_safe` receipts on executor/dock/program paths. Process-memory ring (cap 1000, `durable: False`), derived only, holds no truth. |
| `ledger_query.py` | Wired: dock MCP read tier (caller precaps sources; answers can cover a window, not all history). |
| `contracts.py`, `ledger_index.py` | Dependencies of the wired modules. Contracts are hand-traced (2026-12-20), not generated; rows can go stale. |
| `heartbeat.py`, `anatomy.py`, `organ_ledger.py`, `ledger_projection.py` | Stood down / test-only: zero production importers. Preserved inert; not a live hand-off, routing, or audit surface. |

## Hash honesty

Receipt hashes are unkeyed SHA-256 over self-describing JSON.
`verify_whole` recomputes child hashes, the Merkle root, the
parent hash, and the parts/orphan counts, and names divergences
(missing/extra/duplicate/tampered children, root or parent
divergence). That detects inconsistency against a root you
already trust. It does **not** detect a forger who edits a
child and recomputes every hash and the root — there is no
signature or anchored root. Say "consistency check", not
"tamper-evident verification".
