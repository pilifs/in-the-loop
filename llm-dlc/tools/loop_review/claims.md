# Which published observations still have the same worker requests?

Changing the timeout for a setup job can remove support for a later comparison, even when that comparison has an explicit limit of its own.
Start with Apache Commons Codec #455.
The two measurements in **uniform** disagree with the original prediction on the parent.
The setup job behind them ran for 171 seconds and passed.
Changing its limit from 7,200 to 1,800 seconds leaves its response open.

## Follow a refutation

Use Python 3.11 or later and a checkout with the original Git history.
The [importer](claim_capture.py) reads local objects at one commit.
Files are private and each output requires a new path.

```sh
tool=llm-dlc/tools/loop.py
ex=llm-dlc/tools/loop_review/examples
mkdir -p "$HOME/.cache/in-the-loop"
work=$(mktemp -d "$HOME/.cache/in-the-loop/questions.XXXXXXXX")
python3 "$tool" capture "$work/factory.loop" --rev 73efcaffb19e9e7c4bdada73914ec6077f4510e9
python3 "$tool" claims "$work/factory.loop" "$ex/earlier-stall-checks.json" \
  --against-git --save-evidence "$work/questions.loop" --html "$work/review.html"
```

Open **First blocked refutation** and compare the predicted and observed values.
Expand **landed-tests** and follow its link to all six questions sharing that setup.
Select **Protect refutations** and then **Protect all linked**.
The selected observation stays in view.
**Save receipt** returns an ordinary [time review](README.md#change-a-rule).
The [reader](claims.py) evaluates all four choices before rendering the page.

| Choice | Result |
|---|---|
| As proposed | Reproduce the supplied time review unchanged. |
| Protect refutations | Keep the original limits on the changed jobs behind linked refutations, including setup. |
| Protect all linked | Keep every changed request on the checked paths. Each named exception is needed for at least one such path. |
| Keep whole purposes | Extend these and any inherited named exceptions to all jobs of the corresponding purposes. The runner can implement a purpose rule without seeing job IDs. |

Every alternative includes all jobs, including those outside project work.
The last choice can also restore warnings outside the selection.
Use `--protect refuted`, `--protect all` or `--protect purposes` with `--save FILE` for the same download.
Use `--check` to fail on a blocked link or unexpected time decision.
`--require-all` also fails on unknown questions.
Both checks count the whole question set regardless of which alternative is selected.

## Send the comparison or bring it back to Git

Give the recipient the time history, the original receipt and the question projection.
Exchange the two digests independently.
A trusted [standalone reader](README.md#share-and-verify) can repeat this check with an empty executable search path.
The evidence digest covers the canonical JSON inside the envelope.
The report digest covers every choice and the selected scope.
A downloaded time receipt alone contains no project observations.

```sh
python3 "$tool" reader "$work/reader.pyz"
cp "$ex/earlier-stall-checks.json" "$work"
pin=6603dba0ba2ebc0e46ee03ac9469a62b6b7ac7bf01c59f9f94f2998ddc6a4880
(
  cd "$work"
  python3 -I -S reader.pyz claims factory.loop earlier-stall-checks.json \
    --evidence questions.loop "$pin" --html received.html \
    --expect fb586cf3032f1026caa4e9f8f9965bd0270ad1abdb625d16678eda07d5117817
)
```

Add `--against-git` with the checkout tool to compare the projection to a fresh import of the complete source tree.
The portable check relies on the supplied pin for the import.
It checks membership and order, joins the issued receipts to the same job history, reproduces the time policy and checks the requests on each path.
An importer could misstate the original observations. A Git match checks them against the records in that commit.

## Turn a choice into a runner edit

Start at 2× while leaving resolution jobs at their original limits.
Keep the purposes behind all linked questions.
This [receipt](examples/protect-jvm.json) also retains the earlier proposal in its fork.
The generated observer settings can collect evidence on a later run.
These commands leave the factory unchanged.

```sh
python3 "$tool" diff "$work/factory.loop" --multiplier 2 --allow all --keep resolve --save "$work/two.json"
python3 "$tool" claims "$work/factory.loop" "$work/two.json" --evidence "$work/questions.loop" "$pin" \
  --protect purposes --check --save "$work/protect-two.json" \
  --expect 107259965a5eea2bfc5cf27bc962bd549eaf385f153d0410d349bdd720c5c64d
cmp "$work/protect-two.json" "$ex/protect-jvm.json"
python3 "$tool" verify "$work/factory.loop" "$work/protect-two.json" --progress --check \
  --draft-rule "$work/runner_time.py" --draft-preview "$work/preview.toml"
python3 "$tool" impact "$work/factory.loop" --intent "$work/protect-two.json" \
  --runner-time "$work/runner_time.py" --save "$work/answers.json" --check
```

[Source comparison](impact.md) needs Linux and Bubblewrap for the last command.
[Recorded results](../../loops/getintheloop-north-star-results.md#when-a-setup-change-reaches-a-refutation)

## What the links establish

One row is a qualified question in one review, including reassessments.
The denominator includes open questions and other evidence classes.
The inventory also lists reviews without qualified questions.
For a direct finite original JVM observation, the importer checks the following links.

* Both sides cite the same job’s observation file. The attempt and collector agree on the source, status and receipt digest. Both execution and observation outputs match the collector’s inventory for this assessment.
* The execution binds the current plan and setup handoff. The revisions and URL agree across the records. The plan contains the question, statement, control and expected values.
* Both observed values match the execution rows and the measured deployment by question and side. The reported predictions and side outcomes agree. A prediction may require only part of a return value.
* Every task named by the handoff has its own indexed, digest-matched pass. A change to any of these requests blocks the whole link. This conservatively treats the handoff as a unit.

Availability means that the historical requests on this path match under the proposed time rule.
Other inputs, including the readiness bundles and the order in which the jobs started, are held fixed.
No comparison here requalifies a verdict, proves a theorem, models retries or executes the original job.
