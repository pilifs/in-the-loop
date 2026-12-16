# What does a fresh run settle?

A worker budget changes which measurements a reviewer can use.
A publisher rule changes what those measurements establish.
Review both changes on the same questions.

Use Python 3.11 or later with cryptography 40 or later and a trusted checkout containing [the December history](reference.md).
Keep the files private.

```sh
tool=llm-dlc/tools/loop.py
mkdir -p "$HOME/.cache/in-the-loop"
out=$(mktemp -d "$HOME/.cache/in-the-loop/consequences.XXXXXXXX")
python3 "$tool" consequences --html "$out/tika.html" --save-basis "$out/inputs"
```

Open **tika.html**. The three columns give three different answers to one question.

| Publisher | Original budget | Changed budget | Separate run at the new threshold |
|---|---|---|---|
| Original | Established · PR covered | Needs evidence | Established · PR covered |
| Stricter | Open · PR partial | Needs evidence | Open · PR partial |

Choose the middle column. The detector, the registry and the control all need evidence.
The original run cannot supply any of those readings to a changed request.
Choose the right column. The [separate test](precision.md#reproduce-the-six-detector-and-resource-readings) took 177 seconds and returned the same readings on both revisions as the first worker.
In the stricter row, open **Predictions and readings**.
The control predicts a ZIP type and a true fixture check on both revisions, but the registry digest inside its return changes.
The control also names a different subject from the detector.
It fails both alternatives in the [proposed rule](controls.md#reopen-one-question).
Repeating the observations under that registration cannot fix the mismatch between the rule and the control.
The registry question shares the control’s subject and remains established.

## Check the declaration

The [original budget pick](examples/tika-prepared.json) targets one linked JVM question.
The other two decisions use packaged resources in the same measurement.
The warning about those two additional questions remains visible even after the new worker supplies the missing readings.

Select **Include 2 more questions in scope** and save the download as `scope.json` in the output directory.
The first command below can also write it with `--save-scope "$out/scope.json"` to a new path.
It should exit 1. The second checks the expanded scope.

```sh
python3 "$tool" consequences --basis "$out/inputs" --verify "$out/tika.html" --check
python3 "$tool" consequences --basis "$out/inputs" --scope "$out/scope.json" --check --html "$out/expanded.html"
```

A scope declaration names every additional question, original review and changed job and pins the worker and publisher comparisons and supplemental links.
The reader independently reconstructs the complete declaration.
A changed or missing entry fails verification.
A declaration changes only the expected impact. It authorizes no action, supplies no evidence and leaves publisher intent unchanged.

Use `--check` to flag extra worker effects or any reopening outside the publisher target.
The counts in each column refer to verdicts. The budget warning counts newly affected inputs separately.
A successful scope check can still have unsupported results. Read the coverage and the changed requests.
The earlier superseded Tika job also changes and has no linked question or fresh response.

## Try a different pair

```sh
python3 "$tool" consequences --basis "$out/inputs" --example hop --check --html "$out/hop.html"
```

The Hop budget affects two different questions.
Select **Publisher target** in that page. Tika still changes under the stricter rule, independently of the Hop measurements.
Choose **Separate run** to see the Hop test and its four readings.

* Use `--pick FILE` with a saved [budget pick](precision.md) on the selected parent. The reader solves the original request again and replays every changed dependency.
  Only the exact prepared Tika pick or the original witnessed Hop selection has its own attached measurement.
  For a new full budget pick, use [the separate evidence check](#which-earlier-runs-still-apply) to compare other experiments.
* To substitute another [focused publisher review](controls.md#reopen-one-question), provide both `--focus FILE` and `--witness FILE FINGERPRINT`.
  The reader checks the original exchange and rejects implementation disagreements, including failed simulations.
  A correct implementation may still reopen more questions than intended.
* Use `--json` for every supported and unsupported question, changed job, PR outcome and input digest.
  A missing verdict is JSON null. An explicit `open` is a decision on available evidence.

## Choose what else can change

Open **Find a question** and search for `Hadoop`. Select **T4.1** in Hadoop #8518, assessment `schedule-cover-1`.
Under **Can the budget change for this question alone?**, select **Estimate**.
The smallest change reaches 34 questions. Of those, 31 are affected by every eligible choice, including the target itself.
Select **X4.3** in Resilience4j #2506 and **Keep these inputs**.
One changed request now reaches 98 questions through the same shared session.
Choose **Save budget.json** to declare that full set of worker effects.
Switching groupings keeps your protected inputs.
Changing the question or switching the comparison in the table resets the preview to the checked selection.

Reproduce the two proposals or substitute the download for the [second file](examples/hadoop-keep-resilience.json).

```sh
examples=llm-dlc/tools/loop_review/examples
python3 "$tool" consequences --basis "$out/inputs" --pick "$examples/hadoop-estimate.json" \
  --html "$out/hadoop.html" --check
python3 "$tool" consequences --basis "$out/inputs" --pick "$examples/hadoop-keep-resilience.json" \
  --html "$out/kept.html" --check
```

Open **One path from a changed request**.
In the first proposal, T4.1 loses its measurement directly.
In the second, the change reaches a Commons Pool comparison. The next session turn takes that result as input.
The same session starts the Hadoop assessment, so its continuation also needs new evidence.
The explanation shows one shortest path. The complete list of changed ancestors stays under **Worker inputs and publication**.

The [planner](finite_forks.py) starts with the eligible groups on the signed parent.
It keeps the parent’s limits, exceptions, protection of exposed passes and choice of launches.
A group moves together. Only one target must be reached, and adding groups can only add consumers.
One eligible group is therefore enough whenever any solution exists.
The reader minimizes affected questions, then changed requests, then the original group order.
It computes unavoidable questions by intersecting the affected sets of every remaining choice.
A question outside this intersection can be protected individually. Protecting several together can eliminate all choices.

A `factory-finite-pick/v1` names a publisher index, grouping, sorted protected indices, changed job IDs in dependency order and all affected publisher indices including the target.
It pins the signed parent, publisher inventory and supplementary links.
Every returned pick is solved again, replayed through all time decisions and checked in both directions on all paths.
The new format declares the affected set directly. The earlier budget picks use the separate `--scope` declaration.
A new pick has no worker attachment, even if it chooses the same jobs as the earlier Tika proposal.
Use the original proposal with its scope file to review the separate measurement.

## Which earlier runs still apply?

Choose **Estimate** for Lucene #16982, question **adjacent** in **cursor-audit-1**.
Save **budget.json** and compare it to [the same selection](examples/lucene-estimate.json).
Add `--match` to check both earlier experiments for this proposal.

```sh
python3 "$tool" consequences --basis "$out/inputs" --pick "$examples/lucene-estimate.json" \
  --match --check --html "$out/matched.html"
python3 "$tool" consequences --basis "$out/inputs" --pick "$examples/hop-prepared.json" \
  --match --check --html "$out/hop-prepared.html"
```

Open **matched.html** and choose **Inspect the earlier experiments**.
The Lucene change also affects Tika.
Follow **detector** and compare the last two columns.
The old experiment can support three Tika decisions.
Lucene still needs evidence.
To see a refusal, choose **Estimate** under the detector and save a new proposal.
That changes an earlier setup input.
The experiment depended on the original setup.

In **hop-prepared.html** the two request digests differ.
The [matcher](finite_match.py) verifies each in its own format.
The signed implementation binds the effective step limits explicitly.
The budget pick binds the job limit and derives those limits with the pinned step rule.
The common comparison binds the entire recorded job including its opaque context, both sets of limits, the prepared input and the history and dependency digests.
It requires the same bytes for both experiments.

Only a direct measurement with its unchanged setup can supply evidence.
The reader restores the experiment’s signed parent and its exact original pick or attempt before checking the packet.
It checks every question and control against the proposed dependency paths and the witnessed publisher answers.
The new pick keeps its own digest, declared effects and unanswered requests.
No execution authority transfers.
The last column reports the previous experiment on comparable inputs.
It gives no guarantee that a new execution would return the same readings.
Unrelated experiments contribute nothing and need no additional worker journal replay.

[Reach and timings](../../loops/getintheloop-north-star-results.md#which-earlier-runs-still-apply)

## Plan a change across PRs

Choose **Add to plan** on a question, then find another question and add it too.
Select **Keep inputs** on a question whose original worker inputs must stay available.
Open **Plan a joint change** to review or remove selections.
The command uses publisher indices in this pinned inventory.
It leaves the current report intact.

For Hop #9538 and Tika #3543, the prepared plan changes three requests.
Use the following command or pass [the saved choice](examples/hop-tika.json) to `--pick`.

```sh
python3 "$tool" consequences --basis "$out/inputs" --questions 504 574 --by prepared \
  --match --html "$out/both.html" --check --save-pick "$out/both.json"
```

Open **Inspect the earlier experiments**.
Both earlier runs apply to their own questions.
The two PR outcomes can be assessed again.
The stricter publisher still leaves Tika partial.
One superseded request has no answer.

Try three targets in Lucene, JUnit and Spring Boot.

```sh
python3 "$tool" consequences --basis "$out/inputs" --questions 516 915 1052 --by estimate \
  --prefer questions --match --html "$out/questions.html" --check
```

Open **Compare priorities** and choose **Protect PR outcomes**.
The preview counts every question and complete primary outcome that would lose an input.
It gives no credit for an earlier experiment.
Save **outcomes.json** in the output directory.
To replay that plan, use the command below or repeat the first selection with `--prefer outcomes`.

```sh
python3 "$tool" consequences --basis "$out/inputs" --pick "$out/outcomes.json" \
  --match --html "$out/outcomes.html" --check
```

* `--prefer questions` minimizes the number of affected questions across all targets.
* `--prefer outcomes` first minimizes affected primary outcomes, then affected questions.
  Each complete intent set counts once when any of its members loses an input.
* `--prefer separate` combines the best single choice for each target under the same protections.

The defaults are `--by prepared` and `--prefer questions`.
For a required protection use `--keep` followed by one or more publisher indices.
With `--keep 0 573` the three-target estimate example has no solution.
The reader identifies target 516 as unreachable and writes no plan.

The [solver](scope_minimum.py) selects disjoint groups of jobs.
It counts overlapping sets of affected questions and PR outcomes once each.
Ties go to fewer changed requests, then fewer groups, then the lexicographically earliest sorted group indices.
Each recursive step chooses a remaining target and tries every eligible group reaching it.
A search that would exceed 100,000 branches stops without claiming an optimum.
A `factory-finite-pick/v2` binds the targets, protections, grouping, priority, groups, ordered jobs and affected question and primary indices.
The reader recomputes all three previews, checks the selected one against the saved bytes and independently replays every time decision, worker path and primary outcome for the selection.
[Results on the full inventory](../../loops/getintheloop-north-star-results.md#plan-one-change-across-prs)

## Try several choices in one reader

Start the [offline reader](README.md#share-and-verify) with `python3 -I reader.pyz consequences --basis inputs --forks`.
Each input and reply is one line of JSON. The first reply gives the parent, publisher, inventory and links pins and the ordered questions.
Their positions are publisher indices. The `linked` field gives the original JVM index when one exists.

```json
{"question":478}
{"question":478,"keep":[979]}
{"question":574,"keep":[575]}
{}
```

The first two replies include the choices above under `options.estimate`.
The third tries to change the detector while keeping its control. All three choices are null.
The empty object checks the initial comparison with the registered measurement.

For a joint plan send `{"questions":[516,915,1052],"by":"estimate"}` with optional `keep`.
List indices in ascending order without duplicates.
The reply gives the three previews under `questions`, `outcomes` and `separate`, or the list of `unreachable` targets.

Send `{"pick": PICK}` with one returned object in place of `PICK`.
A `checked` reply gives the report digest, counts, affected questions, scope status and paths.
For an earlier pick, send the returned `expansion` as `scope` with that pick to declare the additional effects.
A refused line leaves the next trial independent.
For a full budget pick, include `"match":true` alongside `"pick"` to receive the experiment checks under `matches`.
Only checked replies replay the complete change. A choice is a preview.
To reproduce a checked reply in a new process, save the pick as sorted compact JSON with one trailing LF and use `--pick FILE --expect SHA256`.

[Reach and latency on the full inventory](../../loops/getintheloop-north-star-results.md#which-other-questions-must-change)

## Share and verify

The four private inputs are `history.loop`, `inputs.loop`, `reviews.loop` and `links.loop`.
Transfer them only to an authorized reader. Check the standalone reader and the comparison digest independently.
The reader can recreate the page without Git, a JVM or network access.
It compares all received bytes without executing code from the page or the witnesses.

```sh
python3 "$tool" reader "$out/reader.pyz"
(
  cd "$out"
  python3 -I reader.pyz consequences --basis inputs --verify tika.html \
    --expect ba88a9dd972be83e841fed7d9639ea52a6bfe88d8c1b1bc59e43a3f5e614df7e
)
```

The [reader](consequences.py) restores the selected signed worker review, checks the [publisher exchange](examples/tika-control.loop) on all 10,875 registered calls and compares the two inventories by assessment path, question ID and review hash.
The local witnesses cover process exchanges. Neither authenticates a worker or the imported project records.
The prepared Tika budget is an unsigned fork of the witnessed parent.

The [additional import](finite_capture.py) checks plans, handoffs, collector inventories, execution and observation files, and the separate setup receipts for 38 finite decisions outside the signed JVM paths.
It covers test oracles, configuration, packaged resources and optional contract audits.
These links have their own pin. None of these assessments needs the reconstructed publication leg of a shared session.
The [path reader](finite_paths.py) rechecks the worker and setup identities, requires the same dependencies for each question and control, and compares forward propagation with the reverse list of consumers.
All 1,021 original paths must retain their original state and indices.

The original worker graph and the finite review have 905 questions in common.
The extra links bring worker coverage to 1,059 questions, including 116 formal or paired decisions outside the finite comparison.
All 943 finite decisions now have paths. The other 338 questions stay visible.
Primary outcomes require a complete supported set of intent questions in the same assessment.
The separate measurement must match the [checked branch](branch.md#check-the-decision-on-the-new-branch), its fresh receipt and the candidate answers on that exact packet.
The comparison never completes the historical request or publishes a new verdict.
