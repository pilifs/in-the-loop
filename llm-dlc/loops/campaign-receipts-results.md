# Campaign receipts · Q146 · 27 December 2026

The [adapter](../../factory/campaign-receipts.md) was exercised with invented
identities, a disposable jj repository and ITL Work journal, the existing trial
operator and an isolated archive, stores and caches. All transport outcomes
were produced inside the fixture. Nobody received a live message. The tests
used the existing CAM-02 permission and delivery APIs, CAM-03 rounds, CAM-04
queue and CAM-05 private integration. No canonical writer ran.

## One original batch

At `31da022a0d7f`, the worker read the start but did not acknowledge it.
The reviewer had an unknown result. A reopened dispatcher found these
positions in one disposable journal. The numbers identify the evidence
that completed each observation, not an elapsed time.

| Source position | What was established |
|---|---|
| 31 | The reviewer's transport result was unknown. The worker had read. |
| 33 | The second read proved the send and both reads. Two queue transitions referred to this position. |
| 40 | The worker reported actual work. Joining and syncing alone left the task at received. |
| 42 | The exact worker handoff reached review. |
| 45 | Positive private review. A close was still refused. |
| 48 | CAM-05 recorded a passing integration. A stand-in receipt was refused. |
| Later | The first member closed. A second assignment was refused. After the second close, one new batch was issued to the same pair. |

An interrupted update lost the response after the journal write. The next
call over the same journal appended no duplicate. Withdrawal and replacement
of the unread command preserved its earlier unknown result and the other
member's read. There was one original start. Pausing, adding a hold, changing
an input and replacing the manager each prevented stale progress.
In a separate exercise the first private receipt was superseded. The old close
was refused. Only the new receipt qualified. An ordinary unrelated delivery
was recorded in the same journal.

## Recovery and correction

At `54c0ece99795`, an early join and a report before reading were preserved
without advancing work. A mistyped phase allowed a later correct handoff.
After a global stop, sending the close failed both during the stop and
under the old grant after restart. A fresh permission with the same scope
allowed both members to close. After a change of manager, one closed member
was insufficient. Both closes and a fresh grant allowed the new manager to
reconcile the old reservation. The same team took attempt 2 under generation 2.

A changed line then broke one private outcome in a separate exercise. The first
round had closed and the queue had finished. Manager-only reopening, the wrong
pair and a missing independent trial verdict were all refused. The dispatcher
authorized one correction. Its base was the original passing head
`7e497ac93d36`. The original child was `1e479f0339ec` and the corrected child
was `dd0170bb9636`. There were two starts, both pairs of member closures and
two queue finishes. A fresh verdict bound the exact corrected combination.

## Remaining checks

The [focused cases](../../factory/test_campaign_receipts.py) and the
[saved replay](../../replays/campaign-receipts/made-up-slow-reader.json) cover
the source prefix, rolled-back assumptions and exact local acceptance.
LAB owns the joint run and its reader. Check these same links with its
planning intake enrollment, message history, reconciliation and canonical
admission before drawing an end-to-end conclusion. A failed combined check
with positive child reviews still needs a separate authorized message path.
No new grant, authority to correct or operational activation follows from
this work.

## Withdrawal after an early join

At `280d198f5fdd6ab8ca74ff866152ba41a6603b08`, the reviewer joined both
members before either read the start. The worker reported work. After both
unread commands were withdrawn the queue let another team take the task while
both original members were still in their round. The same problem occurred
when one reader had closed but the other member had joined without reading.

The new guard failed in `6dd0ce0a195b49b8ac9360ccc2235fab`. It passed
in `bd9db4f2454a42ea8f42cff6f50d0ad3`. In the repaired workshop
neither two open rounds nor one allowed reconciliation. When both closed,
the manager could settle the attempt. On a different task an unread member
joined after the withdrawal observation. Reconciliation refused until that
member closed too. The fresh assignment then recorded attempt 2.

There is a separate CAM-03 gap. In a workshop without an intake gate, a
reserved pair can join an obsolete round after the task has already gone to
another pair. This happened before Q146. The adapter cannot prevent that join.
The membership and intake owners need to check late joins in the joint run.

## Assignment without a start

The reviewer reported that at `d0f12eb7b6643249302094cf17621553cfbed19f`
a changed input or manager between assignment and dispatch could strand the
reservation. The preceding handoff `280d198f5fdd6ab8ca74ff866152ba41a6603b08`
had the same issue. The queue refused manual withdrawal and the adapter
required a batch that had never been created.

A disposable reproduction changed the input after assignment. The original
implementation refused the start, manual withdrawal and reconciliation.
Only the other pair was available. With the repair, the manager accounted for
the unsent assignment once. A successor could do the same after a new grant.
Two stale assignments, followed by a real start on attempt 3, produced one
dispatch decision. In a separate exercise a competing start won the journal
head comparison. Repeating the retraction was refused. In the reverse order a
repeated retraction returned the original receipt and the old draft could
not issue. The focused guard passed in `b541305a60b84d4291cc177760b04268`.

## Reproduction material

The worker's private handoff names the small disposable workshop exercises
under `mat-q146/`. The ordered example is `source-orders.py`. The interruption,
replacement, renewed permission and succession cases are `interrupt.py`,
`replacement.py`, `restart.py` and `takeover-again.py`. The bounded correction
uses `correction.py`. Joined members, no dispatch and competing issuance use
`withdraw.py`, `unsent.py` and `race.py`. These use the experiment limit and
isolated scratch environment. The [registered tests](../../factory/test_campaign_receipts.py)
and [replay](../../replays/campaign-receipts/made-up-slow-reader.json) remain in the repository.

## Explicit enrollment

The reviewer combined `0551ad354ca89dac9837afc89b01cfaacd23ee7c` with the newer
line. LAB's unchanged workshop started private integration and signed an
execution permission, then stopped at the first fixture delivery observation.
The adapter had switched on even though the workshop had not asked for it.
I reproduced this on the merge with `228d21cc91e7`. The focused guard failed
in `442712f40ad34d8fb4d767461fc235fb` and passed after the repair in
`a686921d08b743bbba6f7c23818ad91f`.

Two bounded exercises used the same unmodified workshop, one assignment
apiece. In `lab-default.py` the original fixture advanced through the
contribution and both closes. An attempted enrollment after assignment
failed. In `lab-enrolled.py` the manager could not enroll the campaign.
The dispatcher enrolled it at position 18. Reopening the dispatcher and
retrying returned the same single choice. Manual activity was refused.
The recorded source positions were 29 for sent, 30 for received, 38 for
work, 40 for handoff, 43 for review and 46 for private acceptance.
Both members closed. LAB still owns the full scenario and its judgment.

For the earlier exercises at the revisions above, integration and a grant
implicitly selected the adapter. To repeat them on the current version,
call `d.receipts.connect(D, n)` after the initial grant and before assignment.
