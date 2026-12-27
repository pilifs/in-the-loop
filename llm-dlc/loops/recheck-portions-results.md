# The recheck of older proofs: portions 0 to 4

PRF and pr-r · prf-4 · 27 December 2026 · revision of the recheck `93f934a892f7a7c933c1d4b31ab5bb720fed867f`

The recheck asks today's checker again for every example answer that only a checker from before 23 November has
decided ([VF-055](../../verification/findings.md#vf-055-the-native-checker-chose-the-declaration-order-interface-default-accepting-a-result-the-jvm-refutes)).
Window 0 released it in portions. After each one PRF and pr-r counted apart, from the jobs' own reports, and
agreed in every number.

**No verdict turned into its opposite, and no proof is contradicted by a JVM.** Of 197 tasks with a stored answer,
186 got it again. Ten got no answer in two rows, and one got the stored answer but lost its receipt.

## The portions

| Portion | Rows | Tasks | As stored | Without their stored answer |
|---|---|---|---|---|
| 0 | 197, 312 | 7 | 7 | 0 |
| 1 | 198, 314, 317, 318, 322 | 42 | 42 | 0 |
| 2 | 287, 323, 324, 325, 330, 331, 332 | 40 | 38 | 2, row 287 |
| 3 | 338, 339, 340, 353 to 361, 371, 373, 375 | 95 | 86 | 9, rows 339 and 338 |
| 4 | 337 | 8 | 8 | 0 |
| 4 | beside the route: 286-2, 287-2, 288-1, 289-2, 290-2 | 5 | 5 | 0 |
| | **all** | **197** | **186** | **11** |

- **Statistics:** every one of the 186 has the checker's own statistics, and each names the commit `93f934a892f7`.
- **Solver:** every task was asked with the solver its stored answer came from: Bitwuzla for the 57 tasks of 314,
  317, 318, 322, 323, 324, 325, 330 and 331, the checker's own choice for the others.
- **Inputs:** every job got the readiness `924fe529…`, with its four digests verified, and ran without network.
- **The two jobs of VF-002** ran with portion 4, for the first time to the end: example 147 "unverifiable (as
  expected)", example 148 "verified (as expected)". They have no older answer to compare with.
- **Before portion 0** a trial job ran row 197's step on `ffe23750de76`: 3 of 3 as stored. The first try of portion
  0, on 26 December, gave no result ([why](recheck-inputs-results.md)).

Each job passed, except the three below. Their results are under `verification/results/2026/12/23/`, by job.

## Three rows without all their answers

| Row | Job | Tasks | What happened |
|---|---|---|---|
| 287 | `20261223-225600-older-example-proofs-287-1c43efbe` | `fixed-guard` (stored established), `vulnerable-guard` (stored refuted) | **no answer**: the checker said "unverifiable: the engine did not finish within the time limit" after its 600 seconds, the limit the stored answers had |
| 339 | `20261223-225600-older-example-proofs-339-7f81520a` | all 8 (stored 5 established, 3 refuted) | **no answer**: the checker said "unverifiable" after 0.1 s, "outside the fragment: Charset.defaultCharset() is what the JVM chose when it started" |
| 338 | `20261223-225600-older-example-proofs-338-9d9e5217` | `bytes-parent` (stored refuted); the other 5 are as stored | **right answer, not saved**: the checker said "violation" again, and the example tools refused the receipt |

### Row 287

`287-spring-security-cve-2025-22228-bcrypt-ignores-bytes-past-72`, target `BCrypt#checkpw(byte[], String)`, unwind 16.

- In November (checker `8d0b787e2697`) `fixed-guard` was proved in 243.7 s and `vulnerable-guard` refuted in
  317.7 s, with a counterexample that was run on a JVM.
- Today the checker's first run at the bound ends after 2 to 3 seconds: two loops, `BCrypt.ekskey` and
  `BCrypt.key`, are not fully unwound there. It then tries other ways to cover them, and its 600 seconds end.
- pr-r's finding, which PRF has not checked yet: the stored receipts say that the loops were covered past the
  bound, and since `0abbbd90b8` that attempt comes last and gets about 74 of the 600 seconds.
- **The user's decision of 27 December:** the row counts as "no answer". Its two stored answers stay as they are
  and are marked as not confirmed. Why the checker no longer gets there is looked into separately.

### Row 339

`339-commons-csv-page-numbers`. The stored answers are of 20 November (checker `73db36c75d87`). The words of
today's answer came into the checker with `5482ea1a9f` ("Decide code that only keeps the JVM's default charset").
New receipts were written, undecided. Eight stored answers are not confirmed: today's checker declines the question
that November's checker answered. Whether that is wanted for this example is open.

### Row 338 and the receipts that were refused

The example tools check each new receipt against `examples/schema/result.schema.json`, and refused two kinds:

- Row 338, `bytes-parent`: "True is not of type 'number'". The checker's output has `search.native.needs_jvm: true`.
- Row 287, both tasks: "Additional properties are not allowed ('attempt' was unexpected)". Each run in the checker's
  output has an entry `attempt`. So the report says "no answer" where the checker had said "unverifiable".

Both fields came into the checker with `0abbbd90b8`, and the schema does not name them. A task whose output has
one of them leaves no receipt, whatever its verdict. The repair is not part of this round.

## What stays open

- **Rows 287, 338 and 339** have no report in `verification/experiments/older-proofs-again/results/`: a failed job's
  outputs are kept in its result folder and not applied. Each has to run again once its cause is settled.
- **Row 313** has only its failed job of 26 December. It is one of the rows that now take a commit from a local
  mirror ([what that is](recheck-mirrors-results.md)).
- **Not run when this was written:** the 30 answers of the older layout
  ([VF-158](../../verification/findings.md#vf-158-30-older-example-answers-are-in-no-recheck-after-the-checker-fixes-of-23-november),
  portions 5 and 6), the answers outside the receipts and the experiment statements (portions 7 and 8), 19 rows
  that take a commit from a local mirror, and 5 rows that can't be prepared yet.
- VF-055 stays open until those have run and the three rows above are settled.

## The report of row 197

`results/197.json` on the line was the trial job's report: the trial wrote that file after the batch's job had been
written, and the queue does not overwrite a file that a job's own commit didn't have. This revision puts row 197's
own report of portion 0 in its place (SHA-256 `4e61b914d59e710a…`, from the job's result folder). Both say the same
three verdicts. They differ in the checker's commit and the times.

## Where the counts are

Outside the repository, on this machine: `~/.cache/in-the-loop/reports/prf-4-portions.md` has a line of each of the
two for every portion, and `~/.cache/in-the-loop/reports/prf-4/` has their counts (`prf-portion-N.md`,
`pr-r-portion-N.md`) and the records of the attempts of rows 287, 338 and 339, copied from the jobs' work folders.
