# What does a fresh run settle?

A worker budget changes which measurements a reviewer can use.
A publisher rule changes what those measurements establish.
Review both changes on the same questions.

Use Python 3.11 or later with cryptography 40 or later and a trusted checkout containing [the December history](reference.md).
Keep the files private.

```sh
tool=llm-dlc/tools/loop.py
mkdir -p "$HOME/.cache/in-the-loop"
out=$(mktemp -d "$HOME/.cache/in-the-loop/consequences.XXXXXXXX")
python3 "$tool" consequences --html "$out/tika.html" --save-basis "$out/inputs"
```

Open **tika.html**. The three columns give three different answers to one question.

| Publisher | Original budget | Changed budget | Separate run at the new threshold |
|---|---|---|---|
| Original | Established · PR covered | Needs evidence | Established · PR covered |
| Stricter | Open · PR partial | Needs evidence | Open · PR partial |

Choose the middle column. The detector, the registry and the control all need evidence.
The original run cannot supply any of those readings to a changed request.
Choose the right column. The [separate test](precision.md#reproduce-the-six-detector-and-resource-readings) took 177 seconds and returned the same readings on both revisions as the first worker.
In the stricter row, open **Predictions and readings**.
The control predicts a ZIP type and a true fixture check on both revisions, but the registry digest inside its return changes.
The control also names a different subject from the detector.
It fails both alternatives in the [proposed rule](controls.md#reopen-one-question).
Repeating the observations under that registration cannot fix the mismatch between the rule and the control.
The registry question shares the control’s subject and remains established.

## Check the declaration

The [original budget pick](examples/tika-prepared.json) targets one linked JVM question.
The other two decisions use packaged resources in the same measurement.
The warning about those two additional questions remains visible even after the new worker supplies the missing readings.

Select **Include 2 more questions in scope** and save the download as `scope.json` in the output directory.
The first command below can also write it with `--save-scope "$out/scope.json"` to a new path.
It should exit 1. The second checks the expanded scope.

```sh
python3 "$tool" consequences --basis "$out/inputs" --verify "$out/tika.html" --check
python3 "$tool" consequences --basis "$out/inputs" --scope "$out/scope.json" --check --html "$out/expanded.html"
```

A scope declaration names every additional question, original review and changed job and pins the worker and publisher comparisons and supplemental links.
The reader independently reconstructs the complete declaration.
A changed or missing entry fails verification.
A declaration changes only the expected impact. It authorizes no action, supplies no evidence and leaves publisher intent unchanged.

Use `--check` to flag extra worker effects or any reopening outside the publisher target.
The counts in each column refer to verdicts. The budget warning counts newly affected inputs separately.
A successful scope check can still have unsupported results. Read the coverage and the changed requests.
The earlier superseded Tika job also changes and has no linked question or fresh response.

## Try a different pair

```sh
python3 "$tool" consequences --basis "$out/inputs" --example hop --check --html "$out/hop.html"
```

The Hop budget affects two different questions.
Select **Publisher target** in that page. Tika still changes under the stricter rule, independently of the Hop measurements.
Choose **Separate run** to see the Hop test and its four readings.

* Use `--pick FILE` with a saved [budget pick](precision.md) on the selected parent. The reader solves the original request again and replays every changed dependency.
  Only the exact prepared Tika pick or the original witnessed Hop selection has a corresponding measurement in this comparison.
  Even the individual Tika job proposal lacks its own registered response.
* To substitute another [focused publisher review](controls.md#reopen-one-question), provide both `--focus FILE` and `--witness FILE FINGERPRINT`.
  The reader checks the original exchange and rejects implementation disagreements, including failed simulations.
  A correct implementation may still reopen more questions than intended.
* Use `--json` for every supported and unsupported question, changed job, PR outcome and input digest.
  A missing verdict is JSON null. An explicit `open` is a decision on available evidence.

## Share and verify

The four private inputs are `history.loop`, `inputs.loop`, `reviews.loop` and `links.loop`.
Transfer them only to an authorized reader. Check the standalone reader and the comparison digest independently.
The reader can recreate the page without Git, a JVM or network access.
It compares all received bytes without executing code from the page or the witnesses.

```sh
python3 "$tool" reader "$out/reader.pyz"
(
  cd "$out"
  python3 -I reader.pyz consequences --basis inputs --verify tika.html \
    --expect ba88a9dd972be83e841fed7d9639ea52a6bfe88d8c1b1bc59e43a3f5e614df7e
)
```

The [reader](consequences.py) restores the selected signed worker review, checks the [publisher exchange](examples/tika-control.loop) on all 10,875 registered calls and compares the two inventories by assessment path, question ID and review hash.
The local witnesses cover process exchanges. Neither authenticates a worker or the imported project records.
The prepared Tika budget is an unsigned fork of the witnessed parent.

The [additional import](finite_capture.py) checks plans, handoffs, collector inventories, execution and observation files, and the separate setup receipts for 38 finite decisions outside the signed JVM paths.
It covers test oracles, configuration, packaged resources and optional contract audits.
These links have their own pin. None of these assessments needs the reconstructed publication leg of a shared session.
The [path reader](finite_paths.py) rechecks the worker and setup identities, requires the same dependencies for each question and control, and compares forward propagation with the reverse list of consumers.
All 1,021 original paths must retain their original state and indices.

The original worker graph and the finite review have 905 questions in common.
The extra links bring worker coverage to 1,059 questions, including 116 formal or paired decisions outside the finite comparison.
All 943 finite decisions now have paths. The other 338 questions stay visible.
Primary outcomes require a complete supported set of intent questions in the same assessment.
The separate measurement must match the [checked branch](branch.md#check-the-decision-on-the-new-branch), its fresh receipt and the candidate answers on that exact packet.
The comparison never completes the historical request or publishes a new verdict.
