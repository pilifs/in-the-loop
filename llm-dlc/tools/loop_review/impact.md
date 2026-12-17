# Review a runner edit already in the checkout

From a trusted checkout on Linux with Bubblewrap and Python 3.11 or later, run this after editing
[jobs/runner_time.py](../../../jobs/runner_time.py) or the limit and warning functions in
[jobs/timeout_policy.py](../../../jobs/timeout_policy.py).

```sh
python3 llm-dlc/tools/loop.py impact --check
```

By default the edit should preserve every supported observation.
The first invocation imports 4,031 jobs and 213 notifications from local Git at
`73efcaffb19e9e7c4bdada73914ec6077f4510e9`.
It stores a private copy in `~/.cache/in-the-loop/loop-review`.
The reader checks both against fixed digests every time.
The importer needs the commit available locally.
Instead, give `impact` a [capture](README.md#change-a-rule) to change the cohort or a
[signed package](sharing.md) to work with numbered jobs and their notifications.
An ordinary capture on its own has no inbox evidence.

## Try an edit with a known intention

The example calls for an earlier duration warning on tests.
Keep the checkout unchanged and give the candidate process just the edit.

```sh
tool=llm-dlc/tools/loop.py
intent=llm-dlc/tools/loop_review/examples/test-only.json
mkdir -p "$HOME/.cache/in-the-loop"
out=$(mktemp -d "$HOME/.cache/in-the-loop/impact.XXXXXXXX")
sed 's/return rules.warn(ratio)$/return rules.warn(ratio, threshold=1.25 if purpose == "test" else 2)/' \
    jobs/runner_time.py > "$out/edited.py"
python3 "$tool" impact --runner-time "$out/edited.py" --intent "$intent" --check \
    --html "$out/review.html" --save "$out/answers.json"
```

Open the private page. The first change is a passing Pulsar test at 1.50 times its estimate.
The watcher would see a flag. Its response is unknown.
Run the same command without the replacement file on the unedited checkout, choosing fresh output paths.
The original code preserves every observed decision and **misses the intended change**.
The mismatch is visible on the preserved job.
The check exits 1.

The declaration is an ordinary [review receipt](README.md#change-a-rule).
The reader reproduces it before examining the edit, including any parent proposal.
Both the exact decisions and the scope of allowed changes matter.
The totals compare the candidate to history. The mismatch list compares it to the declaration.
A missed change, a different answer, a change outside declared purposes or a failed generated control fails `--check`.
A baseline conflict stops evaluation before running a candidate.
A limit above its ceiling, job budget or explicit maximum fails even without `--check`.
Partial and unknown jobs stay visible. A successful check covers the assessed inputs only.

## Repeat the comparison without running the edit

```sh
python3 "$tool" impact --answers "$out/answers.json" --intent "$intent" --check
```

Supply `--expect SHA256` with the original **report** digest from a trusted source.
A [portable reader](README.md#share-and-verify) accepts the same command with the history as a positional argument.
Use the same history, or for the default example capture the commit above.
The saved packet includes the default inbox observations in that case.
For a signed import, supply the original package, the same numbered intent and `--publisher FINGERPRINT`.
Openings supplied with `--open` are checked separately and do not change the report digest.
Treat all outputs including the HTML and answers as private.

## What the reader checks

The [reference](time_v1.py) preserves the exact original runner bytes named by version 1 receipts.
Historical replay uses this revision even in an edited checkout.
The [comparison](impact.py) accepts trusted Python source, including a separate `--timeout-policy FILE`.
A candidate may change the bodies of `job_limit`, `step_limit` and `warn`, plus the three module defaults.
Each default must remain a nonnegative literal exactly representable as a finite binary64 value.
The scope check preserves the order, number, decorators and signatures of the rule definitions.
It recognizes two versions of journal export and replay.
The original version remains available to reconstruct signed programs.
The checked version detaches sample rows, validates clock and byte ranges and rejects incomplete or malformed observations before comparing a final poll.
The checker matches the parsed bodies of `StepProgress.journal`, `_seconds` and `replay` together.
Mixing their versions or editing the poll or sampling logic fails the scope check.
Use `--timeout-policy llm-dlc/tools/loop_review/time_v1.py` to repeat the original source comparison.
It ignores docstrings and permits new private helper functions beginning with a single underscore.
Use new names, no decorators, annotations or type parameters, and only literal constants as argument defaults.
The comparison uses the parsed structure for scope alone. Even a documentation edit changes the bytes committed by the program and answer digests.
Parsing, poll decisions, sampling and arbitrary pipeline changes need their own review.
This check assumes pure, deterministic functions and normalized inputs.
The [live step adapter](../../../jobs/pipeline.py) passes only the job limit and parsed override.
It handles a zero ceiling such as `0s` directly.
The version 1 historical rule interprets numeric zero as absent.
A receipt where those two interpretations conflict fails the baseline check.
The review does not inspect other changes to the caller.

The reader uses [the proposal builder](proposal.py) to package the two UTF-8 rule files with [the answer adapter](answer_v1.py).
It calls the same executable in three fresh processes with separate filesystems
and no external network. A process sees projected arguments and its own code.
It receives no job names, scripts, expected answers or recorded results.
The first response supplies job limits. The second uses those limits with the observed step overrides.
A change to either limit leaves the worker response open.
Only then does the third process receive supported warning inputs and generated controls.
A warning with a missing budget is checked in isolation and cannot supply an inbox prediction.
An integer and a floating-point input with the same numeric value are distinct calls.
The [conditional planner](../../../engine/README.md#replay-conditional-calls) groups exact arguments across jobs within a candidate.
The worker request binds the effective limits as binary64 seconds, including the sign of zero.
The reader rejects integers that would lose precision in this representation and requires increasing positive step indices.
If two jobs have the same duration ratio and only one changes a step limit, the unchanged job may still use the warning. The changed job's warning remains open.

Each response binds the questions and identifies both rule files.
The reader checks argument types, count, ordering, question digests, consistent code identities and all three replies.
The original [witness protocol](witness.md) checks a separate, fixed list of normalized calls against a proposal.
The source comparison is unsigned. Its offline check recomputes the questions and report.
It gives no independent evidence of execution. A publisher signature covers only the imported history.
For a signed sequence of these three rounds with the actual source edits, [record a proposal](proposal.md).
[Measured results](../../loops/getintheloop-north-star-results.md#start-with-the-source-edit)

## Keep a review as a regression test

The [ordinary test](../test_runner_history.py) reopens the [selected receipts](examples/runner-case.json)
from the checkout. It needs no local Git history, cache, network, Bubblewrap or worker.
It runs in the changed tests for the runner, either time module and the case itself.

```sh
python3 -B -S llm-dlc/tools/test_runner_history.py
```

To inspect how a future change would update the expectation, start from the
[example edit](#try-an-edit-with-a-known-intention) above.

```sh
python3 "$tool" impact --runner-time "$out/edited.py" --intent "$intent" \
    --check --save-case "$out/runner-case.json"
diff -u llm-dlc/tools/loop_review/examples/runner-case.json "$out/runner-case.json"
```

Review the new policy and its consequences together.
The command writes a new file. An intentional change can include its reviewed case alongside the runner source.
The test accepts refactors with the same answers. The full report digest records provenance for later comparison.
To verify that provenance, regenerate the case at the original edit and compare bytes.
If a receipt is withdrawn, regenerate with `--save-case` against the permitted replacement history and review the changed selection and coverage.
Keep the old digest tied to its original evidence. A missing input can prevent the old question set from being reproduced.

The [selector](runner_case.py) considers distinct typed calls, starting with the least common.
It prefers a receipt covering many remaining calls, then prunes redundant selections.
Each retained receipt contributes at least one input that the others omit or supports a required observation.
This is a coverage guarantee. A different set might be smaller.
The case stores job IDs, a digest of the selected receipt identities and bytes, the expected policy,
the original review references and the digest of all three rounds of questions.
Generation reopens the local receipts and checks the original answers against the reduced questions before writing.
It requires the original job identities, matching decisions and controls, and no named exceptions.
A numbered import must first [return to its original identities](sharing.md#open-one-record-and-return-the-change-to-the-author).

The unit test checks the selected receipt bytes and replays the policy using their embedded specifications.
It checks the question digest including generated controls.
It also passes the original duration arguments through the runner’s planner, checks the step rule on the original overrides
and recomputes supported warnings from step times through the runner’s reporting code.
That last check uses neutral successful step records so that only the duration warning matters.
Use full replay to measure affected job counts, newly exposed passes or inbox effects.
The smaller case checks coverage of rule inputs and represents no frequency or outcome estimate.

### Retain the steps behind an earlier stall check

The [multiplier review](window.md) uses the jobs that crossed at one estimate to find the earliest and latest compatible thresholds.
Different jobs with the same budget inputs can have very different measured times.
A selection that covers each rule input once can discard every crossing.

For an earlier multiplier from 1× up to but excluding 4× with the original floor, the selector first reserves **every job with a new crossing at 1×** in scope.
It respects the purpose exceptions and the estimate guards in a [combined change](combine.md).
The remaining selection still covers all the typed inputs.
This applies to both `impact --save-case` and `draft-patch`.
The [2× example](../../loops/getintheloop-north-star-results.md#what-the-smaller-regression-kept) requires nine additional receipts.

When there are crossings to keep, `factory-stall-case/v1` records the underlying case format in `baseSchema`.
The `stall` record names the jobs, binds the steps and adjacent limits by digest, records both bounds in thousandths, and lists the steps that cross at the chosen rule.
Replay reopens the local receipts, derives the bounds independently at 1× and compares the selected crossings with the runner's actual answers.
A difference names the first affected job. Even a rule within the range must still reproduce its own reviewed decisions.
The check can preserve a review outside the range as well. It checks the recorded choice and grants no approval.

A saved case only establishes what its selected receipts show.
Regenerate from the full history to check that every required observation was selected.
A patch based on an older review still requires an exact reproduction of that earlier case in its own format.

## Check published JVM observations

```sh
python3 llm-dlc/tools/loop.py impact --claims --check --html impact.html
```

Run this from a trusted checkout after editing a rule.
The first use imports the [original measurement links](claims.md#challenge-the-exceptions-with-earlier-evidence) from the same local Git revision as the reference jobs.
The cache is private and the reader verifies its digest before use.
The new check covers 1,021 finite JVM questions, including six refutations.
Another 260 questions are open or use different evidence.

With `--claims`, `--check` requires matching requests on all linked paths.
This requirement applies even if the proposed rule intentionally changes the request.
A changed step limit can block a path even when every job limit stays the same.
Every qualification using an earlier measurement also needs its original measuring job.
The review holds other inputs fixed and makes no new JVM claim.
Use [paths](paths.md) to include preparation of the inputs and handoffs between launches.
It can replay the same answer packet with `--answers`.

To reproduce the [step-only example](../../loops/getintheloop-north-star-results.md#a-one-second-edit-to-the-step-rule), change a copy of the rule.
The check should return 1.
Choose **Blocked refutation** in the page and expand **negative**.
Follow **landed-tests** to inspect the setup decision.

```sh
tool=llm-dlc/tools/loop.py
mkdir -p "$HOME/.cache/in-the-loop"
out=$(mktemp -d "$HOME/.cache/in-the-loop/step.XXXXXXXX")
sed '/^def step_limit(limit, spec):/a\    if limit == 4320.0 and not spec.get("timeout"):\n        return 4319.0' \
  jobs/timeout_policy.py > "$out/short.py"
python3 "$tool" impact --claims --timeout-policy "$out/short.py" --check \
  --html "$out/step.html" --save "$out/answers.json" \
  --expect f6821018915a22d7db759f4de12b37fc09b197102a713b57ed33ab0449f265d1
```

To try the [protected 2× proposal](examples/protect-jvm.json), use the source returned by `verify --draft-rule` in [the policy comparison](claims.md#turn-a-choice-into-a-runner-edit).

```sh
python3 "$tool" impact --claims --check --intent llm-dlc/tools/loop_review/examples/protect-jvm.json \
  --runner-time "$work/runner_time.py" --expect d1cf616646c1e03a79677e074fe5e31d12a937df223e9616f952cf96cb5a697e
```

The portable reader accepts `--claim-evidence FILE SHA256` with a private history and `--answers`.
Use the question projection and its independent pin from the same import.
The checkout also accepts this form with other histories.
A numbered import lacks the original job identities.
A saved answer packet or a runner regression case records the source comparison alone.
The report digest with either question option binds the comparison, the projection digest and every linked path.
Repeating the comparison with a different coverage boundary needs its own report pin.
