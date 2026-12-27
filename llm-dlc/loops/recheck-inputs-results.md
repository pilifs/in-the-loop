# The recheck of older proofs: what a job reads, and a check before a portion

PRF and pr-r · prf-4 · 26 December 2026 · starting revision `9546c6e1804ce06b5f1c90608f228ee58dff99e2`

The first three jobs of the recheck of older proofs ([VF-055](../../verification/findings.md#vf-055-the-native-checker-chose-the-declaration-order-interface-default-accepting-a-result-the-jvm-refutes))
stopped before the checker was asked. Nothing about the proofs follows from them. This round repairs the batches:
a released row's job now names what it reads, and `again.py ready` tries a row in the job's kind of sandbox before
a portion is released. 84 of the 108 rows can run that way. [24 can't](#rows-that-cant-be-prepared), because their
preparation downloads.

No job was submitted, released or started in this round, and the checker was not asked: every run below put a
stand-in in its place. No stored answer, no example and no source of the checker changed.

## The first three jobs

Window 0 released portion 0 on 26 December: rows 197, 312 and 313 of `older-example-proofs`, on
`ffe23750de76185b22dee0ae4c3c1d71dee4c82e`. All three jobs failed within eleven seconds. None of their 11 tasks got
a verdict.

| Row | Job | What its log and records say |
|---|---|---|
| 197 | `20261223-225600-older-example-proofs-197-ed3f7f70` | three records with "the verifier did not start: no JDK 21 under /run/itl-home/.sdkman/candidates/java" |
| 312 | `20261223-225600-older-example-proofs-312-b4aa2fec` | "prepare (example-targets-runtime): revision two-first is failed, not artifacts-ready", no record written |
| 313 | `20261223-225600-older-example-proofs-313-b59148fa` | "no Bitwuzla at /run/itl-home/tools/bitwuzla/current", then the same preparation failure |

PRF and pr-r counted the three reports apart and agree: 0 verdicts the same, 11 missing, 0 changed to another
verdict, no statistics, no solver recorded. Record `esc-9bf6183f0053486bad3b53e1a9b6d3e4`.

## The cause

Since `96eb3e3921` (25 December) a step of a job on routed storage starts with an empty home folder
([the jobs guide](../../jobs/README.md#a-job-of-the-second-format)). Read in the code at the starting revision:

- `jobs/pipeline.py` gives a step `empty_effective_home` whenever the job names no readiness, and
  `jobs/sandbox.py` then sets its home to an empty `/run/itl-home`.
- `jobs/step_tools.py` binds one Java installation for `requires: java` or `javac`, the one on the runner's search
  path. That is JDK 25. `git`, `python3`, `maven` and `jvmcontract` are only looked for on the runner.
- A job that names a readiness keeps its home path, masked, with what the operation `reads` bound read-only. It
  has no network: `job_problems` refuses such a job otherwise.

The batches were written on 23 and 25 December with `requires` alone and were only tried with dry runs, which start
no step. The example tools look for the JDKs, Bitwuzla and their cache of JARs under the home folder.

## What a row reads

Found by running every row's own step in the sandbox (the check below), not by reading alone.

| Read | Who needs it |
|---|---|
| `~/.sdkman/candidates/java/21.0.13.0+9-tem` | every task of the route: the controls and the checker run on the JDK that the example names |
| `~/.sdkman/candidates/java/25.0.5.0+8-tem`, also as `current` | `build.py` compiles with it (`JAVA_HOME`), and the scripts beside the route call `javac` from the search path |
| `~/tools/bitwuzla` | the 128 tasks of rows 310 and 313 to 331 whose stored answers came from Bitwuzla, and example 308's script |
| `~/.cache/in-the-loop/targets` | the JARs of the published examples and of the rows beside the route, each named by its SHA-256 |
| `~/.cache/in-the-loop/spring-java-data/artifacts` | the experiment scripts of 370, 371 and 373 (11 JARs) |
| the runner's own variables | two experiment scripts read `VERIFY_SOURCE_COMMIT`, and the scripts beside the route find `jvmcontract` on the search path |

No row needed Maven or another JDK: the rows that build an upstream project with Maven take the captured build of
their example, and got as far as the checker without it.

## What a job declares now

[`inputs.json`](../../verification/experiments/older-proofs-again/inputs.json) holds one readiness operation with
these reads, the two JDKs, Bitwuzla and the eleven JARs each by its digest. Its request is
`verification/readiness/924fe52937903b94110b18174b0e8ea2b04af9bdacecccc8584bf316fc959a57.json`. Its own task only
confirms that the files are there, so its resolution fetches and builds nothing.

A row that gets a revision (`again.py manifest CREATED REVISION ROWS`, and the four other batches alike) now also
gets `needs` with that readiness, `environment.network: none` and `JAVA_HOME` for JDK 25, as November's jobs had it.
A row that is not released keeps its work, so it gets no new job. The two jobs of VF-002 (`again.py single`) get the
same three words. They were jobs of the first format, which can't name a readiness, so `single` writes them in the
second format, with their capabilities as labels and their outputs still not required.

Only an example that pins JARs gets the step below. Example 307 compiles a slice of a commit, its scripts take no
folder of JARs, and its steps stay as they were.

A released row beside the route gets one more thing. Its scripts download their pinned JARs unless a folder has them
by name, so its first step lays them there from the cache (`again.py jars NNN FOLDER`), and each script takes them
with `--jars` and checks every hash as before. That step exists only from this round's revision on.

## Rows that can't be prepared

A job with declared inputs has no network, and a job with the network has an empty home. So a row whose preparation
downloads can't run under today's rules, whatever its job says. `inputs.json` lists the 24 under `fetch` with the
reason. Their jobs stay as they were written: **they would stop as the first three did, so they are in no portion.**

In `older-example-proofs`, 18 rows that hold 107 of the batch's 299 tasks, 94 of which stop. The example tools fetch the pinned commit
from github.com each time, to compile a slice of it or to build a constructed mutant:

| Row | Tasks that stop | Fetches from |
|---|---|---|
| 105 | 3 of 3 | `github.com/apache/commons-numbers` |
| 285 | 1 of 4 | `github.com/spring-projects/spring-boot` |
| 309 | 4 of 4 | `github.com/apache/commons-math` |
| 310 | 7 of 7 | `github.com/ThreeTen/threetenbp` |
| 311 | 5 of 5 | `github.com/apache/commons-lang` |
| 313 | 4 of 4 | `github.com/apache/commons-lang` |
| 315 | 6 of 6 | `github.com/ThreeTen/threeten-extra` |
| 316 | 6 of 6 | `github.com/apache/commons-csv` |
| 319 | 8 of 8 | `github.com/google/guava` |
| 320 | 6 of 6 | `github.com/apache/commons-collections` |
| 321 | 8 of 8 | `github.com/jfree/jfreechart` |
| 326 | 6 of 6 | `github.com/apache/commons-lang` |
| 327 | 10 of 10 | `github.com/JodaOrg/joda-time` |
| 328 | 6 of 6 | `github.com/apache/commons-math` |
| 329 | 4 of 4 | `github.com/apache/commons-geometry` |
| 335 | 2 of 4 | `github.com/google/guava` |
| 336 | 4 of 8 | `github.com/google/guava` |
| 346 | 4 of 8 | `github.com/google/guava` |

In `older-answers-beside-the-route`, 6 of 11 rows:

| Row | Why |
|---|---|
| 286-1, 287-1, 289-1, 290-1 | the step for the constructed mutant downloads a sources JAR from Maven Central, which the cache lacks. The other steps of these rows reach the checker |
| 307-1, 307-2 | the script fetches a pinned commit from `github.com/spring-projects/spring-security` |

Two ways would make them run. Neither is built, and both are a decision about the product:

1. **Let the example tools take a pinned commit from a local mirror.** `~/.cache/in-the-loop/git-mirrors` has
   mirrors of most of these projects from the setup work. A commit ID names its content, so the bytes would be the
   same. It changes where the tools say a revision came from, and whether every commit is in a mirror is unchecked.
   The four sources JARs would be fetched once by a readiness with pinned inputs.
2. **Let a job have declared inputs and the network.** That is a change to the queue's rule for a job with a
   readiness.

## The check before a portion

`again.py ready BATCH REVISION ROWS` runs each named row's own steps as the runner would run its job:

- in `jobs/sandbox.py`'s sandbox for a job with a readiness: no network, an empty home, and read-only what the
  operation reads;
- with the runner's variables and the job's own;
- on the checkout, with what the steps write there thrown away;
- with a stand-in at `$JVMCONTRACT` that writes down each call and exits 97. **The checker is never asked.**

A row is ready when every task's work got as far as a call of the checker with a JDK at `JAVA_HOME`, with
Bitwuzla's library where the call names Bitwuzla, and with the claim, the revisions and the bytes that its stored
answer names. A row without tasks of its own is ready when every step that asks the checker reached it. The command
exits 1 unless every named row is ready, and prints the reason of each that isn't.

Run over all 108 rows on 26 December, a row at a time under the limits of a probe, about nine minutes in all:

| Batch | Rows | Ready | Not ready |
|---|---|---|---|
| `older-example-proofs` | 48 | 30, with 192 tasks, every one on its stored bytes | 18 |
| `older-answers-beside-the-route` | 11 | 5 | 6 |
| `older-layout-answers` | 30 | 30 | 0 |
| `older-answers-outside-receipts` | 12 | 12 | 0 |
| `older-experiment-statements` | 7 | 7 | 0 |
| the two jobs of VF-002 (147, 148) | 2 | 2 | 0 |

With `--listed` the command also tries a row that `inputs.json` lists, to see whether its reason still holds. The
24 were found that way.

What it can't show:

- **What a step needs after its first call of the checker.** The stand-in ends that call. A selector job or an
  experiment script may call the checker many times and prepare something in between.
- **The runner's own search path and variables.** The check uses those of the session that runs it.
- **The files of the revision.** A job reads the files of its revision, and the check reads the checkout. It names
  the files that differ between the two among those a row may read. Here none did.
- **That the queue hands the readiness over.** The digests were computed with `jobs/readiness.py digest` and the
  operation passes `readiness.problems`, but no resolution job has run. One real job can show it:
  [the trial](#one-real-job).

## Each test under a planted fault

The four new tests of `test_again.py` and one extended test, each run under `lib/tools/experiment.py` with one
fault planted in the loaded module:

| Planted fault | Test | Noticed |
|---|---|---|
| none | all | passes |
| a released row declares nothing, as before the repair | `test_a_released_row_declares_what_it_reads_and_a_row_that_must_fetch_stays_as_it_was_written` | yes |
| the check's sandbox shows folders of the home | `test_a_row_is_ready_only_if_its_step_reaches_the_checker_on_what_its_job_declares` | yes |
| the check calls a row ready without a call of the checker | the same | yes |
| a released row beside the route keeps its downloading steps | `test_a_job_runs_again_only_for_the_answers_that_still_rest_on_it` | yes |

The sandbox test uses a made-up checkout and steps of one shell line each. Nothing in it reads an example.

## The revision of the recheck

The recheck needs a new revision: **the commit on the line that has this round's change.** Five rows beside the
route call `again.py jars`, which `ffe23750de76` doesn't have. The other 79 ready rows would run on `ffe23750de76`
too, since `again.py run` and the example tools are unchanged, but one revision for all rows keeps one checker.

- The checker is the same in both as long as `git diff --stat ffe23750de76 REVISION -- lib/src lib/Cargo.toml
  lib/Cargo.lock lib/build.rs examples/tools lib/benchmark` prints nothing. On `fda46da0369d`, the head of `develop` on 26 December, it printed nothing.
- No stored answer changes: the repair touches no receipt, no example and no file that `again.py run` compares.
  The check found each of the 192 route tasks of the ready rows on the claim and the bytes of its stored answer.
- Rows 197 and 312 get a third job each. Row 313 keeps its failed job.

## One real job

Only a real job shows that the runner lays the readiness and that a task then gets a verdict. The smallest is row
197: three tasks, five minutes estimated, no Bitwuzla. It is prepared as one job of its own that is no row of a
batch, on `ffe23750de76`, with the readiness and a first step that prints what the step finds. Its dry run is
accepted. The queue adds the resolution of the readiness, which only looks for the files. The user releases it.

## What ran, and what didn't

- **Ran:** the quick tests that the change reaches and the replays, on the round's head (the handoff names the
  run), the check over all 108 rows and the two single jobs, and the planted faults above.
- **Not run:** no job, no resolution, no checker run, no slow test and no proof-tier test.
