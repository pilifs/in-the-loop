# Campaign messages in an isolated rehearsal

CAM-02 uses the [CAM-01 membership contract](campaigns.md). It has no
installed command, account, transport, hook or registration in the live
journal. The test creates its own Git repository, participants, journal,
clock and signing process. The regular [Pairs dispatcher](pairs.md)
keeps its own approvals. Neither a campaign message nor a local receipt
authorizes a canonical landing, publication, permission or exception.

## Exercise two managers and ordinary delivery

From the checkout root, the following command uses only the
[disposable lab](../build/orchestration/campaigns/dispatch_campaign_lab.py). It returns the IDs
of the invented decisions, evidence and replacement delivery, then
discards the fixture. It requires the existing local ITL client.

```sh
python3 lib/tools/experiment.py -- python3 -B -c 'from factory.services.dispatch_campaign_lab import comparison; print(comparison())'
```

Where the CAM-04 modules are present, repeat the same scenario with
the commissioned queue in both campaigns. The base used to develop
CAM-02 predates that queue.

```sh
python3 lib/tools/experiment.py -- python3 -B -c 'from factory.services.dispatch_campaign_lab import comparison; print(comparison(use_queue=True))'
```

Atlas starts Ash. The worker reads the message and the reviewer stops
before confirming. The manager records an exception. Orchard starts Elm
while Fir collects an ordinary message. The recovered manager reconciles
only Ash's missing command. A question and a discovery follow. Birch
receives work derived from the finding. A close waits for a private
acceptance. Ash's reviewer closes independently and only the worker gets
the notice. After Orchard's revocation Atlas can still send a summary.
See the [evidence and limits](../llm-dlc/loops/campaign-dispatch-results.md).

## Preview a proposal without sending

The [preview](../build/orchestration/campaigns/campaign_preview.py) is for a supplied isolated campaign
dispatcher and its readers. There is no installed command. The ordinary dispatch
readiness report is unchanged. Before signing, pass the decoded approval proposal,
the intended manager actor and the journal head at which the inputs were gathered.

```python
from factory.services.campaign_preview import preview

print(preview(dispatch, manager, proposed, snapshot=head, parent=selected_reference,
              checks=required_task_map, names=operator_aliases, private=True))
```

Use the full [selected reference](planning-selection.md#desk-and-verifier-contract).
`checks` maps the required task IDs to their check digests. The queue supplies
its own independent list. `names` maps private display names to observed actors.
They label matching owners only. Without `private=True` the [summary](../build/orchestration/campaigns/rules/campaign_preview.py)
omits names, references, goals and assignment details.

- Omit `grant` for unsigned terms. The preview compares the proposal to what
  the dispatcher would prepare now. A fitting assignment still needs a decision.
  An admitted campaign first needs activation and current protections.
- For an existing permission pass its exact `grant` reference and unchanged
  document. The dispatcher verifies it again. Pass any proposed private review
  conditions as `after={task_id: {"local": review_id}}`. A draft can pass before
  the private acceptance needed for delivery.
- Read the task rows in queue priority order. They count the remaining shared
  budget once. A selectable task still needs an actual assignment. Splitting a
  task does not extend the grant. A discovery needs an earlier start, reads by
  both members and a finding within that start's allowed area and phase.
- Only the first eligible follow-up can use a finding. In the four-pair control
  the first preview counted two uses and left no message for the table task.
  The corrected preview counts the first follow-up and the table. If the first
  follow-up is blocked, the second can use the finding instead.
- For example, with two pairs and three starts left per pair, Ash can have a
  ready index assignment while Birch's table waits for the index receipt. That
  gives six theoretical starts and one dispatchable assignment in the fixture.
  Without a verified connection to the selected page, zero are established for
  that parent. See the [invented controls](test_campaign_preview.py).

**Check the two commitments separately.** Intake checks the selected page's
byte digest and the approved charter. The [commissioned queue](campaign-queue.md)
checks a digest of the campaign, parent, edition and required task map. Both
contracts currently use the membership field `frozen`. There is no general
binding from a selected Markdown page to that map. An absent reader, different
digest or stale selection leaves the relationship unverified. Do not replace
one digest with the other. Before activation the two owners must supply a
verified binding and the receipt reader must cover the actual execution path.

This observation has no authority. Refresh after any change to the journal,
roster, selection, work, receipts, grant or clock and before every send.
It cannot reserve capacity, promise transport or predict later acceptance.

## Proposed operator approval

This is the operator side of the fixture. A separate operator must
review and sign the exact document for each campaign. The test signer
stands in for that operator. No command here can select a real key.

```python
from factory.rules.campaign_dispatch import review
from factory.rules.pair_dispatch import decode
from factory.services import dispatch_campaign_lab as lab

with lab.rehearsal() as trial:
    trial.admit()
    payload = trial.proposal("atlas", hours=4)
    print(review(decode(payload)))
    approval = trial.sign(payload)
    trial.revoke("atlas", approval)
```

Check the campaign, parent Q, objective, numbered edition and digest,
base, membership head, manager session digest and generation. Confirm
the retained pairs, both members' identities and workspaces, the
advisor, the permitted task IDs, goals, phases and discovery areas.
Check the UTC window, allowed operations and exact document below
the summary. The signed timestamps are Unix seconds.
The [rules](../build/orchestration/campaigns/rules/campaign_dispatch.py) cap the window at 24 hours.
A grant has separate caps of 60 work messages including questions,
40 closes, 8 parent exchanges, 3 starts per pair and 12 discoveries.
A smaller limit can be signed. A discovery uses both a work message
and a start. A decision for a pair counts once, even if both members
receive it. Revocation names one exact grant. A replacement needs a
new signature and can follow expiry or explicit revocation. No grant
renews itself.

Revocation and the [campaign pause](campaigns.md) share one Work transaction.
The permission and membership generations fence it independently of other
campaigns. An existing pause keeps its previous phase. A terminal campaign
stays terminal. If a final decision already holds the campaign lock, retry
the same signed revocation after the decision. Repeating a committed
revocation returns its original ID and cannot revoke a later grant.

To continue after revocation, restore the protections and obtain a fresh
signature for the current manager while paused. The dispatcher then
records a separate `resume`. Neither step substitutes for the other.
The workshop keeps the dispatcher that verifies the grant and supplies
its clock. After reopening a journal, bind that trusted dispatcher with
`journal.bind_dispatch(dispatch)` before relying on the selected grant.
A missing verifier stops progress.

The same order applies during consolidation. [Return admission](campaign-admission.md)
requires a current permission even when all earlier checks passed.
If a standalone workshop has already finished its private work, the operator
can sign its first grant during protected consolidation. This also works
while paused. An unprotected campaign or one on hold cannot get a grant.
An expired permission cannot authorize that decision. Reading the clock
does not record a pause.

Once an accepted return has been reconciled, close the campaign before
revoking its grant. Revoking earlier preserves the receipt but pauses
closure too. Closing then requires a new grant and a dispatcher resume.
Abandonment remains available. Expiry alone does not prevent closure.

If another writer advances the journal during approval, the dispatcher
can recheck the same bytes and signature up to four more times. A change
to the signed document itself requires the operator to review it again.

## Sender and recipient interfaces

Use `CampaignDispatch(trial.d)` from the
[dispatcher service](../build/orchestration/campaigns/dispatch_campaign.py). A manager actor
is the exact invented session, for example `campaign_fixture.agent("atlas")`.
A role label, window or arbitrary address cannot select the recipient.

1. A queue stand-in calls `trial.assign("atlas", "Ash", "atlas/task/index", "Ash-7")`.
   It records CAM-01's `open` against the current membership head and
   returns the item digest. The queue document pins the original
   assignment, team, attempt, round, phase, base and tenure.
   A later independent opening does not change that item. Settle an
   obsolete item through CAM-01. A changed attempt needs its own item.
2. Call `draft(manager, approval, "start", item=item)`, then
   `issue(manager, draft_bytes)`. The dispatcher derives both owners
   and the message from the records. Keep the returned batch ID.
   Repeating the same request recovers the decision.
3. Inspect `status(batch)`. For each pending original recipient still
   open, `offer(manager, delivery)` can return the ID once. Only the
   rehearsal transport sees this ID. Record `outcome(manager, delivery,
   "accepted")` or `"unknown"`. An interruption leaves an attempt,
   never a direction to repeat the call.
4. An owner can recover via `inbox(actor)`, then `read(actor, delivery)`
   and `ack(actor, delivery)`. The reader distinguishes the manager's
   words from the operator's. An earlier reader can retrieve the same
   text and confirm it after permission ends. After a lost first reply,
   a current unconfirmed read asks the recipient to check what was done
   and continue unfinished work. Acknowledgment confirms receipt.
   After compaction, a confirmed reader can also resume unfinished
   work while the assignment and permission still apply. An inactive
   instruction is for reference only. The reader explains why it no
   longer applies. Pause at a safe point and ask the person before
   continuing. A global stop blocks collection. A forgotten acknowledgment
   stays visible and does not block other work after a verified read.
5. For a missing notice, reconcile the original state. The same
   authorized sender can explicitly `withdraw(actor, delivery)` before
   a first read. The fixture dispatcher can also contain an inactive
   assignment. A read wins or the withdrawal wins. Only a withdrawn
   command can be replaced with `retry(actor, delivery, approval)`.
   It gets a fresh ID, the same owner and text, and the same batch.
   The previous ID stays unusable. A fresh grant must cover the same
   scope and has to budget the recovered batch once. Never retry an
   uncertain outcome automatically.

An earlier read can carry over to a freshly signed grant with the same
scope. A reread checks the current grant, the original owner and the
assignment again, with no new delivery or charge. An unread notice
keeps its original grant and cannot be collected through a renewal.
There is no assumed grace period for work after expiry or revocation.
Whether work in progress may finish after expiry is open for a future
operating decision.

### After a stop or manager change

A global stop invalidates the old protections. Restore them through
CAM-01, retire any active permission and obtain a new signature over
the current control generations. After a revocation the dispatcher must
also resume the campaign. The same manager can then resume
the original round if the rest of the commission, advisor, objective
and allowed work are unchanged. Reconcile each missed delivery as
above. A stop never issues a replacement automatically.

A new manager cannot take over the old start. The queue binds the
manager's session and generation. Have the fixture dispatcher reconcile
the original deliveries and settle the old item with evidence. Review
work already done with both members. Reopen any remaining task under
the new grant as a new attempt in a new round. A policy for transferring
an ongoing round would require a separate queue decision.

The signed grant also names the central advisor. A replacement session
or a closed advisor round suspends new dispatch and first reads under
that grant. Obtain a new approval for each affected campaign. An old
start under the earlier advisor cannot transfer to the new scope.
Reconcile and reopen remaining work as for a manager change. Binding
the advisor only to the three exchanges would require a different
approval contract.

Abandonment stops manager traffic, including closes. The ordinary
advisor cannot message a reserved pair in its place. The fixture
dispatcher must reconcile outstanding deliveries and items, resolve
holds with the operator and explicitly release each team through
[CAM-01](campaigns.md#decide-and-release).

### Operations

| Operation | Evidence and audience |
|---|---|
| `parent` | Only the enrolled advisor can forward the signed objective and parent to the selected manager. |
| `exception` | The manager names the outstanding `item` and a `reason` of `decision`, `scope`, `authority` or `uncertain`. For an open queue decision awaiting the person, give `task` instead of `item` with `reason="decision"` or, for scope, `reason="scope"`. Only the advisor receives it. |
| `summary` | The manager sends recorded counts at a specific membership head to the advisor. In a commissioned queue only task attempts count. |
| `start` | The current manager names a signed task assigned to an exact reserved pair. Explicit approval covers the named task and goal even after a split or discovery. |
| `question` | After both read the assignment, name `item`, one `seat` and an informational `question`. Use `occurrence=2` to ask it a second time intentionally. |
| `follow-up` | The new queue item's `source` names an original editor's finding from a confirmed start. Only a missing entry or mismatch in an explicitly allowed area qualifies. Use a separate task ID and the same approved phase. |
| `revision` | Name `item` and the current negative `review`. A newer handoff invalidates that request. |
| `close` | Name `item` and `after={"local": review_id}`. The positive review must match the worker's latest handoff. A private acceptance for that exact item, revision, review and checks is required at offer and collection. Each member closes independently. |

To defer a `start` or `follow-up` until an earlier assignment in the
same campaign has been integrated privately, also pass
`after={"local": review_id}`. Both original members must have read
that assignment. The positive review is checked at drafting. A
current matching private acceptance is also required at delivery
and first read. Superseding it blocks outstanding notices.

The central advisor has no route to a campaign editor. Tell the advisor
about exceptions and send the summary while the campaign is active.
If the campaign is already held, paused or consolidating, preserve that
state and use personal review. Escalate changed authority, ambiguous
work or a missing source. There is no fallback to a different permission.

An exception reports a question. Neither a receipt nor a parent
message answers it. Leave the affected work pending for the person
to answer directly in the manager session. A change of scope needs
fresh approval. A future live route for returning decisions is open.
An unanswered report leaves the advisor available for further reports
from the same or another campaign. Each grant still limits exchanges.

If a private review changes after a close was requested, the old
notice can no longer be collected for the first time. A correction
needs another handoff, review and private acceptance. The new review
gets its own close. The old delivery remains visible in the history.

### Commissioned queue and local integration evidence

The basic comparison supplies queue records in the fixture vault.
With CAM-04, give `trial.admit` the required task `specs`. Use
`CampaignQueue.change` to assign work, then pass
`tasks[task]["held"]["work"]["item"]` from the inspection to the
dispatcher. Use the recorded finding ID as the reason for a discovery
and name the task that produced that finding.

Commissioning selects this path for the whole campaign. The dispatcher
reads the held work and checks its opening, version, membership and
reason. The opening may name a newer private base than the admission.
Later changes to the branch leave that assignment's base intact. The
reservation for the queue itself takes no work slot on the first team.
There is no fallback to the vault for a missing or stale assignment.

An unresolved decision prevents a new start or first read. A question
about an existing assignment and an exception can still reach their
recipients. Delivery uncertainty alone never means the task stopped.
When inputs change, ask the original pair about outstanding work and
report the exception. Reconcile before starting more work on that
assignment. An unassigned discovery awaiting a ruling can be reported
by task. The report identifies the pending decision and its source
event. Answering it invalidates an unread report.

Record the positive review and matching private acceptance before
closing. While the campaign is active, the queue can accept the task
before or after the close is delivered. A later close requires the
same accepted attempt, revision, checks and review still included
on the private branch. A different settlement does not qualify.
Both partners must record closure before their next start. Finish
all closes before the manager asks the queue to finish the campaign.

After CAM-05 starts and the grant is signed, the workshop dispatcher may call
`desk.receipts.connect(DISPATCHER, campaign)` before the first assignment.
This selects [recorded receipts](campaign-receipts.md) for delivery and activity.
CAM-05 records the
private acceptance. Both members close independently. In the standalone
dispatch fixture the queue observations remain separate inputs.

`desk.evidence.supply(campaign, item, kind, actor, **fields)` in the
[evidence fixture](../build/orchestration/campaigns/dispatch_campaign_evidence.py) returns a
journal ID. Use the assigned worker for `handoff` with a full `revision`,
the reviewer for `review` with `handoff` and Boolean `positive`, and the
fixture's `WRITER` for `local-acceptance` with `review` and a `checks`
digest. A `superseded` record names the `receipt` and `supersededBy`
revision. An original editor can record `closed` with `review` or a
`finding` with `area` and `issue`. These are synthetic facts. No writer,
merge or check is run by supplying them. An ordinary `after.landed`
condition still checks the canonical writer line only.

## Independent review

Compare the selected bytes against the signed permission, roster and
operator screen. Recreate the dispatcher over the same test journal
after a lost reply. Inspect both the logical batch and each command and
receipt. Change one owner, head, grant or local receipt between steps.
Check that the unchanged case succeeds. Compare ordinary delivery on
a separate, unreserved team. Also check refusal for an ordinary watcher,
a reallocated task, an exhausted budget and a global stop.

[Private declarations](../build/orchestration/campaigns/campaign-dispatch-events.toml) are
copied only by the CAM-01 fixture. The campaign service accepts only
that concrete journal. Its sender and recipient methods cannot connect
to client programs. A live design, registration, independent operating
review and any activation would require decisions outside this test.
