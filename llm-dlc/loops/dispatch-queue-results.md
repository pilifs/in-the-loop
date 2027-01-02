# Queueing once through a disposable dispatcher

27 December 2026 · [Operator guide](../../factory/queue-assign.md) ·
[Decision checks](../regressions/strategies/dispatch-queue.json)

A fixed Q120 opening on L1 refused a later list containing six new
acceptances. It reported “not the signed queue” and charged nothing.
The new reader preserves this result for a fixed window. It permits
additions only when the operator signs both the opening terms and the
later selection.

## Reproduce the ordinary case

Use a private scratch directory under the project cache, a working user
experiment scope and local Git, ITL Work and OpenSSH tools. The
[exercise](../../build/orchestration/pairs/queue_example.py) creates a disposable
installation and uses simulated clients. It makes no live change.

```sh
python3 lib/tools/experiment.py -- python3 -m factory.services.queue_example
```

It ran in 27 seconds here. An intake-only baseline supplied Q1 for L1.
Four synthetic earlier answers carried real trial signatures and were
cancelled before offer. They test accounting. The original
source questions are invented. The preferred pair was busy. The trial used
one selection signature for a cover without checksums, six accepted Qs,
six starts for different pairs and twelve direct reads through the built
executable. Three fixture tasks started while the catalog was pending.
All three early completions failed. The e2 catalog needed no earlier e1.
The cover consumed no Q. Repeating the request and reopening before a
retry left 10 signed messages, 50 remaining, and the same receipts.

Separate disposable checks exercised a one-time personal selection,
intake only, competing releases, a held neighbor, replacement owners,
withdrawal after one read and a change of window. A pause and restart
preserved the accepted Q and landing condition. Until the trial writer
line included the required revision, direct collection waited. Moving
the line back after both reads blocked admission. Restoring it allowed
both participants to join. The admission exercise used real Work events
and a stand-in for workspace movement. No client program was launched.

A signed return to fixed lists blocked the unread recipient. The earlier
recipient could reread and the landing hold survived a subsequent fixed
opening. A legacy verifier rejected the new terms even at 60 messages.
Use a compatible reader for history and holds. Never discard those facts
to recover availability.

## Second handoff review

The reviewer observed four failures on `8f32f97f2a843f2622b9de54560b97107fdc61e5` before
integration. At detection the writer line was
`9fdd3d0d358cd3cf636820b50804c2af17783dc5` and did not include that revision.
An accepted but unissued Q could never use a later signature. A pending or
held selection also prevented a new disposition. Even a team spelling error
recorded a hold. A neutral Source line naming the operator was refused.
With a separate read-only reference, “Extend it with a new kind” could
start. Finally the panel counted an ineligible member and the table lost
the hold reason.

Four new `QueueScope` checks failed on the submitted code. The routing
typo committed a hold instead of refusing the input, neutral provenance
raised an error, indirect edit requests passed, and the panel omitted the
reason. All four passed after correction. The checks also cover fresh
authorization of an unissued Q, a held neighbor and a pending receipt.

In the executable, a new signed window and three explicit renewals
recovered those three members once, even after the accepted member's
original file was removed. The Q and assignment stayed fixed. Retrying
after restart produced three total issues. A further window did not
allow renewing an already issued Q. A separate rerun with realistic
source headers on all six pages took 40 seconds and yielded the same
twelve reads and balance.

## Full page checks

On `e9a2fd8abf001c83e82480083574d6bb0a3efde8` a neutral Source line passed, but a
normal footer naming the operator and an approved timing history was
still held. A typed read-only reference also caused the unrelated word
“it” and the heading “References” to block a page. Recovering an old
assignment after renewal could replace its superseded status with a
generic expiry message. The earlier checks used very short excerpts.

All three expanded checks failed before the correction. The full
invented handoff includes source attribution, a decision about counting
labels, ordinary pronouns, two references and the planner's footer.
The signed page now receives the source check. The exact read-only field
also triggers checks for an editing instruction about that target.
The reader still checks every line, the ordinary message and its common
text. This wording check detects some mistakes. It cannot understand
every indirect instruction. The fixed message limits references to
read-only evidence. The six-pair rehearsal with the expanded footer took
52 seconds. All twelve recipients read, with 50 messages remaining.
