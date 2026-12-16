# Does the exception still work?

Two proposals looked equally good at the December 11 promotion.
Both started stall checks after one estimate and left eight jobs newly over a threshold, including three historical passes.
One kept the old rule for [seven named jobs](examples/seven-jobs.json).
The other kept it for [dependency resolution](examples/resolution-group.json).

Replaying on a later tree separates them.
The seven exceptions miss two additional passing jobs.
The purpose rule covers both.
[Results and evidence](../../loops/getintheloop-north-star-results.md#two-rules-that-looked-equivalent)

[See why seven named exceptions cannot fit the available inputs](implementation.md#when-identical-inputs-need-different-answers) and use the browser to propose a purpose rule.

## Repeat the comparison

Start at the repository root with both commits available locally.
Use a fresh output directory.

```sh
tool=llm-dlc/tools/loop.py
ex=llm-dlc/tools/loop_review/examples
mkdir -p "$HOME/.cache/in-the-loop"
work=$(mktemp -d "$HOME/.cache/in-the-loop/recheck.XXXXXXXX")
python3 "$tool" capture "$work/before.loop" --rev 76d884bd406166511ed44d3416df8898fc43b37b
python3 "$tool" capture "$work/after.loop" --rev 73efcaffb19e9e7c4bdada73914ec6077f4510e9
python3 "$tool" recheck "$work/before.loop" "$ex/seven-jobs.json" "$work/after.loop" \
  --html "$work/names.html" --save "$work/names.json"
python3 "$tool" recheck "$work/before.loop" "$ex/resolution-group.json" "$work/after.loop" \
  --html "$work/group.html" --save "$work/group.json" --check
cmp "$work/group.json" "$ex/keep-resolution.json"
```

The numbered packages intentionally use a different identity space for each import.
Use original captures and a receipt on the earlier capture.
A peer can [return a proposal](sharing.md#open-one-record-and-return-the-change-to-the-author) for the author to restore first.
The HTML lets you select an added job, inspect which earlier proposal crossed a threshold, and draft another exception.
Use the saved receipt on the second history as the parent when applying its downloaded proposal.

## Reading the comparison

* The reader verifies the saved review before replaying its policy and any parent policy on the entire second capture. Each job contributes once per capture. Neither admission order nor a prefix of the first history is assumed.
* The ID union distinguishes additions, absent jobs, identical records, changes confined to source references, replacements with a different recorded context, and other revisions. A missing job is never a restored outcome. For a named exception the original facts must still match apart from source references and derived queue lineage, and the job must have a request context. Otherwise the command refuses the transfer.
* `--json` emits the two receipts, input categories by ID and the coverage, decision and crossing changes. `--save` writes the ordinary receipt for the second history, usable with `verify`, `diff`, `pack` or a later `recheck`. Use `--expect SHA256` to require the target history digest. The earlier digest comes from its receipt.
* Baseline violations on either capture fail the command. With `--check`, an unexpected difference in the second review, a disappearance, newly lost coverage, an increase in source audit gaps or a newly crossing historical pass also returns 1. Unknown new jobs remain in the counts. A successful check makes no claim that every outcome is known.

This is retrospective. The caller chooses the two captures and their order. The command does not assert Git ancestry or prospective registration of a study.
