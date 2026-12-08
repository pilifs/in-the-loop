# The brief queue's log

Every change to the brief queue is a line of its log, and since 2026-12-07 each line is a file of its own here:
`DAY/STAMP-DIGEST.json`, where `DAY` is `YYYY-MM-DD`, `STAMP` the UTC time to the microsecond
(`YYYYMMDDTHHMMSS.ffffffZ`, after every name already here when it was written) and `DIGEST` the first 12 hex
digits of the line's SHA-256. A file holds that one JSON line and its newline. Two sessions that log at once add
two different files, so their changes never conflict.

The lines before 2026-12-07 are in [`../queue.jsonl`](../queue.jsonl), frozen. The log is that file, then these
files in the order of their paths. Read it with `queue_state.journal_rows` (or `python3 llm-dlc/tools/queue_history.py`
for a replay of it), never by listing this folder by hand. Only `llm-dlc/tools/queue_state.py` writes here: don't
add, edit or remove a file yourself. The format is described in
[`llm-dlc/specification.md`](../../specification.md) under *The brief queue's records*.
