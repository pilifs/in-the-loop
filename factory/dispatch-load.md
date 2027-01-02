# Concurrent signed reads

## Observations

On `9fdd3d0d358cd3cf636820b50804c2af17783dc5` one disposable recipient
read succeeded in 412 ms. Only five out of twelve simultaneous recipients
succeeded on their first command. All seven others remained pending. A
repeat with counters inside the same isolated bundle showed 45 refusals
for a moved journal head across 50 write attempts. The burst ended in
1.35 seconds. No Git call timed out. The same failure can explain a
reported burst, though there is no evidence identifying the cause of
any particular live incident.

A pending blanket or standing delivery can use its first read as its
first offer. The writer must still see exactly the head at which the
reader checked the gates. A sibling can advance that head by recording
its own receipt. Recipients retried immediately, often in step, so one
receipt per attempt could use up the five attempts before everyone got
a turn. This differs from a [previously offered
notice](../llm-dlc/loops/pairs-dispatch-jet-7-results.md#unrelated-journal-writes).

Separately, substituting a six-second sleep for the Git ancestry probe
triggered the real five-second timeout. The old reader reported that it
was waiting for a landing even though the revision was present. No
receipt appeared. A fresh process read the original delivery successfully.
The timeout explains that misleading diagnostic. It was injected separately
from the measured workload.

## Trial

Six invented pairs received six signed queue starts in one throwaway
window. Each side had its own delivery. Every timed participant invoked
a fresh process with the executable built from the dispatcher bundle,
a local journal, a private vault, disposable signing material and no
client calls. The timing probe loaded only the isolated archive and
standard library, counted operations and discarded text after checking
the intended session, delivery and attribution. No body was logged.
Sample times include process startup. Each experiment had a 60-second
limit, 1 GiB and no swap. Each row is one observation.

For 60 and 999 entries, the same six starts shared their window with
54 or 993 synthetic cancelled decisions in the real index. These used
the 60 or 1,000 message cap and contributed no live recipients.
This measures the history scan and pagination. It does not measure
signing, holding or delivering a thousand genuine messages. The full
experiment with that many real starts was outside this trial.

## Results

Widths are simultaneous readers. The twelve-reader start used six
messages to pairs. The four-reader 60-entry and twelve-reader 999-entry
cases used `read --next`. Others used `read ID`. The harness started
all readers together. For the multi-reader direct runs it also aligned
their first attempted writes. The comparison starts with the original
reproduction above. The synchronized twelve-reader direct check was
repeated on the integrated Q201 base `f40c9c8f4ad1`. The final column
uses the change on that base. These single samples do not predict
production latency.

| Entries | Readers | First commands successful before | After | After, ms to last reply | After, refused writes |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 6 | 1 | 1 | 1 | 399 | 0 |
| 6 | 4 | 4 | 4 | 832 | 3 |
| 6 | 12 | 5 | 12 | 1,767 | 11 |
| 60 | 1 | 1 | 1 | 395 | 0 |
| 60 | 4 | 4 | 4 | 901 | 3 |
| 60 | 12 | 5 | 12 | 1,804 | 11 |
| 999 | 1 | 1 | 1 | 596 | 0 |
| 999 | 4 | 4 | 4 | 1,368 | 3 |
| 999 | 12 | 5 | 12 | 4,206 | 11 |

In the aligned twelve-reader check on the Q201 base, journal calls
fell from 1,512 to 702, ticket and history checks from 50 to 23 each,
signature checks from 150 to 69 and Git probes from 330 to 210.
In the revised 999-entry mailbox burst, 35 history scans took 7.43
seconds summed over concurrent processes, including journal lookups.
These stage times overlap. The wall clock was 4.21 seconds.

The separate [Q201 fixture](../build/orchestration/pairs/queue_example.py) used its actual
queue selection and charge checks, with the twelve reads started together.
The first burst went from five successes in 12.02 seconds to twelve in
16.36 seconds. Both runs verified twelve original receipts after any
needed recovery and reopened at 50 slots remaining. This is a tradeoff
between finishing the burst quickly and finishing every first read.

On the revised reader the six real holds took 393 ms. With a single
window without holds, the 60 and 999 entry inquiries took 331 and 328 ms.
Q201 already verifies the common grant once per sweep. The earlier
999-entry measurement took 13.43 seconds with 999 grant checks. This
change leaves that code alone. A zero-second conditional recipient wait
took 256 ms with six entries and 346 ms with 999. The sender's six-entry
landing wait took 1.90 seconds with 610 journal calls. With a matching
handoff, review and landing, a later close took 386 ms by ID and 691 ms
by mailbox for the two sides. It left separate read and acknowledgment
receipts for the start and the close.

## Bounds and recovery

Only a read refused because the head moved takes the advisory lock
on the private vault directory. The first attempt, notices, inbox
probes, acknowledgments and background waits remain independent.
The reader waits up to 20 seconds for the lock and checks everything
again from the original ID while holding it. The wait allowance covers
contention, not the duration of native checks. Five total attempts
remain the limit. Writers outside that directory can still win. There
is no fairness guarantee. A busy or unavailable result requires a fresh
check through the same trusted reader. Never send a replacement to
resolve a missing reply.

The [focused checks](test_dispatch_load.py) use independent descriptors,
a competing write and controlled Git results. On the original reader,
the competitor could interrupt all five attempts. After the correction
the second attempt observed fresh evidence and wrote once. Five
unrelated writes still exhausted the limit without a receipt.
The delayed Git probe, a missing ref and an ordinary negative ancestry
answer all left the command pending. Only the last meant waiting for a
landing. A stable positive answer allowed the original read.

In separate controlled trials a grant replacement, a line change and
expiry between attempts all prevented the read. Losing a reply after
the write, restarting and racing four rereads and acknowledgments left
one read and one acknowledgment for the original actor and delivery.
The other seat could not collect it. No client, production journal,
operator credential or live installation participated.

For a [repeatable upgrade check](../llm-dlc/loops/pairs-adoption-results.md#simultaneous-collections),
use the disposable `burst` comparison. It verifies receipt identities, recovery and landing holds
on both editions of the fixed approvals. Use the earlier measurements above for their own versions only.

## Status and landing waits

Review of `3e6901ba644bbfb7628c6ac7f20eb3720c829514` before integration found
that a missing remote ref could stop a history display and a delayed
probe could interrupt status or drop a batch from the landing wait.
The strict diagnostic now applies at the verification gate. Advisory
callers still treat an uncertain landing as pending.

With the same simulated timeout, the earlier status check raised an
exception. The corrected bundle showed both seats awaiting landing
and asked for another wait. The original read refused with zero
receipts, then succeeded once Git responded. The history check also
retained an unconfirmed result with a missing remote tracking ref.
