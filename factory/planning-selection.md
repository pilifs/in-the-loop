# Planning selection v1

Q119 supplies an isolated receipt and a verifier for Q120. Nothing here activates
intake or dispatch. All examples use invented participants and private test data.

The original `submit` action below stays intake only. The [enrolled queue
trial](queue-assign.md) adds a separate operator action `queue` to the same
receipt chain. It signs both the selection and bounded permission to assign
in one operation. The desk still has to accept each member.

## Receipt format

The private signed document uses canonical JSON with `format = planning-selection/1`.
Its envelope names the intake-only purpose, operator, repository, intake context,
unique submission and UTC selection time. It binds the following fields.

- `covers` pins each cover's path, ID, edition, SHA-256, byte count and complete
  declared rows, including exclusions. A cover receives no queue number.
- `members` enumerates the actual selection. Each member pins the stable ID,
  kind, scope, edition, absolute path, SHA-256, byte count, title, author, home,
  routing preference, dependencies, exceptions and any amendment.
- A guarded journal commit binds the exact manifest digest and detached proof.
  Its receipt ID is the stable reference. The short prefix is for lookup only.
  No private bytes, signatures or page text belong in the shared journal or Git.
- A separate disposition identifies one member by receipt and stable ID. Acceptance
  atomically assigns its Q coverage and generation. A consumer must resolve the
  exact binding and intended use again at the point of effect. A positive answer
  covers intake alone. Permission to dispatch is still required.

## Two examples for Q120

These abbreviated responses omit full digests and the journal snapshot.

```json
{"receipt":"ab32c991d012","id":"factory/labels","edition":2,"status":"accepted","queues":["Q801"],"generation":1,"scope":"ordinary","use":"copy"}
```

The desk can materialize the committed edition with that binding. A related file
mentioned in the page but absent from the actual selection has no such binding.

```json
{"receipt":"ab32c991d012","id":"factory/other","use":"draft","status":"refused","reason":"member was not selected"}
```

## What the operator reviews

In the proposed foreground interaction, paste one or more lines as input data.
For example, a mixed selection in an invented planning tree could look like this.

```text
e2 /trial/planning/advisor/handoffs/batches/labels.md
e1 /trial/planning/domains/core/handoffs/links.md
campaign/atlas e1 /trial/planning/campaigns/atlas/handoffs/commission.md
```

A trailing SHA-256 or an entry in `pins` supplies an earlier review digest, including
for a cover. The panel marks other inputs for review as current snapshots.
The [reader](../build/orchestration/pairs/selection_sources.py) opens the named files and the explicit
table rows in an eligible cover. It follows neither Markdown links nor indexes.
It reads at most 32 outcomes, each at most 128 KiB, and checks every path component.
The ID in the edition header survives a rename. The Advisor table can mix editions
and supply hashes by filename. Factory infrastructure covers can add a Ref column
and supply hashes by Ref. An ambiguous table stops the cover.

Review the exact count, metadata, exceptions, prerequisites and full quoted text.
Pass an explicit `subset` of stable IDs to omit members. The panel displays the
excluded rows and why. A stale excluded header stays visible with its observed
digest. It cannot become a selected edition. Fenced code is quoted and hashed
with the rest of the page but supplies no identity metadata. There is no automatic reduction. The handoff author and
home domain stay separate from the actual assignment. A separately labelled
`campaign/atlas` needs the commissioning review digest in `readiness` and one manager
in the operator's constraints. The isolated context must already pin that exact
ID, edition, byte digest, manager and readiness evidence. The synthetic positive
control uses `rehearsal(commissions=[ATLAS], respond=consent)` from the fixture
with `manager="manager"` and `readiness=key("trial")`. Internal tasks receive no Q. An independent file from
that owner needs the `ordinary` line label, a domain handoff ID, the explicit author
`campaign/atlas owner` and `Scope — independent ordinary handoff`.

A clean submission takes one intake signature. The [reviewer](../build/orchestration/pairs/selection_review.py)
checks for changes before and after signing and immediately before the conditional
journal commit. A review lasts at most five minutes. On a mismatch, inspect the new
snapshot and review again. The source text itself has no authority. The heuristic
for asserted privileges can flag a page for a hold. It cannot interpret arbitrary
permission claims. No page grants permission through this contract.

## Try a transfer and recover it

Run the following Python from the repository root. The [fixture](../build/orchestration/pairs/selection_fixture.py)
uses a disposable repository, two disposable signers and a private vault. This
scripted positive control is available only for isolated tests. Omitting `respond`
refuses to sign. In a foreground rehearsal, a person can instead use
`rehearsal(attended=True)` to create a fresh passphrase-protected disposable key
and inspect the quoted panel. That mode refuses agents, redirection and scripts.
Neither mode can produce an operational receipt.

```python
from factory.rules.planning_selection import reference
from factory.services.selection_fixture import rehearsal, consent

with rehearsal(respond=consent) as trial:
    page = trial.page("factory/labels", edition=2)
    answer = trial.operator.submit(f"e2 {page}")
    page.unlink()
    trial.reopen()
    lookup = trial.desk.log.find(member="factory/labels")
    assert answer == lookup and lookup["status"] == "committed"
    receipt = lookup["receipts"][0]["receipt"]
    assert receipt in trial.desk.pending()
    decision = dict(status="accepted", reason="distinct outcome",
                    objective="label spelling", assignment="team")
    row, = trial.desk.decide(receipt, {"factory/labels": decision})
    ref = reference(row)
    trial.desk.materialize(ref)
    assert trial.verifier.verify(ref, "draft")["queues"] == ["Q1"]
    other = dict(ref, id="factory/other")
    assert trial.verifier.check(other, "draft")["status"] == "refused"
```

A terminal loses the reply after committing. The operator can search the same
[ledger](../build/orchestration/pairs/selection_ledger.py) with `find(member="factory/labels")`,
`find(since="2026-12-27T07:30:00Z")` or `find(prefix=short)`. Resolve the full
ID among the matches. `committed` means recover the receipt and member results.
`absent` means the checked journal had no matching commit. On `unknown`, recover
the journal before retrying. An interrupted write may already have committed.
An identical retry returns the existing receipt even if a later action retired it.
Source edits cannot change committed bytes. The fixture retains its test state
only for the lifetime of the context. Reopening recreates the readers on that
same state. No private material survives in the checkout.

## Desk and verifier contract

The enrolled [desk](../build/orchestration/pairs/planning_selection.py) reads `pending()` on demand.
This is the committed inbox, with no planning scan, poller or delivery. For each
receipt supply a complete map of exact IDs to plans in `decide(receipt, plans)`.
Each needs a reason and one of `accepted`, `match`, `hold`, `decline` or `uncertain`.
Matches refer to existing evidence. Acceptance needs an assignment and the desk's
semantic overlap assessment in `objective`. The [rules](../build/orchestration/pairs/rules/planning_selection.py)
compare normalized titles and objectives too. The desk must identify paraphrases.
A repeat or existing disposition cannot create another Q.

The same guarded commit binds all outcomes and the exact Q coverage. For split
work supply `coverage={"text": "labels", "tests": ""}`. Another member of that
selection with the same group label shares the text Q. Its assignment must agree.
Use distinct part names within a member. An empty group label gives a separate Q.
The verifier resolves all participants before one recorded effect for a shared Q.
The fixture's `delivered` operation records invented evidence only. No sender runs.

Supply `constraints={ID: {"requires": [OTHER_ID]}}` for exact prerequisite IDs.
Check both the cover row and the member's own dependency line. A Ref such as
`CAM-01` resolves only within the declared table. Missing IDs, unresolved dependency
prose and explicit exceptions hold that member. A missing
prerequisite stays missing. A declined, withdrawn or uncertain prerequisite also
holds a dependent before it consumes a number. This applies through the entire
dependency chain, including an intermediate outcome that was already completed.
Within a selection the desk
considers prerequisite dispositions first. An accepted prerequisite may have
a later completion record. Work waits for `complete(ref, evidence_digest)` on that exact binding.
A sealed historical completion with matching evidence can satisfy a dependency.
It cannot itself be started again. Unrelated work remains available. A campaign parent can be copied and checked
for `allocate` with its sole manager. It cannot start an ordinary child.

Pass the unchanged `reference(row)` and the intended use to `verify`.
The reference includes receipt, ID, edition, hash, scope, generation, queues,
coverage and binding digest. Use `copy` before materialization. Subsequent
`draft`, `list`, `group`, `assign`, `issue`, `offer`, `read`, `start` and
`allocate` checks require a committed copy. For a start supply `part`.
`check` gives a refusal with its reason. Recheck immediately before each effect
and use the returned `snapshot` as the same journal's `apply(expect=...)`.
A changed journal invalidates the attempted write. A positive result supplies
no scheduling, approval or execution permission. Q120 owns the route checks.

For changed commitments submit one higher edition with
`amendment={"prior": ref, "assignment": old_pair, "delta": change}`.
This preserves Q coverage and assignment unless the operator explicitly signs
`newAssignment`. Supersession, withdrawal and a desk hold invalidate pending
uses. Already observed effects remain visible in `report(receipt)`. A separately
signed `withdraw` can name a pending receipt and ID or an accepted reference.

If the operator withdraws an undecided amendment, the old reference stays
retired. To recover, submit a still newer edition naming the same original
accepted reference and assignment, the new delta, and `withdrawn` set to the
withdrawn amendment's receipt. The new acceptance keeps the Qs and advances
the generation. Neither old reference becomes usable.

## Legacy transition and trust

Before any new intake, the operator can seal one exact inventory. The
[legacy test](test_planning_selection.py) shows a prior mapping bound to independent
evidence, a specific reconciliation bound to the digest of one mapping and an
uncertain item. Earlier numbers, historical dispositions and bytes stay pinned.
Ambiguous rows receive no execution authority. The inventory is a separate source,
never an original submission. Rollback disables use and keeps the history. It cannot
reopen the inventory or recycle numbers.

The [event declaration](../build/orchestration/pairs/selection-events.toml) stays outside the live
registry. Only digests and event links enter the test journal. The two pinned
OpenSSH namespaces separate operator selection and desk accounting. A deployable
version would require the trusted root-owned installation, a separately protected
intake pin, operator-exclusive signing, an enrolled desk and authenticated target
context. The [existing signing boundary](pairs.md#the-signing-boundary) applies.
On a shared account the guarantee covers recognition through supported operations.
It cannot prevent arbitrary notes, copies or out-of-band modifications.

The live dispatcher has no intake check from this change. Preserve the current
operator-only procedure. Any switch requires separate approval after Q119 and
Q120 have been rehearsed together, including migration and rollback.
