"""Form package — Mandellamatrix core: Mandell language, Dells, DuoBeta."""

# Single version authority: pyproject.toml [project] version.
# Installed runs read it back from package metadata; the literal
# below is only the source-checkout fallback and must match
# pyproject.toml exactly (grep-checked; see WAVE_LOG.md).
try:
    from importlib.metadata import version as _metadata_version

    __version__ = _metadata_version("mandellamatrix")
except Exception:  # not installed (source checkout)
    __version__ = "0.5.0a1"
