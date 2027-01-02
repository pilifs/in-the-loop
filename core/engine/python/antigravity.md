# Check an invented Antigravity snapshot

The [Core reader](itl_antigravity.py) takes one frozen SQLite image and a UTF-8 JSONL companion.
It exercises an invented format. It neither opens a client store nor establishes how a particular
Antigravity release writes its history. Use the [in-memory fixture](test_antigravity.py) with
Python 3.11 or newer and SQLite serialization support. The [offline package](sessions.md#use-the-exported-names) exports
`antigravity` and `AntigravityReading`. The JSONL cursor keeps its name `Reading`.

## Read both sources

From the checkout, set `PYTHONPATH=core/engine/python`. The following uses the invented rows
in the test module. The two commands finish in reverse order. The companion omits the middle
checkpoint and reverses the two results again.

```python
from itl_sessions import antigravity, compare
from test_antigravity import A, B, DONE_A, DONE_B, ROOT, SOURCE, STEPS, image, lines

reading = antigravity(ROOT, image(*STEPS), lines(A, B, DONE_A, DONE_B), **SOURCE)
print(reading.companion.gaps)
print(reading.positions)
for tool in compare(reading.snapshot)["tools"]:
    start, finish = tool["native"]
    print(start["row"], finish["row"], finish["exit"])
```

The companion lacks database step 11. The two database operations start at rows 1 and 2.
The first finishes at row 5 with exit 7. The second finishes at row 4 with exit 0.
The [shared comparison](sessions.md#use-already-decoded-rows) uses the database snapshot alone.
Check `reading.companion.gaps` separately, even when all hooks agree.

## What the fixture means

Give the reader only a trusted, self-contained image from one committed, invented root.
Its table is `steps(step_index INTEGER PRIMARY KEY, body TEXT)`. The key is a stable nonnegative
position within this generation. Gaps in the numbering are allowed. Each body holds a single
JSON object on one line. A supplied `step_index` must match the key. A companion line needs
the same fields and always needs the key. Both records must name the root `conversation_id`.
A parent or a different root leaves ownership uncertain.

- A `checkpoint` in `kind` carries no operation. A `call` or `result` requires a `tool_call_id`
  and a `name` of `run_command`, `read_file` or `write_file`. Results can supply `status`
  and commands can supply an integer `exit_code`. Unknown outcomes stay unknown.
- The database query orders steps by key. Calls and results join by their session-scoped
  tool ID. A single end survives with a gap. Ambiguous groups, reversed phases and
  inconsistent tool kinds leave gaps at their database rows. The reader withholds those groups.
- For a one-based snapshot row `r`, `reading.positions[r - 1]` gives its database key and the
  one-based physical line that corroborates it, if unique. A missing, duplicate, malformed,
  extra or contradictory line leaves a companion gap. Only the projected metadata is compared.
  Arguments, output and other content are ignored.
- Only the companion has a byte offset. Its digest covers the prefix through the last LF.
  A partial tail leaves a gap and a count of pending bytes. The database digest covers the
  entire image. Never seek a database with a line or byte position.

The host supplies the stream for the pair, generation and policy under the
[usual source rules](sessions.md#refresh-an-approved-source). Keep the reading private.
Each call reads both inputs afresh. Keep prior readings separate across rewrites or rotation.
The reader cannot prove continuity, discover retention or establish a common cutoff.
The same size and record limits apply to each input as for the JSONL readers. On a limit,
unreadable database or invalid key order, `ReadGap` leaves the current view unavailable.
