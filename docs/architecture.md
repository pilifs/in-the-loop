# Design principles

## Replay can explain a decision without making it again

A partition has one ordered history. The [engine](../core/engine/src/lib.rs) applies the same rule to live
inputs and recorded inputs. A rule describes work as data. If replay could dispatch it, inspecting yesterday’s
decision could run a second job today. A comparison can tell us how the request would differ given the
same observations. It cannot tell us what a worker would have returned to that new request.

The [factory](../llm-dlc/specification.md#local-commit-writer) supplies its own policy about who can authorize
a change and which effects may follow a recorded decision. An acknowledgement can be lost after the sink
accepted the work. Reconcile the recorded attempt with the sink before retrying. Otherwise a restart
could spend the same authorization twice.

## Check authority where the action takes effect

An observation can explain why work is due. A [proposal](../llm-dlc/specification.md#local-commit-writer)
can describe exactly what to change. Neither grants permission to change it.
The owner of the affected state must check the selected inputs and current authority together.
A worker can lose ownership while computing an answer. Accepting that late answer without
checking its generation can overwrite a successor’s decision even when both results are valid.

For [run landings](../factory/landing/landing.py), only the canonical writer can admit a revision.
A missing writer stops the request. Merging directly into the shared checkout would bypass the
ownership check and could mix another session’s edits into the result.

The [deprecation check](../factory/deprecation.md) compares direct uses in that final candidate
with those on the admitted line. An older workspace can still contain a caller another change
removed. Counting against the workspace alone would let that caller return. The writer applies
both editions of each rule so a policy change cannot grant its own new dependency.

In the [planning intake rehearsal](../factory/planning-selection.md), identical
files can have different histories. A desk can copy a ready edition without the
operator ever selecting it. Only the committed, purpose-bound selection can lead
to a queue reservation. A later dispatch approval cannot supply that evidence.
Rechecking the accepted generation at use keeps an amended or withdrawn
edition from authorizing a stale proposal.

The [joint dispatch rehearsal](../factory/planning-dispatch.md) makes the source
and the permission to send separate checks. Each instruction is reconstructed
from the verified scope. A choice of approval channel cannot add an objective.
An earlier read remains evidence of delivery, while a pending offer and a new
round still need current authority. A private note or enrollment alone cannot
supply a start in this rehearsal.

A [standing Pairs list](../factory/pairs.md#sign-a-standing-work-list) separates choosing
work from scheduling it. The operator signs the pages and eligible sessions. The advisor
can select a listed assignment, close a reviewed and landed round or ask a status question.
A new report can change the timing. It cannot add work. The sender checks the permission
at delivery, and the reader reconstructs the approved fields. Otherwise changing a report
or moving a seat could silently expand the operator's decision.

A [Pairs compact request](../factory/pairs.md#compact-an-idle-conversation)
controls a running client. Ordinary message authority covers text alone.
The operator confirms an idle prompt and dispatch rechecks the session
before acting. A window number can be reused and even an unchanged client
can switch conversations. Sending Enter without checking the displayed
command could submit someone else's draft. Submission gives no evidence
of compaction completing or of a work boundary. A shared daemon can
report an idle thread even while a queued notice waits. Both the
thread and its input queue must be clear.

A [Pairs settings message](../factory/pairs.md#review-client-settings-before-a-workstream)
binds the proposed values to the operator's signature and the current
seat. Free text cannot select a client command. Changing the model's
auto-compact window may affect later conversations, so the review names
that consequence. Dispatch spends the approval before sending input.
A crash after a partial update leaves the result uncertain and cannot
cause the first command to run again. Separate journal kinds keep a
settings proposal out of ordinary message selection and delivery.
The journal head checked at approval must still be current at the write,
including after a pause during signing.

A [watcher merge request](../factory/mailbox.md#watcher-merge-requests)
is a view of two current editor reports. A completed review can still have
blockers. Automatic admission requires explicit reviewer clearance for the
particular handoff under the operator's current watcher setting. The writer
checks this again before admission. It can replay the cleared work on a newer
line only when the individual copies agree with the clean combined tree.
The original stays pinned in the private request. The accepted writer
descriptor binds it to the admitted head. A matching tree or title alone
cannot satisfy a waiting delivery or release a workspace. A recorded attempt
with no confirmed result requires reconciliation.

In a [blanket window](../factory/pairs.md#use-a-time-limited-blanket-approval),
the operator authorizes a range of work. The advisor writes the message.
The recipient must know whose words these are, especially when recovering
after a context change. The signed snapshot fixes the opening list, audience, writer
line and journal position. New evidence needs a verifiable chain to an
authorized start. Checking a reference only when drafting could send obsolete
work when a delayed landing fixes its own defect. A landing hold belongs to
the particular blanket start and survives the window that created it.

An [unattended window](../factory/pairs.md#run-a-signed-list-unattended)
explicitly delegates routine choices on one signed list. A draft can send
immediately. A later instruction must trace to both original readers of a
start in that window. A different list, assignment, report or expired
window can invalidate an unread choice even after the client accepted
its notice. The operator retains product direction, permissions and holds.
The advisor and editors must compare the meaning of a proposal to the
signed work pages. A reference proves the source but cannot prove that
a proposed correction belongs there. Parked items carry reasons and
cannot become personal approvals under the same draft.

In the [queue rehearsal](../factory/queue-assign.md) the operator can expressly
allow later selections at opening. Each addition needs its own attended signature
over the editions and the same window. The desk can choose a pair and time only
after checking acceptance. A timer can repeat a paste, so a prompt cannot stand
for the operator. A one-time personal selection requires an unused window slot
in the activation. Otherwise a refused window could turn into fresh authority.
All routes share one issue record per Q. A lost reply must recover that record
before another start is considered. New use checks the current terms even when
a recipient has already read the message.

The [timing of interactive review](../factory/pairs.md#defer-interactive-decisions-for-one-window)
belongs to one signed window. The advisor may describe a question without
deciding it. Only the report or frozen selection identifies the affected
work. A history of notes can survive the window, but the preference to
wait cannot. Letting a note count as an answer could silently create
permission while the person is away.

An unsigned assignment may outlast a pair's current round. A later personal
approval can name the same recipients in their new round. It must bind the
current assignments and recheck them before recording the decision. Otherwise
the approval could be consumed by an unreachable delivery. An earlier
signature never follows the pair, and closes and answers stay with their round.

A [Pairs close](../factory/pairs.md#finish-a-round-when-one-member-has-closed)
keeps the two original assignments in the signed selection. The delivery
check excludes members who have already closed. A close proves only
that the member finished, so a later non-final report cannot stand in for
a review. One reservation per assignment across approval routes prevents
two competing requests from both sending a close. A shared message must
pass as a whole before approval. Rechecking unrelated sections at collection
could strand a pair just because its neighbor finished first. Only a proven refusal
before a notice leaves the process may return a delivery attempt to pending.

## Identify the evidence before interpreting it

A path can change contents. Identical bytes can appear in several attempts.
Pin the inputs and the occurrence that connects them to an outcome.
Order matters when two classpath entries supply the same class, or when a worker sees only a prefix of a journal.
A missing link in the [run history](../loops/README.md#review-a-run) leaves attribution open.
It cannot establish that no work happened.

[Commit reports](../core/engine/cli/README.md#pin-and-replay-a-commit-report) pin each journal independently.
A shared request can arrive before the tool start that explains it. Substituting the latest contents of one
source during replay could turn a pending observation into a confirmed call, or revive a withdrawn assertion.
Check the recorded boundaries and current withdrawals before reproducing an answer.

A [Git commit observation](../core/engine/cli/README.md#trace-an-ordinary-git-commit) needs the exact
object from the same operation. HEAD may already have moved when a hook reads it. Rewrites
can preserve the complete tree while changing the parents or the range reviewed. Follow a
recorded predecessor to inspect earlier work. Keep authorship and reviews on the objects
their own evidence identifies.

A [declared worker stream](../core/engine/cli/README.md#trace-an-opencode-or-pi-action)
can be replayed against a different launch. To identify a producer, require the
same invocation, the host's checked attempt and checkpoint, an exact linked
tool pair and the action's independent receipt. Missing evidence leaves the
link open even when two export summaries agree.

A [trimmed proof export](../jobs/storage.md#moving-trimmed-folders) records where its files belonged.
A copy changes directory identities. Only a verified volume switch can bind that original record to
the new directory. Trusting a path alone could restore files into a different attempt.
The note names the exact source even across a replacement of unpublished history. Published history and
verified daily backups provide off-machine recovery. An operator can separately accept
[recovery on the proof volume](../jobs/storage.md#recover-an-unlanded-source-locally) for unpublished work.
That copy must restore the exact source in isolation before trimming. It omits ancestor history and stays
outside all transfer paths. Otherwise private history could travel with a job, or a missing local object
could go unnoticed until restore. Losing the volume can lose both the export and its local recovery copy.

## A result answers the question that was checked

State the claim, domain, observations and independent controls before judging an answer.
A passing process can run no tests. A checker can establish a property of the wrong harness.
[Qualification](../examples/tools/targets/qualification.py) connects the evidence back to the registered question.
Keep the bounds, assumptions and unresolved cases with the verdict. A single JVM history can disprove
a universal claim. A successful history alone establishes only that observation.

## Custody and disclosure are separate decisions

Retain the [original evidence](../llm-dlc/specification.md#original-outputs) so a result can be audited.
Permission to keep it or inspect a derived fact says nothing about who may read the original.
A public view has its own selection and disclosure rules. In the
[protected rehearsal](../llm-dlc/publication-guard.md), private work can continue while public delivery
is paused. Falling back to the private line would expose precisely the records the selection withheld.

An [unpublished replacement](../llm-dlc/specification.md#isolate-a-kept-collection-before-a-checkpoint)
keeps the original receipts locally and records which revisions took their place. A clean merge
tree can still expose a private parent. Check ancestry at admission and keep the barrier in force
across restarts, including for tools too old to recognize the replacement.
