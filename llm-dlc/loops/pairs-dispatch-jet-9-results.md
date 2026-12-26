# Collecting a Pairs message in Antigravity

## Receipts after cancellation

On `c9578153c6a1` the repeated group approval in
`Recovery.test_cancelled_selector_shows_receipts_without_recovering_the_batch`
showed only `2-1 · cancelled`. The original batch had a read receipt.
The corrected chat and terminal answers name the reader, distinguish a read
from an acknowledgment and keep the cancellation visible. Neither path
calls the transport or writes to the journal. A cancellation before approval
and an ambiguous history both give only the cancellation.

A second check used a disposable journal, two fictional recipients and a
throwaway signer. Birch-W read and acknowledged the message. Birch-R never
read it. After cancellation the original group selector showed both seats
as cancelled and only Birch-W as acknowledged. The journal head was unchanged
and neither seat could read the message.

## Collecting a notice

One Antigravity conversation holds an exclusive file lock while waiting in
the background. The file may outlive the command. Only the held lock suppresses
the manual line in the overview. Each eligible ID still needs a separate verified read and
acknowledgment. A pending landing does not release the wait.

A disposable bundle and journal accepted one waiting process and rejected
a second. The advisor saw no paste for the approved message until the wait
ended. The fallback remained visible after reading and disappeared on
acknowledgment. Killing a waiting process restored manual delivery. A separate
wait survived closure of the recipient's round, with one collection by the
same owner. These were isolated processes with fictional client identities.

## Client usage

A fresh Antigravity 1.6.4 streaming client in a disposable folder ran one
wait, collected the signed leaf album exercise and answered it without
a paste or a model status check. The trial used its own journal and signer.
The command ended about five seconds after approval. The journal showed
one read and one acknowledgment.

| Step | Input | Output | Cache reads |
|---|---:|---:|---:|
| Initial prompt and wait invocation | 12,407 | 452 | 0 |
| Step reporting the wait result | 2,887 | 49 | 10,112 |
| Read, acknowledgment and answer | 7,768 | 1,053 | 34,583 |

The client counted 24,616 input and output tokens in one turn and separately
reported 44,695 cache reads. Thinking is included in output. The initial
prompt includes session setup. The actual cost in a long interactive session
can differ. Local polling makes no model requests.

## The collecting window

On the first handoff, `92702c0733c6`, a recipient wait that ended just
before the advisor checked the seat could trigger a redundant request to
paste. The reviewer observed it in five of six simulated landings and one
of twelve ordinary approvals. A real client took 31 seconds from approval
to writing the answer in a disposable trial.

The guard now keeps the same signed message pending at 299 seconds, with
the manual line visible in the overview. At 300 seconds the advisor offers
the line once. In the corrected trial there were no premature prompts in
the six landings or twelve ordinary approvals.

## A wait without a reader

On the same handoff the opposite order consumed a paste without showing it.
If the advisor observed the wait before it ended, the command became
`offered`. The landing wait then dropped the seat from its pending results.
The manual fallback in the overview still worked.

The new guard first failed because the advisor ended its wait after consuming
the invisible offer. It now observes no write while the recipient is waiting.
After interruption, the first advisor pass offers a paste and the second
pass makes no new offer.

## Replacement during a wait

The reviewer replaced the rehearsal executable while the first handoff
was waiting. At the next delivery the ZIP reader reported a bad local file
header. The old import table referred to different positions in the new file.

The quick guard now compares the entry's imports with the contents of a
fresh bundle before its handler starts. The first revision missed modules.
In a separate trial the same files were written in reverse ZIP order. A
wait already in progress on the old implementation failed with the reported
header error. With the correction the wait returned the newly approved ID
and the recipient could read and acknowledge it.

## Review before integration

The three review cases above were recorded against the first handoff
`92702c0733c6`. It was still outside the writer line on 26 December 2026
at 20:10 UTC. Each quick guard failed on that revision before the repair.

The corrected recipient records the wake-up time in its private lock file
before releasing the lock. A new wait clears the time. The automatic offer
stays pending while the command runs and for up to five minutes after it
returns a message. The overview shows the manual fallback as soon as the
command ends. An interrupted wait leaves no new wake-up time. An empty
eight-hour timeout requests one replacement wait.

In a disposable journal the first wait ended with one ID and another approval
followed three seconds later on the simulated clock. At 200 seconds neither
had triggered an automatic paste. Both fallbacks were available to the original
advisor alone. One message was cancelled. At 330 seconds the advisor saw one
automatic paste for the remaining notice and no repeat. The quick checks use
299 and 300 seconds and the reverse order, where the advisor sees the running
wait before the client receives an ID.

A simulated 90-second journal outage delayed delivery without ending the
original wait. A
failed timestamp write and a short write both left the returned ID
available. Neither the time nor the lock can substitute for a receipt.

## Replacement of a session during a round

Open observation `esc-88d71a394af94359826edaf4a5730518`. On `c9578153c6a1` the reviewer
used the real replacement operation in a disposable journal for a fictional
Codex worker and an Antigravity reviewer. A fresh group could no longer
target the replaced seat. Reporting progress did not restore access.
After closure the dispatcher could not verify the close. Joining a new round
restored normal delivery, so the affected seat needed the next start directly.

The assignment ID uses the seat, team and round. These stay the same during
replacement. The assignment still names its first actor while the current
owner and a later close identify the replacement. The dispatcher refused
delivery. The trial saw no message reach an unintended window.
This round leaves those checks unchanged.
