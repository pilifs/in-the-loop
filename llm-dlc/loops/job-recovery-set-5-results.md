# Job recovery after a stale claim or an unreadable workspace

On 26 December 2026, the two new tests ran against the unchanged implementation at
`75e9ddb170b9207070f7e884b6936fbbd0e8dbbf`. Both reproduced the
[earlier observations](job-recovery-set-4-results.md#a-reused-process-number).
The same tests then passed with the repairs. All jobs and directories were temporary.
The tests observed eligibility and claim creation without executing any job steps.

## A different process

[The claim test](../../factory/test_dark_jobs.py) uses a real local process and an older
claim with its number. Before the change the view said `running` and the keeper proposed
nothing. After the change the view says `queued`, the attempt is interrupted and the keeper
requests one runner. Cleanup permits one replacement claim. The second claim fails.
The owner of a current claim keeps it. Tests also vary boot, process start, host and
availability of the process record. A process that starts within the precision of an old
claim cannot be distinguished reliably. That claim stays and the view explains why.

## Losing access

[The handover test](../../jobs/test_view.py) stages a result for `waiting` and leaves
`fresh` eligible. The first scan with a readable directory selected only `fresh`.
When the next directory listing failed the old implementation selected both jobs.
After the repair two successive restarts during the outage select only `fresh` and
retain the workspace. The following scan sees the original result again.

The related cases exercise an unreadable first observation, an older runner writing
between scans, a damaged receipt, a broken pointer file, a failed reservation and
retirement by a person. The [keeper replay](../../replays/keeper/made-up-staging-outage.json)
checks the decision once the affected IDs are known. Only the tests using the
filesystem establish which IDs can safely be excluded.
