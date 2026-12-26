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

## Moves and deletions beside a merge

[`test_writer_commit.py`](../tools/test_writer_commit.py), class `BesideAMerge`, VF-156. `writer_commit.commit` is real. A stand-in answers for jj and Git, and names moves and
deletions as real jj did in round ink-6.

| Code | Two ends of a move | Deletion after a committed copy |
| --- | --- | --- |
| `192166b0c5d4`, before the reviewed change | fails | fails |
| `f67d8ea24631`, before the fix | fails for all four moves | fails: nothing is held back or named |
| `8133a1d7b02c`, the fix, and today | passes | passes |

- Four moves, each with the old name, the new name and both named: a file that the other side added, one that it edited, one put in place of its
  file, and one that stands alone. Only the last is committed, and only if both ends are named.
- After each partial commit the whole merge is committed and has to equal the files on disk. An edit that nobody named stays out until then.
- **Two records, and neither counts as an escape.** The faults are independent: without the rule for moves only the first test fails, and
  without the search for unnamed deletions only the second. Both were on the line before the change whose review found them.

## Copy of the ledger

[`test_commit_writer.py`](../tools/test_commit_writer.py), `test_a_copy_of_the_ledger_drops_none_of_its_locks`, VF-142. A second process asks for two locks before, during and
after a copy of a made-up ledger.

| The second process wants to | Copy in the same process (`aa3b502e79c0`) | Copy by `cp` (`1475e1baa1ce` and today) |
| --- | --- | --- |
| write into an open change | refused | refused, and allowed once the change is over |
| take the ledger over | **allowed during the copy** | refused until the ledger is closed |

This shows that the old copy dropped a lock. It doesn't prove what damaged the live ledger on 21 and 22 December.

## Run records after a commit

[`test_writer_commit.py`](../tools/test_writer_commit.py), class `Archiving`, VF-141. Both ways to commit run against a real throwaway archive, and the test reads the archive.

- With the fault of December both commits succeed and the archive lacks the last version. With the seal it holds every version, restricted.
- Another workspace's records stay out.
- A reconstruction, not the old code: the seal was taken out of `sync.py commit`, out of the plain commit, or pointed at another workspace. Each is noticed.
- Not covered: a running installation that stops archiving. That stays with the archive's maintainer, from approved totals only.

### A commit that leaves early archives nothing

Found here, recorded and not repaired in this round. [Round zip-9](zip-9-results.md#run-records-are-archived-right-after-the-commit) repaired it. Both ways seal the records in their last line, so an exit after the commit is made skips it:

| Tried with stand-ins | Commit | Records archived |
| --- | --- | --- |
| `sync.py commit`, the working copy changed meanwhile | made | yes |
| a plain `jj commit`, the working copy changed meanwhile | made | **no** |
| `sync.py commit --submission`, repeated, finds its receipt | made before | **no** |
| the hook of a plain commit, repeated, finds its receipt | made before | yes |

The workspace's next commit archives a missed file as it is then. **If the file was rewritten in between, the missed version is in no archive.** The
reviewer showed that with a throwaway archive. After a workspace's last commit nothing catches up.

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

## Checks

- Fourteen deliberate faults, one at a time: each is noticed by the one test that should, and the unchanged code passes.
- The six quick tests take 2 to 70 ms. One starts processes.
- The quick tests and the replays passed for the whole series. The slower tests haven't run.

- Escapes none

## Stopping point

Every fault of this part has a quick test that fails on the old behavior, or a named gap. Open for the user: whether both ways to commit should
archive right after the commit is made.
