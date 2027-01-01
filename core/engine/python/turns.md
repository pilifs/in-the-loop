# Explain what an agent did

Say a build agent worked through the night, and its program was killed in the middle. In the morning you want to know
which attempts ran, which commands ended, what it cost and what nobody knows. Agents run under different clients, and
each has a stream of its own. These events say the same things for all of them.

Try the [example traces](turns/), made up for two clients. From this folder run

```sh
python3 itl_turns.py turns/codex.jsonl
```

The second of its three attempts says

```text
codex · session made-up-session · attempt 2 · no confirmed end, and another attempt followed
  last sign    ToolStarted
  conversation 11111111-2222-4333-8444-555555555555 · resumed
  tool 1       command_execution · no end seen
  used         not reported
```

The third one went on in the same conversation. Its client reports 3,500 fresh input tokens for the whole conversation,
after 1,000 in the first attempt. So 2,500 belong to attempts 2 and 3 together, and the total is 3,500. Adding both
reports up would have given 4,500. [The same work under another client](turns/agy.jsonl) gives the same answer, and
[a trace that was cut off](turns/cut.jsonl) ends with an open attempt and a gap.

## Use it in your program

Run `itl python --turns .` to get [`itl_turns.py`](itl_turns.py). It needs Python 3.11 and nothing else to read a saved
file. To read or write a journal as below, get [the event client](events.md) as well with `itl python --events .`.

```python
from itl_events import Events
from itl_turns import explain

report = explain(Events().read())
for attempt in report["attempts"]:
    print(attempt["client"], attempt["number"], attempt["end"], attempt["outcome"])
```

`explain` passes over all other events. For a file, give it the two lists that `load(text)` returns, as
`explain(rows, gaps=gaps)`. `describe(report)` is the text above, and `--json` prints the whole report.

| To learn | Read |
| --- | --- |
| How an attempt ended | `end` is `confirmed`, `missed` (somebody looked later and couldn't tell), `interrupted` (none, and the session went on) or `open`. Only `confirmed` has an `outcome` to rely on |
| The last thing heard of it | `last`. It never counts as an end |
| What a tool did | `tools`, each with its `outcome`. `null` means that no end was seen |
| What an attempt used or cost | `used` and `cost`. `covers` names every attempt whose share is in the number |
| What everything used or cost | `used` and `cost` of the report. `complete` is true if every attempt ended and was counted. Otherwise the true number can be higher |
| What the client didn't count | `missing`. It is never given as zero |
| What nobody looked for | `notObserved` |
| What is wrong with the trace | `gaps`, and `partial` on the attempt |

If a conversation began before the trace, its running count includes that earlier work. The attempts get no share of it.

## Record turns

Whoever launches the client writes the events. Build each with `row` and give it to `Events.append`.

```python
from itl_events import Events
from itl_turns import identity, row

started = row("my-client", "a1", 3, "ToolStarted", call="1", tool="shell")
Events().append([
    row("my-client", "a1", 0, "TurnReserved", turn="t1", client="my-client", session="s1", number=1,
        observes=["tools", "tool-outcomes", "usage"]),
    row("my-client", "a1", 1, "TurnLaunched"),
    row("my-client", "a1", 2, "ConversationBound", conversation="c1", resumed=False),
    started,
    row("my-client", "a1", 4, "ToolEnded", call="1", tool="shell", outcome="completed",
        start=identity(started["source"], started["key"])),
    row("my-client", "a1", 5, "UsageReported", scope="conversation", tokens={"input": 900, "output": 40}),
    row("my-client", "a1", 6, "TurnSettled", outcome="answered", basis="client"),
])
```

- **Reserve an attempt before you start anything.** `attempt` is new every time. `turn` stays the same if you try the
  same request again. The number after it counts the attempt's events, so that a reader notices a missing one.
- **Say what you observe.** Without `compaction` in `observes`, none seen means that nobody looked.
- **Report counts as the client gives them.** `scope` is `conversation` for a running counter and `attempt` for a count
  that starts again each time. Leave out what the client doesn't say. `input` is without what came from a cache.
- **Settle only what you know.** If nobody saw the end, settle it as `unknown` with the basis `reconciled`. A later
  answer may replace that one. An attempt without `TurnSettled` stays open.
- **Keep words out.** `row` refuses any fact that a kind doesn't have. Number the calls yourself, and point to kept
  material with `evidence=[{"what": "stream", "sha256": ...}]`.

[`KINDS`](itl_turns.py) lists every kind with its facts. All of them are version 1, and a reader reports another version
as a gap. The [decoder of this repository](../../../build/orchestration/clients/README.md#explain-a-kept-stream) makes them from the
streams of Claude Code, Codex and Antigravity.

For an offline [comparison of native tool records with hooks](../../../session-restructure.md#try-the-first-comparison),
use [`itl_sessions.compare`](itl_sessions.py) from [the session package](sessions.md). It preserves each source's outcome
and leaves the reservation and end of the attempt to this turn reader.
