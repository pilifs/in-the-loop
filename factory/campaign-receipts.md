# Advance a campaign queue from recorded receipts

This adapter runs only in a disposable [campaign workshop](campaigns.md#work-on-a-private-head)
with a commissioned [queue](campaign-queue.md), [private integration](campaign-integration.md)
and a [campaign permission](campaign-dispatch.md) in the **same journal**.
There is no installed command or live registration. The manager calls the adapter
at a point where evidence may have changed. Reading the history has no side effects.

## Example for the joint rehearsal

The adapter is off by default. Start CAM-05 and obtain the signed CAM-02
grant for the commissioned queue. Keep the existing planning intake checks
where enrolled. Before the first assignment the workshop dispatcher can
choose recorded progress once for this campaign. The existing campaign
dispatcher supplies `dispatch`.
The [small workshop test](test_campaign_receipts.py) shows how the isolated
components are assembled.

```python
from factory.rules.campaigns import DISPATCHER
from factory.services.dispatch_campaign import CampaignDispatch

desk = CampaignDispatch(dispatch)
connection = desk.receipts.connect(DISPATCHER, campaign)
# The manager now assigns the task and takes item from the held queue entry.
batch = desk.issue(manager, desk.draft(manager, grant, "start", item=item))
# The normal dispatcher and recipients record their own actions.
observations = desk.receipts.inspect(batch)
written = desk.receipts.advance(manager, batch)
```

The `CampaignReceiptConnection` event binds the membership, queue head,
private integration and permission in one transaction. Repeating the call
returns its ID. It grants no permission. Revocation, replacement or a restart
cannot switch the queue back to manual observations. Without the call the
workshop keeps its existing fixture inputs.

Pass the original start or follow-up batch even when a command has been replaced.
Call `advance` after reads, work and handoff, or once to catch up through a complete
prefix. It returns the IDs it appended. After a lost reply, recreate the dispatcher
over the same journal and call it again. A complete prefix returns an empty list.
Use `inspect(batch)["applied"]` for the IDs and exact source positions already committed.
A concurrent change can require a fresh inspection. No poll offers or retries a delivery.

In a connected rehearsal replace the manual delivery and activity observations
with `advance` calls. When the worker has actually started, record
`worker.status("working", phase)` or the corresponding `testing` status
in the assignment phase. The automatic first sync cannot establish
execution. Each member joins its own CAM-03 round and reports the exact base,
revision and phase. Project the worker's final handoff **before** calling CAM-05.
The following fragment uses the resulting pair reports and the exact current
private branch decision.

```python
desk.receipts.advance(manager, batch)
review = integration.review(reviewer, item, revision, True)
trial = integration.trial(manager, previous, review=review)
# Inspect the trial. A failed, incomplete or conflicting result cannot advance.
acceptance = integration.advance(manager, trial)
close = desk.issue(manager, desk.draft(manager, grant, "close",
                                       item=item, after={"local": review}))
```

A changed-line correction also needs the independent verdict on the exact trial
before `integration.advance`. Each member reads its own close, reconciles advice
and calls its own `Pairs.close()`. `desk.status(close)` shows who closed. No call
to `evidence.supply` stands in for a review, integration or closure. Both recorded
closes are needed before the team takes another task. A different team may proceed.

## What the evidence means

| Source | Meaning |
|---|---|
| `CampaignDispatch` and two `CampaignDelivery` commands | Scheduled for the exact pair. A pending command has no transport outcome. |
| `attempting`, `accepted`, `unknown` | An offer in progress, an accepted send, or an uncertain answer for that recipient. A later verified read can resolve uncertainty without inventing a transport acknowledgment. |
| `read`, `acknowledged` | The member read the start and may separately confirm that read. Both reads establish delivery to the pair. Neither establishes execution. |
| `PairAssigned`, `CampaignRound`, `PairHandoff` | A bound round and actual worker report. Only an explicit matching work report or a final handoff shows work. A handoff also permits `in-review`. |
| `CampaignIntegration` action `review` | The assigned reviewer gave an explicit positive or negative verdict on the two exact current reports. A status called `reviewed` alone cannot authorize a close. |
| `trial`, `advance`, `CampaignBranch` and the queue settlement | The exact private result passed its checks and remains on the pinned history. On a correction use `advance.local` for the child even though `advance.accepted` names the mainline merge. |
| Closed `PairHandoff` for the exact assignment | One member closed. A close offer, read or acknowledgment cannot substitute for this record. |

`inspect` returns the assignment and attempt, task version, original grant, start
position, members' ordered events, pending and applied steps, current review,
acceptance and actual closures. Each queue step has its own `observed` list
of event IDs and sequence numbers, also bound to its Work inputs. The assignment
identifies campaign, parent, frozen edition, manager tenure, membership, team,
round, phase and base. Each selected delivery keeps its own grant and predecessor
history. An early join or incorrect final report remains visible with a rejection
reason. It grants no progress. A corrected report can follow.

## Stops, changes and retries

- If assignment succeeded but there was **never a start**, use
  `desk.receipts.retract(manager, campaign, item)`. It requires the current
  permission, the original assignment, never-used item, attempt and round
  markers and no open round. The queue records the assignment and permission
  positions. A concurrent start and retraction cannot both win. Repeat the
  call to recover its ID. The manager still has to reconcile the reservation.
  If a start exists, use the original batch and its delivery records instead.
- While paused or held, preserve evidence. Resume through the ordinary authorized
  path and read the latest grant and assignment before advancing. Expiry, a
  changed input, a new tenure and unresolved holds block stale progress.
- One unknown result never proves withdrawal. Everyone who read **or joined**
  must actually close. Each unread command also needs a confirmed withdrawal.
  A member who joined without reading must satisfy both conditions. Only then can the
  adapter record withdrawal of an unfinished attempt. The current authorized
  manager reconciles the reservation separately. That step checks again for
  a member who joined after the observation. An external
  settlement alone does not establish that work stopped.
- A newer final handoff invalidates the older close message. Members can still
  close independently. After a global stop the same accepted revision may
  close under a fresh valid permission for the same scope. An old permission
  cannot authorize the message.
- Only the dispatcher may [reopen one failed return](campaign-integration.md#freeze-and-respond-to-line-movement).
  Use a fresh signed start for the exact queue attempt, original pair and phase
  on the last passing private base. A failed combination is never a negative
  child verdict. The separate request to correct such a combination remains
  outside this adapter.
- The isolated evidence fixture remains available for components used alone.
  No synthetic local acceptance is eligible on this connected path.
- CAM-03 in a workshop without an intake gate can still admit a late join to
  an obsolete round after reassignment. The receipt adapter does not own joins.

[Recorded observations and remaining checks](../llm-dlc/loops/campaign-receipts-results.md)
