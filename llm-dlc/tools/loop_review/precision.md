# Which results can reopen alone?

This planner counts linked JVM questions.
[Check the additional worker paths](consequences.md) before treating a budget choice as isolated across all evidence classes.

Open the signed Tika review in a trusted checkout with [the December history](reference.md).
Keep the generated files private. The planner includes jobs and questions outside the selected PR.

```sh
tool=llm-dlc/tools/loop.py
ex=llm-dlc/tools/loop_review/examples
mkdir -p "$HOME/.cache/in-the-loop"
out=$(mktemp -d "$HOME/.cache/in-the-loop/scope.XXXXXXXX")
python3 "$tool" review --example --map "$out/map.html" --save-journal "$out/signed.loop" \
  --save-basis "$out/history.loop" "$out/inputs.loop"
```

Select **Questions** and search for **Tika**. Open **detector**.
An earlier stall check changes the request to the worker. We want fresh evidence for the detector and want to keep the other linked results.

| Group requests by | Other linked questions needed | Requests changed |
|---|---:|---:|
| Estimate | 4 | 5 |
| Preparation | 0 | 2 |
| Job | 0 | 1 |

**Estimate** changes all matching budgets together when purpose and numeric estimate match.
The smallest option reaches the detector through the setup test, which also supports four parser questions.
Inspect the additions before including them.

**Preparation** further requires the same nonempty set of declared readiness keys and the same answer to “Does this job declare that it replaces another?”
Two replacement jobs share the same inputs and 600-second estimate. Both change from 2,400 to 1,200 seconds.
Only the job ending in `9eebe503` supplies the linked result. A replacement declaration does not establish which attempt ran first or how it finished.

**Job** allows a separate budget on every occurrence. This is the lower bound under the fixed dependencies.
Try **Hop**. Even at this precision both linked questions need the same worker.
Select **Assessments** and filter to **Unreachable** to find a case where the proposal changes none of the required inputs.

## Check a returned choice

Choose **Preparation** for the detector and **Save pick**.
The download contains the parent journal digest, grouping, requested and additional question indices and changed jobs in dependency order.
Use the download in place of the [recorded choice](examples/tika-prepared.json) below.
Obtain the expected report digest independently.

```sh
pick="$ex/tika-prepared.json"
report=ad5c8b905d5de7eb8ba878ebae75567bb2d479a1f581409eea6ba633a1836e28
python3 "$tool" review --example --pick "$pick" --expect-pick "$report" --html "$out/checked.html"
```

Open **checked.html** and compare **Broad proposal** with **Your choice**.
Follow the detector to its worker and readiness producer. Inspect the other changed request under **Changed jobs**.
**Save time receipt** exports the complete per-job policy and time report digest.
Use the pick and parent journal to reproduce the dependency comparison.

On a second machine, give the recipient the two private basis files and the small selection.
Use a [trusted reader](README.md#share-and-verify) with cryptography and add `--basis history.loop inputs.loop` to the example.
Or use the whole signed journal with `review signed.loop --expect SHA256 --attempt 2` in place of `review --example`.
The original witness covers the parent implementation comparison. These budget choices and historical inputs remain unsigned.

## Make a choice from an agent

Start [the interactive reader](forks.md#drive-the-reader-from-an-agent) with `review --example --forks`.
After the ready line, send `{"compare":[460]}`. Indices are ascending, distinct, nonempty and specific to this parent.
Each entry of `options` contains either an unreachable list or a complete `factory-budget-pick/v1`.
To check a choice, send a new object with the chosen option as its `pick` value.
Require `kind=checked` and compare `reportSha256` against the digest from a separate full review.
A refused choice has no effect on later requests. Check the original review and the individual replies separately.

The [planner](precision.py) starts from the parent time proposal and holds launches fixed.
It excludes job groups touching inherited exceptions, unexpected changes, exposed passes or their known inputs.
A declared readiness key describes an operation. It gives no guarantee that the bundle is available.
The [minimum search](scope_minimum.py) minimizes the union of additional linked questions, then the changed requests, then groups and their sorted keys.
Explicit limits, ceilings and unsupported decisions stay in force.
The search stops after 100,000 branches without claiming a minimum.
The map and comparison replies are suggestions. The checked choice recomputes the optimum, replays the time policy and checks the actual changes, protected passes and blocked questions by forward propagation.

The returned policy applies to this history alone. It installs no runner changes.
[Measurements and limits](../../loops/getintheloop-north-star-results.md#how-preparation-changes-the-smallest-fork)

## Test one request in a pick

Use a trusted checkout with the [signed parent](#which-results-can-reopen-alone) restored.
This command checks the [new detector job](../../../verification/jobs/2026/12/16/20261216-103214-loop-test-cfde4d6b663f8d7982bf.json).
The signed attempt changed the setup threshold. The new pick changes the detector worker itself.

```sh
sha=b8048171b0a902c162ee3d07ad2eada91fd11adef9c24b5ab8c44f6badf27f94
job=20261216-103214-loop-test-cfde4d6b663f8d7982bf
question='apache/tika#3543@-:detector'
python3 "$tool" branch "$out/signed.loop" --expect "$sha" --attempt 2 --pick "$pick" \
  --question "$question" --check-job "verification/jobs/2026/12/16/$job.json"
```

For a different request, replace `--check-job FILE` with `--out FILE` to draft a separate test.
The [ordinary preparation and submission procedure](branch.md#return-a-prepared-test-to-a-signed-review) applies.
The parent attempt must match its own goals.
The reader independently replays the pick and binds its digest, full dependency report, parent journal, changed request and bundle to the new job.
Neither the job nor the unsigned pick inherits a witness signature.
The experiment exercises only the specified request at an explicit threshold. The other replacement job reaches no linked questions.

Import a collected result with the same branch command, replacing `--check-job FILE` with `--result "$job" --rev COMMIT --out branch.loop`.
The reader prints the observation digest. Give it to the recipient independently.
With `review --pick`, `--branch FILE SHA256` checks a separate observation for this pick.
The `factory-prepared-test/v2` and `factory-jvm-comparison/v2` formats bind `pickSha256` in place of the signed attempt number.
The selection and the original worker data must both match. A different pick that changes the same job to the same limit still needs its own evidence.

The [JVM check](branch.md#check-the-four-observations-offline) includes any packaged resource checks and controls from the same registered caller.
It requires one linked finite observation, an exact match to the original published review and both sides of each registered claim.
The additional checks have no index in the dependency graph. They can reveal a discrepancy without changing the graph's coverage.

## Reproduce the six detector and resource readings

The [worker observation](examples/tika-detector-test.loop) is a separate unsigned import.
Run this in a checkout with the December history or add `--basis history.loop inputs.loop` with the standalone reader.
The reader needs both example files beside the command when using the standalone version.

```sh
tool=llm-dlc/tools/loop.py
ex=llm-dlc/tools/loop_review/examples
report=ad5c8b905d5de7eb8ba878ebae75567bb2d479a1f581409eea6ba633a1836e28
pin=99f59037470886618c2dd95b51ae7a919f78cc075617d09085f12e8a385b8eec
python3 "$tool" review --example --pick "$ex/tika-prepared.json" --expect-pick "$report" \
  --branch "$ex/tika-detector-test.loop" "$pin" --html detector-test.html
```

Open **detector** to follow the original result into its setup and measurement jobs.
Compare the detector, registry and control values under **Observations on parent and fix**.
The display retains the digest of the packaged MIME registry after the returned value.
The caller and runtime panel includes the worker and collector references.

With the [parent journal and job variables](#test-one-request-in-a-pick) above, rebuild the observation from the local Git objects.

```sh
python3 "$tool" branch "$out/signed.loop" --expect "$sha" --attempt 2 --pick "$pick" \
  --question "$question" --result "$job" --rev 3e4b9e74ef088a9a0abe2843142548f9340f910a \
  --out "$out/observed.loop"
cmp "$out/observed.loop" "$ex/tika-detector-test.loop"
```

[Automatic lookup](branch.md#find-the-collector-automatically) found the same receipt on the writer line.
[Results and limits](../../loops/getintheloop-north-star-results.md#testing-the-detector-in-isolation)
