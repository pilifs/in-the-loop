# Rebuild a private session index

This [Core trial](itl_session_index.py) reads a complete selection of invented, authorized
[JSONL readings](sessions.md) and [Antigravity snapshots](antigravity.md). It answers one
question about a commit. Does the supplied maker evidence name exactly one current reading?
It never observes a client, runs a callback or opens a live history.

## Try one commit

Run with `PYTHONPATH=core/engine/python` in the checkout. The second refresh withdraws the
binding while keeping the same session and revision.

```python
from contextlib import closing
from dataclasses import replace
import sqlite3
from itl_session_index import refresh
from session_index_trial import stages

_, readings, commit = next(stages())
with closing(sqlite3.connect(":memory:")) as db:
    first = refresh(db, readings, [commit])
    later = refresh(db, readings, [replace(commit, makers=())])
assert first["commits"][commit.oid]["maker"] == readings[0].stream
assert later["commits"][commit.oid]["state"] == "unknown"
```

Use an idle SQLite connection dedicated to this disposable projection. Give `refresh` the
entire allowed set of unmodified Core readings, full commit IDs, trees, ordered parents and
any independent maker claims. A claim names a `pin(reading)`. It covers the projected facts,
source handles, generation, policy, decoder, gaps and source positions. The digest identifies
a reading. Only the caller can establish who made a commit. A changed cut requires fresh
evidence. The caller keeps any permitted earlier readings separately.

- In `sources`, the stream handle selects a snapshot. JSONL byte offsets cover complete lines.
  Database positions and companion gaps remain separate. No tool arguments or resume hints
  enter the index. Handles, links and digests are private.
- In `commits`, a single current pin gives a `bound` maker stream. Inspect that stream's own
  gaps. Repeated identical claims count once. Distinct pins give `conflict`. A missing pin
  target gives `unavailable`. No claim gives `unknown`. Only a bound claim selects a maker.
- Pass unavailable stream handles in `unavailable=` to replace their old facts with gaps.
  Leave withdrawn claims and excluded streams out. An empty selection clears the projection.
  An incomplete enumeration is unsafe to treat as an empty selection.
- The reader checks all supplied inputs on each call. SQLite writes only changed streams,
  commit facts and links. A changed stream is replaced as a unit because a late marker can
  invalidate its prefix. Comparison and output still cost time proportional to the full view.
  Refresh commits positions and facts together before returning. On failure show the current
  view as unavailable. Recheck the authorized set before retrying. For a clean rebuild give
  the same inputs to an empty database. Keep custody records elsewhere.

## What the trial checked

The [tests](test_session_index.py) start with one Codex session and one commit. They compare
every update with a clean database, reopen the incremental database between steps, discard it
and repeat. An unfinished line gains its LF. A truncation starts a new generation. A rewrite
changes exit 7 to 0 without changing length. A separately supplied Claude helper arrives late.
A link is withdrawn and the policy changes. A second fixture changes the Antigravity companion
while the database stays fixed. A temporary SQLite trigger interrupts a withdrawal after a
source update. Reopening finds the previous facts and binding together. Retrying produces the
same view as a clean rebuild. This exercises a statement failure, leaving power loss untested.

Run `python3 core/engine/python/session_index_trial.py` with a private scratch directory in
`TMPDIR`. The [measurement](session_index_trial.py) runs the ten Codex and Claude stages twice,
each time with a new directory. On 1 January 2027 with Python 3.14.4 and SQLite 3.46.1, every
repeat and fresh rebuild agreed. The measurements below describe this small fixture only.

| Pass | First refresh | Changed median | Unchanged median | Clean rebuild median | Index file | Python peak | Process peak RSS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| First | 10.51 ms | 9.50 ms | 0.261 ms | 9.84 ms | 32,768 B | 15,600 B | 23,912 KiB |
| After discard | 9.99 ms | 8.28 ms | 0.292 ms | 10.83 ms | 32,768 B | 15,600 B | 23,912 KiB |

Wall time begins with `refresh` and ends after commit and return. It excludes opening connections
and decoding inputs. There are nine changed calls, ten immediate repeats and ten empty-database
rebuilds per pass. The index size is the largest committed main file, excluding journals and
comparison copies. A separate pass measures traced Python allocations, excluding native SQLite
memory. Linux reports peak resident memory for the whole process, cumulative across passes.
These figures do not estimate live workloads or hook delay.

## Remaining inputs

Keep [S6](../../../session-restructure.md#work-log) open. Before a broader comparison, supply
the following evidence from the other rows.

| Row | Needed for the next check |
| --- | --- |
| S1.3 | An authorized enumeration by repository, worktree and stream with policy, generation, exclusions and explicit discovery gaps. Distinguish withdrawal from failed discovery. |
| S2 | Original positions and scoped identities for excluded copies, late helpers and unresolved ownership. The trial supplies the helper independently and infers no family relationship. |
| S4 | Response and effect identities, usage origin and missing counts distinct from zero. |
| S5 | Attempt identities and explicit links with unmatched or ambiguous evidence. Later compare delivery orders, read volume, losses and delay with the existing path. |

The trial supplies a single latest projection per stream and commit object. Multiple operations
on one object, authenticated binding history, cross-source continuity, live access and export
integration remain outside this first check.
