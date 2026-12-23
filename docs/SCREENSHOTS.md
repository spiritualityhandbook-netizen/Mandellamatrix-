# Screenshots — placeholders and capture instructions

Status 2026-12-23: **no real screenshots exist yet.** Nothing on this
page is a screenshot. What exists is a real text capture of the
first-success loop, run sandboxed on 2026-12-23:
[captures/first-success-transcript.txt](captures/first-success-transcript.txt)
(exit 0; create → grow → 1 proposal in the review queue → confirm →
save, ideas=3; reopen shows ideas=3 with the `test` idea present).
Do not crop or present that transcript as a screenshot.

## Text capture (honest substitute, abridged from the transcript)

```text
$ python3 launch.py Wave4Docs
you> create an idea called test
  Created idea: "test" id=test
you> grow ideas 2
    Ringed growth: +0 new +1 evolved (1 duplicate suppressed)
    Nursery pending: 1
you> proposals
  Nursery has 1 proposal(s):
    1. aff=0.234 [evolved] welcome_test_1780
you> confirm all
  Confirmed 1 proposal(s).
you> save
    Session saved.  ideas=3 nursery=0
you> quit
  Goodbye.
# reopen: Loaded session for Wave4Docs.  ideas=3  test idea present
```

("Nursery" in output = review queue; see [VOCABULARY.md](VOCABULARY.md).
Full unabridged output, including stderr and exit codes, is in the
transcript file linked above.)

## Placeholders to capture (exact instructions)

Capture on a clean machine, default terminal, light background,
window ≥100×35, no personal names/paths/keys visible — use the name
`YourName`. Save PNGs under `docs/captures/` with these exact names,
then replace each placeholder row with the image and the date/machine.

| Placeholder file | Exact capture |
|---|---|
| `docs/captures/01-first-success.png` | Fresh clone; `python3 launch.py YourName`; type `create an idea called test`, `grow ideas 2`, `proposals`. Capture after the proposals list, showing "Nursery has 1 proposal(s)" (count may vary — caption the actual count). |
| `docs/captures/02-confirm-and-save.png` | Same session; `confirm all`, `look`, `save`. Capture showing "Confirmed" and "Session saved" with the ideas count. |
| `docs/captures/03-reopen.png` | `quit`, rerun `python3 launch.py YourName`, `look`. Capture showing the loaded session and the `test` idea — this proves persistence. |
| `docs/captures/04-studio-preview.png` | Studio preview open in a browser, proposals visible, with a caption stating Studio cannot confirm/commit yet. Do not stage a confirm button that does not work. |
| `docs/captures/05-join-seats.png` | Terminal: `python3 launch.py signup yourhandle Your Name`, `python3 launch.py seat list yourhandle`, `python3 launch.py whoami`. Redact nothing — use a throwaway handle. |

Alt text for each: one sentence stating what the image proves, e.g.
"Terminal after confirm all and save: 1 proposal confirmed, session
saved with 3 ideas." A screenshot that does not prove its caption
does not ship.
