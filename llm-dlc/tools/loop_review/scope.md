# Choose which results to reopen

Can a reviewer bring the Apache Tika #3543 detector question back for fresh evidence and keep the other results?
The [test proposal](examples/tika-detector.json) would start checking for stalls at twice the estimate.
The original duration of every affected test fits inside the proposed limit.
A new request still needs its own result.

## Find the tradeoffs before choosing a target

How much of a timeout change can we keep if reopening a published result is expensive?
Give each retained worker change one point and subtract a price for each distinct linked question blocked.
The [planner](../../../engine/README.md#price-a-shared-consequence-once) finds every choice that wins at some nonnegative price, including fractions.
At equality it keeps the larger set of changes. A strict cap on blocked questions can have a different optimum.

```sh
tool=llm-dlc/tools/loop.py
intent=llm-dlc/tools/loop_review/examples/earlier-stall-checks.json
batch=d37bf625f50c391949e02aaa556a60c9d7f8e9737a40e1bdd19f32cec7e2c1b2
python3 "$tool" paths --rounds --finite --intent "$intent" --tradeoffs rule --expect-sweep "$batch"
```

**Through** is the inclusive upper price in worker changes per blocked question.
At price 2, choice 6 retains 933 requests and blocks 33 questions. Choice 7 keeps 927 and blocks 30.
Both score 867. Just above 2 the latter wins.
At price 10, choice 10 keeps 759 changes and blocks three questions. Eight passing jobs crossed a tighter deadline.
Choice 11 blocks no linked questions. Two passing jobs still crossed a tighter deadline.
Each changed request needs its own result. The remaining 222 unlinked questions stay unknown.

Use a private directory with fresh file names to reproduce choice 10, inspect its dependencies and check the returned scope.
`--select` always runs ordinary scope replay before saving a draft or proposal.

```sh
out=$(mktemp -d "$HOME/.cache/in-the-loop/prices.XXXXXXXX")
report=82a2787023efab50f7396ce562c5d272a92ab4e4fd1199c0a4179736a9bed871
python3 "$tool" paths --rounds --finite --intent "$intent" --tradeoffs rule --expect-sweep "$batch" \
  --select 10 --check --expect "$report" --save-scope "$out/scope.json" --draft-rule "$out/runner_time.py" \
  --save-history "$out/factory.loop" --save-evidence "$out/inputs.loop" --html "$out/prices.html"
python3 "$tool" paths --rounds --finite --scope "$out/scope.json" --check --expect "$report"
```

* `rule` groups changes with the same purpose and estimate. A protected job at that estimate prevents changing its peers.
  Use `--tradeoffs scoped` for a separate schedule based on job identities. Only an estimate rule can produce a draft.
* Changes outside the declared purposes are ineligible. A fixed `--branch` applies throughout.
  Every blocked linked question counts, including one with a pre-existing gap. A fixed loss is charged once even if an optional change also reaches it.
  Jobs without links can still change and count toward the objective. Missing links give no assurance about their impact.
* `--check` on the entire schedule requires no blocked questions on any row.
  With `--select` it checks the selected exact scope. A match says nothing about the acceptability of the price or the historical crossings.
* In `--json`, `factory-question-prices/v1` binds the history, dependency inputs, original proposal and branch.
  Start with `reached` in linked question order. After each row remove its `restoreAfter` indices to get the next target. Only `fixed` remains at the end.
  The sweep digest covers every field except itself. Each row also binds the sorted changed job keys and the ordinary v1 scope.
  The reader checks the complete output inventory forward at each price. Selection checks the exact requests, scope, question counts and crossings against full review.
* On the [signed review pipe](forks.md) ask for `{"tradeoffs":"rule"}`. Use the chosen indices in a subsequent `{"target":[...],"audit":true}` request.
  The proposed rule and historical preview are local calculations. The witness covered the original comparison.

### Try another choice offline

The chart on **prices.html** compares retained changes with blocked questions.
Choose **Inspect 3** on choice 10 to open the three questions that leave the blocked set at choice 11.
Select another row to replace the target, inspect its evidence, then choose **Save scope**.
Manual edits stay available. The chart clears its highlight when you leave its set of choices.

To send the inputs with the chart, use the variables above and a fresh path. Read the [privacy guidance](#send-one-private-file) before sharing.
Have the recipient verify the page against an independent digest with a trusted reader before opening it.

```sh
python3 "$tool" paths --rounds --finite --intent "$intent" --tradeoffs rule --expect-sweep "$batch" \
  --select 10 --expect "$report" --share "$out/review.html"
python3 "$tool" reader "$out/reader.pyz"
page=3d6e2caceb8f386bced46570f6fa5f4235e19515cfbca8d69ff2877b6873edaa
python3 -I -S "$out/reader.pyz" paths --page "$out/review.html" "$page" --check
```

Select row 6 and save its scope as `six.json` beside the page. Check the exact returned target.

```sh
python3 -I -S "$out/reader.pyz" paths --page "$out/review.html" "$page" --scope "$out/six.json" --check \
  --expect a6a8bc1c1181f4a0a88c9dda32764d2f134eb717425df1dc9bd2859c369f5200
```

This choice changes 933 worker requests. Its 33 blocked questions include a refutation.
Ten passing jobs crossed a tighter step deadline. The calculation predicts no fresh outcome.
The recipient can return the scope alone for a [local implementation check](#compare-implementations-with-a-local-witness).
With a [detached reference](reference.md#use-the-original-review-page) they can verify the signed result against this same page.

The shared chart uses `factory-question-page/v2`. Its replay inputs add the comparison digest to the ordinary initial selection and disallow implementation answers.
The reader recomputes the price schedule, checks the original selection belongs to it and regenerates the full page before applying a returned scope.
A new share of that counterproposal is an ordinary scope page. Existing v1 page and scope digests stay unchanged.

## Send one private file

Use a trusted checkout, Python 3.11 or newer and local Git history for the first import.
Build the reader and write the page to fresh paths.

```sh
tool=llm-dlc/tools/loop.py
python3 "$tool" reader reader.pyz
python3 "$tool" paths --rounds --scope llm-dlc/tools/loop_review/examples/tika-detector.json --share review.html
```

**The page includes the full private projections**, even if only one question is selected.
They contain job and project identities, original charges and private dependency evidence.
Check that the recipient may read the entire history.
Keep any decision to send it separate from making it.
Have the recipient use an independently trusted reader of the same revision and obtain the page SHA-256 separately.

Before opening the file, verify it from a directory containing just the page and reader.
The expected SHA-256 below applies to this Tika example with the original renderer.

```sh
PAGE_SHA256=c7360bc06e5c0e0c224abf64c1a3ceae12273a69d20bbcdc47f45debcfc1edaa
python3 -I -S reader.pyz paths --page review.html "$PAGE_SHA256"
```

The page can verify even when the **proposal fails**. This example misses the detector question.
Open it offline. Choose **Add 4 questions** at the 5,400-second setup job and **Save scope**.
With the download beside the original page, reproduce the counterproposal and make a new page and draft.

```sh
python3 -I -S reader.pyz paths --page review.html "$PAGE_SHA256" --scope scope.json \
  --check --share revised.html --draft-rule runner_time.py \
  --expect 74b62d032a8f76638286b8ad4e3da793eda2b9d2ec4dfed7e93c550a49855274
```

The 1,411-byte download suffices for the author to perform the same check.
The reader verifies the complete original page first, even when checking a returned selection.
A change to the original budget declaration or a different phase fork requires its own review.
For a source comparison, add `--share source.html` to the [implementation check](#check-the-result-and-the-worker-implementation) below.
The recipient uses `--page source.html` and the new file digest. Recorded implementation answers stay bound to their original selection.

The [file format](scope_exchange.py) keeps the ordinary review and a second inert JSON section with the exact inputs.
The reader checks the supplied file digest before decoding that section, replays the data, regenerates the entire page with trusted code and compares every byte.
It never runs the received HTML, a candidate or a worker during verification.
The 64 MiB page limit bounds the file read. Use the separate files for a larger import.
A matching file establishes reproducibility against this evidence. The history and answers remain unsigned.

## Change the fewest requests

How much of the edit is necessary?
Start from the same private page and returned five-question selection as above.
A trusted reader can check the original page and selection, then write a new proposal offline.

```sh
python3 -I -S reader.pyz paths --page review.html "$PAGE_SHA256" --scope scope.json \
  --minimize questions --save-scope minimum.json --check --share minimum.html
```

Open **minimum.html** and compare **Estimate rule** with **Fewest edits**.
Both reach the same five questions.
Only one estimate needs to change.
Select **Would miss 5 questions** for the results that depend on it.
Try the original **Save scope** for a different target.
The minimum view keeps the target fixed while you inspect the alternatives.
Use `minimum.json` in place of `scope.json` in the witness and patch procedure below.

For a change with a second goal, start in a checkout and ask to keep every linked question available.
Require enough time for a full stall window after the new threshold on each failed job where the original proposal would allow one.

```sh
python3 llm-dlc/tools/loop.py paths --rounds --reopen none --minimize stalls --check \
  --intent llm-dlc/tools/loop_review/examples/earlier-stall-checks.json \
  --save-scope stalls.json --draft-rule earlier.py --html stalls.html
```

Compare the 706 changes by estimate with a proposal that changes 98.
Under **Estimate rule**, select **Passes exposed**.
Both steps finished successfully beyond the proposed thresholds.
**Fewest edits** keeps those passes and the inputs behind them intact.
The two necessary groups of legacy jobs account for four and one required windows respectively.

Both objectives protect the historical passes identified by the [step clocks](stall_fit.py).
This includes a crossing, room for a full stall window or missing clock or window evidence on a step with a reduced threshold.
Other changed requests still need new results, including original passes.
A window says nothing about whether the worker would have stalled.

The [search](scope_minimum.py) considers subsets of the compatible purpose and estimate groups.
It counts changed requests on the assessed history.
It excludes groups that would invalidate a protected pass, even indirectly.
A phase change stays fixed.
With `stalls`, each required failure forces its entire group.
For the questions still uncovered, the reader tries every group reaching a selected question and reuses the solution for each remaining set.
Ties favor fewer estimates, then the earliest sorted sequence of purpose and numeric estimate pairs.
A search exceeding 100,000 branches stops without claiming a minimum.
When the constraints conflict, the page shows which targets are reachable and `--check` fails.
Generating a draft requires an exact match and at least one changed budget.

The `factory-question-scope/v2` selection binds the objective, exactness and generated source digest in addition to the original evidence and preview.
The reader recomputes the optimum on receipt, propagates the changes forward and checks the actual worker clocks on each source attempt.
The checkout regression retains the protected worker inputs and checks the required windows.
The minimum concerns these recorded requests under these guards. Dependent jobs, elapsed time and future workloads are separate.
[Measurements](../../loops/getintheloop-north-star-results.md#the-fewest-changed-requests)

## Compare implementations with a local witness

Start with the detector proposal `review.html` and the browser download `scope.json` above.
Use a trusted Linux checkout with Bubblewrap and cryptography 40 or later.
The [writer](proposal_writer.py) includes the **full private page inputs and both source files per attempt**.
Use only trusted local candidates and keep the file private.

This example checks the checkout first, then a draft generated locally from the returned selection.

```sh
python3 "$tool" propose --page review.html "$PAGE_SHA256" --scope scope.json \
  --candidate jobs/runner_time.py jobs/timeout_policy.py --include-draft --out signed.loop
```

The first edit keeps the current factory policy. It misses all five targets.
The draft changes 45 requests and reaches the five Tika questions.
Repeat `--candidate` to include hand-written edits before the draft.
Without either option the writer checks only the checkout. With `--include-draft` alone it checks only the generated edit.
The writer prints the witness fingerprint before any candidate runs and the file digest after recording.
By default it accepts completed comparisons with differences. Use `--check` to require all edits to meet the goal.

The recipient needs only the signed file and a trusted reader with cryptography.
Obtain `SHA` and `KEY` independently. Either pin suffices to start verification.
When available, use `--expect-page` and the returned `--scope` to require the original page digest and exact selection as well.

```sh
python3 -I reader.pyz review signed.loop --expect "$SHA" --expect-witness "$KEY" \
  --expect-page "$PAGE_SHA256" --scope scope.json --attempt 2 --html checked.html
```

Switch attempts in **checked.html** to see each edit, its first failed control and the paths behind affected or missed questions.
The CLI verdict stays attached to the chosen attempt. Omit `--attempt` to check all of them.
The reader verifies the entire registration in either case. Any incomplete attempt prevents success.
Use `--check-runner` only with a trusted build containing the chosen sources to reproduce its three answers locally.

The [registration](scope_review.py) uses [witness frames](witness.md#receipt-format) with schema `factory-question-review/v1`.
It binds the replay data for the original proposal page, its SHA-256, the selected scope and all candidate sources and program identities.
The reader regenerates the entire original page from the data. An implementation page cannot be used in place of a proposal.
The [signed rounds](proposal.md#receipt) use fresh step inputs and supported warnings for each candidate.
The final digest covers both its time comparison and its dependency report.
A passing selection requires the exact blocked set as well as agreement on worker calls, limits and generated controls.
These signatures cover local exchanges. They establish no independent origin for the history, reviewer identity, deployment or replacement verdicts.

## Bring the selection into the checkout

Use a trusted checkout of the original runner and the two-attempt review above.
The first command checks the existing receipt selection and shows the baseline.
The second writes a private patch for inspection. It never applies the patch.

```sh
python3 "$tool" paths --source --checkout --html before.html
python3 "$tool" draft-patch signed.loop --expect "$SHA" --attempt 2 --out runner.patch
git apply --check runner.patch
```

The [patch writer](review_patch.py) requires the reference worker and dependency digests.
It regenerates the guarded rule locally and checks the signed program identity before execution.
For a hand-written change, supply the exact [trusted local sources](proposal.md#return-to-the-checkout).
It reruns all three rounds and compares the entire result, including the paths to published questions, with the selected report.
A worker patch cannot implement a phase fork. Review the budget separately before drafting one.

After an independent review and application in a disposable checkout, check the patch at two levels.

```sh
python3 -B -S llm-dlc/tools/test_runner_history.py
python3 "$tool" paths --source --checkout --share after.html
```

* **Ordinary test.** The [case](scope_case.py) retains every changed request, every job upstream of a linked question and enough additional receipts to repeat the complete typed calls. It keeps the exact estimate guards when selecting [crossing evidence](impact.md#retain-the-steps-behind-an-earlier-stall-check). It checks each changed request by digest and looks up its affected questions on the frozen graph. A different edit that reaches the same questions can still fail. This test allows source refactoring that preserves the checked answers.
* **Full comparison.** The second command reopens the pinned history, rebuilds the graph, executes the trusted checkout's own time sources in isolation and regenerates the complete case. The command uses the original or a `factory-question-case/v1` regression from this procedure. No signed file or browser download is needed. The resulting private page includes the new local answers. Keep the original signed journal to verify the earlier witness.

For a case recorded with the original timeout module, the checked journal changes the local program digest.
The command reruns the original module with the same checkout budget and warning source.
It requires the entire original report and case by digest, and identical typed questions and answers across all three rounds apart from that one module identity.
It reports both digests and uses the checked program's actual answers in the page.
Other source changes still fail the digest check.

Only a matching checkout can write a shared page with this command. Use `--html` to inspect a difference.
The page itself checks the local rule decisions. Verify the checkout separately to establish that its case was reproduced.
The patch contains worker identities and the target reviews' identifiers and digests.
The target covers linked questions at a particular revision. Inspect **Historical passes** in the signed view separately.
A threshold crossing leaves a new worker outcome open even when every linked question remains available.
[Checkout measurements](../../loops/getintheloop-north-star-results.md#rebuilding-the-review-from-the-patch)

## See the conflict

Use a trusted checkout with local Git history and Python 3.11 or newer.
The first comparison imports the factory at `73efcaff`. Keep all files private and use fresh output paths.

```sh
tool=llm-dlc/tools/loop.py
ex=llm-dlc/tools/loop_review/examples
mkdir -p "$HOME/.cache/in-the-loop"
out=$(mktemp -d "$HOME/.cache/in-the-loop/scope.XXXXXXXX")
python3 "$tool" paths --rounds --scope "$ex/tika-detector.json" --html "$out/index.html" \
  --save-history "$out/factory.loop" --save-evidence "$out/inputs.loop" \
  --expect 6271b99a48e6587828ffd54f45ad761374a9d7df991e710e6198f7559e53302b
```

1. In **Individual jobs**, one changed test reaches the detector question. The other 290 changed requests reach no linked question. Open the test ending in `9eebe503`.
2. Switch to **Estimate rule** and select **Missed**. The detector needs two tests. The 5,400-second setup test also supports four other Tika questions. The 600-second test has an independent problem. Thirty-three other tests have identical budget inputs. Follow **Peer** to one of those tests.
3. Select **Add 4 questions** at the setup job to try reopening the five Tika questions together. The estimate rule now changes 45 requests. It reaches all five questions and leaves every other linked question available.
4. Select **Save scope** and place the download at `$out/scope.json`. The proposal binds the selection, both history digests, the original time proposal, any launch edit and a preview. Each selection is an independent proposal. A time receipt alone has no question target.

## Check the result and the worker implementation

A teammate can reproduce the exact proposal without the browser.
The first command below recreates the original budget edit. The second reproduces the broader Tika selection.
Compare the saved scope with the download if available.

```sh
python3 "$tool" diff "$out/factory.loop" --multiplier 2 --allow test \
  --keep build --keep legacy --keep maintenance --keep resolve --keep verify --save "$out/change.json"
python3 "$tool" paths --rounds --intent "$out/change.json" --reopen 'apache/tika#3543' \
  --protect rule --save-scope "$out/tika.json" --check --draft-rule "$out/runner_time.py" \
  --expect 74b62d032a8f76638286b8ad4e3da793eda2b9d2ec4dfed7e93c550a49855274
```

Inspect the draft. On a trusted Linux checkout with Bubblewrap, compare the implementation with all assessed decisions.
Then give a teammate the two private input files, scope and answers. Obtain the [reader](README.md#share-and-verify) and expected digests independently.

```sh
python3 "$tool" paths --rounds --scope "$out/tika.json" --source --runner-time "$out/runner_time.py" \
  --check --save-answers "$out/answers.json" --html "$out/source.html"
python3 "$tool" reader "$out/reader.pyz"
(
  cd "$out"
  pin=e9089f1bfaf74a9f7b733e16851c936c8babcbe8ebb173f4688da9dcf17cd0af
  python3 -I -S reader.pyz paths factory.loop --rounds --evidence inputs.loop "$pin" \
    --scope tika.json --answers answers.json --check --html replay.html \
    --expect 153ed899e02a4700d052e16af5a6e3b8d97ec7feff5b2f9c162cace5c91111a9
  cmp source.html replay.html
)
```

The reader checks three rounds of [worker decisions](impact.md) and tests the exact estimate values, their floating-point neighbors, explicit limits and ceilings.
A changed implementation is assessed on its own answers. A recorded answer packet is unsigned.
Only the local source check executes the trusted candidate. No command installs it.

## Sign a comparison covering the additional measurements

Use the test budget in `$out/change.json` above. The [expanded graph](paths.md#check-the-other-finite-measurements) adds the Tika registry and control to the original five JVM questions.
The minimum still changes five requests. The starting page and declaration cover seven questions and carry new digests.

```sh
python3 "$tool" paths --finite --rounds --intent "$out/change.json" --reopen 'apache/tika#3543' \
  --protect rule --minimize questions --save-scope "$out/seven.json" --share "$out/seven.html" --check \
  --expect 92960d6d5fcc612f13e8317c58a7cfc68dd9bc0ae9ab14629ece98b694b0b9eb
page=c392af5dbb406f7460ab673f9d8f3c0e6110e65d210031bd08103a7c92f3f48f
python3 "$tool" propose --page "$out/seven.html" "$page" --scope "$out/seven.json" \
  --candidate jobs/runner_time.py jobs/timeout_policy.py --include-draft --out "$out/seven.loop"
```

The first candidate preserves the original requests. The second implements the declared change.
Use the witness fingerprint and review digest printed by that invocation for `key` and `sha`. Keep all files private.

```sh
python3 "$tool" review "$out/seven.loop" --expect "$sha" --expect-witness "$key" \
  --expect-page "$page" --scope "$out/seven.json" --attempt 2 --save-reference "$out/seven.ref"
python3 "$tool" review "$out/seven.ref" --from-git --expect "$sha" --expect-witness "$key" \
  --attempt 2 --save-journal "$out/restored.loop"
cmp "$out/seven.loop" "$out/restored.loop"
```

The checkout rebuilds the dependency projection under the original input digest.
A peer without Git can use [the two private inputs](reference.md#share-the-history-once).
The witness covers these local exchanges. The resulting worker requests remain open.

## Change the conversation too

Under **Try an assessment**, select Resilience4j #2506. A budget change can reach just these three questions.
Now include the [effort change at session step 17](rounds.md).
This proposal requires a new final review on Pulsar #25988 even with every Pulsar worker request restored.

```sh
generation=054ff9ae17c3234823e6c684a12eda01537fc6c8a6c97462ff0d5ba0ea73c9f1
python3 "$tool" fork --rounds --generation "$generation" --stage domain --effort medium --save "$out/fork.json"
python3 "$tool" paths --rounds --intent "$out/change.json" --branch "$out/fork.json" \
  --reopen 'resilience4j/resilience4j#2506@schedule-cover-1' --protect rule \
  --html "$out/session.html" --save-scope "$out/session.json" \
  --expect efac6c81f2acb1847f5f684f90ced4373b721902a41fecc22490a5f4c9513bf9
```

Select **Outside scope** to follow a Pulsar question to the changed conversation.
Running with `--check` rejects this proposal.
Adding `--reopen 'apache/pulsar#25988@schedule-cover-1'` explicitly accepts the other nine questions as targets and lets one more test budget change.
The report still leaves 301 questions unknown.

## What the selection means

* Give `--reopen` a PR, append `@NAME` for a specific assessment or `@-` for the base case, then optionally append `:ID` for a single question. Use `--reopen none` for an empty target. Repeating the option takes the union. Only linked questions can be targeted. A saved selection binds ordered positions to the exact projection. Use the original `--rounds` setting when reading it.
* **As proposed** applies both edits. **Individual jobs** (`--protect scoped`) keeps the original worker request wherever the change falls outside the declared purposes or reaches any question outside the target. **Estimate rule** (`--protect rule`) also keeps every job with the same purpose and numeric estimate as a protected change or conflicting inherited exception. Unseen estimates keep the original rule. Explicit timeouts and ceilings still apply. A phase fork stays fixed throughout.
* The [index](question_scope.py) traces all the way back through every changed request, including those downstream of another change. In the dependency model, a change blocks every question it reaches. Keeping all changes that satisfy the constraints therefore retains the most budget changes under each of these two choices. A missed question has no compatible cause. One case can reopen alone only if the fixed fork stays inside that case and the compatible changes together reach every linked question in it.
* The offline browser previews the effect of editing this set. The CLI independently replays each alternative in dependency order and checks the preview before accepting a saved selection. Verify the full report digest separately. Matching counts alone cannot establish integrity or attribution.
* `--check` requires the exact set of blocked questions, no worker decisions outside the declaration and no source discrepancies or failed controls. Drafting also requires **Estimate rule** and at least one changed budget. A question is blocked if a required input changes, even on an already incomplete path. The comparison shows prior gaps separately. Success says nothing about unlinked questions, future stalls, execution cost, or the verdict after a new run.

[Measured coverage](../../loops/getintheloop-north-star-results.md#which-questions-can-reopen-alone)
