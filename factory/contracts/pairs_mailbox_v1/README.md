# Receiving ordinary Pairs messages

This is an offline contract for workers and reviewers. It adds no command,
consumer, installation, notification or permission. The [existing
procedures](../../pairs.md) still apply. A participant supplies only the
circumstance in the first table. Factory resolves the audience, sources,
ordering and continuation. It never asks for a sender, partner, subscription,
topic, delivery ID or message text to discover work.

The [reference comparison](../../../build/orchestration/pairs/rules/pair_mailbox.py) takes observations
from their owners. Its locators, cursors and evidence are internal. They
carry no body, permission, verdict or proof of receipt. A direct decision,
acknowledgment or recovery read still uses its own exact ID.

## Participant actions

| Circumstance supplied to `plan` | What the owners may do | What remains open |
| --- | --- | --- |
| `receive` | Inspect current state and checkpoint eligibility. Replay open offers through the local reader. The trusted reader can collect eligible signed instructions. | All held advice, decisions, acknowledgments and reviews |
| `wait` and 1 to 300 seconds | During an active watch, probe all sources for readiness with one monotonic deadline. Return on change, ownership loss, a new gap or timeout. | Everything. No boundary, body read, receipt, decision or acknowledgment |
| `checkpoint` and a stable request ID | At a real break call the recipient's `Pairs.check` once for this ID. Collect eligible checkpoint notes and all still-open offers. Collection of signed instructions remains separate. | Later notes and all individual obligations |
| `handoff` and ID | As above at a real phase or dependency break, also including eligible handoff advice. | Stop-only advice and all decisions |
| `stop` and ID | Include stop-only advice at the actual end of work. | Later arrivals still wait. Offering is not deciding. |
| `start` and ID | Same eligibility as stop only on a separately established, authorized return after stopping. | An interruption, timer, idle client or wait cannot establish that return. |

`returning` is a fact of the owning procedure. It is never a participant
override. Native `check` knows the point and cutoff but cannot establish
that a break was real. No such evidence means no start. An explicit receive
can collect open items again even when a watch already indicated them.
A positive `collect` in the plan describes which native reads are appropriate.
Only those native readers can decide whether a read succeeds.

## Source to outcome

The [peer events](../../../.itl/events/pairs.toml) and [dispatch
events](../../../.itl/events/pair-dispatch.toml) stay in ITL. The selected
binding includes repository, assignment and current owner plus generation.
Recheck forward and reverse session bindings, active assignment, location,
workspace and movement where required before disclosing or acting.
A replacement ends the old watch. A new holder resolves its own view.

| Category and authority | Audience and availability | Identity and version | Retrieval and evidence | Obligation, replacement and expiry |
| --- | --- | --- | --- | --- |
| Partner status from [Pairs](../../../build/orchestration/pairs/pairs.py) and [Q157](../../../build/orchestration/pairs/rules/review_continuity.py) | Opposite editor role in this team and round. A confirmed close can remain visible to the other open seat. | Assignment, owner and active generations, current progress and relevant stop or return | Report status and reference only. Use the existing guarded partner view for permitted report text. Observation writes nothing. | Coalesce obsolete status. A later report or owner change invalidates the earlier view. No time-based settlement. |
| Handoff and review from [coverage](../../../build/orchestration/pairs/rules/pairs.py) | Current worker and reviewers in that round. A reviewer sees their own match. The worker sees aggregate coverage. | Handoff event, exact phase, full base and candidate, review events, current owners and resumption barrier | Reuse [prepared facts](../../../build/orchestration/pairs/rules/pair_updates.py), `pairs.scope`, `pairs.evaluate` and the Q157 explanation. Only a native matching report covers a range. | Keep an uncovered handoff visible until covered, superseded or withdrawn by changed state. A review of a prior candidate cannot cover a new one. A match cannot approve or land anything. |
| Peer advice from `Pairs.earliest` and `PairAdvice` | Exact recipient assignment. Editors in one team and round, including two reviewers, default to checkpoint. A later point is respected. | Advice ID, sender and recipient assignments, topic selection generation, digest and optional revision | While held, only a checkpoint count and an opaque change token for eligible items. After release use `Pairs.inbox`. A `PairOffer` proves release, not that the person read the text. | Each offered ID needs a separate `PairDecision`. Replacement and withdrawal retire the old ID. Deferral settles it and holds a linked new ID. No clock expiry. |
| Cross-pair dependency advice from the same owner | A different editor pair may explicitly select handoff for a dependency. Otherwise stop. No checkpoint hint. | Same individual advice and selected topic identity | Same offer and inbox rules at a qualifying point. A peer's break cannot release it. | Same decisions and retirement. The body cannot promote itself to an earlier point. |
| Outside advice from the same owner | Other eligible senders, including advisors, only at stop or qualifying start | Same individual identity and generation | Same offer and inbox rules. A later held note reveals no text, identity, topic or sender in discovery. | Same decisions and retirement. A new assignment does not inherit another assignment's queue. |
| Ordinary signed instruction from [Deliveries](../../../build/orchestration/pairs/dispatch_delivery.py) | Exact approved section and original conversation. A notice can be lost. Only a currently valid ticket permits collection. | Delivery ID, immutable selected batch and manifest, native command and receipt state | The protected reader checks the ticket and presents the verified text itself. `read` records a read receipt, explicit `ack` records acknowledgment. No transport outcome is a read. | Include unread and read-but-unacknowledged IDs on receive. A reread can recover a lost reply. Acknowledged IDs leave discovery. Cancellation, expiry, withdrawal, changed selection or failed gates can prevent use. |
| Conditional signed instruction from [the landing check](../../../build/orchestration/pairs/dispatch_line.py) and Deliveries | Same audience, only after every required exact revision is on the same verified line and all other gates permit | Same delivery ID plus its signed conditions. The line observation is local to that check. | Check ancestry again at presentation and at each gated transition. Neither a peer statement nor a receipt about another revision qualifies. | Pending while unmet. A moved line may invalidate an earlier observation. The ordinary decision and expiry rules still apply. |

The current session on a replacement assignment cannot take a predecessor's
signed instruction. An existing read can be reread or acknowledged by
the original session after close only when the native `previous_reader`
checks still pass. Preserve that trusted recovery path separately even when
ordinary peer reception has ended. A closed seat never releases its partner's
inbox. A remaining editor still has its own check and close to perform.

Either partner's current stop or return is visible. A new boundary,
close, working or testing report clears a stop. A report also clears a
start. An earlier owner's declaration cannot describe the new owner.
A known solo seat with no current handoff can have complete evidence.
If a handoff needs a reviewer and none is active, report partial coverage.

## Observation, ordering and retry

1. Resolve the current participant before each observation and use. Select
   the team's indexed assignments for that round. Use scoped current values
   and event keys, the recipient's two consumers and the signed owner's
   indexed deliveries. No global desk, history or text scan. Do not return
   the full native objects to a client.
2. Gather four independent observations in `KINDS` order. The round supplies
   partner changes then current review coverage. The checkpoint source supplies
   one hint when eligible IDs exist. The advice source supplies one locator
   per selected open offer in native offer order. The dispatch source supplies
   eligible delivery locators in native newest-first order. The protected
   side alone derives them. Waiting never opens the private note store or
   presents an instruction. A copied heading is ordinary advice.
3. Keep the owner's evidence with each observation. Examples are the scoped
   journal cut plus writer facts, the selected held set, offer generations
   and trusted availability results. Ignore clock age and unrelated writes
   for change detection. A changed eligible set with the same count is a
   new hint. A ticket that was read but remains unacknowledged is a distinct
   state of the same obligation.
4. `page` takes one item from each nonempty source in turn. Its internal
   output limit is 16 by default, 1 to 64. Drain `more` before waiting.
   Reobserve on every page. Revalidate pending locators in place before new
   arrivals, discard superseded ones and use the newest state for the same
   slot. Open offers and deliveries with distinct IDs never collapse. Text
   may be grouped by the native reader only if every ID remains actionable.
5. The cursor is transient comparison state for this observation sequence
   and binding. It holds visible metadata only. It is neither a new queue
   nor a common watermark. A fresh receive starts over from the owners.
   Interrupted reads retain the native obligations. A stale binding or
   changed generation ends continuation without items. Re-resolve before
   trying again. A recorded read can precede a lost response.
6. A watch uses its own last comparison, including outstanding work already
   signaled. The first observation can return existing work once. If unchanged,
   `watch` sleeps between probes and returns `changed=False` at the deadline.
   Observe each source within the remaining time. Missed deadlines count as
   unavailable evidence. No background wake of a stopped participant.
7. Every source reports `complete`, `partial` or `unavailable`. Preserve each
   status and opaque evidence independently. A missing source is unavailable.
   Report useful partial results without presenting uncertain locators.
   `empty` requires complete evidence and no visible item. An unchanged watch,
   a failed lookup and ownership loss are distinct from verified empty.
   Never infer a decision, read or expiry from disappearance. A source unable
   to complete its scoped read must keep its own continuation and report a
   gap until it finishes. A gap and its recovery each wake once.

A native boundary ID is derived from assignment and stable request ID.
Use a fresh ID per real break and the identical point and ID on retry.
Keep the original sequence cutoff. Only earlier, still-selected items at
or before the permitted point can move. Each eligible offer settles that
held copy in the same native request. Retry can finish the same batch and
replay still-open offers. New arrivals wait for another boundary.
Missing private bytes leave the offer undecided. No advice decision changes
a signed delivery, and acknowledging a message cannot discharge a review.

## Comparisons for B, C and D

The [invented examples](examples.json) use aliases, never real content or
credentials. The [executable comparison](../../test_pair_mailbox.py)
resolves IDs from the disposable journal. Compare the traces in order.
Use these quick commands from the repository root with the approved timing
history in an isolated cache. Inspect the preview before running.

```sh
python3 lib/tools/test_costs.py run --dry-run factory/test_pair_mailbox.py
python3 lib/tools/test_costs.py run factory/test_pair_mailbox.py
python3 lib/tools/replay.py run pair-mailbox
```

- **B, peer receive.** `people` gives role, team and round. `notes` gives
  sender, recipient, topic, body alias and requested earliest point. Post
  first, second, dependency and outside in that order. Each `peer` row gives
  action, retry ID, expected hint count, ordered open advice IDs and the
  recipient's writes. Late and replacement occur before that row's probe.
  `start` gives point, ID and offers. Post returned after stop and retry the
  same stop before a qualifying start. In `coverage`, compare history label,
  native match state and current handoff ID using the Q157 fixture. The
  recheck changes the candidate, then the reviewer catches up. Closing the
  worker without closing its reviewer remains a separate case.
- **C, trusted dispatch.** Use a fresh history with first and outside for
  Maple-R, plus one signed section for Maple-R after one disposable commit.
  No notice is sent. In `mixed` compare action, hint count, open advice IDs,
  available delivery states and new recipient events. Advance the disposable
  line, move it back, then advance it again. Interrupt the read after the
  native receipt and recover via the same trusted reader. Check the selected
  state and receipt identity as well as the event kind. Test the old and
  replacement owner separately. Each `ownership` row gives the recipient's
  offers and eligible delivery IDs after owner replacement. A null means
  access was refused. The current session can still see the assignment's
  offer. Neither session can collect the earlier unread instruction.
  Consume only the literal example data in
  protected tests. Never import checkout code into the installed reader.
- **D, integration.** Use both traces on one disposable journal. Also compare
  `availability` rows of dispatch status, combined coverage and wake decision.
  `pages` interleaves a partner, hint, offers a/b and deliveries d/e/f.
  p2 and ready are updates of the partner and hint. Replace the first
  observation with next on subsequent pages. The old offer a disappears.
  The [replay](../../../replays/pair-mailbox/made-up-interleaved.json)
  independently fixes the expected positions during replacement and outage.

### Differences to preserve

The named peer watch can repeatedly return a held hint. The composed watch
coalesces an unchanged hint without releasing it. A native timed Codex
dispatch wait omits read deliveries. A zero-second inbox includes them for
recovery. Use the latter for discovery and suppress repeat signals only
inside the active watch. A failed ticket may be omitted by the native inbox.
An empty ID list alone cannot prove why it was omitted. Known source
failures must stay visible as gaps. Never expose hidden IDs to explain them.

No live trial, installation, change to client rules, authority or activation
is covered. B and C still own actual lookups, failure classification, timing
and revalidation. D still owes an end-to-end round and a separate adoption
decision. Keep direct tools for recovery.
