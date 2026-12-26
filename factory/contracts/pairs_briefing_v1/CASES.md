# Offline release cases

Use [vectors.json](vectors.json) with the [wire definitions](README.md). Each accepted
or rejected entry names a file under `examples/` or `rejected/`, with `.json` appended.
Its two values are the schema root and HTTP status. Null status means a request.
Compare status even when the body fits. An accepted error document still represents
failure. A rejected document must never yield partial data.

The three pairing and session **templates** are offline recipes, outside the wire
corpus. Substitute 64 zero digits for the single null field in memory. Never issue or
accept this placeholder as a real credential. Test at 1900000000000 UTC milliseconds.
For the other envelopes freeze time at the check, or the receipt update. Independent
examples are alternative histories unless a comparison specifies a sequence.

For each mutation, copy its base, follow `path` as object keys or decimal array offsets
and set the last key to `value`. Every mutation must fail. In comparisons, `match`
checks a briefing, intent and receipt at acceptance. `follows` checks two observations
from one stream. Compare with `accept`. Both require previously validated bodies.
Neither operation creates a request.

For a Python consumer, [check.py](check.py) exposes `body(method, path, raw, status=None,
now=None)` with keyword-only status and clock, and `validate(kind, raw, status=None,
now=None)` for isolated shapes. Supply an integer status for responses. The former
checks the proposed method and path as well. Omitting a clock skips wall-clock
comparisons, never the internal time bounds. Reproduce the byte-limit, malformed JSON,
clock and target tests in `boundaries` even when the language's parser would silently
accept a duplicate key, float or rounded integer.

## Interpret the examples

| Case | Files or sequence | Expected meaning |
|---|---|---|
| No interpretation | no-advisor, read-offline, unknown-advisor | Unreviewed rows have no narrative. A checked reading can remain current while the interpreter is offline or its availability is unknown. |
| No pairs, missing roster, missing owner | no-pairs, missing-roster, missing-owner | Only the first establishes zero pair slots. The others establish no capacity. Never turn missing input into an empty success. |
| Repeated content and links | 01-briefing → 06-linked-change → 07-selected-only | Another occurrence of the same report changes the first subject and its dependents. A fresh interpretation of the same content covers only the first. The second subject, queue item and headline remain flagged. The independent action and idle slot remain current. |
| Missing source | source-missing | The queue list cannot be read. The general subject names the gap, and no queue entry is listed. The pairs can still be reviewed. An empty queue would look the same without that row. |
| Older interpretation | 06-linked-change, owner-replaced | A changed pair may repeat its last descriptive summary under `earlier`. A changed seat blocks reuse even when the reason for the change is absent. |
| Unrelated observation | 01-briefing → heartbeat | The version and check change. The review times and selection stay put. |
| Owner and assignment | owner-replaced, early-closure | The former models a new owner at equal event sequence. The latter closes the old assignment and changes both seat generations. Discard stale selections even if names and windows agree. |
| Independent inputs | writer-only, job-change, expired-metric | The source of a warning matters. A dated count disappears when its evidence ages. |
| Removed dependency | dependency-removed → after-removal | After the removal was reviewed the index and its queue entry stay current through a new report. The shared headline still depends on both. |
| Withdrawn reference | withdrawn-group | No number, revision, text or control remains for the old recommendation. |
| Read-only and disabled | read-only, error-unpaired, error-withheld | No refresh in the first. Clear session and all content in the other two. |
| Selected review | 02-refresh-selected → 03-queued → reviewing → publishing → 05-published | Only the first pair was selected. The receipt cannot make even that row current. Check the document separately. |
| All and partial publication | 04-refresh-all → all-queued → all-partial → receipt-list | All four subjects including the idle and general subjects appear exactly once. Partial results identify which readings did not settle. |
| New report during generation | during-review, changed-again | A review time later than the report can still miss it. The warning survives. |
| Simultaneous tabs | 03-queued, error-busy, error-conflict, error-selection-changed | The original intent can be replayed. A second ID meets busy. Changed intent conflicts. Changed membership requires reselection. |
| Timeout after commit | recover-queued, receipt-list | The first list recovers the pending request, the second its terminal state. Never create a fresh ID from a timeout. |
| Lost lease or replacement | failed, expired, cancelled, superseded | No late result may overwrite the terminal state or publish a positive conclusion. |
| Corrupt, denied or missing response | rejected, error-withheld, error-unavailable | Drop the affected read. Denial takes priority over stale data. A separate submission failure cannot unlock a read. |

Time, same-content arrivals, consent, availability, actor identity, membership checks,
the exact input cut, durable deduplication, lease ownership, trust in prose and proof of
publication are premises of these examples. The offline checker tests observable
consistency. Only an independent implementation and later authorized rehearsal can
establish the behavior at those boundaries.
