# Job announcements across a merge

The [controls](../../jobs/test_job_announcements.py) use invented job files in a
throwaway Git repository. The direct helper sees the same repository through jj.
The test captures the command and runs its arguments against private state with
runner lookup replaced. No job is submitted or run.

| Observation | At `366dec4bdbcb` | After the correction |
| --- | --- | --- |
| Ordinary side commit | Three jobs including one also on the line | Same three |
| Two or three parents, two new IDs | Neither job listed | Both listed once |
| Second layout of a job already on the line | Merge listed nothing | Existing ID excluded, new ID counted once across layouts |
| Documentation-only merge | No announcement | No announcement |
| Direct helper given a clean merge | No nudge | Two new IDs recorded |
| Direct helper given an older side change | Recorded the later checkout's unrelated job | Recorded all three jobs of the named change |

The [commit command](../../factory/older/sync_commands/commit.py) returned through
the stand-in writer without a direct nudge. The [keeper](../../factory/briefs/queue_keeping.py)
independently nudged once for waiting work with an active runner. The previous
[guide](../../verification/README.md#for-the-agent-managing-the-pipeline) attributed
every announcement to the commit command. It now distinguishes these routes.

The [timing record](../../jobs/README.md#what-its-result-says) still keeps the
first announcement. A nudge without a revision still uses the latest commit here.
It may miss an earlier job even though a runner scanning the queue can find it.
