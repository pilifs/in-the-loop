# The recheck of older proofs: portions 0 to M2

PRF and pr-r · prf-4 · 27 December 2026 · revisions of the recheck `93f934a892f7a7c933c1d4b31ab5bb720fed867f`
(portions 0 to 8) and `ef378de5ff67c9d374bbcc8707dd5f506d6ab1f2` (the rows with commits from local mirrors)

The recheck asks today's checker again for every example answer that only a checker from before 23 November has
decided ([VF-055](../../verification/findings.md#vf-055-the-native-checker-chose-the-declaration-order-interface-default-accepting-a-result-the-jvm-refutes)).
Window 0 released it in portions. After each one PRF and pr-r counted apart, from the jobs' own reports, and
agreed in every number.

**No verdict turned into its opposite, and no proof is contradicted by a JVM.** Every released portion has run.
Of 437 answers asked again, 396 are the stored ones.

| | Answers | Where |
|---|---|---|
| as stored | 396 | |
| no answer: the checker no longer assumes the JVM's default charset | 34 | rows 339 (8), 345 (12), 347 (12), 316 (2) |
| no answer: the time limit | 5 | rows 287 (2), 326 (3) |
| the stored answer again, but its receipt was refused | 1 | row 338 |
| not asked: the recheck tool ended a script early | 1 | row 370 |
| turned into its opposite | 0 | |

[The 30 answers of the older layout](#the-older-layout-portions-5-and-6) are all as stored, which is what
[VF-158](../../verification/findings.md#vf-158-30-older-example-answers-are-in-no-recheck-after-the-checker-fixes-of-23-november)
waited for. Portions 0 to 6 are below, [the later ones](#the-later-portions-7-to-m2) after them.

**Seven of those rows ran once more** on 27 December, on a later checker
([the repeat](#the-repeat-of-seven-rows)). Of the 41 answers above that were not the stored ones, 39 were asked
again: 37 came back with the stored verdict and 2 again without an answer (row 316). Row 287's two were not in the
repeat. None turned into its opposite. 29 answers of the repeat state one assumption that the stored answers
don't. The user decided 22 of them on the same day ([what the user decided](#what-the-user-decided)); the seven
proofs of row 345 still wait.

## The portions

| Portion | Rows | Tasks | As stored | Without their stored answer |
|---|---|---|---|---|
| 0 | 197, 312 | 7 | 7 | 0 |
| 1 | 198, 314, 317, 318, 322 | 42 | 42 | 0 |
| 2 | 287, 323, 324, 325, 330, 331, 332 | 40 | 38 | 2, row 287 |
| 3 | 338, 339, 340, 353 to 361, 371, 373, 375 | 95 | 86 | 9, rows 339 and 338 |
| 4 | 337 | 8 | 8 | 0 |
| 4 | beside the route: 286-2, 287-2, 288-1, 289-2, 290-2 | 5 | 5 | 0 |
| 5 | older layout: 124, 125, 132, 133, 135 to 145 | 15 | 15 | 0 |
| 6 | older layout: 149 to 152, 160, 161, 170 to 172, 190 to 195 | 15 | 15 | 0 |
| | **0 to 6** | **227** | **216** | **11** |

- **Statistics:** every one of the 186 of portions 0 to 4 has the checker's own statistics, and each names the
  commit `93f934a892f7`. Of the older layout, see below.
- **Solver:** every task was asked with the solver its stored answer came from: Bitwuzla for the 57 tasks of 314,
  317, 318, 322, 323, 324, 325, 330 and 331, the checker's own choice for the others.
- **Inputs:** every job got the readiness `924fe529…`, with its four digests verified, and ran without network.
- **The two jobs of VF-002** ran with portion 4, for the first time to the end: example 147 "unverifiable (as
  expected)", example 148 "verified (as expected)". They have no older answer to compare with.
- **Before portion 0** a trial job ran row 197's step on `ffe23750de76`: 3 of 3 as stored. The first try of portion
  0, on 26 December, gave no result ([why](recheck-inputs-results.md)).

Each job passed, except the three below. The results are under `verification/results/`, by job and by the day
the job was first written: `2026/12/23/` for portions 0 to 4 (`older-example-proofs` and
`older-answers-beside-the-route`, the three failed jobs among them), `2026/12/25/` for the 30 jobs of the older
layout, and `2026/12/27/` for the trial job and the two jobs of VF-002.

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
that November's checker answered. It is the stop that
[VF-210](../../verification/findings.md#vf-210-l136-landing--the-jvm-default-charset-blocks-the-proof),
[VF-211](../../verification/findings.md#vf-211-l135-landing--the-jvm-default-charset-blocks-the-proof) and
[VF-212](../../verification/findings.md#vf-212-l134-landing--the-jvm-default-charset-blocks-the-proof) describe
for three other proofs, at the same return in `AbstractStreamBuilder.getCharset`: the earlier checker took every
default charset to be UTF-8, and that assumption was removed. Whether row 339 is settled with them is open.

### Row 338 and the receipts that were refused

The example tools check each new receipt against `examples/schema/result.schema.json`, and refused two kinds:

- Row 338, `bytes-parent`: "True is not of type 'number'". The checker's output has `search.native.needs_jvm: true`.
- Row 287, both tasks: "Additional properties are not allowed ('attempt' was unexpected)". Each run in the checker's
  output has an entry `attempt`. So the report says "no answer" where the checker had said "unverifiable".

Both fields came into the checker with `0abbbd90b8`, and the schema does not name them. A task whose output has
one of them leaves no receipt, whatever its verdict. The repair is not part of this round.

## The older layout, portions 5 and 6

Thirty examples keep a single `result.json` in their own folder, with a verdict of our own checker from 4 to 8
November. `again.py run NNN` builds the example again and holds the new record against the stored one: both versions
of the source, the domain, the engine, the verdict, vacuity, the obligations, and for a joint run its parts and
counts.

| | Rows | Stored and now |
|---|---|---|
| established | 125, 133, 135, 137, 138, 141, 142, 144, 145, 149, 150, 152, 160, 170, 190, 195 | 16 of 16 |
| refuted | 124, 132, 136, 139, 140, 143, 151, 161, 171, 172, 191, 192, 193, 194 | 14 of 14 |

- **30 of 30 as stored**, every part of each answer. The 30 jobs passed, 23 to 82 seconds each.
- **Two differences that are no other answer**, which the tool allows by rule and both counts checked row by row.
  Ten stored records (124, 125, 135 to 142) name no claim ID, because the oldest layout had none, and the new ones
  do. Three domains (140, 141, 142) now say ", not null" after an array and, in 142, "; no two the same array".
  Without those words each is the stored text. The restriction always applied and was not written until 5 November.
- **Statistics:** 21 rows have the checker's own. The nine effect and joint runs (170 to 172, 190 to 195) have none:
  the checker prints none for such a run.

## The later portions, 7 to M2

Portions 7 and 8 are on `93f934a892f7`. M0, M1 and M2 are the 11 rows whose commits are in a local mirror
([what that is](recheck-mirrors-results.md)), on `ef378de5ff67`.

| Portion | Rows | Answers | As stored | Without their stored answer |
|---|---|---|---|---|
| 7 | outside the receipts: 341, 345, 347, 354, 359, 360, 363, 366, 369, 370, 371, 372 | 71 | 47 | 24, rows 345 and 347 |
| 8a | experiment statements: 373 | 2 | 2 | 0 |
| 8b | experiment statements: 362, 365, 366, 370, 371, 308 | 69 | 68 | 1, row 370 |
| M0 | 313 | 4 | 4 | 0 |
| M1 | 310, 311, 315, 316, 320 | 30 | 28 | 2, row 316 |
| M2 | 319, 326, 335, 336, 346 | 34 | 31 | 3, row 326 |
| | **7 to M2** | **210** | **180** | **30** |
| | **all portions** | **437** | **396** | **41** |

- **Portion 7.** Ten rows were decided by the selector tool and two keep answers outside the receipts. A refuted
  selector task names its first counterexample, which may be another value than the stored one, and that is the
  same answer. Of the 9 tasks refuted then and now, 7 stop at another value (341 `four-byte-units-separate` and
  `units-separate`, 345 and 347 `bytes-parent-fix` and `bytes-parent-parent`, 363 `extent-parent`).
- **Portion 8.** Each stored file that holds what the checker printed was held against the new file of the same
  name. Row 362's four statements that were open when stored are still open.
- **M0 to M2.** Every task that takes a commit names where it came from, in the report itself
  (`tasks.TASK.mirrors`): `fetchedFrom` "local-mirror:NAME.git" with the origin of the right project
  (commons-lang, threetenbp, threeten-extra, commons-csv, commons-collections, guava). The ten `*-release` tasks of
  rows 335, 336 and 346 take a published JAR by its SHA-256 from the cache, as their stored receipts did, and need
  no mirror. The first mirror job built the checker again, from the same sources: it is the same binary
  (`b5e2ddfffac5…`) as in portions 0 to 8.
- **Solver and statistics:** every task was asked with the solver its stored answer came from, and every answer
  that came back has the checker's own statistics.
- **Inputs:** every job ran without network. The jobs of M0 to M2 got two readinesses, `924fe529…` and
  `5161bcdb…`, the folder of the mirrors.

### Rows without all their answers

| Row | Job | What happened |
|---|---|---|
| 345 | `20261225-225700-older-answers-outsid-345-044c2f30` | 12 of 16 tasks **no answer** (`count-*`, `page-*`, `positive-*`; stored 7 established, 5 refuted): the default charset, as row 339. The four `bytes-*` tasks are as stored. |
| 347 | `20261225-225700-older-answers-outsid-347-fc5ef980` | the same 12 of 16, for the same reason |
| 316 | `20261223-225600-older-example-proofs-316-215755f1` | `rows-fix` and `rows-parent` (stored established) **no answer**: the default charset. The other four tasks are as stored. |
| 326 | `20261223-225600-older-example-proofs-326-1da902c2` | `adjacent-fix`, `adjacent-parent` and `separated-fix` (stored established) **no answer**: "the engine did not finish within the time limit". The other three are as stored. |
| 370 | `20261225-230500-older-experiment-sta-370-ca526b91` | 37 of 38 statements as stored. `fluent-counterexample/decision.stdout` was **not asked**: a fault of the recheck tool, since repaired ([what happened](recheck-experiments-results.md)). |

**The default charset** accounts for 34 of the 39 tasks without an answer, in four rows. The checker's words are
the same each time: "outside the fragment: Charset.defaultCharset() is what the JVM chose when it started, and
this asks which one that is", at the return of `AbstractStreamBuilder.getCharset`. It is the stop that
[VF-210](../../verification/findings.md#vf-210-l136-landing--the-jvm-default-charset-blocks-the-proof),
[VF-211](../../verification/findings.md#vf-211-l135-landing--the-jvm-default-charset-blocks-the-proof) and
[VF-212](../../verification/findings.md#vf-212-l134-landing--the-jvm-default-charset-blocks-the-proof) describe.

**Row 326 and the time limit.** The limit is 30 seconds then and now, with the same arguments and Bitwuzla.

| Task | Stored, 20 November | Now |
|---|---|---|
| `adjacent-fix` | established in 3.6 s | stopped at 30.0 s, with 27.7 s of CPU where the stored run used 3.9 |
| `adjacent-parent` | established in 3.2 s | stopped at 30.2 s |
| `separated-fix` | established in 5.1 s | stopped at 30.0 s |
| `quoting-fix` | established in 0.8 s | established in 2.6 s |
| `quoting-parent` | established in 1.3 s | established in 8.8 s |
| `separated-parent` | refuted in 1.9 s | refuted in 5.8 s |

The times are the checker's own, for its search. The answered tasks take 3 to 7 times as long as stored. At that rate the other three would need about 10 to 35
seconds, which is an estimate and no measurement. It is this row and not Bitwuzla in general: the other 27 tasks
with Bitwuzla whose times could be compared take about as long as stored (median 1.1 times). Unlike row 287 it
is not the order of the checker's attempts, since each of these runs has one attempt with the whole limit.

### What the proofs assume

A proof stands under the assumptions it states, so the same verdict under another assumption is another answer.
The recheck tool compared verdicts and questions, not assumptions. Both counts held them against the stored
ones by hand from portion 8 on, and PRF went back over its kept reports of portions 0 to 4. The tool has compared
them itself since the round after ([the full lists](#the-full-lists-taken-from-the-jobs-folders)).

- **Experiment statements (portions 8a and 8b):** the stated assumptions are the stored ones in 33 outputs. In
  the 37 outputs of row 370 one sentence has four more words at its start, "within each original deployment the
  classes of the check's class path are loaded by one class loader, …", since `eb98793d52` of 24 November. All 37
  are proofs over one class path, where it says what it said before. The repaired tool names this rewording and
  fails on any other.
- **Example rows (portions 0 to 4, M0 to M2):** a job's outputs keep the sentences the engine says it assumed
  (`search.native.assumed`), not the full list a new proof states, so only those could be compared. They are the
  stored ones except in two rows:
  - **Row 355** (portion 3), 8 tasks: the same rewording of `eb98793d52`. Their verdicts are as stored.
  - **Row 310** (M1), all 7 tasks: the static state of `org.threeten.bp.chrono.Chronology` is the one a JVM left
    "after initializing the selected roots" where the stored proofs say "after initializing the class first
    thing". The words changed in `c7e7dedd7d` of 21 November, and the stored answers are of 20 November. Since
    that commit the state can be taken after several classes were initialized in order, and each further one gets
    a sentence of its own. None of the seven proofs has one. **The user accepted this wording for a proof with a
    single root** on 27 December, as window 0 reported their answer. With more than one root, or for any other
    assumption that differs, it is a question to the user again.
- **Not compared at the time:** the full stated list of a new proof of an example row, and the assumptions of the
  older layout (portions 5 and 6), of the selector rows (portion 7) and of the answers beside the route (portion 4).
  They were taken from the jobs' folders afterwards: see [the full lists](#the-full-lists-taken-from-the-jobs-folders).

### The full lists, taken from the jobs' folders

On 27 December the user made the repeat of seven rows wait for this, as window 0 reported their words: "first
ensure the reports retain the full assumptions of each proof before the job folders disappear". Two things follow.

**The tool keeps them from now on.** `again.py` writes into every report, for each new proof, the full list it
states (kind, basis and words) under `assumptions.stated`, whatever the verdict line says, and holds it against the
stored proof's list. That holds for a task of an example, an answer kept outside the receipts, a task of the
selector tool (each different list once, with the number of its cases), an experiment's output and a record of the
older layout. Another assumption fails the job under `otherAssumptions`. Where the stored proof states no list, as
one of before 22 November, there is nothing to hold the new one against: the new list is kept, the check is named
under `nothingStored` (in the report under `nothingStoredAssumptions`) and is not called the same, and the job
doesn't fail for it. A task that got no answer has no proof, and nothing of it is compared. The answers beside the route are not asked through
`again.py`, so no job compares theirs.

**The proofs already made are in one record.** `verification/experiments/older-proofs-again/stated-assumptions.json`
has the full list of every finished proof of portions 0 to M2, written by `stated_assumptions.py` beside it from
the jobs' work folders and from the outputs on the line, and compared by the tool's own `compare_assumptions`.

| Route | Proofs in the record | As stored | Known rewording | Nothing stored | Other |
|---|---:|---:|---:|---:|---|
| Example rows (0 to 4, M0 to M2) | 245 tasks of 39 rows | 230 | 15 | 0 | |
| Answers outside the receipts, stored (360, 366) | 12 tasks | 12 | 0 | 0 | |
| Selector rows (portion 7) | 6,163 cases of 35 tasks | 6,017 | 138 | 8 | 24 tasks got no answer |
| Experiment statements (8a, 8b) | 70 outputs | 33 | 37 | 0 | 1 was not asked |
| Older layout (5, 6) | 30 records | 10 | 0 | 10 | 9 state no list, 1 cites another helper proof |
| Beside the route (portion 4) | 5 tasks | 0 | 4 | 0 | 1 refutation under another assumption |

- **Example rows.** Each new receipt's `records/verifier.json` was still in its job's folder, for all 244 tasks
  with a saved answer. Row 338's `bytes-parent`, whose receipt was refused, has the checker's own record in the
  attempt's folder and is the 245th. The 15 rewordings are the ones found by hand: 8 tasks of row 355
  (`eb98793d52`) and the 7 of row 310 (`c7e7dedd7d`, each with a single root). 15 tasks have no proof and so no
  list: 287 (2), 316 (2), 326 (3), 339 (8).
- **Selector rows.** A case's output is in the run's pack, on the line. 35 of the 59 tasks were decided, with
  6,163 cases. The 138 reworded cases are in rows 370 (128) and 372 (10), all `eb98793d52`. 8 cases have nothing
  stored to be held against, because the stored result has no case of that value or its case states no list: 3
  in row 341, 2 each in rows 345 and 347, and 1 in row 363. The other 24 tasks, 12 each in rows 345 and 347, got
  no answer (the default charset), so they have no proof and no list, like the 15 tasks of the example rows.
- **Experiment statements.** As counted before. The statement that row 370 didn't ask, `decision`, has no new
  proof, so there is nothing to recover.
- **Older layout.** Ten stored records of the first days state no list (124, 125, 135 to 142), so the new lists
  are kept without a comparison. Nine records are effect or joint runs (170 to 172, 190 to 195), whose record
  states no list then or now. The proof caches in the job folders of rows 160, 161 and 190 to 195 hold 16
  different proofs with their lists (34 files). The record keeps all 16 under `helperProofs`; only row 160's is
  cited by another proof's assumption. Whether they are all the proofs that the nine runs made is not known.
- **Row 160** assumes that its changed helper `TokenBucket.lastAfter` is one function in both versions, on a
  proof of the helper that it cites by its key in the proof cache. The sentence is the stored one word for word,
  with another key: the key is a digest over the checker's binary too (`lib/src/proof_cache.rs`), so each checker
  names its own proof of the helper. The user accepted that, as window 0 reported their words: "yes, as long as
  the bytecode and the rest of the statement match, as they do here". The tool takes it as no difference only if
  it can check all of this, and fails the job otherwise: the assumption is of kind `callee` and basis `proved`,
  its words are the stored ones apart from the key, and its ID is that key; both versions' bytecode digests are
  the stored record's; the statement's domain, bounds, observations and other assumptions are the stored ones;
  and the new helper's proof is at hand under that key, verified, complete within its bounds, and assumes nothing
  but that JDK classes are initialized (or another helper's proof of which the same holds, cited by its key as
  the assumption's ID). What neither record says, such as a missing domain, counts as not checked. Row 160 meets
  all of them. Its helper's proof was still in the job's folder and is in the record. The helper's proof of November is
  in the repository only as its key, so the helper's own list of then can't be held against today's. A report
  names such a task under `helperProofAssumptions` and keeps the helper's proof whole, with every proof that one
  rests on in turn. Row 160 is the only proof
  of the recheck that cites one.
- **Beside the route.** The stored outcome is the file that the job named in `target.json` wrote. 287-2, 288-1
  and 289-2 state the class-path sentence in the words of `eb98793d52`; 290-2 has that and eight sentences in the
  words of `c7e7dedd7d`, one for each class whose initializer was observed, and none names a further root.
- **Row 286-2** is a refutation that states one assumption in other words. `vulnerable-protected-state-mutation`,
  refuted then and now, states 10 assumptions: 7 as stored, 2 in the accepted rewordings (`eb98793d52`, and
  `c7e7dedd7d` with a single root), and one that says more than the stored one. The sentence on
  `java.util.logging` ends "(Logger.isLoggable is false for CONFIG, FINE, FINER, FINEST and ALL)" in the stored
  outcome, and goes on ", and true for INFO, WARNING and SEVERE)" now. The words came with `99156cb31c` of 17
  November. The user decided it on 27 December, as window 0 reported their words: "For row 286-2 and any later
  refutation, PRF may just note a differing assumption if both runs found the same counterexample and a real JVM
  reproduced it both times. List each case by name. Anything else still comes to me." Both saved outcomes have the
  counterexample `ageAfterBinding(upperCasePattern=false, field="Age")` returning 32 and
  `replay: {"by": "jvm", "reproduced": true}`. The tool checks exactly that (`refuted_alike`): both records are
  refutations, the counterexample is the same in its input, its values, its call and its outcome (only the number
  of rounds the search took to shrink it is left out), and both say a JVM reproduced it. Such a task is listed
  under `refutedUnderOtherAssumptions` with the counterexample and both sentences, is never called the same, and
  doesn't fail its job. A replay in the interpreter, a missing replay, another counterexample or a proof stays a
  difference and a question to the user. Row 286-2 is the only such case of the recheck.
- **Not recoverable:** no full list of a finished proof is missing. What can't be compared is named above: the ten
  older records and 8 selector cases with nothing stored, the nine effect and joint runs, and November's proof of
  row 160's helper.

**What the review found** in the first revision (`d81f1ac216f4`), all corrected with a test each: a helper's proof
that another helper's rests on was checked and not kept in the report; the checker's file with several records
was not read, so the task passed without a comparison; a new record of the older layout that states no list
where the stored one did passed; a domain, bounds or observations that neither record states counted as equal; an
assumption without words stopped the run with an error; and the record counted 24 selector tasks without an answer
(rows 345 and 347) as finished proofs. pr-r's own count of the lists agreed with the record otherwise.

No case is open after the user's two decisions. Each of the two is named by itself in the record: row 160 under
`helperProofs`, row 286-2 under `refuted`.

## The repeat of seven rows

Round Q74. Rows 316, 326, 338 and 339, the selector tasks of 345 and 347, and the experiment statements of 370
ran once more on `8c98ae9397b0345b5a5cad0102a477eb71872728`, released by window 0 at 12:15 UTC on 27 December. Row
326 alone had 120 seconds for the checker. PRF and pr-r counted apart, from the jobs' own reports, and agree in
every number and every report's checksum.

**No verdict turned into its opposite, and no proof is contradicted by a JVM.** Of 96 answers asked, 94 have the
stored verdict and 2 have none.

| Row | Asked | Stored verdict again | What the lists of assumptions say |
|---|---:|---:|---|
| 316 | 6 tasks | 4 | the stored lists; `rows-fix` and `rows-parent` got no answer |
| 326 | 6 tasks | 6 | the stored lists |
| 338 | 6 tasks | 6 | the stored lists |
| 339 | 8 tasks | 8 | 5 proofs state one sentence more; 3 refutations too, noted by the user's rule |
| 345 | 16 selector tasks | 16 | 7 proofs and 5 refutations state one sentence more; 2 as stored; 2 with nothing to hold against |
| 347 | 16 selector tasks | 16 | the same as 345 |
| 370 | 38 statements | 38 | the known rewording of `eb98793d52` in all 38 |

- **The checker is another one** than in the portions before: binary `cbadc8bfaa5f…` where they had
  `b5e2ddfffac5…`. Its source differs in how it treats the JVM's default charset (`efbaa6ecd7`, `19bfd805cf`). The
  declared inputs and the stored answers are the same. Every decided task and case has the checker's statistics,
  and the solver is the stored one (Bitwuzla in 316 and 326).
- **Row 326:** the three tasks that ran out of 30 seconds in portion M2 are proved again, in 36 to 38 seconds.
  The stored ones took 3 to 5.
- **Row 338:** `bytes-parent`'s receipt is saved now (`f5a64b17bc`).
- **Row 370:** the statement `decision`, which the earlier run never asked, is asked and proved. That settles
  the open point of the repair of the experiment scripts' order.
- **Row 316, no answer:** `rows-fix` and `rows-parent`, stored as proved. "outside the fragment:
  Charset.defaultCharset() is what the JVM chose when it started, and this asks which one that is"
  (`CSVParser$Builder.get`). Today's checker still declines them, and its job failed for that.

### The new assumption

29 new answers state one assumption more than the stored ones, and nothing else in their lists differs:

> "Temurin 21.0.13+9 selects its default charset without an exception or application callback (all startup
> charset choices)" (kind library, basis engine; `lib/src/bmc/default_charset.rs`)

The stored answers, of 20 and 21 November, state nothing of the charset: their checker took every default charset
to be UTF-8 without saying so, which is why these tasks got no answer in portions 3 and 7. Today's checker
answers them again and names what it rests on. It states the sentence only for the JDK image that it has checked
by size and SHA-256. It was none of the accepted cases, so the jobs of rows 339, 345 and 347 failed under
`otherAssumptions`, and the user had to decide ([what the user decided](#what-the-user-decided)).

- **19 proofs.** Row 339: `count-fix`, `fields-fix`, `labels-fix`, `start-one-fix`, `start-one-parent`. Rows 345
  and 347, seven each: `count-fix-fix`, `count-parent-fix`, `page-fix-fix`, `positive-fix-fix`,
  `positive-fix-parent`, `positive-parent-fix`, `positive-parent-parent`, in every one of their cases (345: 384
  cases, 347: 128).
- **10 refutations at another counterexample.** Rows 345 and 347, five each: `count-fix-parent`,
  `count-parent-parent`, `page-fix-parent`, `page-parent-fix`, `page-parent-parent`. The stored one is refuted
  at value 6 (row 345) or 14 (row 347) with 2 assumptions, the new one at value 2 or 4 with 3. A JVM reproduced
  the counterexample both times, but it is not the same one, so the user's rule for refutations doesn't cover
  them.
- **Noted by that rule, 3 refutations of row 339:** `count-parent`, `fields-parent`, `labels-parent`. Both saved
  records have the same counterexample (`code=20`, outcome 0) and say a JVM reproduced it. The assumption that
  differs is the same sentence.
- **Nothing to hold against, nothing new:** `bytes-parent-fix` and `bytes-parent-parent` of rows 345 and 347,
  refuted at value 4 where the stored one is 6 or 14, with the one stored assumption.

Window 0 checked the sentence against the pinned JDK on the same day, by its source and by starting a JVM for each
charset of java.base and for other start values: it holds. PRF confirmed the JDK image's digest and read
`Charset.defaultCharset()` in that JDK's source, which asks only the JDK's own provider and takes UTF-8 otherwise.
pr-r reviewed the check and compared the image's own bytecode with that source. It names two limits: the checker
pins the JDK's class image only, not its native libraries, and lack of memory is not covered. The check is outside
the repository (`~/.cache/in-the-loop/reports/q74/charset-check/`) and decided nothing by itself.

**A gap in the recheck tool,** found in this count: a selector task that is refuted at another value than the
stored one had no stored case of that value, so `again.py` listed it under `nothingStoredAssumptions` and not as
differing. The ten refutations above were found by reading both records
(`esc-54f6257861de4aa69fc057253bd26ef3`). It is repaired since, see below.

### What the user decided

On 27 December, as window 0 reported their words: "Q74: yes to both. The twelve proofs of rows 339 and 347 count,
with the charset sentence noted, for this one sentence only. A refutation that a real JVM reproduced may be noted
whatever its assumptions and counterexample. List each case by name."

| Answers | Decision | Each by name |
|---|---|---|
| 12 proofs | count, with the charset sentence noted | 339: `count-fix`, `fields-fix`, `labels-fix`, `start-one-fix`, `start-one-parent`. 347: `count-fix-fix`, `count-parent-fix`, `page-fix-fix`, `positive-fix-fix`, `positive-fix-parent`, `positive-parent-fix`, `positive-parent-parent` |
| 10 refutations at another counterexample | noted: a real JVM reproduced each | 345 and 347, five each: `count-fix-parent`, `count-parent-parent`, `page-fix-parent`, `page-parent-parent` (stored at value 6 in row 345 and 14 in row 347, now at 2), `page-parent-fix` (stored at 6 and 14, now at 4) |
| 3 refutations at the same counterexample | noted, by the user's earlier rule | 339: `count-parent`, `fields-parent`, `labels-parent` (`code=20`) |
| **7 proofs** | **still open** | 345: `count-fix-fix`, `count-parent-fix`, `page-fix-fix`, `positive-fix-fix`, `positive-fix-parent`, `positive-parent-fix`, `positive-parent-parent` |

- **Row 345's seven proofs** state the same sentence as row 347's, but the user's words name rows 339 and 347
  only. Nobody extends the decision; window 0 has asked the user. Until then they are neither the stored answers
  nor noted.
- **None of the noted answers is called "the same".** Each is an answer with the stored verdict under one stated
  assumption more.
- **The tool follows the decision.** A proof of one of the twelve named tasks may state exactly this sentence
  beside its stored list and is listed under `addedAssumptions` (`ADDED` in `again.py`); any other task, sentence
  or second difference still fails the job. A refutation under another assumption is listed under
  `refutedUnderOtherAssumptions` when its saved record says a real JVM reproduced its counterexample, with the
  stored and the new counterexample named. A refuted selector task is now held against the stored refuting case
  whatever value each stopped at, which repairs the gap above.
- **Run over the saved records of the three rows, the changed tool says:** 339, five proofs with the sentence
  noted and three refutations noted. 347, seven proofs noted, five refutations noted with another counterexample
  than the stored one, four tasks with the stored list. 345, seven proofs that differ, five refutations noted,
  four tasks with the stored list. No job has run with it.

## What stays open

- **Seven proofs of row 345 wait for the user's decision** on the charset sentence
  ([what the user decided](#what-the-user-decided)). The jobs of rows 316, 339, 345 and 347 failed, so their
  reports are in the jobs' result folders under `outputs/` and not applied: 339's and 347's failed for answers
  that the user has accepted since.
- **Row 316's `rows-fix` and `rows-parent` and row 287** still have no answer on today's checker.
- **Eight rows had to run again** after the portions: 287 and 326 (the time limit), 339, 345, 347 and 316 (the
  default charset), 338 (the receipt), 370 (with the repaired tool). Seven of them have, see above; row 287 has not.
- **The repeat was written on 27 December and released by window 0:** rows 316, 326, 338 and 339 in
  `batch.json`, 345 and 347 (selector tasks) in `outside.json` and 370 (experiment statements) in `statements.json`,
  each on `8c98ae9397b0`, the commit with the tool that keeps and compares the full assumptions. Row 326 alone gets
  120 seconds for the checker where its stored answers had 30, by the user's word as window 0 reported it
  (`LIMITS` in `again.py`), and its job the time for all six tasks to use that up. No other row changes. Against
  the checker of the earlier portions (`93f934a892f7`, `ef378de5ff67`) this commit's checker differs in how it
  treats the JVM's default charset (`efbaa6ecd7`, `19bfd805cf`), which is what four of the rows stopped at, and
  the example tools keep the checker's whole search in a result (`f5a64b17bc`), which is what refused row 338's
  receipt. The declared inputs are the same two readiness operations. `again.py ready` had every one of the seven
  rows reach the checker. Row 287 is not in the repeat.
- **Only row 287's stored answers are marked** as not confirmed in their example, by the user's decision. The
  stored answers of the other tasks without an answer are unchanged and unmarked.
- **13 rows have not run at all:** 8 whose commits are in no mirror yet (285, 309, 321, 327, 328, 329, 307-1,
  307-2) and 5 that can't be prepared without a download (286-1, 287-1, 289-1, 290-1, 105)
  ([what is missing](recheck-mirrors-results.md#what-is-missing-with-its-source)).
- **The receipt schema** that refused row 338's answer was repaired outside these rounds (`f5a64b17bc`).
- VF-055 stays open until those have run and the rows above are settled.

## The report of row 197

`results/197.json` on the line was the trial job's report: the trial wrote that file after the batch's job had been
written, and the queue does not overwrite a file that a job's own commit didn't have. This revision puts row 197's
own report of portion 0 in its place (SHA-256 `4e61b914d59e710a…`, from the job's result folder). Both say the same
three verdicts. They differ in the checker's commit and the times.

## Where the counts are

Outside the repository, on this machine: `~/.cache/in-the-loop/reports/prf-4-portions.md` has a line of each of the
two for every portion, and `~/.cache/in-the-loop/reports/prf-4/` has their counts (`prf-portion-N.md`,
`pr-r-portion-N.md`) and the records of the attempts of rows 287, 338 and 339, copied from the jobs' work folders.
The jobs of portion 7 are under `verification/results/2026/12/25/`, as are those of portion 8. The jobs of M0 to
M2 are under `2026/12/23/`, beside the earlier jobs of their batch.
