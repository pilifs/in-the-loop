# Ordinary landing eligibility in isolation

The [watcher gate](../build/landing/service/watcher_gates.py) evaluates one exact ordinary Pairs handoff.
It has no command, live reader, signing key, grant provider, service or submission path.
It changes nothing about the [manual writer](../llm-dlc/specification.md#local-commit-writer),
[Pairs](pairs.md) or the [dark run](README.md#the-dark-run).

## Two decisions for one attempt

The first answer is provisional. Only the writer's own checks can admit a revision.
The second answer is an additional predicate for the writer to call under its admission
lock. A successful predicate returns `None`. Every refusal returns nonempty text.
The callback is consumed on the first call, including a refusal. Rebuild the result and
examine again on every retry, even if only the attempt or the expected line changed.

The [fixture](../build/landing/service/watcher_gate_fixture.py) supplies invented inputs for the collector,
exception desk, runner and checkpoint checks. This example never calls a writer.

```python
from factory.services.watcher_gate_fixture import example, hold
from factory.services.watcher_gates import examine

trial = example()
plan = examine(trial.proposal, trial)
assert plan.report["disposition"] == "eligible"
hold(trial, original=trial.proposal["revision"])
assert plan.fence(trial.request)
assert plan.last["reason"] == "holds.active"

trial = example()
trial.facts["orders"]["pushStop"] = True
plan = examine(trial.proposal, trial)
assert plan.fence(trial.request) is None
assert plan.last["checkpointing"] == "blocked"
```

For actual Git objects use the [disposable lab](../build/landing/service/watcher_gate_lab.py) with
the same API. It initializes a new bare repository below the caller's scratch folder
and reads immutable objects with replacement disabled. It never checks out a tree.
Run the examples under the test isolation described in the [results](../llm-dlc/loops/watcher-gates-results.md).

```python
from factory.services.watcher_gate_lab import Lab
from factory.services.watcher_gates import examine

with Lab() as lab:
    line = lab.commit({"docs/trees.md": "old"})
    hidden = lab.commit({"docs/CLAUDE.md": "old"}, line)
    tip = lab.commit({"docs/trees.md": "new"}, hidden)
    trial = lab.example(line, tip)
    assert examine(trial.proposal, trial).report["disposition"] == "review"
```

## Consumers and fields

- **Collector.** Pass the exact scope into an examination. A desk match does not
  establish a clear verdict. Version 1 names `repository`, `team`, `round`, `phase`,
  `base`, `edition`, `assignment`, `reviewers`, `handoff`, `revision`, `expectedLine`
  and `scope`. The Pairs repository ID has 32 lowercase hex digits. The worker assignment
  and the sorted complete reviewer roster contain 64-digit event IDs. Report and
  decision events can have 32 or 64 digits. Revisions are full Git IDs. The scope
  is `factory.base.refs.key` of the object containing team, round, phase, base and
  edition. An unknown edition cannot qualify. The current expected line stays
  separate from the reviewed range.
- **Verdict.** Each trusted response includes `reviewerAssignment`, `review`,
  `reportDigest`, `decision`, `disposition`, `limitations`, `blockers` and `reasons`.
  Every named reviewer must be current and clear, with no blocker. Limitations
  are counts. The overall verdict must also be clear and have `nextCheck=true`
  and `authorized=false`. The series digest is the key of the trusted version 1
  receipt containing repository, base, revision, scope, status, run and complete.
- **Exception desk.** Match identity and the `evidence` digest of the facts.
  `observation` identifies a single fresh capture. A failed collection can lack
  a digest. Use `reason`, `owner`, `next` and `violationScope` for recovery.
  `revision` stops that revision and its dependents. `group` stops the entire
  selection. Reassess independent work separately. `none` accompanies a passing
  assessment. No private report or exception text is forwarded.
- **Runner.** Bind `writerRepository` to the writer baseline's own identifier.
  The request's `repository` and the barrier belong to that store. Verify
  the mapping between the two repositories independently. Their IDs need
  not coincide. Bind the selection to generation, control ref, policy, grant,
  candidate, tree, submission and attempt. Use the exact `SubmissionRecorded`
  body that the writer will see. Keep the writer's original scope, owner,
  selection, generation, held-history and admission checks. Fail on any old
  fence reason before considering the additional predicate. Never infer success
  from an earlier eligible report, a receipt for another attempt, or an empty
  list returned on failure.
- **Checkpoint.** `checkpointing=blocked` includes a remote-only stop.
  `separate` still requires independent [checkpoint checks](../llm-dlc/specification.md#checkpoints)
  on an actual admission. Every gate report carries `authorized=false`.

## Rule and evidence matrix

The [rules](../build/landing/rules/watcher_gates.py) take exact typed records. An empty exclusion
list must be positively attested. Missing facts never mean an empty list.

| Trusted observation | Test at examination and again at the writer | Failure and extent |
|---|---|---|
| Writer and operator | Match repository, line, control generation, policy, active approval for the proposal, time window and complete current orders. Check freeze, local and remote stops, cancellation and any required idle interval. | Wait on freezes and idle time. Missing global facts block the group. A push-only stop leaves local checks possible. |
| Current Pairs membership and verdict | Reconcile the head, sequence, worker handoff, round, reviewer IDs, evidence and exact passing series. | Wait on outstanding work. Refer nonaffirmative decisions to the watcher. Missing or mismatched evidence blocks this revision. |
| Installed hold inquiry | Require the pinned installation, exact `holds --json` invocation, success, no diagnostic and complete unambiguous output at each probe. | Failure, truncation or contradictory history blocks the group. |
| Original starts and personal releases | Reconcile the complete historical inventory against that output. Match window, batch, team and round. Check the original worker, handoffs and every ancestor independently of any displayed current revision. | A matching unresolved hold waits for Filip. Unrelated work needs affirmative independent ownership. An absent historical row never releases a hold. |
| Git and owner records | Compare all incoming commits and each parent, the exact direct join and the combined result. Include earlier preparations before rewrites. Check never-land, wait pins, superseded editions, replaced history and held results. | Hidden proof, setup, campaign and job ownership requires its own route. Missing provenance blocks this revision. |
| Path coverage and resolutions | Require a trusted scope and a classification for every changed path. Examine both endpoints of a rename and both modes, even through reversions. Include every helper output, also when no conflict was printed. | Protected, uncertain or out-of-scope work goes to review. Only established generated outputs and the rendered cost inventory may be resolved without judgment. |
| Preview | Match the request and object inventory. Require a successful integrity scan, exact trace bindings and verified custody, owner checks and current held-line checks. | Missing or failed evidence blocks this revision. Unknown or unresolved guard advice goes to review here. Advice remains advisory in the manual writer. |
| Final observation | Confirm a coherent, current capture, compare the actual writer input and recheck deadlines. | An unstable cut or unavailable reliability guarantee blocks the group. Any changed attempt needs a new plan. |

When present, the writer's `mode.campaigns` must be a sorted list of distinct
campaign keys. The request comparison covers the entire list. An enrollment
alone leaves unrelated work eligible. Both the writer's campaign check and
the gate's independent provenance check must still pass.

The [path classifier](../build/landing/service/watcher_gate_paths.py) consults the admitted
maintenance service's folder list, source predicate and required modules, the
trusted protected-name definitions and the merge resolver. The runner supplies
its own complete executable source set. Permission changes, links, service and
job definitions, instructions, approval lists, redaction decisions and the
checking code are outside this pilot. Even this implementation changes
maintenance sources and needs ordinary human review. The approved pilot
roots in `writer.pilotPaths` and the permitted work paths in `paths.allowed`
are separate. Ordinary files must meet both. The example uses only `docs`
as a pilot root. The operator has chosen no live roots here. A helper that
can merge a journal, finding or brief gives the watcher no extra authority.
Git compares both parents with their merge base. A shared change to one
of those paths goes to review even when the helper inventory is empty.
Inside `llm-dlc/loops`, only a direct `NAME-results.md` with a valid run name
can pass as ordinary work. Prompt templates stay protected even with this
suffix. The approved roots, ownership, mode and other exclusions still apply.
A result page changed on both sides needs review because the writer detects
a durable brief by the contents at the merge base, irrespective of its name.
When the pair merges the line into its own work, compare that merge with
the admitted parent. Earlier private commits still count.

## Trust boundary and open integration work

A proposal is a selector. Only a trusted process running the admitted code may
supply `Evidence`. It must not import a candidate module, read authority from
a producer checkout, or accept a producer's list of changed paths. The fixture's
approval, Pairs cut, classification, original handoffs, releases and custody
are stand-ins. A digest is an identity check, never proof of the supplier.

The runner needs an examination point **after** the writer has frozen the
exact request and **before** it calls admission. The existing submission
wrapper exposes only the final fence. Its signature alone cannot supply both
checks. In the fixture, `approved` and `subject` represent a trusted evaluation
of coverage by a pre-existing operator grant at that point. A future trusted
grant reader would compare the actual repository pair, teams, paths, clock,
policy and frozen attempt with the verified grant, then bind its answer to
the complete proposal. The runner cannot issue or enlarge the grant itself.
An advanced tip asks the runner for a new plan. A revision already included
asks it to recover and verify the receipt.

Each `read(name, probe)` must collect anew and return version 1, the exact
probe, observed UTC seconds, `complete=true` and the corresponding `value`.
The complete example spells out the records. `current(probe, observation)`
must verify the entire observation against all owning sources, including a
concurrent hold or cancellation. In the final call the guarantee must extend
through the writer transaction. A check followed by an unlocked gap is
insufficient. If the dispatcher, operator or writer cannot provide that
guarantee, return false and keep landing manual.

Before any live pilot the operator must define and supply the grant, policy,
trusted installation and runner identities, operator-owned exclusions and
freeze state, idle requirements, evidence age and any checkpoint restrictions.
The runner must supply the exact result before the last check, the complete
set of helpers and verified bindings, the current original hold history and
the actual frozen request. The existing preview display alone lacks these facts.
The installed dispatcher is the authority for its result. The historical
adapter must verify an exact personal lift under the original signature scope.
There is no lift operation here. Publication, activation and campaign admission
remain separate decisions.
