# Finish a landed assignment

## First review

On `0e3481bda77cd1f1be8614d89ea51a989b0a19a5` a disposable landing merged the incoming
change. The follow-up ledger had no rows for that revision. The admitted merge had three
pending deliveries and a fourth was added for the check. The read-only finish said ready
with zero pending. An empty lookup on the incoming revision cannot describe the merge.

A smaller case put two pending deliveries on the merge and none on the incoming revision.
The first run, `80c8f790fee543c8a9f920c5933195fa`, got ready with zero instead of stopped
with two. The fixed run, `094aee80a50f4ab7ba355f35aaa8e0fa`, passed all nine checks.
The new guard tries both the explanation and the explicit request. Neither may move the
workspace. Completing the two deliveries permits the explanation to report ready.
A direct receipt for the incoming revision counts its single delivery once.

## Before the ledger catches up

On `bff561780cbc68572c76bc71b22c94d840febd64` a disposable landing was visible in Git
before its ledger had a cursor or an event for the merge. Finish reported ready with zero
pending. After indexing, three pending deliveries stopped the same operation. A correct
lookup key alone cannot establish whether the writer has indexed the operation.

The first regression run, `901c8a4431a34af5b07dc362557d4477`, confirmed the false ready
answer on a new ledger. In `d1025b3402ca460ba3584170e2bfc035`, the read-only and explicit
requests both stopped on an empty ledger. An older cursor still stopped indirect inclusion.
After indexing up to the writer journal with no pending deliveries, the control was ready.

## Command inventory

The integration check on `332561df45d35acd47ab038e458723b9f21451f2` reached the full
command table. The new finish operation had no predecessor, but was missing from the
list of new commands. The worker and reviewer had separately selected the Pairs checks
and missed the check that enumerates all Factory commands.

Run `8a871ae61533446dbb3963f7333d6f2e` reproduced the mismatch for `pairs finish`.
After adding the name, `59caf80dbb4e42ad82c54925fcad0f79` passed all 98 selected checks
including the same help table assertion and both follow-up guards.
