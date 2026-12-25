# Stops and scratch copies in `run show`, transfer peaks, and the report on one brief

Three separate tasks on `98e7268abd4bdec40f6a25a83d0c5cb4fbf7d51c`, one commit each.

## Overdue stops and failed scratch copies (18)

`python3 factory run show NAME` had the facts about a stop and the copies of the scratch, but its text was the same with and without them.
[`runs.said`](../../factory/commands/runs.py) now adds a line for each. The data (`--json`), the exit code and all other lines are the same.

| Made-up run | New line |
| --- | --- |
| Stop asked a minute ago | `stop, asked 19:24Z: the agent is not told, its turn is under way` |
| An hour ago, agent told | `overdue stop, asked 18:25Z: the agent was told 19:25Z, its turn is under way` |
| The turn has ended | `stop, asked 18:25Z: the agent was told 19:25Z, its turn is over` |
| The last copy failed, an earlier one found work | `scratch: the last copy failed, an earlier copy has work newer than the last commit (3 file(s) in 1 folder(s))` |
| The comparison wasn't possible | `scratch: the last copy was not compared with the last commit` |
| Newer work in the last copy | `scratch: the last copy has work newer than the last commit (6 file(s) in 2 folder(s))` |
| No stop, and a copy without newer work | none |

- "Overdue" comes from the run's own state (30 minutes with the turn still under way).
- Reasons, folder names and paths stay in the data. A made-up run with a private word in each of them shows none of it in the text.
- A copy whose workspace has no last commit to compare with has neither a comparison nor a reason on record. It counts as not compared.
- The record keeps the 20 folders with the most new lines, so with 20 the text says "at least".
