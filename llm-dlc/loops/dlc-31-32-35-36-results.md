# Choosing and comparing tests

Separate tasks on `cfb8c9d3baa97789d523df7f4ff54e9ef8518721`, one commit each. All trees, runs and times used here are made up.

## A history that can't be read is no success (C209)

`replay.py run --history` asks every recorded run besides the saved cases. If a component's history couldn't be read, it printed
"not run, RuntimeError" and still ended with 0. It now ends with 3, also when records have disappeared since the last run on the machine.
Status 1 still means that a component's saved cases couldn't be asked.

| Made-up component | Before | After |
| --- | --- | --- |
| All records read | exit 0 | exit 0 |
| Its history raises an error | exit 0, "not run" in the text | exit 3, the same text |

The [record of a test run](../../lib/tools/run_evidence.py) keeps the two apart. Saved cases that were all asked stay complete, so a linked guard among them
still counts. For `test_costs.py run` an incomplete history remains a warning. Its line now begins with "incomplete".

## The quick tests of a file (task 4 of the log review)

`python3 factory test run FILE ...` runs the quick tests of the Python test files you name. Before, the command only knew the current change. Whoever
wanted to check one file started it directly, with all its slow tests.

| `llm-dlc/tools/test_single_run.py` | Time |
| --- | --- |
| Started directly, by the log review | 183 s |
| `factory test run` with the file | 1 s, says how many tests it left out |

- `test_costs.py run FILE ...` does the same. Files go without `--changed`, `--from`, `--slow`, `--only`, `--test` and `--tier`.
- Such a run never counts as a whole default run, and it asks no replays.
- A slow test stays out here even if its own text has changed. `run --changed` is for that.
- `factory test run` and `change check` now say how many slower tests were left out.
- The [page for pairs](../../.claude/skills/pairs/pair.md) names the command, and says that "quick tests only" also rules out one slower test by its name.
