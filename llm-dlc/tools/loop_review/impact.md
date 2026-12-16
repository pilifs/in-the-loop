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
It checks for changes outside the three normalized functions and their numeric defaults in that file.
Parsing, poll decisions, sampling and arbitrary pipeline changes need their own review.
This check assumes pure, deterministic functions and normalized inputs.
It does not inspect how those functions are called elsewhere.

The reader builds one executable in memory and calls it in three fresh processes with separate filesystems
and no external network. A process sees projected arguments and its own code.
It receives no job names, scripts, expected answers or recorded results.
The first response supplies job limits. The second uses those limits with the observed step overrides.
A change to either limit leaves the worker response open.
Only then does the third process receive supported warning inputs and generated controls.
A warning with a missing budget is checked in isolation and cannot supply an inbox prediction.
An integer and a floating-point input with the same numeric value are distinct calls.
The effective limits compare as seconds.

Each response binds the questions and identifies both rule files.
The reader checks argument types, count, ordering, question digests, consistent code identities and all three replies.
The original [witness protocol](witness.md) checks a separate, fixed list of normalized calls against a proposal.
The source comparison is unsigned. Its offline check recomputes the questions and report.
It gives no independent evidence of execution. A publisher signature covers only the imported history.
[Measured results](../../loops/getintheloop-north-star-results.md#start-with-the-source-edit)
