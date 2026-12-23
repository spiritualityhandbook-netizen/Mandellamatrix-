# form/duobeta/ — generation-stamped activity ledger

What it is: a counter (`generation`) plus an append-only,
timestamped ledger of detail strings. `evolve(detail)` increments
the counter by one and appends the entry whole. That is all.

What it is not: evolution, living growth, or self-understanding.
There is no selection, fitness, variation, inheritance, feedback,
or learning in this package, and behaviour does not change based
on outcomes. The names `DuoBeta` / `evolve` / `generation` are
historical canon kept for persistence compatibility; read them as
"activity ledger" / "log step" / "step count".

`selfgrow.py` is an experimental cycler over 12 hard-coded seed
strings; it proves the seeds snap, not that the capabilities they
name exist. Learning proposals, where they exist, live in
`form/mandell/duobeta_learn.py` behind the proposal/confirm path —
not in this package.
