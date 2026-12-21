# Review a change to the factory

For `stale engine` or `missing engine`, use the command in the diagnostic from the prepared checkout root.
It rebuilds just the [compiled reader](../../../engine/README.md#use-the-engine-from-python) in the target
the command tried to load. Queue [missing inputs or work above the inline limits](../../../CLAUDE.md#verification-jobs).
Repeat the original check with the same reader selection. A Python-only pass leaves the Rust reader unverified.

## Review a worker and publisher change together

```sh
python3 llm-dlc/tools/loop.py consequences --html review.html
```

[See what a fresh run settles](consequences.md) in Tika #3543.
Follow a changed request to three questions, see why the PR would remain partial under a stricter control rule and return an exact declaration of the additional impact.
[Try a smaller change](consequences.md#choose-what-else-can-change) for any question and see which other inputs must change with it.
[Check earlier experiments](consequences.md#which-earlier-runs-still-apply) against the changed requests before commissioning more work.
[Plan across PRs](consequences.md#plan-a-change-across-prs) to minimize affected questions or protect primary outcomes.
[Measure a remaining question](consequences.md#measure-one-remaining-question) with a separate worker branch.
[Check the publisher on that branch](consequences.md#check-the-stricter-publisher-on-a-new-branch) with its own signed answer.
[Reuse that experiment](consequences.md#reuse-a-branch-on-another-proposal) on later proposals with equivalent requests.
[Choose which budgets to change](consequences.md#plan-around-verified-evidence) to leave the fewest PR outcomes unsupported.
[Share one private page](consequences.md#share-one-private-page-and-fork-it) with the evidence to verify and fork it offline.
Use `consequences --forks` to check several alternatives on the same history.
Keep the page private.

## Try a stricter rule for project verdicts

```sh
python3 llm-dlc/tools/loop.py controls --html controls.html
```

[Compare control rules](controls.md) on the original observations.
See why a control that still passed would reopen 25 decisions under a stricter policy.
Trace an indirect change to its first failed check and copy a pinned command for the chosen alternative.

[Reopen only the Tika detector](controls.md#reopen-one-question).
A reviewer can save a question from the page, compare the narrowest rule that changes it and check the other decisions that must change with it.

[Check a publisher edit](controls.md#check-an-edit-to-the-publisher) against those decisions, the two worker branches and simulated evidence loss.
See the first disagreement, what it means for the PR and which other proposals the same edit would satisfy.

[Keep the first counterexamples](controls.md#keep-counterexamples-for-the-next-edit) as a small regression file for the next change to the publisher.

[Test the checkout publisher](controls.md#bring-the-rule-into-the-checkout) with `python3 llm-dlc/tools/loop.py publisher`.
A matching signed comparison can become a patch with its regression and the expected PR outcomes.

## Reproduce a change and its worker test

[Compare two signed implementations](proposal.md#compare-signed-implementations) at the first different answer, worker request and affected question.
The reader can check references returned by two different witnesses against one verified page.

[Restart at a signed request](proposal.md#reopen-the-review-at-a-signed-request) and check the same outstanding work from a compact series of earlier versions.
A recipient can reopen one pinned review or audit every original file offline.
[Compare copies from several observers](proposal.md#reconcile-copies-from-different-readers) and find the first conflicting signed record, even if every implementation passed.

```sh
python3 llm-dlc/tools/loop.py review --example --html tika.html
```

[Rebuild a signed review](reference.md) from the December history in a trusted checkout.
Compare a 45-request edit with a five-request edit, follow one changed test to a fresh worker result and recover the original journal for another fork.
Keep the page private.

[Compare the smallest forks](precision.md) with `review --example --map map.html`.
Choose a budget by estimate, by preparation or by job. Reopen just the detector and check the result with `review --example --pick pick.json`.
[Check the new detector job](precision.md#reproduce-the-six-detector-and-resource-readings) against the original detector, registry and control observations.

[Try another question in milliseconds](forks.md) with `review --example --forks`.
Find the smallest compatible set of questions, check it against full replay and use the original page to review a new edit for Apache Hop.

[Compare the fresh JVM observations](branch.md#check-the-four-observations-offline) with `review --example hop --html hop.html`.
[Check the resulting decisions](branch.md#check-the-decision-on-the-new-branch) with the same rule used in project reviews.
Inspect the external caller on the parent and fix, then remove either control reading in a simulation to see which questions reopen.

## Choose which questions to reopen

```sh
python3 llm-dlc/tools/loop.py paths --rounds --scope llm-dlc/tools/loop_review/examples/tika-detector.json --html detector.html
```

[Follow the Tika detector](scope.md) to two tests with different reasons to keep their budgets.
Select **Add 4 questions** to find an implementable change, then save and verify the proposal.

[Send one private file](scope.md#send-one-private-file) with `--share review.html`.
A teammate can verify the page against its own evidence and return a different selection.
[Check the implementation](scope.md#compare-implementations-with-a-local-witness) against that selection and compare signed attempts in one offline view.
[Draft a patch and keep its evidence](scope.md#bring-the-selection-into-the-checkout).
Run `python3 llm-dlc/tools/loop.py paths --source --checkout` to reproduce the original or patched case in a trusted checkout.

[Change the fewest requests](scope.md#change-the-fewest-requests) for the same target.
Use `--minimize questions` on the returned selection or `--minimize stalls` to retain the opportunity to check earlier for stalls on historical failures too.

[Follow the Tika question into a separate test](branch.md#return-a-prepared-test-to-a-signed-review).
Check which implementation the worker tested, the prepared inputs and the reported counts on both revisions.

## Challenge a reviewed rule on later work

```sh
python3 llm-dlc/tools/loop.py paths --from-plan-rev \
  --plan llm-dlc/tools/loop_review/examples/december-5-stalls.json --html comparison.html
```

[Inspect the 194 blocked questions](fit.md#does-a-rule-still-work-on-later-jobs) and try two narrower rules.
Choose **Earlier jobs only** to see why checking just the added jobs would miss three JUnit observations.

## Find a narrower rule

[Choose a range of estimates](fit.md) that preserves the known inputs behind all linked questions and leaves time to check for a stall on five historical failures.
Draft the rule and compare its implementation offline.

## Trace the inputs behind a result

[Check a runner edit across the factory](paths.md) with `python3 llm-dlc/tools/loop.py paths --source --check`.
Follow a changed resolution job to the prepared inputs of a test, then to the proof launch and published questions that used it.
[Compare four proposals offline](paths.md#try-a-proposal) and save the one that preserves the evidence you need.

## Fork a real proof run

[Follow a shared session across projects](rounds.md) to see how a change can reach the final review while leaving its worker requests intact.

[Compare all eligible launch edits](fork.md#compare-all-launches) or [compare two effort changes on jsoup #2615](fork.md).
Follow one shared setup receipt through two generations and see which historical jobs, watcher charges and published JVM observations each change reaches.

[Edit the setup brief for Jackson Core #1825 offline](fork.md#edit-a-brief-when-the-effort-setting-is-missing) and follow its tasks into eight later assessments.
The downloaded fork keeps the replacement digest. The file stays on the reviewer's device.

## Follow a timeout change into a published claim

After editing the runner, [check its effect on published JVM observations](impact.md#check-published-jvm-observations) from a trusted Linux checkout with Bubblewrap.

```sh
python3 llm-dlc/tools/loop.py impact --claims --check --html impact.html
```

[Open a historical refutation](claims.md) and trace it through the original JVM observations to the setup job behind them.
Try protecting only the refutations, then check the wider rule the runner can implement.

## Follow a timeout change from proposal to worker

```sh
python3 llm-dlc/tools/loop.py tour --progress --html tour.html
```

Open the file offline with JavaScript enabled.
Use Python 3.11 or later and cryptography 40 or later to generate or verify it.
A threshold crossed by five failed jobs leaves room for a stall on only one.
The next two chapters show the difference between having observations and asking for a different threshold.
[Reproduce all four chapters, check the signed example and fork the proposal](progress.md#follow-the-whole-comparison-offline).

## Try four reviews in one file

From the repository root, use Python 3.11 or later with cryptography 40 or later.
Choose a new output path. No Git history, network access, model or worker is needed.

```sh
python3 llm-dlc/tools/loop.py tour --html tour.html
```

Open `tour.html` in a browser with JavaScript enabled.
Start with **Start stall checks earlier**.
Follow the passing crossing into the later history, try **2.000×**, then **Save proposal**.
The [download](window.md#start-with-the-reader-alone) works with the standalone reader and the original Git histories.
Switch between the four reviews without losing your selection.

| Review | What is recorded | What to try |
|---|---|---|
| [Stall checks](window.md) | Two histories of real jobs | Inspect the last crossing on a failed job |
| [Model budget](model-budget.md) | Four planner reports | Remove one token, then try the prompt edit |
| [Prompt fork](turns.md) | Signed observations from a stand-in client | Trace each blocked turn to the first unsupported reply |
| [Runner fix](repair.md#the-eight-job-example) | Worker receipts from a disposable repository | Switch to the eighth job and inspect the newly supported decision |

### Check a received tour before opening it

Use a [trusted build of the reader](#share-and-verify) at the same source revision.
Verify the reader independently of the file you received.

```sh
python3 -I reader.pyz tour --verify tour.html
```

The reader replays all four examples and compares the complete regenerated file with the received bytes.
Add `--expect SHA256` for a separately obtained tour digest.
A different reader version can produce different HTML.
The check never runs code or accepts inputs from the received page.
It establishes agreement with this reader. The original evidence limits still apply.
The **Reproduce all four reviews** section includes commands and digests for each standalone page.

## Choose an earlier stall threshold

With Python 3.11 or later and a fresh output path, open a real review without Git, a worker or a network connection.

```sh
python3 llm-dlc/tools/loop.py window --example --html stalls.html
```

Open `stalls.html`, follow **See the passing crossing** and try **2.000×**.
[Find the range that avoids new crossings on historical passes](window.md).
Inspect both limiting steps, see why the first choice missed a later pass, then check the source edit for your alternative.
On the 4,031-job history, starting at two estimates kept five failed jobs over the new threshold and added no passing crossings.
Only one of the five had enough recorded time for a stall stop.
[Check the window on each step and preview an earlier rule on new work](progress.md).

## Try an offline review

Eight jobs passed. Two limits were wrong.
See how a new worker receipt changes the review with Python 3.11 or later and `cryptography` 40 or later.
Choose a fresh output path.

```sh
python3 llm-dlc/tools/loop.py demo --html review.html
```

Open `review.html` and choose **After 8 jobs**.
The missing 91-second step now has a matching receipt.
Expand **New job** to see the evidence, then select **Budget fix** to see which mistake that earlier draft left in place.
[How to verify each stage](repair.md#the-eight-job-example)

The [standalone reader](#share-and-verify) includes the same small example.
Run `python3 -I reader.pyz demo --html review.html` with no checkout, Git history, network or worker.
The example uses disposable jobs. No command in this walkthrough runs the source inside a review.

## Try a real model budget decision

```sh
python3 llm-dlc/tools/loop.py model-budget --tokens 252237 --html budget.html
```

[Compare the final refusal and the next request](model-budget.md) on a real planner history.
Move the limit by one token or select the example prompt edit.
The standalone reader includes all four public operator reports and both profiles.

## Review your own changes

[Check an edit already in the checkout](impact.md) with `python3 llm-dlc/tools/loop.py impact --check`.
It compares the runner’s actual job budgets, step limits and warnings with recorded decisions.
Add `--intent RECEIPT` for an intentional change.
[Keep the review as a regression test](impact.md#keep-a-review-as-a-regression-test) with `--save-case FILE`.

[Send the edit and its evidence in one file](proposal.md) with `loop.py propose`.
Use `loop.py review` to compare the registered drafts and their consequences offline.
[Return the selected edit to the checkout](proposal.md#return-to-the-checkout) with `loop.py draft-patch`.

[Check two reviewed edits together](combine.md) to see where an earlier stall check would remove the evidence for a warning.
Compare two ways to keep the warning and inspect which other jobs would be affected.

[Check what the worker reported after a change](audit.md) with `loop.py audit-runner`.
Turn a new discrepancy into a single input that `loop.py check-call` can repeat without the history.

[Review a correction against the original history and later receipts](repair.md) with `loop.py repair`.
Carry the missed input into the checkout regression alongside the corrected source.

[Turn a proposal into a runner edit](implementation.md) and check the actual code against the review, including an equality case that history alone misses.

[Witness both implementations](witness.md) to record the exact question, program, order and response for each attempt under a separate signing key.

[Send only the crossing jobs](sharing.md#review-only-the-crossing-jobs) and verify a compact selection against the signed import.
The reviewer can return an exception proposal without receiving the other job records.

[Fork a review with a teammate](sharing.md) to inspect a watcher decision without exposing every job name, return a proposal from the browser and check it against the source tree.

[Replay the queue, controller and trace commands](../../../verification/replay/README.md#check-the-first-difference) in a disposable worker with `python3 llm-dlc/tools/loop.py simulate --workflows --json`.
The checkout driver can identify the first changed command or recovery poll without shipping the complete worker output.
[Simulate delivery failures](recovery.md#simulate-worker-interruptions) with a reproducible seed, or [recover the changed notification](recovery.md) after losing a leader and interrupting delivery.
Check both journals offline.

[Fork a session handover](sessions.md) to trace a compaction change across briefs, save the branch and restart from a checked snapshot.

[Check a prompt change with the text withheld](turns.md) using `python3 llm-dlc/tools/loop.py turns --example --html turns.html`. Trace two lost replies to a changed prompt and a third to an interrupted stream.

[Find the jobs linked to lost replies](turns.md#which-jobs-came-from-the-affected-turns) with `turns --jobs HISTORY SHA256`. Compare a coordinated change with each prompt edited alone.

[Change an instruction or model effort](phases.md) to see which recorded phase would need new work and which later decisions depend on it.

[Follow a session change into a worker decision](sessions.md#follow-the-fork-into-a-worker-decision) to see why one warning depends on an earlier brief.

[Review when a job may use an earlier pass](admissions.md) to inspect its worker, trace the queue through collection and promotion, and find the exceptions needed to preserve a warning.

[Compare CPU, memory and worker ceilings together](capacity.md) to see which constraints overlap and what restoring one limit changes.

[Change the worker ceiling](admissions.md#change-the-worker-ceiling) to see how much concurrent work could still fit on the recorded schedule.

The runner starts sampling for a stall after four times a job’s duration estimate, with a five-minute floor.
What happens if it starts at the estimate instead?
On [one pinned history](examples/earlier-stall-checks.json), 17 jobs had a step that newly crossed the threshold.
Twelve of them passed.
Keeping the original rule for dependency resolution [covers nine of those passes](examples/keep-resolution.json).
[Recheck the rule on later jobs](recheck.md) to see where seven individual exceptions fell short.

Open that fork in a full clone with the recorded commit, using Python 3.11 or later.
The command rebuilds the input from Git, checks both proposals and writes an interactive file you can open locally.

```sh
tool=llm-dlc/tools/loop.py
examples=llm-dlc/tools/loop_review/examples
mkdir -p "$HOME/.cache/in-the-loop"
out=$(mktemp -d "$HOME/.cache/in-the-loop/review.XXXXXXXX")
python3 "$tool" verify "$examples/keep-resolution.json" --against-git --html "$out/review.html"
echo "$out/review.html"
```

Select **First change** to see the budget decision, or **First crossing** to see a recorded step that ran past the new threshold while within the original one.
The two jobs can differ.
The list is in job ID order for reproducibility.
It makes no claim about the order in which concurrent runners acted.
Each job includes the available queue history, limits, recorded observations and evidence locators.

[Run one fresh test on a branch](branch.md) when the historical observation cannot answer a changed request.
You can inspect the example job without running anything.

## Change a rule

Capture once and reuse the history.
Without `--rev`, capture selects the committed workspace parent or Git HEAD.
Each output needs a fresh path.
The commands below use the same pin as the examples.

```sh
python3 "$tool" capture "$out/factory.loop" --rev 73efcaffb19e9e7c4bdada73914ec6077f4510e9
python3 "$tool" replay "$out/factory.loop"
python3 "$tool" diff "$out/factory.loop" --multiplier 1 --allow all --save "$out/early.json"
python3 "$tool" diff "$out/factory.loop" --from-review "$out/early.json" --keep resolve \
    --save "$out/fork.json" --html "$out/fork.html"
python3 "$tool" verify "$out/factory.loop" "$out/fork.json"
```

A parent review must reproduce before its policy can be inherited.
Use `--keep-job ID` to restore a single decision, `--keep PURPOSE` for a group, or change the proposed `--multiplier`, `--floor` (seconds) or `--warning` (ratio).
Exceptions accumulate. Use `--reset keep-job` or `--reset keep` to clear inherited exceptions before adding any new ones.
A new `--allow` selection replaces the previous declaration of intent. Use `--reset allow` to clear the list.
It classifies differences by job purpose and grants no authority.
A fork records its immediate parent’s policy and the digest of its decisions.
The JSON report lists restored jobs, covered crossings and new crossings by ID.

**Try a change that needs no fresh execution.**
The runner warns when total requested step time exceeds twice the estimate, using the recorded two-decimal ratio.
Suppose only verification jobs should get an earlier warning.

```sh
python3 "$tool" diff "$out/factory.loop" --warning 1.5 --allow verify --save "$out/warnings.json"
python3 "$tool" diff "$out/factory.loop" --from-review "$out/warnings.json" \
    --keep build --keep test --keep maintenance --keep legacy --keep resolve \
    --check --save "$out/only.json" --html "$out/only.html"
python3 "$tool" verify "$out/factory.loop" "$out/only.json" \
    --job 20261209-095332-account-for-the-mounted-spring-project-a-c22db379ea41
```

The [broad change](examples/warnings.json) adds one intended warning and 11 surprises.
The [narrower rule](examples/verify-only.json) retains that one warning.
Its job ran a 467.634-second step against a 300-second estimate, a ratio of 1.56.
The original and proposed worker requests match.
The warning can change on that recorded observation.

Use `--json` for the complete report or `--job ID` for one row.
Every job appears once, including jobs with missing evidence.
An unexplained baseline disagreement is a violation and excludes that job from scoring.
Any violation causes a nonzero exit.
`diff --check` also fails on unexpected differences.
An unknown job contributes to the gap count even on a successful check.

## State what a successful time check must establish

On `diff` and `verify`, add a repeatable `--require` to select the properties that must hold.
Use `--assessment FILE` to save a private assessment and keep its printed SHA-256 independently.
The following uses the [earlier proposal](#change-a-rule) and a fresh output path.

```sh
python3 "$tool" verify "$out/factory.loop" "$out/early.json" \
    --assessment "$out/time.json" --require in-scope
python3 "$tool" verify "$out/factory.loop" "$out/early.json" \
    --expect-assessment "$pin" --require settled
```

Use the first command's assessment digest as `pin`.
On the December example the second command reproduces the comparison and still exits 1.

| Requirement | What the assessment checks |
|---|---|
| `consistent` | No observed baseline contradiction. Missing evidence can remain. |
| `in-scope` | Consistent, with no assessed difference outside the stated intent. |
| `covered` | Consistent, with every baseline budget and warning assessed and no declared source gaps. |
| `settled` | Covered, with no worker request awaiting a new outcome. |
| `preserved` | Settled, with every time decision unchanged. |

These requirements apply to the whole selected comparison of time requests and duration warnings at fixed admissions.
Choose one policy with `--select` when using a sweep. A job filter only changes the display.
Stop evidence, delivery, publication, actual costs and authorization each need their own check.
The assessment grants no execution authority. It can be saved even when a requirement fails.

The [assessment](assessment.py) replays the v1 receipt, compares all time decisions with scalar policy replay and binds the Python interpretation to source digests.
This includes normalization, input validation, reference rules, the native adapter and the assessment itself.
The assessment also checks the sign of zero in the original request. A legacy receipt can report a preserved limit while the request bytes differ.
Any such baseline request mismatch appears in `requestMismatches` and fails the assessment.
It uses the same canonical history and receipt on the portable reader and in the checkout.
For signed inputs, use the complete package. The reader checks the publisher signature and each projected field and binds the signed manifest digest. Use `--publisher` to pin the expected signer.
The checkout checks the native build separately. Capture authenticity and the original author's reader remain separate questions.
A changed interpretation requires a new assessment even when the v1 receipt still matches.
Without the new options, ordinary v1 receipts and checks stay unchanged.

## Compare many time policies

Use the captured `factory.loop` from [Change a rule](#change-a-rule) to find the first multiplier where no historical pass newly crosses its threshold.
Keep the history and the trial order fixed when sharing this comparison.

```sh
python3 -c 'import json; print(json.dumps([dict(multiplier=i/100, allow=["all"]) for i in range(100,400)]))' > "$out/policies.json"
batch=39d85395e3a312e04a07292cde63aef4f38485c484a60a588bfef2a9c7de24c8
python3 "$tool" diff "$out/factory.loop" --sweep "$out/policies.json" --expect-sweep "$batch" > "$out/comparison.json"
python3 -c 'import json,sys; print(next(r for r in json.load(sys.stdin)["choices"] if not r["crossingPasses"]))' < "$out/comparison.json"
python3 "$tool" diff "$out/factory.loop" --sweep "$out/policies.json" --expect-sweep "$batch" \
    --select 52 --save "$out/choice.json" --html "$out/choice.html"
python3 "$tool" verify "$out/factory.loop" "$out/choice.json"
```

Choice 52 sets the multiplier to 1.51. Five jobs still cross and 1,949 worker requests differ.
No conclusion about a fresh run follows from avoiding crossings.
Add [`--progress`](progress.md#compare-stops-across-many-proposals) to check how many changed steps could have stopped earlier.
This adds the stall comparisons to the sweep digest.

* Supply a JSON array of 1 to 4,096 objects. Each starts from the same policy, the original by default or the reproduced policy from a signed package or `--from-review`.
* Each object may replace `multiplier`, `floor`, `warning`, `keep`, `keepJobs` or `allow`. Omitted fields carry over. Lists replace the entire previous list and must be sorted and unique. An empty list clears that field. An empty object measures the unchanged parent policy.
* Each choice compares with the recorded baseline. `unknown` counts unassessed jobs. `open` counts changed requests whose outcomes cannot be carried over. `linkedChanges` and `linkedOpen` count changed and unresolved inbox decisions. The three first differences follow job ID order.
* The JSON output carries the history pin, parent report pin when present, coverage, effective policies, counts and `sweepSha256` over the result without that last field. `--expect` still checks the history. Use `--publisher` separately for signed inputs.
* The native reader cross-checks the first, last and every 64th choice by full replay through the Python reference. The standalone reader replays every choice. Both recheck `--select N` through the ordinary review and receipt path. `--check` covers all choices unless one is selected. Only a selected review can write receipts, open job identities or render HTML.

## What the comparison establishes

* [Capture](capture.py) uses the viewer’s [reconciliation](../viewer_snapshot/job_history.py) at a single commit.
  It checks the specification identity, embedded copy and digest, duplicate layouts and applicable index records.
  An index alone cannot supply a result.
  The cohort covers job IDs visible there, with one collected result per ID.
  It cannot count undisclosed jobs or reconstruct every prior attempt.
* [Queue context](lineage.py) requires an explicit submitted run, unique owner and admission.
  It follows ordering and definition events up to the first matching launch.
  A later job can belong to a resumed leg.
  For a [recorded work cycle](../../../jobs/README.md#which-turn-submitted-a-job), the private history also carries `submissionTurn` with the leg, cycle and a digest of the submitting client session when known.
  The first launch alone cannot establish this position. Numbered review packages omit it.
  Missing clocks stay unknown. Collection and the committed index establish local availability only.
* [Replay](timing.py) checks recorded estimates, explicit overrides, ceilings and requested steps using the [budget index](../../../engine/src/budget/sweep.rs).
  The [Python reference](engine.py) and [version 1 rules](time_v1.py) retain the original source pins in receipts.
  Those pins alone omit the adapter interpretation. Use a [time assessment](#state-what-a-successful-time-check-must-establish) to bind it. The checkout [checks the compiled bridge](native.py) against local source separately.
  The portable reader uses the reference throughout. The checkout also uses it for inputs such as negative zero and integers outside the exact projection range.
  The duration warning is checked separately against the runner’s attention entry.
  The comparison holds admission fixed for each job. It does not simulate cascading scheduler changes.
  A step threshold starts stall checks. Only the separate runner ceiling stops work regardless of progress.
  [Step journals](../../../jobs/README.md#step-timeout-evidence) allow a further baseline check where available.
* The opaque context digest covers the specification digest, source, runner and roles, environment, attempt, readiness, original limits and start time as recorded.
  A request binds that occurrence and its effective job timeout.
  With a changed request the result stays open, including downstream warnings.
  Step times and job hours then describe historical exposure only.
  Missing CPU or output samples cannot be synthesized from elapsed time.
  Neither a cancellation nor the cost of running the branch follows from a crossing.
* [The CLI](../loop.py) installs a Python audit hook during historical replay to reject process and socket operations.
  The reader has no dispatch adapter. The hook guards against accidental calls in this program.
  Git capture, explicit source verification and the isolated workflow experiment are separate operations.

## Share and verify

Treat histories and HTML as **private**.
The HTML embeds every projected job, including jobs hidden by a filter.
No command publishes anything. Apply the repository’s disclosure rules before sharing.
A teammate with the pinned source can use just a small review receipt and the matching reader revision.
With permission to share the history, a teammate can also verify offline.
Build a trusted standalone reader with `python3 "$tool" reader "$out/reader.pyz"`.
For ordinary time reviews it uses Python’s standard library.
Signed packages additionally use Python’s `cryptography` library.
[Package format and key scope](sharing.md#what-is-bound)

When adding an offline command or input, check the [standalone reader’s inventory](portable.py)
and exercise the command from the zipapp. For [offline pages](document.py), keep observations
in the inert JSON payload. The content security policy hashes trusted scripts and styles,
including those in locally generated tour chapters. Preserve the exact layout of pinned formats.
Verify a received page with a trusted reader before opening it.

The [history file](files.py) holds a lowercase SHA-256 line followed by a single JSON line, each terminated by LF.
The hash covers only the JSON bytes.
Version 1 uses Python’s ASCII JSON encoding with sorted keys, compact separators and finite numbers.
The payload records its schema, source commit, source gap count and jobs in ascending unique ID order.
A review receipt binds the history, time rules and engine source hashes, policy, summary, optional fork and digest of the full deterministic report.
Elapsed review timing and HTML styling sit outside the report.

A digest can detect an edit against a trusted pin.
It cannot authenticate the publisher or establish that a worker ran.
Use `--expect SHA256` with an independently obtained history digest.
Use `verify HISTORY RECEIPT --against-git` to compare the entire import with the pinned tree.
A replacement history and matching receipt from the same untrusted source cannot establish provenance.
