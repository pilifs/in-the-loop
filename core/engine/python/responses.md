# Read responses and usage

Use [responses](itl_responses.py) with a [thread](sessions.md#check-one-family-of-supplied-threads)
and the same immutable bytes. This trial takes invented Claude and Codex records. The
[Antigravity snapshot](antigravity.md) has no response usage. Leave it unknown.

```python
from itl_lineage import read_thread
from itl_responses import responses

data = b'{"type":"assistant","sessionId":"example","message":{"id":"a","content":[],"usage":{"output_tokens":0}}}\n'
root = read_thread("claude", "example", data, stream="one", generation=1, policy="demo")
view = responses(root, data)
message, = view["responses"]
assert message["usage"]["tokens"] == {"output": 0}
assert "input" in message["usage"]["missing"]
```

Replace the whole view after refresh. The reader checks the complete prefix and ignores
the unfinished tail. Use one cut per stream. Response and call handles are private and session-scoped. Use the thread and ID together across a family.
Only the caller can establish permission and scope. Never add a previous view to a new one.

- Each response has an ID, physical rows, outer calls, interruption evidence and one usage
  record. Claude assistant blocks and repeated rows with the same message ID contribute
  once. Repeated counts must agree. A conflict leaves that field missing with a gap.
  An interrupted response can have counts. A count cannot prove completion.
- Codex `token_usage_record.usage` and `token_count.info.last_token_usage` require an
  explicit `response_id`. The source list identifies both if they agree.
  `info.total_token_usage` supplies a running observation in `totals`. Never sum these
  observations or add them to individual responses.
- Counts use the [turn reader's units](turns.md). Claude input adds cache creation.
  Codex input subtracts cache reads. If a component is absent, the result is unknown.
  Cache writes and reasoning are parts of input and output respectively.
- Each effect keeps its own ID and row. A Claude tool block supplies the call directly.
  Codex needs an explicit `call_id` on the item and a response binding for that call.
  Two different effects can belong to one call. Missing and conflicting links stay open.
  Preserve `gaps`, including any unmodeled operations in the underlying snapshot.
  Only the [launcher](turns.md) can say which attempt was reserved or settled.

[Tests](test_responses.py) compare the counts with invented turn events and exercise
a copied prefix, a late marker and resumption after an unfinished line. No live input
or inferred adjacency establishes a provider contract.

## Recheck conflicting reports

The review of `70f6df8118dd` used invented inputs. The [response tests](test_responses.py)
retain four cases where the first version overstated what was known.

- Separate samples could put 50 reasoning tokens in 5 output tokens, or hide a
  conflicting raw input amount by omitting the cache count. Reconcile the original
  counts first. Only contributors to retained fields belong in the source list.
- Explicit false and a cancelled stop in one message reported an interruption.
  Disagreement or an invalid flag leaves the state unknown. At `1409a6b92823` another
  chunk with a normal end could still mask the conflict. Check both orders of those chunks.
- An anonymous call could acquire a later response through a reused ID. Retain
  the missing claimant and leave the association open.
- An empty usage report could disappear beside a valid zero. Keep the zero
  and show a separate gap for the incomplete sample.
