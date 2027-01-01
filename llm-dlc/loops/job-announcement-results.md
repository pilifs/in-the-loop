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
| Direct helper given an older side change after a documentation commit | Recorded no jobs | Recorded all three jobs of the named change |
| Same request after an unrelated job changed | Recorded the unrelated job | Recorded all three jobs of the named change |

The [commit command](../../factory/older/sync_commands/commit.py) returned through
the stand-in writer without a direct nudge. The [keeper](../../build/orchestration/queue/queue_keeping.py)
independently nudged once for waiting work with an active runner. The previous
[guide](../../verification/README.md#for-the-agent-managing-the-pipeline) attributed
every announcement to the commit command. It now distinguishes these routes.

The [timing record](../../jobs/README.md#what-its-result-says) still keeps the
first announcement. A nudge without a revision still uses the latest commit here.
It may miss an earlier job even though a runner scanning the queue can find it.

## Review of the first handoff

At `d637d9407c8c` the initial commit triggered a nudge but
listed no jobs. A two-dot range returned two of three paths because the first
occupied the place of the parent header. The result schema still attributed
the nudge to the commit command. The first table also omitted the earlier
documentation-only control. Both checkout positions are recorded above.

The revised checks expect the initial job, no IDs for a range and the full set
for a single side commit. The schema describes the independent keeper nudge.
Only its description changed.
