"""Owner-state lock — the single concurrency authority for
canonical Program state (TD-1-R2, Director directive 2026-11-04).

One kernel-held lock per owner, taken around the transactions
that validate and replace the owner's canonical state file:
unit binding (form.mandell.unit_binding) and ordinary Program
saves (form.persist_rest.save). Before R2, R1's fingerprint gate
was an optimistic version check — the comparison and the final
replacement were separate moments, and two writers could both
pass the comparison before either saved. The lock closes that
window: validation and replacement happen inside one enforceable
owner-scoped transaction.

Mechanics, chosen against silent downgrade (AGENTS SS31.2):

  * The lock is an flock(2)-style kernel lock on a per-owner lock
    file beside the canonical state file. The file is NEVER
    unlinked: unlinking a lock file splits the lock across inodes
    and silently re-opens the race. Kernel-held means a holder
    that dies — including SIGKILL — releases automatically; there
    is no stale-lock guessing game and no pid-file archaeology.
  * Acquisition is bounded: LOCK_TIMEOUT_S seconds of polling,
    then OwnerLockBusy. An unbounded wait would turn contention
    into a hang; a zero wait would turn normal contention into
    spurious failures. The bound is part of the contract.
  * If no kernel lock mechanism is available on the platform,
    acquisition fails closed with OwnerLockUnavailable — it never
    falls back to running unlocked.
  * Re-entrancy is per process+thread and token-free: the kernel
    lock is held once; nested acquisitions by the same thread
    join by depth count. Different threads/processes contend for
    real.

Same-machine, same-filesystem scope only: no multi-host
coordination is claimed (mirroring atomic_write's own boundary).
"""
from __future__ import annotations

import os
import threading
import time
from contextlib import contextmanager

LOCK_TIMEOUT_S = 10.0
_POLL_S = 0.02

try:
    import fcntl as _fcntl
except ImportError:  # pragma: no cover - non-POSIX platform
    _fcntl = None
try:
    import msvcrt as _msvcrt
except ImportError:  # pragma: no cover - non-Windows platform
    _msvcrt = None


class OwnerLockBusy(Exception):
    """The owner-state lock was still held when the bounded
    acquisition wait expired. Nothing was mutated."""


class OwnerLockUnavailable(Exception):
    """No kernel lock mechanism is available on this platform.
    Raised instead of ever proceeding unlocked."""


_local = threading.local()


def _held() -> dict:
    held = getattr(_local, "held", None)
    if held is None:
        held = {}
        _local.held = held
    return held


def lock_path_for(owner: str) -> str:
    """The lock file for an owner: in the state directory's
    `.locks/` subfolder, named from the canonical state file via
    the same single authority (persist._path). Never unlinked by
    this module. The subfolder keeps owner-cleanup contracts
    intact: suites that remove an owner's `program_<owner>*`
    files are not silently handed a new residue class (found by
    regression, TD-1-R2)."""
    from form.persist import _STATE_DIR, _path
    folder = os.path.join(_STATE_DIR, ".locks")
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder,
                        os.path.basename(_path(owner)) + ".lock")


def _acquire_fd(fd: int, path: str, timeout: float) -> None:
    deadline = time.monotonic() + timeout
    while True:
        try:
            if _fcntl is not None:
                _fcntl.flock(fd, _fcntl.LOCK_EX | _fcntl.LOCK_NB)
                return
            if _msvcrt is not None:
                os.lseek(fd, 0, os.SEEK_SET)
                _msvcrt.locking(fd, _msvcrt.LK_NBLCK, 1)
                return
            raise OwnerLockUnavailable(
                "no kernel lock mechanism (fcntl/msvcrt) available; "
                "refusing to proceed unlocked")
        except BlockingIOError:
            if time.monotonic() >= deadline:
                raise OwnerLockBusy(
                    f"owner-state lock {path!r} still held after "
                    f"{timeout:.1f}s; refusing rather than waiting "
                    f"unboundedly")
            time.sleep(_POLL_S)
        except OSError:
            if time.monotonic() >= deadline:
                raise OwnerLockBusy(
                    f"owner-state lock {path!r} still held after "
                    f"{timeout:.1f}s; refusing rather than waiting "
                    f"unboundedly")
            time.sleep(_POLL_S)


def _release_fd(fd: int) -> None:
    try:
        if _fcntl is not None:
            _fcntl.flock(fd, _fcntl.LOCK_UN)
        elif _msvcrt is not None:
            os.lseek(fd, 0, os.SEEK_SET)
            _msvcrt.locking(fd, _msvcrt.LK_UNLCK, 1)
    finally:
        os.close(fd)


def session_lock_path_for(owner: str, purpose: str = "execute") -> str:
    """The per-owner SESSION lock file (U3b C1): same `.locks/`
    folder and same never-unlink law as the transaction lock,
    distinct file so a session-long hold does not block ordinary
    owner saves. Named from the sanitized owner via the same
    single authority (persist._safe_owner)."""
    from form.persist import _STATE_DIR, _safe_owner
    folder = os.path.join(_STATE_DIR, ".locks")
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, f"{purpose}_{_safe_owner(owner)}.lock")


class OwnerSessionLock:
    """A held per-owner session lock. release() is idempotent;
    process death releases via the kernel, as with the
    transaction lock."""

    def __init__(self, fd: int, path: str):
        self._fd = fd
        self.path = path

    def release(self) -> None:
        if self._fd is not None:
            fd, self._fd = self._fd, None
            _release_fd(fd)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.release()
        return False


def acquire_owner_session_lock(owner: str,
                               purpose: str = "execute"
                               ) -> OwnerSessionLock:
    """Take the owner's session lock for `purpose`, non-blocking.

    Deliberately NOT the transaction lock and NOT re-entrant:
    a second live session for the same owner — same process,
    same thread, or another process — contends for real and
    raises OwnerLockBusy immediately (C1: refuse, zero
    mutation, no waiting). The transaction lock above cannot
    serve here: its same-thread re-entrant join would admit
    the second session, and a session-long hold would block
    every ordinary owner save for the session's life.

    Lock order: the session lock is OUTER. It is acquired at
    session construction / execute boundary, before any
    transaction lock is taken inside the session (load, seal,
    persist); no path acquires it while holding the
    transaction lock, so the order session -> transaction is
    acyclic by construction.

    Raises OwnerLockUnavailable when no kernel mechanism
    exists — fail closed, never proceed unlocked.
    """
    if _fcntl is None and _msvcrt is None:
        raise OwnerLockUnavailable(
            "no kernel lock mechanism (fcntl/msvcrt) available; "
            "refusing to proceed unlocked")
    path = session_lock_path_for(owner, purpose)
    fd = os.open(path, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        _acquire_fd(fd, path, timeout=0.0)
    except BaseException:
        os.close(fd)
        raise
    return OwnerSessionLock(fd, path)


@contextmanager
def owner_state_lock(owner: str, timeout: float = None):
    """Hold the owner's state lock for one transaction.

    Yields the lock path. Raises OwnerLockBusy (bounded wait
    exhausted) or OwnerLockUnavailable (no kernel mechanism) —
    in both cases the caller's transaction must not proceed.
    """
    if timeout is None:
        timeout = LOCK_TIMEOUT_S
    path = lock_path_for(owner)
    held = _held()
    entry = held.get(path)
    if entry is not None:
        entry[1] += 1
        try:
            yield path
        finally:
            entry[1] -= 1
        return
    fd = os.open(path, os.O_CREAT | os.O_RDWR, 0o644)
    try:
        _acquire_fd(fd, path, timeout)
    except BaseException:
        os.close(fd)
        raise
    held[path] = [fd, 1]
    try:
        yield path
    finally:
        held.pop(path, None)
        _release_fd(fd)


@contextmanager
def file_transaction_lock(path: str, timeout: float = None):
    """Hold the kernel lock for one store file's load-modify-save
    transaction (dock stores, DOCK-10).

    Same law as owner_state_lock — kernel-held, bounded wait,
    fail-closed without a lock mechanism, same-thread re-entrant —
    but the lock file lives in a `.locks/` folder beside the store
    file (the store may sit in a host-supplied state dir, not the
    canonical one) and is never unlinked. Callers must load AFTER
    acquiring: a record loaded before the lock is stale evidence,
    and saving it can resurrect a concurrent revocation."""
    if timeout is None:
        timeout = LOCK_TIMEOUT_S
    store_path = os.path.abspath(path)
    folder = os.path.join(os.path.dirname(store_path), ".locks")
    os.makedirs(folder, exist_ok=True)
    lock_path = os.path.join(
        folder, os.path.basename(store_path) + ".lock")
    held = _held()
    entry = held.get(lock_path)
    if entry is not None:
        entry[1] += 1
        try:
            yield lock_path
        finally:
            entry[1] -= 1
        return
    fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o644)
    try:
        _acquire_fd(fd, lock_path, timeout)
    except BaseException:
        os.close(fd)
        raise
    held[lock_path] = [fd, 1]
    try:
        yield lock_path
    finally:
        held.pop(lock_path, None)
        _release_fd(fd)


def write_json_atomic(path: str, data) -> None:
    """Replace `path` with `data` as JSON, atomically.

    The temp name is unique per writer (pid + random): a shared
    '<path>.tmp' lets concurrent writers interleave bytes into one
    temp file and replace each other's half-written store (DOCK-10).
    Callers hold file_transaction_lock for load-modify-save; this
    helper only guarantees no torn/interleaved file is published."""
    import json
    import secrets
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    tmp = f"{path}.tmp.{os.getpid()}.{secrets.token_hex(8)}"
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(data, indent=2, sort_keys=True))
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
