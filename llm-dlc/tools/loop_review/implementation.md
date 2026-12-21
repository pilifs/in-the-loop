# Check the code behind a proposal

Can we start looking for stalls earlier, while keeping the usual budget for dependency resolution?
The [review](examples/keep-resolution.json) says what the new rule should do.
Now check what the runner would compute.
A candidate that differs on one recorded decision or generated boundary fails the comparison.

## From review to source

From the repository root, with Python 3.11 or later and the original commit available locally, capture once.
The review also works on an existing private copy of `factory.loop`.
Use a fresh directory for the outputs.

```sh
tool=llm-dlc/tools/loop.py
ex=llm-dlc/tools/loop_review/examples
mkdir -p "$HOME/.cache/in-the-loop"
out=$(mktemp -d "$HOME/.cache/in-the-loop/implementation.XXXXXXXX")
python3 "$tool" capture "$out/factory.loop" --rev 73efcaffb19e9e7c4bdada73914ec6077f4510e9
python3 "$tool" reader "$out/baseline.pyz"
python3 -I -S "$out/baseline.pyz" verify "$out/factory.loop" "$ex/keep-resolution.json" \
  --draft-rule "$out/runner_time.py" --questions "$out/inputs.json"
diff -u jobs/runner_time.py "$out/runner_time.py"
```

The last command should show a difference.
The draft is a proposed replacement for [the runner’s Python functions](../../../jobs/runner_time.py).
Read it before trying it.
Nothing installs it.
The earlier rule still applies to resolution, while the other purposes start stall checks at one estimate with a five-minute floor.
Both rules honor explicit overrides and the machine ceiling.

The following builds a separate executable with that one edit.
Use only trusted local source.
From a checkout containing a proposed change you can omit `--runner-time` to take the checkout's own implementation.
The file is ordinary Python code with the permissions of the reader process.

```sh
python3 "$tool" reader "$out/candidate.pyz" --runner-time "$out/runner_time.py"
python3 -I -S "$out/candidate.pyz" verify "$out/factory.loop" "$ex/keep-resolution.json" \
  --check-runner --check --html "$out/review.html"
```

Open the local page to inspect the proposal, first implementation difference and coverage.
The upper section compares the answers with the review.
The job totals compare the proposal with recorded decisions.
The view keeps these comparisons fixed.
Fork a different proposal on the [ordinary review page](README.md).

## Keep the baseline reader separate

An author can answer the rule inputs without receiving the recorded jobs, outcomes, real commands or expected answers.
The baseline reader reconstructs the questions and evaluates the returned data.
It never imports a module named by the answer file.
Use a trusted reader built separately from the candidate.
The reader retains [version 1](time_v1.py) for the baseline while `answer` uses the executable’s runner functions.
[Check a working-tree edit directly](impact.md) for typed input comparisons including both limits and warnings.

```sh
python3 -I -S "$out/candidate.pyz" answer "$out/inputs.json" --out "$out/answers.json"
python3 -I -S "$out/baseline.pyz" verify "$out/factory.loop" "$ex/keep-resolution.json" \
  --answers "$out/answers.json" --check --html "$out/compared.html"
```

The candidate and verifier can run on different machines.
Treat inputs and answers as private.
Exact times, purposes and limits can identify work.
The input is canonical JSON containing the distinct normalized function arguments, sorted by encoded bytes.
The encoding distinguishes an integer such as `0` from a floating-point value such as `0.0`.
A candidate can distinguish them too. [Read an older exchange](witness.md#older-exchanges)
The answers are ordered lists of numbers and booleans bound to that input digest.
An effective worker limit must be exactly representable in binary64 seconds.
For the worker request, `300` and `300.0` agree while `0.0` and `-0.0` have different commitments.
If the limit feeds a later rule, the verifier still requires that call's exact input type.
A warning checked in isolation without a worker plan supplies no inbox comparison.
A job appears once in the comparison even when several jobs share the same inputs.
The checker expands answers over all occurrences.
It refuses missing or extra calls and checks limit violations independently.

Answers are unsigned.
The [optional witness](witness.md) signs a separate record while running the candidate.
A candidate can report a digest of code it did not run.
Supply `--expect-answers SHA256` to check against an independently obtained pin.
Use both `--answers FILE` and `--check-runner` on a trusted build of the candidate to require that it produces the identical answers and code digests.
A signed history authenticates the import only.
Neither the signature nor a Python audit hook isolates untrusted code.
The [worker comparison](sessions.md#reproduce-a-response-reported-by-a-worker) illustrates a separate check of execution evidence.

## Find the first difference

The [signed review](sharing.md#try-a-fork-offline) makes the inbox consequence visible.
Use its `test.loop`, publisher fingerprint and a baseline reader built with these commands.
Run from the repository root and set `package` to the path of that file.
The signed reader needs Python’s `cryptography` package.

```sh
python3 -I "$out/baseline.pyz" diff "$package" --publisher "$pin" \
  --warning 1.5 --allow all --save "$out/warn.json"
python3 -I "$out/baseline.pyz" verify "$package" "$out/warn.json" --publisher "$pin" \
  --draft-rule "$out/warn.py" --questions "$out/warn-inputs.json"
sed 's/return rules.warn(ratio, threshold=1.5)/return ratio is not None and ratio >= 1.5/' \
  "$out/warn.py" > "$out/inclusive.py"
python3 "$tool" reader "$out/inclusive.pyz" --runner-time "$out/inclusive.py"
python3 -I -S "$out/inclusive.pyz" answer "$out/warn-inputs.json" --out "$out/inclusive.json"
python3 -I "$out/baseline.pyz" verify "$package" "$out/warn.json" --publisher "$pin" \
  --answers "$out/inclusive.json" --html "$out/first.html"
```

The last command writes the report and exits 1.
The first difference is a test at 1.50× with no other reason to flag the watcher.
Use the unedited draft to check the correction.
For the test-only rule, use the returned `narrowed.json` receipt and repeat with 1.25.
All historical decisions then agree even with the inclusive comparison.
A generated input at equality still fails.
[Results and timings](../../loops/getintheloop-north-star-results.md#does-the-runner-edit-implement-the-review)

## Scope

* Check a budget or warning proposal separately. Drafts require the original rule template, an intended change, no surprises or baseline violations, and no named exceptions. The live rule sees purposes and numeric arguments. It cannot distinguish two otherwise identical calls by job ID.
* A warning review also checks the available budgets and step thresholds. Where a ceiling is missing, comparison covers the warning in isolation. A budget review also checks the warnings that remain supported. An unexpected budget prevents comparison of subsequent thresholds and warnings on that job. An unexpected step limit also prevents the warning comparison. Observed durations never become evidence of a result on a changed request.
* Generated checks use missing, boundary and adjacent warning inputs plus ordinary, explicit, floored and capped budgets across purposes. These checks can overlap historical inputs. The counts remain separate. The reader assumes deterministic functions on normalized inputs. It checks neither parsing of original duration strings nor an arbitrary change elsewhere in the runner.
* The implementation check fails on differences, including the generated cases. `--check` additionally requires the proposal itself to have no unexpected changes. `--json` includes the comparison and individual violations. `--save` continues to save the original review receipt alone. An unchanged observation is evidence for the inputs checked. A source edit still needs ordinary review, including how a future reader will identify results from the new rule.

## When identical inputs need different answers

A reviewer can keep the original rule on a specific job.
The live budget function sees only purpose, estimate, override and ceiling.
The warning function sees purpose and the rounded duration ratio.
A deterministic implementation cannot return two different answers for one such input.

Start with the [two captures](recheck.md#repeat-the-comparison) in `$work`.
The following commands work with the ordinary private reader and the [seven exceptions](examples/seven-jobs.json).

```sh
python3 "$tool" verify "$work/before.loop" "$ex/seven-jobs.json" --html "$work/constraints.html"
python3 "$tool" diff "$work/before.loop" --from-review "$ex/seven-jobs.json" \
  --by-purpose --check --save "$work/broader.json"
python3 "$tool" recheck "$work/before.loop" "$work/broader.json" "$work/after.loop" \
  --check --save "$work/continued.json"
python3 "$tool" verify "$work/after.loop" "$work/continued.json" \
  --draft-rule "$work/broader.py" --questions "$work/broader-inputs.json"
```

The HTML offers an example for each different answer to the same question.
Choose **Save purpose proposal** to replace all the named exceptions with their purposes.
The page shows how many additional jobs this would restore.
Apply the download with `--patch FILE` in place of `--by-purpose`.
The CLI checks the exact parent, purpose set and projected counts, and reproduces the same receipt as the direct command.
Ordinary exception downloads still require retaining all inherited names.
A purpose proposal retains previously exempt purposes and the original declaration of intent.
An unassessed named job prevents the conversion.
The broader rule can affect other jobs, including future ones.
Review that change separately.

In the JSON view, `conflicts` groups assessed calls by their normalized arguments.
Each group shows the number of jobs requiring each answer and an example ID.
At least the group size minus the largest of these counts must disagree.
The reader adds these bounds within each rule, then takes the larger rule total because a job can reach both rules.
This bound covers the checked observations only.
An absence of conflicts does not establish that a rule handles unseen inputs.
[Measured result](../../loops/getintheloop-north-star-results.md#why-the-seven-exceptions-cannot-be-implemented-as-reviewed)
