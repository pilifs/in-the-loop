# Reading a Pairs receipt twice

26 December 2026. The cases use fictional seats, a simulated journal, fixed clocks
and no live clients. The comparison starts at `665fa90888f3`. The three new
[recovery checks](../../factory/test_dispatch_groups.py) failed there with the
original dispatcher. Each now passes with the same inputs.

## Explicit cancellation

Separate finding `esc-956a18a252e248199be0319b0f048106` on `665fa90888f3`.
A synthetic chat approval of `2-all` first showed one acknowledgment.
After reproducing the slot change made by cancellation, repeating the same
selector showed only `2-1 · cancelled`. Status by the original batch still
showed Birch-W as acknowledged and the message as cancelled. The queue saw
one call. Preparation had already lost the batch ID when formatting began.
This case is open. Keep the original batch ID to consult status.

## Repeating an approval

`Recovery.test_repeat_preserves_each_receipt_when_availability_changes` repeats
`2-all` in a simulated chat and `2-1` at a simulated terminal. Before correction,
expiry and pause hid an earlier read or acknowledgment. A new owner prompted a
new draft even for a confirmed seat. The corrected answer names the recipient,
keeps the receipt and shows current availability. A waiting neighbor gets no
credit. Across repeats there is one queue call in total and no extra write.

## Rereading a message

`Recovery.test_reread_shows_the_original_acknowledgment_time` uses a first read
at 00:02:30 UTC, an acknowledgment at 00:02:51 and recovery at 00:04:10.
The original command gave no hint. Both the text and JSON answers now show
00:02:51 UTC in the header and ask the recipient to check previous progress
before continuing. The original body remains identical. Repeating the
acknowledgment changes nothing. Another session and a read at expiry still fail.

## A workspace move

`Recovery.test_workspace_move_resumes_without_sender_action` first saw only
`moving` for a conditional notice. The same move without a landing condition
gave `stale`. A changed owner or another assignment could still show `moving`.
The status lookup now compares the binding before attributing the delay to a
move. The summary, overview and status explain that the running wait resumes
automatically. Collection remains blocked during the move. The same seat gets
one offer after the move and a replacement still needs a new draft.

Review of the draft found that a move after an attempt could obscure the client
result. `Recovery.test_move_after_an_attempt_preserves_the_client_result_or_paste`
failed for an acceptance, an uncertain result and an offered paste. The wait
now appears as the next step only for a pending notice. No client retry occurs.

## Other boundaries

`Recovery.test_retracted_landing_stops_collection_of_an_accepted_notice`
changes the Git ancestry answer after client acceptance. Collection and inbox
access stop until the revision returns. A change during merge lookup on a
reread also blocks display.

`WorkList.test_standing_and_chat_signatures_are_separate_for_the_same_key_and_bytes`
schedules a fictional question. OpenSSH signs the same bytes under the chat
namespace with the same disposable key. Both verifiers accept their own
signature and refuse the other.

Each of the seven [jet-7](pairs-dispatch-jet-7-results.md) guards also passed
against the implementation that introduced it. The first three changes to
assignment retirement, expired work and declaration checks are in `76fbcac54213`.
The other corrections are `fe4a5c83721f` for unread offers, `28f140cd7d74`
for unrelated writes, `42dc14f6b2cc` for relay reminders and `a9aedbcd56be`
for standing attribution.
