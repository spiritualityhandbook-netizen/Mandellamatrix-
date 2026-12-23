#!/usr/bin/env python3
"""Census X11 repair — graph/idea save guards mirror Nursery.save.

Defect (live-probed, X11 census): SemanticGraph.save and save_idea had
atomic write only — no check_save_allowed, no rollback-epoch check, no
disk-signature conflict check. A stale instance silently overwrote newer
graph/idea state; Nursery.save refuses the identical shape with
NurseryConflictError. list_idea_ids silently skipped corrupt idea files.

Contract pinned here:
  * stale graph save refuses typed, zero mutation on disk;
  * bare graph instance over an existing file refuses (never loaded it);
  * normal load -> mutate -> save -> save keeps working;
  * stale idea save refuses typed, newer disk content preserved;
  * load -> mutate -> save and fresh-new-idea save keep working;
  * an Idea reconstructed by hand over an existing id (no load/save
    provenance in this process) refuses instead of overwriting;
  * rollback-epoch advance makes pre-rollback graph/idea instances
    refuse with RollbackRecoveryError, zero mutation;
  * recovery-required mark on a graph instance refuses its save;
  * list_idea_ids surfaces a corrupt idea file as a typed error naming
    the file (scan_idea_files remains the accounting inventory).
"""
from __future__ import annotations

import json
import os
import uuid

_RESULTS = []


def check(name, ok, detail=""):
    _RESULTS.append((name, bool(ok)))
    print(f"{'PASS' if ok else 'FAIL'} {name} {detail}".rstrip())


def smoke() -> bool:
    from form.mandell.idea import Idea, Provenance, ProvenanceSource
    from form.mandell.idea_persist import (
        list_idea_ids, load_idea, save_idea, _idea_path)
    from form.mandell.semantic_graph import SemanticGraph, graph_path
    from form.mandell import core_i_recovery as cir

    prov = Provenance(source=ProvenanceSource.HUMAN, activity="guard-test",
                      agent="test")
    owner = f"GUARD{uuid.uuid4().hex[:10]}"

    def disk_graph_paths():
        with open(graph_path(owner), encoding="utf-8") as f:
            return len(json.load(f).get("paths", []))

    # ---- graph: normal path works, stale instance refuses -------------
    g1 = SemanticGraph.load(owner)
    g1.save()
    g_new = SemanticGraph.load(owner)
    g_new._paths.append(_mk_path(prov))
    g_new.save()
    check("graph_newer_save_landed", disk_graph_paths() == 1)
    try:
        g1.save()  # stale: loaded before g_new's write
        check("graph_stale_save_refused", False, "stale save succeeded")
    except Exception as exc:
        check("graph_stale_save_refused",
              type(exc).__name__ == "GraphConflictError",
              f"got {type(exc).__name__}: {exc}")
    check("graph_stale_zero_mutation", disk_graph_paths() == 1)

    bare = SemanticGraph(owner)  # never loaded the existing file
    try:
        bare.save()
        check("graph_bare_over_existing_refused", False, "bare save ok")
    except Exception as exc:
        check("graph_bare_over_existing_refused",
              type(exc).__name__ == "GraphConflictError",
              f"got {type(exc).__name__}")
    check("graph_bare_zero_mutation", disk_graph_paths() == 1)

    g_new.save()  # same instance re-save still works
    check("graph_resave_works", disk_graph_paths() == 1)

    # ---- idea: normal path works, stale object refuses ----------------
    idea = Idea(title="GuardIdea")
    idea.set_property("v", "v1", prov)
    save_idea(idea, owner)
    newer = load_idea(idea.id, owner)
    newer.set_property("v", "v2", prov)
    save_idea(newer, owner)
    check("idea_newer_save_landed",
          load_idea(idea.id, owner).get_property("v") == "v2")
    try:
        save_idea(idea, owner)  # stale v1 object
        check("idea_stale_save_refused", False, "stale save succeeded")
    except Exception as exc:
        check("idea_stale_save_refused",
              type(exc).__name__ == "IdeaConflictError",
              f"got {type(exc).__name__}: {exc}")
    check("idea_stale_zero_mutation",
          load_idea(idea.id, owner).get_property("v") == "v2")

    newer.set_property("v", "v3", prov)
    save_idea(newer, owner)
    check("idea_resave_works",
          load_idea(idea.id, owner).get_property("v") == "v3")

    ghost = Idea(idea_id=idea.id, title="Ghost")
    ghost.set_property("v", "ghost", prov)
    try:
        save_idea(ghost, owner)
        check("idea_unprovenanced_overwrite_refused", False, "ghost ok")
    except Exception as exc:
        check("idea_unprovenanced_overwrite_refused",
              type(exc).__name__ == "IdeaConflictError",
              f"got {type(exc).__name__}")
    check("idea_ghost_zero_mutation",
          load_idea(idea.id, owner).get_property("v") == "v3")

    # ---- rollback epoch: pre-rollback instances refuse ----------------
    key = cir._epoch_key(owner)
    cir._rollback_epochs[key] = cir._rollback_epochs.get(key, 0) + 1
    try:
        try:
            g_new.save()
            check("graph_epoch_stale_refused", False, "save ok")
        except cir.RollbackRecoveryError:
            check("graph_epoch_stale_refused", True)
        except Exception as exc:
            check("graph_epoch_stale_refused", False,
                  f"got {type(exc).__name__}")
        try:
            save_idea(newer, owner)
            check("idea_epoch_stale_refused", False, "save ok")
        except cir.RollbackRecoveryError:
            check("idea_epoch_stale_refused", True)
        except Exception as exc:
            check("idea_epoch_stale_refused", False,
                  f"got {type(exc).__name__}")
    finally:
        cir._rollback_epochs[key] -= 1
    check("epoch_zero_mutation",
          disk_graph_paths() == 1
          and load_idea(idea.id, owner).get_property("v") == "v3")

    # ---- recovery-required mark refuses graph save --------------------
    g_new._recovery_required = {"guard-test": {"reason": "probe"}}
    try:
        g_new.save()
        check("graph_recovery_required_refused", False, "save ok")
    except cir.RollbackRecoveryError:
        check("graph_recovery_required_refused", True)
    except Exception as exc:
        check("graph_recovery_required_refused", False,
              f"got {type(exc).__name__}")
    del g_new._recovery_required

    # ---- list_idea_ids surfaces corrupt file explicitly ---------------
    bad = Idea(title="BadIdea")
    save_idea(bad, owner)
    bad_path = _idea_path(bad.id, owner)
    with open(bad_path, "w", encoding="utf-8") as f:
        f.write("{not json")
    try:
        ids = list_idea_ids(owner)
        check("list_corrupt_surfaces", False,
              f"silently returned {sorted(ids)}")
    except Exception as exc:
        check("list_corrupt_surfaces",
              type(exc).__name__ == "IdeaPersistError"
              and os.path.basename(bad_path) in str(exc),
              f"got {type(exc).__name__}: {exc}")

    passed = sum(1 for _, ok in _RESULTS if ok)
    print(f"{passed}/{len(_RESULTS)}")
    return passed == len(_RESULTS) and len(_RESULTS) > 0


def _mk_path(prov):
    from form.mandell.semantic_graph import RootPath
    return RootPath(path_id=f"p-{uuid.uuid4().hex[:8]}", root_id="r",
                    node_ids=["r"], edge_ids=[], hop_count=0,
                    provenance=prov, recorded_at=0.0)


if __name__ == "__main__":
    raise SystemExit(0 if smoke() else 1)
