# The right record and the right number: run totals, scratch copies, Codex sessions and queue decisions

Separate tasks on `9230966fcab89e3f5214fcf1d4cd37cb9536cb87`, one commit each. All data is made up.

## A run's total is that of the turns shown with it (39)

`session_costs.py run DIRECTORY` read the journal once for the turns and again for the total. If a turn ended in between, one turn was shown and
the total said two. Both now come from one reading ([`total_of`](../../factory/briefs/session_costs.py)). `spent` stays as it was for its other callers.

| One turn of $1 on record, one of $2 arrives meanwhile | Before | After |
| --- | --- | --- |
| Turns shown | 1 | 1 |
| Total | 2 turns, $3 | 1 turn, $1 |
| The next call | 2 turns, $3 | 2 turns, $3 |

The old and the new command gave the same 3,000 outputs, as text and as JSON, for 1,500 random journals that nobody wrote to meanwhile. They
hold empty runs, unknown costs, several sessions, fractions of a cent and turns with and without a time split.
