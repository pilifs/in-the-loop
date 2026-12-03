# Make setup remember, build callers from what setup resolved, and keep held work from holding a run: results

The brief is [`in-the-loop-run-lessons-fast-follow-brief.md`](in-the-loop-run-lessons-fast-follow-brief.md). One agent worked on it on 2026-12-03 in the workspace `in-the-loop-foundation-domain-streams`, from `develop` at `df91ac0f` (after entry 47, `verification-intake-fast-follow-10`, had landed), as queue entry 48 in the session the queue had carried across the three briefs before it. Commits are named by jj change id.

## Stopping point

The work is done when all of this holds, and each line can be checked from this page:

- each of the brief's six sections is something the product does itself and records where the next run reads it, with the cheapest test that fails on the code before (*What was built* names them), tagged in `lib/tests/costs.json`;
- each replay of the brief's *Acceptance* ran as a job, and this page has its receipt or result, or the first blocker of a replay that failed for a reason the brief does not cover (*The replays*);
- VF-097 says for items 15, 17, 19 and 20 what was fixed, with its commit and replay, and for items 16 and 18 what each would take; `ARCHITECTURE.md`, `llm-dlc/specification.md`, `llm-dlc/operating-notes.md`, `jobs/README.md` and the `/run-setup` skill say the same as the code;
- the handoff list names every entry of runs 44 and 47 with its landed report or its next step (*The queue at handoff*).

**Where it stands.** The first three lines hold except for the replays still out, named under *The replays*: the four real builds are ready with nothing set by hand and their jobs passed, and three jobs had not returned when this page was last written (the stand-in replays, Caffeine's caller observation, and Tika's caller replay, which waits for its own small setup). The fourth line holds. The work is not at its stopping point until those three jobs are read and this page says what they showed.

Not part of this work, and so no reason to continue it: VF-097 items 16 and 18 (design decisions for the user; *For the user* says what each would take), VF-100's redaction policy changes, VF-101's remaining small items, reusing segments between a session's snapshots, the monitor checker's signature support, removing or resuming anything on the queue, and restarting the watcher's runner.

## What was built

### 1. Setup that remembers (`xpopzosy`)

| Before | Now | Test |
|---|---|---|
| A setting that readied a task stayed in the one case's request (Caffeine's `-Plint=false -x downloadCaffeine` as J14; Spring Boot's `-x :buildSrc:test`; Micronaut's six symlinks for its project names) | `jobs/profiles/` holds them: Caffeine's profile gains the file its `downloadCaffeine` fetches and keeps the flags as that file's recorded alternative; Spring Boot and Micronaut Core have profiles (buildSrc's own tests left out; projects named `:micronaut-FOLDER` by a new setting `gradleProject`; Spock specifications found by a layout with `names`) | `jobs/test_template.py`: the three profiles are read and validated, and a case expanded from each carries its settings with nothing in the case's `set` |
| Nothing said that a case-level setting was missing from a profile | `python3 jobs/setup.py record` flags every case-level `set` no profile holds, in the record (`unprofiled`), on its page (*Not yet in a build profile*) and on its output, until the profile holds it | `jobs/test_template.py`: a stand-in setup with such a setting is flagged, and no longer once the profile has it |
| A profile could not say what a task needs to run; Micronaut's resolution was given 16 GiB by hand after failing at the default | A profile's `resources` may state `cpus`, `memory`, `duration` and a `memoryLimit` with its reason; the resolution job and the task's own job take it, and `record` flags a resolution given more memory than its task states | `jobs/test_template.py` |
| A build task that downloads by itself (Caffeine's `downloadCaffeine`, from the build's own JVM) could not be served by a door, so the task was left out | A profile states such a file (`prepared`: the address the task opens, where it is fetched, where the pinned tree states its version). `expand` makes it a tool of the request, pinned by its publisher's checksum and fetched by a resolution from an allowed source. The step lays it at the stated paths or serves it on loopback: it gives every JVM of the build an agent whose https handler answers that one address from the pinned bytes and leaves every other address to the JDK's own handler. The task runs as the build has it; leaving it out is the recorded alternative (`withoutPrepared`) | `jobs/test_case_task.py`: on a real JVM a hard-coded https address is answered from loopback with the pinned bytes and another address reaches the JDK's handler; a whole Gradle step on a stand-in launcher is answered and records how often the build asked |

### 2. Callers from what setup resolved (`xpopzosy`)

| Before | Now | Test |
|---|---|---|
| Setup kept the changed module's jar alone; a caller's class path was a list written by hand (Tika #3543: six observations threw `NoClassDefFoundError` for a jar the sealed bundle held; Caffeine #2010 lacked its sibling core jar) | A case whose brief names a runtime observation says `"runtime": true` (or the modules). The step asks the build for each module's resolved runtime class path, keeps the sibling modules' jars at the same pin, and records the scope in its inventory; the readiness receipt repeats it. `python3 jobs/classpath.py write RECEIPT --module M` writes the class path from the receipt, and `lay` lays each entry held to its digest. A jar beside the receipt's scope is a declared exception (`--replace`, `--without`, `--extra`, each with `--why`) and must be a file of the receipt's bundle. The Proof Workflow's worker reads the same: a deployment of `runtime.json` names a module in place of two lists | `jobs/test_classpath.py` (6), `llm-dlc/tools/test_project_classpath.py` (2), `jobs/test_case_task.py` (the Gradle step records its runtime scope and keeps its sibling's jar) |
| A module the landing changed by a packed resource alone was no changed module (Tika #3543's tika-core, by its MIME registry): its jar was not kept and its scope not recorded. Found by the first replay (`wokmvkuz`) | A file under `src/main/resources` makes its module a changed one, for the jars kept and the runtime scopes recorded | `jobs/test_case_task.py` |
| A build's runtime scope leaves out what it expects its host to bring (`provided`, `compileOnly`): Tika's parser modules take tika-core that way, so their scope alone has no Tika class to call. Found by the first replay (`wokmvkuz`) | `classpath.py write` takes `--module` more than once (`"modules"` in a deployment): each module's own jar and scope in turn, from the one receipt, nothing twice | `jobs/test_classpath.py` |
| A step that changed met the receipt of the step before, ready, and nothing ran (`wokmvkuz`) | The digest of the step's code is part of what a template case's operation describes; a request that is not expanded again keeps its operations | `jobs/test_template.py` |
| A resolution could run another spec under an operation's name (Micronaut #14581's first resolution) | The step holds the spec it reads to the digest its operation describes (`ITL_READINESS_KEY`): a resolution stops, a job on a bundle records it | `jobs/test_case_task.py` |

### 3. Held work (`kkrppllz`)

| Before | Now | Test |
|---|---|---|
| A job naming a word the runner's line did not know stayed `queued` with no reason (item 17) | A job states the format level it needs (`jobs/schema/job-format.json`). One above the level the runner's code reads is `held`: `view` and `status` name both levels, the words and whose code it is; a job waiting for a held one is held; a runner elsewhere that refused a job is quoted | `jobs/test_view.py` `HeldWork` |
| `resubmit` could not drop a field | `resubmit ID --drop FIELD` asks for the same work without the word (what a job is cannot be dropped) | the same test |
| `wait --batch` stayed open to its timeout over jobs that would never start | It returns with exit 5, `held`, as soon as every row left is held, and names what each waits for; rows that will not start (blocked, unschedulable, invalid) are printed with their reasons | the same test: a batch with a withheld job and a job of a newer format returns at once with both reasons |
| `unhang` knew wait loops around `pgrep` only | It recognizes a `pipeline.py wait --batch` among a run's processes whose batch the pipeline of the run's folder says is held, names the rows and ends it | `llm-dlc/tools/test_single_run.py` `HungWaits` (two new tests) |
| Item 19: `settled: 1 finished`, and the next command found no output | Reproduced: the job had finished in the watcher's workspace and was not collected. Such a row is not settled; the wait names it at its timeout. A stale batch map is read through `supersededBy` | `HeldWork`: on the code before, `batch replays: settled: 1 finished` |
| A job waiting for a readiness read "has not finished" while its resolver's failed result was on another head | The status of a result recorded on another head is read for a prerequisite: the job is blocked, with the receipt's reason | `HeldWork` |

### 4. The runner's line (`kkrppllz`)

| Before | Now | Test |
|---|---|---|
| Nothing said which code the runner ran | `STATE/runner.json`, the runner's first line of output and each result's `runner.code`: the digest of the pipeline's files, the checkout's commit, the format level; `pipeline.py format` | `jobs/test_view.py` `ARunnersCode` |
| The runner went on running the line before a landing | It hands over to its checkout's landed code when the files changed, were the same at two looks, nothing is running and the code on disk starts; it admits nothing new while a handover is pending, and logs each in `STATE/runner-handovers.jsonl`. Code that does not start is not handed over to | the same test: a stand-in runner on an older line holds a job of level 3, names the mismatch, hands over after the landing in the same process and runs the job; a broken landing is refused |
| A new word in a job's schema had no level | A test holds every word of both job schemas to the level list | `ARunnersCode` |

### 5. The queue around the Proof Workflow (`kkrppllz`)

| Before | Now | Test |
|---|---|---|
| An entry whose review a run had already published would start a generation run | Before `next` dispatches, in either queue mode and held or not, an entry that has not started and whose `review.json` is on the watcher's landed line in state `reported` for the same canonical pull request, parent, landed commit and assessment key is settled as reported: it keeps its batch position, files and submission, nothing is charged, no session starts. A review only in a run's workspace settles nothing | `llm-dlc/tools/test_brief_queue.py`: `AReportedReview`, `Reconciling`, and the replays `TheReplayOneAfterTheOther` and `TheReplayOnTheAssemblyLine` on a real throwaway jj repository |
| No list of what is reported and what is open | `brief_queue.py reconcile [--dry-run] [--json]`: every entry by name, pull request and assessment, with its landed report or next step; the dry run takes no lock and writes nothing | `Reconciling` |
| A `prove` from inside a run left entries the queue would generate while the run did the work | The run is recorded on its entries (`generatorRun`); the queue starts nothing for them while the run has not landed, and after it they are settled by their landed reviews or ordinary entries again | `TheGeneratorRun`, `AProveFromInsideARun` |
| `next` recorded its handover commit into a conflicted merge | `next` refuses, exit 1, on a line with an unresolved conflict, naming the files; a step of its own that leaves a conflict is not followed by the commit | `AConflictedLine`, `AConflictedAssemblyLine`, `ALandingThatLeavesAConflict` |

### 6. Long-continued sessions (`kkrppllz`)

| Before | Now | Test |
|---|---|---|
| A session continued across briefs compacted itself mid-cycle (585,691 tokens, nothing committed since the cycle began) | A domain start that continues a session measures its context from the usage counts of its log. At or over `handoverCompactAt` (450k), `handover=compact` (the default) compacts it before the run's first text (`single_run.py start --compact-first`), `handover=new` starts a new session and says why, `handover=off` measures nothing | `test_brief_queue.py` `TheHandoverOfASession`; `test_single_run.py`: with a stand-in client the calls are the compaction, then the first text |

Sections 5 and 6 were written by a subagent of this session from a brief of their own and reviewed here before they were committed; the pipeline's diff of sections 3 and 4 was read by an independent reviewer. The reviewer confirmed seven defects by reading the code, all fixed before the commit: a handover that an error or a stop could turn into the runner's end and that took whatever was on disk for landed code; jobs with `resources.disk` read as held under today's runner, which reads them; a moment at a runner's start in which a view found it with no record; jobs still held after their line had landed; a truncated lock at the handover; and a scoped job refused at resubmission for the `format` word alone.

## The replays

### Real builds (the setup `verification/setups/run-lessons-replays`, `rlvqsson` and `ttkrnuxs`)

Four cases, each with its source, its two pins and the task template, and what only a case can say (which jars to keep; for Caffeine and Tika, that the runtime closure is kept). No case has a `set`, a JDK, a tool or a task of its own. Receipts are named by the first characters of their key; they are in the runner's store and come to this line with the watcher's results.

| Case | Before | After | What decided it |
|---|---|---|---|
| Caffeine #2010 | `bc860d0932bb` withheld (`downloadCaffeine`: unknown host); then `24eb54c71d47` ready with `-Plint=false -x downloadCaffeine` in the case (47's J14); #1982's replay withheld at `d30bd2ea0545` | `ef2123d5ad53` ready, `tests-run`, one round, 206 tests executed; job `...caffeine-2010-landed-c37bd677` passed in 9m02s, 6.8 GiB at its peak | The profile's prepared file: `caffeine-3.2.4.jar`, pinned by its publisher's sha256 at `repo.maven.apache.org`, answered on loopback. With Error Prone on, `:caffeine:downloadCaffeine` and `:jcache:downloadCaffeine` ran at both pins, in the fetch run and in the proof with no network: "the build asked for https://repo1.maven.org/... 2 time(s), and was answered with the pinned file". The alternative setting was "not applied (the step is given the prepared file)" |
| Spring Boot #52368 | `e3f6720513d7` withheld (52 of buildSrc's own 297 tests failed offline); ready only with `-x :buildSrc:test` in the case | `7bcaf9135cdc` ready, `builds`, one round; job `...spring-boot-52368-la-97d27d94` passed in 6m45s | The profile's `skip-buildsrc-tests` and its repositories |
| Micronaut Core #14581 | `80453884ec0a` withheld ("project inject-java not found"); `cace8dac3e38` ready with six symlinks in the case, test classes named by hand and a 16G cap given to the resolution | `69df2a0db8d3` ready, `tests-run`, one round; job `...micronaut-core-14581-440390fc` passed in 14m34s, 10.4 GiB at its peak | The profile: `gradleProject` (`:micronaut-FOLDER`), the Spock layout, which found the two landed specifications by itself, and 12G with a 16G cap |
| Tika #3543 | `d9ee518881df` ready from a task script written by hand | `470f5f21582e` ready, `tests-run`, one round; job `...tika-3543-landed-tes-d6a960c2` passed in 4m44s, 3.8 GiB at its peak | The template, with the runtime scopes of the two changed parser modules from Maven (34 and 8 entries). It also showed the two gaps of section 2's last rows |

The [setup record](../../verification/setups/run-lessons-replays/setup-record.md) says the same: four asked, four ready, none withheld, no judgment call, and no setting flagged as missing from a profile. It repeats what the step decided: the prepared file answered twice a side, the alternative setting not applied, the runtime closures kept.

### Callers

- **Caffeine #2010's two runtime configurations** are two documents written from the one receipt `ef2123d5ad53`, in `verification/setups/run-lessons-replays/classpaths/`: the build's own runtime scope of `jcache` (its sibling core at the same pin, 12 entries a side, no exception) and the same scope with the sibling replaced by the released core 3.2.4, a file of the bundle, as one declared exception with its reason. On 2026-12-03 both were lists written by hand, and setup was asked again mid-run for the sibling's jar. Job `20261203-162435-run-lessons-replay-caffeine-2010-s-calle-6e3789af73ff` builds both sides again on that bundle and runs the two reviews' callers as they are on class paths laid from the documents. Its result was not back when this was written.
- **Tika #3543's observation** needs tika-core, which the first receipt did not hold (above). A second, small setup, `verification/setups/run-lessons-replays-callers`, expands the case with the changed step. Its pin job passed, and its task waits for the resolution of the new operation `0903d737ca8c` (job `20261203-200000-run-lessons-replays-tika-3543-landed-tes-635e48db`); the class path of tika-core and the two parser modules from that one receipt, and the job that runs the review's caller on it, follow.

### Stand-ins

Job `20261203-161544-run-lessons-replays-on-stand-ins-a-setti-47ee3d597169`, seven steps, each promising its tests: a setting no profile holds flagged by `setup.py record`; a wait on a batch of a withheld job and a job of a word its runner does not read, returning at once with both reasons, and item 19 reproduced; `unhang` on a stuck batch wait; a stand-in runner on an older line naming the mismatch and handing over after a landing; a `prove` from a run's workspace and `next` on a conflicted line; the queue reconciliation replay in both queue modes, free and held; a session compacted before its first text. Its result was not back when this was written.

## The queue at handoff

Read with `python3 llm-dlc/tools/brief_queue.py reconcile --dry-run --json` from this workspace on 2026-12-03, against the watcher's queue and its landed line at `0376cb0fd49b`. The dry run takes no lock and wrote nothing. The queue held 30 Proof Workflow entries: 14 done, 15 that the rule settles, 1 open.

**Entries of run 44 (`in-the-loop-pr-intake-routing`), added 2026-12-02 20:47Z to 2026-12-03 02:16Z**

| Entry | Pull request | Assessment | Queue state | Landed report, and its primary outcome | Next step |
|---|---|---|---|---|---|
| `pr-tika-3543-5accb438a674` | apache/tika#3543 | original | queued, never started | [`review.json`](../../verification/projects/apache/tika/3543/339693b6cf22ddcc868294d0f597b946c967b67c-5992a150a7fe4f7ee7c04420c70fa4d379095799/review.json): covered | settled as reported by the watcher's next `next` (or `reconcile`) on a line with this work; no run starts |
| `pr-kafka-24444-53b8f4931f9e` | apache/kafka#24444 | routing-1 | done (pinned-source) | [`review.json`](../../verification/projects/apache/kafka/24444/a6615d4a795f1e5c4525bce20c871e9e86a17c88-fdad93e630bf00062b36bbee5c6f94d87eac15e4/assessments/routing-1/review.json): source scope established | none |
| `pr-lucene-16982-e17f15aeb670` | apache/lucene#16982 | routing-1 | done (pinned-source) | [`review.json`](../../verification/projects/apache/lucene/16982/a20960887bdb3fd760e04e7d60da5ce18251ae9a-99cbcf1294cda8651e4eb3ebf611a3a9bdaa0eb6/assessments/routing-1/review.json): source scope established | none |
| `pr-guava-8922-2aa36d89b1c1` | google/guava#8922 | routing-1 | done (reviewed-evidence) | [`review.json`](../../verification/projects/google/guava/8922/616f95b51edc6814c33d2d9e465049bd605f9327-369c3f82fa110b7bd70470bfc495dab005d05ce8/assessments/routing-1/review.json): established | none |
| `pr-kafka-24425-e4bbcbe228b0` | apache/kafka#24425 | routing-1 | done (reviewed-evidence) | [`review.json`](../../verification/projects/apache/kafka/24425/9c86d95c9cb64e0da63f5b6298ea841b0e15ee6f-23d53d245fbabf46a820258f6c0245e5a047c08d/assessments/routing-1/review.json): open | none |
| `pr-guava-8882-fc70bf76a546` | google/guava#8882 | routing-1 | done (reviewed-evidence) | [`review.json`](../../verification/projects/google/guava/8882/9d7e29c251d8ad9ae0401a5b21f795409661c99c-616f95b51edc6814c33d2d9e465049bd605f9327/assessments/routing-1/review.json): established | none |
| `pr-guava-8921-f690cc530249` | google/guava#8921 | routing-1 | done (reviewed-evidence) | [`review.json`](../../verification/projects/google/guava/8921/0934bda08fa75a2d3bfb30ba721904b436dd82d3-9d7e29c251d8ad9ae0401a5b21f795409661c99c/assessments/routing-1/review.json): established | none |
| `pr-guava-8919-d69570877cc7` | google/guava#8919 | routing-1 | done (reviewed-evidence) | [`review.json`](../../verification/projects/google/guava/8919/16a9447acdc549fd23866bb1af2d2077f03c7e7b-0934bda08fa75a2d3bfb30ba721904b436dd82d3/assessments/routing-1/review.json): established | none |
| `pr-guava-8920-32424dacb977` | google/guava#8920 | routing-1 | done (reviewed-evidence) | [`review.json`](../../verification/projects/google/guava/8920/cdb3863e02e9e728848727b3c132f94f8c22cd26-16a9447acdc549fd23866bb1af2d2077f03c7e7b/assessments/routing-1/review.json): established | none |
| `pr-kafka-24438-dc6f43f0165a` | apache/kafka#24438 | routing-1 | done (reviewed-evidence) | [`review.json`](../../verification/projects/apache/kafka/24438/b96f096fb2a355c57f1cb978b357f2e1f917d48e-9c86d95c9cb64e0da63f5b6298ea841b0e15ee6f/assessments/routing-1/review.json): established | none |
| `pr-kafka-24440-ecb10a7c66f2` | apache/kafka#24440 | routing-1 | done (reviewed-evidence) | [`review.json`](../../verification/projects/apache/kafka/24440/8cdab7aace97151927a14ad99899979bf418cb02-b96f096fb2a355c57f1cb978b357f2e1f917d48e/assessments/routing-1/review.json): established | none |
| `pr-tika-3543-848d974e547f` | apache/tika#3543 | packaging-1 | done (reviewed-evidence) | [`review.json`](../../verification/projects/apache/tika/3543/339693b6cf22ddcc868294d0f597b946c967b67c-5992a150a7fe4f7ee7c04420c70fa4d379095799/assessments/packaging-1/review.json): established | none |
| `pr-tika-3543-51f1643fc7a5` | apache/tika#3543 | parser-1 | queued, never started | [`review.json`](../../verification/projects/apache/tika/3543/339693b6cf22ddcc868294d0f597b946c967b67c-5992a150a7fe4f7ee7c04420c70fa4d379095799/assessments/parser-1/review.json): covered | settled as reported by the watcher's next `next` (or `reconcile`) on a line with this work; no run starts |
| `pr-guava-8921-e75e21793464` | google/guava#8921 | cold-start-1 | done (reviewed-evidence) | [`review.json`](../../verification/projects/google/guava/8921/0934bda08fa75a2d3bfb30ba721904b436dd82d3-9d7e29c251d8ad9ae0401a5b21f795409661c99c/assessments/cold-start-1/review.json): established | none |
| `pr-kafka-24425-525396fa8e20` | apache/kafka#24425 | protocol-1 | done (reviewed-evidence) | [`review.json`](../../verification/projects/apache/kafka/24425/9c86d95c9cb64e0da63f5b6298ea841b0e15ee6f-23d53d245fbabf46a820258f6c0245e5a047c08d/assessments/protocol-1/review.json): open | none |
| `pr-lucene-16982-da3f03d2e39e` | apache/lucene#16982 | cursor-audit-1 | queued, never started | [`review.json`](../../verification/projects/apache/lucene/16982/a20960887bdb3fd760e04e7d60da5ce18251ae9a-99cbcf1294cda8651e4eb3ebf611a3a9bdaa0eb6/assessments/cursor-audit-1/review.json): covered | settled as reported by the watcher's next `next` (or `reconcile`) on a line with this work; no run starts |

**Entries of run 47 (`verification-intake-fast-follow-10`), added 2026-12-03 11:41Z to 12:49Z**

| Entry | Pull request | Assessment | Queue state | Landed report, and its primary outcome | Next step |
|---|---|---|---|---|---|
| `pr-commons-codec-455-a0ba8fa70b89` | apache/commons-codec#455 | original | queued, never started | [`review.json`](../../verification/projects/apache/commons-codec/455/7ab7a26bde60a0de8ab8b67a51844247ad321fed-1b087286f8b755a8c9776670d424f693b2e21e4e/review.json): refuted | settled as reported by the watcher's next `next` (or `reconcile`) on a line with this work; no run starts |
| `pr-tika-3473-d25f40fbe149` | apache/tika#3473 | original | queued, never started | [`review.json`](../../verification/projects/apache/tika/3473/716b9b6832296cf608b9b777c5d1e0b89811b8e4-2c68426fc910d6461de6f8b31621a060b5165ec6/review.json): covered | settled as reported by the watcher's next `next` (or `reconcile`) on a line with this work; no run starts |
| `pr-spring-boot-52368-b70dba0fcb3c` | spring-projects/spring-boot#52368 | original | queued, never started | [`review.json`](../../verification/projects/spring-projects/spring-boot/52368/215ec656c80b8d24852b9b9489226d2bc205b0f3-b4e4837b73228444f6437f50349ea873c1d80b92/review.json): covered | settled as reported by the watcher's next `next` (or `reconcile`) on a line with this work; no run starts |
| `pr-micronaut-core-14581-43bc1b9c2e6a` | micronaut-projects/micronaut-core#14581 | original | queued, never started | [`review.json`](../../verification/projects/micronaut-projects/micronaut-core/14581/e63b92c178b05bc16a590bf53d94937ab1c5e91b-d9ef39aeed1a3c93a04a664b705a77eaedc52057/review.json): open | settled as reported by the watcher's next `next` (or `reconcile`) on a line with this work; no run starts |
| `pr-junit-framework-6322-a1b8e1f265ba` | junit-team/junit-framework#6322 | original | queued, never started | [`review.json`](../../verification/projects/junit-team/junit-framework/6322/06d45ac333d451c5e1f7a98dd5005b7224513684-17486fc9e497c5781e90201faa33229f1416623f/review.json): covered | settled as reported by the watcher's next `next` (or `reconcile`) on a line with this work; no run starts |
| `pr-junit-framework-6307-9d98b7524908` | junit-team/junit-framework#6307 | original | queued, never started | none on the landed line | generation, when the queue reaches it; see below |
| `pr-netty-17610-d3625d5e91c4` | netty/netty#17610 | original | queued, never started | [`review.json`](../../verification/projects/netty/netty/17610/45042366d326714decc35516aa458d0da57ec8a3-751a5edc226a9cc40eff7a8a550d42ae0463f75c/review.json): open | settled as reported by the watcher's next `next` (or `reconcile`) on a line with this work; no run starts |
| `pr-caffeine-2010-16dfa3c6ce6a` | ben-manes/caffeine#2010 | original | queued, never started | [`review.json`](../../verification/projects/ben-manes/caffeine/2010/b26eb4a6d9453cd8075ca64e2d5ac69fbc268503-e3fad04bc635340ffc00b328449e88a0c6bdaa4b/review.json): covered | settled as reported by the watcher's next `next` (or `reconcile`) on a line with this work; no run starts |
| `pr-gson-3157-2aea7b47481c` | google/gson#3157 | original | queued, never started | [`review.json`](../../verification/projects/google/gson/3157/3c13aec04fa0400f9e660ebf344ea5aa925dc3c0-7047a257a22cf79eef580538184c0cff6bb6975f/review.json): covered | settled as reported by the watcher's next `next` (or `reconcile`) on a line with this work; no run starts |
| `pr-logging-log4j2-4260-5c3f90cc9ac1` | apache/logging-log4j2#4260 | original | queued, never started | [`review.json`](../../verification/projects/apache/logging-log4j2/4260/d1f6587018dbd8af2fd257af25aafdd98005cbf2-c23805af3a14c5cadd95f71353c6b2c074260261/review.json): covered | settled as reported by the watcher's next `next` (or `reconcile`) on a line with this work; no run starts |
| `pr-junit-framework-6307-459a8d5dfe68` | junit-team/junit-framework#6307 | documentation-1 | done (pinned-source) | [`review.json`](../../verification/projects/junit-team/junit-framework/6307/17486fc9e497c5781e90201faa33229f1416623f-81a6168f6687b9801f520953450afdaadfe23dd1/assessments/documentation-1/review.json): source scope established | none |
| `pr-caffeine-2010-319f128df3cc` | ben-manes/caffeine#2010 | original-core-1 | queued, never started | [`review.json`](../../verification/projects/ben-manes/caffeine/2010/b26eb4a6d9453cd8075ca64e2d5ac69fbc268503-e3fad04bc635340ffc00b328449e88a0c6bdaa4b/assessments/original-core-1/review.json): covered | settled as reported by the watcher's next `next` (or `reconcile`) on a line with this work; no run starts |
| `pr-micronaut-core-14581-100bd978158b` | micronaut-projects/micronaut-core#14581 | processor-path-1 | queued, never started | [`review.json`](../../verification/projects/micronaut-projects/micronaut-core/14581/e63b92c178b05bc16a590bf53d94937ab1c5e91b-d9ef39aeed1a3c93a04a664b705a77eaedc52057/assessments/processor-path-1/review.json): partial | settled as reported by the watcher's next `next` (or `reconcile`) on a line with this work; no run starts |
| `pr-commons-codec-455-7d07005e9923` | apache/commons-codec#455 | strict-hex-1 | queued, never started | [`review.json`](../../verification/projects/apache/commons-codec/455/7ab7a26bde60a0de8ab8b67a51844247ad321fed-1b087286f8b755a8c9776670d424f693b2e21e4e/assessments/strict-hex-1/review.json): refuted | settled as reported by the watcher's next `next` (or `reconcile`) on a line with this work; no run starts |

- **The rule settles run 44's three entries** (`pr-tika-3543-5accb438a674`, `pr-tika-3543-51f1643fc7a5`, `pr-lucene-16982-da3f03d2e39e`): each has a `review.json` on the landed line in state `reported` for its own pull request, both revisions and its own assessment key (none, `parser-1`, `cursor-audit-1`). Nothing has to be removed by hand for them. They are settled, as `done` with `disposition: reported`, when the watcher next runs `next` on a line that has this work; until this run lands, the queue's code is the old one and would still generate them if it reached them.
- **Run 47's reassessments are matched against their own reports**, not the originals': `pr-caffeine-2010-319f128df3cc` against `assessments/original-core-1/review.json` (covered), `pr-micronaut-core-14581-100bd978158b` against `assessments/processor-path-1/review.json` (partial), `pr-commons-codec-455-7d07005e9923` against `assessments/strict-hex-1/review.json` (refuted). The three originals of the same pull requests are settled by the reviews at their folders' roots (covered, open, refuted).
- **JUnit #6307.** Its `documentation-1` entry (`pr-junit-framework-6307-459a8d5dfe68`) is done as `pinned-source`: "source scope established", with behaviour on deployed artifacts unmeasured. Its original (`pr-junit-framework-6307-9d98b7524908`) has no review on the landed line and is the one entry of the two runs the rule leaves open: the queue would start a generation run for it. Whether it should run or be taken off is the user's.
- **"Reported" is not "proved".** The fifteen reviews' primary outcomes are covered (10), open (2: Micronaut #14581's original and Netty #17610), partial (1: Micronaut's `processor-path-1`) and refuted (2: both Commons Codec #455 entries, whose counterexample still asks for an independent JVM observation). Each review's `limitation` says what stays open; the queue's note on a settled entry says only that the review is published.
- The watcher can repeat this for run 49 at its scheduled hold with the same command. Removal and resumption stay the user's.

## Found on the way

- **Item 19 was not what it looked like.** The wait did not return for a job still queued: the job had finished in the watcher's workspace and was not collected, and a `finished` row counted as settled. The finding is corrected.
- **A result on another head was never read for a prerequisite** (`Statuses.read` returned before it looked at the other heads): a job waiting for a readiness read "has not finished" while its resolver's failed result was on the watcher's line. This, not the batch wait itself, is what kept 46's withheld landed-tests jobs "waiting".
- **Today's runner reads `resources.disk`.** The default checkout has had that word since 46 landed, with no statement of levels. A first version of the held state read every runner without a record as level 1 and would have held jobs the runner runs; the independent review caught it. A checkout that states no level is now read from its schema.
- **A runtime scope is not a caller's whole class path** where the build leaves a dependency to its host (`provided`, `compileOnly`). The class path tool takes several modules for that; a `provided` dependency that is no module the task kept is declared with `--extra`.
- **A profile's figures are worth measuring.** Tika's first profile repeated the hand-written task's 8G and 90 minutes; the job took 4m44s and 3.8 GiB. The profile now says what was measured.
- **The hand-written class paths of 2026-12-03 left out jars the build's runtime scope has** (Caffeine's OSGi and Error Prone annotation jars): harmless there, since nothing loads them at run time, and no longer anyone's to judge by hand.
- `sync.py commit` of a whole working copy took over ten minutes here (it synced the sessions the test runs had touched); a commit is run as a background task with its own log.

## For the user

- **Nothing here changed the queue.** When this run lands, the watcher's next `brief_queue.py next` settles the fifteen entries above as reported and starts no run for them. JUnit #6307's original stays queued: run it or take it off (`brief_queue.py remove pr-junit-framework-6307-9d98b7524908`).
- **The runner needs one restart after this lands.** The runner at work was started from a line with no handover in it. Once restarted from the landed line it records its code and hands over by itself after later landings. `python3 jobs/pipeline.py view` shows `runner.reads.recorded: false` until then.
- **Two settings with defaults you may want otherwise.** `handover` (`compact`: a continued session at or over `handoverCompactAt`, 450k, is compacted before the next brief's first text; `new` starts a new session; `off` is the behaviour before) and `[runner] handover` (`landed`, or `off`). This session measured 532,580 tokens of context during this run, over the default: the next brief that continues it starts with a compaction.
- **One after the other, the queue waits at an entry whose submitting run stopped and was never landed.** `brief_queue.py status` names the wait, and `brief_queue.py set NAME generatorRun=none` gives the entry back.
- **VF-097 items 16 and 18 are yours to decide.** The finding says what each would take: for 16, a state a case in the lock (a new lock version) or `setup.py pin` offering the split into two requests, which keeps a lock whole; for 18, naming the differing entry first, then rules by kind of entry that decode and compare, a third binding level, and a list of rules a person approves.
- **Two allow-list proposals still wait** (`ebd90916`, `bad581b5`; the warnings of each commit's check are theirs): `python3 llm-dlc/tools/sync.py allow approve` in your terminal, when you choose.
- **No source was added or proposed.** The prepared file was fetched from `https://repo.maven.apache.org/maven2/`, which the machine allows, by its publisher's checksum; the address the build opens (`repo1.maven.org`) is never asked.

## Left

- The three jobs named under *The replays* (their results, and then this page), and `setup.py record` on the caller replay's setup.
- Not exercised on real state, by the brief's own rule: a real runner's handover, the queue's reconciliation on the live queue (both happen at the landing), and a real session's compaction at a handover. The Codex client's compaction before a first text has no test of its own; it shares `compact_session`, which the Codex between-cycles test covers.
- A prepared file laid at a path of the work tree (`at`) is tested on the stand-in launcher only; Caffeine's is served, which is the case the brief names.
- A `provided` dependency that is no module the task kept still takes `--extra` and its reason. Recording a module's `provided` scope beside its runtime scope would let the tool offer it; nobody needed it here.
- VF-097 items 16 and 18.

## Reproduce

```sh
python3 lib/tools/test_costs.py run --from 'xpopzosy-'             # the tests of everything this run changed
python3 jobs/test_view.py HeldWork ARunnersCode                    # held jobs, the wait's outcomes, item 19, the runner's record and handover
python3 jobs/test_template.py && python3 jobs/test_classpath.py && python3 jobs/test_case_task.py
(cd llm-dlc/tools && python3 -m unittest test_brief_queue test_single_run test_proof_line test_queue_keeping)
python3 llm-dlc/tools/brief_queue.py reconcile --dry-run            # the handoff list, from any workspace; writes nothing
python3 jobs/pipeline.py format                                     # the job format level and code digest of this checkout
python3 jobs/setup.py check verification/setups/run-lessons-replays/request.json
python3 jobs/classpath.py write ef2123d5 --module jcache            # Caffeine's class path from its receipt (the runner's store)
python3 jobs/pipeline.py batch run-lessons-replays                  # the four builds, row by row
```
