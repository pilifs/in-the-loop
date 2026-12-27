# Finishing a round after one member has closed

## The two orders

The first case had a handoff, review and landing in that order. The reviewer
then reported `working` with phase `closing`, then closed. The worker's
handoff was still current. The latest reviewer record before closure no
longer said `reviewed`. Both the signed list and the blanket release refused
the invented copy of this sequence. That refusal must remain.

The second case had a handoff, matching review and landing, then the worker
closed without an intervening status. The recorded question needed a running
pair. The actions log also mentions a refused close. The available request
files contain the question and no corresponding close. On a disposable
journal both kinds of close succeeded with those statuses.

## The redundant offer

On `9580aaa65675` the disposable journal showed two eligible seats for both
orders when the members kept their final reports. The blanket release even
reported the closed worker's queue notice as accepted. The standing route
showed both seats open for delivery. No real client was involved.

## Crossed offers

In a disposable exercise at `47b13563627e` a worker closed independently and
joined a new round after the client had accepted a close. The old delivery
could no longer be collected. The blanket window kept refusing the next
assignment as unconfirmed. In another exercise three independently closed
members stood idle for 30 minutes. The obsolete close offers counted as
misses and stopped unrelated work in both permission types.

The historical time and assignment guards on that implementation reproduced
the stale reservation on accepted, offered and attempting states and the
stop after three misses. On the corrected reader, an independent close
retires the unread close only. A read awaiting acknowledgment still counts.
An unknown outcome still stops delivery. With three such closes in a disposable
journal a fourth pair completed its deliveries after 30 idle minutes, once
through each permission type.

## Delivery checks

With the earlier delivery reader at `9580aaa65675`, the ticket guard returned
the closed recipient's ticket in both orders. With the change, a first offer
or collection checks both original owners, the exact assignments and the last
handoff and review through the moment of approval. A later report invalidates
the approval even when it names the same revision. A real close record is
the only allowed transition after a final report. An existing read stays
available under the original receipt rules.

In a disposable rehearsal the remaining seat could collect and acknowledge
its close. The closed seat had no eligible notice. Both members subsequently
received a separately authorized queue entry once. The same checks refused
a changed owner, a later round, an intervening blocker, expired permission,
the stop switch and the loss of the required revision from the writer line.

## Last check before the client starts

The isolated reviewer rehearsal at `47b13563627e` changed the seat while
the queue adapter rechecked the ticket. The client had not been called, yet
the outcome was recorded as unknown. In the first close revision an independent
close after reservation could also leave the attempt outstanding until the
ten-minute stop. Neither observation establishes that a client saw a notice.

The historical guard against the earlier queue and paste adapters failed at
both local checks. With the correction, all four refusals return an unexposed
reservation to pending. A timeout raised by the queue call still consumes
the attempt. With both permission types the isolated exercise closed a seat
in each of the two gaps. The client received zero calls for that seat, the
other member could still read, and a ten-minute clock advance found no stop.

## Two rounds in a disposable journal

The first round began under a signed list. A seven-minute advance of the
clock delayed review. A new reader in the same invented session collected
the original start again, simulating recovery after compaction. The advisor
scheduled the close with a landing condition. The reviewer independently
closed after the simulated landing. The worker alone received the notice.

A request without a qualifying source could not start the second round.
A separate structured start under a blanket window did so once. After
another delayed review and reader restart, release waited for the landing.
The worker closed first. One relay went to the reviewer, with no extra
notice on a second relay attempt. The reader showed only the fixed close.
The exercises used stand-ins for the clients and the writer line.

Two three-way races between a signed list, blanket window and personal
chat approval each produced one decision and one offer to the open seat.
An indivisible message with one superseded review remained unsigned. With
separate numbered messages in one group, the unaffected close was delivered.
The personal path still allowed a person to settle the round with the
superseded report.

## Existing approvals during an upgrade

An older blanket approval did not have the new cross-route reservation.
In a disposable journal the archive built from `47b13563627e` signed a
close. The reviewer closed independently. After upgrading, the worker
read and acknowledged that close. On `ed1171b724a9`, a separate standing
request still made a second queue call for that assignment. The signed
records themselves were intact.

The historical guard also allowed the second reservation on that revision.
The corrected code checks the original assignments' delivery history before
a first reservation. The repeated request stopped after one queue call. The
control changed the prior message to an unrelated assignment and still
allowed a close. Both archive versions recognized an existing read. Old
readers cannot enforce the reduced audience, so do not mix running versions.

## A relay result after closure

On `ed1171b724a9`, the independent disposable reviewer issued a relay,
closed the addressed member and then recorded acceptance. The second
destination lookup applied the first-offer check again and refused to
record the result. The attempt could then age into a false stop. A separate
exercise with the older blanket path showed a related refusal when both
members had closed before a queue or relay result was recorded.

The historical guards reproduced the address lookup failure on `ed1171b724a9`
and the first handoff `4a5f207fdcf5`. The both-closed blanket exercise
failed on both and on `47b13563627e`. The correction records an outcome
only for an existing queue or relay attempt. It cannot offer or read a
notice. The eight disposable cases covered one or both members closing after
a relay, both closing during a queue call, and a changed Claude destination
under each permission. A changed destination still recorded unknown.

## Personal approval and concurrent closure

The second handoff `914835eb18c5` refused an ordinary personal message
for two pairs when the first pair had already closed both seats. The second
pair could still receive it. A separate personal approval for a stranded
automatic close was refused as pending although nobody had seen an offer.
The earlier reviewer had resumed work after signing the automatic close.

## Moving an open seat

In the same handoff, synchronizing the remaining member's workspace changed
the partial-close notice to an unavailable state. Completion of the move
then repeated the previous advice to send a close. The assignment, handoff,
review, closure and landing had all stayed the same.

## A freshly signed list

The second handoff refused to schedule a close under a new signed list
when the previous list's notice had been accepted but never read. The
previous notice became unreadable on replacement, as the standing rules
require. No new request should reuse an uncertain outcome.

The original guard refused every fresh request on an accepted notice.
With a new signed list, the earlier notice remained unreadable, but the
new request delivered once. An actual read and an unknown client result
each prevented a second delivery.

## Checks after the second handoff

Both personal approval paths reached the still-active pair when the other
pair was finished. They also replaced the stuck automatic close while both
commands remained untouched. A real offer inserted between the state check
and the write defeated the takeover, leaving the personal draft unsigned.
The offered notice remained unique under both automatic paths.

Moving the active member and then completing the move produced no wake.
A later return to a previously reported reason stayed quiet as well.

## A withdrawn pair beside a completed pair

In the third review, a prior personal selection contained two closes.
One pair acknowledged. The advisor withdrew the other pair's untouched
section. A fresh close for that pair was refused even though its members
had never received an offer. The completed recipients of the other
section were being counted against the withdrawn pair.

## A close following the advisor notice

After the wait reported the remaining member, the advisor issued the close.
The next wait reported the same member again just to say that the close
had been recorded. This consumed a turn without any new task for the advisor.

## Follow-up controls

The two historical checks failed on `591d78e00749`. In the corrected exercise
a completion in an unrelated section did not prevent a separate request
for the withdrawn pair under chat, blanket or list authority. Taking over a
still-pending automatic message continued to require every command to be
untouched. On both automatic paths the wait remained quiet immediately after
the advisor sent a close it had just recommended.

## The second pair of an issued close

In the fourth review on `f8591d6f878f`, both pairs in an indivisible
message had a valid review and landing at approval. One pair read, closed,
and joined its next round. The remaining pair could no longer collect its
own approved close. Repeating a report or replacing a withdrawn section
also affected a different pair. The earlier reader at `47b13563627e` kept
delivery of the independent section available.

On the fourth handoff the collection guard raised the first pair's error.
The replacement guard refused the second pair because its neighbor had
acknowledged, and the warning lacked the affected section number.
After the repair all three checks passed. In a disposable journal the other
pair could collect after its neighbor joined a new round, repeated its
review, resumed work, withdrew its section or replaced its close. A
superseded review before the common decision still prevented issuance.

## Approving the whole group

On `f8591d6f878f`, a group contained two independent numbered closes
and a note for a third pair. The first pair finished or already had an
offer under a signed list. Chat and terminal approval of the group both
failed after selecting all three messages. The terminal even asked for
a signature before refusing. The selection check failed for both states.

In the corrected disposable exercise each route reported the first
number, pair and reason and signed just the other two messages. Both
independent queue notices went out. In the terminal the omitted number
was visible before the signature. Selecting it explicitly stopped the
approval before signing. The signature still covers entire messages.

## An expired unread close

On `f8591d6f878f`, the open member had an accepted but unread notice.
At its message deadline the old notice was refused and a fresh close
also failed on the earlier offer. The check reproduces that refusal at
the deadline even when the earlier grant had already ended.

In the corrected exercise a new close reached the open member once under
chat, terminal, standing and blanket approval at the earlier message's
deadline. A personal approval after an expired list notice worked too.
The original notice remained unreadable. The guard checks the earlier
command state at the write and refuses a still-live offer, an attempt
in progress, an unknown result, a read or an acknowledgment.
