# Find an earlier stall rule the runner can use

Keep the worker requests behind published JVM observations, avoid new crossings on passing jobs and still give the runner time to observe a stall on the five failed jobs in the [original proposal](examples/earlier-stall-checks.json).
A single multiplier across all jobs [cannot satisfy even the clock constraints](window.md#require-time-for-a-stall).
How few requests would have to change?

## Try the search

Use a checkout with local Git history and Python 3.11 or newer.
Write to a fresh private directory.
The first use imports the [dependency evidence](paths.md) at `73efcaff`.

```sh
tool=llm-dlc/tools/loop.py
ex=llm-dlc/tools/loop_review/examples
mkdir -p "$HOME/.cache/in-the-loop"
out=$(mktemp -d "$HOME/.cache/in-the-loop/fit.XXXXXXXX")
cp "$ex/earlier-stall-checks.json" "$out/change.json"
python3 "$tool" paths --intent "$out/change.json" --fit focused --check \
  --save-history "$out/factory.loop" --save-evidence "$out/inputs.loop" \
  --save-plan "$out/plan.json" --html "$out/review.html" \
  --expect 67f65e23368ab784e3d3303bab80a45073c0cb73db5374e8d157951c5a795993
cmp "$ex/focused-stalls.json" "$out/plan.json"
```

Open **Target failures** to inspect the original step clocks.
Switch to **As proposed** and open **Passes exposed**.
Under **Compare jobs with the same purpose and estimate**, open the tests with a 3,600-second estimate.
Keeping any required input at that estimate excludes the whole group from a change governed by purpose and estimate alone.
Try **Wider range** to bring some shorter tests back into scope.
**Save plan** returns the selected rule with its evidence binding.
**Save time receipt** returns an equivalent list of exceptions on this cohort for the ordinary [time review](README.md).
Only the plan describes how to treat unseen estimates.

| Choice | Where the new budget applies |
|---|---|
| As proposed | Original proposal with its inherited exceptions |
| Whole purposes | Every purpose with changes and no conflicting input |
| Focused range | One inclusive interval per purpose at most, retaining the most target failures and then changing the fewest requests |
| Wider range | Same target priority, then changing the most requests |

## Verify the implementation

Draft the selected rule in a new file.
Compare the draft, or a trusted edit, on a Linux checkout with Bubblewrap.
This exercises the [three rounds of the implementation check](impact.md) and adds equality and adjacent floating-point controls around each endpoint.
It also checks explicit limits and runner ceilings.
The factory continues to use its installed rules.

```sh
python3 "$tool" paths --plan "$out/plan.json" --draft-rule "$out/runner_time.py" --check
python3 "$tool" paths --plan "$out/plan.json" --source --runner-time "$out/runner_time.py" \
  --save-answers "$out/answers.json" --html "$out/source.html" --check
```

A teammate with a [trusted reader](README.md#share-and-verify) can reconstruct the choice and the source comparison without executing the proposed code.
Send the plan, time history, dependency inputs and answers privately.
Verify the report and evidence digests separately.
The answers are unsigned. Comparing them to a fresh local execution gives a separate check.

```sh
python3 "$tool" reader "$out/reader.pyz"
pin=bd4a2252311cee8cb3a892b67fffbc8d76bb1ede0c8b83a286aa49a23a4f6c77
python3 -I -S "$out/reader.pyz" paths "$out/factory.loop" --evidence "$out/inputs.loop" "$pin" \
  --plan "$out/plan.json" --answers "$out/answers.json" --check --html "$out/replayed.html" \
  --expect 22e774e1f448ac105ef1a7852269b34d4856e6f27d74b0b0ad25cd7760f05e34
cmp "$out/source.html" "$out/replayed.html"
```

## How the choice is made

1. Reproduce the original time receipt. The input must change at least one budget, keeping the original warning and only reducing the multiplier or floor.
2. Find every failed job with a changed step that could accommodate a full stall window on the [recorded clock](progress.md). Each job counts once. A pass is protected if a changed step newly crosses a threshold, has room for a stall window or lacks the clock or window to check it.
3. Trace all known inputs of these passes and all linked questions. Exclude changes to these jobs, changes outside the declared scope and any inherited job exception that would otherwise change. An unassessed named exception prevents fitting. Estimates use numeric equality, even when two function calls have different numeric types.
4. Sort the affected estimates within each purpose. Every forbidden estimate splits the candidates into separate runs. For a given run the full span retains the most requests under the new rule. Trimming to its first and last target changes the fewest while retaining the same targets. With no targets the focused choice omits the purpose. Break ties by the lowest endpoints. The objectives add across purposes. This optimum covers only this rule family and these observed requests.
5. Replay the resulting time receipt, compare it with the general rule at every assessed budget and recompute [dependent outcomes](paths.md#evidence-boundary). A plan binds the original receipt, evidence digest, selection, consequences and draft bytes. The reader rederives all of them before accepting the plan.

`--check` requires a nonempty change, all target failures retained, no exposed passes or blocked questions, and agreement with the declaration and controls.
A missed goal withholds the source draft.
Gaps remain visible on success. Launch choices are held fixed.
Budgets that change still need fresh observations even for jobs that finished well before the proposed threshold.
The recorded clocks establish neither a stall nor savings.
[Results and limits](../../loops/getintheloop-north-star-results.md#an-estimate-range-the-runner-can-use)
