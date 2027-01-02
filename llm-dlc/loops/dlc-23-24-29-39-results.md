# The right record and the right number: run totals, scratch copies, Codex sessions and queue decisions

Separate tasks on `9230966fcab89e3f5214fcf1d4cd37cb9536cb87`, one commit each. All data is made up.

## A run's total is that of the turns shown with it (39)

`session_costs.py run DIRECTORY` read the journal once for the turns and again for the total. If a turn ended in between, one turn was shown and
the total said two. Both now come from one reading ([`total_of`](../../build/orchestration/runs/session_costs.py)). `spent` stays as it was for its other callers.

| One turn of $1 on record, one of $2 arrives meanwhile | Before | After |
| --- | --- | --- |
| Turns shown | 1 | 1 |
| Total | 2 turns, $3 | 1 turn, $1 |
| The next call | 2 turns, $3 | 2 turns, $3 |

The old and the new command gave the same 3,000 outputs, as text and as JSON, for 1,500 random journals that nobody wrote to meanwhile. They
hold empty runs, unknown costs, several sessions, fractions of a cent and turns with and without a time split.

## A short name restores a scratch copy only if one copy has it (24)

`single_run.py scratch NAME --restore FOLDER --copy COPY` took the newest copy whose name begins with `COPY`, without a word about the others. The
command's strict file mode (`077`) also stayed on for whatever its process did afterwards. Both are fixed in
[`restore`](../../build/orchestration/runs/scratch_copy.py).

| 18 copies in a throwaway store | Before | After |
| --- | --- | --- |
| No name | the newest | the newest |
| A whole name, or a beginning that one copy has | that copy | that copy |
| A beginning that three copies have | the newest of them | refused, says how many and how to list them |
| An empty name | the newest | refused |
| File mode after success, a folder that isn't empty, or a failure | `077` | the caller's |

- A refusal creates no folder. What is restored is still private to the user.
- The run's store is looked up once. Before, a run that got another store in between was listed in one and restored from the other.
- A copy that is made during the restore doesn't change which one is restored.

## A Codex session is found once its first line is there (29)

`sync.py` and the inventory find a checkout's Codex sessions by the folder that the first line of each log names. A process remembered the answer by
path for as long as it ran, also "none". [`rollouts_in`](../tools/codex_rollout.py) now remembers a folder together with the state of the file it was
read from, and never remembers a failure.

| Made-up logs, looked at twice by one process | Second look before | After |
| --- | --- | --- |
| Half a first line, then the whole one | not found | found |
| Unreadable for a moment | not found | found |
| Replaced by a log of another checkout, as long as before | still under the first checkout | under the second |
| Replaced while it was read | still under the first checkout | left out of that look, right at the next one |
| First line is a list, a number, or names a number as the folder | `AttributeError`, no session found at all | skipped, all others found |

An unchanged log is still opened only once. A log that has grown is opened again, for its first line only.

## `brief show` says what keeps a brief from its next step (C293)

`queue list` already said that a brief is parked or waits for its intake. `python3 factory brief show NAME` didn't, and named a next step that
can't start. Its first line now uses the same rule ([`one`](../../factory/commands/queue.py)). The data (`--json`) is the same.

| Made-up brief | Before | After |
| --- | --- | --- |
| Parked, its run has stopped | `domain, next domain-land` | `domain, parked, next domain-land` |
| Waits for its intake | `queued, next domain-start` | `queued, pending intake` |
| Both | `queued, next domain-start` | `queued, parked, pending intake` |
| Parked, but its run is back | `domain, next domain-land` | the same |

## A command that comes as a list counts like its text (C287)

A turn's time split asks for each tool call whether it was a test, a wait on jobs or something else. A command given as a list of words ended that
with a `TypeError`. The loop's display passed over the call, so its time counted as the rest. `tool_time.py split` stopped.
[`command_text`](../../build/orchestration/runs/session_costs.py) now turns the list into text first, for the split and for the
[report on tool time](../../build/orchestration/runs/tool_time.py).

| Made-up call | Before | After |
| --- | --- | --- |
| `["python3", "test_x.py"]` | `TypeError` | tests |
| `["bash", "-lc", "sleep 30"]` | `TypeError` | a bare sleep |
| `./test_x.py`, `timeout 60 ~/a/test_x.py` | other | tests |
| `cat ./test_x.py`, `git add ./test_x.py` | other | other |

A test file counts when it is the command itself, by a path that begins with `.`, `~`, `/` or a variable. `llm-dlc/tools/test_x.py` without `./`
still counts as other. Splits that are on record already stay as they are.

## A damaged recovery plan loses no queue decision (23)

A change to the queue first writes a plan with its log rows and the file name of each, then the queue, then the rows. After an interruption
[`recover_audit`](../../build/orchestration/queue/queue_state.py) carries the plan out and deletes it. It paired rows and names without counting them. It now
checks the whole plan before it writes the first row. If something is wrong, it writes nothing, keeps the plan and says what to do.

| Plan with two decisions, in a made-up queue | Before | After |
| --- | --- | --- |
| Sound | both in the log, plan deleted | the same |
| One name missing, or the same name twice | **one lost, plan deleted** | stops, plan kept |
| Empty list of names | **both lost, plan deleted** | stops, plan kept |
| One name too many, names swapped, another day or fingerprint in a name | written under wrong names | stops, plan kept |
| A name outside the log's folder | written there | stops, plan kept |
| A file with another row under a planned name | **that row overwritten** | stops, both kept |
| A link, a folder or a pipe in the place of a file, or a link in the place of a folder above it | link replaced or followed, or stopped after the first row | stops, plan kept |
| No rows, or something else among them | plan deleted, or written where no reader sees it | stops, plan kept |
| Cut off after the first row, then repeated | both in the log once | the same |

- Until a person has looked at the plan, every command that changes the queue stops with the same message. Reading still works.
- Plans from before 8 December 2026 have a place in the one log file instead of names. They are carried out as before. A plan with neither, or
  with an empty list of names, is not such a plan, even if the log already has the first row.
- A false stop would block the queue. 1,500 sound plans with 4,632 rows of odd text and numbers, cut off at random places, all went through
  and gave the same files as the old code.
- A plan that lost a row together with its name can't be told from a sound one.

## Found on the way, not changed

A decision whose text holds the rare line separator U+2028 is written to the queue's log in full, but its readers skip it, because
`journal_lines` splits there too. It was so before.

## Checks and stopping point

The quick tests that the series reaches pass (`python3 lib/tools/test_costs.py run --changed --from` the base), and so do the replays, lint and
guide links. The slower tests that this selection leaves out haven't been judged. No real session, run, queue or log was read or changed.
