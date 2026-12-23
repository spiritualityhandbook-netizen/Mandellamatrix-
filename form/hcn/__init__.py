"""HCN — experimental internal measurement / derived-ledger layer.

Wired half vs stood-down half (Wave5, component audit 06):
this package is NOT uniformly live, and must not be described
as if it were.

Wired (production importers outside form/hcn/):
  census              dock psalm standing reads nursery flows
  compositional_ledger emit_safe receipts on executor / dock /
                      program confirm paths (process-memory,
                      derived only, holds no truth)
  ledger_query        dock MCP read tier
  contracts, ledger_index  dependencies of the above

Stood down / test-only (zero production importers; preserved
inert, do not sell as wired):
  heartbeat, anatomy, organ_ledger, ledger_projection

Existing authorities win: HCN receipts are derived records,
never a second authority, and unkeyed hashes here are a
consistency check against a trusted root — not signatures
and not tamper-proofing. See form/hcn/README.md.
"""
