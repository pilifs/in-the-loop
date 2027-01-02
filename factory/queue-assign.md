# Queue once, assign at the desk

**Disposable installation only.** Use the private trial executable for every
command here. The installed dispatcher has no enrolled planning reader. Keep
today's live procedure. Only the operator can approve a transition.

## What to paste

Previously, the tracker supplied an intake-only edition. Even after a desk
accepted a later list, its starts needed another approval.

```text
Intake only.
e1 /invented/planning/domains/factory/handoffs/batches/album.md
```

For a new selection, the tracker can supply this single line for the
operator's own foreground terminal. Replace the invented root with the
trial's enrolled planning root. Keep commands out of the selected pages.

```sh
./dispatch queue e1 /invented/planning/domains/factory/handoffs/batches/album.md
```

Read the action, deadline, eligible seats, exclusions, checksums and quoted
contents before signing once. Stop if any differ. The terminal must own its
input and output. The encrypted operator key is separate from the desk key.
No prompt hook can distinguish this decision from a timer. A planner, a
forwarded command and an ordinary paste supply no authority.

- For one page, use its edition and absolute path. For several, repeat
  `eN PATH` on the same command. Optionally follow each path with its full
  SHA-256. The panel says whether the operator supplied a pin or the reader
  captured the bytes at review. A changed pin or a change during review stops
  the operation. The original private copies survive later edits.
- Use `--include factory/catalog` once per desired ID for a subset. Inspect
  the recorded exclusions. An ambiguous cover cannot establish membership.
- To record work only, use `./dispatch queue --intake-only e1 PATH`.
  Leave existing intake-only pages on this path. Text saying “Intake only”
  cannot authorize an assignment.
- A successful response starts with a full receipt in the result, followed
  by the authority, deadline, budget and member table. A pending selection
  has no Q until the desk records its dispositions. Repeat the identical
  command after a lost response. It recovers the existing receipt even if
  a file has since changed. A stable `--request ID` can identify retries.
  Never use a different request to try to renew a permission.

## Planner copy

Use the [selection format](planning-selection.md) and make the proposed
action explicit to the operator, outside the page. For example, “Queue these
exact editions for ordinary assignment once. The desk will check overlap,
select eligible pairs and wait for the stated conditions.” Supply only the
foreground command above. For intake alone, say “Record these editions only”
and supply the command with `--intake-only`.

A member can begin as follows.

```text
# Inventory comparison
- Home domain — Factory · Prepared by Factory planner
- Handoff — factory/comparison · Edition 1
- Source — Filip’s album report
- Preferred pair — Cedar / peer
- Allowed teams — Cedar, Elm
- Dependencies — Fixtures now. Final check after factory/catalog e2.
- Read-only reference — `.itl/events/landings.toml`

Count the labels in the fictional album.
```

A cover names the exact files. This example also needs a catalog handoff
with edition 2 and independent work.

```text
# Album batch
Batch factory/album · Edition 1

## Selection
| Handoff ID | Home domain | Edition | Absolute Markdown file path | Dependencies |
| --- | --- | --- | --- | --- |
| factory/catalog | factory | e2 | /invented/planning/domains/factory/handoffs/catalog.md | Independent |
| factory/comparison | factory | e1 | /invented/planning/domains/factory/handoffs/comparison.md | Fixtures now. Final check after factory/catalog e2. |
```

A cover uses no Q. There is no link expansion or file discovery. The reader
checks up to 32 members, each file up to 128 KiB. A cover can pin member
digests in a `SHA-256` column. `Allowed teams` on either page is binding.
Use the intersection when both specify teams. A preferred team is advisory.
Use `After factory/catalog e2.` when the whole start waits. Only the exact
fixture-first clause permits an early start. Completion still requires
evidence for the pinned edition. Ambiguous dependencies stay held.
The literal read-only reference identifies evidence only. Instructions
about changing it, additional text in the field and ordinary protected
instructions stay outside this permission. The start always uses fixed wording.

## Authority and assignment

In this trial the following opening signs the terms for later operator
additions as well as the original work. L1 stands for a frozen, verified
opening list. The enrollment also supports an opening without a list.

```sh
./dispatch open --blanket --list L1 --hours 12 --messages 1000 --rounds 3 --collect-decisions
```

The new format is `pairs.dispatch.blanket/2`. Only the same enrolled operator
can select additions. The opening book and its exclusions remain frozen.
The original and added starts share all limits, seat owners, landing holds
and the deadline. Omit `--messages` for 60. Each signed message costs one
even if cancelled or never offered. Selection, disposition and recovery
cost zero. The [other limits and deferred questions](pairs.md#use-a-time-limited-blanket-approval)
continue to apply. A fixed opening with `--fixed` and existing version 1
windows exclude additions.

In a journal that has never recorded a blanket window the operator can instead
sign one personal selection. Use `--hours N` on the queue command for 1 to
12 hours, default 12. It authorizes at most one ordinary start per accepted
member with the captured audience. A later window invalidates this route.
A stopped, lapsed, exhausted or replaced window never becomes personal
permission. A new activation does not clear the journal's window history.

To authorize one unused member again, the operator can sign
`./dispatch queue --renew RECEIPT ID` under fresh terms. This reviews the
original frozen bytes and links the new receipt to the old one. It ignores
later file edits. An accepted Q requires a replacement window or expiry
of its original personal terms. Its Q, pair, owners, dependencies and
landing condition stay fixed. A pending or desk-held member without a Q
needs a fresh desk decision. A hold on an accepted Q, a withdrawn or
already issued item, a restricted page or an intake-only receipt cannot
take this route. Repeat the exact renewal for the same receipt. Neither
repeating the initial selection nor opening a window renews an assignment.

The enrolled actions advisor checks the full receipt and compares the
objectives with existing work before accepting a selection.

```sh
./dispatch queue-status --mailbox
./dispatch queue-status RECEIPT
./dispatch assign RECEIPT --match factory/duplicate factory/existing --hold factory/unclear
./dispatch assign OTHER_RECEIPT --team factory/comparison Cedar --after FULL_REVISION --inbox
```

Supply only options appropriate for that selection. `--match` points to a
current stable ID. `--hold` records the disposition without allocating a Q.
The automatic checks catch repeated identities and normalized titles. The
desk owns semantic overlap. `--team` can narrow the choices. A busy pair
can keep its Q while another proceeds. `assign --pause TEAM` and
`assign --resume TEAM` change only this scheduling pause. Repeat
`assign RECEIPT` when capacity returns. The desk must retry waiting work.
There is no background scheduler. An issued start is recovered without an
automatic second offer. Reconcile uncertain transport before acting.

The [mailbox](mailbox.md#assignment-desk) is the default. Both sessions
collect with `./dispatch read --next`. Explicit `--inbox` still works.
Only `--notify` also offers a notice through the simulated clients.
The desk-only `queue-status --mailbox` shows outstanding signed selections
and distinguishes overlap review from accepted work awaiting issue.
An expired, withdrawn or already issued selection does not create a new start.
Use the original receipt to reconcile uncertain outcomes or inspect history.
`--after` pins a landing requirement to the desk decision, including during
a pause. Both recipients must read before either joins. New effects require
the exact current owners, receipt, acceptance, signed terms and stop checks.
The start identifies the operator's selection and the advisor's assignment.
It conveys no campaign, protected change, unrelated decision, review
exception, landing, publication, installation or rollout.

A typical result after assignment looks like this, with IDs shortened here.

```text
Receipt 4e6457af2288…
B1 · 1/1000 signed · 999 remaining · until … UTC
Q | Member | Pair | Start condition | Status / evidence
Q2 | factory/legends e1 | Birch | awaiting landing 3f46a21351d0 · when available | accepted · accepted by desk · issued once 173bfcaf84a6… · pending, pending
```

Use `queue-status`, `ready L1`, `window` and `show B1` for current and
historical evidence. Use `queue --withdraw RECEIPT ID` to withdraw a pending
or accepted member. A correction needs a higher edition, for example
`queue --amend factory/catalog "Correct the count" e3 PATH`. The amendment
retains the assignment and Q. Renewal requires the exact earlier seat
owners, even before issue. A new session needs separate reconciliation.
An earlier issue prevents a second start.
Keep prior reads as history and reconcile work already begun.

## Operator transition and recovery

1. First run the [isolated exercise](../llm-dlc/loops/dispatch-queue-results.md).
   Check the exact reviewed revision and verify all readers understand version 2,
   the chosen message cap, fixed version 1 and the historical ledger. Check
   refusal with a missing enrollment, a replacement session and expired terms.
2. **Stop before live activation.** A live upgrade requires an operator-approved
   protected reader and signer, independent operator and desk pins, an enrolled
   repository and planning root, authenticated sessions and a Pairs join client
   that commits the check with the actual round. Recipient instructions also
   need to distinguish operator selection from desk assignment for both new
   message headers. These prerequisites are exercised only in the
   [trial](../build/orchestration/pairs/queue_trial.py). Its simulated clients and local journal
   cannot establish identity on a shared host. Do not copy the trial keys,
   sessions, controlled clock, event declarations or executable into service.
3. At a separately authorized pause, follow the [transition checks](planning-dispatch.md).
   Reconcile every prior Q, seat, source, pending command, hold and landing at
   one sealed cut. The exercise starts empty. The trial's
   [additional declarations](../build/orchestration/pairs/selection-events.toml) for
   `PlanningIntake` and `DispatchQueueApproval` have no live enrollment.
   A live implementation must supply reviewed declarations and custody,
   preserve history, disable alternate unchecked writers and verify the pins
   before resuming. Never initialize a new journal to clear a failure.
4. To return the trial to fixed operation, the operator signs
   `./dispatch queue --fixed-only`. This disables new queue authority and
   its pending uses in this enrollment. Check `show B1`, `holds`, earlier
   reads and remaining deliveries. A replacement ends pending uses, so
   reconcile them first. Then open a separately authorized window with
   `./dispatch open --blanket --fixed --list L1 --messages 60` if needed.
   Check the previous charges and landing holds again. This switch cannot
   restore the old reader. A reader predating the limit change rejects signed
   caps above 60. A version 1 reader rejects version 2 even at 60. Downgrading
   can block all landings at the hold scan. Keep the compatible reader and
   history, stop on missing evidence and repair forward.
