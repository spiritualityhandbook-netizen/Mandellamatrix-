#!/usr/bin/env python3
"""U4 — governed adapter registry + first Class-1 adapter.

Design authority: universal dock design sections 1, 6 (U4), 8.
Registration is a trusted-host act, never a guest tool: a declaration
must pass the U0 validator, Class 4 is refused at the registry door,
and version changes are attenuation-only — a new version may narrow
permissions, side effects, bounds, served Dells, capabilities, or
adapter config, but widening any of them requires a new owner grant
record issued by the bound owner. Same-version declaration changes
are refused (version pinning: a changed declaration is a new version).

The first Class-1 adapter is filesystem read-only: one host-scoped
root, relative paths only, traversal and any symlink component
refused, size/entry bounds refuse whole, read-back verification
re-reads the bytes and compares sha256 before content is returned
(verification never trusts a single read's say-so). Side effects are
enumerated read_only; recovery is none_needed_read_only, stated in
the declaration, not implied.

Every adapter call leaves a receipt (returned to the caller and
appended to the owner-scoped adapter receipt log) — including calls
refused before dispatch (unknown adapter, undeclared capability,
malformed arguments) and refused register/unregister host acts, so
probing for adapters leaves evidence. Registry listing and manifest
reads are not adapter calls and are not receipted; that boundary is
stated here rather than implied by an every-call claim. A read-tier
call writes only its own receipt — never program or Nursery state.

Declaration and driver are bound: the only live driver is the
filesystem adapter, so a declaration registers only when it names
that adapter, its class/provider/capabilities, and bounds exactly
equal to the bound driver's config. A declaration with no live
driver (including Class-3/gui-profile computer-use declarations,
for which no driver exists) is refused, never published as a door
that cannot serve. Filesystem confinement refuses hardlinks
(st_nlink > 1: an in-root name for an outside inode is still
outside), credential-shaped filenames (.env*, *.pem/*.key
(including embedded, e.g. private.key.txt), id_*, *credential*,
token/auth/password name components, .ssh/.aws/.gnupg/.git
components) even inside the root, and opens component-wise
via dir_fd + O_NOFOLLOW so a path swapped after checking cannot redirect the read. The filesystem
root itself ("/") is refused as a scoped root.
Adapter findings reach state only as PENDING Nursery proposals via
the U2 propose path (see session.GuestDock); the adapter itself has
no write path into Mandellamatrix state.

Unregister is the reverse-half: capabilities unlist immediately,
later calls refuse typed, past receipts remain readable, and the
unwind itself is receipted.

Persisted-record integrity (A15-05): a registered record carries
an integrity hash over adapter_id+version+declaration+config, and
the host register act anchors that same hash in the hash-chained
adapter receipt log (prev_hash/hash on every receipt). Serving
re-verifies record hash, anchor presence, and the chain segment
from the anchor to the tail; a single-file edit of the registry
(root moved, bounds widened, record hash recomputed) or of a
receipt row refuses typed instead of serving. This is tamper-
EVIDENCE, not tamper-proof: hashes are unkeyed, so a writer who
coherently rewrites registry and receipt chain together defeats
it — that writer already holds owner state, and a secret-keyed
boundary (key custody outside the state dir) is a separate
owner decision, not silently invented here. No second authority
is created: the anchor is the existing register receipt. Legacy
records without an anchor refuse until the host re-registers the
identical declaration+config (the migration/re-anchor act);
unregister remains available on a tampered record as recovery.
Confinement remainder (DOCK-08): the scoped root is pinned by an
open dir_fd at construction, so renaming/swapping the root path
afterwards cannot redirect reads into a different directory; and
the declared bounds.timeout_s is enforced at call time (deadline
checks between read chunks / listing entries, any result arriving
past the deadline withheld as timeout_exceeded, still receipted).
In-process residual, stated: one blocking syscall cannot be
preempted; a subprocess worker (R03) is its own circuit.
Receipt-append or registry-save disk failure is a typed refusal
everywhere, content withheld, with register/unregister leaving
no partial mutation (preflight + rollback; two files cannot be
made truly atomic, and that limit is stated, not dressed).
"""
from __future__ import annotations

import errno
import hashlib
import json
import os
import re
import stat
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from .common import dock_refusal as _refusal
from .common import owner_slug_ok
from .manifest import canonical_json, validate_adapter_declaration

REGISTRY_SCHEMA = "dellmatrix.adapter-registry/1"
RECEIPT_SCHEMA = "dellmatrix.adapter-receipt/1"
FS_ADAPTER_ID = "filesystem.readonly"
FS_VERSION = "2.0.0"
DEFAULT_MAX_BYTES = 65536
DEFAULT_MAX_ENTRIES = 200
MAX_PATH_CHARS = 1024

# Permissiveness rank for permissions.requires: a higher rank means
# the capability may do more (standing rule acts without per-action
# approval; read_only cannot act at all). Moving up is widening.
_PERMISSION_RANK = {
    "read_only": 0,
    "owner_approval_per_action": 1,
    "standing_rule": 2,
}

_GRANT_KEYS = frozenset({"grant_id", "issued_by", "scope", "version",
                         "reason"})


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class _ReceiptAppendError(Exception):
    """Internal: receipt log could not be appended/read for chain
    tail. Public surfaces convert this to a typed refusal; a raw
    OSError never escapes register/unregister/call."""


def _config_hash(adapter_id: str, declaration: Dict[str, Any],
                 config: Dict[str, Any]) -> str:
    """Integrity hash over the exact servable record. The formula
    is public by design (unkeyed tamper-evidence); protection
    comes from the anchor copy in the receipt log, not secrecy."""
    payload = {"adapter_id": adapter_id,
               "version": declaration.get("version"),
               "declaration": declaration, "config": config}
    return _sha256(canonical_json(payload).encode("utf-8"))


def _receipt_hash(receipt: Dict[str, Any]) -> str:
    body = {k: v for k, v in receipt.items() if k != "hash"}
    return _sha256(canonical_json(body).encode("utf-8"))


def _row_anchor(row: Any) -> Optional[str]:
    """Chain predecessor value a row contributes: its hash, or a
    legacy anchor over its exact bytes for pre-chain rows."""
    if not isinstance(row, dict):
        return None
    if isinstance(row.get("hash"), str):
        return row["hash"]
    return "legacy:" + _sha256(canonical_json(row).encode("utf-8"))


def _chain_status(rows: List[Any]) -> Dict[str, Any]:
    """Verify the whole receipt chain. Legacy unhashed rows are
    allowed only as a prefix (anchored by the next row's
    prev_hash); any edit, gap, or unhashed row after hashing
    began is reported with its index, never hidden."""
    prev: Optional[str] = None
    legacy = 0
    seen_hashed = False
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            return {"ok": False, "checked": index,
                    "legacy_rows": legacy, "first_bad_index": index,
                    "reason": "receipt row is not an object"}
        if "hash" not in row:
            if seen_hashed:
                return {"ok": False, "checked": index,
                        "legacy_rows": legacy,
                        "first_bad_index": index,
                        "reason": "unhashed receipt after chained rows"}
            legacy += 1
            prev = _row_anchor(row)
            continue
        seen_hashed = True
        if row.get("prev_hash") != prev:
            return {"ok": False, "checked": index,
                    "legacy_rows": legacy, "first_bad_index": index,
                    "reason": "prev_hash does not match predecessor"}
        if row.get("hash") != _receipt_hash(row):
            return {"ok": False, "checked": index,
                    "legacy_rows": legacy, "first_bad_index": index,
                    "reason": "receipt hash does not recompute"}
        prev = row["hash"]
    return {"ok": True, "checked": len(rows), "legacy_rows": legacy,
            "first_bad_index": None, "reason": None}


# ---------------------------------------------------------------------------
# Filesystem read-only adapter (Class 1: speaks a standard — the local
# filesystem; registration is the work, guards are standard).
# ---------------------------------------------------------------------------

def filesystem_declaration(max_bytes: int = DEFAULT_MAX_BYTES,
                           max_entries: int = DEFAULT_MAX_ENTRIES,
                           version: str = FS_VERSION) -> Dict[str, Any]:
    """The declaration this adapter registers under. Bounds in the
    declaration are the bounds enforced; narrowing them in a later
    version is attenuation, widening them needs an owner grant."""
    common_failure = {
        "modes": ["path_traversal_refused", "symlink_refused",
                  "hardlink_refused", "secret_file_refused",
                  "bound_exceeded", "not_found", "not_regular_file",
                  "not_utf8", "verification_failed",
                  "timeout_exceeded"],
        "state_left_behind": "none: read-only; no file is created, "
                             "modified, or deleted",
    }
    common_recovery = {
        "kind": "none_needed_read_only",
        "compensation": "none needed: the capability cannot mutate "
                        "the filesystem or Mandellamatrix state",
    }
    return {
        "adapter_id": FS_ADAPTER_ID,
        "version": version,
        "class": 1,
        "provider": {"name": "local filesystem (host-scoped root)",
                     "kind": "library",
                     "license": "host operating system",
                     "terms_checked": "2026-12-19"},
        "capabilities": [
            {
                "name": "list_directory",
                "serves_dells": [9, 90],
                "commit_class": False,
                "permissions": {"requires": "read_only"},
                "inputs": {"type": "object", "required": ["path"],
                           "additionalProperties": False},
                "outputs": {"type": "object",
                            "required": ["entries", "entry_count"],
                            "additionalProperties": False},
                "side_effects": ["read_only"],
                "verification": {
                    "method": "read_back",
                    "how": "opened component-wise via dir_fd + "
                           "O_NOFOLLOW; listing re-taken and must "
                           "agree; symlink and hardlink entries are "
                           "marked, never followed; credential-"
                           "shaped names are withheld"},
                "failure": dict(common_failure),
                "recovery": dict(common_recovery),
                "bounds": {"timeout_s": 5,
                           "max_payload_chars": max_entries},
            },
            {
                "name": "read_file",
                "serves_dells": [56, 9],
                "commit_class": False,
                "permissions": {"requires": "read_only"},
                "inputs": {"type": "object", "required": ["path"],
                           "additionalProperties": False},
                "outputs": {"type": "object",
                            "required": ["content", "sha256", "size"],
                            "additionalProperties": False},
                "side_effects": ["read_only"],
                "verification": {
                    "method": "read_back",
                    "how": "opened component-wise via dir_fd + "
                           "O_NOFOLLOW, fstat-checked regular file "
                           "with st_nlink == 1 and a non-credential "
                           "name; bytes re-read via a second open, "
                           "sha256 and file identity must match, "
                           "else content is withheld"},
                "failure": dict(common_failure),
                "recovery": dict(common_recovery),
                "bounds": {"timeout_s": 5,
                           "max_payload_chars": max_bytes},
            },
        ],
        "credentials": {"held_by": "trusted_adapter_only",
                        "never_in": ["model_context", "proposal_metadata",
                                     "receipts", "logs", "errors"]},
        "receipts": {"every_call": True,
                     "fields": ["adapter_id", "version", "capability",
                                "input_hash", "outcome",
                                "verification_result"]},
    }


# Credential-shaped names are refused even inside the scoped root:
# read-only is not safe-to-disclose, and a host root that happens to
# contain a .env must not hand it to a guest. The denylist is
# name-shaped only. One deliberate exception: a plain "secret.txt"
# (exactly secret + one extension) the host scoped in stays
# readable — host-scoping is the consent signal for that name, and
# hardlink law covers outside inodes. Every qualified secret shape
# (secrets.*, *_secret.*, secret_*) refuses. Keyword matching is
# component-wise (split on non-alphanumerics), so "authentication.md",
# "author.txt", and "tokenomics.md" stay readable while "auth.json",
# "access_token.txt", and "my-credentials.json" refuse. Tradeoff,
# stated: a directory component named e.g. "auth" or "id_x" is
# withheld/refused as a root too; rename or scope a copy.
_DENIED_DIRS = frozenset({".ssh", ".aws", ".gnupg", ".git",
                          ".kube", ".docker", ".azure"})
_DENIED_NAMES = frozenset({
    ".netrc", ".npmrc", ".pypirc", ".dockercfg", ".htpasswd",
    ".git-credentials", ".aws-credentials", "kubeconfig",
})
_DENIED_SUFFIXES = (".pem", ".key", ".p12", ".pfx", ".keystore",
                    ".ppk", ".kdbx", ".keytab", ".jks")
# Whole name components (after splitting on non-alphanumerics) that
# mark a credential file wherever they appear: token.txt,
# github-token.json, auth.json, .aws-credentials, password.txt.
_DENIED_PARTS = frozenset({
    "token", "tokens", "authtoken", "accesstoken", "refreshtoken",
    "sessiontoken", "bearertoken",
    "auth", "oauth", "htpasswd",
    "credential", "credentials",
    "passwd", "password", "passwords",
    "apikey", "privatekey", "secretkey", "accesskey", "keyfile",
    "secrets",
})
# "key" alone is too common to refuse (key.txt, keys.md); a key
# qualified by one of these is credential-shaped (private_key.txt,
# api-key.json, signing.key.txt via the embedded-suffix rule).
_KEY_QUALIFIERS = frozenset({
    "private", "api", "secret", "access", "session", "signing",
    "ssh", "gpg", "pgp", "encryption", "master", "aws", "service",
})
_PLAIN_SECRET = re.compile(r"secret(\.[^.]+)?")


def _denied_name(name: str) -> bool:
    low = name.lower()
    if low in _DENIED_DIRS or low in _DENIED_NAMES:
        return True
    # Claimed shapes, literally: .env* (incl. .envrc), id_* (incl.
    # id_rsa_backup), credentials* — plus the same shapes embedded
    # or suffixed (prod.env, prod.env.txt).
    if low.startswith(".env") or low.endswith(".env") \
            or ".env." in low:
        return True
    if low.startswith("id_") or low.startswith(".id_"):
        return True
    if low.startswith(("credentials", ".credentials",
                       ".aws-", ".aws_")):
        return True
    # Key-material suffix, terminal or embedded (private.key.txt,
    # server.pem.bak): appending an extension does not launder it.
    if low.endswith(_DENIED_SUFFIXES) or any(
            suffix + "." in low for suffix in _DENIED_SUFFIXES):
        return True
    parts = [p for p in re.split(r"[^a-z0-9]+", low) if p]
    if any(part in _DENIED_PARTS for part in parts):
        return True
    # Unambiguous stems refuse even concatenated (mycredentials.json,
    # password2.txt); token/auth stay component-only because
    # tokenomics/author/authentication are ordinary words.
    if re.search(r"credential(?!ing)", low) or any(
            stem in low for stem in ("password", "passwd", "apikey",
                                     "privatekey")):
        return True
    if "key" in parts and any(q in parts for q in _KEY_QUALIFIERS):
        return True
    if "service" in parts and "account" in parts:
        return True
    # Qualified secret shapes refuse; plain secret[.ext] is the one
    # host-scoping exception documented above.
    if "secret" in parts and not _PLAIN_SECRET.fullmatch(low):
        return True
    return False



class FilesystemReadOnlyAdapter:
    """One scoped root. Relative paths only; traversal, absolute
    paths, and any symlink component refuse typed with zero mutation.
    The root itself is host configuration and is never guest input."""

    def __init__(self, root: str, max_bytes: int = DEFAULT_MAX_BYTES,
                 max_entries: int = DEFAULT_MAX_ENTRIES):
        if not isinstance(root, str) or not root:
            raise ValueError("adapter root must be a host-supplied path")
        real = os.path.realpath(root)
        if not os.path.isdir(real):
            raise ValueError("adapter root must be an existing directory")
        if real == os.path.sep or os.path.dirname(real) == real:
            raise ValueError(
                "adapter root must be a scoped directory, never "
                "the filesystem root")
        if any(_denied_name(part)
               for part in real.split(os.path.sep) if part):
            raise ValueError(
                "adapter root must not be or sit inside a "
                "credential-shaped directory (.ssh/.aws/.gnupg/"
                ".git, auth/, id_*, ...); scope a clean copy")
        if not isinstance(max_bytes, int) or isinstance(max_bytes, bool) \
                or max_bytes <= 0:
            raise ValueError("max_bytes must be a positive integer")
        if not isinstance(max_entries, int) \
                or isinstance(max_entries, bool) or max_entries <= 0:
            raise ValueError("max_entries must be a positive integer")
        self.root = real
        self.max_bytes = max_bytes
        self.max_entries = max_entries
        # DOCK-08 root pin: hold the scoped root open by fd. Every
        # walk starts from a dup of this fd, never by re-opening
        # the root path by name, so renaming the root away and
        # swapping another directory into its path cannot redirect
        # reads outside the host-scoped directory.
        self._root_fd = os.open(
            real, os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY
            | getattr(os, "O_CLOEXEC", 0))
        st = os.fstat(self._root_fd)
        self._root_identity = (st.st_dev, st.st_ino)

    def close(self) -> None:
        fd = getattr(self, "_root_fd", None)
        if fd is not None:
            self._root_fd = None
            try:
                os.close(fd)
            except OSError:
                pass

    def config(self) -> Dict[str, Any]:
        return {"root": self.root, "max_bytes": self.max_bytes,
                "max_entries": self.max_entries}

    def declaration(self, version: str = FS_VERSION) -> Dict[str, Any]:
        return filesystem_declaration(self.max_bytes, self.max_entries,
                                      version)

    # -- path law --------------------------------------------------------
    def _parse_parts(self, path: Any
                     ) -> Tuple[Optional[List[str]], Optional[Dict]]:
        """(relative components inside root, None) or (None, refusal).
        Pure spelling law; the open walk below is what enforces it
        against the live filesystem."""
        if not isinstance(path, str) or not path.strip():
            return None, _refusal(
                "invalid_argument", "path must be a non-empty string")
        if len(path) > MAX_PATH_CHARS or "\x00" in path:
            return None, _refusal(
                "bound_exceeded",
                f"path exceeds {MAX_PATH_CHARS} chars or carries NUL; "
                "refused whole")
        if os.path.isabs(path) or re.match(r"^[A-Za-z]:", path):
            return None, _refusal(
                "path_traversal_refused",
                "absolute paths are refused; paths are relative to "
                "the adapter's scoped root")
        parts = [p for p in path.replace("\\", "/").split("/")
                 if p not in ("", ".")]
        if any(p == ".." for p in parts):
            return None, _refusal(
                "path_traversal_refused",
                "'..' components are refused; the scoped root is "
                "the whole world this adapter can see")
        if any(_denied_name(p) for p in parts):
            return None, _refusal(
                "secret_file_refused",
                "credential-shaped paths (.env*, *.pem/*.key, "
                "id_*, credentials*, .ssh/.aws/.gnupg/.git) are "
                "refused even inside the scoped root; nothing "
                "was read")
        return parts, None

    def _resolve(self, path: Any) -> Tuple[Optional[str], Optional[Dict]]:
        """Spelling-level resolution kept for callers that only need
        the candidate name. Reads never open this string: they walk
        dir_fd + O_NOFOLLOW (see _open_parts), so a component swapped
        after this check cannot redirect a read."""
        parts, refusal = self._parse_parts(path)
        if refusal is not None:
            return None, refusal
        candidate = self.root
        for part in parts:
            candidate = os.path.join(candidate, part)
            if os.path.islink(candidate):
                return None, _refusal(
                    "symlink_refused",
                    "symlink components are refused, whether they "
                    "point inside or outside the scoped root; "
                    "nothing was followed")
        real = os.path.realpath(candidate)
        if os.path.commonpath([real, self.root]) != self.root:
            return None, _refusal(
                "path_traversal_refused",
                "resolved path escapes the scoped root; refused")
        return candidate, None

    def _open_parts(self, parts: List[str], directory: bool = False
                    ) -> Tuple[Optional[int], Optional[Dict]]:
        """Open parts component-wise from the root fd with
        O_NOFOLLOW at every step. (fd, None) or (None, refusal).
        The fd is the checked object itself — no reopen-by-name
        window between check and read."""
        flags = os.O_RDONLY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0)
        if getattr(self, "_root_fd", None) is None:
            return None, _refusal(
                "adapter_unavailable",
                "scoped root pin is closed; refused")
        try:
            # Start from the pinned root fd (DOCK-08), never the
            # root path by name.
            fd = os.dup(self._root_fd)
        except OSError as exc:
            return None, _refusal(
                "adapter_unavailable",
                "scoped root cannot be opened; refused",
                detail=f"{type(exc).__name__}: {exc}"[:200])
        try:
            for index, part in enumerate(parts):
                last = index == len(parts) - 1
                step = flags | getattr(os, "O_NONBLOCK", 0)
                if not last or directory:
                    step |= os.O_DIRECTORY
                try:
                    next_fd = os.open(part, step, dir_fd=fd)
                except FileNotFoundError:
                    os.close(fd)
                    return None, _refusal(
                        "not_found", "no such path under the root")
                except OSError as exc:
                    # O_DIRECTORY|O_NOFOLLOW reports a symlink
                    # component as ENOTDIR on Linux; name it honestly
                    # via lstat on the still-open parent fd.
                    is_link = False
                    if exc.errno == errno.ENOTDIR:
                        try:
                            is_link = stat.S_ISLNK(os.stat(
                                part, dir_fd=fd,
                                follow_symlinks=False).st_mode)
                        except OSError:
                            is_link = False
                    os.close(fd)
                    if exc.errno == errno.ELOOP or is_link:
                        return None, _refusal(
                            "symlink_refused",
                            "symlink components are refused, whether "
                            "they point inside or outside the scoped "
                            "root; nothing was followed")
                    if exc.errno == errno.ENOTDIR:
                        return None, _refusal(
                            "not_a_directory" if directory or not last
                            else "not_regular_file",
                            "a path component is not a directory; "
                            "refused")
                    return None, _refusal(
                        "unreadable",
                        "path cannot be opened under the root; "
                        "refused, nothing mutated",
                        detail=f"{type(exc).__name__}: {exc}"[:200])
                os.close(fd)
                fd = next_fd
            return fd, None
        except BaseException:
            os.close(fd)
            raise

    @staticmethod
    def _deadline_refusal(deadline):
        """Typed timeout refusal if the call deadline has passed."""
        if deadline is not None and time.monotonic() > deadline:
            return _refusal(
                "timeout_exceeded",
                "adapter call exceeded its declared bounds.timeout_s; "
                "result withheld, nothing mutated")
        return None

    def _read_bytes(self, fd: int, deadline=None) -> bytes:
        chunks = []
        remaining = self.max_bytes + 1
        while remaining > 0:
            if self._deadline_refusal(deadline) is not None:
                raise TimeoutError("adapter deadline exceeded")
            chunk = os.read(fd, remaining)
            if not chunk:
                break
            chunks.append(chunk)
            remaining -= len(chunk)
        return b"".join(chunks)

    # -- capabilities ----------------------------------------------------
    def list_directory(self, path: str = ".",
                       deadline=None) -> Dict[str, Any]:
        refusal = self._deadline_refusal(deadline)
        if refusal is not None:
            return refusal
        parts, refusal = self._parse_parts(path)
        if refusal is not None:
            return refusal
        fd, refusal = self._open_parts(parts, directory=True)
        if refusal is not None:
            # A regular file listed as a directory keeps its kind.
            if refusal["refusal"]["kind"] == "not_a_directory":
                refusal["refusal"]["reason"] = (
                    "path is not a directory; use read_file")
            return refusal
        try:
            names = sorted(os.listdir(fd))
            if len(names) > self.max_entries:
                return _refusal(
                    "bound_exceeded",
                    f"directory holds {len(names)} entries, bound "
                    f"is {self.max_entries}; refused whole, never "
                    "truncated")
            entries = []
            for name in names:
                refusal = self._deadline_refusal(deadline)
                if refusal is not None:
                    return refusal
                if _denied_name(name):
                    # Withheld entirely: even the name of a
                    # credential file is not guest surface.
                    continue
                try:
                    st = os.stat(name, dir_fd=fd, follow_symlinks=False)
                except OSError:
                    entries.append({"name": name, "kind": "unreadable"})
                    continue
                if stat.S_ISLNK(st.st_mode):
                    entries.append({"name": name, "kind": "symlink",
                                    "followed": False})
                elif stat.S_ISDIR(st.st_mode):
                    entries.append({"name": name, "kind": "directory",
                                    "size": st.st_size})
                elif stat.S_ISREG(st.st_mode) and st.st_nlink > 1:
                    entries.append({"name": name, "kind": "hardlink",
                                    "followed": False})
                elif stat.S_ISREG(st.st_mode):
                    entries.append({"name": name, "kind": "file",
                                    "size": st.st_size})
                else:
                    entries.append({"name": name, "kind": "special",
                                    "followed": False})
            # Read-back: the listing is re-taken through a dup of
            # the same directory fd and must agree, so a directory
            # changing under the read is reported, not dressed.
            dup = os.dup(fd)
            try:
                again = sorted(os.listdir(dup))
            finally:
                os.close(dup)
            if again != names:
                return _refusal(
                    "verification_failed",
                    "directory changed during listing; result withheld")
        finally:
            os.close(fd)
        refusal = self._deadline_refusal(deadline)
        if refusal is not None:
            return refusal
        return {"ok": True, "capability": "list_directory",
                "path": path, "entries": entries,
                "entry_count": len(entries),
                "verification": {"method": "read_back",
                                 "result": "listing_stable"},
                "side_effects": ["read_only"]}

    def read_file(self, path: str, deadline=None) -> Dict[str, Any]:
        refusal = self._deadline_refusal(deadline)
        if refusal is not None:
            return refusal
        parts, refusal = self._parse_parts(path)
        if refusal is not None:
            return refusal
        if not parts:
            return _refusal(
                "not_regular_file",
                "only regular files are read; the scoped root "
                "itself is a directory")
        fd, refusal = self._open_parts(parts)
        if refusal is not None:
            return refusal
        try:
            before = os.fstat(fd)
            if not stat.S_ISREG(before.st_mode):
                return _refusal(
                    "not_regular_file",
                    "only regular files are read; directories, "
                    "devices, and special files refuse")
            if before.st_nlink > 1:
                return _refusal(
                    "hardlink_refused",
                    "hardlinked files are refused: an in-root name "
                    "for an inode with other names may name a file "
                    "outside the scoped root, and read-only is not "
                    "safe-to-disclose. Hosts scope in a copy "
                    "instead.")
            if before.st_size > self.max_bytes:
                return _refusal(
                    "bound_exceeded",
                    f"file is {before.st_size} bytes, bound is "
                    f"{self.max_bytes}; refused whole, never "
                    "truncated")
            try:
                first = (self._read_bytes(fd, deadline)
                         if deadline is not None
                         else self._read_bytes(fd))
            except TimeoutError:
                return self._deadline_refusal(deadline) or _refusal(
                    "timeout_exceeded", "adapter deadline exceeded")
        finally:
            os.close(fd)
        if len(first) > self.max_bytes:
            return _refusal(
                "bound_exceeded",
                "file grew past the bound during read; refused whole")
        # Read-back verification: a second, independent open walk
        # must land on the same inode with hash-identical bytes and
        # unchanged size/mtime. A fake or racing success is
        # withheld, never returned as content.
        fd2, refusal = self._open_parts(parts)
        if refusal is not None:
            return _refusal(
                "verification_failed",
                "file vanished or changed kind during read; "
                "content withheld, nothing mutated")
        try:
            after = os.fstat(fd2)
            try:
                second = (self._read_bytes(fd2, deadline)
                          if deadline is not None
                          else self._read_bytes(fd2))
            except TimeoutError:
                return self._deadline_refusal(deadline) or _refusal(
                    "timeout_exceeded", "adapter deadline exceeded")
        finally:
            os.close(fd2)
        digest = _sha256(first)
        if _sha256(second) != digest \
                or (after.st_dev, after.st_ino) != \
                (before.st_dev, before.st_ino) \
                or after.st_size != before.st_size \
                or after.st_mtime_ns != before.st_mtime_ns:
            return _refusal(
                "verification_failed",
                "read-back hash or file identity changed during "
                "read; content withheld, nothing mutated")
        try:
            content = first.decode("utf-8")
        except UnicodeDecodeError:
            return _refusal(
                "not_utf8",
                "file is not UTF-8 text; content withheld",
                sha256=digest, size=len(first))
        refusal = self._deadline_refusal(deadline)
        if refusal is not None:
            return refusal
        return {"ok": True, "capability": "read_file", "path": path,
                "content": content, "sha256": digest,
                "size": len(first),
                "verification": {"method": "read_back",
                                 "result": "hash_match",
                                 "sha256": digest},
                "side_effects": ["read_only"]}


# ---------------------------------------------------------------------------
# Attenuation comparison: what counts as widening.
# ---------------------------------------------------------------------------

def widening_changes(old_decl: Dict[str, Any], new_decl: Dict[str, Any],
                     old_config: Optional[Dict[str, Any]] = None,
                     new_config: Optional[Dict[str, Any]] = None
                     ) -> List[str]:
    """Every way the new declaration/config is wider than the old.
    Empty list = attenuation-only (narrowing or equal)."""
    widened: List[str] = []
    if new_decl.get("class") != old_decl.get("class"):
        widened.append(
            f"class {old_decl.get('class')}->{new_decl.get('class')} "
            "is a material change")
    old_provider = old_decl.get("provider") or {}
    new_provider = new_decl.get("provider") or {}
    if new_provider.get("kind") != old_provider.get("kind"):
        widened.append("provider.kind changed")
    for field in ("name", "license", "terms_checked"):
        if new_provider.get(field) != old_provider.get(field):
            widened.append(f"provider.{field} changed")
    old_receipts = old_decl.get("receipts") or {}
    new_receipts = new_decl.get("receipts") or {}
    if old_receipts.get("every_call") is True \
            and new_receipts.get("every_call") is not True:
        widened.append("receipts.every_call dropped")
    if not set(old_receipts.get("fields") or []).issubset(
            set(new_receipts.get("fields") or [])):
        widened.append("receipts.fields narrowed")
    old_never = set((old_decl.get("credentials") or {}).get("never_in")
                    or [])
    new_never = set((new_decl.get("credentials") or {}).get("never_in")
                    or [])
    if not old_never.issubset(new_never):
        widened.append("credentials.never_in narrowed its exclusions")

    old_caps = {c["name"]: c for c in old_decl.get("capabilities") or []
                if isinstance(c, dict) and c.get("name")}
    new_caps = {c["name"]: c for c in new_decl.get("capabilities") or []
                if isinstance(c, dict) and c.get("name")}
    for name in sorted(set(new_caps) - set(old_caps)):
        widened.append(f"capability added: {name}")
    for name in sorted(set(old_caps) & set(new_caps)):
        old, new = old_caps[name], new_caps[name]
        if not set(new.get("serves_dells") or []).issubset(
                set(old.get("serves_dells") or [])):
            widened.append(f"{name}.serves_dells widened")
        old_rank = _PERMISSION_RANK.get(
            (old.get("permissions") or {}).get("requires"), 99)
        new_rank = _PERMISSION_RANK.get(
            (new.get("permissions") or {}).get("requires"), 99)
        if new_rank > old_rank:
            widened.append(f"{name}.permissions widened")
        old_max = (old.get("permissions") or {}).get("max_per_session")
        new_max = (new.get("permissions") or {}).get("max_per_session")
        if isinstance(old_max, (int, float)) \
                and not isinstance(old_max, bool) \
                and (not isinstance(new_max, (int, float))
                     or isinstance(new_max, bool)
                     or new_max > old_max):
            widened.append(f"{name}.max_per_session widened")
        if not set(new.get("side_effects") or []).issubset(
                set(old.get("side_effects") or [])):
            widened.append(f"{name}.side_effects widened")
        if old.get("commit_class") is True \
                and new.get("commit_class") is not True:
            widened.append(f"{name}.commit_class gate dropped")
        old_method = (old.get("verification") or {}).get("method")
        new_method = (new.get("verification") or {}).get("method")
        if new_method != old_method:
            widened.append(
                f"{name}.verification.method changed "
                f"{old_method!r}->{new_method!r}")
        for io in ("inputs", "outputs"):
            old_schema = old.get(io) or {}
            new_schema = new.get(io) or {}
            if not set(old_schema.get("required") or []).issubset(
                    set(new_schema.get("required") or [])):
                widened.append(f"{name}.{io}.required loosened")
            if not set((new_schema.get("properties") or {}).keys()
                       ).issubset(
                    set((old_schema.get("properties") or {}).keys())):
                widened.append(f"{name}.{io}.properties widened")
        old_bounds = old.get("bounds") or {}
        new_bounds = new.get("bounds") or {}
        for key in ("timeout_s", "max_payload_chars"):
            if isinstance(old_bounds.get(key), (int, float)) \
                    and isinstance(new_bounds.get(key), (int, float)) \
                    and new_bounds[key] > old_bounds[key]:
                widened.append(f"{name}.bounds.{key} widened")

    old_config = old_config or {}
    new_config = new_config or {}
    old_root, new_root = old_config.get("root"), new_config.get("root")
    if old_root and new_root and new_root != old_root:
        inside = os.path.commonpath(
            [os.path.realpath(new_root),
             os.path.realpath(old_root)]) == os.path.realpath(old_root)
        if not inside:
            widened.append("config.root moved outside the prior root")
    for key in ("max_bytes", "max_entries"):
        if isinstance(old_config.get(key), int) \
                and isinstance(new_config.get(key), int) \
                and new_config[key] > old_config[key]:
            widened.append(f"config.{key} widened")
    return widened


# ---------------------------------------------------------------------------
# Declaration/driver binding: the only live driver is the filesystem
# adapter. A declaration that does not name exactly that driver, its
# capabilities, and bounds equal to its config is not registrable,
# and a persisted record that no longer binds is not servable.
# ---------------------------------------------------------------------------

_FS_CAPABILITIES = frozenset({"list_directory", "read_file"})


def _binding_errors(declaration: Any, config: Any) -> List[str]:
    """Every way declaration+config fail to bind to the one live
    filesystem driver. Empty = bound."""
    errors: List[str] = []
    if not isinstance(declaration, dict):
        return ["declaration is not an object"]
    if declaration.get("adapter_id") != FS_ADAPTER_ID:
        errors.append(
            f"adapter_id {declaration.get('adapter_id')!r} has no "
            f"live driver; the only live driver is {FS_ADAPTER_ID!r}")
    if declaration.get("class") != 1:
        errors.append("class must be 1 for the filesystem driver")
    if (declaration.get("provider") or {}).get("kind") != "library":
        errors.append("provider.kind must be 'library' for the "
                      "filesystem driver")
    caps = {}
    for cap in declaration.get("capabilities") or []:
        if isinstance(cap, dict) and cap.get("name"):
            if cap["name"] in caps:
                errors.append(f"duplicate capability {cap['name']!r}")
            caps[cap["name"]] = cap
    if set(caps) != set(_FS_CAPABILITIES):
        errors.append(
            f"capabilities must be exactly {sorted(_FS_CAPABILITIES)} "
            "for the filesystem driver")
    for name, cap in caps.items():
        if set(cap.get("side_effects") or []) - {"read_only", "none"} \
                or cap.get("commit_class") is True:
            errors.append(f"{name} must be read_only, non-commit")
        if (cap.get("permissions") or {}).get("requires") != "read_only":
            errors.append(f"{name}.permissions.requires must be "
                          "read_only")
    if not isinstance(config, dict) \
            or set(config.keys()) != {"root", "max_bytes", "max_entries"}:
        errors.append("config must be exactly root/max_bytes/"
                      "max_entries for the filesystem driver")
        return errors
    for key in ("max_bytes", "max_entries"):
        if not isinstance(config.get(key), int) \
                or isinstance(config.get(key), bool) \
                or config[key] <= 0:
            errors.append(f"config.{key} must be a positive integer")
    if not isinstance(config.get("root"), str) or not config.get("root"):
        errors.append("config.root must be a host-supplied path")
    # Declared bounds are the enforced bounds: a declaration
    # publishing max_payload 5 while config enforces 100000 is a
    # manifest lie, refused at the binding door.
    read_bound = (caps.get("read_file") or {}).get("bounds") or {}
    if read_bound.get("max_payload_chars") != config.get("max_bytes"):
        errors.append(
            "read_file bounds.max_payload_chars must equal "
            "config.max_bytes (declared bound is the enforced bound)")
    list_bound = (caps.get("list_directory") or {}).get("bounds") or {}
    if list_bound.get("max_payload_chars") != config.get("max_entries"):
        errors.append(
            "list_directory bounds.max_payload_chars must equal "
            "config.max_entries (declared bound is the enforced bound)")
    return errors


class AdapterRegistry:
    """Owner-bound registry persisted beside owner state. Host acts
    (register/unregister) are trusted-path only; guests see the read
    tier and the propose path, never registration."""

    def __init__(self, owner: str, state_dir: str):
        if not owner_slug_ok(owner):
            raise ValueError(
                "owner must be a host-established slug "
                "([A-Za-z0-9][A-Za-z0-9_.-]{0,63}, no '..'); "
                "registry and receipt filenames are owner-scoped "
                "and must not escape the state directory")
        self.owner = owner
        self.state_dir = os.path.abspath(state_dir)
        self._adapters: Dict[str, FilesystemReadOnlyAdapter] = {}

    def _cache_adapter(self, adapter_id, adapter):
        """Cache a live adapter; return the replaced one UNCLOSED.
        The caller closes it only when its transaction succeeds,
        or restores it on rollback — closing the old pin before
        the receipt lands would force a re-pin by name into a
        possibly swapped root directory (DOCK-08)."""
        old = self._adapters.get(adapter_id)
        self._adapters[adapter_id] = adapter
        return old if old is not adapter else None

    def _restore_adapter(self, adapter_id, prior, failed):
        """Roll the cache back to the prior pinned adapter."""
        if prior is not None:
            self._adapters[adapter_id] = prior
        else:
            self._adapters.pop(adapter_id, None)
        if failed is not None and failed is not prior:
            failed.close()

    # -- persistence -----------------------------------------------------
    def _registry_path(self) -> str:
        return os.path.join(self.state_dir,
                            f"adapters_{self.owner}.json")

    def _receipts_path(self) -> str:
        return os.path.join(self.state_dir,
                            f"adapter_receipts_{self.owner}.jsonl")

    def _load(self) -> Tuple[Optional[Dict[str, Any]], Optional[Dict]]:
        path = self._registry_path()
        if not os.path.exists(path):
            return {"schema": REGISTRY_SCHEMA, "owner": self.owner,
                    "adapters": {}}, None
        try:
            with open(path, "rb") as fh:
                data = json.loads(fh.read().decode("utf-8"))
        except Exception as exc:
            return None, _refusal(
                "state_unreadable",
                "adapter registry refused typed; bytes untouched",
                detail=f"{type(exc).__name__}: {exc}")
        if not isinstance(data, dict) \
                or data.get("schema") != REGISTRY_SCHEMA \
                or not isinstance(data.get("adapters"), dict):
            return None, _refusal(
                "state_unreadable",
                "adapter registry shape unrecognized; refused, "
                "bytes untouched")
        if data.get("owner") != self.owner:
            return None, _refusal(
                "owner_collision",
                "adapter registry does not belong to the bound "
                "owner; refused before any read or write")
        return data, None

    def _save(self, data: Dict[str, Any]) -> None:
        # DOCK-10: unique temp + fsync + atomic replace under the
        # registry transaction lock (load-modify-save serialized).
        from form.owner_state_lock import write_json_atomic
        write_json_atomic(self._registry_path(), data)

    def _locked(self):
        from form.owner_state_lock import file_transaction_lock
        return file_transaction_lock(self._registry_path())

    def _load_receipt_rows(self):
        """(rows, None) or (None, error_detail). Absent log is an
        empty row list, distinct from an unreadable one."""
        path = self._receipts_path()
        if not os.path.exists(path):
            return [], None
        rows = []
        try:
            with open(path, encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if line:
                        rows.append(json.loads(line))
        except Exception as exc:
            return None, f"{type(exc).__name__}: {exc}"
        return rows, None

    def _integrity_errors(self, adapter_id: str,
                          record: Dict[str, Any],
                          rows: Optional[List[Any]] = None
                          ) -> List[str]:
        """Every way a persisted record fails its register-act
        anchor. Empty = anchored and servable. The anchor is the
        latest register receipt naming this adapter with a
        matching config_hash; its prev_hash must match its
        predecessor and the chain from anchor to tail must
        verify (a history break BEFORE the anchor stays visible
        in chain status but a host re-anchor supersedes it)."""
        declaration = record.get("declaration") or {}
        config = record.get("config") or {}
        expected = _config_hash(adapter_id, declaration, config)
        errors: List[str] = []
        stored = (record.get("integrity") or {}).get("config_hash") \
            if isinstance(record.get("integrity"), dict) else None
        if stored != expected:
            errors.append(
                "persisted record integrity hash missing or does "
                "not recompute (record edited after registration, "
                "or legacy unanchored record)")
        if rows is None:
            rows, load_error = self._load_receipt_rows()
            if load_error is not None:
                errors.append(
                    f"adapter receipt log unreadable: {load_error}")
                return errors
        anchor_index = None
        for index, row in enumerate(rows):
            if isinstance(row, dict) \
                    and row.get("adapter_id") == adapter_id \
                    and row.get("owner_binding") == self.owner \
                    and row.get("capability") in (
                        "register", "register_version") \
                    and row.get("outcome") in (
                        "registered", "already_registered") \
                    and row.get("config_hash") == expected:
                anchor_index = index
        if anchor_index is None:
            errors.append(
                "no register-act anchor in the receipt log matches "
                "this declaration+config (persisted record was not "
                "registered in this form by the host)")
            return errors
        anchor = rows[anchor_index]
        predecessor = rows[anchor_index - 1] if anchor_index else None
        expected_prev = _row_anchor(predecessor) \
            if predecessor is not None else None
        if anchor.get("prev_hash") != expected_prev \
                or anchor.get("hash") != _receipt_hash(anchor):
            errors.append("register-act anchor receipt does not "
                          "chain-verify")
            return errors
        prev = anchor["hash"]
        for row in rows[anchor_index + 1:]:
            if not isinstance(row, dict) or "hash" not in row \
                    or row.get("prev_hash") != prev \
                    or row.get("hash") != _receipt_hash(row):
                errors.append(
                    "receipt chain broken after the register-act "
                    "anchor")
                return errors
            prev = row["hash"]
        return errors

    def _tail_anchor(self) -> Optional[str]:
        """prev_hash for the next receipt: anchor of the log's
        last row, read from the file tail (never a whole-log
        parse per append). Absent/empty log = genesis None. A
        corrupt tail row refuses chaining onto it."""
        path = self._receipts_path()
        try:
            size = os.path.getsize(path)
        except FileNotFoundError:
            return None
        if size == 0:
            return None
        chunk = 65536
        data = b""
        with open(path, "rb") as fh:
            pos = size
            while pos > 0:
                step = min(chunk, pos)
                pos -= step
                fh.seek(pos)
                data = fh.read(step) + data
                stripped = data.rstrip(b"\r\n")
                if b"\n" in stripped or pos == 0:
                    last = stripped.rsplit(b"\n", 1)[-1]
                    break
        try:
            row = json.loads(last.decode("utf-8"))
        except Exception as exc:
            raise _ReceiptAppendError(
                f"receipt log tail unreadable, refusing to chain "
                f"onto it: {type(exc).__name__}: {exc}"[:200])
        anchor = _row_anchor(row)
        if anchor is None:
            raise _ReceiptAppendError(
                "receipt log tail row is not an object; refusing "
                "to chain onto it")
        return anchor

    def _receipt_preflight(self) -> Optional[str]:
        """None if the receipt log looks appendable, else detail.
        Checked BEFORE register/unregister mutate the registry,
        so the common disk failure (directory in place, read-only
        state) leaves no partial mutation. Opening append creates
        an empty log if absent; that empty file is the only
        residue and is itself receipt-log state, disclosed here."""
        try:
            os.makedirs(self.state_dir, exist_ok=True)
            with open(self._receipts_path(), "a",
                      encoding="utf-8") as fh:
                fh.flush()
                os.fsync(fh.fileno())
        except OSError as exc:
            return f"{type(exc).__name__}: {exc}"[:200]
        return None

    def _receipt(self, adapter_id: str, version: Optional[str],
                 capability: str, outcome: str,
                 verification: Optional[str] = None,
                 input_obj: Any = None,
                 guest: Optional[str] = None,
                 session_id: Optional[str] = None,
                 detail: Optional[str] = None,
                 config_hash: Optional[str] = None
                 ) -> Dict[str, Any]:
        """Append one hash-chained receipt. Raises
        _ReceiptAppendError on any disk/lock failure; callers
        convert to typed refusal. prev_hash is read from the log
        tail inside the same lock that appends, so concurrent
        writers cannot fork the chain."""
        receipt = {
            "schema": RECEIPT_SCHEMA,
            "receipt_id": uuid.uuid4().hex[:16],
            "ts": _now(),
            "owner_binding": self.owner,
            "adapter_id": adapter_id,
            "version": version,
            "capability": capability,
            "input_hash": _sha256(
                canonical_json(input_obj).encode("utf-8"))
            if input_obj is not None else None,
            "outcome": outcome,
            "verification_result": verification,
            "guest_binding": guest,
            "session_id": session_id,
            "detail": detail,
            "config_hash": config_hash,
            "note": "Receipt proves disposition, never truth.",
        }
        try:
            os.makedirs(self.state_dir, exist_ok=True)
            with self._locked():
                receipt["prev_hash"] = self._tail_anchor()
                receipt["hash"] = _receipt_hash(receipt)
                with open(self._receipts_path(), "a",
                          encoding="utf-8") as fh:
                    fh.write(json.dumps(receipt, sort_keys=True)
                             + "\n")
                    fh.flush()
                    os.fsync(fh.fileno())
        except _ReceiptAppendError:
            raise
        except Exception as exc:
            raise _ReceiptAppendError(
                f"{type(exc).__name__}: {exc}"[:200]) from exc
        return receipt

    def _receipt_failure_refusal(self, detail: str,
                                 adapter_id: Any = None,
                                 original_kind: Optional[str] = None,
                                 rolled_back: Optional[bool] = None
                                 ) -> Dict[str, Any]:
        extra: Dict[str, Any] = {"detail": detail, "receipt": None}
        if original_kind is not None:
            extra["original_refusal_kind"] = original_kind
        if rolled_back is not None:
            extra["rolled_back"] = rolled_back
        out = _refusal(
            "receipt_append_failed",
            "adapter receipt log could not be appended; refused "
            "typed, content withheld, nothing served unreceipted",
            **extra)
        if adapter_id is not None:
            out["adapter_id"] = self._presented_id(adapter_id)
        return out

    @staticmethod
    def _presented_id(adapter_id: Any) -> str:
        if isinstance(adapter_id, str) and adapter_id:
            return adapter_id[:128]
        return f"<invalid:{type(adapter_id).__name__}>"

    def _receipted_refusal(self, refusal: Dict[str, Any],
                           adapter_id: Any,
                           version: Optional[str], capability: str,
                           input_obj: Any = None,
                           guest: Optional[str] = None,
                           session_id: Optional[str] = None
                           ) -> Dict[str, Any]:
        """Every refusal leaves the same receipt a served call
        leaves; probing for adapters is evidence, not silence.
        If even the refusal receipt cannot be appended, that
        failure is itself the typed refusal (original kind
        named), never a raw exception."""
        kind = refusal.get("refusal", {}).get("kind", "refused")
        try:
            receipt = self._receipt(
                self._presented_id(adapter_id), version, capability,
                kind, input_obj=input_obj, guest=guest,
                session_id=session_id)
        except _ReceiptAppendError as exc:
            return self._receipt_failure_refusal(
                str(exc), adapter_id, original_kind=kind)
        out = dict(refusal)
        out["adapter_id"] = self._presented_id(adapter_id)
        if version is not None:
            out["adapter_version"] = version
        out["receipt"] = receipt
        return out

    def receipts(self, limit: int = 50) -> Dict[str, Any]:
        # T7/D8-05: limit=0/-1 previously inverted slice semantics
        # (all / all-but-one). Bounded read, validated bound
        # (1..10000 per Tranche 4 adapter confinement).
        if not isinstance(limit, int) or isinstance(limit, bool) \
                or limit <= 0 or limit > 10000:
            return _refusal(
                "invalid_argument",
                "limit must be an integer in 1..10000")
        if not os.path.exists(self._receipts_path()):
            return {"ok": True, "state": "absent", "receipts": [],
                    "total": 0, "returned": 0, "truncated": False,
                    "limit": limit,
                    "chain": _chain_status([])}
        rows, load_error = self._load_receipt_rows()
        if load_error is not None:
            return _refusal(
                "state_unreadable",
                "adapter receipt log refused typed; bytes untouched",
                detail=load_error)
        return {"ok": True, "state": "present",
                "receipts": rows[-limit:],
                "total": len(rows),
                "returned": min(limit, len(rows)),
                "truncated": len(rows) > limit,
                "limit": limit,
                "chain": _chain_status(rows)}

    # -- grant record ------------------------------------------------------
    def _grant_ok(self, grant: Any, adapter_id: str,
                  version: str) -> Tuple[bool, str]:
        if not isinstance(grant, dict):
            return False, "owner grant record required"
        if set(grant.keys()) != set(_GRANT_KEYS):
            return False, ("grant record fields must be exactly "
                           f"{sorted(_GRANT_KEYS)}")
        if grant.get("issued_by") != self.owner:
            return False, "grant must be issued by the bound owner"
        if grant.get("scope") != adapter_id:
            return False, "grant scope must name this adapter"
        if grant.get("version") != version:
            return False, "grant must name the exact new version"
        if not grant.get("grant_id") or not grant.get("reason"):
            return False, "grant_id and reason are required"
        return True, ""

    # -- host acts ---------------------------------------------------------
    def register(self, declaration: Dict[str, Any],
                 adapter: Optional[FilesystemReadOnlyAdapter] = None,
                 config: Optional[Dict[str, Any]] = None,
                 owner_grant: Optional[Dict[str, Any]] = None
                 ) -> Dict[str, Any]:
        try:
            with self._locked():
                return self._register_txn(declaration, adapter,
                                          config, owner_grant)
        except _ReceiptAppendError as exc:
            return self._receipt_failure_refusal(str(exc))
        except Exception as exc:
            return _refusal(
                "state_unwritable",
                "adapter registry transaction could not run; "
                "refused typed, nothing registered",
                detail=f"{type(exc).__name__}: {exc}"[:200],
                receipt=None)

    def _register_txn(self, declaration: Dict[str, Any],
                 adapter: Optional[FilesystemReadOnlyAdapter] = None,
                 config: Optional[Dict[str, Any]] = None,
                 owner_grant: Optional[Dict[str, Any]] = None
                 ) -> Dict[str, Any]:
        """Register or re-version an adapter. Attenuation-only unless
        a valid owner grant record accompanies the widening. The
        declaration must bind to the one live driver; declaration-
        only registration is refused, never published."""
        presented = (declaration.get("adapter_id")
                     if isinstance(declaration, dict) else None)
        version = (declaration.get("version")
                   if isinstance(declaration, dict)
                   and isinstance(declaration.get("version"), str)
                   else None)
        verdict = validate_adapter_declaration(declaration)
        if not verdict["ok"]:
            return self._receipted_refusal(
                _refusal(
                    "declaration_rejected",
                    "declaration failed the U0 validator; nothing "
                    "registered", errors=verdict["errors"]),
                presented, version, "register")
        if declaration.get("class") == 4:
            return self._receipted_refusal(
                _refusal(
                    "class_4_closed",
                    "Class 4 refused at the registry: Mandellamatrix does "
                    "not connect to closed / terms-forbidding apps"),
                presented, version, "register")
        adapter_id = declaration["adapter_id"]
        version = declaration["version"]
        if adapter is not None and not isinstance(
                adapter, FilesystemReadOnlyAdapter):
            return self._receipted_refusal(
                _refusal(
                    "declaration_driver_mismatch",
                    "supplied driver is not the live filesystem "
                    "driver; nothing registered"),
                adapter_id, version, "register")
        if config is not None and not isinstance(config, dict):
            return self._receipted_refusal(
                _refusal(
                    "declaration_driver_mismatch",
                    "config must be an object; nothing registered"),
                adapter_id, version, "register")
        config = dict(config or (adapter.config() if adapter else {}))
        if adapter is not None and config != adapter.config():
            return self._receipted_refusal(
                _refusal(
                    "declaration_driver_mismatch",
                    "config does not equal the bound driver's "
                    "config; declaration, driver, and config must "
                    "name one door",
                    errors=["config != driver.config()"]),
                adapter_id, version, "register")
        if adapter is None and adapter_id == FS_ADAPTER_ID \
                and config.get("root"):
            # Host config naming the filesystem door binds by
            # constructing the driver it names; a root that cannot
            # construct refuses here, not at first guest call.
            try:
                adapter = FilesystemReadOnlyAdapter(
                    config["root"],
                    config.get("max_bytes", DEFAULT_MAX_BYTES),
                    config.get("max_entries", DEFAULT_MAX_ENTRIES))
            except (ValueError, TypeError) as exc:
                return self._receipted_refusal(
                    _refusal(
                        "declaration_driver_mismatch",
                        "config root cannot bind a live filesystem "
                        "driver; nothing registered",
                        detail=str(exc)[:200]),
                    adapter_id, version, "register")
            config = adapter.config()
        if adapter is not None:
            errors = _binding_errors(declaration, config)
            if errors:
                return self._receipted_refusal(
                    _refusal(
                        "declaration_driver_mismatch",
                        "declaration does not bind to the live "
                        "driver; a label must not front another "
                        "door, and declared bounds must equal "
                        "enforced bounds; nothing registered",
                        errors=errors),
                    adapter_id, version, "register")
        data, refusal = self._load()
        if refusal is not None:
            return self._receipted_refusal(
                refusal, adapter_id, version, "register")
        existing = data["adapters"].get(adapter_id)
        if existing is not None and (
                not isinstance(existing, dict)
                or not isinstance(existing.get("declaration"), dict)
                or not existing["declaration"].get("version")):
            return self._receipted_refusal(
                _refusal(
                    "state_unreadable",
                    "existing adapter record shape unrecognized; "
                    "refused, bytes untouched"),
                adapter_id, version, "register")
        side_effecting = any(
            set(cap.get("side_effects") or []) - {"read_only", "none"}
            or cap.get("commit_class") is True
            for cap in declaration["capabilities"])
        widened: List[str] = []
        if existing is not None:
            if existing["declaration"]["version"] == version:
                if canonical_json(existing["declaration"]) == \
                        canonical_json(declaration) \
                        and existing.get("config") == config:
                    # Host act re-anchors: identical declaration+
                    # config presented by the trusted host is the
                    # migration path for legacy unanchored records
                    # and the recovery path after a chain break.
                    config_hash = _config_hash(
                        adapter_id, declaration, config)
                    preflight = self._receipt_preflight()
                    if preflight is not None:
                        return self._receipt_failure_refusal(
                            preflight, adapter_id)
                    prior_data = json.loads(json.dumps(data))
                    mutated = (existing.get("integrity") or {}).get(
                        "config_hash") != config_hash \
                        if isinstance(existing.get("integrity"),
                                      dict) else True
                    if mutated:
                        existing["integrity"] = {
                            "config_hash": config_hash}
                        try:
                            self._save(data)
                        except Exception as exc:
                            return self._receipted_refusal(
                                _refusal(
                                    "state_unwritable",
                                    "adapter registry could not be "
                                    "saved; refused typed",
                                    detail=f"{type(exc).__name__}: "
                                           f"{exc}"[:200]),
                                adapter_id, version, "register")
                    prior_cached = None
                    if adapter is not None:
                        prior_cached = self._cache_adapter(
                            adapter_id, adapter)
                    try:
                        receipt = self._receipt(
                            adapter_id, version, "register",
                            "already_registered",
                            detail="identical declaration and "
                                   "config; host re-anchor, "
                                   "idempotent",
                            config_hash=config_hash)
                    except _ReceiptAppendError as exc:
                        rolled = True
                        if mutated:
                            try:
                                self._save(prior_data)
                            except Exception:
                                rolled = False
                        if adapter is not None:
                            self._restore_adapter(
                                adapter_id, prior_cached, adapter)
                        return self._receipt_failure_refusal(
                            str(exc), adapter_id,
                            rolled_back=rolled)
                    if prior_cached is not None:
                        prior_cached.close()
                    return {"ok": True, "created": False,
                            "disposition": "already_registered",
                            "adapter_id": adapter_id,
                            "version": version, "receipt": receipt,
                            "note": "Identical declaration and config; "
                                    "host re-anchored, idempotent."}
                return self._receipted_refusal(
                    _refusal(
                        "version_pinned",
                        "same version with a changed declaration or "
                        "config is refused; a changed declaration is a "
                        "new version"),
                    adapter_id, version, "register")
            integrity_errors = self._integrity_errors(
                adapter_id, existing)
            if integrity_errors:
                return self._receipted_refusal(
                    _refusal(
                        "adapter_integrity_failed",
                        "existing persisted record does not verify "
                        "against its register-act anchor; widening "
                        "comparison against untrusted bytes is "
                        "refused. Host recovery: identical "
                        "re-register to re-anchor, or unregister "
                        "and register fresh",
                        errors=integrity_errors),
                    adapter_id, version, "register")
            widened = widening_changes(
                existing["declaration"], declaration,
                existing.get("config"), config)
        if widened or (existing is None and side_effecting):
            ok, why = self._grant_ok(owner_grant, adapter_id, version)
            if not ok:
                kind = ("attenuation_violation" if widened
                        else "registration_requires_owner_approval")
                return self._receipted_refusal(
                    _refusal(
                        kind,
                        "widening a registered adapter (or first "
                        "registration of a side-effecting adapter) "
                        "requires a new owner grant record; refused, "
                        "registry unchanged",
                        widened=widened, detail=why),
                    adapter_id, version, "register")
        if adapter is None:
            return self._receipted_refusal(
                _refusal(
                    "no_live_driver",
                    "no live driver binds this declaration (the "
                    "only live driver is filesystem.readonly); "
                    "declaration-only adapters are not registered "
                    "or published as doors that cannot serve"),
                adapter_id, version, "register")
        config_hash = _config_hash(adapter_id, declaration, config)
        record = {
            "declaration": declaration,
            "config": config,
            "status": "registered",
            "registered_at": _now(),
            "prior_version": (existing["declaration"]["version"]
                              if existing else None),
            "widened_under_grant": widened or None,
            "grant_id": (owner_grant or {}).get("grant_id")
            if widened or side_effecting else None,
            "integrity": {"config_hash": config_hash},
        }
        preflight = self._receipt_preflight()
        if preflight is not None:
            return self._receipt_failure_refusal(
                preflight, adapter_id)
        prior_data = json.loads(json.dumps(data))
        data["adapters"][adapter_id] = record
        try:
            self._save(data)
        except Exception as exc:
            return self._receipted_refusal(
                _refusal(
                    "state_unwritable",
                    "adapter registry could not be saved; refused "
                    "typed, nothing registered",
                    detail=f"{type(exc).__name__}: {exc}"[:200]),
                adapter_id, version, "register")
        prior_cached = self._cache_adapter(adapter_id, adapter)
        try:
            receipt = self._receipt(
                adapter_id, version,
                "register" if existing is None
                else "register_version",
                "registered",
                detail=("widened under owner grant: "
                        + "; ".join(widened))
                if widened else
                "attenuation-only or first registration",
                config_hash=config_hash)
        except _ReceiptAppendError as exc:
            # No partial mutation: the registry save is rolled
            # back to the exact prior data (best-effort across
            # two files; failure to roll back is disclosed).
            rolled = True
            try:
                self._save(prior_data)
            except Exception:
                rolled = False
            self._restore_adapter(adapter_id, prior_cached, adapter)
            return self._receipt_failure_refusal(
                str(exc), adapter_id, rolled_back=rolled)
        if prior_cached is not None:
            prior_cached.close()
        return {"ok": True, "created": existing is None,
                "adapter_id": adapter_id, "version": version,
                "prior_version": record["prior_version"],
                "widened": widened, "receipt": receipt}

    def register_filesystem(self, root: str,
                            max_bytes: int = DEFAULT_MAX_BYTES,
                            max_entries: int = DEFAULT_MAX_ENTRIES,
                            version: str = FS_VERSION,
                            owner_grant: Optional[Dict[str, Any]] = None
                            ) -> Dict[str, Any]:
        adapter = FilesystemReadOnlyAdapter(root, max_bytes, max_entries)
        result = self.register(adapter.declaration(version),
                               adapter=adapter, owner_grant=owner_grant)
        if not result.get("ok") \
                and self._adapters.get(FS_ADAPTER_ID) is not adapter:
            adapter.close()
        return result

    def unregister(self, adapter_id: str,
                   reason: str = "") -> Dict[str, Any]:
        try:
            with self._locked():
                return self._unregister_txn(adapter_id, reason)
        except _ReceiptAppendError as exc:
            return self._receipt_failure_refusal(str(exc),
                                                 adapter_id)
        except Exception as exc:
            return _refusal(
                "state_unwritable",
                "adapter registry transaction could not run; "
                "refused typed, nothing unwound",
                detail=f"{type(exc).__name__}: {exc}"[:200],
                receipt=None)

    def _unregister_txn(self, adapter_id: str,
                   reason: str = "") -> Dict[str, Any]:
        """Reverse-half: capabilities unlist now, calls refuse typed
        after, past receipts remain readable, unwind receipted."""
        data, refusal = self._load()
        if refusal is not None:
            return self._receipted_refusal(
                refusal, adapter_id, None, "unregister")
        existing = data["adapters"].get(adapter_id) \
            if isinstance(adapter_id, str) else None
        if existing is None:
            return self._receipted_refusal(
                _refusal(
                    "adapter_not_registered",
                    f"no registered adapter {adapter_id!r}; nothing "
                    "unwound"),
                adapter_id, None, "unregister")
        if not isinstance(existing, dict) \
                or not isinstance(existing.get("declaration"), dict):
            return self._receipted_refusal(
                _refusal(
                    "state_unreadable",
                    "adapter record shape unrecognized; refused, "
                    "bytes untouched"),
                adapter_id, None, "unregister")
        preflight = self._receipt_preflight()
        if preflight is not None:
            return self._receipt_failure_refusal(
                preflight, adapter_id)
        prior_data = json.loads(json.dumps(data))
        del data["adapters"][adapter_id]
        try:
            self._save(data)
        except Exception as exc:
            return self._receipted_refusal(
                _refusal(
                    "state_unwritable",
                    "adapter registry could not be saved; refused "
                    "typed, nothing unwound",
                    detail=f"{type(exc).__name__}: {exc}"[:200]),
                adapter_id,
                existing["declaration"].get("version"),
                "unregister")
        # Keep the cached pin until the receipt lands: on receipt
        # failure the record rolls back and the still-pinned
        # adapter keeps serving the originally scoped root, never
        # a re-pin by name into a possibly swapped directory.
        cached = self._adapters.get(adapter_id)
        try:
            receipt = self._receipt(
                adapter_id, existing["declaration"].get("version"),
                "unregister", "unregistered",
                detail=reason or "owner/host unregister; "
                                 "capabilities unlisted, past "
                                 "receipts remain readable")
        except _ReceiptAppendError as exc:
            rolled = True
            try:
                self._save(prior_data)
            except Exception:
                rolled = False
            return self._receipt_failure_refusal(
                str(exc), adapter_id, rolled_back=rolled)
        if self._adapters.get(adapter_id) is cached:
            self._adapters.pop(adapter_id, None)
        if cached is not None:
            cached.close()
        return {"ok": True, "adapter_id": adapter_id,
                "version": existing["declaration"].get("version"),
                "disposition": "unregistered", "receipt": receipt,
                "note": "Grants scoped to this adapter have nothing "
                        "left to act on; past receipts remain "
                        "readable in the adapter receipt log."}

    # -- read tier ---------------------------------------------------------
    def list_adapters(self) -> Dict[str, Any]:
        """Registry listing (not an adapter call; not receipted).
        Records that no longer bind to a live driver are published
        as unavailable, never dressed as servable doors."""
        data, refusal = self._load()
        if refusal is not None:
            return refusal
        receipt_rows, _load_error = self._load_receipt_rows()
        rows = []
        for adapter_id in sorted(data["adapters"]):
            record = data["adapters"][adapter_id]
            if not isinstance(record, dict) \
                    or not isinstance(record.get("declaration"), dict) \
                    or not isinstance(
                        record["declaration"].get("capabilities"), list):
                return _refusal(
                    "state_unreadable",
                    "adapter record shape unrecognized; refused, "
                    "bytes untouched")
            decl = record["declaration"]
            bound = not _binding_errors(decl, record.get("config"))
            integrity_ok = bound and not self._integrity_errors(
                adapter_id, record,
                rows=receipt_rows if receipt_rows is not None
                else [])
            live = bound and integrity_ok
            rows.append({
                "adapter_id": adapter_id,
                "version": decl.get("version"),
                "class": decl.get("class"),
                "provider": decl.get("provider"),
                "capabilities": [{
                    "name": cap.get("name"),
                    "serves_dells": cap.get("serves_dells"),
                    "permissions": cap.get("permissions"),
                    "side_effects": cap.get("side_effects"),
                    "commit_class": cap.get("commit_class"),
                    "bounds": cap.get("bounds"),
                    "verification": cap.get("verification"),
                    "recovery": cap.get("recovery"),
                } for cap in decl["capabilities"]
                    if isinstance(cap, dict)],
                "status": record.get("status") if live
                else ("unavailable_integrity_failed" if bound
                      else "unavailable_no_live_driver"),
                "live_driver": live,
                "note": "Host config (scoped root) is not guest "
                        "surface and is not published here.",
            })
        return {"ok": True, "owner_binding": self.owner,
                "adapters": rows}

    def _live_adapter(self, adapter_id: Any
                      ) -> Tuple[Optional[FilesystemReadOnlyAdapter],
                                 Optional[Dict[str, Any]],
                                 Optional[Dict[str, Any]]]:
        """(adapter, record, None) or (None, None, refusal). A
        registered filesystem adapter is re-instantiated from its
        host config if this process did not register it, after the
        persisted declaration+config re-bind to the live driver."""
        if not isinstance(adapter_id, str) or not adapter_id:
            return None, None, _refusal(
                "invalid_argument", "adapter_id must be a string")
        data, refusal = self._load()
        if refusal is not None:
            return None, None, refusal
        record = data["adapters"].get(adapter_id)
        if record is None:
            return None, None, _refusal(
                "adapter_not_registered",
                f"no registered adapter {adapter_id!r}; "
                "registration is a trusted-host act, not a guest "
                "tool")
        if not isinstance(record, dict) \
                or not isinstance(record.get("declaration"), dict):
            return None, None, _refusal(
                "state_unreadable",
                "adapter record shape unrecognized; refused, "
                "bytes untouched")
        errors = _binding_errors(record["declaration"],
                                 record.get("config"))
        if errors:
            return None, None, _refusal(
                "adapter_unavailable",
                "registered record does not bind to a live driver; "
                "refused, nothing mutated", errors=errors)
        integrity_errors = self._integrity_errors(adapter_id,
                                                  record)
        if integrity_errors:
            return None, None, _refusal(
                "adapter_integrity_failed",
                "persisted adapter record does not verify against "
                "its register-act anchor in the receipt log; "
                "refused, nothing served, nothing mutated. Host "
                "recovery: identical re-register to re-anchor, "
                "or unregister and register fresh",
                errors=integrity_errors)
        config = record["config"]
        adapter = self._adapters.get(adapter_id)
        # ARGUS 02: a persisted re-version (e.g. narrowed root/bounds by
        # another registry/process) must rebuild the cached driver;
        # serving the old config under the new version defeats attenuation.
        # A closed pin does NOT self-heal by re-pinning the root
        # path by name: if the root was swapped while the pin was
        # closed that would serve the swapped directory. It
        # refuses typed (adapter_unavailable) until the host
        # re-registers — a knowing host act. Config-change
        # rebuild below follows the persisted host config.
        if adapter is not None and adapter.config() != config:
            adapter.close()
            adapter = None
            self._adapters.pop(adapter_id, None)
        if adapter is None:
            try:
                adapter = FilesystemReadOnlyAdapter(
                    config["root"], config["max_bytes"],
                    config["max_entries"])
            except ValueError as exc:
                return None, None, _refusal(
                    "adapter_unavailable",
                    "registered adapter root is unavailable; "
                    "refused, nothing mutated", detail=str(exc))
            replaced = self._cache_adapter(adapter_id, adapter)
            if replaced is not None:
                replaced.close()
        return adapter, record, None

    def call(self, adapter_id: Any, capability: str,
             arguments: Dict[str, Any],
             guest: Optional[str] = None,
             session_id: Optional[str] = None) -> Dict[str, Any]:
        """One receipted adapter call — every outcome, including
        refusals before dispatch. Read capabilities only exist in
        U4; anything else refuses before dispatch."""
        presented_cap = capability if isinstance(capability, str) \
            and capability else f"<invalid:{type(capability).__name__}>"
        input_obj = {
            "capability": presented_cap,
            "path": arguments.get("path")
            if isinstance(arguments, dict) else None,
        }
        if not isinstance(arguments, dict):
            return self._receipted_refusal(
                _refusal("invalid_argument",
                         "arguments must be an object"),
                adapter_id, None, presented_cap, input_obj=input_obj,
                guest=guest, session_id=session_id)
        if set(arguments.keys()) - {"path"}:
            return self._receipted_refusal(
                _refusal(
                    "invalid_argument",
                    "arguments carry undeclared fields; the "
                    "capability schema is closed"),
                adapter_id, None, presented_cap, input_obj=input_obj,
                guest=guest, session_id=session_id)
        adapter, record, refusal = self._live_adapter(adapter_id)
        if refusal is not None:
            return self._receipted_refusal(
                refusal, adapter_id, None, presented_cap,
                input_obj=input_obj, guest=guest,
                session_id=session_id)
        version = record["declaration"]["version"]
        declared = {cap["name"]: cap
                    for cap in record["declaration"]["capabilities"]
                    if isinstance(cap, dict) and cap.get("name")}
        if capability not in declared:
            return self._receipted_refusal(
                _refusal(
                    "capability_not_declared",
                    f"adapter {adapter_id!r} declares no capability "
                    f"{capability!r}; undeclared capabilities do not "
                    "exist"),
                adapter_id, version, presented_cap,
                input_obj=input_obj, guest=guest,
                session_id=session_id)
        cap = declared[capability]
        if set(cap.get("side_effects") or []) - {"read_only", "none"} \
                or cap.get("commit_class") is True:
            return self._receipted_refusal(
                _refusal(
                    "tier_not_exposed_in_u4",
                    "side-effecting adapter capabilities wait for the "
                    "grant-gated execute tier; U4 exposes read only"),
                adapter_id, version, capability,
                input_obj=input_obj, guest=guest,
                session_id=session_id)
        # DOCK-08: declared bounds.timeout_s is the enforced bound.
        timeout_s = (cap.get("bounds") or {}).get("timeout_s")
        if not isinstance(timeout_s, (int, float)) \
                or isinstance(timeout_s, bool) or timeout_s <= 0:
            return self._receipted_refusal(
                _refusal(
                    "adapter_unavailable",
                    "declared bounds.timeout_s is not a positive "
                    "number; refused, nothing served"),
                adapter_id, version, capability,
                input_obj=input_obj, guest=guest,
                session_id=session_id)
        deadline = time.monotonic() + float(timeout_s)
        if capability == "read_file":
            result = adapter.read_file(arguments.get("path"),
                                       deadline=deadline)
        elif capability == "list_directory":
            # Missing path lists the root; an explicitly empty path
            # is malformed and refuses, never silently the root.
            result = adapter.list_directory(
                arguments["path"] if "path" in arguments
                and arguments["path"] is not None else ".",
                deadline=deadline)
        else:
            return self._receipted_refusal(
                _refusal(
                    "capability_not_declared",
                    f"no U4 driver for capability {capability!r}"),
                adapter_id, version, capability,
                input_obj=input_obj, guest=guest,
                session_id=session_id)
        if result.get("ok") and time.monotonic() > deadline:
            # Arrived past the declared bound: withhold, receipt
            # the timeout (in-process checks cannot preempt one
            # blocking syscall; the result still never serves late).
            result = _refusal(
                "timeout_exceeded",
                "adapter call exceeded its declared "
                "bounds.timeout_s; result withheld")
        outcome = ("ok" if result.get("ok")
                   else result.get("refusal", {}).get("kind", "refused"))
        verification = (result.get("verification") or {}).get("result")
        try:
            receipt = self._receipt(
                adapter_id, version, capability, outcome,
                verification=verification, input_obj=input_obj,
                guest=guest, session_id=session_id)
        except _ReceiptAppendError as exc:
            return self._receipt_failure_refusal(
                str(exc), adapter_id, original_kind=outcome)
        result = dict(result)
        result["adapter_id"] = adapter_id
        result["adapter_version"] = version
        result["receipt"] = receipt
        return result
