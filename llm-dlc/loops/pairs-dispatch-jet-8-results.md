# Dispatcher guard evidence

The [jet-6 review](pairs-dispatch-jet-6-results.md#review-of-the-first-handoff)
reported faults in numbered approvals and conditional delivery. This check compared
each guard with the recorded faulty implementation and the proposed correction.
The five original selectors already distinguished those revisions. The new checks
isolate which seat, page or transition produced the result.

## Method

On 26 December 2026, the bounded experiment runner extracted the dispatcher and
its Python dependencies from each Git tree into a separate temporary folder.
Only the test file came from the current workspace. Each process used an isolated
interpreter, an empty home and a local temporary directory. The selected unit
tests could neither launch a child process nor connect to a network. They used
invented data. No terminal, installed reader, live session or human signer took
part. The base `c966bda8cd6c` passed all six selectors.

Each row below names a test in `factory/test_dispatch_groups.py` except
`Conditions`, which is in `factory/test_dispatch_landings.py`. Times are one
observation in milliseconds for the strengthened cases, excluding extraction
and imports. The number of calls, outcomes and writes establish the result.

| Selector | Failing revision | Passing revision | Fail ms | Pass ms |
|---|---|---|---:|---:|
| `Review.test_page_references` | `d018adb49f56` | `7640952713a8` | 109.18 | 82.99 |
| `Review.test_receipt_guidance` | `d018adb49f56` | `7640952713a8` | 1.88 | 4.85 |
| `Review.test_stable_wait` | `d018adb49f56` | `7640952713a8` | 7.28 | 20.94 |
| `Review.test_queued_show` | `7640952713a8` | `153e5904fbbf` | 7.07 | 5.54 |
| `Conditions.test_chat_expiry_only_stops_unsent_notices` | `1a8e18febe0b` | `de5d89c369d9` | 2.92 | 1.57 |
| `Recovery.test_recovery_collects_one_notice_through_the_inbox_after_chat_expiry` | `1a8e18febe0b` | `de5d89c369d9` | 6.97 | 6.27 |

### Page references

`Review.test_page_references` first raised an error for a missing output.
Separating the inputs also exposed rejection of an oversized file and a directory
prefix invented for an uncopied relative name. The correction leaves these
references without a digest. A small valid neighbor kept its original bytes.
The guard also checks an outside file, parent traversal, direct and intermediate
links, and invalid UTF-8, all within a temporary fixture.

### Seat-specific receipts

`Review.test_receipt_guidance` originally stopped at a missing relay label.
The stronger check found a stale seat with no reason and a closed permission
without a seat-specific line. The corrected answer explains the affected seats
and names the next action. An open acceptance and an outstanding relay have
distinct labels. Only an offered paste shows a paste line. A read and an
acknowledgment each have their own summary. See [the open case](#repeating-an-approval)
for the limit of this claim.

### Partial approval

`Review.test_stable_wait` observed four status lookups for two decisions
on the original program. The corrected program looks up each once before the
refresh deadline. With a second fake clock schedule, it skips the old decision
at 59 seconds and checks it again at 60. In both schedules it wakes for the
newly approved relay and identifies the right batch. No real delay is required.

### Display expansion

`Review.test_queued_show` reached no display handler on `d018adb49f56` or on
`7640952713a8`. The latter fixed the three preceding cases. Its child
`153e5904fbbf` handled the simulated expansion once with the selected group
and session. Approval was never called. Actual input queuing remains the
[separate jet-6 client observation](pairs-dispatch-jet-6-results.md#display-while-busy).

### Conditional receipts

`Conditions.test_chat_expiry_only_stops_unsent_notices` reproduced the rejection
of the first read after acceptance at the chat deadline. The corrected transition
records the right delivery, recipient and state for both the read and acknowledgment.
At the same instant a pending offer and an attempt in progress were refused before
writing anything.

### Recovery through the inbox

`Recovery.test_recovery_collects_one_notice_through_the_inbox_after_chat_expiry`
independently reached the same refusal through the reader. The fixture supplies an
approved manifest, a landed condition, roster and journal observations. The real
recovery, ticket, status, inbox and receipt code processes them. On the correction,
a mock queue accepted at time 150. The owner first collected at 250 after permission
expiry at 200. A premature acknowledgment, another session and collection at the
message deadline of 300 were rejected. A late client reply preserved the read.

The inbox-driven recipient performed its mock task once despite a repeated
recovery with the original ready row. There was one queue call and one sequence
of attempt, acceptance, read and confirmation. A direct reread remained possible.
This fixture cannot establish how an agent acts on a pasted duplicate.

Three additional recovery checks exercise a closed permission before delivery,
a client timeout and an existing attempt or repeated journal reply. They pass
on both sides of the historical read correction. They are controls for separate
cases and provide no evidence that they would detect the original read fault.

## Observations left for product decisions

### Repeating an approval

The writer line included `c966bda8cd6c` at the start of this review. On that
revision the fixture's delivery status retained the acknowledgment at expiry,
but the repeated approval showed only the expiry. With a pause or changed seat,
the matching synthetic receipt also omitted the acknowledgment. The same
availability-first decision is present on `d018adb49f56`, `7640952713a8`,
`153e5904fbbf` and `de5d89c369d9`. This differs from a missing reason for a
failed seat. The recipient already confirmed. A new draft may duplicate work.

### A notice after acknowledgment

On `c966bda8cd6c` a confirmed delivery left the inbox. Reading its ID directly
returned the original text without saying that the delivery was confirmed.
Keeping the text is useful for recovery. A recipient without the earlier context
may mistake a duplicate notice for a fresh assignment.

### A seat in transit

On `c966bda8cd6c` a temporary workspace move appeared simply as `moving` in
the receipt and overview. The wait still considered the seat eligible for a
later check. The display did not say whether the advisor had to do anything.
