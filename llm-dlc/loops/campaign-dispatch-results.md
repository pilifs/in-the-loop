# Campaign dispatch in a disposable journal

On 27 December 2026 the [CAM-02 comparison](../../factory/campaign-dispatch.md#exercise-two-managers-and-ordinary-delivery)
used two invented managers, four reserved pairs and a fifth ordinary pair.
The tests used a disposable Git repository, ITL journal, adjustable clock and
trial signer. A stopped recipient was represented by withholding collection.
No client was started or contacted.

## Observed results

Atlas used six decisions. They were a start, an exception, a question,
a derived follow-up, a close and a summary. Orchard used one start.
While the first reviewer's delivery was uncertain, Orchard's pair read
its start and the ordinary worker read and acknowledged its message.
The unanswered decision remained open. Reopening the dispatcher showed
one completed command and one unknown outcome. Withdrawal and explicit
replacement gave just the missing recipient a new ID, with one charge
for the original pair. After the reviewer closed independently, only the
worker received the close. Revoking Orchard left Atlas able to report.

Additional exercises used the same [fixture](../../build/orchestration/campaigns/dispatch_campaign_lab.py)
with one condition changed at a time.

| Condition | Observation |
|---|---|
| Ordinary draft prepared before reservation | The original ordinary issue path wrote one command in the disposable journal. Comparing the reservations in that transaction reduced this to zero. A disjoint ordinary message still passed. |
| Reassigned task, paused campaign, hold, replaced manager or revoked grant | The stale start could no longer be collected. A different campaign and ordinary traffic could proceed through a campaign-specific restriction. |
| Global stop and restart | All three routes stopped. The old grant stayed unusable. Fresh protections and a fresh signature allowed the unchanged manager to recover the missing seat. |
| Expiry with a pending, attempting, accepted or unknown delivery | A prior reader could confirm. The unread member needed withdrawal and a fresh approval. The old ID stayed unusable and the new one returned the original text. |
| Lost reply after issue, offer or acknowledgment | Reopening the dispatcher recovered the recorded effect once. In a race between first read and withdrawal, only one took effect. |
| Signing at the opening of an item | An exception originally cited three inputs where the journal kept two distinct records. That broke the next start. With one reference per record the exception and start succeeded. A fresh grant with identical scope also allowed the original finding to support a follow-up. |
| Work allowance of one and exchange allowance of one | A question exceeded the work limit after the start. One exception and a close still fit. A second exchange failed. |
| Discovery and revision | A finding in a signed area could supply the follow-up. An unrelated area failed. A negative review allowed a revision request until the next handoff. |
| Private acceptance and ordinary landing | Advancing the synthetic writer line alone left the follow-up waiting. Private acceptance alone let it proceed while the ordinary condition still waited. Supersession then prevented first read. |
| Parent exchange | Only the advisor could forward the parent. Exceptions and summaries returned only to the advisor. A watcher, an editor and a purported answer failed the route checks. |

The [focused checks](../../factory/test_campaign_dispatch.py) exercise the
decision rules and the ordinary issuance boundary. The
[operator approval](../../factory/campaign-dispatch.md#proposed-operator-approval)
and [independent review](../../factory/campaign-dispatch.md#independent-review)
are separate steps.

## Attribution in labels

Independent review found an apparent user approval in a task name.
At `609bd3933f25e961c2011501c43160262d57bf39`, the focused check
`Send.test_dispatch_labels_cannot_attribute_approval_to_the_user`
accepted a name containing that claim in five places. They were the
task on a discovery, a permitted task, an approved phase, a team and
a seat. The discovery carried a recomputed item digest. The ordinary
wording check already rejected that phrase in a goal.

After applying that check to identifiers, all five cases were refused
for their wording. The same permission with the original pair, task
and phase and a new discovery named `atlas/task/check-labels` still
passed. This is a synthetic check of the campaign displays. It does
not establish that a wording filter recognizes every possible claim.

## Exchange

Independent review of `609bd3933f25` found that one manager's unanswered
exception blocked another's summary. This and the following two cases
were reproduced at `ff24af665249` before correction. Atlas stopped after
issuing an exception. Orchard's exception failed because the advisor
already had an outstanding delivery. After separating reports from work
assigned to pairs, both managers could report. Replacing the first
unread exception used no additional allowance. A pending question at a
pair still blocked another question to its recipient.

## Correction

One close had an unknown outcome for the worker and a pending command
for the reviewer. The private writer superseded the acceptance, and a
new handoff, positive review and acceptance followed. The old close
correctly failed, but it blocked the new one. Even withdrawing both old
commands left a conflict on the original assignment's close slot.
With a slot per item and review, both variants delivered the new close
to each open member. Neither old command could be collected.

## Read

The journal recorded the worker's first read and the fixture discarded
the reply. The next call said the start was for reference only, before
the worker had seen the text. After correction, the current unconfirmed
read returned the original text with guidance to continue unfinished
work. The offer and one read were the only two receipts. Loss of
authority left a historical reread only.

## Confirmation

At `48e94ae272a4`, both recipients acknowledged a start before
doing the work. Reopening the dispatcher then produced the same
guidance as after settlement. The recipient could mistake a completed
delivery for finished work. The corrected reread distinguishes receipt
from completion. The original worker could check progress and continue
the current assignment. A second acknowledgment had no effect. Once
the dispatcher settled the item, the same ID showed historical text only.

## Renewal

At `0071b66c21b4` the manager could resume an assignment under a fresh
grant of the same scope. A worker who had already acknowledged it still
saw a historical start. This also occurred at `127514594f7f` with the
other member's notice offered but unread.

After the correction, the worker could continue with the original
text while the other member still could not collect the old notice.
The original grant had one message and the renewed grant had zero.
Revoking that grant or signing a different objective each prevented
continuation. The reader explained why.

## Queue

CAM-04 reached the writer line while CAM-02 was under review. With
the queue from `d9ccd8f26842`, dispatch at `e69cc0cf2c9c` tried to
read the manager's reason as a vault document. The first draft failed.
This was reproduced with the combined fixture and again with an
independently constructed held item at `f3937e29077e`.

With the corrected reader, both versions of the comparison counted
six Atlas decisions and one Orchard decision. The commissioned queue
also exercised a decision between offer and read. Both a first read
and the partner's pending offer stopped. A report and another pair's
start went through. After the decision, an unknown transport outcome
still allowed collection. An informational question remained available
on a blocked active assignment. Changing the input version prevented
either member from receiving a stale start.

A discovery from the first pair reached the second. A close waited
for the private acceptance stand-in. The next assignment used a new
branch tip. The focused checks retain the assigned base even after
the branch advances again.

## Counts

The following five findings were reproduced at `5d5967e0f31b` with
the commissioned queue from `d9ccd8f26842`. The initial commission
counted as one outstanding assignment. Filtering by the recorded
attempts produced zero before assignment, one after assignment and
zero outstanding after settlement.

## Named

After an uncertain discovery was resolved within scope, the operator
signed the named task. It could neither start nor use the discovery
route. The corrected start used the signed goal. The earlier permission
without that task still did not allow that start.

## Stale

An input change prevented a question to the original pair and a report
to the advisor. Both now work while the original attempt is held.
The change still stops new work and a withdrawn attempt is no longer
available for questions.

At `b7ef037dd193`, adding a prerequisite while the pair worked still
blocked the same contact. The queue listed both the missing task and
the stale attempt. With the corrected check the manager could ask
whether the pair had stopped and report the exception. A lost
reservation or withdrawal still prevented contact. An unrelated
pair's outstanding close also left this pair free to start.

## Pending

An uncertain discovery needed a ruling before assignment. The manager
had no item for reporting it. The report now names the task and the
pending decision. A ruling between offer and first read prevented
collection. A delay for the manager to resolve did not qualify.

## Closure

Queue acceptance made a previously issued close unreadable and allowed
the next start to overtake it. After correction a stopped member could
retrieve the offered close, and a new close could also be prepared
after acceptance. Different checks in the receipt prevented closure.
The next start for that pair waited through the first member's closure
and succeeded after the second.

## Limits

The basic comparison uses a queue stand-in. Both comparisons use
synthetic local writer receipts and stopped recipients. An actual
merge, canonical admission, live publication, installation and operating
approval are outside this comparison. The fixture uses conservative
per-grant limits and structured discoveries. A replacement manager
needs a new attempt and round. Whether to transfer an ongoing assignment
is an open queue decision.
