# Which verdicts would reopen?

A project review grades observations from two revisions against a prediction.
A finite decision also needs a named control that matched on both revisions.
Try changing that rule, holding the registered predictions and readings fixed.

```sh
tool=llm-dlc/tools/loop.py
mkdir -p "$HOME/.cache/in-the-loop"
out=$(mktemp -d "$HOME/.cache/in-the-loop/controls.XXXXXXXX")
python3 "$tool" controls --save-evidence "$out/reviews.loop" --html "$out/controls.html"
```

**First change** opens the Python question in Apache Tika #3473.
The Bash control still returns the shell media type.
The registry hash inside its predicted return changes between the parent and fix.
The proposed **Same prediction** check would reopen the question. Both historical measurements still match their respective predictions.

Select **Follow dependencies**, then **First indirect**.
In JUnit #6261, T6.1 uses T6.3 as a control.
T6.3 passes the prediction check for T6.1, but names T6.4 for its own control.
T6.4 predicts a different event trace on the two revisions.
The additional rule would therefore reopen T6.1 as well.
Follow the buttons in the explanation to the control behind each change.

## Try the rules

| Requirement | CLI value | What it would require |
|---|---|---|
| Same prediction | `stable` | The named control has identical expected values on parent and fix, including any predicted effects. |
| Same subject | `subject` | Both questions belong to the same registered subject ID. |
| Same deployment | `deployment` | Both questions use the same deployment within the shared observation file. |
| Self-contained control | `anchor` | The control points to itself for its own check. |
| Follow dependencies | `cascade` | Reopening a control also reopens every assessed question that depends on it. |

By default the reader selects `stable` and treats any reopening as unexpected.
Combine requirements by repeating `--require`. Use `--require none` for the original decision.
Use `--allow` once per role whose decisions may reopen. Case and spaces matter.
This declaration changes the classification, leaving every decision visible.
For example, the following check returns 1 because 52 changes fall outside the declared role.

```sh
python3 "$tool" controls --require stable --require cascade --allow Control --check
```

The [reader](controls.py) checks each registration, grade, named control, trial, observation path and deployment in one assessment.
It resolves an implicit deployment only on a single deployment file.
It checks the attempt reported by the publisher and records its receipt digest.
It reproduces the decision with the [publisher's finite rule](../finite_review.py) before applying a proposal.
Each failed condition withholds the control. The same decision rule must then return open.
Propagation starts only at direct changes and visits each dependent at most once.
Mutual checks can propagate a loss without causing one by themselves.
A question index is local to this inventory, ordered by review path then publication order.
Counts refer to questions in assessments. Multiple assessments can use one job.

`--check` returns 1 on an unexpected reopening and leaves the explanation available.
Questions already open, formal or paired conclusions and other unsupported evidence stay outside this comparison.
No JVM, proof, source routing, job admission or publication runs here.
A disagreement with a supported baseline or a missing required file stops verification.

## Share a private comparison

The checkout reads the complete project review tree at `73efcaffb19e9e7c4bdada73914ec6077f4510e9` by default.
Use `--rev` with another full commit ID to study another snapshot.
The evidence envelope retains original UTF-8 review files and the public observation files needed by the comparison.
Keep that evidence and the page private. Transfer the evidence digest and reader identity independently.
A trusted [reader](README.md#share-and-verify) can reconstruct the page without Git, a network or Python packages.

```sh
python3 "$tool" reader "$out/reader.pyz"
(
  cd "$out"
  python3 -I -S reader.pyz controls --evidence reviews.loop \
    08f1138782b4b315db06b26614f91f79c1f420516e9543f46197bc021945bd8e \
    --expect 7d68cdccb837ce8f4705dfd8d2dbfd99b6715990641726c31f5e6ecb914cfebe --html received.html
  cmp controls.html received.html
)
```

For a different combination, copy the command under **Reproduce this choice and check its limits**.
Use `--json` for the 32 choices, each changed question’s path to a direct failure, the predictions and the evidence digests.
The comparison digest covers the canonical report without its selection or derived hashes.
Each selection digest hashes the canonical array of format name, comparison digest and zero-based choice index.
The browser shows the corresponding `--expect` argument for the selected alternative.
The input and report pins rely on the party who supplied them.
Add `--against-git` to the checkout command with `--evidence FILE SHA256` to check the entire import against the named commit.
This checks the published records. Authenticating the worker or rechecking its execution needs separate evidence.

[Results and latency](../../loops/getintheloop-north-star-results.md#stricter-control-rules-across-the-factory) · [Separate JVM executions](branch.md#check-the-decision-on-the-new-branch)
