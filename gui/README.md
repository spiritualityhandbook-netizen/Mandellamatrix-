# Mandellamatrix Studio

> **PRERELEASE — public and experimental.** See [LIMITATIONS.md](../LIMITATIONS.md).


The creative-tool GUI for Mandellamatrix — a dark studio interface
in the FL Studio / Photoshop tradition, built for the way
Mandellamatrix actually works: a rack of 101 Dells, a visual flow
canvas, a plain-English box, an inspector, a live store
browser,
and a receipts timeline for everything you run.

## Launch

From the repository root:

```
python3 -m gui.server --principal your-handle --port 8765
```

Then open http://127.0.0.1:8765 in a browser.

- `--principal HANDLE` — registered principal (see
  `launch.py signup`) whose program to open. Default: the
  registry's owner principal; if none exists, Studio starts with
  no principal selected and you pick one top-right. An unknown
  handle refuses to start. Identity is never a typed name:
  `/api/owner` selects a registered principal by handle, and a
  legacy typed `owner` field refuses. Programs are keyed by
  handle; pre-registry programs under a typed name are not
  silently adopted.
- `--port` — default 8765. `--host` — default 127.0.0.1
  (local only).

No dependencies beyond Python's standard library and the
repository itself.

## How it works

The Studio is a front-end, not a second engine. The server
(`gui/server.py`) reaches the program only through its public
paths — `open_program`, `execute_seed`, the canonical Dell
registry, and the growth lens. Execution is proposal-only
(execute-door closure, 2026-12-22): you speak plain English
(seed syntax typed in the English box refuses — the chain is
built for you), the proposal lands PENDING in your Nursery
origin-stamped, you review the AI chain of thought (the seed
trace, read-only but scrollable/selectable), and RUN PROPOSAL
runs that landed pid under cross-process owner+Nursery locks,
consumed stamp-before-run: the durable executed-once stamp is
written before the chain runs, so a crash or executor failure
can never make the same proposal run twice (recovery is
reworded English or your sovereign disposition). Proposals
are bounded to reviewed shape: allowlisted Dells with their
canonical terms, `>>` joins only, no typed args, at most 16
atoms. There is no seed-writing surface and no arbitrary-seed
door; Studio cannot run non-allowlist or sovereign Dells at
all — sovereign steps (Commit, Lock, the learning gate) stay
yours, outside Studio execution. Lock scope is one machine/
filesystem (Studio-vs-Studio and Studio-vs-propose); a writer
taking neither lock can still interleave status changes —
acceptance items include the 16-atom cap, English
`::`/bracket refusal, and consumed-but-unrun recovery.

## Layout

- **Transport bar** — engine status LED, principal switcher
  (registered principals only).
- **Dell Rack** (left) — all 101 Dells, Core I (00–50),
  Core II (51–99), Omega (100), searchable by name, number
  or manor. Click one to inspect it — the rack is
  inspect-only, it never inserts or drags anything into a
  seed. A search with no matches says so (Esc clears it).
- **Flow Canvas** (center) — the landed proposal's chain
  drawn as Dell cards. The drawing is the engine's
  own parse (`/api/parse` → `form.mandell.seed.parse_seed`):
  real flow operators, arguments and labels, and if a seed
  does not parse, the canvas shows the parser's reason
  instead of a guessed chain. After a run, cards are painted
  from the run's real per-atom receipts (ok / failed /
  skipped with its reason) and a verdict chip summarises the
  chain (OK / PARTIAL / FAILED). Runs that carry no per-atom
  receipts leave the canvas neutral — outcomes are never
  inferred. Click a card to inspect its Dell. Cards are
  width-capped and long argument values wrap inside the
  card instead of stretching the canvas sideways — text
  wraps, it is never truncated or hidden.
- **Say It In English** — the only input language. THINK IT
  THROUGH translates (deterministic compiler, or the docked
  AI seat for arbitrary English), lands the proposal PENDING
  in your Nursery, and shows the chain; RUN PROPOSAL runs
  that landed pid once. Editing the English or switching
  owner disarms RUN — the armed chain belongs to the exact
  English and owner that landed it. Running does not confirm
  it.
- **People & AI Seats** — every registered principal with
  their AI seats (name, provider/model label, proposer/checker
  role, owner badge), rendered from `GET /api/seats`. The
  add-seat form and each seat's remove form POST to
  `/api/seats` under the session token. The panel creates no
  principals — signup is `launch.py signup`, named in the
  empty state.
- **AI Chain Of Thought (Seed)** — the read-only trace under
  the English box, syntax-tinted for inspection, scrollable
  and selectable for long chains. You never write this; there
  is no run control on it.
- **Examples** — plain-English examples that fill the English
  box only; they neither think nor run. Every shipped example
  is landing-and-execution-verified by the GUI test suite.
- **Inspector** (right) — the selected Dell's registry entry,
  or the full receipt of your last run.
- **Store** (right) — the program's live key/value store,
  with a type tag per value (string / number / boolean /
  list / object / null) and expand/collapse for long values.
  Click a row (or focus it and press Enter) to fill the
  English box with "what is <key>?" — filling runs nothing.
- **Growth** tab — the principal's growth field through the
  canonical lens, grouped by stage in order (seed → sprout
  → stem → branch → leaf → fruit). Plants whose identity the
  lens cannot prove are grouped last under "NO STAGE CLAIM"
  — the Studio never invents a stage. Click a plant card
  (or focus it and press Enter) to inspect its proven facts
  in the inspector: node id, label, stage, stage source and
  score, exactly as `/api/growth` returned them — a plant
  with no proven stage shows "no stage claim", and
  inspecting never changes anything.
- **Console** tab — the session log: each run's seed, its
  full result, and a one-line summary (OK / PARTIAL / FAILED
  with atom and skipped counts) taken from that run's real
  receipts; runs whose results carry no per-atom receipts say
  so instead of inventing counts. Click a run's seed line
  (or focus it and press Enter) to show that chain trace,
  exactly like a receipt — display never runs it.
  **Clear console** empties the log view only — receipts
  and program history stay.
- **Receipts** (bottom) — every run this session, newest
  first, with honest ok / failed / skipped verdicts. Click
  a receipt (or focus it and press Enter) to show its chain
  trace for inspection — display never runs it, and a past
  run has no re-run affordance; a new run starts from plain
  English and a freshly landed proposal.

## Keyboard shortcuts

- **Enter** in the English box — THINK IT THROUGH.
- **/** — jump to the rack search (when you are not already
  typing in a field).
- **Esc** — clear the rack search, the Dell selection and
  focus. Esc never touches your English or the trace.

## Honesty notes

- A Dell that did not run is shown as **skipped** with the
  engine's own reason — never as if it had executed.
  Reserved/sovereign/non-allowlist chains cannot be landed as
  runnable at all, so Studio never presents them as runnable.
- Empty states say what is empty and what to try next: an
  empty store suggests a first `Set`, an empty growth field
  explains that growth appears as ideas are planted, and if
  the server cannot be reached the transport bar shows the
  connection error instead of a silent blank page.
- Switching principals switches the whole program in the UI:
  each principal has their own store, history and growth field,
  keyed by handle. (That is a UI statement — the local API takes
  the principal handle from the request and resolves it against
  the registry, gated by the session token; see the server
  module docstring for the local security posture. The local
  registry records who you claim to be on your machine; it is
  not authentication.)

## Testing

The Studio API has a regression suite that drives the real
server over HTTP — assets, registry fidelity against the
canonical Dell registry, parse refusals, proposal-door store
round-trips, arbitrary-seed refusal, every shipped English
example, growth-lens fidelity, principal isolation and error
states. The execute door itself (refusal matrix, replay pin,
tampered/planted records, RUN SEED absence) is pinned by
`form.english_dock_test`:

```
python3 -m form.gui_api_test
python3 -m form.english_dock_test
python3 -m form.regress
```
