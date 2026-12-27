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
