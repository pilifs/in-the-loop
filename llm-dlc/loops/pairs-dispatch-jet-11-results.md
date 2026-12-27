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
