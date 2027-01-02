# Rebuild a private session index

This [Core trial](itl_session_index.py) reads a complete selection of invented, authorized
[JSONL readings](sessions.md) and [Antigravity snapshots](antigravity.md). It answers one
question about a commit. Does the supplied maker evidence name exactly one current reading?
It never observes a client, runs a callback or opens a live history.

Import `Commit`, `family`, `pin`, `refresh` and `refresh_selection` from the
[offline package](sessions.md#use-the-exported-names). The examples below use
additional invented fixtures from the checkout. Trial scripts stay in the repository.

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

## Keep a response with its thread

Pass the [thread reader](sessions.md#check-one-family-of-supplied-threads) results and matching
bytes to `family` before `refresh`. Use one root and the current children, each with a distinct
physical stream. For example, the [invented family](session_index_growth.py) below adds a
helper outside the original root stream.

```python
from contextlib import closing
import sqlite3
from itl_session_index import family, refresh
from session_index_growth import history, root_of, helper

data = history(4)
root = root_of(data)
child = helper(root)
rows = family((root, data), child)
with closing(sqlite3.connect(":memory:")) as db:
    view = refresh(db, rows)
parent = view["sources"][root.stream]["accounting"]
assert parent["responses"][-1]["usage"]["tokens"]["output"] == 1
assert parent["totals"][-1]["tokens"]["output"] == 2
```

Each member has its own `pin`. The parent retains its pin when a helper arrives.
The index checks each selected family again before writing. Only one current cut per
thread is allowed across all supplied families, even when the streams differ. A child separated from its
pinned parent, mismatched bytes or a conflicting cut raises `ReadGap`. Resolve the input
and obtain a fresh view. Never carry the previous answer forward as current.

- `lineage` records the thread, kind, cut, parent and parent cut, copied row count and
  reconciliation gaps. Original rows include the copied prefix. Only new operations and
  responses belong to the fork. Inspect `snapshot` for observations at their original rows.
- `accounting` preserves the [response projection](responses.md) for that thread. Message, call and
  effect handles are session-scoped. Pair them with `lineage.thread` because a Claude helper
  can share the root session and message IDs.
  Keep individual `responses` separate from `totals`. A missing count stays missing, an explicit
  zero remains zero and an interruption is independent of usage. A late conflicting marker
  can withdraw previously visible facts. Inspect both sets of gaps.
- An ordinary root reading or Antigravity image supplied directly to `refresh` has no response
  projection. Missing accounting cannot establish zero usage.

The [thread tests](test_index_threads.py) compare an append, truncation, same-length rewrite,
late conflicting marker and a late helper with fresh builds. A fork copies five parent rows
and records its first new usage on row seven. A forced statement failure rolls back a late
helper and the simultaneous withdrawal of a commit link.

## Measure growth

Run `python3 core/engine/python/session_index_growth.py` in a private scratch environment.
Two passes with response reader `82a682fc87bb` start from empty SQLite files. Each root has one metadata row followed by one
effect and one usage sample per response. The same one-response helper arrives late.
Every update with the helper matched both an immediate repeat and a new on-disk rebuild.
Adding the helper wrote one row at all three sizes.

| Root responses | Root bytes | Index bytes | Python peak bytes | Family ms | Late helper ms | Repeat ms | Rebuild ms |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 385 | 32,768 | 29,392 | 0.17 | 18.11 | 0.52 | 19.26 |
| 32 | 10,747 | 53,248 | 169,708 | 1.32 | 24.36 | 0.59 | 21.70 |
| 512 | 173,988 | 385,024 | 2,482,798 | 18.46 | 17.33 | 3.53 | 19.78 |
| 1 | 385 | 32,768 | 28,891 | 0.19 | 13.81 | 0.37 | 20.71 |
| 32 | 10,747 | 53,248 | 168,654 | 1.96 | 18.93 | 0.71 | 25.05 |
| 512 | 173,988 | 385,024 | 2,481,237 | 22.67 | 20.33 | 7.85 | 13.91 |

Family time covers root reconciliation, response extraction and encoding after reading the
thread. Other times cover one `refresh` through commit and return, excluding opening the
connection and preparing members. Size is the committed incremental database after the
helper arrived. The separate allocation pass measures root decoding, family projection
and an in-memory refresh with the helper. It excludes SQLite's native memory and input
construction. The whole Linux process peaked at 38,048 KiB RSS across the six runs.
These single observations show growth in allocation and output size. Write times vary
with host load. They establish no speed advantage.

## Include a launcher cut

`refresh(db, members, commits, launcher=data, bindings=links, reports=hooks)` takes the
current members from `family` and the approved immutable launcher JSONL bytes. See the
[attempt example](attempts.md) for an explicit `AttemptLink`. Use the same root and
native bytes to produce the members. The index runs the comparison against these exact
threads. It never accepts a previously computed answer for another cut.

The optional `launcher` section of the returned view contains the complete comparison.
Its `launcher` digest pins the event bytes. Inspect `attempts`, `comparisons`, `unmatched`
and `gaps` together. A missing launch, one-ended call or stale binding can remain visible
even with complete accounting. Neither a bound attempt nor a hook comparison identifies
the maker of a commit. Only family members have verified thread evidence here.

Supply all remaining links and reports again on each refresh. Omitting a link withdraws it.
Use `launcher=b""` to compare with a known empty event stream. Omit the launcher and its
inputs together to remove the comparison. The same SQLite transaction stores the comparison,
sources and commit claims. Only a change in the projection writes a replacement.

The [launcher tests](test_index_attempts.py) exercise delivery before and after the native
cut, a repeated settlement event and a missing event stream. They keep each stream's
internal order. Repeating identical input writes no rows. Every refresh matches a clean
rebuild from the same pins. Changing policy makes the old link unavailable. Supplying
both old and new claims gives a conflict. Withdrawing the claim leaves the attempt
unknown. An interrupted catch-up rolls the old comparison and sources back together.
The trial observed zero calls to either event emission entry point.

## Refresh a complete source selection

Use [discovery](session-sources.md) on a frozen, invented project first. For each selected
root supply its native session ID and the exact bytes whose digest discovery recorded.
The host must have obtained those bytes and any independent step images with permission.
Keep the mapping private. This trial never reopens a path.

```python
from itl_session_index import refresh_selection

# selection is the result of discover. The host holds one frozen input per stream.
view = refresh_selection(db, selection, inputs, policy=policy, databases=images)
```

`inputs` maps each `root.stream` to `(session_id, data)`. `images` maps just the Antigravity
streams to separate frozen SQLite images. A selected companion alone supplies no steps.
Pass the same policy string that you used for discovery. You can supply the same commits,
launcher bytes, bindings and pinned hook reports as for `refresh`. Only reports for selected
sessions are accepted here. Give the host's independently authorized launcher evidence
separately. Selection never grants access to a launcher, helper or database.

For the JSONL roots this path reads the selected generation afresh, including generation
zero. It uses `root.source` as the stream label, verifies the resulting stream, policy,
client and session, and checks the digest and length of the **whole** input, including
any partial tail. The output keeps opaque discovery facts under `selection`. The same
transaction replaces the selected source facts and launcher comparison. Reordering
reports leaves the answer unchanged.

- An incomplete scan or any missing stream raises `ReadGap("incomplete-selection")`
  before any write. Withhold the current view. Inspect `selection.gaps` and the missing
  stream handles in `selection.missing`. Keep that selection for the next scan. A prior
  projection is never proof of current permission.
- Unknown retention alone leaves a visible gap and permits a complete scan. A complete
  policy exclusion or disabled store withdraws its roots. Do not send their old inputs or
  hook reports. Honor the same policy when selecting independent evidence.
- Only selected roots enter through this route. The separate `family` and `refresh` path
  checks approved child cuts. Two current claims for one logical thread remain ambiguous,
  even across different worktrees. Do not resolve them by ordering.

## Remaining inputs

These [S6 checks](../../../session-restructure.md#work-log) use invented evidence only.
Keep production decisions and the historical comparison separate.

| Check | Covered here | Remaining evidence |
| --- | --- | --- |
| Root selection | [Frozen projects](test_index_selection.py) cover generation zero, a changed tail, truncation, a missing stream, exclusions, disabled logging, unknown retention and a separately supplied database. | No installed client or retention guarantee. Selection covers roots only. |
| Late or repeated delivery | [Launcher tests](test_index_attempts.py) give the index events first, last, twice and never. An explicitly pinned attempt can bind after the root arrives. Missing or conflicting evidence stays visible. Both emission methods had zero calls. | No timing or loss estimate for an installed hook. |
| Interrupted catch-up | A SQLite statement abort restores the old source facts, claims, launcher and selection together. [Reopening](test_session_index.py) checks the earlier cut on disk. | Machine failure during filesystem writes is untested. |
| Policy and withdrawal | A changed policy invalidates the old attempt binding. Exclusions remove old rows. Withdrawing a commit or attempt link leaves the maker or association unknown. | The caller still authenticates evidence and enforces current policy. |
| Rebuild | Refreshes on the same pins match new databases. The [growth trial](#measure-growth) records input size, index space, memory and latency after discard. [Families](test_index_threads.py) preserve helpers, forks, copied positions and separate response totals. | Input size is distinct from bytes read. Compare actual read volume, cold and warm latency, hook delay and missed records with the existing capture path at one authorized cutoff. |

A first consumer still needs an installed-client check across Git and jj, distinct operations on
one object, an amend or rewrite, withdrawal and an offline clone. This trial does not establish
binding authority, a continuous capture service or historical completeness.
