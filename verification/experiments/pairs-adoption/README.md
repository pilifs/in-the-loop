# Compare the outstanding Pairs work at one boundary

For the authorized operator and a second reader. The [B2 record](../../../llm-dlc/loops/pairs-adoption-results.md#one-switch-still-held)
keeps the decision, owners and remaining checks. To rehearse with invented recipients, use
[the pinned history comparison](../../../llm-dlc/loops/pairs-adoption-results.md#reader-qualification-and-handback).
It calls the dispatch comparison twice per disposable history. Each client rehearsal checks
the saved desk, peer and dispatch lists before collection, after a deferral, on return,
during review of a newer revision and after one partner closes.

## Review the saved rehearsals together

Use the [qualification inputs](../../../llm-dlc/loops/pairs-adoption-results.md#reader-qualification-and-handback)
and the inventory digest the verifier retained independently. Save the five successful comparisons
as `codex.json`, `claude.json`, `agy.json`, `history.json` and `burst.json` in one private
folder. Use `umask 077` and a fresh folder for each revision. Keep any failure separately.
With that folder in `results`, check the complete set from the same checkout.

```bash
python3 "$check" review "${inputs[@]}" --expect "$expected" --results "$results"
```

The [comparison](review_evidence.py) first verifies the input pins, then reads each owner-only
result once and checks the revision, readers, recipients, roles, recovery and expected outcomes.
It checks local instruction sources for all three clients and uses the local `codex debug prompt-input`
renderer on the operator's PATH with a fresh home. Require the Pairs listing and the
[complete shared instructions](../../../factory/clients/README.md#check-the-instruction-sources)
in the local render. Earlier editions can have the same first and last lines.
It rechecks the pins before returning the five
file digests and the kind of client evidence. It starts no rehearsal or conversation.

On a mismatch keep the first evidence and compare the named result with its original inputs.
The check assumes trusted records. It cannot authenticate a copied result, attest an installation
or tell what a running client loaded. Keep the independent review and reload checks.

## Before a real comparison

Keep starts and sends quiet under the existing procedure. The [hold scan](../../../factory/pairs.md#use-the-separately-installed-dispatcher)
must still be able to read the journal. A paused ITL journal cannot supply that evidence.
Keep activation, writer follow-up, operator and live version checks separate.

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
| `head`, `seq` | Exact ITL work head and last event number at the stop. The private Pairs desk must have the same values. |
| `deskSha256` | SHA-256 of the operator's complete, private `pairs desk --json` output. Supply the same file with `--desk`. |
| `after` | Last sequence through which earlier acknowledgments were already reconciled. Use zero for all history. |
| `lastReceipt` | Last DispatchReceipt event ID across the journal, even if earlier than this range. Use JSON null only if there has never been a receipt. |
| `artifacts` | Object with full SHA-256 values for `user` (the operator's ITL), `protected` (the dispatcher's ITL) and `dispatch` (the installed dispatcher). |
| `deliveries` | One object per delivery. Include every command except those acknowledged at or before `after`. Include withdrawn commands since they have no dated withdrawal receipt. |
| `holds` | One object per expected hold. Use `window`, `team`, `round`, `batch` and, when reported, `current` and `revision` as in a successful `dispatch holds --json`. Preserve differences between the held and current rounds. |
| `peers` | An object with two arrays, `assignments` and `advice`. Include all open peer work regardless of `after`. Use empty arrays only for confirmed empty lists. |

Each delivery has exactly six fields. Use full IDs for `delivery`, `batch` and `owner`
(the approved session digest). Use the original `route` of `queue`, `relay` or `paste`.
Use the ITL command `state` such as `pending`, `attempting`, `unknown`, `accepted`, `offered`,
`read`, `completed` or `withdrawn`. Give `receipts` as the complete ordered array of result
names for this delivery, including any earlier than the cutoff. For example a direct read
and acknowledgment yield `["read", "acknowledged"]` with state `completed`. An uncertain
relay can have `["attempting", "unknown"]`. Keep its uncertainty even after a later read.
An unoffered command can have an empty array.

### Account for peer work

Use the issuing and receiving owners' records to fix these IDs. Include support roles and a
partner who is still open after the other has closed. For each active assignment give the
following seven fields. Use JSON null for absent progress, boundary or move.

| Field | What to retain |
| --- | --- |
| `assignment`, `role` | Full PairAssigned ID and assigned role. |
| `owner`, `generation` | Current session digest and positive generation of the seat's owner binding. A replacement can reuse the same assignment ID. |
| `progress` | Latest PairHandoff event ID. Confirm the phase, exact revision, verdict and outstanding review separately. |
| `boundary` | Last PairBoundary event ID, including a declared stop. This alone cannot establish a session is stopped. |
| `moving` | PairMove ID still awaiting reconciliation. |

For each unresolved item give `advice` (PairAdvice ID), `assignment` (recipient's assignment ID),
`earliest` (`checkpoint`, `handoff` or `stop`) and `boundary` (null while held, otherwise the ID of
the break that actually offered it). A later break cannot replace that ID. After a deferral use
the outstanding successor. Start with `successor` and `earliest` on the recipient's
[decision receipt](../../../factory/pairs.md#exchange-advice). Check for any later
decision or withdrawal. A signed acknowledgment cannot clear an item in this list.

## Bind the saved desk

At the quiet boundary, retain one [desk](../../../factory/pairs.md#read-the-advisors-overview)
from the integration repository with a fresh private path in `desk`. Record its digest in
the fixed list. Keep the owners' expectations independent of this observation.

```sh
umask 077
python3 factory pairs desk --json > "$desk" && sha256sum "$desk"
```

The checker validates the saved desk before the scan. It compares the repository, writer
line, journal and control revision before and after. From the agreed ITL history and local
writer receipts it reconstructs the complete desk, including the reported ranges, review
coverage, inclusion and outstanding actions. It uses the original observation time for
move checks and preserves the desk's display of an external landing hold. An older review
cannot cover a newer handoff. After one partner closes the current review state can be
unknown even when the writer confirms inclusion. Check verdicts and open work with the owners.

## Read the comparison

With the independent file and digest in `list` and `pin`, use the reviewed checkout.
Keep the answer in a fresh private file named by `outgoing`. Retain its digest on success.

```sh
umask 077
compare=verification/experiments/pairs-adoption/check_cut.py
python3 "$compare" "$list" --expect "$pin" --require-peers --desk "$desk" > "$outgoing" && sha256sum "$outgoing"
```

The [checker](check_cut.py) runs `work ask` with both installed ITLs in the operator's
integration repository, reads local Git evidence and runs `/usr/local/lib/itl-pairs/dispatch holds --json` once.
It checks each page against the fixed head and sequence, the two delivery and receipt
histories against each other, and the executable bytes before and after. It uses the
[desk reader](../../../factory/services/pair_evidence.py) to check the peer history and both
queues against the current bindings. It opens no note or report. Keep the returned counts and
digests with the private evidence. For older lists without a desk digest omit `--desk`.
Then `deskMatches: null` leaves the desk and writer comparison open. For a dispatch-only
list also omit `--require-peers`. In that case `peers: null` leaves the peer comparison open.

- Exit 0 means the supplied lists match. An unresolved outcome or a landing hold still stands.
- Exit 1 shows missing and extra commands, outcomes by position within each delivery, and
  holds, assignments and advice. A replacement counts as one missing and one extra. Check the
  last receipt and `deskMatches` separately. Both must be true for a complete match.
- Exit 3 means incomplete evidence, including drift, a failed hold scan or disagreement
  between readers. A nonzero exit never clears a hold. Preserve the first result and remain
  paused. Reconcile the affected records at source before any further action.

When an expected entry differs or is missing, use `missingRows` in that part of the result.
Positions start at zero in the original private list. For receipts, `[2, 0]` means the
first receipt of the third delivery. Extra entries have no expected position. Compare
them with the issuing owner's records. Keep the result with the same list and digest.
No second scan is needed to find a missing entry.

### Check for a change of owner

Inspect `peers.ownerDifferences` even on a match. Both readers check the underlying
records. A correct list can include stranded work.

| Field | What the count means |
| --- | --- |
| `active` | Active seats whose current owner differs from the actor who joined this assignment. |
| `closedEditors` | Seats whose latest assignment is a closed worker or reviewer assignment and whose closing actor differs from its first owner. |
| `unboundDeliveries` | Commands still open whose approved session no longer maps to a seat and back to that session. Includes prior rounds and unacknowledged reads. |

For changed active owners or unbound deliveries, use `peers.ownerRows.assignments` and
`peers.ownerRows.deliveries` to find their IDs in the private list. These zero-based
positions follow the list even when the journal has a different order. Counts include
extra IDs that have no row. For closed editors check the latest assignment on the desk.

Reconcile nonzero counts with the issuing and receiving owners before restart. Use the
original approvals. A [replacement](../../../llm-dlc/loops/pairs-adoption-results.md#a-session-changed-during-an-assignment)
can see an empty inbox with an earlier command still pending and another read but
unacknowledged. A later round can restore drafting without settling either command.
Zeroes cannot establish a working transport,
a valid approval or the absence of intermediate owner changes.

A match depends on the independent list, trusted readers and a stable operator boundary.
It cannot verify an approval, notice delivery, current access, client reload or the absence
of changes between observations. Check peer obligations with the [desk](../../../factory/pairs.md#read-the-advisors-overview).
Only the recipient uses the [protected reader](../../../factory/mailbox.md#participant-procedure).
Do not resend, acknowledge, release or restart anything because two observations match.

## Compare after a dispatcher replacement

Use this check when **only the dispatcher executable changes**. Qualify the reviewed
integration line before the stop. Its full commit ID must be the writer line in the desk.
Keep the SHA-256 of that [qualification inventory](#review-the-saved-rehearsals-together)
in `expected` and the SHA-256 of the successful outgoing answer in `before`. Keep the
separate, executable recovery copy in `recovery`. Verify its custody independently.

After the administrator's authorized replacement, while still paused, run from the
incoming integration checkout. Reuse the **same** list, digest and desk. Keep the old
dispatcher digest in the list.

```sh
python3 "$compare" "$list" --expect "$pin" --require-peers --desk "$desk" \
    --incoming "$expected" "$before" "$recovery"
```

Before and after the scan the checker reconstructs the inventory from the desk's writer
line, local sources, previous digest, installed executable, recovery copy and both ITLs.
The two ITL pins must stay unchanged. The checker never runs the recovery copy.
It reproduces the full outgoing JSON including both history digests and the list pin.
Check `matched` and `outgoingMatches`. Both must be true. The disposable client
rehearsals exercise this step with all the reviewed files on a temporary writer line.

Exit 1 includes a different outgoing answer even at equal counts. Exit 3 includes a
changed inventory, a missing desk or a recovery file shared with the installed reader.
An activation can invalidate approvals or change holds. Keep the original evidence and
reconcile every difference with the owners. If the line, journal or ITLs move, this
comparison cannot establish continuity. Keep service paused for a fresh qualification
of the affected inputs. Check loaded clients, access and activation separately.
