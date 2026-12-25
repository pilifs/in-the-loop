# Compare the registered answers on a merged checker

[compare.py](compare.py) reads an existing private plan and committed measurements. It
does no build, submission or execution. Use the plan saved with the five batch manifests.
Its source is the full checker revision named for every job. The results revision is a
later commit containing the batch maps and collected receipts.

```sh
python3 verification/experiments/merged-proofs/compare.py \
  --plan "$PRIVATE/plan.json" --results "$RESULTS" --out "$PRIVATE/report.json"
```

For a partial collection add `--parts tables random months` or `--parts io programs`.
Use the full command after both portions. Keep the report in a fresh private file outside
the checkout. It can include witnesses, reasons and native statistics. Only counts and
the disposition go to the terminal.

| Exit | Meaning | Action |
|---|---|---|
| 3 | Stop, even if other evidence is missing | Notify the user and the merge pair immediately. Keep the evidence private. |
| 2 | Incomplete comparison | Resolve the missing or inconsistent evidence before interpreting totals. |
| 1 | Differences, qualifications or proofs to review | Read the individual rows and the separate random comparisons. |
| 0 | Compared without a flag | Retain the report with its scope and both revisions. |

## Read the evidence

[proof_evidence.py](proof_evidence.py) enumerates sides from the frozen registrations.
The key is the brief, case, check and side (parent, fix or pair). Five of the 132
arithmetic entries repeat identical claims with typed replay. The aliases point to the
same answers. The 24 tables supply 192 sides and 192 additional measurements with step
checks. Months adds 12 sides. The stateful registration has 501 checks, with 572 strict
sides and two JVM-only sides. This gives 778 primary rows for 633 registration entries.
An absent answer stays missing. It cannot turn into an open answer or a repeat.

The plan records the stored job for each row and the separate commit for the isolated
result. The latest valid partial review replaces ten sides of the full stateful pass.
Their older answers stay under `previousFullPass`, including the JVM refutations.
The quarantined run is excluded. A retry must have the same work identity and include
the planned job in the row's history. The reader checks the receipt, source, checker
tree, output digests, registered statement and JVM replay before comparing verdicts.

Read `counts` and `stepCounts` separately. Inspect `attention`, `errors` and the corresponding
`rows` for changed verdicts, disagreements and lost answers. A proof contradicting a JVM
refutation stops the comparison. For any changed verdict first apply the
[sensitivity check](../../../llm-dlc/finding-confirmation.md#first-ask-whether-it-could-be-a-security-problem).
Each change needs individual handling. The tool writes no findings.

`prioritySides` starts with the six highest-priority sides of the 26 previously exposed
proofs. `secondLook` flags proofs for inspection, including mixed arithmetic and loop or
array rules. Native counters come from the raw output, including the packed stateful
outputs. Long inputs are flagged conservatively because sums and known equalities can
leave no counter. A repeated verdict or an empty flag list cannot confirm a proof.

`random` records changes by profile and seed across 231 seeds in the scheduled sets
(304 profile and seed combinations). It also compares the eleven interpreter and
random-program test steps and their execution counts. A reported disagreement or a
failed test stops the round. Absent evidence makes the comparison incomplete.
