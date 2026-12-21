# Follow a change through the inputs behind a result

A JVM comparison can lose a required input even if every job it cites keeps the same limits.
[Commons Codec #455](../../../verification/projects/apache/commons-codec/455/7ab7a26bde60a0de8ab8b67a51844247ad321fed-1b087286f8b755a8c9776670d424f693b2e21e4e/review.json) used a setup test that ran on a prepared bundle.
Which worker supplied that bundle? Would the proposed rule still ask it the same question?

[Follow a shared session across projects](rounds.md) to see how a change can reach the final review while leaving its worker requests intact.

[Choose the exact results that may reopen](scope.md) to check a change against a question, assessment or PR.

## Try a proposal

Use a local checkout with Git history and Python 3.11 or newer.
The first call imports the reference cohort at `73efcaffb19e9e7c4bdada73914ec6077f4510e9`.
The disposable cache in `~/.cache/in-the-loop/loop-review` is checked against the reader's pins.
Every output needs a new file. Keep the history, evidence, proposals and pages private.

```sh
tool=llm-dlc/tools/loop.py
ex=llm-dlc/tools/loop_review/examples
mkdir -p "$HOME/.cache/in-the-loop"
out=$(mktemp -d "$HOME/.cache/in-the-loop/paths.XXXXXXXX")
cp "$ex/earlier-stall-checks.json" "$out/change.json"
python3 "$tool" paths --intent "$out/change.json" --protect cited \
  --save-history "$out/factory.loop" --save-evidence "$out/inputs.loop" --html "$out/review.html" \
  --expect 866b3a264989fbf490ee55189b444be33e887b28b7df27d397db8f2b69a8654e
```

Open **Blocked refutation**. The original prediction failed on the parent revision.
Open the first step of the path, then follow **Used by** back to the setup test.
Expand its **Readiness bundle** to compare the operation key, bundle digest and resolver output.
Return to the question and change the proposal. Each choice starts from the supplied declaration.

| Choice | What the reader keeps |
|---|---|
| As proposed | The supplied time policy and its exceptions |
| Keep cited jobs | Also restore changed requests for every worker directly cited on a linked JVM path |
| Keep upstream jobs too | Also restore changed requests for each known worker on the way to those citations |
| Keep whole purposes | Extend these exceptions and inherited job exceptions to their purposes across the entire cohort |

The [budget comparison](budget_forks.py) can reuse a verified parent when the only change adds
exceptions and the rows are eligible. Each restored occurrence uses the original v1 formatter.
Even numerically equal JSON values can have different bytes. The receipt covers every row in order.
Changed terms, widened scope and unsupported values require full replay.

**Save time receipt** returns an ordinary proposal for [verify](README.md#change-a-rule).
A worker cannot in general implement exceptions by historical job ID.
The purpose choice can retain many unrelated jobs.
[Fit a narrower rule](fit.md) using purpose and estimate together. Check it against all results.
A preserved worker time rule still leaves any altered model inputs unresolved.

```sh
python3 "$tool" paths --intent "$out/change.json" --protect inputs --check --save "$out/inputs.json"
python3 "$tool" paths --intent "$out/change.json" --protect purposes --check --save "$out/purposes.json"
python3 "$tool" verify "$out/factory.loop" "$out/purposes.json" --draft-rule "$out/runner_time.py"
```

To see [which targets are worth reopening at different prices](scope.md#find-the-tradeoffs-before-choosing-a-target), run `paths --tradeoffs rule` with the same `--intent`.
Each choice can be reopened, shared and checked as an ordinary scope.

## Compare many time policies

Which deadlines can change without invalidating the evidence for a published question?
Use the same JSON array as [diff](README.md). Each entry replaces fields of the default policy or of one verified `--intent`.
A saved `--branch` applies to every entry. Include `--rounds` to follow shared sessions as well as worker inputs.

This example tries 60 multipliers across five choices of job purpose.
Use the `tool` and private `out` directory above.

```sh
python3 - <<'PYTHON' > "$out/policies.json"
import json
purposes = {"build", "legacy", "maintenance", "resolve", "test", "verify"}
scopes = (purposes, {"test"}, {"resolve"}, {"verify"}, {"build", "legacy", "maintenance"})
print(json.dumps([dict(multiplier=i / 100, allow=sorted(scope), keep=sorted(purposes - scope))
                  for i in range(105, 401, 5) for scope in scopes]))
PYTHON
batch=de13eb79c3825faabe9b43a6d5eece64a9e79392ad0e33fc3a56b33f955fd858
python3 "$tool" paths --rounds --sweep "$out/policies.json" --expect-sweep "$batch" --json > "$out/study.json"
python3 "$tool" paths --rounds --sweep "$out/policies.json" --expect-sweep "$batch" \
  --select 98 --save "$out/resolver.json" --html "$out/resolver.html" \
  --expect eaf25b99096cd4985f370178986425d35252349b073241ddbb2992f74eb4cb16
```

Policy 98 changes resolver limits to twice the estimate, subject to the recorded floor, overrides and ceiling.
No measured step newly crosses its deadline. All 1,021 linked questions depend indirectly on some of the 720 changed requests.
**Keep upstream jobs too** restores 137 requests and leaves 583 changed.
The remaining 260 questions lack a link in this projection. Use [the expanded graph](#check-the-other-finite-measurements) to include additional publisher measurements or the [combined review](consequences.md) to examine the publisher rule too.

In `factory-path-sweep/v1`, each choice's `states` follows the top-level `questions` array in order.
`A` means available, `B` blocked and `U` unknown. Unlinked questions count toward `unknown` separately.
`coverage.linked` counts inbox records and `coverage.linkedQuestions` counts questions.
`--check` rejects any blocked question or unexpected decision across the sweep.
With `--select N`, it checks the selected path report, including any requested protection.
The reader verifies the whole sweep pin before expanding that one-based selection.
A teammate can use the same arguments with a portable reader, the saved time history and the corresponding `--evidence` file and pin.

## Check the other finite measurements

A worker can supply more than one kind of evidence. For Tika #3543 the same job measured the detector, the registry and its control.
The original JVM projection has only the detector. Use `--finite` to include supported packaged resources, test oracles, configuration checks and optional contract audits.
The reference cohort gains 38 linked paths. The other 222 questions remain unlinked.

Use the files from [the policy sweep](#compare-many-time-policies). This also works with `--rev` for a local import.
Keep the new dependencies file with the original time history.

```sh
expanded=deaaea3b5afe18450828bd624ce555b1fb3982d73b9c5576bbd1f4674e54da5a
python3 "$tool" paths --rounds --finite --sweep "$out/policies.json" --expect-sweep "$expanded" \
  --select 98 --save-evidence "$out/finite.loop" \
  --expect a78cd0e41186b49d65633dc60f3d999b5d84d2c3493fd3f4520f6ab2edd8ec30
python3 "$tool" diff "$out/factory.loop" --allow test --multiplier 2 \
  --keep build --keep legacy --keep maintenance --keep resolve --keep verify --save "$out/test.json"
python3 "$tool" paths --rounds --finite --intent "$out/test.json" --protect scoped \
  --reopen 'apache/tika#3543@-:detector' --expect 0f296b1a5e0cc84ca1df4d70c78bd0fdb908847dbb51c7ff59b8781edde42ef2
python3 "$tool" paths --rounds --finite --intent "$out/test.json" --protect scoped \
  --reopen 'apache/tika#3543@-' --check --share "$out/tika.html" \
  --expect fe267f30cb44e3a18abe588de8fbbe6ed190c2fb14605cef9d8ac356f0de1a6b
```

The detector alone cannot reopen without affecting the two additional questions.
The whole base assessment can reopen by job. The estimate guard misses all three.
Policy 98 requires 142 upstream exceptions to keep all 1,059 linked paths.

For offline replay supply `--finite --rounds --evidence "$out/finite.loop" 7d1a1d13235749f99a0962c1cc4909562ca4a2ed7402f25b29c56fd6b5ca8946` and the time history.
The version 2 file digest already pins the expanded question inventory and its launch evidence.
The command shown in an offline page can therefore omit `--finite` and `--rounds` when supplying this file.
Explicit flags still reject files missing the requested evidence. Original version 1 round inputs still require `--rounds`.
A shared page carries its own inventory. Check it with `paths --page FILE SHA256` and an independently obtained page digest.

The version 2 inputs keep the original launch projection intact and append the additional worker registrations in publisher order.
The importer checks both worker and publisher histories at the same revision. The offline reader checks the registration inventory, roles and receipt bindings against that import.
The publisher and links digests identify the original evidence. A recipient needs the separate input pin or a Git comparison to trust this projection.
The new sweep uses `factory-path-sweep/v2`. A version 1 scope still refers to its original evidence digest.
To widen a previous review, repeat its intent and question selectors against the expanded inventory.

## Compare the actual implementation

Use `paths --source` on a trusted Linux checkout with Bubblewrap.
It runs the same three rounds as [impact](impact.md), including effective step limits and generated controls.
The default expectation is preservation. Supply `--intent` to declare permitted differences.
Changing just a warning does not change the worker's request.

```sh
python3 "$tool" paths --source --intent "$out/purposes.json" --runner-time "$out/runner_time.py" \
  --check --save-answers "$out/answers.json" --html "$out/source.html"
```

For a counterexample, shorten the budget only for resolution jobs.
The direct check holds prepared inputs fixed. The second check follows the jobs that made them.
Expect exit 1 from the last command, even with the same answers, matching rules and no new crossings.

```sh
python3 "$tool" diff "$out/factory.loop" --multiplier 2 --allow resolve \
  --keep build --keep legacy --keep maintenance --keep test --keep verify --save "$out/resolve.json"
python3 "$tool" verify "$out/factory.loop" "$out/resolve.json" --draft-rule "$out/resolve.py"
python3 "$tool" impact --claims --check --runner-time "$out/resolve.py" --intent "$out/resolve.json" \
  --save "$out/resolve-answers.json"
python3 "$tool" paths --intent "$out/resolve.json" --answers "$out/resolve-answers.json" \
  --html "$out/resolve.html" --check --expect 437357f172cc1179e2692733558a6bc12910dff8cd4c0f3bb0c8b7c1758fdddc
```

## Send the review or combine it with a proof fork

Give the recipient the original time receipt, history and dependency inputs. Obtain the evidence and report digests independently.
An implementation comparison also needs the original answers. A launch change needs the saved [phase fork](fork.md).
Use a trusted [offline reader](README.md#share-and-verify).
The recipient can reproduce all included alternatives without Git, a network or a candidate process.

```sh
python3 "$tool" reader "$out/reader.pyz"
pin=bd4a2252311cee8cb3a892b67fffbc8d76bb1ede0c8b83a286aa49a23a4f6c77
python3 -I -S "$out/reader.pyz" paths "$out/factory.loop" --evidence "$out/inputs.loop" "$pin" \
  --intent "$out/change.json" --protect cited --html "$out/received.html" \
  --expect 866b3a264989fbf490ee55189b444be33e887b28b7df27d397db8f2b69a8654e
cmp "$out/review.html" "$out/received.html"
gen=192a2eeaef305bc5bf29ac3335ced287b02ddc3f7ca1ff19dc4cbb999fcc2544
python3 "$tool" fork --generation "$gen" --stage setup --effort medium --save "$out/fork.json"
python3 "$tool" paths --intent "$ex/protect-jvm.json" --branch "$out/fork.json" --html "$out/shared.html" \
  --expect 03b0dc5ed56c48a6ae2181b95be259bbe95cae782db58ee4cd03e224eed4a5e6
```

Select **Indirect change** in the last page. The original jsoup setup supported two assessments.
The worker limits match. The earlier request to the model has changed.
The unchanged launch choices in a time-only comparison are fixed inputs.
With a fork, the reader also requires comparable invocation evidence along the linked launches.
A missing invocation leaves those dependent results unknown unless another change already blocks them.

## Evidence boundary

* The [importer](path_capture.py) uses one reconciliation for all four inputs. With `--rev COMMIT` it reconstructs them at an exact local revision carrying the study records. Include the history and `--evidence FILE SHA256` to compare the received projection against Git.
* [Readiness](supply_capture.py) follows the consumer's named producer, the exact operation key, worker specification, fulfilled pass and bundle digest. Where the conclusion records no verdict, the resolver's output inventory must match the bytes of a ready receipt in Git. A later copy at the same path cannot replace the producer's original conclusion. No private bundle is read. The consumer's recorded use establishes the link even if its start and receipt time tie.
  The importer checks a single successful resolver step against the request, including its working directory and the literal operation and receipt arguments.
  It accepts equivalent quoting and option order. It never runs the command. The live runner keeps its own admission checks.
  The [engine](../../../engine/src/precedence/handoffs.rs) rejects contradictory clocks even when another clock is missing.
  A resolver can still be reporting after a receipt has become available. If its clock evidence is incomplete, the reader retains the declared dependency and marks the gap.
* [Explicit prerequisites](admissions.md) use the historical admission check where supported. A named, unreplaced pass finishing before the consumer starts can establish a declared dependency even without an admission clock. The record distinguishes these bases. Missing and ambiguous links remain gaps.
* The [reader](path_graph.py) follows phase succession, shared setup tasks, job ownership, readiness and prerequisite edges in dependency order. A changed job or step limit leaves the worker response open. A known blocker takes precedence over a gap. An edit reached by another edit is counted once and marked in `shadowed`. The comparison lists every changed rule answer on recorded inputs, including ones whose execution is now uncertain.
* `--check` rejects a blocked linked question, a time decision outside the declared scope, implementation drift or a failed generated control. Unknown paths remain visible on success. Baseline conflicts and violations of time limits stop the comparison. No comparison predicts scheduling, cancellation, retries, new charges or verdicts. Submissions without a supported launch link and other unobserved inputs stay fixed.
* The report pin binds the graph, selected proposal, alternative results and any source or branch comparison. Each result describes only this cohort. Saved time receipts and answer packets retain their narrower scopes. The dependency inputs are an unsigned import. The reader cannot authenticate worker or provider execution.

[Recorded results](../../loops/getintheloop-north-star-results.md#when-the-worker-that-prepared-the-input-changes)
