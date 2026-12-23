"""Worldwide idea catalog (minimal restoration, Wave1-tests).

Carries only the two root ideas shipped code consumes:
code_evolution.ensure_root places ROOT_ID ("code_evolution") and,
when present, "decision_shells". Field values mirror the fallback
record already in code_evolution.py; no personal-profile content
from the excluded worldwide tree is restored.
"""
from __future__ import annotations

WORLDWIDE_IDEAS = [
    {
        "id": "code_evolution",
        "label": "Code Evolution",
        "detail": "Post-Boolean decision shells bound into Mandell.",
        "goals": [
            "shells_runnable",
            "soft_surfaces",
            "flow_multidir",
            "variable_shells",
            "minimal_surface",
            "honesty_labels",
            "floor_nursery",
            "matrix_rooted",
        ],
        "words": "code evolution",
        "skin": "cube",
    },
    {
        "id": "decision_shells",
        "label": "Decision Shells",
        "detail": "Ternary decision shells linked from the Code "
                  "Evolution root.",
        "goals": ["shells_runnable", "honesty_labels"],
        "words": "decision shells",
        "skin": "circle",
    },
]
