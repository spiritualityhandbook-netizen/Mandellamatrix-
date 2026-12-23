# Security Policy

## Reporting a vulnerability

Please report suspected vulnerabilities privately — do not open a
public issue for an exploitable bug, and do not include real
credentials, tokens, or personal data in a report.

- Preferred: GitHub private vulnerability reporting for this
  repository (Security tab → "Report a vulnerability").
  - Include: affected version/commit, the component (e.g. `gui/server.py`,
  `form/dell_matrix/live_visual.py`, CI workflow), steps to reproduce
  against your own local copy, and observed vs. expected behaviour.
- Please give maintainers a reasonable window to fix and release
  before public disclosure. We will acknowledge reports and credit
  reporters who want credit once a fix is out.
  
If you believe a credential has been exposed (yours or the project's),
say so in the report subject so it can be rotated first and analysed
second.

## Supported versions

Mandellamatrix is **prerelease** software. There are no stable releases
and no backported security fixes yet.

| Version | Supported |
| --- | --- |
| Latest `main` | ✅ security fixes land here |
| Any older commit / snapshot | ❌ update to latest `main` |
| Tagged prereleases (if any) | ❌ unless a release note says otherwise |

## Local-server threat model

Mandellamatrix runs local HTTP servers for its UIs (the studio GUI in
`gui/server.py` and the live visual bridge in
`form/dell_matrix/live_visual.py`). They are designed for a single
user on their own machine, bound to loopback. **Loopback is not
authentication.** The threats they are built to resist are web-borne:

- **Cross-origin forgery (CSRF-like):** a malicious website in the
  user's browser trying to POST commands to the local server. Defence:
  a per-launch session token served only inside the app's own page and
  required as a request header (`X-Studio-Token` in `gui/server.py`;
  `X-Live-Token` implemented for `live_visual.py` — applied as a text patch, runtime verification is a first-run gate), plus Origin checks.
  A cross-origin page can neither read the token nor set the header
  without a CORS preflight the servers never grant.
- **DNS rebinding:** an attacker domain resolving to `127.0.0.1`.
  Defence: a Host allowlist (`127.0.0.1`, `localhost`, `::1`) checked
  on every request.
- **Oversized / malformed bodies:** request bodies are capped
  (65,536 bytes → HTTP 413) and must be `application/json`
  (otherwise HTTP 415), checked before the body is read.

Explicitly **out of scope / not defended**:

- **Untrusted local processes or other local users.** Any local
  process that can fetch the app's page can obtain the session token.
  Excluding them requires OS-level authentication.
- **Network exposure.** Do not port-forward, tunnel, reverse-proxy,
  or bind these servers to a non-loopback interface on an
  untrusted network; the servers refuse non-loopback binds and
  offer no remote-exposure override. There is no
  TLS, no user accounts, and no rate limiting; the token is a
  browser-forgery defence, not a network credential.
- **A compromised browser, OS, or Mandellamatrix checkout.**

State endpoints (`/state`, `/api/state`) can reveal local program
state; treat anything they return as private to the machine.

## Secret handling

- API keys (see `.env.example` for the names used:
  `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `GOOGLE_API_KEY`,
  `XAI_API_KEY`, `GITHUB_TOKEN`) belong in environment variables or a
  local, git-ignored `.env` — never in source, docs, test fixtures,
  director reports, or commit messages.
- `.gitignore` blocks `.env*` (except `.env.example`), key files
  (`*.pem`, `*.key`, `id_rsa*`, `id_ed25519*`, …), and
  `credentials*` / `*secret*` paths. Ignoring is prevention, not a
  guarantee: CI runs a secret scanner (gitleaks) on pushes and pull
  requests, and a finding fails the build.
- **If a secret is committed, it is compromised.** Rotate/revoke it
  at the provider first. Removing it from the tree or rewriting
  history afterwards is cleanup, not remediation — assume anything
  pushed was copied.
- Per-launch UI session tokens are ephemeral: never log them, paste
  them into reports, or reuse them as credentials elsewhere.
- In CI, use the automatically provided `GITHUB_TOKEN` with
  least-privilege `permissions:` blocks; do not add personal access
  tokens as repository secrets unless a workflow demonstrably needs
  one, and scope any such token to the minimum.

## Personal data (PII)

Mandellamatrix state, logs, snapshots, and generated reports are local
artifacts and may contain personal information (names, paths, free
text the user typed). They are git-ignored where generated
(`form/state/`, `*.log`) and must stay that way:

- Do not commit state directories, logs, or generated HTML/snapshots.
- Do not paste state payloads, logs, or report excerpts containing
  personal data into public issues or pull requests; redact first.
- This repository started as a scrubbed snapshot with no personal
  data or credentials carried over (see MANIFEST.md). Keep it that
  way: no scanner allowlist entries that blanket-suppress findings,
  and never copy historical personal data into new files.
  
## Dependencies and CI

- GitHub Actions workflows should pin third-party actions to a full
  commit SHA (with a version comment), run with
  `permissions: contents: read` unless a job needs more, and never
  execute untrusted pull-request code with secrets available.
- Treat workflow changes as security-sensitive: they run with
  repository credentials.
