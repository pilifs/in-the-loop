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

## Reopen one question

Start with a question whose control you would challenge.
In the page above, open **Find a question**, select **All** and search for `#3543`.
Open **detector**, then **Why these checks?**

* Requiring the same predicted values on both revisions would reopen 25 decisions.
* Requiring the question and its control to cover the same subject would reopen four.
* Accepting **either** keeps the registry question and all the other assessed decisions.
  Only the detector reopens. Its control fails both checks.

Select **Save focus.json**.
This small unsigned proposal names the target and its review digest, binds the inventory, and lists the additional decisions the rule would reopen.
It contains no program or permission to publish.
For this question the [example](examples/tika-control.json) is the same file.

```sh
tool=llm-dlc/tools/loop.py
focus=llm-dlc/tools/loop_review/examples/tika-control.json
mkdir -p "$HOME/.cache/in-the-loop"
out=$(mktemp -d "$HOME/.cache/in-the-loop/focus.XXXXXXXX")
python3 "$tool" controls --focus "$focus" --check --record "$out/candidate.loop" --html "$out/detector.html"
```

In a trusted checkout, `--focus` with `--record` regenerates the rule locally, records its exact inputs and observes a separate process running that rule.
The [reader](control_focus.py) rejects a changed target, proposal or list of additional decisions before recording.
With a different local implementation, add `--source FILE` to test that file instead.
Omit both `--source` and `--record` for the proposal alone.
Use `--draft-rule FILE` to inspect the code.
A previously saved inventory can replace Git with `--evidence FILE SHA256`.

**Primary outcomes** shows the Tika assessment changing from covered to partial.
**Fresh decisions** shows what would happen on the two existing worker packets.
Open **Check the patch in a trusted checkout** to reproduce the signed answers and draft a [tested patch](#bring-the-rule-into-the-checkout).
Use your own paths for the proposal, evidence and exchange. If you started from Git, omit the `--evidence` pair.
With the witness fingerprint and focused comparison digest from the recording, the command above continues as follows.

```sh
python3 "$tool" publisher --focus "$focus" --witness "$out/candidate.loop" "$witness" \
  --expect "$comparison" --out "$out/publisher.patch"
git apply --check "$out/publisher.patch"
```

### When a question cannot stand alone

The search considers rules based on the four direct checks.
Passing all four must suffice, and failing another check can never help a control.
Consequently, if a rule rejects the target it must reject every control that fails at least the same checks.
Accepting a control that passes any one of the target’s failed checks attains this minimum.
The rule leaves the original registration and receipt checks in place.
If the target passes all four, the page explains why these checks cannot reopen it.
This comparison excludes propagation, role exceptions and changes to the measurements.

For Commons Text #770, select **All** and search for `q7`.
Open a result for that PR and select **Inspect other questions**.
The same combination of three failed checks occurs in two other assessments.
Only the chosen question is intended to change. The two others remain unexpected.
The focused review’s `--check` returns 1, and the patch writer refuses the edit.
A matching implementation can still supply regression inputs to `control-cases --focus FILE`.

Every focused source comparison tries 16 generated pairs, one for each pass or fail combination of the four checks.
All readings match their predictions. The examples vary the prediction fragments, subject, deployment and whether the control names itself.
The scenarios test the rule on constructed arguments. They supply no new JVM evidence.
The portable reader can verify the same proposal and signed answers from the original inventory.
Use the command in **Reproduce this choice and check its limits**.

[What the search found](../../loops/getintheloop-north-star-results.md#can-the-publisher-reopen-just-one-question)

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
It reproduces the decision with the [pinned publisher rule](finite_v1.py) before applying a proposal.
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
    --expect bf241e6660e09ae365d67dc46643b88abb0a69fbbaf54802abc438fe676ee285 --html received.html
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

## Check an edit to the publisher

Use the private evidence and reader from [the preceding example](#share-a-private-comparison).
The checkout can draft any combination of the four direct checks.
Following a dependency chain needs the whole assessment. A single call to `qualify` sees just the question and its control.

```sh
pin=08f1138782b4b315db06b26614f91f79c1f420516e9543f46197bc021945bd8e
python3 "$tool" controls --evidence "$out/reviews.loop" "$pin" --draft-rule "$out/predictions.py"
diff -u llm-dlc/tools/finite_review.py "$out/predictions.py"
```

The difference adds an equality check over the whole control prediction, including text fragments and effects.
Read the draft before running it. Only use trusted local Python.
Supply your own edit or the checkout’s `llm-dlc/tools/finite_review.py` in its place to check that file against the same proposal.

```sh
python3 "$tool" controls --evidence "$out/reviews.loop" "$pin" \
  --require stable --source "$out/predictions.py" --record "$out/candidate.loop" --html "$out/edit.html"
```

The rule matches the proposed changes. All 25 proposed reopenings still need review.
Use `--allow ROLE` to declare intended changes **before** recording. Use the same declaration to verify the exchange.
An implementation difference, failed simulation or missing answer fails the command.
With `--check`, an unexpected reopening fails it too.

To see why a direct comparison of return values falls short, try a second draft.

```sh
sed 's/json.dumps(prediction\["parent"\], sort_keys=True) != json.dumps(prediction\["fix"\], sort_keys=True)/prediction["parent"].get("return") != prediction["fix"].get("return")/' \
  "$out/predictions.py" > "$out/returns.py"
python3 "$tool" controls --evidence "$out/reviews.loop" "$pin" \
  --source "$out/returns.py" --record "$out/returns.loop" --html "$out/returns.html"
```

This exits 1. Open **First mismatch**, then inspect control `q3` of Caffeine #1990.
Both predictions specify text fragments. Only the full comparison notices the change.
**Primary outcomes** shows why it matters to the PR. The edit would keep the assessment covered while the proposal would reopen it.

### Verify a signed comparison

Give a teammate the private evidence, signed exchange and a trusted standalone reader with Python’s `cryptography` package.
Send the witness fingerprint and the comparison digest independently.
Use the command in **Reproduce this choice and check its limits** from that folder.
The reader checks both signatures, reconstructs the candidate program as bytes, regenerates its inputs and scores the signed answers.
No code from the exchange is imported.
Changing the proposal in the browser compares the **same answers** to another set of requirements.
The original registration stays visible.

The [checkout](control_source.py) registers the proposal, source, program digest and ordered input digest under a fresh local key before starting a [separate process](exchange.py) without the checkout or network.
The [original process adapter](finite_calls_v1.py) restores input key order and passes one object twice for a self-control.
The [admission check](finite_calls.py) compares each original prediction and reading by JSON type, including nested effects.
A fragment prediction requires all its named effects. A missing effect cannot satisfy a prediction of null.
Python considers `true`, `1` and `1.0` equal. A comparison stops if that equality could change a match or conceal a changed control prediction.
A self-control must also describe the same input in both positions.
The same checks apply to unsigned comparisons, generated calls, fresh readings and saved regressions.

The original report's `readerSha256` identifies the [v1 decision reader](controls_v1.py).
The program and regression pins still identify the original adapter.
Admission can withhold a comparison. It cannot change a previously signed decision or attest to how arbitrary candidate code compares its own values.
The rule must be deterministic and leave arguments alone. This exchange checks only the returned verdict and per-side decisions used by the publisher.
The diagnostic reason stays visible. A local signature attests to the reported exchange. It gives no independent assurance about the host or the imported jobs.

* The [baseline](finite_v1.py) is the byte-for-byte publisher rule at `932dda55`.
  Keeping it separate permits reviewing an uncommitted edit to the live rule.
  An assessment contributes a primary outcome only when every intent verdict is available and their original aggregate matches publication.
* The reader also grades the [two earlier worker packets](branch.md#check-the-decision-on-the-new-branch) when the exact original reviews are present.
  These are pinned regression inputs. Their separate measurements have their own receipt paths.
  Follow the branch commands for the full setup and dependency checks.
* Each simulated omission removes the control, domain, falsifier, a reading or a receipt independently.
  Every such call must return open with no side decisions.
  Two generated controls test whether equal fragment predictions can support different matching results, and different predictions can match the same result.
  These simulations describe the input to the decision function. They make no claim about JVM execution.

[Measured changes and timing](../../loops/getintheloop-north-star-results.md#does-the-publisher-edit-match-the-review)

## Keep counterexamples for the next edit

The two records from [the source example](#check-an-edit-to-the-publisher) can become a smaller test.
Use the fingerprints printed when recording each candidate.
The reference must match its registered control requirements and pass every independent check.
All exchanges must have the same evidence, proposal and role declaration.
For the example above the declaration is empty.

```sh
python3 "$tool" control-cases --evidence "$out/reviews.loop" "$pin" \
  --reference "$out/candidate.loop" "$reference_key" --against "$out/returns.loop" "$returns_key" \
  --out "$out/corrections.loop"
```

Keep the resulting file private and save the reported digest separately as `case_pin`.
The checkout can now try a trusted source edit with just that file and pin.
The first command should fail on Caffeine #1990. The second should pass.

```sh
python3 "$tool" check-call "$out/corrections.loop" --expect "$case_pin" --source "$out/returns.py"
python3 "$tool" check-call "$out/corrections.loop" --expect "$case_pin" --source "$out/predictions.py"
```

Repeat `--against` to bring in other mistakes. Omit it to keep examples from the reference alone.
The [selector](control_cases.py) keeps the first difference in each evidence category for each supplied edit.
It also keeps one example per original verdict, proposed verdict, per-side result and self-control combination, plus the separate worker and fragment examples.
A selected historical pair always brings all its evidence removal checks.
The case retains the signed file identities, the original input order and expected decisions. It contains no executable candidate.
The standalone reader can reproduce the selection from the full evidence and exchanges.
Only the checkout runs a new candidate, using the local file you name.
The smaller check relies on the case digest and assumes deterministic, independent calls.
An edit may still break other decisions. Repeat the full comparison before relying on the change.

## Bring the rule into the checkout

Run the default regression in a trusted checkout.

```sh
python3 llm-dlc/tools/loop.py publisher
```

The [case](examples/publisher-case.json) lists the public observation files for the 117 assessments that supply all 943 eligible decisions.
The [regression](publisher_history.py) reopens those files and the corresponding reviews and regenerates the original 10,859 calls, including both worker packets and the simulations.
The [test](../test_publisher_history.py) runs the local rule and then the [publisher’s actual caller](../project_assessment.py) on all 1,029 questions in those assessments.
It checks the qualified questions, primary outcomes and observed findings.
One question in Commons Codec #434, `RT.5`, has to stay open at this point.
A later finite-domain qualifier supplies its published verdict.

The default check reads the 234 original files in one local Git batch at the [reference commit](impact.py) before offline replay.
It disables lazy fetching and requires the original objects locally. Later changes to the same review paths leave the regression intact.
With a signed review and `--evidence`, the reader takes the same subset from the verified inventory.
New assessments do not enter the case automatically.

### Draft a reviewed change

The [patch writer](control_patch.py) accepts a locally generated combination of the four direct checks.
It needs a signed exchange with every changed role declared in advance.
For this example, use the original inventory and locally generated prediction draft from [the source comparison](#check-an-edit-to-the-publisher).
Use the roles below only if you intend all five kinds of question to reopen.
Inspect the evidence behind each decision in the page before continuing.

```sh
set -- --evidence "$out/reviews.loop" "$pin" --allow Control --allow Intent \
  --allow Variation --allow Challenge --allow 'Remaining defect'
python3 "$tool" controls "$@" --require stable --check \
  --source "$out/predictions.py" --record "$out/stable.loop" --html "$out/stable.html"
```

Save the local witness fingerprint as `witness` and the comparison digest as `comparison`.
For an exchange from a teammate, get both independently.
The following commands use the same shell arguments as above.

```sh
python3 "$tool" publisher "$@" --witness "$out/stable.loop" "$witness" \
  --expect "$comparison" --out "$out/stable.patch"
git apply --check "$out/stable.patch"
```

The writer checks the registered selection, every signed response and the full December inventory.
Omit the `--evidence` pair to rebuild the same inventory from Git.
A different source with matching verdicts still fails this step.
Only a rule regenerated locally from the pinned baseline runs in the separate process.
It must reproduce the signed answers including diagnostic reasons.
The patch starts from the original rule and case and contains just the rule and its new regression expectations.
No incoming program runs and the command leaves the checkout as it found it.

After inspecting and applying the patch in a disposable checkout, repeat the last publisher command without `--out`.
It matches the source and case to the signed review before running the regression and showing the changed review headlines.
Subsequent `publisher` runs without a witness check behaviour, so a refactor can change the wording of internal diagnostics.
Neither path repeats downstream qualifiers, starts a worker or republishes assessments.

[Results with the real caller](../../loops/getintheloop-north-star-results.md#what-would-the-publisher-tell-maintainers)
