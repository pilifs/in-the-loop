# Compare launcher attempts with supplied session cuts

The [attempt reader](itl_attempts.py) compares [turn events](turns.md), [thread cuts](sessions.md#check-one-family-of-supplied-threads)
and optional pinned hook reports. This trial uses invented evidence. Use the [offline package](sessions.md#use-the-exported-names)
or run this example with `PYTHONPATH=core/engine/python`. It needs only Python and the supplied modules.

```python
import json
from itl_sessions import AttemptLink, compare_attempts, identity, read_thread, row

def lines(*rows):
    return b"".join(json.dumps(r).encode() + b"\n" for r in rows)

native = lines(dict(type="session_meta", payload=dict(id="example")))
root = read_thread("codex", "example", native, stream="local", generation=1, policy="demo")
reserved = row("codex", "one", 0, "TurnReserved", turn="t", session="s",
               number=1, observes=["compaction"])
events = lines(reserved, row("codex", "one", 1, "TurnLaunched"),
               row("codex", "one", 2, "ContextCompacted", trigger="auto"),
               row("codex", "one", 3, "CancelRequested", by="host"),
               row("codex", "one", 4, "TurnSettled", outcome="cancelled", basis="host"))
attempt = identity(reserved["source"], reserved["key"])
claim = AttemptLink(attempt, root.thread, root.stream, root.cut)
view = compare_attempts(events, [root], bindings=[claim])
print(json.dumps(view, sort_keys=True))
```

The attempt is bound, with one compaction and a confirmed cancellation. Omit the claim
and the same launcher facts remain, with state `unknown`. A reservation without an
observed launch leaves a gap unless the launcher confirms it never started. A cancellation
request alone cannot settle the attempt.

Only the caller can attest to the reservation and exact cut together. Use the scoped
reservation event ID. A matching conversation can corroborate the claim, but never creates
one. Pass the current family including its root, and replace the full answer after a
refresh. Multiple distinct claims yield `conflict`. A changed cut, missing launch or
incomplete attempt leaves the claim unavailable. No attempt acquires a later cut on its own.

In the returned `attempts/v1` dictionary, `launcher` identifies the supplied JSONL bytes.
Each bound attempt names the thread, stream and cut. Keep the [response counts](responses.md)
separate. A thread may span more than one attempt. Inspect `unmatched` for missing
bindings, one-ended calls and hooks without a matching observation. Hook comparisons use
the root session and report head, never a nearby attempt. A missing root keeps the report
unmatched. Inspect `gaps` for unreadable rows, missing ends and capture gaps. All handles
remain private. This is an in-memory comparison and supplies no authorization or live access.

The [tests](test_attempts.py) use explicit launcher rows and hook reports. They require no
provider, installer, daemon or active journal.

## Recheck missing and conflicting evidence

The review of `5d25ccb0d9c3` and its single-parent replay `8e9239a6fb5f` identified
three omissions. Run `08cd7c86728b4b6099bc4ac92c842be3` failed the three new guards
on the replay. All eight focused methods passed after repair in `a28c05ae5963441786cc95f21d115756`.

- Inspect the family even without a report. A helper's own gaps and an ambiguous
  call on the root remain visible. A hook report repeats no native gaps.
- A hook with both ends cannot supply an absent native start or result. Each
  one-ended native call keeps its direction, row and block under `unmatched`.
- A mismatched outcome or contradictory client, conversation or resume target
  prevents the association, including when the launch is missing. A fork can
  resume its pinned parent. An ordinary thread cannot claim another conversation.
