# Campaign membership v1

CAM-01 is available **only in isolated tests**. The [fixture](services/campaign_fixture.py)
creates a disposable Git repository, ITL Work journal and invented participants. It accepts no
checkout or state directory. Its [event declarations](services/campaign-events.toml) stay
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

[Campaigns](services/campaigns.py) replays the immutable admission and decisions for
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
A non-withdrawn delivery for an owner
is conservatively unresolved here. A receipt alone cannot show whether work was taken.
Where an owner changed or the journal disagrees with its claims, stop and reconcile
the evidence. Never repair a marker by hand or infer release from inactivity.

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
Pass the exact observed `head` as `previous`. The [rules](rules/campaigns.py) accept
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
| `resume` | The dispatcher restores the previous phase after rechecking ownership and protections. Resuming a paused admission still requires start. |
| `open`, `settle` | Record an unresolved `item` digest against a retained `team` while active. Settle by exact item with evidence. Only the dispatcher can reconcile inactive work. |
| `hold`, `clear` | Either actor can record a hold by `item`. Only the dispatcher can clear it. Holds block start, resume, work, consolidation, closure and release. |
| `consolidate` | Either actor freezes new work on an active campaign after reconciling outstanding items. |
| `close` | The dispatcher records closure from protected consolidation with evidence and no unresolved work. |
| `abandon` | The dispatcher can end a nonterminal campaign with holds and outstanding items intact. |
| `release` | After closure or abandonment and reconciliation, the dispatcher explicitly releases one `team`. The final release frees the manager too. |

## Use the contract in CAM-02 through CAM-07

The [executable example](services/campaign_fixture.py) produces three views of the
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
  reservations. A regular Pairs journal has no campaign backend.
- **CAM-05 and CAM-06.** In `writer`, a `local-acceptance` identifies an exact
  contribution, review and checks. A `superseded` record identifies the old revision
  and its replacement. Neither a child nor an unapproved descendant is eligible for
  ordinary admission. Only the distinct `canonical-return` identifies the combined
  candidate, expected canonical base, current included receipt digests, review and
  submission. The canonical writer still checks those facts and records its own
  admission. No example or membership decision establishes ancestry or admission.
- **CAM-07.** Reuse `rehearsal`, `proposal`, `example` and the isolated declarations.
  Replace the stand-ins with the reviewed components before drawing conclusions
  about the complete workflow. Keep ordinary journals outside the exercise.
