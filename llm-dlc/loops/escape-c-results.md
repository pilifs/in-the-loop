# Writer commits and recovery: quick guards beside the slow ones

Round `zip-8` on `224688f36c1a741a3efb0dddc7fb49aaafca1baf`, part C of the work on escaped defects. Nothing changed outside tests and records.

The six tests that guard these faults use real repositories and take 0.2 to 9 seconds, so a commit's quick run leaves them out. Each has a quick
companion now. The companions ran against the code from before each fix as well, on made-up data only.

## Locks of an interrupted step

[`test_writer_recovery.py`](../tools/test_writer_recovery.py), class `WhoseLock`, VF-144. The real writer saves and settles a step. Git is a stand-in that is killed once
it has its lock files.

| Code | Locks on the step's own refs | Locks that the step doesn't name |
| --- | --- | --- |
| `4b3471dbc27a`, before both fixes | fails: removes earlier locks and those with another value | fails |
| `41f78c9eea45`, first fix | passes | fails: stops at another attempt's unreadable lock |
| `0078579a1e9c`, before the second fix | passes | fails in the same way |
| `3508e333211a`, second fix, and today | passes | passes |

- The first test lists 32 combinations: before or after the step was saved, four kinds of change, and what the lock holds. Nine go, 23 stay.
- **A lock that looks like the step's own isn't safe.** One that another process takes later, empty or with the same value, goes. So does an empty
  one on the name of the step's own attempt, even if it was there before. Only the writer's lock keeps others away from these refs.
- The second test lists every file that recovery and maintenance open. A lock in use, an unreadable one and four others are never opened.

## The slower tests

None of them ran in this round. What their authors recorded when they fixed the faults, and whether the test still has the same text:

| Test | Recorded with the fix | Text since then |
| --- | --- | --- |
| `test_recovery_leaves_the_locks_of_other_processes_alone` | fails on the old code in all three cases | unchanged |
| `test_a_landing_leaves_the_locks_of_other_attempts_alone` | only a separate reproduction | unchanged |
| `test_a_commit_archives_the_run_records_of_its_workspace` | fails on the old code | unchanged |
| `test_a_copy_of_the_ledger_leaves_it_in_use_here` | fails on the old code | unchanged |
| `test_only_beside_a_merge_keeps_both_ends_of_a_move_…` | fails on the old code | unchanged |
| `test_a_copy_beside_a_merge_is_a_file_of_its_own_…` | fails on the old code | one more case at its end |

So five count as demonstrated by their author. The second one doesn't.
