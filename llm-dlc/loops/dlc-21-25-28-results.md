# Repeated deferrals, exact draft paths, and partners who have stopped

Round `zip-6` on the pairs tools (`python3 factory pairs`), on `7425ba256246868a09ea27913cf6278a4307a337`, one commit for each task.
Every problem was shown on that line first, with a made-up journal and repository. The journal's format is unchanged.

## A repeated deferral (28)

A note was left for a checkpoint, and its recipient deferred it to `stop`. Then the same decision was repeated.

| Repeated with | Before | After |
| --- | --- | --- |
| The same reason and boundary | success | success, nothing written |
| `--until handoff`, a made-up boundary or none | **success** | refused |
| Another reason, revision or decision | refused | refused |
| The item that followed can't be read | **success** | refused |
| The sender leaves the same note again | "at **checkpoint**" | "at stop" |

`decide` in [`pairs.py`](../../build/orchestration/pairs/pairs.py) checks its arguments first. The first decision doesn't record the new boundary,
so a repeat is compared with the item that followed it.

## Exact paths of a draft (25)

`pairs sync --draft` moves unfinished work only if the incoming line leaves its files alone.
The first path in each list had lost a space or a line break at its edge. Tried with a real jj repository:

| Draft changes | Line changes | Before | After |
| --- | --- | --- | --- |
| `" shared"` | `" a"` and `" shared"` | **moved** | refused |
| `" shared"` | `"shared"` | **refused** | moved |
| `"a\rb"` | `"a\nb"` | **refused** | moved |
| `"x"` | `"x/y"` | refused | refused |
| `"x"` | `"xy"` | moved | moved |
| `"old"` renamed to `"new"` | `"old"` | refused | refused |

jj now prints each path as JSON ([`pair_moves.py`](../../build/orchestration/pairs/pair_moves.py)). The reviewer compared 857 scripted cases with a plain
reference and tried eight in a real repository, with both ends of a rename. The comparison still looks at every pair of paths.
No count for 1,000 paths was made, because exactness was the point.

## A full inbox (21), left out

An inbox of 9 notes takes 29 calls of about 3 ms, and no batch so far had more. Reading them together would save less than a tenth of a second
and need a second reader that checks each answer by hand. The check for a changed owner or topic during the read already works.

## Notes that arrive late, partners who look absent

| Case | Before | After |
| --- | --- | --- |
| A partner declared a stop | not in the list | `stopped 2026-12-25 22:03 UTC`, until it checks again or reports work |
| The first `pairs sync` of a round | still `assigned` | `working`, with the round as its phase |
| A note from one reviewer to the next in the same round | arrives at the stop | arrives at a checkpoint |

- The automatic `working` never replaces a report of the owner's own, not even one that comes in during the sync.
- `pairs updates` doesn't show a stop either, so nothing is built twice. A `pairs NAME --wait` now also ends when that partner stops.
- Advisors, the log and the watcher still wait for a stop, also in the same team and round. The suggestion was to let everyone in, but an
  earlier test protects that boundary on purpose.
- [`pair.md`](../../.claude/skills/pairs/pair.md) has three new sentences: a worker takes its notes after the plan and before building, a reviewer
  leaves its last note before it reports `reviewed`, and `blocked` means that the pair can't go on by itself.

## Checks

Five quick tests are new or extended in [`test_pairs.py`](../../factory/test_pairs.py). Those for the deferral and the paths fail against the
earlier code. The quick tests and the replays passed. The slower tests haven't run, among them seven in that file that use a real journal.
The list and the deferral were tried on a made-up journal by hand instead.

- Escapes none

## Stopping point

Reached for 28, 25 and the late notes. 21 is closed without a change.
