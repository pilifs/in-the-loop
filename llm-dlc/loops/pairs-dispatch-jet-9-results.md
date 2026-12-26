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
a manual paste. Each eligible ID still needs a separate verified read and
acknowledgment. A pending landing does not release the wait.

A disposable bundle and journal accepted one waiting process and rejected
a second. The advisor saw no paste for the offered message until the wait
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
