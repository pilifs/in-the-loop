# Fork record: in-the-loop-concurrency-transfer-10

Every new fork of this family's parent session is told to read this page before its first case. It is guidance,
not a script: a fork chooses its own approach. Before a fork solves a major snag, it checks here whether an
earlier fork met the same one.

Who writes what:

- **The tooling** (`llm-dlc/tools/fork_record.py`, called by the brief queue) writes what stands between a
  `facts` marker and its end, from the records, and rewrites it whenever the records change. Don't edit there: an
  edit is undone.
- **A fork** writes the story of each of its case turns in its own case folder (`CASE/fork-story.md`). The
  tooling adds that story to the fork's entry once, when the turn has landed.
- **The parent** keeps its own section, and curates each entry when the entry's round is back: it checks the story
  against the records, corrects and trims it, and marks what is settled. An entry stays near 40 lines outside its
  facts; the detail lives in the files it points to.

<!-- facts family -->
- **Family** `in-the-loop-concurrency-transfer-10`. This page is `llm-dlc/loops/forks/in-the-loop-concurrency-transfer-10.md`; new entries and stories follow `llm-dlc/fork-record-template.md`.
- **Proving session of `in-the-loop-concurrency-transfer-10/claude` now**: `ad0032ad-7ef1-4a38-b793-2096de294906`, in the workspace `proof-line-proving-45ad0255b641`.
<!-- state {"entries":{"ad0032ad-7ef1-4a38-b793-2096de294906":{"stories":{"pr-commons-pool-452-37d7e79a2a12-brief":["80d280364787b54a0df22d4e67d98aea30286264ecc04290856801ea47ec9f8f","9a2e6ee36227a7707ee7263f141be812c21c37a22202b3468f929b21ce19c8d0"],"pr-hadoop-8518-014646c519af-brief":["d2707bfac53c4195148f8b693fcc3889d937318857265519bd368dba6019e72f"],"pr-junit-framework-6261-eae66ae90e00-brief":["a1dadcd9039ba42db9cd63e6b1bf63a2a10312ad351c2fd2df17fd0b0ae4ee55"],"pr-pulsar-25988-5088fbc04987-brief":["0869f15b8301329338182ed1e2f5602ed01100818ad87085922617a698bb7d7b"],"pr-resilience4j-2506-a7c08dc8d669-brief":["aa9a88c73dad79635e72598163c46460e937488491eee40388126ffa7244da35"],"pr-vert-x-6112-5bcd79abdd40-brief":["17036d78a352b2942ea3983f1019b66bd1e8d4f1e755a11d3139ac85357cdc33"]}}}} -->
<!-- /facts family -->

## The parent's section

### What the brief is after

A measured answer to one question: how many of six concurrency properties from six unfamiliar Java projects does the concurrency library, **frozen as it stood at `4df18de2034a`**, establish on the merged bytecode, each with a control that would show a wrong answer. Four further cases show where the abstraction ends. A case that stops at an unsupported operation is a result, as long as the stop is named exactly. A verdict reached with a new rule, a hand-written stand-in for the algorithm or an unqualified JDK summary is not a transfer: it is a gap, recorded and not used. [Brief](../in-the-loop-concurrency-transfer-10-brief.md) · [What was fixed before any proof](../../../verification/experiments/concurrency-transfer-10/registration.md)

### What is settled

- **The baseline and the counting rules** are in the registration and are not reopened by a case: the three frozen folders by their tree ids and the six publishers by their digests, the seven routes with their bounds, what stayed open in the library and which cards that touches, what counts as a core transfer, a parent witness and a stretch result, and the bar (4 of 6, one stretch, one replayed parent counterexample). [Registration](../../../verification/experiments/concurrency-transfer-10/registration.md) · [Baseline as data](../../../verification/experiments/concurrency-transfer-10/frozen-baseline.json)
- **Each case has a card**, written before any plan or job: the property on each revision with the call that observes it, the actors, the initial state, the memory model, the controls and what counts. The card is the case's hint, and its claims go into the plan as they stand. [Cards](../../../verification/experiments/concurrency-transfer-10/cards/)
- **Setup is done before the round**, and each card names its receipt. Eight cases are under `verification/setups/concurrency-transfer-10/`, both pins built offline with their runtime closures. Flink and Ratis are under `verification/setups/vf128-wrapper-readiness/`: their first setup was withheld (this machine's Maven could not read either project), and they were set up again at the same pins on the Maven their wrappers name. A case reuses the setup in which its task is ready. What a case needs beyond it (a class path entry, a task nobody ran) is asked of setup as a job (`/run-setup`), never built inline. [First setup record](../../../verification/setups/concurrency-transfer-10/setup-record.md) · [Second, for Flink and Ratis](../../../verification/setups/vf128-wrapper-readiness/setup-record.md)
- **Round 1 is ten first attempts and no shared repair.** A repair is chosen only after its seal, from the first stops ranked by how many independent cases each halted.

### Conventions

- Cases are T1 to T6 (core) and X1 to X4 (stretch); a position is named `t1-commons-pool`, `x3-ratis`, and so on.
- Keep five kinds of evidence apart on every row: a legal model witness, a replay on original Java, exhaustive SC coverage of original bytecode, Java memory-model evidence, an inductive result. A finite JVM observation is a control, never the transfer.
- Name a first stop with one word of the registration's list (`startup`, `jdk-summary`, `operation`, `lock`, `wait`, `exception`, `actors`, `memory`, `setup`, `harness`) and the exact operation: class, method, bytecode index.
- A case writes its own folder only. What it would change in shared code is a patch under its `proposals/`, with the operation it would admit and the control that rejects a wrong one.
- A harness may be copied from one case into the next. A rule one case needed is a gap of the next case too.
- Record per case: states and transitions, first stop, runtime, peak memory, cost where known, and the files and lines of its own adapter.
- A caller's class path comes from the setup receipt (`python3 jobs/classpath.py write RECEIPT --module MODULE`), not from a list written by hand.

### Where things are

[Registration](../../../verification/experiments/concurrency-transfer-10/registration.md) · [Cards](../../../verification/experiments/concurrency-transfer-10/cards/) · [Frozen baseline](../../../verification/experiments/concurrency-transfer-10/frozen-baseline.json) · [Earlier work on the ten projects](../../../verification/experiments/concurrency-transfer-10/earlier-work.json) · [Setup request and record](../../../verification/setups/concurrency-transfer-10/) · [Flink's and Ratis's setup](../../../verification/setups/vf128-wrapper-readiness/) · [Library methods and their limits](../../../lib/README.md#bounded-schedule-coverage) · [Library results and receipts](../in-the-loop-concurrency-proof-library-brief-results.md) · [The library family's fork record](in-the-loop-concurrency-proof-library.md) · [Rounds and seals](../rounds/in-the-loop-concurrency-transfer-10) · [Results page](../in-the-loop-concurrency-transfer-10-brief-results.md)

## Past fork sessions

One entry for each session that worked this family's cases, oldest first.

<!-- entries -->
<!-- entry ad0032ad-7ef1-4a38-b793-2096de294906 -->
### `ad0032ad` (claude; a fork of `2dca147d`; round 1)

<!-- facts ad0032ad-7ef1-4a38-b793-2096de294906 -->
- **Session** `ad0032ad-7ef1-4a38-b793-2096de294906` on claude (model `claude-fable-5-2`, effort xhigh): a fork of the parent session `2dca147d-9441-4ae8-ae79-418de6a68614` (the brief `in-the-loop-concurrency-transfer-10`, its run `in-the-loop-concurrency-transfer-10`), taken 2026-12-08T00:17:23Z; fork life `brief`. Key `in-the-loop-concurrency-transfer-10/claude`.
- **Rounds**: 1 of `in-the-loop-concurrency-transfer-10`. **Workspace** `proof-line-proving-45ad0255b641`, generation 0. **Began** 2026-12-08T00:17:23Z; not ended: it is its key's session.
- **Cost**: $173.63 over 52 turn(s) of 6 case run(s).
- **Case turns**: 6.
  1. `pr-commons-pool-452-37d7e79a2a12-brief`, begun 2026-12-08T00:17:23Z (round 1, slot `t1-commons-pool--original`): case `verification/projects/apache/commons-pool/452/baa9891e9d05664481684c91ca087142c71bfa62-e2c3d1f7eefb972c554138867b69e7b43295ae97`; pull request https://github.com/apache/commons-pool/pull/452; outcome **reported**; landed as `yrmqtpsx`; results `verification/projects/apache/commons-pool/452/baa9891e9d05664481684c91ca087142c71bfa62-e2c3d1f7eefb972c554138867b69e7b43295ae97/review.md`, `verification/projects/apache/commons-pool/452/baa9891e9d05664481684c91ca087142c71bfa62-e2c3d1f7eefb972c554138867b69e7b43295ae97/review.json`; its run `pr-commons-pool-452-37d7e79a2a12-brief`: `llm-dlc/loop-summaries/single-pr-commons-pool-452-37d7e79a2a12-brief/loop.log`, `llm-dlc/loop-summaries/single-pr-commons-pool-452-37d7e79a2a12-brief/events.jsonl` (in the watcher's checkout); member record `llm-dlc/loops/rounds/in-the-loop-concurrency-transfer-10/1/members/t1-commons-pool--original.json`; story added (sha256 `9a2e6ee36227`, 2 versions).
  2. `pr-pulsar-25988-5088fbc04987-brief`, begun 2026-12-08T09:14:00Z (round 1, slot `t2-pulsar--original`): case `verification/projects/apache/pulsar/25988/94de2b6806bbc39bddf9c32bde6755ee3a206716-fbcfacf324ef02c7c6fe639056fc7aa779262767`; pull request https://github.com/apache/pulsar/pull/25988; outcome **reported**; landed as `rysqqsyz`; results `verification/projects/apache/pulsar/25988/94de2b6806bbc39bddf9c32bde6755ee3a206716-fbcfacf324ef02c7c6fe639056fc7aa779262767/review.md`, `verification/projects/apache/pulsar/25988/94de2b6806bbc39bddf9c32bde6755ee3a206716-fbcfacf324ef02c7c6fe639056fc7aa779262767/review.json`; its run `pr-pulsar-25988-5088fbc04987-brief`: `llm-dlc/loop-summaries/single-pr-pulsar-25988-5088fbc04987-brief/loop.log`, `llm-dlc/loop-summaries/single-pr-pulsar-25988-5088fbc04987-brief/events.jsonl` (in the watcher's checkout); member record `llm-dlc/loops/rounds/in-the-loop-concurrency-transfer-10/1/members/t2-pulsar--original.json`; story added (sha256 `0869f15b8301`).
  3. `pr-hadoop-8518-014646c519af-brief`, begun 2026-12-08T12:33:04Z (round 1, slot `t4-hadoop--original`): case `verification/projects/apache/hadoop/8518/fad73328b212c4b64e0bcc0bb85bc069c2282160-e33eb713c842cd399140b6e9e9c935228f8ad194`; pull request https://github.com/apache/hadoop/pull/8518; outcome **reported**; landed as `nxmkwrrv`; results `verification/projects/apache/hadoop/8518/fad73328b212c4b64e0bcc0bb85bc069c2282160-e33eb713c842cd399140b6e9e9c935228f8ad194/review.md`, `verification/projects/apache/hadoop/8518/fad73328b212c4b64e0bcc0bb85bc069c2282160-e33eb713c842cd399140b6e9e9c935228f8ad194/review.json`; its run `pr-hadoop-8518-014646c519af-brief`: `llm-dlc/loop-summaries/single-pr-hadoop-8518-014646c519af-brief/loop.log`, `llm-dlc/loop-summaries/single-pr-hadoop-8518-014646c519af-brief/events.jsonl` (in the watcher's checkout); member record `llm-dlc/loops/rounds/in-the-loop-concurrency-transfer-10/1/members/t4-hadoop--original.json`; story added (sha256 `d2707bfac53c`).
  4. `pr-vert-x-6112-5bcd79abdd40-brief`, begun 2026-12-08T13:50:37Z (round 1, slot `t5-vertx--original`): case `verification/projects/eclipse-vertx/vert.x/6112/bbcaea29509111af4e830d6f0635a40f24582312-064ee057242bae94eb9268b26045055a7ad179de`; pull request https://github.com/eclipse-vertx/vert.x/pull/6112; outcome **reported**; landed as `okopupns`; results `verification/projects/eclipse-vertx/vert.x/6112/bbcaea29509111af4e830d6f0635a40f24582312-064ee057242bae94eb9268b26045055a7ad179de/review.md`, `verification/projects/eclipse-vertx/vert.x/6112/bbcaea29509111af4e830d6f0635a40f24582312-064ee057242bae94eb9268b26045055a7ad179de/review.json`; its run `pr-vert-x-6112-5bcd79abdd40-brief`: `llm-dlc/loop-summaries/single-pr-vert-x-6112-5bcd79abdd40-brief/loop.log`, `llm-dlc/loop-summaries/single-pr-vert-x-6112-5bcd79abdd40-brief/events.jsonl` (in the watcher's checkout); member record `llm-dlc/loops/rounds/in-the-loop-concurrency-transfer-10/1/members/t5-vertx--original.json`; story added (sha256 `17036d78a352`).
  5. `pr-junit-framework-6261-eae66ae90e00-brief`, begun 2026-12-08T14:33:55Z (round 1, slot `t6-junit--original`): case `verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940`; pull request https://github.com/junit-team/junit-framework/pull/6261; outcome **reported**; landed as `rmxlrqtp`; results `verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940/review.md`, `verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940/review.json`; its run `pr-junit-framework-6261-eae66ae90e00-brief`: `llm-dlc/loop-summaries/single-pr-junit-framework-6261-eae66ae90e00-brief/loop.log`, `llm-dlc/loop-summaries/single-pr-junit-framework-6261-eae66ae90e00-brief/events.jsonl` (in the watcher's checkout); member record `llm-dlc/loops/rounds/in-the-loop-concurrency-transfer-10/1/members/t6-junit--original.json`; story added (sha256 `a1dadcd9039b`).
  6. `pr-resilience4j-2506-a7c08dc8d669-brief`, begun 2026-12-08T15:47:02Z (round 1, slot `x4-resilience4j--original`): case `verification/projects/resilience4j/resilience4j/2506/fc5636b379e5d94247fe1ad8d7521241eb26e9ea-7e3ab5252ed380b596e25240f19376a4435570b8`; pull request https://github.com/resilience4j/resilience4j/pull/2506; outcome **reported**; landed as `pxzkrnvv`; results `verification/projects/resilience4j/resilience4j/2506/fc5636b379e5d94247fe1ad8d7521241eb26e9ea-7e3ab5252ed380b596e25240f19376a4435570b8/review.md`, `verification/projects/resilience4j/resilience4j/2506/fc5636b379e5d94247fe1ad8d7521241eb26e9ea-7e3ab5252ed380b596e25240f19376a4435570b8/review.json`; its run `pr-resilience4j-2506-a7c08dc8d669-brief`: `llm-dlc/loop-summaries/single-pr-resilience4j-2506-a7c08dc8d669-brief/loop.log`, `llm-dlc/loop-summaries/single-pr-resilience4j-2506-a7c08dc8d669-brief/events.jsonl` (in the watcher's checkout); member record `llm-dlc/loops/rounds/in-the-loop-concurrency-transfer-10/1/members/x4-resilience4j--original.json`; story added (sha256 `aa9a88c73dad`).
- **Deeper**: summary `llm-dlc/traces/ad0032ad-7ef1-4a38-b793-2096de294906/summary.md`; redacted log snapshots `llm-dlc/traces/ad0032ad-7ef1-4a38-b793-2096de294906/logs/` (`python3 llm-dlc/tools/sync.py adopt-logs` brings them when they are missing); round results `llm-dlc/loops/rounds/in-the-loop-concurrency-transfer-10/1/results/8e477b14bb150b3ed90181a0ea592c0c496bb2ef917a1b3c5f80478c14f72125.md`.
- **Curation**: waits for the parent, since round 1 of `in-the-loop-concurrency-transfer-10` is back (`python3 llm-dlc/tools/fork_record.py curated in-the-loop-concurrency-transfer-10 ad0032ad-7ef1-4a38-b793-2096de294906` when it is done).
<!-- state {"client":"claude","effort":"xhigh","flagged":false,"model":"claude-fable-5-2","returned":["in-the-loop-concurrency-transfer-10/1"],"rounds":["in-the-loop-concurrency-transfer-10/1"],"source":"queue","stories":{"pr-commons-pool-452-37d7e79a2a12-brief":["80d280364787b54a0df22d4e67d98aea30286264ecc04290856801ea47ec9f8f","9a2e6ee36227a7707ee7263f141be812c21c37a22202b3468f929b21ce19c8d0"],"pr-hadoop-8518-014646c519af-brief":["d2707bfac53c4195148f8b693fcc3889d937318857265519bd368dba6019e72f"],"pr-junit-framework-6261-eae66ae90e00-brief":["a1dadcd9039ba42db9cd63e6b1bf63a2a10312ad351c2fd2df17fd0b0ae4ee55"],"pr-pulsar-25988-5088fbc04987-brief":["0869f15b8301329338182ed1e2f5602ed01100818ad87085922617a698bb7d7b"],"pr-resilience4j-2506-a7c08dc8d669-brief":["aa9a88c73dad79635e72598163c46460e937488491eee40388126ffa7244da35"],"pr-vert-x-6112-5bcd79abdd40-brief":["17036d78a352b2942ea3983f1019b66bd1e8d4f1e755a11d3139ac85357cdc33"]},"workspace":"proof-line-proving-45ad0255b641"} -->
<!-- /facts ad0032ad-7ef1-4a38-b793-2096de294906 -->

#### Story of `pr-commons-pool-452-37d7e79a2a12-brief`

*From `verification/projects/apache/commons-pool/452/baa9891e9d05664481684c91ca087142c71bfa62-e2c3d1f7eefb972c554138867b69e7b43295ae97/fork-story.md` (sha256 `80d280364787`), in the fork's own words; the parent corrects and trims it.*

##### What I set out to do, the approach I took, and what worked

T1, Commons Pool #452: caller histories on both original pool archives, and the two-caller coverage claim (T1.12)
given to the frozen library as it is. The first job came back as predicted (22 of 22 observations; T1.12 open at
entry admission on both pins, 0 states). Leg 2 registered three further claims from the source and queued a second
job. Numbers: `evidence-notes.md`, `first-attempt.json`.

- One job, one step: the case's adapter runs the ordinary public comparison, then hands the same rebuilt archives
  to the frozen monitor route. T1.12's stop comes back as the job's own `open` rows with a receipt, so the review
  shows it with no blocker written into the plan.
- The gate event is part of each predicted string (`gate=peer-returned`, `gate=peer-blocked`), so a matching tuple
  shows the schedule was seen.
- Reading the sibling paths of the changed method gave two more predictions (`preparePool` kept the split check;
  the new lock makes a nonblocking borrow wait), both as predicted on the fixture check.

##### Major snags

- **`project-publish` refused: "finite JVM evidence does not match the caller in its job source".** The worker
  re-serialises `public/comparison.json` and the job records that digest; mine had another indentation. Rewrote
  the file in the worker's form, no re-run. 15 minutes. Leg 2, search `current_public_caller`.
- **The collected result was not in my checkout** (`recorded-elsewhere`). `project-publish` reads it from its
  commit and lays the outputs here by digest: no merge needed. Leg 2, search `recorded-elsewhere`.
- **`project-publish` crashes while a job is queued and unseen** (`why: null`). Not solved: publish before the
  commit that queues, or after collection. Proposal under `proposals/`. 10 minutes. Leg 2, search `public_reason`.
- **No public hook between `returnObject`'s size decision and its insertion.** Solved with the JDK's debugger
  interface in a second JVM. 40 minutes. Leg 1 (commit `91450a7ca2`), search `OverlappingReturns`.
- **`project-job` wants a written-out `public/runtime.json`** (from `jobs/classpath.py write RECEIPT --module .`)
  and rewrites `job.manifest.json` with the default step each time. Leg 1, search `plan-successor-2`.

##### What to reuse

- `public/adapter/review_idle_place.py`: a job step that keeps the JVM observations whatever happens to the formal
  attempt, and writes `first-stop.json` for the review to link.
- `public/adapter/one_idle_place_coverage.py`: gives one original class to the frozen monitor route and records
  admission, first refused instruction and a monitor/call reading. Change `OWNER`, `ENTRY`, `PATH`.
- `public/caller/PublicCaller.java`: `Actor`, the callback gate with `blockedOn` (ThreadMXBean), `MonitorReading`
  with a sentinel. `OverlappingReturns.java`: the debugger hold. `first-attempt.json`: a shape for the row.

##### What I would tell the next fork, and open questions

- Write `public/comparison.json` as `json.dumps(value, indent=2, ensure_ascii=False) + "\n"`.
- The setup's jars are at `~/.cache/in-the-loop/readiness/work/KEY16-*/out-1/artifacts/SIDE/` with the receipt's
  digests: probe the frozen route there first, and check a caller there after its predictions are registered.
- A plan revision after a job costs a full re-run and a leg. Read the sibling entries of the changed method before
  the first job, and register what they predict then.
- Open: whether a first stop at entry admission counts under `operation` or needs a word of its own. It will meet
  every case whose entry is not `()I` on a plain receiver.

#### Story of `pr-pulsar-25988-5088fbc04987-brief`

*From `verification/projects/apache/pulsar/25988/94de2b6806bbc39bddf9c32bde6755ee3a206716-fbcfacf324ef02c7c6fe639056fc7aa779262767/fork-story.md` (sha256 `0869f15b8301`), in the fork's own words; the parent corrects and trims it.*

##### What I set out to do, the approach I took, and what worked

T2, Pulsar #25988: caller histories on both original managed-ledger archives, and the coverage and induction claims
(T2.9, T2.10) given to the frozen library as it is. Leg 1 wrote the caller, registered revision 1 and queued one job.
Leg 2 published its review, wrote `first-attempt.json`, registered T2.11 (revision 2), and published again from a
second job that ran within the leg. Where things stand: `evidence-notes.md`.

- One job, one step, as in the Commons Pool case: the ordinary public comparison, then the original class handed
  to the frozen routes, whose first stop comes back as `open` rows with a receipt.
- A thread is held at the original class's own instructions by the JDK's debugger interface in a second JVM, at the
  line the class file records: two callers after the empty read, a caller at its return, and the worker between
  the last two statements of its job. The gate event is the last field of the predicted tuple.
- The factory and ledger want BookKeeper in their constructors: fixture subclasses made without running one
  (`sun.reflect.ReflectionFactory`), with four overridden getters, were enough.
- The frozen route's step function is asked about every instruction, and the first registered step it refuses is
  named (`AtomicReference.get`, index 27). The job's records equal the probe's.

##### Major snags

- **No `sides` in the handoff, so `project-job` wants a written-out `public/runtime.json`.** Built it from
  `jobs/classpath.py write RECEIPT --module managed-ledger --side SIDE` (143 entries a side) and pinned it in the
  same revision as the predictions. 15 minutes. Leg 1, search `runtimeSha256`.
- **The frozen folders differ from the baseline on the line itself** (`test_workflow.py`, `lib/src/jbmc.rs`, landed
  by other work). Not solved and not mine to solve: recorded with what the attempt loads. 10 minutes. Leg 1,
  search `jj diff --stat --from 4df18de2034a`; `first-attempt.json`, `registrationDiffAtTheJobSource`.
- **The commit's check reports errors, none on this case's commits** (6 in leg 1, 10 in leg 2): trace lines of
  ancestor commits name logs whose manifests are on other lines. Not solved: a merge is the landing's. 10 minutes.
  Leg 1, search `manifest predates`.
- **Commit ids on the line changed between legs** (other sessions' description rewrites). Cite jj change ids in
  notes; the job's receipt keeps the commit id it ran at. 5 minutes. Leg 2, search `0f45a83ecb03`.

##### What to reuse

- `public/caller/ScheduledTriggers.java`: stop named threads at a source line of an original method, read a field
  and a local through the debugger, hold a thread at its start, and pass a signal each way between the two JVMs.
- `public/caller/InsertBeforeClearing.java`: the same for one thread inside a lambda's body, found by
  `ReferenceType.locationsOfLine`, with a JDK object's private field read as the witness of its state.
- `public/caller/PublicCaller.java`: `RecordingExecutor` (labels a submission by thread, runs on request),
  `withoutConstructor`, and the owner-by-completion reading in `ScheduledTriggers.bothReadEmpty`.
- `public/adapter/shared_eviction_coverage.py` (`frame_answer`, `DOMAIN`) and `review_shared_eviction.py`, the job step.

##### What I would tell the next fork, and open questions

- Compile the caller, register, then run the harness check on the setup's cached archives (`jobs/classpath.py lay`
  gives a class path there). Eighteen JVM histories took about half a minute.
- A job committed while a runner is at work starts within minutes: wait for its collect in the same leg
  (`pipeline.py view --batch`, until `recorded-elsewhere`) before asking for another.
- After the first review, read the unchanged statements next to the changed ones once more. T2.11 came from the two
  lines that end the job's body, which the brief's own rows walk past.
- A case with any `java.util.concurrent` call on its path stops at `jdk-summary` on the frame route.
- Open: whether an attempt counts as frozen when the line's head differs from the baseline in files it never
  loads; whether the first stop is the entry's first refused instruction or the first registered step; and the two
  maintainer questions (T2.8, T2.11).

#### Story of `pr-commons-pool-452-37d7e79a2a12-brief`

*From `verification/projects/apache/commons-pool/452/baa9891e9d05664481684c91ca087142c71bfa62-e2c3d1f7eefb972c554138867b69e7b43295ae97/fork-story.md` (sha256 `9a2e6ee36227`), in the fork's own words; the parent corrects and trims it.*

##### What I set out to do, the approach I took, and what worked

T1, Commons Pool #452, in three legs: caller histories on both original pool archives, and the two-caller coverage
claim (T1.12) given to the frozen library as it is. Numbers: `evidence-notes.md`, `first-attempt.json`.

- One job, one step: the case's adapter runs the ordinary public comparison, then hands the same rebuilt archives
  to the frozen monitor route. T1.12's stop comes back as the job's own `open` rows with a receipt, so the review
  shows it with no blocker written into the plan.
- The gate event is part of each predicted string (`gate=peer-returned`, `gate=peer-blocked`), so a matching tuple
  shows the schedule was seen.
- Leg 2 read the sibling paths of the changed method and registered two more defects with a control before they
  ran (`preparePool` kept the split check; the new lock makes a nonblocking borrow wait). Both came back as
  predicted in the second job. Leg 3 only published: the result was on the line by then.

##### Major snags

- **`project-publish` refused: "finite JVM evidence does not match the caller in its job source".** The worker
  re-serialises `public/comparison.json` and the job records that digest; mine had another indentation. Rewrote
  the file in the worker's form, no re-run. 15 minutes. Leg 2, search `current_public_caller`.
- **`project-publish` crashes while a job is queued and unseen** (`why: null`). Not solved: publish before the
  commit that queues, or after collection. Proposal under `proposals/`. 10 minutes. Leg 2, search `public_reason`.
- **No public hook between `returnObject`'s size decision and its insertion.** Solved with the JDK's debugger
  interface in a second JVM. 40 minutes. Leg 1 (change `nxypwomllunr`), search `OverlappingReturns`.
- **A defect read from the source in the last leg could not be measured.** `addIdleObject` leaves a created
  object counted and undestroyed when its passivation callback throws. Not solved: no leg and no runner were left
  for a job, so it is written down unregistered and unrun. Leg 3, heading *Read from the source and not
  registered* in `evidence-notes.md`.

##### What to reuse

- `public/adapter/review_idle_place.py`: a job step that keeps the JVM observations whatever happens to the formal
  attempt, and writes `first-stop.json` for the review to link.
- `public/adapter/one_idle_place_coverage.py`: gives one original class to the frozen monitor route and records
  admission, first refused instruction and a monitor/call reading. Change `OWNER`, `ENTRY`, `PATH`.
- `public/caller/PublicCaller.java`: `Actor`, the callback gate with `blockedOn` (ThreadMXBean), `MonitorReading`
  with a sentinel. `OverlappingReturns.java`: the debugger hold. `first-attempt.json`: a shape for the row.

##### What I would tell the next fork, and open questions

- Write `public/comparison.json` as `json.dumps(value, indent=2, ensure_ascii=False) + "\n"`.
- The setup's jars are at `~/.cache/in-the-loop/readiness/work/KEY16-*/out-1/artifacts/SIDE/` with the receipt's
  digests: probe the frozen route there first, and check a caller there after its predictions are registered.
- A plan revision after a job costs a full re-run and a leg. Before the first job, read every helper of the
  changed method, the failure path of each callback included, and register what they predict then.
- With no runner at work, a job queued inside a leg starts only after the leg ends: do not plan to wait for it.
- Open: whether a first stop at entry admission counts under `operation` or needs a word of its own. Whether
  someone registers the passivation prediction in a later round. The two maintainer questions nobody registered
  (T1.13, T1.15), in `evidence-notes.md`.

#### Story of `pr-hadoop-8518-014646c519af-brief`

*From `verification/projects/apache/hadoop/8518/fad73328b212c4b64e0bcc0bb85bc069c2282160-e33eb713c842cd399140b6e9e9c935228f8ad194/fork-story.md` (sha256 `d2707bfac53c`), in the fork's own words; the parent corrects and trims it.*

##### What I set out to do, the approach I took, and what worked

T4, Hadoop #8518, in one leg: caller histories on both original hadoop-common archives, and the two-caller coverage
claim (T4.7) given to the frozen library as it is. Three plan revisions before any job, then one job, which ran and
was collected within the leg. Numbers: `evidence-notes.md`, `first-attempt.json`.

- One job, one step, as in the two earlier cases: the ordinary public comparison, then the original class handed to
  the frozen monitor route, whose first stop comes back as `open` rows with a receipt.
- Reading the two class files index by index, before the brief's rows, gave the claims the brief lacks: the parent's
  return reads the static field again after leaving the monitor. Held there through the debugger, the parent hands
  the larger caller the smaller array (T4.9) and its public encode throws (T4.10, T4.12).
- A claim with a prose prediction is `open` in a review unless the caller measures it. T4.6 and T4.8 became measured
  histories: the landed test compiled from the pinned blob with the caller, and `contains` fragments for a row that
  permits two outcomes.

##### Major snags

- **The debugger reports a thread waiting in `monitorenter` at the next index.** The gate looked for S at 16 and
  never saw it (`unobserved` four times, no tuple). Solved by taking the thread's status and contended monitor as
  the gate, registered as revision 2. 15 minutes. Search `last seen: status=3 index=17`.
- **`public_comparison.upstream_test_inputs` takes a one-folder module path**, so it refuses
  `hadoop-common-project/hadoop-common/src/test/...`. Solved by keeping the unchanged test file under `public/caller/`
  and having the job check its git blob id against the routing. 20 minutes. Search `upstreamTestInputs`.
- **The test needs JUnit, which is outside the runtime scope.** `jobs/classpath.py write ... --extra
  m2/GROUP/ARTIFACT/VERSION/FILE --why TEXT` appends a jar of the bundle; the path starts with `m2/`. The written
  `runtime.json` names the jars the task built by the setup job's own inventory digests (the handoff's), not the
  receipt's, which differ here. 15 minutes. Search `classpath-100.json`.

##### What to reuse

- `public/caller/DirectedShortReturn.java`: hold one thread at a bytecode index of an original static method
  (`Method.locationOfCodeIndex`), see another wait for a class monitor (`status`, `currentContendedMonitor`,
  `ownedMonitors`), sequence on thread death, read a static field through the debugger.
- `public/caller/PublicCaller.java`: `ownerThenWaiter` with `blockedOnHelperMonitor` (class monitor identity by
  `ThreadMXBean`), `Encoding` (outcome of one public call with the failure's own frames), `landedTest`.
- `public/adapter/larger_zero_buffer_coverage.py`: `asked_alone` asks the frozen stepper about every instruction of
  an entry; `review_larger_zero_buffer.py`, the job step, also checks a copied upstream file's blob id.

##### What I would tell the next fork, and open questions

- Disassemble both pins and list every read and store of the shared state by index before reading the brief's rows.
- Check a JDK message you intend to predict with a snippet that loads no project class, before registering.
- A harness check after registration costs seconds and found the one harness fault here before any job did.
- The commit said no runner was at work, and the job still started 40 seconds later: look at
  `pipeline.py view --batch` once after the commit returns, before ending a leg.
- Open: the frozen folders differ from the baseline on the line (`test_workflow.py`, `lib/src/jbmc.rs`), as in the
  Pulsar case; and whether entry admission or the first refused instruction names the first stop.

#### Story of `pr-vert-x-6112-5bcd79abdd40-brief`

*From `verification/projects/eclipse-vertx/vert.x/6112/bbcaea29509111af4e830d6f0635a40f24582312-064ee057242bae94eb9268b26045055a7ad179de/fork-story.md` (sha256 `17036d78a352`), in the fork's own words; the parent corrects and trims it.*

##### Fork story: Vert.x #6112 (`t5-vertx`)

##### What I set out to do, the approach I took, and what worked

T5, Vert.x #6112, in one leg: caller histories on both original vertx-core archives, in both pool bindings, and the
coverage and memory-model claims (T5.7 to T5.9) given to the frozen library as it is. One plan revision before any
history ran, then one job, which ran and was collected within the leg. Numbers: `evidence-notes.md`,
`first-attempt.json`.

- One job, one step, as in the three earlier cases; the frozen routes' first stop comes back as `open` rows.
- Both actors are held at bytecode indexes of the original release and acquire through the debugger, with every
  stop of both installed, so each line ends with the whole path both took and what was read at each stop
  (`schedule=P@64[head=B,link=null];…`). The harness checks the opcodes at those indexes in the loaded methods
  before it sets a stop, which also tells the pins apart.
- Reading the two methods index by index before writing anything gave the rows the brief lacks: the acquire's own
  failed compare-and-set (T5.18), the link read placed after the release's return (T5.19), and the shipped
  singleton on a virtual thread (T5.20, T5.21). T5.8's finite half became measured rows on the Java 21 class.
- The harness check after registration returned 40 of 40 lines on its first run: no harness correction.

##### Major snags

- **The receipt's runtime scope names three jars that are in no bundle** (a rebuilt input held at the build's door:
  `"bundle": null`). `jobs/classpath.py lay` refuses, and the worker's `run_public` looks in the same places, so the
  frozen route (`module: vertx-core`, no runtime file) would have stopped the job before any history. Solved for this
  case by leaving them out with `--without GROUP:ARTIFACT --why TEXT` (the pool classes reference nothing of them).
  For shared code there is a proposal under `proposals/`, tried on the lookup alone. 40 minutes. Search
  `classpath-36.json`; receipt `limitations/caller-classpath-lay.txt`.
- **The setup's view under `readiness/work/KEY16-*/view-1/m2` is dangling links** once staging is cleared: lay from
  `~/.cache/in-the-loop/readiness/bundles/RECEIPT_KEY/m2`. 10 minutes. Search `lay exit 1`.
- **The frozen plan's `questions` were mostly the work's own**, and each plan question reaches the register as a
  maintainer question. Withdrew three in revision 1, each answered by a row. 5 minutes. Search `non-power-of-two`.

##### What to reuse

- `public/caller/DirectedPublication.java`: `Session` (stops by thread filter, `to`, `still`, `end`, a schedule
  trace), `Sites` (stops checked against `Method.bytecodes()`, branch targets decoded), reading locals, a JDK
  object's private array and an argument's field at a stop, and a flag set in the second JVM (`virtualAcquire`) for
  an actor the debugger does not hold (a virtual thread).
- `public/caller/Pools.java`: two bindings of one class behind one interface, one of them from
  `META-INF/versions/21`; `Names` for identities.
- `public/adapter/published_link_coverage.py` (`step_name`, two bindings from one archive) and
  `review_published_link.py`, the job step.

##### What I would tell the next fork, and open questions

- Lay the receipt's class path before writing a caller: it shows in a second whether a job can.
- Install every stop for both actors and print the whole path. It costs nothing, and no gate had to be corrected.
- Register both providers when a claim measures a second class of the same archive, and load both in every history.
- Read the plan's `questions` before the first revision: only a question for the maintainers belongs there.
- Open: whether the first stop is the release's first registered step (`jdk-summary`, index 22) or the first
  instruction refused from entry (`operation`, index 0); whether a staged replay of the card's parent schedule
  counts as the parent witness when the route produced none; the maintainer question on occupancy (T5.10, T5.22).

#### Story of `pr-junit-framework-6261-eae66ae90e00-brief`

*From `verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940/fork-story.md` (sha256 `a1dadcd9039b`), in the fork's own words; the parent corrects and trims it.*

##### Fork story: JUnit #6261 (`t6-junit`)

##### What I set out to do, the approach I took, and what worked

T6, JUnit #6261, in one leg: caller histories on both original junit-platform-engine archives, and the one-actor
coverage claim (T6.8) given to the frozen library as it is. Two plan revisions and three jobs, all within the leg.
Numbers: `evidence-notes.md`, `first-attempt.json`.

- The parent's creator never returns, so a wait cannot be a public outcome. Each such history runs in a second JVM
  under the debugger, and its line names the wait by its edge: the task the actor is parked in, that task's runner
  and wait list as `FutureTask` holds them, the tasks running on the actor's own stack, and the store's map.
- "Rejected before any wait" is the order of stops: the read's entry, the first throw with the frames under it, and
  no stop at the `FutureTask.get()` instruction between them. Stops are rendered in script order.
- Reading every caller of the two guarded reads gave the rows the brief lacks: the other pairings of the compute
  methods (T6.9), a child store (T6.10), two creators deep (T6.11), a `put` that changes the map before it is
  rejected (T6.12), and the two-creator cycle the guard cannot see (T6.13).

##### Major snags

- **The first job failed in 0.4 s: "The job inputs differ from the registered comparison or readiness task".**
  `project-job` writes a work key into the step's command, computed over `public/adapter/` among other inputs, and I
  edited a sentence in the step's own file afterwards. Solved by running `project-job` again; the one corrected
  attempt for a harness stop went on it. One job and 20 minutes. Leg 1, search `work key now`.
- **The review headed a defect left in place as "Changed by the merge".** It compares the two observed strings of a
  `Remaining defect`, and T6.13's differed only in a field the parent's class lacks. Solved by revision 2 (recorded
  as after evidence), which gives that history one line for both pins, and a third job. 25 minutes. Leg 1, search
  `seen["parent"] != seen["fix"]`.
- **The job repeats the setup task's build steps**: three Gradle steps, six minutes and 6.1 GiB here, over the
  default estimate (6G, 10m). Raised to 8G and 30m from the setup job's own result. Leg 1, search
  `transplant 196.821`.

##### What to reuse

- `public/caller/PendingValueRequests.java`: `Session.next` (stops queued by thread, rendered when taken), `sample`
  (a thread waiting in `FutureTask.awaitDone`, by park blocker, state, runner and wait list), `origin` (where an
  exception was first thrown), `map` (a `ConcurrentHashMap` read from its table), `read` (a private JDK field).
- `public/adapter/pending_value_coverage.py`: `PATH`, methods of four classes in the order the actor enters them,
  each asked of the frozen stepper. `review_pending_value.py` beside it is the job step for one claim.

##### What I would tell the next fork, and open questions

- Run `project-job` after the last edit under `public/`, and compare `project_evidence.work_key(ROOT, CASE)` with the
  key in the job's command before the commit that queues it.
- Give a `Remaining defect` that is the same on both pins a line that is the same on both: keep pin-specific
  readings out of it. Its `control` must name a claim with the role `Control`.
- Read the setup job's time and peak memory before writing the job's estimate, and check the JDK facts a prediction
  leans on with a snippet that loads no project class before registering.
- Open: whether the first stop is the first registered step (`jdk-summary`, the map read) or the first instruction
  refused from the entry (`operation`, index 0); whether the parent's wait, observed by its edge on the original
  classes, counts as the card's parent witness; the maintainer question on `put` (T6.12).

#### Story of `pr-resilience4j-2506-a7c08dc8d669-brief`

*From `verification/projects/resilience4j/resilience4j/2506/fc5636b379e5d94247fe1ad8d7521241eb26e9ea-7e3ab5252ed380b596e25240f19376a4435570b8/fork-story.md` (sha256 `aa9a88c73dad`), in the fork's own words; the parent corrects and trims it.*

##### What I set out to do, the approach I took, and what worked

X4, Resilience4j #2506: caller histories on both original bulkhead archives, and the stretch claim (X4.6, with its
mutant control X4.7) given to the frozen library as it is. One leg, one plan revision, one job: 20 of 20 observations
as registered, X4.6 open at its first stop. Numbers: `evidence-notes.md`, `first-attempt.json`.

- Every predicted line was written from the source before anything ran (a Python mirror of the caller's line
  grammar), with the frozen summary kept as each line's head. The first harness run then matched all of them.
- Gates are breakpoints at method entries (`tryGrant`, `CompletableFuture.cancel`, `completeExceptionally`), armed
  for one actor and one hit. `thisObject()` says which request, with no bytecode index and no local-variable table.
- The mutant is compiled by the caller, in its own JVM, from the fix's pinned source kept as a fixture (held to its
  git blob id), with an unchanged recompilation as a control. Digests were stable between my probe and the job.
- Reading the sibling paths of the drain gave seven more claims, registered in the same revision as the first job.

##### Major snags

- **The frozen plan named a numbered target nobody wrote** (`route.kind: numbered-target`, asset `target/`, a task
  name on every claim). Solved in revision 1: a public comparison under `public/`, as the round's other cases have,
  with the reason in its `why`. 20 minutes. Search `numbered-target`; commit `xuxqswmowokq`.
- **The publisher has no word for a side on which the entry does not exist.** An unmeasured parent side comes out
  "open: prepare and run the registered claim". Half solved: the job reads the parent archive and writes each such
  claim a parent row that says the entry is absent. The review's head still says "nothing says yet what the other
  revision does". 15 minutes. Search `parent_rows`, `one-side`.
- **A second row for a claim that already has a finite one is refused** ("successful attempts disagree"), so X4.7's
  route-level half is carried by X4.6's open row. Read in `project_review.py` before the job; no cost.
- **W1's timeout task sits behind a JDK wrapper** (`Executors.newSingleThreadScheduledExecutor`). Solved: the second
  JVM is started with `--add-opens java.base/java.util.concurrent=ALL-UNNAMED` and the fixture takes the earlier of
  the two queued tasks. 20 minutes. Search `firstScheduled`.
- **`classpath.py lay` wants the receipt's bundle**, `~/.cache/in-the-loop/readiness/bundles/RECEIPT_KEY`, not the
  work folder's `view-1`. 5 minutes. Search `lay exit`.

##### What to reuse

- `public/caller/GatedHandoff.java`: `Session` (one hook method for ordinary stops, one-shot entry gates, private
  reads at a gate), `scheduled`, and `compiled`/`subjects` for a diagnostic class built from a source fixture.
- `public/caller/PermitHistories.java`: `Run`, a trail of `step[snapshot]` checkpoints under a summary head.
- `public/adapter/permit_handoff_coverage.py`: several actors' paths, registered steps in execution order (`walk`).
- `public/adapter/review_permit_handoff.py`: `parent_rows`, for claims registered on one side only.

##### What I would tell the next fork, and open questions

- Read the frozen plan's `route` before anything else, and a question's `omit` for a side a history cannot run on.
- Nothing under `public/`, `plan.json` or `comparison.json` may change between `project-job` and the result. Notes
  and the story are outside the work key; publish once more after the notes are final, so the review binds them.
- Open: whether X4 owes the strict checker's own stop (unwind 32, array bound 96), which no case of this round ran;
  whether the holder's first registered step or the entry's first instruction is the stop to rank.

<!-- /entry ad0032ad-7ef1-4a38-b793-2096de294906 -->

<!-- /entries -->
