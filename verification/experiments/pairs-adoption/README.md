# Compare the outstanding Pairs work at one boundary

For the authorized operator and a second reader. The [B2 record](../../../llm-dlc/loops/pairs-adoption-results.md#one-switch-still-held)
keeps the decision, owners and remaining checks. To rehearse with invented recipients, use
[the pinned history comparison](../../../llm-dlc/loops/pairs-adoption-results.md#reader-qualification-and-handback).
It calls the same comparison twice per disposable history.

## Before a real comparison

Keep starts and sends quiet under the existing procedure. The [hold scan](../../../factory/pairs.md#use-the-separately-installed-dispatcher)
must still be able to read the journal. A paused ITL journal cannot supply that evidence.
Keep the activation, writer line, operator and live version checks separate.

Fix the expected recipients, individual outcomes and holds from the issuing owners' records.
Include uncertain transports, conditional work and prior approvals. Do this independently
of the reader under test. Compare each delivery ID with its approved seat, conversation
and route. Resolve any missing owner with the issuer. Never substitute the current occupant.
No need to copy instruction text, client session names or reports.

Use one private UTF-8 JSON object in an owner-only regular file, at most 16 MiB.
Keep its SHA-256 independently. A different observation needs its own retained boundary.
Never alter a list to make a discrepancy disappear.

| Field | Expected value |
| --- | --- |
| `head`, `seq` | Exact ITL work head and last event number at the stop. Check the same values in the private Pairs desk cut. |
| `after` | Last sequence through which earlier acknowledgments were already reconciled. Use zero for all history. |
| `lastReceipt` | Last DispatchReceipt event ID across the journal, even if earlier than this range. Use JSON null only if there has never been a receipt. |
| `artifacts` | Object with full SHA-256 values for `user` (the operator's ITL), `protected` (the dispatcher's ITL) and `dispatch` (the installed dispatcher). |
| `deliveries` | One object per delivery. Include every command except those acknowledged at or before `after`. Include withdrawn commands since they have no dated withdrawal receipt. |
| `holds` | One object per expected hold. Use `window`, `team`, `round`, `batch` and, when reported, `current` and `revision` as in a successful `dispatch holds --json`. Preserve differences between the held and current rounds. |

Each delivery has exactly six fields. Use full IDs for `delivery`, `batch` and `owner`
(the approved session digest). Use the original `route` of `queue`, `relay` or `paste`.
Use the ITL command `state` such as `pending`, `attempting`, `unknown`, `accepted`, `offered`,
`read`, `completed` or `withdrawn`. Give `receipts` as the complete ordered array of result
names for this delivery, including any earlier than the cutoff. For example a direct read
and acknowledgment yield `["read", "acknowledged"]` with state `completed`. An uncertain
relay can have `["attempting", "unknown"]`. Keep its uncertainty even after a later read.
An unoffered command can have an empty array.

## Read the comparison

With the independent file and digest in `list` and `pin`, use the reviewed checkout.

```sh
python3 verification/experiments/pairs-adoption/check_cut.py "$list" --expect "$pin"
```

The [checker](check_cut.py) runs only `work ask` with both installed ITLs in the operator's
integration repository and `/usr/local/lib/itl-pairs/dispatch holds --json` once.
It checks each page against the fixed head and sequence, the two delivery and receipt
histories against each other, and the executable bytes before and after. It returns counts
and digests. Keep the answer with the private evidence.

- Exit 0 means the supplied lists match. An unresolved outcome or a landing hold still stands.
- Exit 1 shows missing and extra commands, outcomes by position within each delivery, and
  holds. A replacement counts as one missing and one extra. Check the last receipt separately.
- Exit 3 means incomplete evidence, including drift, a failed hold scan or disagreement
  between readers. A nonzero exit never clears a hold. Preserve the first result and remain
  paused. Reconcile the affected records at source before any further action.

A match depends on the independent list, trusted readers and a stable operator boundary.
It cannot verify an approval, notice delivery, current access, client reload or the absence
of changes between observations. Check peer obligations with the [desk](../../../factory/pairs.md#read-the-advisors-overview).
Only the recipient uses the [protected reader](../../../factory/mailbox.md#participant-procedure).
Do not resend, acknowledge, release or restart anything because two observations match.
