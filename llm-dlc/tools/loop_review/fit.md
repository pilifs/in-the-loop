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

## Does a rule still work on later jobs?

A [rule fitted to December 5](examples/december-5-stalls.json) preserved every linked question on that history.
By December 15 the very same code would have blocked 194 questions, including three through changes to earlier jobs alone.

```sh
tool=llm-dlc/tools/loop.py
old=llm-dlc/tools/loop_review/examples/december-5-stalls.json
mkdir -p "$HOME/.cache/in-the-loop"
out=$(mktemp -d "$HOME/.cache/in-the-loop/transfer.XXXXXXXX")
python3 "$tool" paths --plan "$old" --from-plan-rev --html "$out/index.html" \
  --expect 7c87a2c0e0b2c80db4c4e17977a06d24aa255b9831734f6a0d83dcb0fc58e5f0
```

Start with Spring Data Elasticsearch #3023.
The newly linked refutation needs a measurement job added after the earlier review.
Select **Earlier jobs only**, then inspect the JUnit setup input.
Switch to **Wider repair** with the same question selected.
The repair would keep that input, so the same comparison stays available.
Open **Passes exposed** to inspect the jobs the repair protects.

```sh
python3 "$tool" paths --plan "$old" --from-plan-rev --narrow wide --check \
  --save-plan "$out/plan.json" --draft-rule "$out/runner_time.py" \
  --expect 4c4f52804d136a0073809f01eb0736a7ba775bd1477e691559d9bb0e7c9a0dfd
python3 "$tool" paths --plan "$out/plan.json" --source --runner-time "$out/runner_time.py" --check \
  --save-answers "$out/answers.json" --html "$out/source.html"
```

To test another revision, use `--rev COMMIT` with the full local hash and omit the December 15 report digest.
Use a revision containing the [required study records](fork.md).
To exercise the original implementation on the later inputs, add `--source --runner-time FILE` to a transfer without `--narrow`.
Expect `--check` to fail for the December 5 rule on December 15 even with zero implementation mismatches.

### Give a teammate both histories

The checkout uses the plan's revision and both file digests for `--from-plan-rev`.
It imports missing files from local Git into a disposable cache.
Rebuild the earlier inputs directly and save the later ones for independent review with these commands.
Use new output paths.

```sh
cp "$old" "$out/earlier.json"
python3 "$tool" paths --plan "$old" --rev 0d3841859eb3006ba5cfcc419cef72cd103da09f \
  --save-history "$out/earlier.loop" --save-evidence "$out/earlier-inputs.loop" --check
python3 "$tool" paths --save-history "$out/factory.loop" --save-evidence "$out/inputs.loop"
python3 "$tool" reader "$out/reader.pyz"
cd "$out"
python3 -I -S reader.pyz paths factory.loop \
  --evidence inputs.loop bd4a2252311cee8cb3a892b67fffbc8d76bb1ede0c8b83a286aa49a23a4f6c77 \
  --plan earlier.json --from-cohort earlier.loop earlier-inputs.loop --html received.html \
  --expect 7c87a2c0e0b2c80db4c4e17977a06d24aa255b9831734f6a0d83dcb0fc58e5f0
cmp received.html index.html
```

The reader verifies the plan on the earlier cohort before applying its exact ranges.
It checks the baseline and computes every outcome on the later cohort independently.
Only the executable scope carries over. The earlier time receipt's exceptions by ID stay on the earlier history.
The transfer follows every changed request on a dependency path, including a change downstream of another change.
A new question can cite a new job whose only changed input comes from an earlier job.

The repair search starts from the transferred rule's time receipt on the later cohort.
Each new estimate interval must lie entirely within its predecessor, including between observed estimates.
Saving a repair gives a standalone plan on that later cohort.
Keep the earlier plan, both histories, both dependency files and the transfer digest to verify its relationship to the earlier rule.
The files do not establish ancestry or the date a proposal was made.

`--check` also requires that the previous plan met its goals.
It rejects missing or revised job observations, a lost dependency or new gap on an earlier decision, and absent or changed linked questions.
A reference-only update, such as a changed index, is allowed.
A newly linked question always participates in the full review.
[Results across three revisions](../../loops/getintheloop-north-star-results.md#when-new-questions-depend-on-old-changes)

## Check a saved plan with richer evidence

A proposal made before [shared-session review](rounds.md) can be checked against the same jobs with more of their dependencies visible.
For example, recreate the earlier repair and apply it unchanged.

```sh
tool=llm-dlc/tools/loop.py
mkdir -p "$HOME/.cache/in-the-loop"
out=$(mktemp -d "$HOME/.cache/in-the-loop/revisit.XXXXXXXX")
python3 "$tool" paths --plan llm-dlc/tools/loop_review/examples/december-5-stalls.json \
  --from-plan-rev --narrow wide --check --save-plan "$out/repair.json"
python3 "$tool" paths --plan "$out/repair.json" --draft-rule "$out/runner_time.py" --check
python3 "$tool" paths --rounds --plan "$out/repair.json" --from-plan-rev --check \
  --source --runner-time "$out/runner_time.py" --save-answers "$out/answers.json" --html "$out/revisit.html" \
  --expect df31001d695312d46512ef13617558c603f38df02766dc6bad4b874eb00405e5
```

The first check reproduces the old plan with the exact inputs it named.
The coverage check recognizes a more precise submitting leg only within the same run.
When checking the old question bytes, it sets aside the added prior setup and publication annotations.
Every earlier worker, role, digest and question still has to match.
The consequence calculation then uses the entire new graph, including the extra requirements.
Dropping the round evidence in a later comparison fails the coverage check.
