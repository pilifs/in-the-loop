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

## The briefing test after landing

Set-5b handed over `891d2f8b01db`, including the owner check at `86591fafd605`.
It landed at `cc0d4d0111d1` on 26 December. The time filter left the briefing test
out of that handoff's quick run. On 27 December the first attempt and retry of
run `58a15e8e69944ff39777cb2cde812a83` failed in
`Observer.test_briefing_has_live_times_and_all_stock_attempt_fields_without_observer_annotations`.
The verified test tree `d659f1cb1c5bcb0a6c4b8cd9ee637073e3b1c12b`
matches snapshot `39da011d19365710894fbaa0511a96c2960c421c`, which includes that landing.

The [test](../../factory/operational/test_observe.py) gave the second attempt
process number zero and expected `interrupted`. It got `running`.
The [owner check](../../jobs/claim_owner.py) treats zero as invalid. With
ownership unknown, the [attempt](../../jobs/attempts.py) stays active.
The [escape record](../regressions/esc-4e3f52b3a9a74edbba19be82deb6ffb7.json)
tracks the error in the fixture.

## Checking the briefing assertion

The repaired test uses `2**31 - 1` for an absent local process. Zero remains
as a control for unknown ownership. The expected states in order are
`finished`, `interrupted` and `running`. The two briefings and the ordinary
view must agree. They can all share a mistake, so the test also checks the
states against that list. The clock and captured occurrence checks remain.

The test passed by name. In temporary copies of the implementation at
`5d9aefbfafe7` the independent reviewer planted eight faults one at a time.
All eight failed at the state assertion. Treating an exited process as alive
gave `finished`, `running`, `running`. Reporting a finished attempt as running
gave `running`, `interrupted`, `running`. The latter escaped a trial that
changed only the process number.

Two more fixtures used zero for a departed owner. The
[history reader](../../factory/operational/test_attempt_history.py) and
[event observer](../../jobs/test_attempt_observer.py) now start with a live
answer of `interrupted` while the record still says `running`. Both readers
must wait for the saved interruption before reporting it.
