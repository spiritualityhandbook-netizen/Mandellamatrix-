"""Universal dock surface (U0/U1/U2/U4/U5/U6).

Transports are roads; Mandell is the law of what may travel. This package
adds no semantics and no second authority: every field it publishes is
derived from the existing registry, signatures, execution-standing table,
parser, and proof-card dimensions. U1 exposes the read tier, U2 the
PENDING-only propose tier, U4 the governed adapter registry with the
first Class-1 (filesystem read-only) adapter, U5 the loopback HTTP
surface with owner-issued scoped tokens over the library facade, U6
the A2A agent card generated from the manifest plus PENDING-only
task reception. One dispatch underneath: transport divergence is a
defect, and here it is impossible by construction.
"""
# Lazy exports: eager imports pull mcp_server into sys.modules before
# `python3 -m form.dock.mcp_server` runs it, emitting a RuntimeWarning
# on the guest's stderr (live-dock audit 2026-12-20). PEP 562 keeps
# the same public names without importing submodules at package load.
_LAZY = {
    "build_agent_card": ".a2a", "receive_task": ".a2a",
    "AdapterRegistry": ".adapters",
    "FilesystemReadOnlyAdapter": ".adapters",
    "filesystem_declaration": ".adapters",
    "widening_changes": ".adapters",
    "DellMatrixDock": ".library",
    "build_manifest": ".manifest", "dell_card": ".manifest",
    "knowledge_explain": ".manifest", "parse_chain": ".manifest",
    "registry_rows": ".manifest",
    "validate_adapter_declaration": ".manifest",
    "computer_use_door": ".u7_door",
    "request_gui_act": ".u7_door",
    "preflight_door_declaration": ".u7_door",
    "TokenStore": ".tokens",
}
__all__ = sorted(_LAZY)


def __getattr__(name):
    if name in _LAZY:
        import importlib
        module = importlib.import_module(_LAZY[name], __name__)
        return getattr(module, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
