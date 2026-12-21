# Ask what a change would disturb

Install [one binary](../cli/README.md#install-one-binary). In your script directory run `itl python .`.
This creates the matching [client](itl.py) using just the installed binary and refuses to overwrite an existing file.
Use Python 3.11 or later and keep `itl` on `PATH`. No third-party packages are required.
From this checkout you can also set `PYTHONPATH=engine/python` to use the examples and optional sharing module.

To [record application events and install reactions](events.md), run `itl python --events .`.
That exports `itl_events.py` alongside the analysis client. Start with a word count or
[build a check from tool results](events.md#build-a-check-from-one-recorded-turn).

For session inputs, transformations and competing interpretations, [investigate a decision](inference.md).

## Try a review without a project or provider

```python
from itl import Claim, History, Node

steps = [
    Node("test", kind="measurement", basis="worker receipt"),
    Node("prompt"),
    Node("review", ["test", "prompt"], basis="shared conversation"),
]
claims = [Claim("published finding", evidence=["test"], context=["review"], verdict="refuted")]
with History(steps, claims, revision="example/v1") as history:
    change = history.fork(["prompt"]).verify()
    print(change.summary())
    print(change.reusable("published finding"))
    print(list(change.explain("published finding")))
    print(change.experiments())
```

The test remains usable. The path from `prompt` to `review` reopens the publication decision.
The historical verdict stays refuted. How a new reviewer would answer remains unknown.
Try withholding the measurement too with `history.fork(["prompt"], withhold=["test"])`.
The same claim is now both reopened and incomplete.

To decide what to try next, [compare two ways to rebuild a report](#which-way-of-rebuilding-a-file-would-help)
when the cheaper one relies on the input under review.

## Should two projects share a conversation?

An editor can test a different grouping before starting another review.
Here two projects share one conversation. The first project asks for a check, waits through another review, then returns to cite the result.

```python
from itl import Claim, History, Node

turns = ["ask", "other", "cite"]
steps = [Node("ask"), Node("test", ["ask"]), Node("other", ["ask"]),
         Node("cite", ["other", "test"])]
with History(steps, [Claim("published", ["test"], ["cite"])], revision="shared/v1") as h:
    split = h.partition(turns, group_by=lambda n: "B" if n.id == "other" else "A")
    print(split.path("published", "other", original=True))  # ('other', 'cite')
    print(split.inputs["cite"])                          # ('test', 'ask')
    print(split.edits_for("published"))                   # ('ask', 'cite')
    print(split.migration.status("published"))           # reopened
    h.check(split.receipt(), expected=split.question)
```

Give `partition` the ordered turns of **one** conversation. Each must directly require its immediate predecessor exactly once.
You attest that this edge carries the conversation. Use `keep=["cite"]` when the same edge also represents an independent dependency.
For example, an explicit summary written by the other reviewer still depends on that review.
All inputs outside the context chain, including returned results, stay in place.
Each new context comes from the last earlier turn with the same group label, or starts fresh.
The receipt pins the labels for this history. Separately check the grouping code against decision-time inputs before using a rule elsewhere.

By default each turn is a separate hypothetical edit. Try `edits={"lower effort": ["other"], "both": ["other", "ask"]}`.
`split.exposed("lower effort")` returns the claims reached through **any** input in that scenario.
Use `original=True` for the shared session. `split.summary()` counts each scenario and claim pair once, including incomplete claims.
`split.incomplete` keeps all historical gaps and any `withhold` omissions, even if an edge disappears.
Omitted claims are counted separately. For large comparisons, group scenarios into batches of 64.
The reader allows up to 1,048,576 claim words per matrix, one word per claim per batch.

**Adoption itself changes the inputs.** `split.migration` is the verified impact of changing the boundaries on the recorded history.
The example still needs a new citation decision. The smaller exposure describes a future workflow with those dependencies,
assuming the same set of decisions and outputs exists. It cannot tell you which result the next reviewer will choose.

### Follow a recorded conversation

After the [three local commands](../cli/README.md#what-if-we-started-a-separate-conversation),
run this in the same shell with `itl.py` on the Python path. Use `itl python .` to install it in an empty script directory.

```sh
python3 - "$other" "$cite" <<'PYTHON'
import sys
from itl import History

other, cite = sys.argv[1:]
with History.local() as h:
    turns = h.conversation(cite)
    split = h.partition(turns, group_by=lambda n: "B" if n.id == other else "A")
    print(split.path(cite, other, original=True))  # (other, cite)
    print(split.path(cite, other))                 # ()
    print(split.migration.status(cite))            # reopened
    h.check(split.receipt(), expected=split.question)
PYTHON
```

`conversation` follows declared predecessors back to the first observed turn in this chain.
It refuses IDs with no conversation evidence. A different branch can share a prefix.
With declarations present, `partition` checks every adjacent pair against them.
It automatically keeps a second use of the predecessor and preserves separate file dependencies.
A previous turn that was pending at a pick contributes its completion to later turns while the pick keeps its original view.

For a custom history, add `continuations=[Continuation("cite", "other", also_used=True)]` to mark an existing dependency.
For a distinct completion, supply `receipt="done"` and have the consumer depend on `Node("done", ["other"], kind="completion")`.
The v5 inventory pins these roles. An older inventory without declarations still accepts a caller-supplied chain and `keep`.
For a mixed journal, select the older revision with `at` to replay an earlier manual study.

### Where should we start fresh?

A shared conversation can branch. Starting fresh before a fork can isolate several conclusions at once.
In this example losing the shared preparation costs more than restarting both reviewers.

```python
from itl import Claim, Continuation, History, Node

steps = [Node("edit"), Node("prep", ["edit"]), Node("A", ["prep"]), Node("B", ["prep"])]
links = [Continuation(step.id, step.needs[0]) for step in steps[1:]]
with History(steps, [Claim("report", ["A", "B"])], revision="team", continuations=links) as h:
    print(h.isolate(["edit"], preserve=["report"]).starts)   # ('prep',)
    plan = h.isolate(["edit"], preserve=["report"], costs={"prep": 3, "A": 1, "B": 1})
    print(plan.starts, plan.cost)                            # ('A', 'B') 2
    print(plan.exposed, plan.incomplete)                     # frozenset() frozenset()
    print(plan.migration.status("report"))                   # reopened
    h.check(plan.receipt(), expected=plan.question)
```

The default offers each declared conversation edge at unit cost, excluding those also used independently.
Supplying `costs` offers only the listed consumers. Prices must be positive 32-bit integers.
A fresh start removes just the previous conversation input. No inputs are added. This differs from resuming an earlier turn with `partition`.
Supply all edits to insulate against at once, including those downstream of other edits.

Rust minimizes total price over all subsets of these individual links. Python verifies the lower bound from a flow
on the original dependencies and checks exposure independently by forward replay.
If the first optimum would retain a changed input, `plan.blocked` identifies its starts, turn and input.
The solver looks for a usable alternative at the same price. Check `plan.prepare()` before launching.
`plan.cost == 0` means no edit reached a protected input. `plan.cost is None` means separation failed.
In that case `plan.bypass` traces one remaining path, `plan.migration` is absent and `plan.exposed` assumes every offer was taken.
Check `plan.incomplete` separately for missing evidence, including `withhold` omissions.
Only the graph structure is being compared. A new turn needs fresh support and may discover different work.
Before deploying a rule, check that it selects these boundaries using facts available before each launch.

### Did the new runs follow the plan?

With a [recorded split and a new invocation](../cli/README.md#did-the-fresh-start-keep-the-required-inputs),
pass the earlier and later journal heads and the four invocation IDs to a script.
The example assumes one proposed start. For a larger plan, name every proposed turn once in `attempts`.

```python
from itl import History

def check_start(parent, end, edit, protected, turn, attempt, directory=None):
    with History.local(directory, at=parent) as h:
        plan = h.isolate([edit], preserve=[protected])
        attempts = {turn: attempt}
        review = plan.observe(attempts, at=end)
        print(review.starts[turn])
        print(review.restored, review.after.status(protected))
        return plan.check(review.receipt(), attempts=attempts, at=end)
```

`observe` checks the original plan and the one-to-one correspondence before comparing declarations.
`review.before` includes both the edit and the cost of adoption in reopened outcomes.
`review.after` adds only qualifying output comparisons. Both count the original claims.
Follow `review.after.support(protected)` to inspect new dependencies. Inspect `review.trial.evidence`
for the complete list of selected later steps, including unexpected prerequisites.
The returned trial's worker is closed. Use `with review.trial` for further forks.

A row in `review.starts` separates declared inputs, instruction comparison, outcomes, source support and file equality.
A gap or unconfirmed launch leaves the comparison unresolved. Two absent instruction observations are reported as unobserved.
Outcomes are JSON strings as in local claim verdicts. Matching declarations do not establish program identity or a fresh provider session.
Retain both journal heads, the intended question and mapping separately. A recipient can reconstruct the plan,
check its receipt with `h.check`, then call `plan.check` against the later journal. A different mapping or plan fails replay.

### Which files can we carry into a fresh start?

Suppose the first review read a file and the next turn continued the conversation.
Starting the second turn without its predecessor might lose the measurement.
Ask which producers supplied files to the removed context, then require specific files in the new turn.

```python
with History.local(at=parent) as h:
    plan = h.isolate([edit], preserve=[checker])
    turn, = plan.starts
    print(plan.handoffs(turn))
    revised = plan.with_inputs({turn: [producer]})
    h.check(revised.receipt(), expected=revised.question)
    # After an independent invocation with --input PRODUCER FILE
    result = revised.observe({turn: attempt}, at=end)
    print(result.starts[turn].missing_inputs, result.restored)
```

Use producer IDs throughout. A handoff is an **additional** file, never a replacement for retained dependencies.
`with_inputs` takes the complete mapping of additional files for this proposal.
It changes the question pin. Use `plan.check` on the chosen version to reject an answer for the other.
The candidates are complete `bytes/ID` artifacts upstream of the removed context.
A pending candidate's eventual output does not qualify merely because a choice saw its start.
Files already read directly by the turn are excluded.
Every proposed file must survive both the original edit and the migration, including all omissions.
Adding only these edges leaves the minimum start count or price and future reach unchanged.
It does not predict the cost of handing over files, guarantee they will still be available or grant permission to send them.

### Prepare one experiment for another worker

Use a [private snapshot](../cli/README.md#replay-privacy-and-removal) to prepare a request offline.
Here `edit` and `check` name local invocations. Add `with_inputs` before preparation if a turn needs a handoff.

```python
from itl import History

with History.local(snapshot, at=parent) as h:
    plan = h.isolate([edit], preserve=[check])
    request = plan.prepare()
    with request_path.open("xb") as f:  # private directory
        f.write(request.receipt())
    print(request.pin, request.attempts)
```

Keep the SHA-256 pin independently. The worker can also receive a request from
[`itl impact --prepare`](../cli/README.md#check-the-plan-before-launch).
The worker replays the proposal on the original project. This example uses the three-turn citation with no selected files.

```python
import subprocess

with History.local(at=parent) as h:
    request = h.request(request_path.read_bytes(), expected=pin)
    print(request.status(request_path)["starts"])
    turn, = request.plan.starts
    argv = request.command(turn, ["true"], request=request_path)
    # Only the worker decides whether to execute this program.
    subprocess.run(argv, check=True)
    result = request.observe()
    print(result.trial.branch.revision, result.restored)
```

`command` builds a list of arguments without running it. To pass files, use `files={producer: path}` with **original** producer IDs.
If another start replaces that producer, supply the new file. The client redirects the ID and keeps duplicate declarations.
Supply `instructions=path` and `output=new_path` when called for in status.
The binary replays the minimum, checks the current bytes against the declarations and requires a new local session before recording the start.
It records the request pin in that group. Use `request.status(request_path, at=end)` to reconcile uncertain or partial attempts.
A recorded attempt is spent, including a failed launch.
`request.progress(at=end).successful` counts only independently checked zero exits with required outputs.
`progress.blocked` maps consumers to the failed prerequisite attempts that can no longer supply their files.
After a confirmed failure, `successor = request.successor(at=end)` prepares one [checked successor](../cli/README.md#recover-after-a-failed-prerequisite).
Retain its receipt and pin separately. It refuses uncertain work and leaves the original result intact.

Preparation needs a nonempty minimum on a local history. Use invocation or pick IDs as edits.
Withheld inputs, incomplete selected starts or protections, and retained inputs that depend on a change outside the remapping block preparation.
Each launch allows 4,092 dependency declarations. The request is limited to 1 MiB. The host also limits command argument sizes.
Use `plan.prepare(attempts)` to supply your own distinct new IDs. Preparation checks the pinned parent for every occupied record ID,
including session and completion IDs outside the graph. A later reservation can still prevent launch.
Changing which proposal a recorded attempt belongs to is refused.
The request path is optional for `status`, `progress` and `check_progress`. Omit it to check the in-memory proposal.

On return, give the reviewer the updated snapshot, the end head and `result.receipt()`.
Open the new snapshot at the original parent, load the request against the original pin, then call
`request.check(receipt, at=end)`. The review checks every recorded request, including starts that have yet to finish.
File equality, declaration agreement and regained support are separate findings.
For a retrospective comparison without prelaunch commitments, use [`plan.observe`](#did-the-new-runs-follow-the-plan).

### What can we defend while work is pending?

Inspect a partially completed request against any journal head from the parent onwards.

```python
with History.local(snapshot, at=parent) as h:
    request = h.request(request_path.read_bytes(), expected=pin)
    progress = request.progress(request_path, at=checkpoint)
    print(progress.after.summary(), progress.restored)
    for claim in request.plan.preserve:
        print(claim, progress.after.status(claim), list(progress.after.explain(claim)))
    print(progress.outstanding, progress.unconfirmed)
    request.check_progress(progress.receipt(), request_path, at=checkpoint)
```

`outstanding` names original turns with no recorded attempt. `unconfirmed` names turns with a start and no completion.
Read `progress.starts` for the declarations, outcomes and output comparisons of all recorded attempts, including gaps.
The comparison keeps the entire intervention and original claim set while attaching just their available evidence.
If any ID belongs to other work, inspect `request.status` to see the conflict.
The progress receipt has a separate format, even after all attempts have returned. Use `request.check` for the full review.

### Which experiments fit the remaining budget?

Assume the prices you assigned to fresh starts also describe what each new attempt costs.
With a default request each attempt costs one. Pass **only the budget still available**.

```python
with History.local(snapshot, at=parent) as h:
    request = h.request(request_path.read_bytes(), expected=pin)
    offer = request.plan_next(4, at=checkpoint)
    print(offer.progress.after.summary())        # observed, including incomplete evidence
    print(offer.cost, offer.potential)           # conditional on the required matches
    for turn in offer.ready:
        print(turn, request.attempts[turn])
    for claim, need in offer.needs.items():
        print(claim, need.starts, need.matches, need.blocked)
    print(offer.curve)
    request.check_next(offer.receipt(), budget=4, at=checkpoint)
```

The proposal maximizes the number of **additional protected outcomes** that would regain support,
then minimizes spend. The search is over subsets of unrecorded attempts from this request.
The comparison always keeps the full intervention, even if you can afford only part of the work.
`minimum_for_gain` is the cheapest possible improvement, or `None` if no remaining starts can help.
`curve` pairs each improving spend with the best additional count through the supplied budget.
The selected sets at adjacent points can differ. To see another set, call `plan_next` at that price.

For each outcome, `need.starts` includes every new prerequisite. Only `need.matches` must reproduce the old bytes.
For example, an audit might need a fresh comparison as input. A change in that file can block a check of the
comparison while the new audit still produces identical bytes. A check requiring both files loses that option.
Look at `need.blocked` for the original turn IDs and reasons. An empty requirement with no blocker means the outcome already has support.

`selected` contains the proposed work in original start order. `ready` contains the subset without pending prerequisites.
These are original turn IDs throughout. The caller still chooses the command and decides whether to run it.
An unconfirmed attempt needs reconciliation. A recorded failure stays spent.
No elapsed time, likely success or actual cost is inferred. A different price schedule requires a different request.
On a search limit the optimizer refuses to certify an answer. Reduce the budget or focus a new request on fewer outcomes.

The receipt binds the exact progress, budget, prerequisites, barriers and selected work.
Check it against the same request, observed head and budget. After another result arrives, ask again at the new head.

### Return a different proposal

Choose the checks you want to recover. The engine can recommend a different set under the same budget.
Start from the verified `offer` above and the ID of a protected outcome that still needs work.

```python
choice = offer.choose(check_id)
print(choice.cost, choice.ready, choice.matches)
print(choice.potential, choice.extra)
saved = choice.receipt()

# The author opens their own copy of the request and journal
checked = request.plan_next(4, at=checkpoint).check_choice(saved)
```

`choose(*goals)` requires a nonempty set of distinct, unblocked outcomes with outstanding work and refuses overspending.
`selected` includes all new prerequisites. `ready` identifies which of them could start first.
Only `matches` must reproduce the corresponding old bytes. Those matches could restore all of `potential`,
including equivalent requirements on unselected outcomes. The same launches could help `extra` if additional files also match.

The [browser and CLI](../cli/README.md#check-a-returned-proposal) exchange the same canonical bytes.
Read the browser download with `Path("experiment-choice.json").read_bytes()`. Supply your own expected head and budget.
Verification replays a proposed selection. A different, internally consistent set of goals is a different proposal.
Establish authorship and approval separately.

## Explore real evidence

Use the [local setup example](../cli/README.md#what-would-a-different-setup-change) first.
An empty worktree has no history to open until the first captured invocation.
Pass the two invocation IDs as arguments to this script from the observed project.

```python
import sys
from itl import History

setup, alternative = sys.argv[1:]
with History.local() as history:
    before = history.fork([setup])
    after = history.fork([setup], replace={"bytes/" + setup: "bytes/" + alternative})
    for key in history.claims:
        if before.status(key) != after.status(key):
            print(key, after.status(key), [n.id for n in after.support(key)])
    history.check(after.receipt())
```

Use `History.local(directory)` for a [private snapshot](../cli/README.md#replay-privacy-and-removal).
A step with an unknown completion, mismatched input or capture gap leaves dependent observations incomplete.
`history.opaque` counts unrecognized extensions separately.
The journal does not observe undeclared inputs or command arguments.
A local outcome is an observation of a command exit. It cannot establish why an agent acted.

## Which candidate could change the decision?

```python
from itl import Choice, Claim, History, Node

nodes = [Node(k) for k in ("preferred", "fast", "running", "failed")]
choice = Choice("cite", [("preferred", 7), ("fast", 4),
                         ("running", "pending"), ("failed", "rejected")])
claims = [Claim("publication", ["fast"], context=["cite"])]
with History(nodes, claims, revision="review/v1", choices=[choice]) as h:
    review = h.reselect("listed")
    print(review.decisions["cite"])         # fast → preferred
    print(review.impact.summary())          # publication reopened
    print(review.impact.reusable("publication"))  # ('fast',)
    tie = h.reselect(ranks={"cite": {"preferred": 4}})
    print(tie.decisions["cite"].tied)       # ('preferred', 'fast')
    print(h.reselect(withhold=["failed"]).decisions["cite"].status)  # unknown
    h.check(review.receipt())
```

A choice creates a graph node of its own. Include every candidate visible to the rule in declaration order.
Supply an unsigned 64-bit rank for each qualifying result. Use `"pending"` for a known absence of completion,
`"rejected"` for a known ineligible result and `"missing"` when the observation itself is unavailable.
The default `earliest` rule minimizes rank. The `listed` rule selects the first qualifying entry regardless of rank.
A missing candidate or an unresolved tie leaves a gap. An empty selection with complete inputs is a known outcome.
All downstream uses of a choice depend on its value. Declare other inputs separately if the rule text itself matters.

`h.reselect()` checks the current decisions. Supply a rule to change all choices, or change the ranks of eligible candidates by name.
Rank changes describe a scenario. They cannot supply an absent receipt or establish what the workers would have done.
A proposed change reaching another choice's inputs leaves that decision unresolved.
The receipt binds the rule, assumptions, scoped inventory, decisions and full impact.
`h.check` recomputes selections in Rust and Python and checks the entire graph, including gaps.

On a [local pick](../cli/README.md#which-result-would-we-have-chosen), use `History.local()` and `h.reselect("listed")`.
The journal supplies the order and eligible observations. You can inspect `h.choices` and each choice's `basis`.
For custom histories, `pass_bytes=True` creates a file observation named `bytes/CHOICE` from the selected `bytes/CANDIDATE` artifact.
Those artifacts must depend on their respective candidates.
When the choice changes, independently observed matching bytes can preserve file consumers.
Suppose two setups produce identical bytes. Two checkers consume those bytes and each produces the same summary.
Changing both picks preserves the final summary check when each selection can be recomputed from supported inputs.
If either checker also relies on which setup won, that later decision stays open.

The engine follows chains in dependency order. A transfer must have its own source and all the evidence for choosing that source.
No set of matching hashes can establish a circular dependency. A changed source without matching evidence leaves the path open.
Use `review.impact.transferred` to inspect each equality and `review.impact.support(claim)` to trace the resulting file inputs.
Keep the full selection receipt to check the decisions that made those transfers possible.
For histories with several choices passing bytes, v3 selection receipts check chained transfers by default.
Use `h.reselect("listed", chain=False)` to ask the original, more conservative question that only compares independently available outputs.
Earlier v1 and v2 receipts still use their original rule.

Explicit `h.fork(..., replace=...)` proposals may also use a source restored by another match.
A proposed comparison must intercept a change or supply indispensable evidence for another transfer.
For example, if `bytes/check` relies only on a now restored setup, it no longer needs replacement.
Remove that redundant pair. Missing evidence on either side of a proposed transfer still prevents it.

## What if only some files match?

Give each file from a single choice a name. A checker may read just a summary while a reviewer also needs the details or the identity of the winning attempt.

```python
from hashlib import sha256
from itl import Choice, Claim, History, Node, Output

nodes = [Node("first"), Node("retry")]
outputs = []
for name, values in {"total": [b"1", b"1"], "details": [b"failed", b"passed"]}.items():
    sources = {}
    for candidate, value in zip(["first", "retry"], values):
        sources[candidate] = name + "/" + candidate
        nodes.append(Node(sources[candidate], [candidate], kind="artifact",
                          sha256=sha256(value).hexdigest()))
    outputs.append(Output(name, "pick", sources))

pick = Choice("pick", [("retry", 2), ("first", 1)])
claims = [Claim("count", ["total"]), Claim("result", ["details"]),
          Claim("credit", ["total"], context=["pick"])]
with History(nodes, claims, choices=[pick], outputs=outputs, revision="files/v1") as h:
    review = h.reselect("listed")
    print(review.outputs["details"])         # different
    print(review.outputs["total"])           # matched
    print(review.impact.status("count"))     # supported
    print(review.impact.status("credit"))    # reopened
    h.check(review.receipt(), expected=review.question)
```

Each `Output` creates one artifact. Map only the files actually observed, each with a direct dependency on its candidate.
The output report gives both source names and one of `same` (original choice and file still supported),
`matched` (independently checked equality), `different` (checked mismatch) or `unknown` (no justified comparison).
For instance, withholding `details/retry` keeps the count supported. It leaves the result reopened with an unknown file comparison.
Withholding the candidate `retry` leaves the decision itself unknown.
With late arrivals, each source must also depend directly on its receipt and be available by its recorded arrival.
The original candidates' files must be available at the original choice.
The v4 inventory binds the file mappings. The selection receipt checks the parent pin, decisions and transfers.
You can use named files alongside `pass_bytes=True`. The local command harness still observes one output per invocation.

### Prefer a retry only if it preserves the evidence

With the same history, require the details to match before using list priority.

```python
with h:
    narrow = h.reselect("listed", require_match=["details"])
    print(narrow.excluded["pick"])            # {'retry': ('details',)}
    print(narrow.decisions["pick"].proposed)  # first
    print(narrow.impact.status("credit"))     # supported
    h.check(narrow.receipt(), expected=narrow.question)
```

The proposed rule reads every eligible candidate's required files and compares them to those of the original winner.
Only candidates matching **all** required files for that choice enter the proposed ranking.
The original winner remains eligible, so the rule can choose it when every alternative differs.
Try requiring `total` alone. That rule selects the retry and reopens the detailed result.

Each named requirement applies to its own choice. Other choices retain their proposed ranking.
Use this rule only when the original selection and all the compared files would be available at the decision.
You can combine it with a wait. A missing reference, incomplete required file, or unresolved choice input leaves the decision unknown.
Even a rejected alternative's file can matter. Withhold `details/retry` to see why.
The proposed graph includes each inspected file. An attempt to inspect a file that depends on the resulting choice creates a cycle and is refused.
The v4 selection receipt binds the requirements, rankings, waits, exclusions and full comparison.
This checks a proposed policy on recorded files. Other inputs to a publication decision still need their own evidence.

### Why did a rejected candidate matter?

A consumer of the total may rely on an entirely different file to decide which total to use.
Ask for the selection evidence even when the total stayed supported.

```python
trace = narrow.explain("count")
print(trace.status, trace.decisions["pick"])
print(trace.original["pick"].order, trace.proposed["pick"].order)
for check in trace.checks():
    print(check.candidate, check.output, check.status)
print([n.id for n in trace.observations])
```

The retry's details differ, so the rule excluded it. Withhold `details/retry` and the choice becomes unknown.
`trace.checks()` lists each eligible candidate and required file, including an explicit `missing file`
when there is no source. Individual comparisons can still succeed when a gap prevents a decision.
`trace.withheld` lists only the caller's omissions in this claim's evidence.

The proposed candidates include any observed arrivals through the chosen boundary, before file exclusions.
Inspect `trace.windows` for the receipts and `trace.excluded` for the completed filter.
`trace.observations` includes both file origins and the decision inputs in inventory order, once each,
including those behind earlier selections. For just the value delivered to the consumer, use
`narrow.impact.support("count")`. Both views are derived from the same checked selection receipt.

## Wait for a pending result

After the [two-terminal example](../cli/README.md#what-if-we-waited), use the same IDs and saved head.
A wait is a historical question. It never blocks for new work.

```python
from itl import History

with History.local(at=after) as h:
    review = h.reselect(wait_for={pick: slow})
    print(review.windows[pick])            # group, receipts and remaining candidates
    print(review.decisions[pick])          # fast → slow
    print(review.impact.summary())
    print(h.reselect("earliest", wait_all=True).decisions[pick])
    h.check(review.receipt(), expected=review.question)
```

For your own workflow, identify each pending start separately from its later receipt.
Keep the rank clock consistent within each choice. A receipt can be a prerequisite of other work.

```python
from itl import Arrival, Choice, Claim, History, Node

nodes = [Node("slow"), Node("fast"), Node("reply", ["slow"], basis="observed completion")]
choices = [Choice("cite", [("slow", "pending"), ("fast", 4)], order="listed")]
arrivals = [Arrival("cite", "slow", "reply", at=7, eligible=True)]
with History(nodes, [Claim("report", ["cite"])], revision="example/v1",
             choices=choices, arrivals=arrivals) as h:
    print(h.reselect(wait_all=True).impact.status("report"))  # reopened
    print(h.reselect(wait_all=True, withhold=["reply"]).decisions["cite"].status)  # unknown
    print(h.reselect(withhold=["reply"]).impact.status("report"))  # supported
```

Give each arrival its own receipt node depending on the candidate. Any `bytes/CANDIDATE` output also needs both inputs.
An absent arrival remains pending. All arrivals through the selected rank count, including rejected results and ties.
`withhold` simulates missing support while keeping the declared ordering information.
A proposed wait adds just the observed receipt edges to a separate graph. A circular explanation is rejected.
`review.impact.support(claim)` follows that graph. To run more forks on it, open `with review.impact.history as branch:`.
Keep the full selection receipt to bind the original history, every requested boundary and the actual comparison.
A rank edit on the same choice as a wait would mix clock assumptions and is refused.

## Learn from one later observation

In an observed project, save `parent = History.local().revision` before an experiment.
Keep the forecast receipt with it to record exactly what you asked.
When an explicitly launched alternative has produced a new output, the same experiment can inform several plans.

```python
from itl import History

with History.local(at=parent) as h, h.trial(alternative) as trial:
    forecast = h.fork([setup])
    result = trial.evaluate(forecast, replace=setup)
    print(result.restored, result.unknown, result.after.summary())
    print(trial.branch.revision, trial.evidence, trial.excluded_starts)
    for claim in result.restored:
        print(claim, [n.id for n in result.after.support(claim)])
    trial.check(result.receipt(), forecast=forecast, replace=setup)
```

Here `setup` and `alternative` are invocation IDs with observed outputs.
`restored` counts reopened claims that regained support. `unknown` lists reopened claims now held open by missing evidence alone.
Use `result.after.different` for mismatched bytes and `result.after.explain(claim)` to inspect remaining work.
Try another forecast inside the same block. Changing the checker too can eliminate the benefit of matching the setup.

The compact receipt binds both comparisons, the parent inventory, trial head and output choice.
To check it later, keep the parent and trial heads, original forecast, producer and alternative independently.
Use `History.local(directory, at=parent)` and `h.trial(alternative, directory, at=end)` on a private journal copy.
Pass `h.check(saved_forecast)` as the expected forecast.
Verification replays both Rust comparisons and walks both inventories in Python.
The comparison records what was observed. It grants no authority to act.

## Choose the least expensive evidence to seek

Suppose a setup feeds two independent checks. Both reports support the publication.
One matching setup output could save both checks. Independent matches at the reports might cost less if only one matters.

```python
from hashlib import sha256
from itl import Claim, History, Node

def output(key, parent):
    return Node(key, [parent], kind="artifact", sha256=sha256(key.encode()).hexdigest())

steps = [Node("setup"), output("input", "setup"),
         Node("left", ["input"]), Node("right", ["input"]),
         output("left report", "left"), output("right report", "right")]
claims = [Claim("a", ["left report"]), Claim("b", ["right report"]),
          Claim("review", ["left report"], context=["setup"])]
prices = {"input": 5, "left report": 3, "right report": 4}
with History(steps, claims, revision="prices/v1") as h:
    change = h.fork(["setup"])
    plan = change.plan_matches(preserve=["a", "b"], costs=prices, budget=5)
    print(plan.outputs, plan.cost, plan.within_budget)  # ('input',) 5 True
    print(change.plan_matches(preserve=["a"], costs=prices).outputs)
    blocked = change.plan_matches(preserve=["review"], costs=prices)
    print(blocked.blocked, blocked.reason, blocked.path)
```

Protecting **a** alone costs three units. The review depends directly on setup context and no output match can restore it.
Change both `setup` and `left` and the minimum for **a** and **b** rises to seven.
A budget below the minimum still returns that minimum with `within_budget=False`.
If no set suffices, `cost` is `None`. Inspect `blocked` and the first blocked claim's `reason` and `path`.

Each price is a positive 32-bit integer in your units for obtaining **one independent matching output**.
Only price feasible experiments on byte observations with complete reference evidence. Leave other outputs unpriced.
Use `"bytes/" + invocation` as the key on local histories.
The Rust solver finds a minimum cut through the priced observations. Python checks that the selected matches would cover all paths,
and verifies a flow of equal cost from edits to protected inputs. Each unit must pass a selected observation, which can carry at most its price.
This lower bound establishes the minimum over the offered observations and additive prices, even with shared paths.

`potential` includes all reopened claims that would regain support if the selected outputs matched.
It gives no execution authority or prediction of a match. An experiment can fail, cost more than assumed or reveal new dependencies.
Use an [observed trial](#learn-from-one-later-observation) to check an actual result.

To reproduce a proposal, compare its `plan.receipt()` with one generated from the same independently selected forecast, protected claims, prices and budget.

### What is still worth matching?

Ask the same question on a checked return. For example, add an independent copy of the left report to the inventory above.

```python
copy = Node("copy", kind="artifact", sha256=sha256(b"left report").hexdigest())
with History([*steps, copy], claims, revision="prices/v2") as h:
    after = h.fork(["setup"], replace={"left report": "copy"})
    remaining = after.plan_matches(preserve=["a", "b"], costs=prices)
    print(remaining.outputs, remaining.cost, remaining.potential)  # ('right report',) 4 ('b',)
```

The left report already matches. Four units for the other report now beat five for a shared input.
Use `result.after.plan_matches(...)` on a returned trial or `progress.after.plan_matches(...)` between returns.
Prices apply to **new independent supplies**. A previous mismatch earns no credit.
Leave the output unpriced if no further independent source exists. This calculation assumes no launch prerequisites.
Keep the trial or progress receipt alongside the proposal to check how the matches were observed.

## Compare experiments across proposals

Which single observation would help most? Suppose two inputs feed a report generator.
You can change how either input is prepared. The team could also supply the report through one independent procedure.

```python
from hashlib import sha256
from itl import Claim, History, Node

def file(key, *needs):
    return Node(key, needs, kind="artifact", sha256=sha256(key.encode()).hexdigest())

nodes = [Node("left"), Node("right"), file("x", "left"), file("y", "right"),
         Node("join", ["x", "y"]), file("report", "join")]
claims = [Claim("publish", ["report"]), Claim("audit", ["report"], context=["join"])]
with History(nodes, claims, revision="two-inputs/v1") as h:
    forecasts = {name: h.fork([name]) for name in ("left", "right")}
    study = h.compare(forecasts, preserve=["publish"], costs={"x": 3, "y": 4, "report": 5}, budget=5)
    best = study.next_experiment()
    print(best.output, best.gains)            # report, one gain per proposal
    print(study.preview(best.output))         # publish in each
    print(study.joint.outputs, study.joint.cost)  # ('report',) 5
    h.check(study.receipt(), expected=study.question)
```

The cheapest matches for the proposals considered separately cost three and four.
A common report match costs five. Protect the audit as well and the report no longer suffices.
The audit uses the identity of the generator, so the cheapest shared set becomes both inputs at seven.
A budget of five would still allow the report experiment to help with publication alone.

Use plain forks of one history before selecting replacements. Each price offers **one independent source of bytes**
for the same named file in every proposal. Only make this offer when all proposals can use that source.
A proposal label distinguishes questions. It cannot prove how a command was launched or that a particular policy ran.
Keep proposed rules separately if that matters. A file edited directly has no reusable reference under this rule.

* `study.experiments` lists every offer, including zero gains and offers above budget. One gain means one reopened
  protected claim that would regain support for that proposal. A claim can count once per label.
  Check the names with `study.preview("x", "y")`. A missing prerequisite never earns credit.
* `next_experiment()` maximizes these gains within the budget for one match, breaking ties by cost then name.
  It returns `None` when no affordable single match restores a protected claim.
* `study.joint` finds the minimum cost to protect **all** selected claims under **every** proposal.
  Every edited path in the union occurs in a proposal, since the graph and targets stay fixed.
  Inspect `joint.blocked`, `joint.reason` and `joint.path` on failure. A gap in one proposal can prevent
  a complete joint answer while leaving an experiment useful in another.

### What can we protect with a shared budget?

Suppose two proposals could change a measurement. One has already supplied a matching input.
Do we spend the next four units on the other input, or wait until we can check the whole report?

```python
from hashlib import sha256
from itl import Claim, History, Node

def file(name, *needs, value=None):
    digest = sha256((value or name).encode()).hexdigest()
    return Node(name, needs, kind="artifact", sha256=digest)

nodes = [Node("left"), Node("right"), file("x", "left"), file("y", "right"),
         Node("join", ["x", "y"]), file("report", "join"), file("fresh", value="x")]
claims = [Claim("publish", ["report"]), Claim("audit", ["report"], context=["join"])]
with History(nodes, claims, revision="two-inputs/v2") as h:
    edits = ["left", "right"]
    rows = {"a": h.fork(edits, replace={"x": "fresh"}), "b": h.fork(edits)}
    prices = {"x": 3, "y": 4, "report": 5}
    plan = h.allocate(rows, preserve=h.claims, costs=prices, budget=4)
    print(plan.outputs, plan.potential)  # y could recover audit and publish in a
    print(plan.remaining("b", "audit"))  # an uncovered path from left through x
    print(plan.preview("report"))       # publish in both proposals, above budget
    print(plan.summary())               # all four pairs stay reopened until evidence arrives
    h.check(plan.receipt(), expected=plan.question)
```

The report alone would help both proposals, but neither audit. Seven units could buy both inputs
and cover every pair. The price of `y` counts once even though both proposals need it.
If you already have a [study](#compare-experiments-across-proposals), use `study.allocate(4)`.
After [checking a local return](#combine-observations-at-one-head), ask
`update.allocate(4, costs=new_offers)`. Recheck its receipt with `trial.branch.check` on the same later inventory.
Keep the verified update as evidence of how that inventory and its transfers arose.

* Each **price** offers a new, independently supplied match to every proposal. Include a file only if
  the same experiment can serve all of them. Include a previously mismatching output only for a new offer.
  Accepted transfers count only in their own proposals. A rejected or unavailable offer stays out of the calculation.
  To use a previously dependent source after another result comes in, check both observations together again.
* `plan.curve` gives every improvement in additional supported proposal and claim pairs through the budget,
  starting at zero. `plan.outputs` is one cheapest set achieving the highest gain. Each label has equal weight.
  A claim with missing inputs earns nothing. `plan.summary()` counts the selected pairs, with incomplete
  evidence counted separately even when a claim reopens. See each forecast's `summary()` for the full inventory.
* `plan.remaining(label, claim)` gives one obstacle after the proposed matches. `(None, ())` means none remains.
  Use `plan.preview(*outputs)` to try a competing set. It does not enforce the budget.
* The Rust search can consider alternative sets of upstream and downstream files for each pair.
  Both readers stop on excessive work. A limit error leaves optimality open. Try fewer offers or a lower budget.
  For a single proposal where every claim must survive, [price a minimum cut](#choose-the-least-expensive-evidence-to-seek).
* These are proposals. For a specific set of planned launches with prerequisites use
  [the request budget](#which-experiments-fit-the-remaining-budget).

### Which way of rebuilding a file would help?

A team can regenerate a report from an earlier extract or reconstruct it from original records.
Changing extraction makes the shortcut depend on the very step under review.
Changing only the editor leaves that shortcut available.

```python
from hashlib import sha256
from itl import Claim, History, Node, Supply

steps = [Node("extract"), Node("editor", ["extract"]),
         Node("report", ["editor"], kind="artifact", sha256=sha256(b"ready").hexdigest())]
methods = {"reuse extract": Supply("report", 1, needs=["extract"]),
           "read records": Supply("report", 3)}
with History(steps, [Claim("publish", ["report"])], revision="files/v1") as h:
    rows = {k: h.fork([k]) for k in ("extract", "editor")}
    plan = h.allocate(rows, preserve=["publish"], offers=methods, budget=3)
    print(plan.curve)                      # ((0, 0), (1, 1), (3, 2))
    print(plan.selected)                   # ('read records',)
    print(plan.preview("reuse extract"))   # only the editor proposal benefits
    print(methods["reuse extract"].blocked_by(rows["extract"]))  # ('extract',)
    h.check(plan.receipt(), expected=plan.question)
```

Each `Supply` names an original byte observation, a positive integer cost and the observations required to
supply those bytes again. List **every** input the experiment needs from the graph. For a recorded invocation
use `bytes/ID` for a file-only input and its result observation for a dependency on the invocation.
An empty list assumes independent evidence is available outside the affected work. Check that assumption separately.

* Use `offers=` instead of `costs=` to give each experiment a name. `plan.selected` lists experiment names.
  `plan.outputs` lists distinct files. Two procedures for the same file can both be worth choosing when they help
  different proposals. Where either one would suffice, the pair earns credit once.
* Only already supported inputs qualify. `blocked_by(forecast)` names the changed or incomplete inputs.
  A hoped-for match from another experiment cannot qualify an input. After a verified transfer,
  try `update.allocate(3, offers=methods)` to check what became possible.
* The allocation receipt binds these declarations. It contains no commands or execution authority.

### Check a chosen method before launch

A wrong input declaration can make an expensive result unusable. Save a request **before** running either method.
Try this after [recording your own review](../cli/README.md#record-your-own-review), in the same worktree
with the same state directory and `itl.py` available. Run it inside that example's subshell.

```sh
python3 - "$edit" "$draft" "$audit" "$verify" "$folder" <<'PYTHON'
from itl import History, Supply
from pathlib import Path
import subprocess, sys

edit, draft, audit, verify, path = sys.argv[1:]
folder = Path(path)
target = "bytes/" + audit
methods = {"read draft": Supply(target, 1, ["bytes/" + draft]),
           "rebuild": Supply(target, 3)}
with History.local() as h:
    forecasts = {"edit": h.fork([edit]), "audit": h.fork([audit])}
    plan = h.allocate(forecasts, preserve=[verify], offers=methods, budget=1)
    request = plan.prepare()
    for name, data in [("allocation", plan), ("supply", request)]:
        with (folder / name).open("xb") as f:
            f.write(data.receipt())
    print(h.revision, plan.question, request.pin, flush=True)
    output = folder / "new audit"
    argv = request.command("read draft", ["sh", "-c", 'wc -c < "$1" > "$2"',
                           "sh", folder / "draft", output], request=folder / "supply",
                           files={draft: folder / "draft"}, output=output)
    subprocess.run(argv, check=True)           # explicit local launch
    progress = request.progress()
    print(progress.states, progress.revision)
    for name, row in progress.review.results.items():
        print(name, row.statuses, row.after.status(verify))
PYTHON
```

The same file restores the check for the audit edit. The edit to shared instructions also reaches the draft.
The one-unit method reads that draft, so it cannot establish independence under the second edit.

* `prepare()` checks the selected plan again. Use the same saved request and attempt IDs for recovery.
  To choose the IDs yourself pass `attempts={method: new_id, ...}` covering exactly the selected methods.
  Each must be unused at the parent. The parent can be an earlier trial with its original set of claims.
* Pass `instructions={method: digest, ...}` to require an explicit file SHA-256 and
  `instructions=path` in the corresponding `command`. **The private request then contains those digests.**
  A fingerprint constrains launch. An edit to particular recorded starts does not model every future use of the same file.
* Use `bytes/ID` for a file and `ID` for a result. When the start and completion are separate, use
  `receipt/ID` for the completion. The CLI cannot declare a dependency on just a start.
  Each launch requires a new output path. Keep all input files stable and output paths exclusive until recording finishes.
* The CLI checks the [launch declarations](../cli/README.md#check-a-file-experiment).
  A request gives no permission and contains no executable code. Verify programs, actual inputs and prices separately.

Keep the parent, question pin, request pin and later head independently.
To check the saved progress with the same private snapshot, use

```python
with History.local(directory, at=parent) as h:
    plan = h.check(saved_allocation, expected=question)
    request = plan.request(saved_request, expected=pin)
    progress = request.check_progress(saved_progress, at=end)
    print(progress.outstanding, progress.unconfirmed)
```

Save `progress.receipt()` for `saved_progress`. Call `request.progress(at=end)` for any intermediate head.
Until the first start, `progress.review` is `None`. Then it contains the [allocation return](#did-the-selected-experiments-deliver)
for all recorded attempts. A pending attempt may have run. Check its destination before considering any further work.
A reservation conflict blocks verification. Inspect `request.status()["starts"]` for the ID.

### Send a checked review and get another proposal back

A journal head alone can include work the author deliberately left out of a comparison.
Keep the original claims and every trial boundary by sending one review file alongside
the [private journal snapshot](../cli/README.md#replay-privacy-and-removal).

```python
with open("progress.json", "xb") as f:     # in a private directory
    f.write(progress.export())
print(progress.request.pin, progress.revision)
```

Give the recipient the request pin and the later journal head independently.
With the matching `itl`, `itl.py` and snapshot, they can check the result without the author's script.

```python
from pathlib import Path
from itl import SupplyProgress

step = SupplyProgress.replay(Path("progress.json").read_bytes(), directory=journal,
                             expected=request_pin, at=head)
print(step.states)
if step.review:
    print(step.review.summary())
    for name, row in step.review.results.items():
        print(name, row.restored, step.review.missed[name])
```

Here `journal` is the snapshot's stream directory. Keep its original basename.
For a competing proposal after the first return, try combining all the edits with no substitutions.

```python
with step.review.trial.branch as h:
    edits = {key for row in step.request.plan.forecasts.values() for key in row.changed}
    proposal = h.fork(edits).verify()
    with open("proposal.json", "xb") as f:
        f.write(h.pack(proposal.receipt()))
    print(proposal.question)
```

The original author can open the reply against their own copy. Agree on the proposed question pin separately.

```python
from itl import History

history, checked = History.replay(Path("proposal.json").read_bytes(),
                                  directory=journal, expected=question)
print(checked.summary())
with history:
    print(history.fork().verify().summary())
```

`History.pack` accepts receipts that `history.check` can replay on that local history, including
selections, partitions, allocations and ordinary forks. Each trial records its parent head, parent inventory
pin and selected observations. Replay checks every prefix before checking the resulting inventory and question.
The question identifies the resulting comparison. Different ways of reconstructing the same inventory can answer it.
Use a separate file digest if the exact route also matters.

The progress export carries the checked allocation, private request including any instruction digests,
and progress receipt. It does not certify earlier authorizations or previous experiment plans.
The reader reconstructs the earlier observations and tests the proposed transfers against them.
No paths or commands are needed from the packet. Neither format authenticates a person.
For a recipient without access to the full journal, [share a limited question](#send-one-question-without-sending-your-history) instead.

### Can we combine the edits?

A matching file can have two independent sources. Each may survive one edit and fail under the other.
Try this after [checking a returned review](#send-a-checked-review-and-get-another-proposal-back).

```python
review = step.review
with review.trial.branch as h:
    changes = {k for row in review.plan.forecasts.values() for k in row.changed}
    result = review.reuse(changes)
    for target, source, reason in result.reasons():
        print(target, source, reason)
    for key in review.plan.preserve:
        print(key, result.impact.status(key))
    packet = h.pack(result.receipt())
    print(result.question)
```

This asks a new question on the returned branch. `review.transfers` contains every file pair used
by at least one forecast before or after the returns. It excludes unused candidates and mismatches.
`reuse` tests these pairs against the new edits. State any omissions again with `withhold=[...]`.
Withholding a source can shift support to a different one. Withholding a required reference leaves a gap.
To restrict or extend the permitted pairs, call `h.reuse(changes, matches=pairs, withhold=...)` directly.

For a first example with no journal, try two proposed sources for a report.

```python
from itl import Claim, History, Node

def file(name, *inputs):
    return Node(name, inputs, kind="artifact", sha256="0" * 64)  # one illustrative digest

nodes = [Node("editor"), Node("records"), file("report", "editor"),
         file("copy", "records"), file("backup")]
pairs = [("report", "copy"), ("report", "backup")]
with History(nodes, [Claim("publish", ["report"])], revision="files/v1") as h:
    review = h.reuse(["editor", "records"], matches=pairs)
    print(review.impact.transferred)       # (('report', 'backup'),)
    lost = h.reuse(["editor", "records"], matches=pairs, withhold=["backup"])
    print(lost.impact.status("publish"))   # reopened
    h.check(review.receipt(), expected=review.question)
```

Supply only permitted substitutions between distinct files with known equal digests.
A source can itself depend on a restored value. Every transfer needs a chain to complete observations
outside the edit. A cycle alone cannot establish support. An edit to a file itself cannot be bypassed.
The graph retains gaps, whole-invocation dependencies and any independent contextual inputs.

The [Rust index](../src/dependencies/forks.rs) finds the full set of observations supportable under these
assumptions. When several suppliers work, the first to justify the target in graph traversal wins.
The reader removes unnecessary transfers. It makes no minimum-cost or minimum-count claim for that witness.
Python checks that the chosen transfers are grounded and that no permitted pair can extend support.
The receipt records **all** offered pairs and the actual witness. Use `h.fork(..., replace=...)` when a specific
mapping must work in full. Neither question establishes who may substitute a file or change a decision rule.

### Did the selected experiments deliver?

For a local history, save the allocation receipt and its question pin before starting work.
Keep a separate mapping of selected procedure names to `itl run --once` invocation IDs.
After the runs, compare all their returns at one head, even when two procedures target the same file.

```python
with History.local(directory, at=parent) as h:
    plan = h.check(saved_plan, expected=question)
    review = plan.observe(attempts, at=end)
    print(review.summary())                   # supported, restored, missed and gaps
    for label, row in review.results.items():
        print(label, row.statuses, row.restored, review.missed[label])
    plan.check(review.receipt(), attempts=attempts, at=end)
    next_plan = review.allocate(2, offers=plan.offers)
    print(next_plan.selected, next_plan.potential)
```

* Supply a nonempty subset of `plan.selected` in `attempts`. Use a distinct new invocation ID for each.
  For `costs=`, the names are the priced file IDs and the procedures expect no inputs from the graph.
  Missing entries appear as `not submitted`. Check the original plan again with the full mapping when more results arrive.
* Compare `review.attempts[name].needs` with `plan.offers[name].needs`. An extra or missing dependency, including
  `--uses` in place of `--input`, gives `input mismatch` even for identical bytes.
  This checks direct observations in the graph. It does not authenticate the worker, command, instructions,
  conversation role, actual file reads or spend.
* A source must already have supported inputs in that proposal before this batch.
  Several procedures can match. The first qualifying match in name order supplies the file where needed.
  `row.after.transferred` identifies the sources still necessary. `row.after.support(claim)` follows them.
  `row.unknown` lists reopened protections now blocked by incomplete evidence alone.
* `review.missed` lists the hoped-for gains that did not materialize, including any still awaiting submission.
  `review.allocate` takes a new budget and price assumptions. Call `next_plan.observe` for starts after `end`.
  A trial preserves the original claims and carries the earlier observations forward. If a new dependency requires
  a start excluded from that branch or a later completion of a frozen gap, revisit the original selection.
  Replay each round in order from the original journal copy, using independently chosen question pins, heads and IDs.

### Check a shared local observation

In an observed project, keep the parent head, the study receipt and the intended question pin before starting work.
Use the local invocation IDs as names and `"bytes/" + setup` as a priced file.
After independently launching an alternative with `itl run --output`, inspect the result for every proposal.

```python
with History.local(at=parent) as h, h.trial(alternative, at=end) as trial:
    study = h.check(saved_study, expected=question)
    output = "bytes/" + setup
    update = study.observe(trial, output=output)
    for label, result in update.results.items():
        print(label, result.status, result.restored, result.unknown, result.after.summary())
    study.check(update.receipt(), trial=trial, output=output)
```

`restored` and `unknown` concern reopened protected claims. The full original claim inventory remains in `after`.
A different output, a missing file, an incomplete reference or source, and a source depending on a changed input
each remain visible. An unaffected proposal needs no transfer. A single observation can be usable for just some rows.
A comparison authorizes no work. To check it offline, open `History.local(directory, at=parent)` on a private copy.
The trial uses that same directory by default. Its path stays outside the inventory and receipts.

### Combine observations at one head

Suppose an alternative produced a results file and a separate report of unresolved claims.
Use the successful invocation ID of each new file. The keys are the original priced file observations.

```python
offers = {"bytes/" + results: new_results, "bytes/" + report: new_report}
with History.local(directory, at=parent) as h, h.trial(set(offers.values()), at=end) as trial:
    study = h.check(saved_study, expected=question)
    update = study.observe(trial, replace=offers)
    for name, row in update.results.items():
        print(name, row.statuses, row.restored, row.unknown)
    study.check(update.receipt(), trial=trial, replace=offers)
```

Use the exact set of new IDs and the same later head to replay a private journal copy.
The trial checks all roots at once. It brings their shared prerequisites into the comparison once.
It leaves other new starts out and keeps the original claims, including any existing gaps.
A file that was unaffected in one proposal can be critical in another.
A new source can itself depend on a file restored by another match.

Inspect `row.statuses` for each offered file. A redundant offer became unnecessary after an earlier match.
A file marked `supports source` is still required to justify a different transfer. Dropping it would make that evidence circular.
For a mix of equal and different files, `row.after.transferred` and `row.after.different` identify the pairs used.
Your mapping states which bytes you want to substitute. The archive supplies the observations.
Authenticate the archive heads and select the mapping independently. A Python object alone cannot authenticate a journal.

## Plan with constraints

```python
protected = [k for k, c in history.claims.items() if c.verdict == "refuted"]
with history:
    plan = history.plan(changes, preserve=protected, group_by=lambda node: rule_inputs[node.id])
    print(plan.allowed, plan.conflicts, plan.unresolved)
    print(plan.candidate.verify().summary())
```

Supply your own proposed IDs in `changes` and a mapping to hashable, decision-time policy inputs in `rule_inputs`.
Each group must change together. The planner retains every group that reaches no protected claim, including through shadowed edits.
Pass `keep` to require specific occurrences to remain unchanged.
Pass `eligible` to include other occurrences the same rule could change. A group split by the original proposal must stay unchanged.
The default eligible set is just the proposal.
`plan.conflicts` gives an example pair in each inseparable group.
`plan.unresolved` names promises still lacking evidence after narrowing.
This is maximal for the supplied groups and dependency requirements. Check the resulting rule against the whole workload before relying on that grouping.

### Set a hard limit on collateral changes

If the team can revisit at most seven conclusions, ask for the largest compatible subset of the edit.
Keep all protected claims outside the allowance.

```python
with history:
    plan = history.plan(changes, preserve=protected, max_reopened=7,
                        group_by=lambda node: rule_inputs[node.id])
    print(plan.curve)              # (claims reopened, edits retained)
    print(plan.candidate.summary())
    print(plan.unresolved)         # promises that still lack evidence
```

Each distinct reopened claim costs one, including an incomplete claim reached by an edit.
A conclusion reached through two groups costs one even if both groups are selected.
Every retained occurrence contributes one unit of value. Ties favor fewer reopened claims.
The curve shows each increase in attainable value up to the cap. Its last point describes this proposal.
The best set at a larger cap can drop an edit chosen under a smaller one.
`plan.deferred` contains eligible groups omitted to meet the cap. Hard exclusions stay in `plan.exceptions`.
If `unresolved` is nonempty, the optimization avoided changing those inputs but the preservation goal remains unmet.

The [Rust solver](../src/dependencies/limits.rs) finds the exact maximum over the supplied partition of eligible occurrences,
with no evidence substitutions. It forgets the identity of a charged claim once no remaining group can reach it.
The client computes the curve independently, checks the selected count and replays the winning proposal.
Compare `plan.receipt()` with a plan regenerated using your own constraints and rule inputs.
This binds the resulting partition, the curve and the selected comparison. It cannot check whether the same inputs will be available tomorrow.

The general search can grow exponentially with overlapping effects.
Above two million group-to-claim links, 200,000 state visits or eight million claim entries across those visits,
the solver refuses to certify an answer. Try a smaller proposal or combine occurrences under a coarser rule.
For the state limits, a smaller cap can also help. Singleton effects have a direct solution after merging identical effects.

### Compare the factory policies

The [factory example](factory_review.py) does that check on the December cohort.
From the checkout root, use an unused, private directory.

```sh
python3 engine/python/factory_review.py --save "$HOME/.cache/in-the-loop/my-review"
```

It reads pinned local history or reconstructs it from local Git with the recorded source mappings.
It checks the proposed rule against all 4,031 jobs, including the jobs without comparable requests as gaps.
Open `review.html` from the new directory. The page reads no other files and makes no network requests.
It shows the two surviving measurements behind a reopened citation.
Expand **Could two conversations keep the Pulsar review separate?** Compare two-session rules for the six repositories.
Each bar changes one launch from xhigh to medium. The two Pulsar attempts were requested before the Resilience4j edit.
Separating the projects changes which context reaches the citation decision.
The historical review below the panel stays open under the edit.

To reproduce all 31 splits, take `publication.json`, `session.json`, `partitions.json` and the [session reader](session_review.py)
to a directory with `itl.py` and the installed binary on PATH. Save the printed session digest independently as `$pin`.

```sh
python3 session_review.py . --expect "$pin" --save choice.json
python3 session_review.py . --expect "$pin" --check choice.json
python3 session_review.py . --expect "$pin" --limit 114
python3 session_review.py . --expect "$pin" --allow-exposure
```

The default minimizes total edit and claim pairs while separating all nine citation paths.
`--limit` caps the claims reopened by **adoption**. `--allow-exposure` drops the separation requirement.
The reader checks the intended grouping when accepting a returned receipt.
The session pin binds the publication graph, historical comparison, twelve effort proposals and reconstructed ordering and citation references.
The offline reader accepts those references as data. Reconstruct them with the original checkout to check their source.
The study assigns equal weight to each edit, without estimating frequency, runtime or lost context.

Select **Budget alternatives** to compare five rules.
Filter for a project or historical refutations, choose a conclusion, then switch rules to follow its support.
Use **Inspect these conclusions** to see which decisions share the same missing evidence or first change.
The counts indicate exposure. An experiment can produce new work or leave other obstacles in place.

Choose **Set a limit** and compare 6 with 7. Both rules protect all six linked refutations
and avoid every observed passing step crossing a shorter deadline.
At 7, choose **Restored since limit 6** in the filter. Six conclusions regain support.
Choose **Newly reopened since limit 6** to see which seven take their place.
The chart shows the largest number of edits retained under each allowance.
Each point uses a single purpose-and-estimate rule checked on the complete cohort.
The protection covers historical measurements and known dependencies. New worker outcomes remain open.

The directory also contains the inventory, two receipts, the most protective draft policy
and `limits.json` with the eligible groups, goals, receipts and draft source for each improvement.
Keep the printed policy inventory SHA-256 independently. To verify a selected point on another machine,
take just `history.json`, `limits.json`, the installed binary and trusted copies of `itl.py` and [replay_limits.py](replay_limits.py).

```sh
python3 replay_limits.py DIRECTORY EXPECTED_POLICY_INVENTORY_SHA256 --limit 7
```

Omit `--limit` to check the full set. The reader recomputes the grouping and graph consequences from the supplied
inputs. It prints the digest of the matching draft without executing any received code.
The checkout export separately checks each rule against historical worker inputs and the factory graph.
No worker is dispatched.
Keep the page private. It includes case names, historical statements, dependency paths and receipt digests.
Rebuild it with the trusted local script to check its presentation against the original evidence.
The [results](../../llm-dlc/loops/getintheloop-causal-graph-north-star-results.md) include coverage and the independent history pin.

### Can we isolate all ten edits outside Pulsar?

The proposed Apache split still exposes the nine Pulsar citations to changes in Commons Pool and Hadoop.
What grouping would insulate the nine from **every** effort edit on another repository?
Try a wider question on the same publication inventory.
Use the files from [the session comparison](#compare-the-factory-policies) with `itl.py`, `session_review.py` and the installed binary.
Pass the independent session digest as `PIN` in the environment. No additional factory inputs are needed.

```python
import os
from collections import Counter
from pathlib import Path
from itl import History
from session_review import replay

session, _ = replay(Path("."), expected=os.environ["PIN"])
turns = {t["id"]: t["repository"] for t in session["turns"]}
edits = {t["id"]: [t["id"]] for t in session["turns"] if "branch" in t}
outside = [k for k in edits if turns[k] != "apache/pulsar"]
citations = set(session["citations"])

def assignments(repos, labels=()):
    # A new group takes the next unused label. This visits each partition once.
    if len(labels) == len(repos):
        yield dict(zip(repos, labels))
    else:
        for i in range(len(set(labels)) + 1):
            yield from assignments(repos, labels + (str(i),))

with History.restore(Path("publication.json").read_bytes(), expected=session["history"]) as h:
    tested, feasible, best = Counter(), Counter(), {}
    for groups in assignments(sorted(set(turns.values()))):
        split = h.partition(turns, group_by=lambda n: groups[turns[n.id]],
                            keep=session["keep"], edits=edits)
        count = len(set(groups.values()))
        tested[count] += 1
        if citations & split.incomplete or any(citations & split.exposed(k) for k in outside):
            continue
        feasible[count] += 1
        summary = split.summary()
        pairs = summary["pairs_after"]
        if count not in best or pairs < best[count][0]:
            best[count] = pairs, summary["migration"]["reopened"], groups
    for count in sorted(tested):
        print(count, tested[count], feasible[count], best.get(count))
```

One conversation cannot meet this requirement. The only feasible two-session split gives Pulsar its own conversation.
A third session allows fifteen groupings. The best of those has 471 edit and claim pairs, with the same 168 historical claims reopened at adoption.
The search gives no price to another session. To test an omission, pass `withhold=["job/" + next(iter(session["citations"].values()))["job"]]` to `partition`.
The missing retry prevents any design from passing the completeness check.

### Drop context only when needed

Open **Where would a fresh conversation protect these citations?** in the offline review.
Select one effort edit, all twelve or the ten outside Pulsar.
This asks for the fewest places to discard the immediately previous context, with every job, return and other input left intact.
A fresh start never reconnects to an earlier turn. To try resuming an earlier conversation, use the two-session comparison.

Use the same session pin and files as for [the repository splits](#compare-the-factory-policies).
Include `starts.json` to compare the entire saved study as well. An older export without it can still generate these comparisons.

```sh
python3 session_review.py . --expect "$pin" --fresh outside --save starts-outside.json
python3 session_review.py . --expect "$pin" --fresh outside --check starts-outside.json
python3 session_review.py . --expect "$pin" --fresh 17
python3 session_review.py . --expect "$pin" --fresh 11
```

For the ten outside launches, starting fresh at 11, 15 and 18 suffices.
The same three boundaries result from checking the previous repository, the current repository and the current case path.
Start fresh on entering a supplemental Pulsar assessment from another repository.
The rule fits these recorded launches. Its inputs and the quality of the decisions after a reset still need checking on new work.

Selecting only 17 needs just one fresh start. Selecting 11 is impossible because the changed turn also requested a worker result.
Use `--fresh all` to see why protecting against every launch fails too.
Every answer includes a check by separately grouping the original timeline into contiguous conversations.
The selected receipt binds the entire study, the requested edits, protection set and both comparisons.
It also covers infeasibility. A missing observation cannot be recovered by starting fresh.

### Draft the citations with the final review held back

To include the historical files, add `--handoff` to the factory export. This needs the local Git objects.
Keep the printed pins independently. Start in the checkout root with three unused absolute paths in `review`, `first` and `later`.
After export, [the handoff reader](citation_handoff.py) needs Python alone. Run each stage after setting its independent pins.

```sh
python3 engine/python/factory_review.py --handoff --save "$review"
mkdir -m 700 "$first" "$later"
cp "$review/before.json" "$first/"
python3 engine/python/citation_handoff.py prepare "$first" --expect "$before"
cp "$first/handoff.json" "$review/return.json" "$later/"
python3 engine/python/citation_handoff.py resume "$later" --expect "$ticket" --response "$returned"
python3 engine/python/citation_handoff.py check "$review" --expect "$citations" --draft "$later/draft.json"
```

Use the export's Before, Return and Citation inventory digests for `before`, `returned` and `citations`.
Use the digest printed by `prepare` for `ticket`.
To check a complete export without writing anything, run just the last command without `--draft` or its argument.

The earlier snapshot has the first review, plans, requests and initial result. The retry was still pending.
The handoff keeps the earlier established rows whose controls, predictions and observations can be checked.
The rule requires an unchanged claim registration and exact observation bytes bound by the fulfilled retry.
It substitutes just the two receipt references per row. A different output or missing control stops this draft.
Only the last command compares the resulting rows with the actual review. The first-operation comparison covers the excluded questions.
This deliberately narrow rule can reproduce a citation list. It cannot choose whether to publish it or infer a model's reasoning.
The packet contains historical documents and worker records. Keep it private.

## Check a comparison on another machine

Copy `history.json`, `original.json` and `proposal.json` privately.
Use an independently obtained history SHA-256 as the second argument after the directory.
Only the binary and this module are required. The policy draft is unnecessary for graph replay.

```python
from pathlib import Path
import sys
from itl import History

folder = Path(sys.argv[1])
with History.restore((folder / "history.json").read_bytes(), expected=sys.argv[2]) as h:
    for name in ("original", "proposal"):
        print(name, h.check((folder / (name + ".json")).read_bytes()).summary())
```

A receipt binds the fixed inventory, intervention, gaps, transfers and all claim outcomes.
`check` repeats the incremental Rust query, compares the complete receipt and walks the graph independently in Python.
This checks consequences conditional on the supplied graph. Use the [question pin](#send-one-question-without-sending-your-history) to require a particular proposal.
The graph alone cannot authenticate the original receipts, detect an omission by its author or establish a policy's deployability.

## Send one question without sending your history

For an ordinary full-history check, keep `proposal.question` separately when making a fork or selection.
Pass `expected=question` to `history.check(receipt, expected=question)` to reject a valid answer for a different edit,
replacement, omission, rule or ordering scenario on the same inventory.

For a smaller review, run `itl python --share .` alongside `itl.py` to add [itl_share.py](itl_share.py).
Both modules come from the same binary. This command writes only the module. It exports no local data.
Choose which claims to protect and which observations to disclose.
The sender keeps the names, inventory and private record.
This example shares one publication decision without disclosing its measurement.

```python
from itl import Claim, History, Node
from itl_share import Review, read

steps = [Node("instructions"), Node("test"), Node("review", ["instructions"])]
claims = [Claim("finding", ["test"], ["review"], verdict="refuted")]
with History(steps, claims, revision="example/v1") as h:
    review = Review(h.fork(["instructions"]), protect=["finding"])
    allowed = ["instructions", "review"]
    packet = review.export(reveal=allowed)
    question, evidence = review.pin, review.evidence(allowed)
    private = review.private()  # keep locally with the original history
```

Only `packet` is for the recipient. Convey the expected pins independently.
The question pin fixes the protected claims, their numbered dependencies, commitments and proposed changes.
The optional evidence pin requires the exact set of disclosed slots.

```python
with read(packet, expected=question, evidence=evidence) as peer:
    print(peer.summary())                  # one reopened and incomplete
    print(list(peer.impact.explain("c0")))
    print(peer.hidden)                     # which observations to request
    proposal = peer.narrow(keep=peer.impact.changed)
    print(proposal.impact.status("c0"))    # unknown
    reply, reply_pin = proposal.receipt(), proposal.pin
```

The recipient can inspect the numbered graph as `peer.history` and try other forks.
`narrow(keep=...)` removes the specified edits from the original proposal.
It creates a **fresh forecast** without any replacement transfers.
The sender checks the reply against the exact disclosed view before applying those exceptions to the complete inventory.
It keeps proposed edits outside the review in place. As with any occurrence-level proposal, check deployability separately.

```python
with h:
    review = Review.restore(h, private, expected=question)
    full = review.check(reply, expected=reply_pin, revealed=allowed)
    print(full.status("finding"))          # supported
    more = review.disclose(["test"])
    expanded = review.evidence([*allowed, "test"])

with read(packet, expected=question, disclosures=[more], evidence=expanded) as peer:
    print(peer.impact.status("c0"))        # original edit still reopens it
    print(peer.narrow(keep=peer.impact.changed).impact.status("c0"))  # supported
```

* **Disclosure boundary.** By default the packet reveals the selected dependency graph, positions within it,
  evidence and context roles, proposed edits, missing-input assumptions, replacement links and counts outside the review.
  Numbering can still identify a workflow. A reveal adds the node's exact kind, basis, gap text and SHA-256 where present.
  These fields can identify people, files or revisions. Inspect them before sharing. A simulated `withhold` in a fork
  affects the comparison only. Choose `reveal` separately. Never send `private`, which contains the review key.
* **Evidence boundary.** Each hidden observation is a gap. A hidden replacement prerequisite also leaves the proposed
  transfer unverified. Disclosing it can reveal another gap. Without the evidence pin a recipient accepts any
  subset of valid openings, including none. The question pin remains the same across disclosures.
  The check establishes graph consequences conditional on the sender's projection. It does not establish who captured
  the observations, their truth, or the absence of other dependencies. A choice in this view is its recorded graph
  node only. To verify selection rules and candidate ranks, use the full selection inventory and receipt.
* **Scope.** `peer.summary()` separates selected claims, other claims in the inventory, original omissions,
  hidden inputs, unverified replacements and opaque extensions. A reopened claim can also be incomplete.
  No method here dispatches work or conveys execution permission.

## What each result means

* A node needs **all** its named inputs. A missing source needs an explicit gap node. Unknown references and cycles are errors.
* Supply a SHA-256 on a node of kind `artifact` only when all consumers of that node depend solely on those bytes. Keep any other context on separate edges.
* A claim requires nonempty evidence and all its context. Support describes reuse under the declared dependencies. Omitted claims and gaps have separate counts.
* `first` lists edits with no changed predecessor. `explain` returns one shortest path per first change or gap per role. Use `support` to inspect the full dependency set and `required` for pre-edit ancestors.
* `experiments` ranks first observations by distinct claims reached. `also_blocked` names claims facing other known obstacles. New observations may introduce different work.
* A single opened history uses one sequential `itl impact --stdio` process. The first line is a dense graph, followed by one edit per line. Frames are limited to 64 MiB. No executable name comes from the history.

## Which attempt came first in a project review?

Run this from the checkout root with the installed binary on `PATH`. The optional export requires a new directory.

```sh
python3 engine/python/review_order.py --save "$HOME/.cache/in-the-loop/attempt-order"
```

Open `review.html` there. In **Wait for pending work**, choose the first observation clock and a priority.
On the worker clock, Commons Text #768 has a preferred result still running. On the collection clock, both arrived together.
Try **Collection time** with **Latest start** for JSON-java #1083. Its later-started attempt finished before the first collection.
The second collection arrived 157 seconds later.

The [waiting comparison](review_order.py) takes the first finish or collection in each assessment.
Freeze the set of started attempts then and ask what would change if we waited for all of those attempts.
Choose the first qualifying result in report order, or prioritize more recent starts with report order breaking equal starts.
A completion includes its own start. A different start tied with the boundary leaves membership unknown.
A missing attempt or missing start also leaves this comparison open.
Capture and offline replay reject a known start after finish, a collection before finish or a rank that contradicts its clock.
A missing start alone still permits comparing finishes and collections on the full list.
Results at the same time enter together. These rules assume the list order and starts were available.
They describe hypothetical choices on fixed timestamps. The measured gap does not determine additional publication time.

Each previously selected result supplies an optional file interface.
It consists of canonical JSON of the ordered execution rows with just each row's top-level `receipt` field removed.
The page compares reuse through that interface separately from the digest of the whole execution.
An actual reviewer relying on provenance or other fields still needs separate support.

Choose **Compare the full list**. In the Commons Text #768 recording-matcher assessment, switch between **Attempt list**, **Worker finish** and **Collection time**.
The two eligible attempts finished in reverse list order. The collector gave them the same timestamp.
Withhold the second attempt and inspect the qualified refutation. Restore it and withhold the first instead.
The timing choice is uncertain in both cases. Only one of these omissions breaks a citation.

The [example](review_order.py) reads every multi-attempt `project-pr-review/v1` report under `verification/projects`.
An attempt qualifies for this timing policy when the pinned job passed, fulfilled its request and returned a checked execution file with a finite or target row.
The comparison includes superseded plans and holds the attempt list fixed.
The simple rule can agree with a published elapsed time without reproducing all historical eligibility checks.
It cannot establish the instant at which a reviewer saw an observation.
A missing receipt or execution leaves an explicit gap. A pin disagreement stops import.
The separate citation check follows both sides, the named control and any target receipts of qualified refutations to the job output digests.
It establishes file linkage only. No verdict is recomputed or published.

To replay outside the checkout, keep the printed history digest independently.
Run the following with the installed binary on `PATH` and trusted copies of `itl.py` and `review_order.py` on the Python import path.

```python
from pathlib import Path
from review_order import replay

folder = Path.home() / ".cache/in-the-loop/attempt-order"
rows, finish, collection = replay(folder, expected=pin)
for result in (finish, collection):
    for key, decision in result.decisions.items():
        if decision.status == "changed" or decision.tied:
            print(key, decision)
```

The history digest binds the explanatory inputs in `evidence.json`. The reader checks the displayed rows, both full-list policy receipts and every first-completion comparison in `waits.json`.
To query the waiting cases directly, call `review_order.waits(history, source)` on the pair returned by `review_order.capture(checkout)`.
Each entry of `result["policies"]["collected/newest"]["cases"]` names a gap or the visible candidates, pending work, later starts,
original and proposed winners, extra microseconds and reuse checks.
Repeat any simulated omission explicitly with `withhold=[job]` when checking that export.
The comparison counts timing claims and citation claims. Excluded PR reports are counted separately.
An earlier registration can finish before the selected submission. Its timestamp remains visible without an elapsed duration.
Check the page digest separately before opening it. For older exports, use `History.restore` and `h.check` for each receipt and verify the original evidence digest separately.
To recheck the original files, repeat the capture from the same checkout.
Use `--withhold JOB` for a simulated omission. The export still contains the observation. Share only where the whole inventory is permitted.

## Which later attempts preserve the files we use?

Add `--files` to the attempt comparison. **This includes full copies of eligible execution files in the private export.**
The page also shows excerpts of changed outcomes. Leave the option off for the timing review alone.

```sh
python3 engine/python/review_order.py --files --save "$HOME/.cache/in-the-loop/attempt-files"
```

In **Prefer a retry**, start with **Counts by kind**. Commons IO #877 has eight finite rows in both attempts.
The first outcome changes from throwing an exception to returning a value. Require **Finite rows** to see why the retry drops out.
For Commons Text #770, require **All normalized rows**. The last attempt changes the label of an open claim.
The rule can still choose the middle attempt.

These policies start with the complete report list and the same eligibility as the timing comparison.
**Last match in list** considers eligible attempts in reverse list order. **Second eligible attempt** tries just the second.
Both retain the first if no preferred attempt qualifies. Position is independent of finish time.
The graph models six hypothetical file consumers per assessment. It retains the original choice and citation claims.
No file comparison certifies a fresh verdict or a different publication.

* Counts include all row kinds. Finite and open compare ordered rows of just that kind. Two empty lists match.
* Normalized rows preserve order and omit only each row's top-level `receipt`. Rows with paths keep that field.
  All these comparisons use the reader's canonical JSON. Entire execution compares the original bytes.
* A reader who needs identity or other evidence must declare those dependencies too.
  A missing attempt leaves selection unresolved. A missing or altered execution in the saved inventory fails replay.

For offline replay include the trusted [file reader](review_files.py) alongside the two modules above.
`review_order.replay` checks `executions.json` against the pinned inventory, regenerates every file,
replays the fourteen policies and checks `files.json`. To ask a different question, combine requirements in a script.
Set `pin` from the independently kept **history** digest as above.

```python
import json
from pathlib import Path
from itl import History
import review_files

folder = Path.home() / ".cache/in-the-loop/attempt-files"
parent = History.restore((folder / "history.json").read_bytes(), expected=pin)
source = json.loads((folder / "evidence.json").read_bytes())
del source["rows"]  # the displayed timing comparison
executions = json.loads((folder / "executions.json").read_bytes())
history, _ = review_files.history(parent, source, executions)
with history as h:
    proposal = review_files.prefer(h, "last", require=["finite", "counts"])
    h.check(proposal.receipt(), expected=proposal.question)
    print(sum(d.status == "changed" for d in proposal.decisions.values()))
    print(proposal.impact.summary())
```

### Find a rule under a preservation constraint

Using the same `history` and `source`, try both priorities with all 64 subsets of the six requirements.
Maximize the number of switches while keeping every initially supported count check, finite check and refutation citation.
Break ties by fewer requirements and then by name. Keep initially unsupported checks visible.

```python
from itertools import combinations

with history as h:
    baseline = h.fork().verify()
    targets = [k for k in h.claims if k.startswith(("finite/", "counts/")) or k in source["links"]]
    protected = [k for k in targets if baseline.status(k) == "supported"]
    feasible = []
    for position in ("last", "second"):
        for size in range(len(review_files.FILES) + 1):
            for fields in combinations(review_files.FILES, size):
                result = review_files.prefer(h, position, require=fields)
                if all(result.impact.status(k) == "supported" for k in protected):
                    switches = sum(d.status == "changed" for d in result.decisions.values())
                    feasible.append((-switches, size, position, fields))
    score, _, position, fields = min(feasible)
    best = review_files.prefer(h, position, require=fields)
    h.check(best.receipt(), expected=best.question)
    print(len(targets) - len(protected), "initial gaps")
    print(len(feasible), "feasible rules", -score, "switches", position, fields)
```

On the [recorded sample](../../llm-dlc/loops/getintheloop-causal-graph-north-star-results.md#what-would-permit-a-different-attempt-to-win)
this chooses the last attempt that matches both counts and finite rows. It still reopens consumers of other files.
The receipt checks the chosen proposal. Repeat the search to check the optimum over this particular set of rules.
A switch here means selecting another recorded result. It establishes neither a faster review nor the suitability of a retry for a new project.
