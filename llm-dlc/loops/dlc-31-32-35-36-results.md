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
