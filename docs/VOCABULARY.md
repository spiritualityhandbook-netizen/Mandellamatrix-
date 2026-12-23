# Vocabulary budget — plain words first

Status: prerelease, 2026-12-23. Public docs use **at most 12 core terms**.
Everything else is either plain English or a legacy/internal name that
must be translated on first use. If a new term cannot replace one of
the 12, it does not enter beginner docs.

## The 12 core terms

| # | Core term | Means | Legacy/internal alias |
|---|---|---|---|
| 1 | **Idea** | A thing you create and keep | unit, node |
| 2 | **Grow** | Ask the system to develop ideas into proposals | ringed growth |
| 3 | **Proposal** | A suggested change, not yet true | pending item |
| 4 | **Review queue** | Where proposals wait for your decision | **Nursery** |
| 5 | **Confirm** | You accept a proposal; only then it counts | commit (sovereign step) |
| 6 | **Reject** | You decline a proposal | — |
| 7 | **Look** | See your ideas and where they connect | lattice view, plane |
| 8 | **Save** | Write state to disk so it survives restart | Keep (Dell 10) |
| 9 | **Principal** | A registered named human | owner label (old, unbound) |
| 10 | **Seat** | One AI role slot belonging to a principal | AI seat |
| 11 | **Checker** | A distinct principal who reviews work | checker seat (role) |
| 12 | **Certify** | The human owner accepts a release; AI cannot | CHECKED ≠ CERTIFY |

The six-verb loop uses only terms 1–8:
`create → grow → proposals → confirm → look → save`.

## Alias layer (translate on first use, then use the plain word)

| You may see | Say instead | Note |
|---|---|---|
| Nursery | Review queue | e.g. "Nursery pending: 1" = 1 proposal waiting |
| Dell | Operator | Dells are Mandell's numbered operators |
| Mandell | The language | Mandellamatrix = product, Mandell = language |
| Seed | A typed Mandell command | Beginners use plain English instead |
| Lattice / plane | The map of your ideas | What `look` shows |
| Manor | An operator's meaning/domain | Registry wording, reference only |
| Dock / HCN | AI connection (experimental) | Internal names; do not expand or market |
| Studio | Browser preview | Cannot confirm/commit yet |
| Live visual | Live browser view (preview) | Localhost + per-launch token |
| Sovereign step | A decision only the human makes | Confirm, certify, teach |
| Ringed growth | Grow | Output wording may still say this |
| CHECKED | AI-reviewed | Never a synonym for certified |

Rule for writers: first mention may give the alias in parentheses —
"review queue (Nursery)" — after that, plain word only. Code
identifiers (`form/`, `dell_matrix/`, `dellmatrix_*`) keep historical
spelling for stability and are not vocabulary to learn.

## Starter 12 operators

Mandell has 101 numbered operators (00 Nova–100 Omega;
`form/mandell/registry.py`). **You do not need them to start** —
plain English routes to them. These 12 are the ones worth recognizing
first, because the core loop and its output use them. Meanings are
the registry's own "manor" definitions, shortened.

| Dell | Operator | Means | Where a beginner meets it |
|---|---|---|---|
| 08 | Create | Instantiate | `create an idea called test` |
| 13 | Loop | Iterate until | `grow ideas 2` (2 cycles) |
| 37 | Nurture | Review-queue lifecycle | Proposals waiting to confirm |
| 10 | Keep | Pin / persist | `save` |
| 09 | Show | Render / output | `look` and status views |
| 07 | Link | Connect / reference | Ideas connecting to each other |
| 04 | Transform | Convert / reshape | Grow developing an idea |
| 21 | Merge | Two → one | Combining ideas/proposals |
| 22 | Split | One → parts | Breaking an idea apart |
| 46 | Rank | Score | `rank` orders the review queue |
| 12 | Test | Validate / assert | Checking a claim or idea |
| 45 | Translate | English ↔ Mandell | The trace shown under your command |

Honesty note: this is a reading list, not a promise that each name is
a standalone beginner command. The supported beginner surface is the
six-verb plain-English loop in the [README](../README.md); operator
syntax is reference material. The other 89 operators stay out of
beginner docs until a task needs one.
