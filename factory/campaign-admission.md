# Land a finished campaign once

CAM-06 runs only in the disposable [campaign workshop](campaigns.md#work-on-a-private-head).
**A real campaign needs a person's decision first.** No command enrolls one, and in a repository
whose writer has enrolled none the checks below read nothing and change nothing.

`campaign_fixture.canonical(journal)` gives the workshop a throwaway writer with the real admission checks
and an empty redaction policy. [Workshop.begin](test_campaign_admission.py) shows the whole setup.
[What it showed](../llm-dlc/loops/campaign-admission-results.md) comes from an invented campaign.

## Keep private work off the line

`Admission(journal, campaign, authority, services).reserve(DISPATCHER)` tells the writer which workspaces the
campaign has reserved and enrolls it in the writer's control state. That gives CAM-01's `writer` protection, so
a campaign can't start without it. Call `reserve` again right after each release. What the released pair commits before that stays private.

From then on the [writer](../build/landing/campaign_line.py) refuses private work on every way to the line, also in a new process
and in a preview. It looks before its checks and again under its lock, right before the line moves. Private is

- each commit that the campaign keeps: its heads, trials, pins and every revision that a member has reported
- what the reserved workspaces stand on, reported or not
- what was committed in a reserved workspace with the writer's tools until its release, by the writer's own landing record
- each descendant, partial merge, rebase or squash of these
- another commit with a complete copy of one of these changes. One equal file alone is no copy.

This holds through a pause, a replacement, a hold and after an abandonment. Everything else lands as before.
A lost or damaged private ref, or a reserved workspace that is gone, stops every landing until somebody has settled it.

## Submit, repeat and settle

Only the canonical watcher's stand-in, `WRITER`, may do this. The manager's authority ends at the private head.

| Call | Effect |
| --- | --- |
| `submit(WRITER, freeze)` | Records what is sent, asks the writer and settles the answer. Call it again after a lost reply. |
| `settle(WRITER, freeze)` | Finds out what became of the attempt. With `withdraw=True` it ends one that could still land. |
| `outcomes()` | Says for each task what was accepted locally and where it is now. |

The order is always the same.

1. CAM-05 records `unknown` with the submission, freeze, base, revision and selected grant. The digest is also the writer's name for the attempt.
2. The writer runs its usual checks on that candidate.
3. It takes its own lock and then the campaign lock shared with a pause, a hold, a grant change, a manager replacement and a new verdict.
4. Everything is read again: phase, protections, holds, generation, membership, freeze, base, verdict, checks, included receipts and reservations.
   Each new commit belongs to an accepted contribution or is a merge that Git makes in exactly the same way.
   After checking coverage the campaign callback verifies the current signed
   [grant](campaign-dispatch.md), its scope and deadline again. Even a first
   submission needs a grant. An ended or replaced grant cannot carry a retry.
5. The line moves. The same Git step creates the receipt under the submission and under `campaign-return/PARENT`. A second return for this parent can't land.
6. The locks open, and CAM-05's history gets the answer.

So a pause comes before step 3 and nothing moves, or after step 5 and finds the one receipt. In between it is refused and can be repeated at once.

| Result | What it needs | What may follow |
| --- | --- | --- |
| `never-sent` | No record of step 1 while both locks are held, and either the return can't be admitted any more or the watcher withdraws it. The record closes the way for good. | a new freeze, or a [reopening](campaign-integration.md#freeze-and-respond-to-line-movement) |
| `refused` | No receipt, and the inputs have changed, the writer has refused them for good or has ended the attempt, or the watcher withdraws it | the same |
| `unknown` | It could still land. The writer was paused or in trouble, or nobody has asked it yet. | `submit` again, or withdraw |
| `accepted` | Both names of the receipt lead to the recorded attempt, and the line has it | `close` |

If the records disagree, for example because one name of the receipt is missing, nothing is recorded and the call says so.
A settled attempt never comes back. A resume, a new freeze or a renewed verdict leads to another submission.

If revocation precedes submission, `submit` refuses and `settle` can establish
`never-sent`. If a request was outstanding, check the writer's receipt first.
Without a landing the revoked attempt settles as `refused`. If the line moved,
the receipt still establishes `accepted`, including after a lost reply.
The [revocation controls](../llm-dlc/loops/campaign-revocation-results.md)
exercise both orders.

A campaign that uses CAM-05 can be closed only after `accepted`. A pause also stops closing and releasing.
While the campaign is on hold, CAM-05 takes no answer. `outcomes()` shows the writer's receipt all the same.

## Read the outcome

The writer's receipt keeps the whole return in `evidence.campaignReturn`, with `members`, `required`, `exceptions` and `coverage`, which says who answers for each commit.
`outcomes()` links each task to the parent's submission. Its `canonical` is `indirect`: the contribution is on the line because the parent landed, not by a landing of its own.
`places` tells the line, `develop` and `main` apart. The evidence of each answer in CAM-05's history opens by its digest in the same private vault.

**For CAM-07:** the facts of a run are the `writer` entries of `Integration.history()` in their order, the writer's receipt and `outcomes()`.
A return that follows a settled one names it in `campaignReturn.replaces`, with the freeze, its result and the writer's attempt if there was one.
The writer's landing record has the same link.

## Limits

- A commit that was made with plain jj, that nobody reported and that its workspace has left again isn't recognized.
- A change that was copied and then edited isn't recognized as a copy.
- A stop of the whole journal or of dispatch is read at step 4. It has no lock of its own, so one that comes in the instant after can be too late.
- Each landing compares with everything the enrolled campaigns keep. With many campaigns that takes time.
