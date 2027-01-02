# Damaged run files

A run keeps its state, its costs and the stream of its turn in small files. A line that was cut off in one of them could
cost a record that was intact. All of it still happened on 25 December 2026 at
`98e7268abd4bdec40f6a25a83d0c5cb4fbf7d51c`, and is closed now. Task 12, about quiet runs, came into this round because it
changes the same command.

| Task | Forced case | Before | Now |
| --- | --- | --- | --- |
| 11 | `watch.json` is cut off, an array, not UTF-8 or empty, and then any field is updated | replaced by that field alone: session, starts and base are gone | refused, every byte stays |
| 11 | The state is cut off during a turn | `wait` says that there is no such run, `stop` that it is not under way. After the end `wait` crashes and never tells it | both name the file, and `wait` tells the end |
| 11 | `brief_queue.py next --finished` for such a run | lands nothing and counts the landing as done | refused |
| 12 | A summary every second, and a job that finishes after 100 seconds | one look at the queue in five minutes, no result | a look every 30 seconds, the result at 120 |
| 13 | Turns of $1 and $2 with a cut-off row between them | $1 | $3 |
| 13 | Eight processes record 480 turns, and every fifth write is cut off | 77 rows missing for the session, 88 for the run | none missing |
| 15 | U+2028, U+2029 or U+0085 in the agent's closing text | an empty report and no cost | both found |
| 15 | The turn's file ends in the middle of a character | an error in each reader, and `wait` never tells the end of the run | every whole event counts |
| 15 | Claude Code reports an error of its own after the agent's closing message | that error stands as the agent's report | the agent's message does |
| 15 | An assessment after a client error | opens the turn's file three times | once |

## The state of a run

[`Run`](../tools/run_common.py) reads in two ways. `read()` is for whoever looks, and takes a state that can't be read for
none. `read(strict=True)` is for whoever writes it or acts on it. Only a missing file is empty then, and anything else that
isn't a JSON object is refused. `edit()` reads, changes and writes under the lock that `update()` always had.

A refusal does more harm in some places than in others, so these were changed too:

- A start is refused before it reserves anything. The loop is started inside the same `edit()` that records its process.
- The end of a loop is written as an event even if the state can't take it. `wait` then answers `ended` with `problem` in
  place of `state`. The writer gets the end of the leg, as `failed`, since nobody can say that it wasn't stopped.
- A summary that wasn't saved isn't shown.
- A copy of the scratch allocates no store that nobody has on record.
- The commands of [`single_run.py`](../../build/orchestration/runs/single_run.py) say that the state can't be read. `stop` still
  settles the writer's record of a dead leg first, and `collect` works as before.

## Costs and turns

Both files of [`session_costs.py`](../../build/orchestration/runs/session_costs.py) share one append. If a file doesn't end with a
line break, it writes one first. A whole last row without its line break stays a row.

`turn_end` reads a turn's file once for each assessment, by the rules of the loop: only a line break ends an event, and a
line that can't be read costs itself alone. If reading fails halfway, nothing is booked. `last_result`, `closing_message`
and `results_of` stay for other callers, though the repository has none left but their tests.

## Checks

```sh
python3 lib/tools/test_costs.py run --changed --from 98e7268abd4bdec40f6a25a83d0c5cb4fbf7d51c
```

- The old and the new readers agree on 431 real turns of Codex and Antigravity (60,248 events). Their streams were rebuilt
  with the reader of the replay `turns`, and each got a made-up result at its end. This went beyond the made-up data that
  the round allowed: it read real records of this machine. The rebuilt streams are deleted, and only digests are left.
- Each of 49 deliberate faults in the new code fails a quick test.
- A made-up run with real processes and a stand-in client went through the damage during its turn. With a made-up writer,
  a dead leg was settled with a damaged state, and the run went on as its second leg once the file was restored.
- An assessment of a made-up turn of 47 MB takes 0.06 seconds instead of 0.23.

Not tested: tests that take over 0.2 seconds, a real power failure, and a stream of Claude Code itself, which the loop
deletes after the run.

## Stopping point

Every example keeps each intact record, and ordinary turns give the same answers and costs as before. Nothing repairs a
damaged file. That is a person's decision, and `events.jsonl` and `turns.jsonl` beside it still name the session.

Found next to it and not changed:

- `turn_closed` in [`feature-loop.sh`](../tools/feature-loop.sh) takes a marked error message of Claude Code for the agent's
  closing message. A turn that failed right after a tool's answer then counts as finished, and the watcher is asked.
- `turn_sign_in` in [`agent_client.py`](../../build/orchestration/clients/agent_client.py) still splits the same file at U+2028.
- `single_run.py list` shows a run whose state can't be read as one that isn't running and has no session.
