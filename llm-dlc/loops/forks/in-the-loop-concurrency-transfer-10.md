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
<!-- state {"entries":{"ad0032ad-7ef1-4a38-b793-2096de294906":{"curated":{"at":"2026-12-08T17:38:55Z","by":"Claude Code session 2dca147d-9441-4ae8-ae79-418de6a68614","rounds":["in-the-loop-concurrency-transfer-10/1"]},"stories":{"pr-commons-pool-452-37d7e79a2a12-brief":["80d280364787b54a0df22d4e67d98aea30286264ecc04290856801ea47ec9f8f","9a2e6ee36227a7707ee7263f141be812c21c37a22202b3468f929b21ce19c8d0"],"pr-hadoop-8518-014646c519af-brief":["d2707bfac53c4195148f8b693fcc3889d937318857265519bd368dba6019e72f"],"pr-junit-framework-6261-eae66ae90e00-brief":["a1dadcd9039ba42db9cd63e6b1bf63a2a10312ad351c2fd2df17fd0b0ae4ee55"],"pr-pulsar-25988-5088fbc04987-brief":["0869f15b8301329338182ed1e2f5602ed01100818ad87085922617a698bb7d7b"],"pr-resilience4j-2506-a7c08dc8d669-brief":["aa9a88c73dad79635e72598163c46460e937488491eee40388126ffa7244da35"],"pr-vert-x-6112-5bcd79abdd40-brief":["17036d78a352b2942ea3983f1019b66bd1e8d4f1e755a11d3139ac85357cdc33"]}}}} -->
<!-- /facts family -->

## The parent's section

### What the brief is after

A measured answer to one question: how many of six concurrency properties from six unfamiliar Java projects does the concurrency library establish on the merged bytecode, each with a control that would show a wrong answer, and where does the method end on four further cases. Round 1 answered it for the library **frozen at `4df18de2034a`**: 0 of 6, with no state explored. Round 2 asks what one shared repair, the schedule explorer, establishes on the same cards, and above all on the cases that did not drive it. [Brief](../in-the-loop-concurrency-transfer-10-brief.md) · [Registration](../../../verification/experiments/concurrency-transfer-10/registration.md) · [Round 1's score, the ranking and the repair](../../../verification/experiments/concurrency-transfer-10/repair.md)

### What is settled

- **Round 1 is sealed** (`8e477b14bb15`): six reported, RxJava blocked at setup, Flink, Lucene and Ratis held by policy. Every frozen route stopped at entry admission or the first instruction asked. A first attempt is never rewritten: a repeat is a reassessment under its own key, in a folder of its own under the comparison's `assessments/`.
- **The first stop of a round 1 row** is entry admission where no route admitted the entry, else the first registered step the route refused. A staged replay of the card's parent schedule is a finite JVM observation, counted apart from a witness a tool produced.
- **The repair is the schedule explorer**, landed after round 1's seal: `examples/tools/targets/schedule_explorer.py` runs every order of the actors' dependent transitions on the JVM itself, `lib/python/schedule_cover.py` checks the run records, and a review takes one row a side of kind `schedule-cover`. Vert.x (T5) drove it. No case changes it: what a case would change is a patch under its `proposals/`. [Method and limits](../../../lib/README.md#every-schedule-on-the-jvm) · [Registering and publishing](../../project-proof.md#schedules-on-the-jvm)
- **A refusal is a result.** An exploration that ends at an instruction the controller refuses (a wait, a thread start, a timed park, a native method with no registered effect) reports that first stop and is not worked around with a summary or a stand-in.
- **Setup is done**, and each card names its receipt. What a case needs beyond it is asked of setup as a job (`/run-setup`), never built inline.

### Conventions

- Cases are T1 to T6 (core) and X1 to X4 (stretch); a position is named `t1-commons-pool`, `x4-resilience4j`, and so on. Round 2's assessment keys are `schedule-cover-1`.
- Keep five kinds of evidence apart on every row: a legal model witness, a replay on original Java, exhaustive SC coverage of original bytecode, Java memory-model evidence, an inductive result. A schedule cover is the third kind, for one initial state. It is no induction and no memory-model result.
- Register the scenario, the allowed observations and each side's prediction in the plan (`route.scheduleCover`, a revision of kind `check`) **before** the job that explores.
- A scenario's `setup()` runs each actor's path once on a throwaway object first, so that class initialization, call-site linkage and the JDK's own first-use work happen before the actors. `observe()` takes no lock an actor may hold and returns a short string: identities by name, never an address.
- Record per case: runs, transitions, instructions, the terminal observations, the first stop if any, job time and peak memory, and the lines of the scenario and the job step.
- A caller's class path comes from the setup receipt (`python3 jobs/classpath.py write RECEIPT --module MODULE`; lay it from `~/.cache/in-the-loop/readiness/bundles/RECEIPT_KEY`), not from a list written by hand.

### What round 1's cases teach the next one

Checked against each case's review, `first-attempt.json` and job records; the full stories are in each case's `fork-story.md`.

- **One job, one step** worked in all six cases: the ordinary public comparison first, then the formal attempt on the same rebuilt archives, with the attempt's rows added to the execution. The JVM observations stand whatever the attempt does.
- **`project-job` writes a work key** over `public/`, `plan.json` and `comparison.json` into the job's command. Run it after the last edit under `public/`, and change nothing there until the result is collected (JUnit's first job failed in 0.4 s on this).
- **Write `public/comparison.json`** as `json.dumps(value, indent=2, ensure_ascii=False) + "\n"`: the publisher compares its digest with the worker's own serialisation.
- **A plan revision after a job costs a re-run and a leg.** Read every sibling path of the changed method, and the failure path of each callback, before the first job, and register what they predict then.
- **A job committed while a runner is at work starts within minutes.** Look at `pipeline.py view --batch` once after the commit; the result may be `recorded-elsewhere`, and `project-publish` reads it from its commit.
- **Estimates:** a job repeats the setup task's build steps. Read the setup job's time and peak memory first (JUnit needed 8G and 30m; Pulsar peaked at 3.9 GB).
- **Class path:** three jars of Vert.x's receipt are in no bundle; leave them out with `--without GROUP:ARTIFACT --why TEXT` when the classes under study reference nothing of them. A test framework is added with `--extra m2/GROUP/ARTIFACT/VERSION/FILE --why TEXT`.
- **A side on which the entry does not exist** (Resilience4j's parent): the job writes that side a row saying so; the publisher has no word of its own for it.
- **Reusable case code**, by path under each case's `public/`: the debugger holds of `DirectedPublication.java` (Vert.x), `DirectedShortReturn.java` (Hadoop), `ScheduledTriggers.java` (Pulsar), `PendingValueRequests.java` (JUnit) and `GatedHandoff.java` (Resilience4j); `RecordingExecutor` and `withoutConstructor` in Pulsar's `PublicCaller.java`; `Pools.java` for Vert.x's two bindings. A round 2 scenario needs none of the holds: the explorer chooses the order. [The scenario the repair was built against](../../../verification/experiments/concurrency-transfer-10/driver/PoolLink.java)

### Where things are

[Registration](../../../verification/experiments/concurrency-transfer-10/registration.md) · [Repair record](../../../verification/experiments/concurrency-transfer-10/repair.md) · [Round 2's hint](../../../verification/experiments/concurrency-transfer-10/round-2.md) · [Cards](../../../verification/experiments/concurrency-transfer-10/cards/) · [Frozen baseline](../../../verification/experiments/concurrency-transfer-10/frozen-baseline.json) · [Setup request and record](../../../verification/setups/concurrency-transfer-10/) · [Flink's and Ratis's setup](../../../verification/setups/vf128-wrapper-readiness/) · [RxJava's second setup](../../../verification/setups/transfer-10-rxjava-jdk26/) · [Rounds and seals](../rounds/in-the-loop-concurrency-transfer-10) · [Results page](../in-the-loop-concurrency-transfer-10-brief-results.md)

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
- **Curation**: curated 2026-12-08T17:38:55Z by Claude Code session 2dca147d-9441-4ae8-ae79-418de6a68614, for round 1 of `in-the-loop-concurrency-transfer-10`.
<!-- state {"client":"claude","curated":{"at":"2026-12-08T17:38:55Z","by":"Claude Code session 2dca147d-9441-4ae8-ae79-418de6a68614","rounds":["in-the-loop-concurrency-transfer-10/1"]},"effort":"xhigh","flagged":false,"model":"claude-fable-5-2","returned":["in-the-loop-concurrency-transfer-10/1"],"rounds":["in-the-loop-concurrency-transfer-10/1"],"source":"queue","stories":{"pr-commons-pool-452-37d7e79a2a12-brief":["80d280364787b54a0df22d4e67d98aea30286264ecc04290856801ea47ec9f8f","9a2e6ee36227a7707ee7263f141be812c21c37a22202b3468f929b21ce19c8d0"],"pr-hadoop-8518-014646c519af-brief":["d2707bfac53c4195148f8b693fcc3889d937318857265519bd368dba6019e72f"],"pr-junit-framework-6261-eae66ae90e00-brief":["a1dadcd9039ba42db9cd63e6b1bf63a2a10312ad351c2fd2df17fd0b0ae4ee55"],"pr-pulsar-25988-5088fbc04987-brief":["0869f15b8301329338182ed1e2f5602ed01100818ad87085922617a698bb7d7b"],"pr-resilience4j-2506-a7c08dc8d669-brief":["aa9a88c73dad79635e72598163c46460e937488491eee40388126ffa7244da35"],"pr-vert-x-6112-5bcd79abdd40-brief":["17036d78a352b2942ea3983f1019b66bd1e8d4f1e755a11d3139ac85357cdc33"]},"workspace":"proof-line-proving-45ad0255b641"} -->
<!-- /facts ad0032ad-7ef1-4a38-b793-2096de294906 -->

Curated by the parent on 2026-12-08, against each case's review, `first-attempt.json` and job records. The six
stories agree with those records. What a later fork needs of them is folded into *What round 1's cases teach the
next one* above; each story stays whole in its case's `fork-story.md`.

- **Outcome of the six turns:** T1, T2, T4, T5, T6 and X4 reported; in each the frozen routes explored 0 states and
  the ordinary caller's observations were all as predicted (28, 16, 22, 40, 26 and 20).
- **Corrected:** the first story of the Commons Pool case was superseded by its second (three legs, not two), and
  only the second counts. The stories' open questions (which instruction names a first stop, whether a staged replay
  is a parent witness, whether an attempt is frozen when the line moved in files it never loads) are decided in the
  repair record.
- **Still open from these turns, for whoever takes them up:** the Commons Pool prediction read from the source and
  never registered (a preload whose passivation callback throws leaves its object counted); the maintainer questions
  the reviews list; the two shared-code proposals under the Commons Pool and Vert.x cases' `proposals/` (a publish
  while a job is queued and unseen; class-path entries that are in no bundle).

<!-- /entry ad0032ad-7ef1-4a38-b793-2096de294906 -->

<!-- /entries -->
