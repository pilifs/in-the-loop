# Keep a tested campaign head

CAM-05 runs only in the disposable [CAM-03 workshop](campaigns.md#work-on-a-private-head).
**A real campaign requires a new decision from Filip and enforced CAM-06 exclusion first.**
There is no installed command, live event registration, submission, checkpoint or publication.
The [example receipt and recovery evidence](../llm-dlc/loops/campaign-integration-results.md)
come from an invented campaign.

## Start a trial

Use the setup in [Workshop.begin](test_campaign_integration.py). Supply trusted named checks
to `campaign_fixture.workshop(checks=...)`. Each takes the reserved integration folder and
an immutable Git revision. Read that revision, since the current files can belong to another
trial. Never take commands from the incoming revision. Each criterion in this fixture uses
`key(["check", name])`. The `whole` check is always required. End the trial if an input needs
trace migration or regeneration. This fixture has no custody service.

1. Admit the frozen [queue](campaign-queue.md) manifest. Open and protect one private branch
   and its integration workspace. Start the campaign, commission the queue and plan the tasks.
2. Open `Integration(journal, campaign)` from [the service](services/campaign_integration.py).
   Call `start(DISPATCHER, independent)` before any assignment. This fixes the separate
   reviewer and checks the starting head. The direct branch and queue acceptance stand-ins
   then stop working for this campaign. Use `refresh_line(manager)` to check canonical
   prerequisites against the actual line in the disposable repository.
3. Assign in CAM-04. Both members join the exact CAM-03 round. The fixture supplies delivery
   and activity through `in-review`. The worker records a final handoff, then the reviewer
   records a report on the same phase, base and revision. Both reports need to be available.
   The reviewer calls `review(reviewer, item, revision, positive)`. A negative verdict,
   a different owner, a newer handoff or an old assignment stops integration.
4. Use the last inspected branch decision as `previous` in
   `trial(manager, previous, review=review_id)`. Inspect the resulting ID in `history()`.
   The manager checks the child separately and the actual merge over the previous passing
   head. The combined check includes the earlier contributions. The automatic tree and both
   parents must agree with Git. A conflict, a failure, a skipped check and an unavailable
   check have separate results. None moves the head.
5. After a passing trial, `advance(manager, trial_id)` rechecks current evidence. A single
   ITL Work transaction records the branch decision, exact receipt, queue changes and settlement
   against the same journal snapshot. Only then does CAM-03 move its private pin.
   Consult the receipt's `before`, `after`, `members`, `trial`, `local` and `checks` fields.
   The digest of `local` identifies the CAM-04 prerequisite on this private history.

A failed child trial attaches a correction to its held queue attempt. The assigned pair
keeps the item. Other eligible pairs can continue. Resolve conflicts in a new contribution
and obtain another exact handoff and positive verdict. Nobody can add unreviewed edits to
the manager's merge. A late contribution must still match its open assignment and is tested
on the **current** passing head. A paused or held campaign merges nothing.

## Recover without a second acceptance

Reopen the same workshop journal. Read `history()` and the CAM-03 decision. If the
transaction succeeded but the reply or private ref update was lost, repeat
`advance(manager, trial_id)`. It reconciles the last recorded decision and returns the
original receipt ID. A difference larger than one step needs investigation. The queue
refuses reads while the pin and journal disagree. If there was no acceptance, recheck
ownership, assignments, holds and the expected head before attempting another trial.
An independent check does not authorize a retry on different inputs.

## Freeze and respond to line movement

After the queue's `finish`, call `freeze(manager)`. The freeze binds the exact member
receipts, required outcomes, combined candidate, checks and expected canonical base.
The separate reviewer inspects interactions, resolutions and otherwise uncovered changes
and calls `verdict(independent, freeze_id, positive)`. Use `ready(freeze_id)` for the
prospective combined return. A positive answer cannot follow a change of inputs.

If the line moved, settle the prior submission. In the fixture only,
`writer(WRITER, freeze_id, result, evidence)` records the independent writer observation.
The result can be `never-sent`, `refused`, `unknown` or `accepted`. Resolve an unknown reply
from durable writer evidence before proceeding. Silence cannot show that nothing was sent.

Run `trial(manager, previous)` without a child review to test the changed line. A passing
combination needs a positive independent verdict on that trial before advancement.
Freeze and review again. For a failure, preserve the previous passing head.

- Only `reopen(DISPATCHER, trial_id)` can issue the exception. It requires a protected,
  unheld consolidation, the settled refusal or positive evidence of non-submission, a
  different current base and a failed trial or conflict naming exactly one responsible
  task. Missing checks and ambiguous attribution do not qualify.
- The dispatcher reopens the one outcome and the queue marker together. The manager can
  assign the original pair one fresh round in the same phase. Start on the last passing
  head. Include the failed trial and incoming line as inputs. Other accepted receipts stay
  in the history. There is no new permission to send messages.
- Review the correction. A single commit on the safe head can be merged automatically
  with the exact new line. A manual resolution must itself be reviewed with both parents.
  Test the resulting whole and get an independent verdict on the trial. After acceptance
  finish the queue, freeze again and obtain a fresh combined verdict. A further change
  outside this correction requires reconciliation.

## Interfaces still to connect

**FAC and CAM-02.** Read the active membership's `correction` and the held queue ticket.
Match task, team, phase, fresh round and last passing base before offering or collecting
a fresh start. The queue marker is never an assignment. Preserve all grant, limit,
revocation and delivery checks. A failed combination does not turn a positive review
into a negative one. The dispatcher files are unchanged.

**CAM-06.** Exclude private rounds, child revisions, trial pins and unapproved descendants
on every ordinary admission path. Read the exact freeze, current combined answer,
membership, all included receipt digests and the full trial evidence. Recheck the
expected canonical base, ownership, holds, coverage, custody and current verdicts at
admission. A local acceptance never counts as a landing. Bind one writer outcome to the
exact combined submission and reconcile an uncertain receipt before another attempt.

**LAB and CAM-07.** Use the [scenario](campaign_rehearsal/README.md) and read the
actual decision IDs. Map the rejected trial, its prior head, failed check, affected
task, moved line and settled submission before reporting a dispatcher reopening.
Identify the fresh pair round, accepted repair and new combined verdict. Invented
observations do not demonstrate the complete six-part system.
