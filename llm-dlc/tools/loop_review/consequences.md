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

## Measure one remaining question

[The three-project pick](examples/hop-lucene-tika.json) reaches nine questions through four changed requests.
Run the [earlier experiment check](#which-earlier-runs-still-apply) first.

```sh
pick=$examples/hop-lucene-tika.json
python3 "$tool" consequences --basis "$out/inputs" --pick "$pick" --match --check \
  --html "$out/three.html" --expect 4591bf8e81a222c0593de7d7fb99a963d2580635db5d1943aa741685def5aeba
```

Open **Inspect the earlier experiments**.
Hop and Tika have five answers between them.
Four questions from the Lucene #16982 cursor audit still need evidence.
A superseded Tika request contributes no measurement here.

From the checkout, restore the full worker journal and verify the [new test declaration](../../../verification/jobs/2026/12/16/20261216-125657-loop-test-8774eca2e782aca6895e.json).
This reads Git and starts no worker.

```sh
sha=b8048171b0a902c162ee3d07ad2eada91fd11adef9c24b5ab8c44f6badf27f94
python3 "$tool" review --example tika --basis "$out/inputs/history.loop" "$out/inputs/inputs.loop" \
  --save-journal "$out/signed.loop"
request=apache/lucene#16982@cursor-audit-1:adjacent
job=20261216-125657-loop-test-8774eca2e782aca6895e
python3 "$tool" branch "$out/signed.loop" --expect "$sha" --attempt 2 --pick "$pick" \
  --question "$request" --check-job "verification/jobs/2026/12/16/$job.json"
python3 jobs/pipeline.py status "$job"
```

After collection, import the measurement from the committed job.
Use the SHA-256 printed for the private worker observation as `packet` in the second command.
A teammate should verify the digest independently.
A pending job has no packet.

```sh
python3 "$tool" branch "$out/signed.loop" --expect "$sha" --attempt 2 --pick "$pick" \
  --question "$request" --result "$job" --wait 0 --out "$out/branch.loop"
python3 "$tool" consequences --basis "$out/inputs" --pick "$pick" --match \
  --branch "$out/branch.loop" "$packet" --html "$out/returned.html" --check
```

**With evidence** shows the original rule on the branch.
The stricter publisher never saw the new calls, so its four answers stay unavailable.
The two earlier experiments retain their own verified answers under both rules.
An incomparable context, withheld replay or changed observation returns a nonzero status.
Inspect the branch to distinguish them.
A different file digest alone cannot establish a return counterexample.

For another full pick the [branch command](branch.md#repeat-a-public-jvm-comparison) can draft one prepared comparison with `--out`.
It rebuilds the extra links from Git before selecting a direct measurement.
[The worker projection](finite_worker.py) checks the immutable pick and uses publisher indices for the complete registration.
A `factory-jvm-comparison/v3` packet binds the job to the solved pick, original journal, prepared input and candidate request.
The [contract reader](optional_audit.py) compares exact strings and named file hashes on both revisions, checks the published baseline, then regrades the new measurements with their control.
It reads no file named by an observation.
An outcome is limited to the registered audit.
This command never updates a project review.

## Check the stricter publisher on a new branch

Use the [three-project pick](examples/hop-lucene-tika.json), the [collected Lucene measurement](examples/lucene-cursor-test.loop) and the [separate publisher exchange](examples/lucene-cursor-answer.loop).

```sh
examples=llm-dlc/tools/loop_review/examples
packet=7ca319b6f79976bd1304552b81eace6a1cc02f79aa9e1574669ecac4f664e42c
signer=ba9e60fd3b6875d5109e6d0b471ed52537fb8735bd6042c48357d02627a2ee20
python3 "$tool" consequences --basis "$out/inputs" --pick "$examples/hop-lucene-tika.json" --match \
  --branch "$examples/lucene-cursor-test.loop" "$packet" \
  --answer "$examples/lucene-cursor-answer.loop" "$signer" \
  --expect a18b020c4c7aeae9577656f88b9275d9aeddc2562cc6ed683feb6e8ad0bb1935 \
  --html "$out/complete.html" --check
```

Open **Stricter rule · Signed branch answers**.
All four Lucene decisions are established on the new worker’s readings.
Under **Inspect the branch**, remove a reading in the simulation.
Losing a control reopens all four questions.
Choose **Publisher target** to see the Tika decision that still changes.

The first signed exchange covered the two earlier experiments.
The [branch verifier](finite_answer.py) checks a second registration against the exact original publisher comparison and journal, the new finite replay and the ordered input bytes.
It reconstructs the fresh grades, calls and challenges.
It requires the same publisher source, a complete signed response and agreement on all decisions.
A missing receipt or reading must leave its question open.
A changed control rule, worker packet, witness identity or interrupted exchange fails verification.
An omitted `--answer` keeps the stricter verdicts for that worker unavailable.
A local witness covers what the process received and returned.
The worker’s report remains an import.

To measure the publisher on another checked branch, use the checkout command above with that pick and worker packet.
Replace `--answer FILE FINGERPRINT` and `--expect DIGEST` with `--record-answer "$out/answer.loop"` and choose a new HTML file.
This explicit operation executes only the locally generated draft in an isolated process after matching its source digest against the original publisher.
It creates a new key and a new journal, keeping the previous registration intact.
Send the receipt and fingerprint separately.
Verification needs no process or network access beyond the reader itself.
[Measured results](../../loops/getintheloop-north-star-results.md#a-checked-answer-on-the-new-branch)

## Reuse a branch on another proposal

Keep the inputs to one successful comparison as a regression case.
From [the checked Lucene branch](#check-the-stricter-publisher-on-a-new-branch), export the original budget choice, worker packet and signed answer to a single private file.
The command uses the variables from that example.

```sh
python3 "$tool" consequences --basis "$out/inputs" --pick "$examples/hop-lucene-tika.json" --match \
  --branch "$examples/lucene-cursor-test.loop" "$packet" \
  --answer "$examples/lucene-cursor-answer.loop" "$signer" \
  --save-experiment "$out/experiment-1.loop" --check
```

Authenticate the printed SHA-256 separately.
It commits to the complete payload including the worker import and the witness fingerprint.
The witness covers the local publisher exchange.
The file itself grants no authority to run a job or change a published assessment.

```sh
experiment=07fcb1473c588548e7659f5b0b18a5892949734c3cb0f26e2665c8ad0b0329d7
python3 "$tool" consequences --basis "$out/inputs" --questions 516 --by prepared \
  --match --experiment "$out/experiment-1.loop" "$experiment" --check --html "$out/direct.html"
python3 "$tool" consequences --basis "$out/inputs" --questions 516 --by job \
  --match --experiment "$out/experiment-1.loop" "$experiment" --check --html "$out/setup.html"
```

Both choices affect four questions in Lucene #16982.
In **direct.html**, choose **Inspect the earlier experiments** and open **adjacent**.
The experiment used the proposed threshold on the same preparation.
Under **Signed answer**, follow the four decisions back to the witness and its 40 missing evidence checks.
In **setup.html** a different job changes the preparation.
All four answers remain unavailable.
[Results](../../loops/getintheloop-north-star-results.md#reuse-one-experiment-across-proposals)

Supply one `--experiment FILE SHA256` per additional measurement, in the same order when verifying a comparison.
For `--forks`, supply the files at startup. Only requests with `"match":true` can use them.
The reader replays each original pick on its own signed parent, checks the complete registration and caller, and verifies the signed answers against the active publisher.
It accepts only matching readings and checked replays.
Two experiments for the same measurement or worker job are ambiguous and stop the comparison.
The reader checks the new pick separately, including the dependencies of every question and control.
The new proposal retains its own changed requests and scope even when all verdicts have evidence again.

## Plan around verified evidence

Start with [the exported Lucene experiment](#reuse-a-branch-on-another-proposal).
Use the individual job grouping to change one budget behind each of four questions.
These are Hop, Lucene and two separate assessments of the same Tika PR.

```sh
python3 "$tool" consequences --basis "$out/inputs" --questions 504 516 568 574 --by job \
  --match --experiment "$out/experiment-1.loop" "$experiment" --prefer evidence \
  --save-pick "$out/plan.json" --check --html "$out/plan.html"
```

Open **Compare priorities**.
The first two proposals change three requests and leave all 13 affected decisions without support.
Select **Reuse evidence**.
Changing four direct measurements reaches the same questions.
The earlier experiments supply nine verdicts and three of the four primary outcomes.
Choose **First question needing evidence** to open the Tika parser.
Its inputs differ from the detector’s, even though both run on the same revisions.

The planner first checks the candidate measurement requests on their own, with no setup edits.
It checks their full worker contexts and both publisher rules.
A group can recover a question only if that direct measurement is its sole changed input.
Every job belongs to at most one group in a grouping.
Any other group reaching that question changes an additional input and blocks recovery.
Taking the union of unanswered questions therefore accounts for interactions between groups, including shared setup changes.

The new priority minimizes, in order, unsupported complete primary outcomes, unanswered finite questions, all affected paths, changed requests, group count and the ordered group indices.
A protected question cannot be affected, even if the reader could recover its verdict.
The reader checks the selected forecast against all forward paths and both publisher verdict sets before considering a new branch.
Other plans are previews. Select one and save its pick to replay it.

A `factory-finite-pick/v3` binds the same fields as version 2 and the list of direct publisher indices assumed eligible for reuse.
Use `--pick` with `--match` and the same experiments to check [the saved choice](examples/direct-evidence.json).
A changed assumption fails the comparison. Replan with `--questions` to consider additional experiments.
The full report pins the actual measurements, witnesses and remaining questions.
The [branch command](branch.md) can check a selection conditional on its declared assumptions without importing any previous answers.
It still verifies the original registration and the new request independently.
An experiment on that branch can be reused without carrying its entire planning history.

For a plan with a separate worker, choose SQLite JDBC #1486 in place of the parser and group by prepared inputs.

```sh
python3 "$tool" consequences --basis "$out/inputs" --pick "$examples/hop-lucene-tika-sqlite.json" \
  --match --experiment "$out/experiment-1.loop" "$experiment" --check \
  --expect ccc5c67632179a31095386e2efce8f1c66c1ae483d9ca3db9b725f9fb9b10634
```

[What the search found and where it stopped](../../loops/getintheloop-north-star-results.md#choose-a-budget-with-evidence-in-hand)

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

Add `"match":true` to the joint plan request for a fourth choice under `evidence` and the predicted `support` for each priority.
Check the returned evidence choice with `"match":true` too.
A plan with an additional supplied experiment also shows these four forecasts when checked with matching enabled.

Send `{"pick": PICK}` with one returned object in place of `PICK`.
A `checked` reply gives the report digest, counts, affected questions, scope status and paths.
For an earlier pick, send the returned `expansion` as `scope` with that pick to declare the additional effects.
A refused line leaves the next trial independent.
For a full budget pick, include `"match":true` alongside `"pick"` to receive the experiment checks under `matches`.
Only checked replies replay the complete change. A choice is a preview.
To reproduce a checked reply in a new process, save the pick as sorted compact JSON with one trailing LF and use `--pick FILE --expect SHA256`.

[Reach and latency on the full inventory](../../loops/getintheloop-north-star-results.md#which-other-questions-must-change)

## Share one private page and fork it

A complete HTML page carries all four private inputs, the proposal, scope and any additional experiments, custom publisher exchange, worker branch and answer used by this comparison.
It discloses **the full history and original worker evidence** to the recipient.
Share only with authorized readers. Authenticate the page SHA-256 and the matching standalone reader independently.
Verify a received page before opening it in a browser.

For a first example, use the [prepared inputs](#what-does-a-fresh-run-settle) and [exported experiment](#reuse-a-branch-on-another-proposal) above.

```sh
python3 "$tool" consequences --basis "$out/inputs" --pick "$examples/direct-evidence.json" \
  --match --experiment "$out/experiment-1.loop" "$experiment" --share "$out/review.html" --check
python3 "$tool" reader "$out/reader.pyz"
```

With just `reader.pyz` and `review.html` in the receiving directory, set `page_sha` to the trusted file digest and run the following commands.

```sh
python3 -I reader.pyz consequences --page review.html "$page_sha" --check
python3 -I reader.pyz consequences --page review.html "$page_sha" \
  --questions 504 516 --by job --prefer evidence --match --share smaller.html --check
```

The first command compares every byte with the replay.
The second checks the same page first and writes a new self-contained page on a different choice.
A page can also start the [interactive reader](#try-several-choices-in-one-reader) with `--forks`.
The original worker and publisher history stay fixed.
An attached worker branch stays on its original pick. Use `--carry` on a new matched proposal or pipe to check it as another experiment.
This requires matching original and fresh readings, a checked replay and a signed publisher answer.

### Recreate the four-project handoff

Restore the signed worker journal as in [the Lucene example](#measure-one-remaining-question).
The following checkout command needs the [SQLite test](../../../verification/jobs/2026/12/16/20261216-132810-loop-test-3f658875dd040aa2164d.json) and its collector commit locally.
It starts no worker.

```sh
selection=$examples/hop-lucene-tika-sqlite.json
python3 "$tool" branch "$out/signed.loop" --expect "$sha" --attempt 2 --pick "$selection" \
  --question 'xerial/sqlite-jdbc#1486@-:nulls' --result 20261216-132810-loop-test-3f658875dd040aa2164d \
  --rev 112696fd90bf86bb1471fe8fb41be97ad7185bce --out "$out/sqlite.loop"
python3 "$tool" consequences --basis "$out/inputs" --pick "$selection" --match \
  --experiment "$out/experiment-1.loop" "$experiment" \
  --branch "$out/sqlite.loop" aa4ef345d92df380995b1c971a57e9198d7cf01081c5de5f3d45d4eea601d9de \
  --answer "$examples/sqlite-jdbc-answer.loop" 22123cece3db75c233d3aab0866b52cb0935206350ff05cfcb6e41336f3d2848 \
  --check --expect e9db3088a9732ea6b02a295ad4b8e145c9937d7e5744b4fcc43759fa71bfefa2 --share "$out/four.html"
```

In the receiving directory use the new page SHA-256 with `four.html`.
The four earlier experiments now give the next reviewer a choice between changing preparation and changing individual measurements.

```sh
python3 -I reader.pyz consequences --page four.html "$page_sha" --carry \
  --questions 504 516 574 1279 --by job --prefer evidence --match --share fork.html --check \
  --expect 83bb1c41d40d0e19a37bf58e01640e16decd4b62595126c258b6facab36cf5d4
```

In **fork.html**, open **Compare priorities**.
The same four-request allowance supports three or eleven affected decisions, depending on which requests change.
Choose **Publisher target** to check the Tika reopening.
The **Reproduce** panel gives the verification command for the current page.
Replace `review.html` with its actual file name.
[Results and timings](../../loops/getintheloop-north-star-results.md#one-private-page-for-four-projects)

The [format](finite_exchange.py) stores canonical JSON compressed with zlib as an inert base64 block.
Both page and decompressed evidence are limited to 64 MiB each.
The reader checks the outer digest before decoding, rejects incomplete or trailing data and reconstructs the exact input bytes and HTML.
The page digest pins one transport. The comparison digest remains independent of compression.
A checkout can recover the four original inputs with `--save-basis DIR`.
To export an attached signed branch separately, use `--save-experiment FILE` on the verified original page.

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
