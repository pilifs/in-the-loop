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
