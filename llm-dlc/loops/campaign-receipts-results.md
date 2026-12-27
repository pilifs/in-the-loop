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
