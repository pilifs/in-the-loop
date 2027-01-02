# Campaign membership v1

CAM-01 is available **only in isolated tests**. The [fixture](../build/orchestration/campaigns/campaign_fixture.py)
creates a disposable Git repository, ITL Work journal and invented participants. It accepts no
checkout or state directory. Its [event declarations](../build/orchestration/campaigns/campaign-events.toml) stay
outside the live registry. There is no operational campaign command.

For decisions inside an admitted campaign see [the isolated task queue](campaign-queue.md).
It reuses these reservations and keeps each task under the one commissioned parent.

## Try the shared example

From the repository root with the existing ITL client, this exercises the three-pair case.
The context removes its private state on exit.

```python
from factory.rules.campaigns import DISPATCHER
from factory.services import campaign_fixture as lab
from factory.services.campaigns import Campaigns

with lab.rehearsal() as journal:
    desk = Campaigns(journal)
    receipt = desk.admit(DISPATCHER, lab.proposal(journal))
    admitted = desk.inspect("atlas")
    assert admitted["head"] == receipt and not admitted["eligible"]
    assert desk.lookup("seat", "Ash-R")["parent"] == "Q801"
    sample = lab.example(admitted)
    print(sample["queue"], sample["sender"], sample["writer"])
```

The [tests](test_campaigns.py) exercise the fixture with
`python3 factory test run factory/test_campaigns.py factory/test_pairs.py`.
This runs the quick selection. Once timings are known it can omit journal tests
above 0.2 seconds. Check the omission count before using a run as evidence.
Only the repository and journal are real. The earlier closed assignments,
offer, protections and writer receipts are synthetic. A test that needs an active state
can call `journal.protect(admitted)` and then
`desk.change(DISPATCHER, "atlas", receipt, 1, "start", evidence)`, where `evidence`
is a SHA-256 digest of its invented decision record. Each protection is a separate
stand-in bound to the commission, starting revision, manager session and generation,
and the current journal and dispatch control generations.

## Read or recover ownership

[Campaigns](../build/orchestration/campaigns/campaigns.py) replays the immutable admission and decisions for
`campaign/v1/ID`. Supply the short ID, such as `atlas`, to `inspect`. Use `lookup(field, value)`
for `parent`, `frozen`, `seat`, `team`, `workspace`, `folder` or `owner`. Absence from this index
alone cannot establish availability. A new reservation checks the ordinary roster and offers too.

- The permanent commission binds one campaign ID, one parent Q, edition number,
  frozen edition digest and exact starting Git revision. These identities survive closure.
- `members` preserves the admitted roster of two to five teams. Each has one worker
  and one reviewer with distinct seats, owner session digests, last ordinary assignment
  IDs, workspace names and folder digests. `retained` names the teams still reserved.
  The manager has a separate session digest and starts at generation 1.
- `head` is the last decision ID. `history` preserves actors, previous IDs and evidence.
  `generation` identifies the manager tenure. `snapshot` is the ITL journal head at the
  consistent read. These three values answer different questions.
- `state`, `previousState`, `holds` and `outstanding` survive reopening the reader.
  `protected` requires all three protections and no journal or dispatch stop.
  `eligible` also requires active work and no holds.

Admission checks the latest assignments and their confirmed closures, both directions
of session and workspace ownership, pending moves, standing start and parent-Q
reservations, and ordinary delivery commands. Each prior round's worker and reviewer
still identify its standing reservation if the proposal regroups the seats.
Never repair a marker by hand or infer release from inactivity.

### Take in a pair that has done ordinary work

Each ordinary message to a session that has held one of the seats must be [settled](../build/orchestration/campaigns/campaign_roster.py).
What a message asked for comes from its signed text, so give the journal the dispatcher's private store
with `journal.messages = dispatch.vault`. The [dispatch rehearsal](../build/orchestration/campaigns/dispatch_campaign_lab.py) does that.
Only the declared category and round count. The words of a message are never interpreted.

| Message | Settled when |
| --- | --- |
| Withdrawn before anybody saw it | at once |
| Not opened yet, in any state from pending to unknown | It is cancelled, or its recipient has gone on to a later assignment. Then nobody can open it any more. |
| Not opened, a request to close | both partners closed that round |
| Read, a start | Everybody it addresses joined exactly that round with the same session and role, and both partners closed it. The recipient closed after reading. |
| Read, an answer, a question or a request to close | the same, for the round it was about |
| Read, without a category or a round | **never by itself**, a person has to say what became of it |
| Its text or the record of the reading is missing or doesn't fit | **never by itself** |

An acknowledgment adds nothing to the reading, and its absence takes nothing away. An expiry settles nothing.
A person can cancel an expired message that nobody opened. Both partners of each earlier round must have closed it too.
A session that was replaced in the middle of a round has no close of its own, so that round needs a person as well.
An unsettled message stops only a proposal that includes its pair.

### Contain a campaign whose seat has changed

If an owner, a workspace or an assignment no longer fits the admitted roster, `inspect` and all work of the campaign stop.
`inspect(campaign, changed=True)` still shows the last verified state and names each difference under `changed`.
That view is never eligible. With it only the dispatcher can go on, in this order.

1. `pause`, `hold` or `abandon`.
2. `settle` once the campaign is paused or has ended.
3. After the end, `clear` holds and `release` the teams that have not changed.

The changed team stays reserved. Neither its old nor its new session can join, no message can go to it
and no other campaign can take it. When the records agree again, the ordinary release works.
Otherwise a person has to decide.
The task queue, the private head and the writer's reply use the strict view and wait until then.

The [ITL transaction](../engine/work/README.md#what-a-caller-can-rely-on) compares the
journal head read before these observations. It records the event, current pointer and
all changed reservations together. Concurrent changes can require a fresh inspection.
An already commissioned parent Q or frozen edition is a conflict to resolve.
A competing write after inspection can instead invalidate the transaction.
On a lost reply, repeat the identical input including actor, prior ID and evidence.
The returned ID identifies the original decision, even if later decisions have followed.
Inspect again before acting.

## Decide and release

Use `change(actor, campaign, previous, generation, action, evidence, **fields)`.
Pass the exact observed `head` as `previous`. The [rules](../build/orchestration/campaigns/rules/campaigns.py) accept
only the invented dispatcher or the current manager. Evidence references are digests.
Keep reasons, conditions for resumption and message bodies outside the journal.

A paused journal blocks new decisions. While only dispatch is stopped, the fixture
still accepts `pause`, `hold` and `abandon`. These preserve reservations and can only
restrict work. Other decisions wait. Restarting dispatch invalidates the old
protections, so the fixture needs fresh evidence before any work can resume.

| Action | Caller and effect |
| --- | --- |
| `admit` | The dispatcher reserves the entire roster in one call to `admit(actor, proposal)`. The campaign starts inactive. |
| `start` | The dispatcher can activate an admitted, protected campaign. |
| `pause` | Either actor stops new work and retains the prior phase, work, holds and all reservations. |
| `replace` | While paused, the dispatcher gives a new session digest as `replacement`. Ownership changes atomically, the generation advances and the old protections lapse. |
| `resume` | The dispatcher restores the previous phase after rechecking ownership, protections and any [execution grant](campaign-dispatch.md). A revoked grant must first be replaced. Resuming a paused admission still requires start. |
| `open`, `settle` | Record an unresolved `item` digest against a retained `team` while active. Settle by exact item with evidence. Only the dispatcher can reconcile inactive work. |
| `hold`, `clear` | Either actor can record a hold by `item`. Only the dispatcher can clear it. Holds block start, resume, work, consolidation, closure and release. |
| `consolidate` | Either actor freezes new work on an active campaign after reconciling outstanding items. |
| `reopen` | Only the fixture dispatcher through [a settled, failed return](campaign-integration.md#freeze-and-respond-to-line-movement). One correction stays with the original pair. An ordinary membership call cannot reopen. |
| `close` | The dispatcher records closure from protected consolidation with evidence and no unresolved work. |
| `abandon` | The dispatcher can end a nonterminal campaign with holds and outstanding items intact. |
| `release` | After closure or abandonment and reconciliation, the dispatcher explicitly releases one `team`. The final release frees the manager too. |

## Work on a private head

CAM-03 gives a campaign one private branch and one integration workspace. `workshop()` in the
[fixture](../build/orchestration/campaigns/campaign_fixture.py) adds a disposable jj repository with a workspace per seat.
[Branches](../build/orchestration/campaigns/campaign_workspaces.py) takes only a journal with such workspaces.

```python
from factory.rules.campaigns import DISPATCHER
from factory.services import campaign_fixture as lab
from factory.services.campaign_workspaces import Branches

with lab.workshop() as journal:
    branches, manager = Branches(journal), lab.agent("atlas")
    branches.campaigns.admit(DISPATCHER, lab.proposal(journal, ("Ash", "Birch")))
    branches.open(manager, "atlas", "atlas-integration", "0" * 64)
    assert branches.head("atlas") == journal.base
```

See [what survives a cold restore](campaign-restore.md) for an isolated example
that keeps the private head, discarded work and review evidence after the source disappears.

The journal decides where the head is. Each `CampaignBranch` event names the one before it.
In Git `refs/itl/campaign/v1/KEY/head` pins the head and `KEY/pins/REVISION` everything that was accepted or kept.
`KEY` is the digest of the campaign's ID, `campaign_workspaces.ref` gives the whole name.
Checkpoints and promotions push exact revisions to named branches, so these refs stay in the repository.
If the ref and the record differ, `head` refuses. Then nobody can join, catch up, close or record another decision
until the manager has called `reconcile`. It finishes the last recorded step and nothing else.

| Call | Effect |
| --- | --- |
| `open(actor, campaign, workspace, evidence)` | Starts at the commissioned revision, reserves the integration workspace and creates it. |
| `accept(actor, campaign, previous, revision, receipt)` | Moves the head to a merge that the manager has committed on it. |
| `keep(actor, campaign, previous, revision, evidence)` | Pins a rejected or abandoned revision. Then its workspace can move on. |
| `protect(actor, campaign)` | Gives CAM-01's workspace protection while the head is pinned and each reserved workspace is in its place. |
| `survey(campaign)` | Says how each workspace stands, by its last snapshot: `current`, `behind`, `edits`, `conflict`, `private work`, `merge` or `missing`. |
| `retire(actor, campaign, previous, evidence)` | Gives the integration workspace up after the last release. The branch and its pins stay. |

`previous` is the last branch decision, or the admission before the first. Repeating a call returns its first receipt.

**Which line a round has** follows from its assignment, never from a folder or a name.
`join(room, campaign, round)` records a `CampaignRound` with the head it starts from, in the same transaction as the assignment.
The usual `sync` and `close` then use the private head. A partner's revision has to descend from the head of the partner's round.
After release the participant joins an ordinary round and `sync` leads back to the canonical line.
A clean workspace may leave a revision there that the branch or a pin holds. Edits, conflicts and unpinned commits stay where they are.
In an ordinary journal there is only the canonical line.

**Between rounds** each retained team owns both editor workspaces until its explicit
release. The integration workspace stays reserved until branch retirement, even after
the last team leaves. A pause, abandonment, interrupted move or closed round frees none of them.

In a disposable `campaign_fixture.workshop()`, enter
[`campaign_retention.rehearsal(journal)`](../build/orchestration/campaigns/campaign_retention.py) before admission or cleanup.
The [ordinary cleanup command](../build/landing/prune_workspaces.py) then checks campaign
history against the journal head and the reservations for both jj names and canonical
folders. A marker in the disposable Git directory keeps a missing reader from looking
like an empty list. If the reader is missing or disagrees with the journal, restore
it and reconcile through the owning protocol before retrying.

Acquisition and cleanup use the same repository lock. Cleanup checks again inside
the lock before copying recovery files and before and after preserving recordings.
It then removes the folder and forgets a listed workspace last, all under the lock. A competing
allocator retries and verifies the editor homes or vacant integration location
under that lock. All ordinary ownership, merge and recovery checks still apply.

The [recovery check](../llm-dlc/tools/test_prune_workspaces.py) covers both the
directory holding a recovery entry and the resolved destination itself. The first
rehearsal checked ancestors alone and attempted a copy when the destination was
exactly a retained directory. The check records zero copy attempts there and
verifies the bytes at an ordinary destination.

This integration is off outside the fixture. Activation requires a durable enrollment
and a reader in every cleanup process, with all reservation writers sharing the lock.
The guard does not order an ordinary process or queue owner arriving after its last check.

## Use the contract in CAM-02 through CAM-07

For an isolated message path, see [Campaign dispatch](campaign-dispatch.md).
It supports the isolated CAM-04 queue and uses private acceptance stand-ins.

The [executable example](../build/orchestration/campaigns/campaign_fixture.py) produces three views of the
same commission. Its invented references illustrate the interfaces without exercising
dispatch, workspace movement, integration or canonical admission.

- **CAM-02 and CAM-04.** `queue` and `sender` agree on campaign, parent, edition,
  digest, manager, generation, membership head, team, task, attempt, round, phase and
  base. Keep the task ID under its campaign across attempts. A round names a pair's
  assignment. Record outstanding work before offering it. Before each new manager
  effect, call `authorize(actor, campaign, previous, generation, team)` and pass the
  returned cut as `expect` to the same journal's `apply`. A pause or replacement
  between the two invalidates the write. Delivery permissions and actual recipient
  checks remain with CAM-02. Keep campaign deliveries in a distinct event kind.
  The ownership check treats `DispatchDelivery` as an ordinary offer on every read.
  An ordinary sender must include the fixture journal's
  `ordinary_checks` in its issuance transaction, as `Journal.offer` demonstrates.
- **CAM-03.** Inspect retained teams, folder digests, workspace names and manager
  tenure even between rounds. An ordinary join in this journal checks the same
  reservations. A regular Pairs journal has no campaign backend. See [the private head](#work-on-a-private-head).
- **CAM-05 and CAM-06.** In `writer`, a `local-acceptance` identifies an exact
  contribution, review and checks. A `superseded` record identifies the old revision
  and its replacement. Neither a child nor an unapproved descendant is eligible for
  ordinary admission. Only the distinct `canonical-return` identifies the combined
  candidate, expected canonical base, current included receipt digests, review and
  submission. The canonical writer still checks those facts and records its own
  admission. No example or membership decision establishes ancestry or admission.
  See [how a finished campaign lands once](campaign-admission.md).
- **CAM-05.** Use [the tested private head](campaign-integration.md). The underlying CAM-03 fixture checks
  the merge commit and the `local-acceptance`. It checks the receipt's scope, manager
  generation and membership, that the base is a head which the worker's round really had,
  and that the merge contains the contribution and descends from the current head. It refuses mainline
  commits that the branch hasn't recorded, and everything else besides the merge commit that the receipt doesn't name. A newer mainline comes in by a `mainline-acceptance`,
  which `campaign_fixture.rebased` shows. Its `expectedHead` is the current head and its `revision` the merge itself.
  CAM-05 judges the verdict and the checks. `accept` only stores the digest of the receipt.
- **CAM-07.** Reuse `rehearsal`, `proposal`, `example` and the isolated declarations.
  Replace the stand-ins with the reviewed components before drawing conclusions
  about the complete workflow. Keep ordinary journals outside the exercise.
