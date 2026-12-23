"""Q1 / J-19 C-B — duplicate-import durable witness + stale-writer
save boundary (Director design ruling 7136749722; Keeper SCOPED
DESIGN CHALLENGE PASS 7202299383; Director FINAL BUILD CLEARANCE
7203152620).

Contract proven here (PROOF_SPEC §1–§3, §6):

- DUPLICATE import: the durable witness verifies the full
  three-leg composition (live proposal + matching seed + receipts)
  from the canonical files, and the import returns the original
  witness {ok, pid=<original>, replay=True, receipts_hash, lint,
  origin, journal_retained=False} with ZERO writes.
- LEGITIMATE NEW import: no verified witness -> the full fence
  runs and the packet lands fresh with replay=False and a fresh
  pid. Identity is the full tuple: a packet differing only in
  manifest.created, or in one receipt field, is a NEW identity.
- DISPOSAL: reject disposes the proposal; the seed + receipt
  records stay durable (M3) but no longer witness — a re-import
  lands NEW, and the next duplicate replays against the NEW
  live witness.
- STALE WRITER (X4): a Program loaded before another writer's
  import completed must not silently drop the import's seed /
  receipt records at its ordinary save — the save preserves the
  unseen durable records (in-process and cross-process shapes).
  When preservation cannot be established (durable read fails —
  including a PRESENT exchange section whose shell is malformed,
  which is unreadable state and never an empty section;
  Director correction 7203516785), the save refuses typed
  (StaleWriterSaveError) before any byte changes. A failed
  durable READ is classified by site and class (Director
  correction 7205885026): only proven corrupt TARGET bytes
  take the repair posture (Q12); an OSError-class failure
  (Q13) or a failed nursery read over intact durable program
  records (Q14) refuses typed pre-byte.
- CAPACITY (Critic P1, review 4713412892): preservation is
  verified against the serializer's bounded retention — if the
  outgoing section cannot retain EVERY live-bound record (a
  full section of non-live records plus carried live records
  past the cap, adverse timestamp tie), the stale save refuses
  typed pre-byte instead of dropping the live records at
  serialization.
- INDEPENDENT OWNER: the witness is owner-scoped — the same
  packet imported by a second owner lands fresh there, and that
  owner's saves never touch the first owner's state.
- RECOVERY AGREEMENT: an import completed through load-boundary
  recovery (journal retained at landing, resolved at load) is
  the SAME import to the witness — a later duplicate replays.

Labels: INTEGRATION (real Program/Nursery/persist paths, real
canonical files) + one CROSS_PROCESS case (Q6, the X4 shape).

W1/W2/W3 RECOVERY WINDOWS (2026-12-22 area plan; reproduced OPEN
on main e6c9389e): load-boundary exchange recovery must run under
owner_state_lock when a journal is present (clean no-journal
recovery stays lock-free), journal disposal must be idempotent
(absent journal = disposed; a stranger's import_id is never
deleted; legacy journals without import_id fall back), and
import ok=True requires a post-final-save durable re-read
verifying proposal + seed + receipts against the journal.
Scope honesty: the lock excludes only COOPERATING writers
(owner_state_lock holders); non-cooperating writers (unlocked
nursery saves, the other four recoveries) are a separate area —
W3b proves the verify catches one such deletion, it does not
claim the lock prevents it.
"""
from __future__ import annotations

import glob
import json
import os
import shutil
import subprocess
import sys
import threading
import time

RESULTS: list = []


def _rec(name: str, ok: bool, detail: str = "") -> None:
    RESULTS.append((name, bool(ok), detail))


def _cleanup(owner: str) -> None:
    base = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "state")
    if not os.path.isdir(base):
        return
    names = []
    for pat in (f"program_{owner}.json", f"nursery_{owner}.json",
                f"checkpoint_{owner}_*", f"confirm_{owner}.journal.json",
                f"checkpoint_{owner}.journal.json", f"gen_{owner}_*",
                f"current_{owner}.json",
                f"exchange_import_{owner}.journal.json"):
        names.extend(glob.glob(os.path.join(base, pat)))
    errors = []
    for name in names:
        try:
            os.remove(name)
        except OSError as e:
            errors.append(f"{name}: {e}")
    for d in glob.glob(os.path.join(base, f"ideas_{owner}*")):
        if os.path.isdir(d):
            try:
                shutil.rmtree(d)
            except OSError as e:
                errors.append(f"{d}: {e}")
    if errors:
        raise RuntimeError(
            f"cleanup failed for owner {owner}: {errors}")


def _packet(label="q1-idea", keep="Q1-KEEP",
            created="2026-11-26T00:00:00Z", receipt_result="r-a"):
    return {
        "version": 1,
        "seed": {"label": label, "chain": "chain-q1", "keep": keep},
        "manifest": {"author_origin": "q1:origin", "created": created,
                     "registry": "core1:00-50,core2:51-99",
                     "requirements": ["req-q1"]},
        "receipts": [
            {"origin": "q1:org-a", "guess": "g-a", "test_method": "m-a",
             "result": receipt_result, "mirror": "mi-a",
             "outcome": "o-a"},
            {"origin": "q1:org-b", "guess": "g-b", "test_method": "m-b",
             "result": "r-b", "mirror": "mi-b", "outcome": "o-b"},
        ],
    }


def _file_bytes(path: str) -> bytes:
    with open(path, "rb") as f:
        return f.read()


class _BrokenJournalUnlink:
    """os.remove wrapper: fails only for the import journal file
    (the DIR-F12 injection, reused for the recovery case)."""

    def __enter__(self):
        self._real = os.remove

        def guarded(path, *a, **k):
            if "exchange_import_" in str(path) \
                    and str(path).endswith(".journal.json"):
                raise OSError("injected journal unlink failure")
            return self._real(path, *a, **k)

        os.remove = guarded
        return self

    def __exit__(self, *exc):
        os.remove = self._real
        return False


def main() -> bool:
    from form.open import Program
    from form import persist_rest
    from form.persist import _path as _program_path
    from form.dell_matrix import exchange
    from form.dell_matrix.nursery import owner_nursery_path
    try:
        from form.persist_rest import StaleWriterSaveError
    except ImportError:
        StaleWriterSaveError = None

    def label_count(p, label):
        return sum(1 for pr in p.nursery.proposals.values()
                   if pr.label == label)

    # ---- Q1/Q2/Q3: duplicate replay, fresh landing, tuple pins.
    owner = "Q1Dup"
    _cleanup(owner)
    p = Program(owner=owner)
    imp1 = exchange.import_packet(p, _packet())
    pid1 = imp1.get("pid")
    _rec("Q1: first import lands fresh (replay=False)",
         imp1.get("ok") is True and imp1.get("replay") is False
         and bool(pid1), str(imp1))
    prog_bytes = _file_bytes(_program_path(owner))
    nurs_bytes = _file_bytes(owner_nursery_path(owner))
    imp2 = exchange.import_packet(p, _packet())
    _rec("Q1: duplicate import returns the original witness",
         imp2.get("ok") is True and imp2.get("replay") is True
         and imp2.get("pid") == pid1
         and imp2.get("journal_retained") is False
         and bool(imp2.get("receipts_hash"))
         and imp2.get("lint") is not None, str(imp2))
    _rec("Q1: duplicate lands NO second copy",
         label_count(p, "q1-idea") == 1
         and len([e for e in p.exchange_seeds.values()
                  if e.get("pid") == pid1]) == 1
         and len(exchange.receipts_for(p, pid1)) == 2)
    _rec("Q1: replay performed ZERO writes",
         _file_bytes(_program_path(owner)) == prog_bytes
         and _file_bytes(owner_nursery_path(owner)) == nurs_bytes)
    imp3 = exchange.import_packet(
        p, _packet(label="q1-idea-two", keep="Q1-KEEP-2"))
    _rec("Q2: a different packet lands fresh with a new pid",
         imp3.get("ok") is True and imp3.get("replay") is False
         and imp3.get("pid") not in (None, pid1)
         and label_count(p, "q1-idea-two") == 1, str(imp3))
    imp4 = exchange.import_packet(
        p, _packet(created="2026-11-27T00:00:00Z"))
    _rec("Q3: created-only difference is a NEW identity (E5)",
         imp4.get("ok") is True and imp4.get("replay") is False
         and imp4.get("pid") != pid1, str(imp4))
    imp5 = exchange.import_packet(p, _packet(receipt_result="r-a2"))
    _rec("Q3: one receipt field difference is NEW (E4)",
         imp5.get("ok") is True and imp5.get("replay") is False
         and imp5.get("pid") != pid1, str(imp5))
    _cleanup(owner)

    # ---- Q4: disposal breaks the witness; re-import lands new;
    # the disposed import's records stay durable (M3).
    owner = "Q1Dispose"
    _cleanup(owner)
    p = Program(owner=owner)
    imp1 = exchange.import_packet(p, _packet())
    pid1 = imp1["pid"]
    p.nursery.reject(pid1)
    imp2 = exchange.import_packet(p, _packet())
    pid2 = imp2.get("pid")
    _rec("Q4: re-import after reject lands NEW (no witness)",
         imp2.get("ok") is True and imp2.get("replay") is False
         and pid2 not in (None, pid1), str(imp2))
    imp3 = exchange.import_packet(p, _packet())
    _rec("Q4: next duplicate replays against the NEW witness",
         imp3.get("ok") is True and imp3.get("replay") is True
         and imp3.get("pid") == pid2, str(imp3))
    p.nursery.clear_rejected()
    st = exchange._durable_import_state(owner, pid1)
    _rec("Q4: disposed import's seed + receipts stay durable (M3)",
         st["proposal_present"] is False and st["seed_present"]
         and st["receipts_count"] == 2, str(st))
    _cleanup(owner)

    # ---- Q5: stale writer, in-process (X4 shape).
    owner = "Q1Stale"
    _cleanup(owner)
    stale = Program(owner=owner)
    importer = Program(owner=owner)
    imp = exchange.import_packet(importer, _packet())
    pid = imp["pid"]
    stale.save()
    st = exchange._durable_import_state(owner, pid)
    _rec("Q5: stale save preserves the completed import (no hybrid)",
         st["proposal_present"] and st["seed_present"]
         and st["receipts_count"] == 2, str(st))
    fresh = persist_rest.load(owner, activate=False)
    _rec("Q5: fresh load sees payload + receipts intact",
         exchange.seed_payload_for(fresh, pid) is not None
         and len(exchange.receipts_for(fresh, pid)) == 2)
    _cleanup(owner)

    # ---- Q6: stale writer, cross-process (the X4 case itself).
    owner = "Q1StaleX"
    _cleanup(owner)
    clone = os.path.dirname(os.path.dirname(
        os.path.abspath(__file__)))
    state = os.path.join(clone, "form", "state")
    ready = os.path.join(state, "q1x.ready")
    go = os.path.join(state, "q1x.go")
    for f in (ready, go):
        if os.path.exists(f):
            os.remove(f)
    child_code = (
        "import json, os, sys, time\n"
        "from form.open import Program\n"
        f"p = Program(owner={owner!r})\n"
        f"open({ready!r}, 'w').write('ready')\n"
        "t0 = time.time()\n"
        f"while not os.path.exists({go!r}):\n"
        "    if time.time() - t0 > 120: sys.exit(3)\n"
        "    time.sleep(0.05)\n"
        "p.save()\n"
        "print(json.dumps({'saved': True}))\n")
    env = dict(os.environ, PYTHONPATH=clone,
               PYTHONDONTWRITEBYTECODE="1")
    proc = subprocess.Popen(
        [sys.executable, "-c", child_code], cwd=clone, env=env,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        t0 = time.time()
        while not os.path.exists(ready):
            if time.time() - t0 > 120:
                raise TimeoutError("stale child never ready")
            time.sleep(0.05)
        importer = Program(owner=owner)
        imp = exchange.import_packet(importer, _packet())
        pid = imp["pid"]
        open(go, "w").write("go")
        out, err = proc.communicate(timeout=300)
    finally:
        if proc.poll() is None:
            proc.kill()
        for f in (ready, go):
            if os.path.exists(f):
                os.remove(f)
    sj = json.loads(out.strip().splitlines()[-1]) if out.strip() \
        else {}
    _rec("Q6: cross-process stale child saved without error",
         sj.get("saved") is True, f"{sj} stderr={err[-200:]}")
    st = exchange._durable_import_state(owner, pid)
    _rec("Q6: X4 hybrid does NOT recur (import fully preserved)",
         st["proposal_present"] and st["seed_present"]
         and st["receipts_count"] == 2, str(st))
    _cleanup(owner)

    # ---- Q7: independent-owner control.
    owner_a, owner_b = "Q1IndepA", "Q1IndepB"
    _cleanup(owner_a)
    _cleanup(owner_b)
    pa = Program(owner=owner_a)
    impa = exchange.import_packet(pa, _packet())
    bytes_a = _file_bytes(_program_path(owner_a))
    pb = Program(owner=owner_b)
    impb = exchange.import_packet(pb, _packet())
    _rec("Q7: same packet lands FRESH for an independent owner",
         impb.get("ok") is True and impb.get("replay") is False
         and label_count(pb, "q1-idea") == 1, str(impb))
    pb.save()
    _rec("Q7: owner B's save never touches owner A's state",
         _file_bytes(_program_path(owner_a)) == bytes_a)
    _cleanup(owner_a)
    _cleanup(owner_b)

    # ---- Q8: recovery agreement — an import completed through
    # load-boundary recovery is the same import to the witness.
    owner = "Q1Recover"
    _cleanup(owner)
    p = Program(owner=owner)
    with _BrokenJournalUnlink():
        imp1 = exchange.import_packet(p, _packet())
    pid1 = imp1["pid"]
    p2 = persist_rest.load(owner, activate=False)
    imp2 = exchange.import_packet(p2, _packet())
    _rec("Q8: post-recovery duplicate replays the original pid",
         imp2.get("ok") is True and imp2.get("replay") is True
         and imp2.get("pid") == pid1, str(imp2))
    _rec("Q8: still exactly one copy after recovery + replay",
         label_count(p2, "q1-idea") == 1)
    _cleanup(owner)

    # ---- Q9: preservation impossible -> typed refusal, no bytes.
    owner = "Q1FailClosed"
    _cleanup(owner)
    stale = Program(owner=owner)
    importer = Program(owner=owner)
    exchange.import_packet(importer, _packet())
    before = _file_bytes(_program_path(owner))
    real_raw = exchange._raw_state_files

    def _boom(_owner):
        raise RuntimeError("injected durable read failure")

    exchange._raw_state_files = _boom
    err = None
    try:
        stale.save()
    except Exception as e:  # noqa: BLE001 - verdict recorded below
        err = e
    finally:
        exchange._raw_state_files = real_raw
    _rec("Q9: unpreservable stale save refuses TYPED pre-byte",
         StaleWriterSaveError is not None
         and isinstance(err, StaleWriterSaveError), repr(err))
    _rec("Q9: refused save changed no durable bytes",
         _file_bytes(_program_path(owner)) == before)
    _cleanup(owner)

    # ---- Q10: Director correction 7203516785 — a PRESENT but
    # malformed exchange section (here: the entries container is
    # a list, not an object) is unreadable durable state, not
    # zero records. With a live proposal, the stale save refuses
    # typed pre-byte; the source bytes stay untouched. Control:
    # with no live proposal, the same shape is outside this
    # boundary's scope and the stale save proceeds.
    owner = "Q1Shell"
    _cleanup(owner)
    stale = Program(owner=owner)
    importer = Program(owner=owner)
    imp = exchange.import_packet(importer, _packet())
    pid = imp["pid"]
    path = _program_path(owner)
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    data["exchange_seeds"]["entries"] = ["not", "an", "object"]
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f)
    before = _file_bytes(path)
    err = None
    try:
        stale.save()
    except Exception as e:  # noqa: BLE001 - verdict recorded below
        err = e
    _rec("Q10: present malformed exchange section + live proposal "
         "-> stale save refuses TYPED pre-byte",
         StaleWriterSaveError is not None
         and isinstance(err, StaleWriterSaveError), repr(err))
    _rec("Q10: refused save left the source bytes untouched",
         _file_bytes(path) == before)
    fresh = Program(owner=owner)
    fresh.nursery.reject(pid)
    fresh.nursery.clear_rejected()
    err2 = None
    try:
        stale.save()
    except Exception as e:  # noqa: BLE001 - verdict recorded below
        err2 = e
    _rec("Q10: same malformed shape with NO live proposal is out "
         "of scope — stale save proceeds",
         err2 is None, repr(err2))
    _cleanup(owner)

    # ---- Q11: Critic P1 (review 4713412892, verified real) —
    # preservation must survive BOUNDED SERIALIZATION. The stale
    # instance carries a full receipts section (200) bound to
    # cleared rejected proposals; a second instance's live import
    # carries 2 receipts. With the live entries' timestamps
    # pinned oldest (the deterministic form of the review's
    # equal-timestamp tie), serializer retention would drop the
    # just-preserved live receipts at the save — so the stale
    # save refuses typed pre-byte and the import's durable
    # receipts survive intact.
    owner = "Q1Cap"
    _cleanup(owner)

    def _big_packet(label, n):
        pkt = _packet(label=label)
        pkt["receipts"] = [
            {"origin": f"cap:{label}-{j}", "guess": f"g{j}",
             "test_method": "m", "result": "r", "mirror": "mi",
             "outcome": "o"} for j in range(n)]
        return pkt

    stale = Program(owner=owner)
    for i in range(4):
        impf = exchange.import_packet(
            stale, _big_packet(f"cap-fill-{i}", 50))
        stale.nursery.reject(impf["pid"])
        stale.nursery.clear_rejected()
    importer = Program(owner=owner)
    imp = exchange.import_packet(importer, _packet(label="cap-live"))
    pid = imp["pid"]
    path = _program_path(owner)
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    for e in data["exchange_receipts"]["entries"].values():
        if e.get("pid") == pid:
            e["ts"] = "2000-01-01T00:00:00Z"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f)
    before = _file_bytes(path)
    err = None
    try:
        stale.save()
    except Exception as e:  # noqa: BLE001 - verdict recorded below
        err = e
    _rec("Q11: full-section stale save that would drop live "
         "receipts at serialization refuses TYPED pre-byte",
         StaleWriterSaveError is not None
         and isinstance(err, StaleWriterSaveError), repr(err))
    _rec("Q11: refused save changed no durable bytes",
         _file_bytes(path) == before)
    st = exchange._durable_import_state(owner, pid)
    _rec("Q11: live import's durable receipts survive intact (2)",
         st["proposal_present"] and st["seed_present"]
         and st["receipts_count"] == 2, str(st))
    _cleanup(owner)

    # ---- Q12: corrupt-bytes repair posture (the DCC-XVII / TD-1
    # contract, following _persisted_bindings' precedent beside
    # the check): whole-file unparseable durable state carries
    # no READABLE exchange record to preserve, and a live
    # instance's save over it is the established repair — not a
    # stale-writer refusal. (Q9's refusal class is a read failure
    # with no corrupt file.)
    owner = "Q1Repair"
    _cleanup(owner)
    p = Program(owner=owner)
    exchange.import_packet(p, _packet())
    path = _program_path(owner)
    with open(path, "wb") as f:
        f.write(b"\xff\xfe not json")
    err = None
    try:
        p.save()
    except Exception as e:  # noqa: BLE001 - verdict recorded below
        err = e
    _rec("Q12: save over whole-file-corrupt durable state "
         "proceeds (repair posture, no stale-writer refusal)",
         err is None, repr(err))
    _cleanup(owner)

    # ---- Q13: Director correction 7205885026 — a REAL
    # OSError-class read failure (a genuine OSError instance,
    # the class a temporary I/O failure delivers) is NOT the
    # corrupt-bytes repair case: it proves nothing about the
    # durable records the intact program file holds, so the
    # stale save refuses typed pre-byte and the import's
    # durable records survive. (The pre-correction handler
    # returned for EVERY OSError — this is the exact hole.)
    owner = "Q1IOErr"
    _cleanup(owner)
    stale = Program(owner=owner)
    importer = Program(owner=owner)
    imp = exchange.import_packet(importer, _packet())
    pid = imp["pid"]
    before = _file_bytes(_program_path(owner))
    real_raw = exchange._raw_state_files

    def _io_boom(_owner):
        raise OSError(5, "simulated transient I/O failure")

    exchange._raw_state_files = _io_boom
    err = None
    try:
        stale.save()
    except Exception as e:  # noqa: BLE001 - verdict recorded below
        err = e
    finally:
        exchange._raw_state_files = real_raw
    _rec("Q13: OSError-class durable read failure -> stale "
         "save refuses TYPED pre-byte",
         StaleWriterSaveError is not None
         and isinstance(err, StaleWriterSaveError), repr(err))
    _rec("Q13: refused save changed no durable bytes",
         _file_bytes(_program_path(owner)) == before)
    st = exchange._durable_import_state(owner, pid)
    _rec("Q13: the import's durable records survive intact",
         st["proposal_present"] and st["seed_present"]
         and st["receipts_count"] == 2, str(st))
    _cleanup(owner)

    # ---- Q14: Director correction 7205885026 — a FAILED
    # NURSERY READ (real corrupt nursery bytes, no injection)
    # over INTACT durable program records: nursery evidence is
    # unavailable, which is not corruption of the program file
    # being repaired — preservation cannot be established, so
    # the stale save refuses typed pre-byte and the program
    # file's durable records stay exactly as they were.
    owner = "Q1NursFail"
    _cleanup(owner)
    stale = Program(owner=owner)
    importer = Program(owner=owner)
    imp = exchange.import_packet(importer, _packet())
    pid = imp["pid"]
    before = _file_bytes(_program_path(owner))
    with open(owner_nursery_path(owner), "wb") as f:
        f.write(b"\xff\xfe not json")
    err = None
    try:
        stale.save()
    except Exception as e:  # noqa: BLE001 - verdict recorded below
        err = e
    _rec("Q14: failed nursery read + intact durable program "
         "records -> stale save refuses TYPED pre-byte",
         StaleWriterSaveError is not None
         and isinstance(err, StaleWriterSaveError), repr(err))
    _rec("Q14: refused save changed no durable bytes",
         _file_bytes(_program_path(owner)) == before)
    with open(_program_path(owner), encoding="utf-8") as f:
        prog_data = json.load(f)
    _rec("Q14: the program file's durable seed record for the "
         "live import is still on disk",
         any(e.get("pid") == pid for e in
             prog_data.get("exchange_seeds", {})
             .get("entries", {}).values()
             if isinstance(e, dict)))
    _cleanup(owner)

    # ---- W1/W2/W3 recovery windows (see module docstring).
    from form.owner_state_lock import (
        OwnerLockBusy, owner_state_lock)

    def _read_json(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)

    def _write_json(path, data):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)

    def _retained_import(owner, packet=None):
        """Real import whose journal disposal fails once, leaving
        a complete import + retained journal on disk."""
        _cleanup(owner)
        p = Program(owner=owner)
        with _BrokenJournalUnlink():
            imp = exchange.import_packet(p, packet or _packet())
        journal = _read_json(exchange._import_journal_path(owner))
        return p, imp, journal

    def _make_partial(owner, pid):
        """Delete the seed leg from the program file: the
        journaled import is now partial, recovery must remove."""
        path = _program_path(owner)
        data = _read_json(path)
        entries = data["exchange_seeds"]["entries"]
        for k in [k for k, e in entries.items()
                  if isinstance(e, dict) and e.get("pid") == pid]:
            del entries[k]
        _write_json(path, data)

    # W1a: a cooperating canonical writer (owner_state_lock +
    # write, the persist_rest.save shape) arriving DURING
    # recovery waits for the lock; its marker survives and the
    # partial pid is removed. Pre-fix recovery held no lock, so
    # the writer committed mid-recovery and the whole-dict
    # write-back erased the marker (silent data loss).
    owner = "W1Save"
    _p, imp, _j = _retained_import(owner)
    pid = imp["pid"]
    _make_partial(owner, pid)
    from form.dell_matrix import atomic_write as _aw
    real_aw = _aw.atomic_write_json
    writer_state = {}

    def _cooperating_writer():
        with owner_state_lock(owner):
            path = _program_path(owner)
            data = _read_json(path)
            data["w123_marker"] = "present"
            _write_json(path, data)
        writer_state["done"] = True

    def _seam_write(path, data, *a, **k):
        if "thread" not in writer_state:
            t = threading.Thread(target=_cooperating_writer)
            writer_state["thread"] = t
            t.start()
            t.join(timeout=1.0)
            writer_state["done_during"] = bool(
                writer_state.get("done"))
        return real_aw(path, data, *a, **k)

    _aw.atomic_write_json = _seam_write
    try:
        outcome = exchange.recover_exchange_import(owner)
    finally:
        _aw.atomic_write_json = real_aw
    writer_state["thread"].join(timeout=30)
    final = _read_json(_program_path(owner))
    st = exchange._durable_import_state(owner, pid)
    _rec("W1a: cooperating writer waits during recovery, then "
         "its marker survives; partial pid removed",
         outcome == "removed"
         and writer_state.get("done_during") is False
         and writer_state.get("done") is True
         and final.get("w123_marker") == "present"
         and not st["proposal_present"] and not st["seed_present"]
         and st["receipts_count"] == 0,
         f"outcome={outcome} writer={writer_state} st={st}")
    _cleanup(owner)

    # W1b: marker committed BEFORE recovery is present after.
    owner = "W1Before"
    _p, imp, _j = _retained_import(owner)
    pid = imp["pid"]
    _make_partial(owner, pid)
    path = _program_path(owner)
    data = _read_json(path)
    data["w123_marker"] = "before"
    _write_json(path, data)
    outcome = exchange.recover_exchange_import(owner)
    _rec("W1b: marker committed before recovery survives it",
         outcome == "removed"
         and _read_json(path).get("w123_marker") == "before",
         f"outcome={outcome}")
    _cleanup(owner)

    # W2a: disposal is idempotent — absent journal is disposed.
    owner = "W2Clear"
    _cleanup(owner)
    err = None
    try:
        clears = [exchange._clear_import_journal(owner),
                  exchange._clear_import_journal(owner)]
        exchange._dispose_import_journal(owner, "removed")
        exchange._dispose_import_journal(owner, "removed")
    except Exception as e:  # noqa: BLE001 - verdict recorded below
        err, clears = e, []
    _rec("W2a: clear/dispose of an absent journal succeeds twice",
         err is None and clears == [True, True],
         f"clears={clears} err={err!r}")
    _rec("W2a: absent journal reads as None (ENOENT, not error)",
         exchange._read_import_journal(owner) is None)
    _cleanup(owner)

    # W2b: two concurrent recoverers both succeed — one resolves
    # the journal, the other re-reads under the lock and finds
    # none. Partial ("removed") and complete ("completed") forms.
    for owner, partial, first in (("W2Race", True, "removed"),
                                  ("W2RaceDone", False, "completed")):
        _p, imp, _j = _retained_import(owner)
        if partial:
            _make_partial(owner, imp["pid"])
        outcomes, errors = [], []

        def _recover():
            try:
                outcomes.append(
                    exchange.recover_exchange_import(owner))
            except Exception as e:  # noqa: BLE001
                errors.append(e)

        threads = [threading.Thread(target=_recover)
                   for _ in range(2)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=60)
        _rec(f"W2b: two concurrent recoverers ({first}) both "
             "succeed, exactly one resolves the journal",
             not errors and sorted(outcomes) == sorted([first,
                                                        "none"]),
             f"outcomes={outcomes} errors={errors!r}")
        _cleanup(owner)

    # W2c: a NON-ENOENT disposal failure still raises with
    # journal_retained=True (DIR-F12 separate-fact law), and a
    # later recovery retries disposal successfully.
    owner = "W2Fail"
    _p, imp, _j = _retained_import(owner)
    _make_partial(owner, imp["pid"])
    err = None
    with _BrokenJournalUnlink():
        try:
            exchange.recover_exchange_import(owner)
        except Exception as e:  # noqa: BLE001
            err = e
    _rec("W2c: non-ENOENT disposal failure raises, journal "
         "retained for retry",
         isinstance(err, exchange.ExchangeError)
         and err.details.get("journal_retained") is True
         and os.path.isfile(exchange._import_journal_path(owner)),
         repr(err))
    outcome = exchange.recover_exchange_import(owner)
    _rec("W2c: retry after disposal failure resolves cleanly",
         outcome == "already_absent"
         and not os.path.isfile(
             exchange._import_journal_path(owner)),
         f"outcome={outcome}")
    _cleanup(owner)

    # W2d: disposal refuses a stranger's journal (import_id
    # identity check); the journal survives for its owner.
    owner = "W2Stranger"
    _p, imp, journal = _retained_import(owner)
    err = None
    try:
        exchange._dispose_import_journal(
            owner, "completed", import_id="stranger-import-id")
    except Exception as e:  # noqa: BLE001
        err = e
    _rec("W2d: stranger import_id journal is NOT deleted",
         isinstance(err, exchange.ExchangeError)
         and err.details.get("journal_retained") is True
         and os.path.isfile(exchange._import_journal_path(owner)),
         repr(err))
    outcome = exchange.recover_exchange_import(owner)
    _rec("W2d: rightful recovery still resolves the journal",
         outcome == "completed"
         and not os.path.isfile(
             exchange._import_journal_path(owner)),
         f"outcome={outcome}")
    _cleanup(owner)

    # W2d-legacy: a journal without import_id (legacy shape)
    # falls back to plain disposal and recovery completes.
    owner = "W2Legacy"
    _p, imp, journal = _retained_import(owner)
    jpath = exchange._import_journal_path(owner)
    legacy = _read_json(jpath)
    legacy.pop("import_id", None)
    _write_json(jpath, legacy)
    outcome = exchange.recover_exchange_import(owner)
    _rec("W2d: legacy journal without import_id recovers "
         "(fallback disposal)",
         outcome == "completed" and not os.path.isfile(jpath),
         f"outcome={outcome}")
    _cleanup(owner)

    # W3a: recovery arriving at the import's final-save seam is
    # excluded by the lock import holds; ok=True with all three
    # legs durable, and the recovery then finds no journal.
    owner = "W3Block"
    _cleanup(owner)
    p = Program(owner=owner)
    real_save = p.save
    seam = {}

    def _save_with_recovery(*a, **k):
        if "thread" not in seam:
            def _recover():
                seam["outcome"] = \
                    exchange.recover_exchange_import(owner)
            t = threading.Thread(target=_recover)
            seam["thread"] = t
            t.start()
            t.join(timeout=1.0)
            seam["done_during"] = "outcome" in seam
        return real_save(*a, **k)

    p.save = _save_with_recovery
    imp = exchange.import_packet(p, _packet())
    seam["thread"].join(timeout=30)
    st = exchange._durable_import_state(owner, imp["pid"])
    _rec("W3a: recovery at final-save seam waits; import ok=True "
         "with proposal+seed+receipts durable",
         imp.get("ok") is True
         and imp.get("journal_retained") is False
         and seam.get("done_during") is False
         and seam.get("outcome") == "none"
         and st["proposal_present"] and st["seed_present"]
         and st["receipts_count"] == 2,
         f"imp={imp} seam={seam} st={st}")
    _cleanup(owner)

    # W3b: proposal deleted after the final save, before the
    # post-save verify (a non-cooperating writer — the lock
    # cannot prevent it, H1): ok=True must NOT return; the
    # failure is _fail_import-shaped with compensation reported.
    owner = "W3Verify"
    _cleanup(owner)
    p = Program(owner=owner)
    real_save = p.save
    deleted = {}

    def _save_then_delete(*a, **k):
        result = real_save(*a, **k)
        if not deleted:
            npath = owner_nursery_path(owner)
            ndata = _read_json(npath)
            for key in [k2 for k2, v in ndata.items()
                        if isinstance(v, dict)
                        and v.get("label") == "q1-idea"]:
                del ndata[key]
                deleted["pid"] = key
            _write_json(npath, ndata)
        return result

    p.save = _save_then_delete
    err = None
    try:
        exchange.import_packet(p, _packet())
    except Exception as e:  # noqa: BLE001
        err = e
    st = exchange._durable_import_state(
        owner, deleted.get("pid", ""))
    _rec("W3b: proposal gone at post-save verify -> no ok=True, "
         "typed post_save_verify failure, compensated",
         isinstance(err, exchange.ExchangeError)
         and err.details.get("stage") == "post_save_verify"
         and err.details.get("compensation") == "complete"
         and err.details.get("journal_retained") is False
         and not st["proposal_present"] and not st["seed_present"]
         and st["receipts_count"] == 0,
         f"err={err!r} details="
         f"{getattr(err, 'details', None)} st={st}")
    _cleanup(owner)

    # W3c: journal-clear failure after a VERIFIED landing stays
    # ok=True with journal_retained=True (DIR-F12); the next
    # load resolves it "completed" with zero state change and
    # the duplicate still replays.
    owner = "W3Retain"
    p, imp, _j = _retained_import(owner)
    pid = imp["pid"]
    _rec("W3c: verified landing + clear failure -> ok=True, "
         "journal_retained=True",
         imp.get("ok") is True
         and imp.get("journal_retained") is True, str(imp))
    prog_bytes = _file_bytes(_program_path(owner))
    nurs_bytes = _file_bytes(owner_nursery_path(owner))
    p2 = persist_rest.load(owner, activate=False)
    _rec("W3c: next load resolves retained journal with zero "
         "state change",
         not os.path.isfile(exchange._import_journal_path(owner))
         and _file_bytes(_program_path(owner)) == prog_bytes
         and _file_bytes(owner_nursery_path(owner)) == nurs_bytes)
    imp2 = exchange.import_packet(p2, _packet())
    _rec("W3c: replay intact after retained-journal recovery",
         imp2.get("ok") is True and imp2.get("replay") is True
         and imp2.get("pid") == pid, str(imp2))
    _cleanup(owner)

    # W0a: no journal + lock held elsewhere -> "none", no block
    # (clean loads stay lock-free).
    owner = "W0None"
    _cleanup(owner)
    held, release = threading.Event(), threading.Event()

    def _hold_lock():
        with owner_state_lock(owner):
            held.set()
            release.wait(timeout=30)

    holder = threading.Thread(target=_hold_lock)
    holder.start()
    held.wait(timeout=30)
    t0 = time.time()
    outcome = exchange.recover_exchange_import(owner)
    elapsed = time.time() - t0
    release.set()
    holder.join(timeout=30)
    _rec("W0a: no journal + lock held -> 'none' without blocking",
         outcome == "none" and elapsed < 2.0,
         f"outcome={outcome} elapsed={elapsed:.2f}")
    _cleanup(owner)

    # W0b: malformed journal still raises, evidence retained;
    # ambiguous journaled intent still refuses to guess.
    owner = "W0Bad"
    _cleanup(owner)
    jpath = exchange._import_journal_path(owner)
    os.makedirs(os.path.dirname(jpath), exist_ok=True)
    with open(jpath, "wb") as f:
        f.write(b"\xff\xfe not json")
    err = None
    try:
        exchange.recover_exchange_import(owner)
    except Exception as e:  # noqa: BLE001
        err = e
    _rec("W0b: malformed journal raises, evidence retained",
         isinstance(err, exchange.ExchangeError)
         and os.path.isfile(jpath), repr(err))
    _cleanup(owner)

    owner = "W0Ambig"
    _cleanup(owner)
    p = Program(owner=owner)
    exchange.import_packet(p, _packet())
    with _BrokenJournalUnlink():
        exchange.import_packet(
            p, _packet(created="2026-11-27T00:00:00Z"))
    jpath = exchange._import_journal_path(owner)
    journal = _read_json(jpath)
    journal["pid"] = None
    _write_json(jpath, journal)
    err = None
    try:
        exchange.recover_exchange_import(owner)
    except Exception as e:  # noqa: BLE001
        err = e
    _rec("W0b: ambiguous journaled intent refuses to guess",
         isinstance(err, exchange.ExchangeError)
         and "multiple proposals" in str(err)
         and os.path.isfile(jpath), repr(err))
    _cleanup(owner)

    # W0c: journal present + lock held past the bounded wait ->
    # OwnerLockBusy, zero bytes changed; recovery then succeeds
    # once the lock frees.
    owner = "W0Busy"
    _p, imp, _j = _retained_import(owner)
    _make_partial(owner, imp["pid"])
    before = {path: _file_bytes(path) for path in
              (_program_path(owner), owner_nursery_path(owner),
               exchange._import_journal_path(owner))}
    held, release = threading.Event(), threading.Event()

    def _hold_lock2():
        with owner_state_lock(owner):
            held.set()
            release.wait(timeout=30)

    holder = threading.Thread(target=_hold_lock2)
    holder.start()
    held.wait(timeout=30)
    err = None
    try:
        exchange.recover_exchange_import(owner, _timeout=0.3)
    except Exception as e:  # noqa: BLE001
        err = e
    unchanged = all(_file_bytes(path) == data
                    for path, data in before.items())
    release.set()
    holder.join(timeout=30)
    outcome = exchange.recover_exchange_import(owner)
    _rec("W0c: journal + lock past timeout -> OwnerLockBusy, "
         "zero bytes changed, then recovery succeeds",
         isinstance(err, OwnerLockBusy) and unchanged
         and outcome == "removed",
         f"err={err!r} unchanged={unchanged} outcome={outcome}")
    _cleanup(owner)

    passed = sum(1 for _, ok, _ in RESULTS if ok)
    for name, ok, detail in RESULTS:
        print(f"[{'PASS' if ok else 'FAIL'}] {name}"
              + (f" | {detail}" if detail and not ok else ""))
    print(f"Q1_DUPLICATE_IMPORT: {passed}/{len(RESULTS)}")
    return passed == len(RESULTS)


def smoke() -> bool:
    return main()


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
