# Front door — build summary

Owner model implemented: anybody can maintain Mandellamatrix;
mostly AI maintains it (Muse included), sponsored by named
humans. Humans sign up, name themselves, bring their own AIs.
Humans merge, AIs propose, only the owner certifies.

## Built

- **`form/principals.py`** — principal registry. Named human
  principals (unique lowercase handle, display name, created date,
  owner flag) in state-dir JSON (`$MANDELLAMATRIX_STATE_DIR` or
  `form/state/principals.json`), atomic writes. AI seats per
  principal: name, provider/model label (never a key), role
  proposer|checker. Permission matrix enforced in code:
  human propose/check/merge; owner + certify; proposer seat
  propose only; checker seat check only. Sybil rule:
  `can_check` requires checker principal ≠ proposer principal.
  Reserved handles (operator/system/admin/…) refused; owner can
  be claimed only while no owner exists.
- **First-run flow (`launch.py`)** — returning principal
  recognized by handle/display name; new name offered signup
  interactively instead of silently becoming a principal;
  first run with no principals offers signup and owner claim;
  non-interactive runs print a plain notice and proceed (scripts
  keep working). `--help` safe, unknown flags exit 2.
- **CLI** — `launch.py signup|whoami|seat add|list|remove`;
  REPL `whoami`, `seat list|add|remove`, `signup`, listed in
  `help`. Plain words, refusals with reasons.
- **Studio surface (`gui/server.py`)** — `GET /api/seats` returns
  principals+seats panel data; `POST /api/seats`
  (add/remove) under the existing session-token discipline.
  No fake UI: the static page does not render a seats panel yet;
  hook point is the endpoint above plus a panel section in
  `gui/static/` consuming it.
- **Docs** — JOIN.md, README front-door section, and
  CONTRIBUTING.md updated to match the implementation exactly,
  including the Sybil rule and checker-pool expectation.
- **Tests** — `form/principals_test.py`, 30 checks, sandboxed:
  **30/30 pass** (signup validation, owner claim, seat CRUD,
  permission matrix, Sybil rule, persistence reload). Edited
  files syntax-checked sandboxed. Nothing run on host, no real
  state touched.

## Remaining gaps (honest)

- Identity-by-typed-string still exists outside the touched
  paths: `form/open.py` `Program(owner="Operator")` default and
  owner-string plumbing, `gui/server.py --owner` / `_ACTIVE_OWNER`
  and `/api/owner` switch, `form/give_blank.py`,
  `form/seed_strong_ideas.py`, persist owner paths. The registry
  now exists to replace these; wiring Program/GUI owner to a
  registered principal is the next step, deliberately not done
  blind while verification work is in flight.
- Local registry is not authentication: it records who you claim
  to be on your machine. Public identity remains the GitHub
  account (2FA for merge rights, per JOIN.md); merge/certify
  enforcement on GitHub is branch protection + human review.
- Studio static page has no seats panel UI yet (endpoint ready).
- Checker pool is a process (CONTRIBUTING/JOIN), not software;
  `can_check` is the local enforcement primitive.
- Registry not yet in the regress harness list; test is
  standalone-runnable (`python3 -m form.principals_test`).
