# CAM-05 · tested private history · 27 December 2026

At `c2ba61af9c9bfb2f8c9883d1611d89ac10524ac6`, the [workshop](../../factory/campaign-integration.md)
ran with two invented pairs, a real disposable jj and Git repository, a private
integration workspace and an ITL Work journal. The membership protections, actors,
delivery observations and writer disposition were synthetic. No canonical writer,
checkpoint, dispatcher, job or real campaign ran.

## A local receipt

One of three private advances was recorded before the manager lost its reply.
The queue refused to continue while its pin was missing. A fresh client found
the committed decision, finished the pin and returned this ID on two retries.

| Field | Recorded value |
|---|---|
| Advance event | `42ccab37a2f3fd04ee7704ef49e12dc14f9a88bfe45e82df3272752c0d4186aa` |
| Previous head | `4bee37b59b849f88e2c323f25bee49c26936a131` |
| Tested head | `be6af02a3ee7b8ddf5ab2b597b3a845f808bfc60` |
| Local receipt digest | `8a4f5bb3f87c3e0fc039c51764d3cd1d1abd24c2e0c72afca6d9d9c993040880` |
| Result | `units` and `whole` passed on the tested head |

The exact local receipt was

```json
{
  "attempt": 1,
  "base": "4bee37b59b849f88e2c323f25bee49c26936a131",
  "campaign": "atlas",
  "checks": "3482f7f733b895b06f72e264717130e682d617150fbf843f45fff46085fddab8",
  "edition": 1,
  "frozen": "766b9c30eabe5d5ea6cf3ccc25462aa67f52be7e9d8655299943e5d18bb9e907",
  "generation": 1,
  "kind": "local-acceptance",
  "manager": "a3020068cd51468c5c5c22023fcfe90db657e4be96a6b3dc1c0a424fea61f9c7",
  "membership": "982a0f2ceb484d3e2dff360bbfde7483ce020345c5cd6b7f4f2a21cac8572c55",
  "parent": "Q801",
  "phase": "part",
  "review": "ad77a3ae737b3ad824bc76f9736d8c4a021286b615cac17d283fe3cdba0939a4",
  "revision": "c508f476146169859a4458291f8fb73c9061114a",
  "round": "one",
  "task": "atlas/task/units",
  "team": "Ash",
  "version": 1
}
```

The advance also named the trial, members, named outcomes and both heads.
The fixture removed the disposable repository and journal afterwards. These
identifiers illustrate the relationships and grant no authority.

## Merges and recovery

Ash supplied five units. Birch supplied a rate of three from the same starting
head. Each edit passed alone. Git combined them without a conflict, but the
product exceeded the limit of ten. The branch stayed at Ash's accepted head.
Birch supplied a newly reviewed rate of two. That combination passed.

After the first freeze, an invented ordinary change set the pace to three.
Five units at that pace broke the units check. The combined return was stale.
An uncertain writer reply prevented reopening. Once the writer reported
refusal, the manager still could not reopen. The dispatcher reopened units
once. A fresh round for Birch was refused. Ash reduced units to three, the
repaired combination passed and the original rate receipt remained current.
The new freeze required a new independent verdict.

There were five trials, three advances and one reopening. The disposable
canonical parent remained at the ordinary edit, with zero writer refs and
zero ordinary deliveries. The prospective combined revision was
`017802a1714c3f64f88e946f2b3016566ad63857`.

[Focused checks](../../factory/test_campaign_integration.py) also distinguish
a textual conflict, a missing check, late evidence, a hold during acceptance
and a moved line before the first freeze. The [saved case](../../replays/campaign-integration/made-up-correction.json)
shows the dispatcher decision with and without an established refusal.
The [rehearsal](../../build/orchestration/campaigns/campaign_rehearsal/README.md) still needs the
real adapters and CAM-06 exclusion before it can demonstrate the workflow.

## Findings after handoff

The independent reviewer observed these six failures at
`10bb87009f29d5ac0a137947d4946af13dc28083` in the disposable workshop.
All six new guards failed on those rules in `413caf49b3f348d3a5e01da5eb4c49f3`.
All six passed on the repaired rules in `08a0909185ec4b39b2b0b5b48c6d36d1`.

### Pause between record and pin

A retry moved the private ref during a pause or hold after Work had already recorded the advance.
Check current authorization before every pending move and recheck the exact input after resume.

### Status after acceptance

A later working status by an accepted pair prevented unrelated work and the final freeze.
Preserve accepted evidence across routine status updates and still detect a different final submission.

### A second line change

A compatible descendant of the failed incoming base made the only authorized repair unusable.
Test the same correction against a newer descendant and bind fresh approval to it.

### Unreceived correction

An uncertain correction assignment could not be reconciled after confirmed withdrawal.
Keep the reservation until verified withdrawal and let the responsible pair take a fresh attempt of the same correction.

### Interrupted automatic merge

An interruption between creating and committing a clean merge stopped all later trials.
Recover an interrupted automatic merge only when its parents and untouched tree are known.

### Unavailable checks

A check exception escaped the trial and check output could strand the integration workspace.
Record check exceptions as unavailable and isolate any output from the integration workspace.

## Rehearsal with a pause and a second line change

At `110c19c085e40b1888d6656984f49f2f6967e257`, the manager lost the reply
after the Work transaction but before the pin moved. The dispatcher paused
the campaign. A reopened manager and the dispatcher both tried recovery.
Neither moved the ref. The queue refused to release dependencies. Cedar,
an unrelated ordinary pair, received a pending delivery command in the
disposable journal. No message left the fixture.

After authorized resume the manager rechecked the original named checks and
completed the one pending pin. Two retries gave the same advance event
`e79939b6b93b` (prefix). A later writer refusal arrived during a second
pause and stayed recorded. The dispatcher could reopen only after resumption
and renewed evidence. The failed additive base change affected Ash alone.
A two-commit correction passed against a further descendant. The final
combined candidate `ae8f01ae522c5d08ae2be1d1717e3d78f08c919c` kept the
same Birch receipt and needed another positive verdict. Neither the
manager nor a queue settlement moved the disposable canonical line.

## Further recovery findings

The independent reviewer observed three more failures on
`110c19c085e40b1888d6656984f49f2f6967e257`. The same code was in the second
handoff `ceab979b4a2f2e7853e3f3d1e07ba9228d17ecb8`.
All three new guards failed in `a22949368c7b40cbbb67d5bc928d21df`.
They passed in `48418bf9327b442189855c7fd9881673` after the changes.

### Successor recovery

Replacing a manager during an interrupted move prevented the new manager from finishing the recorded decision.
Allow the new authorized manager to reconcile the same decision after restoring protections and validating its evidence.

### Abandonment with a pending pin

An interrupted advance prevented close, release and retirement after dispatcher abandonment.
Let the dispatcher reconcile the recorded pin for terminal cleanup without granting any new work.

### Later closed handoff

A different final report after acceptance made the prior contribution unusable even after both members closed.
Keep the accepted contribution and disclose a later closed handoff as outside that acceptance.

## Settled answer in the rehearsal

LAB reported a failure of the general rule coverage check on
`99ff95216c6cde9f0ab8c6c1d9ccc9754643f089` and the preceding handoff.
The direct check of the unknown outcome ran, but the scenario table never
reached the new refusal for changing a settled outcome. The worker's quick
selection had omitted that coverage check. LAB reported 20 of 21 passing
before adding a contradictory second answer and 21 of 21 with that case.
