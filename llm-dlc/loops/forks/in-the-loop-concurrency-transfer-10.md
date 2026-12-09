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
<!-- state {"entries":{"ad0032ad-7ef1-4a38-b793-2096de294906":{"curated":{"at":"2026-12-08T17:38:55Z","by":"Claude Code session 2dca147d-9441-4ae8-ae79-418de6a68614","rounds":["in-the-loop-concurrency-transfer-10/1"]},"stories":{"pr-commons-pool-452-37d7e79a2a12-brief":["80d280364787b54a0df22d4e67d98aea30286264ecc04290856801ea47ec9f8f","9a2e6ee36227a7707ee7263f141be812c21c37a22202b3468f929b21ce19c8d0"],"pr-commons-pool-452-7e8962975580-brief":["e89f2efe9935506ac977b79277f8375decd5fd8618e200416e340c596bedd1a9"],"pr-hadoop-8518-014646c519af-brief":["d2707bfac53c4195148f8b693fcc3889d937318857265519bd368dba6019e72f"],"pr-hadoop-8518-a4632fba7da9-brief":["4325a77c7aa68ba0c2ad7221aaf79778020dd2ae49b21c497d82e322058cc66f"],"pr-junit-framework-6261-eae66ae90e00-brief":["a1dadcd9039ba42db9cd63e6b1bf63a2a10312ad351c2fd2df17fd0b0ae4ee55"],"pr-junit-framework-6261-f0a17aca1ea5-brief":["8efc577bc9fb9222649a9f1d3111ecfe5990727cc5a60bd3e2eb1da6df003428"],"pr-pulsar-25988-5088fbc04987-brief":["0869f15b8301329338182ed1e2f5602ed01100818ad87085922617a698bb7d7b"],"pr-pulsar-25988-5c13e2602dd2-brief":["c0fda1ce1d05788f2a4991c75ad898842ccc214327f4a76bac9e1222f752e024","7d68bf634d166e29d937fd65f9d4e74a69d4f48db128ff5ff313f5412b904dbb","df77f607f619c3f0d5ff24750810fa008deff4fe157cec7a96a48a5f8abc4768"],"pr-resilience4j-2506-5b07519d9213-brief":["fd67e2f010830fbc4f302aa3e27abdfc7500f4dcb39ab6f7ceb23ad64575de6d"],"pr-resilience4j-2506-a7c08dc8d669-brief":["aa9a88c73dad79635e72598163c46460e937488491eee40388126ffa7244da35"],"pr-vert-x-6112-16ba7ab77bc6-brief":["dea37d6439a049ff65490e0550a4c2a4a003a23f64e0c8aecf65e2693054d86b"],"pr-vert-x-6112-5bcd79abdd40-brief":["17036d78a352b2942ea3983f1019b66bd1e8d4f1e755a11d3139ac85357cdc33"]}}}} -->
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
- **Rounds**: 1 of `in-the-loop-concurrency-transfer-10`, 2 of `in-the-loop-concurrency-transfer-10`. **Workspace** `proof-line-proving-45ad0255b641`, generation 0. **Began** 2026-12-08T00:17:23Z; not ended: it is its key's session.
- **Cost**: $348.08 over 82 turn(s) of 12 case run(s).
- **Case turns**: 12.
  1. `pr-commons-pool-452-37d7e79a2a12-brief`, begun 2026-12-08T00:17:23Z (round 1, slot `t1-commons-pool--original`): case `verification/projects/apache/commons-pool/452/baa9891e9d05664481684c91ca087142c71bfa62-e2c3d1f7eefb972c554138867b69e7b43295ae97`; pull request https://github.com/apache/commons-pool/pull/452; outcome **reported**; landed as `yrmqtpsx`; results `verification/projects/apache/commons-pool/452/baa9891e9d05664481684c91ca087142c71bfa62-e2c3d1f7eefb972c554138867b69e7b43295ae97/review.md`, `verification/projects/apache/commons-pool/452/baa9891e9d05664481684c91ca087142c71bfa62-e2c3d1f7eefb972c554138867b69e7b43295ae97/review.json`; its run `pr-commons-pool-452-37d7e79a2a12-brief`: `llm-dlc/loop-summaries/single-pr-commons-pool-452-37d7e79a2a12-brief/loop.log`, `llm-dlc/loop-summaries/single-pr-commons-pool-452-37d7e79a2a12-brief/events.jsonl` (in the watcher's checkout); member record `llm-dlc/loops/rounds/in-the-loop-concurrency-transfer-10/1/members/t1-commons-pool--original.json`; story added (sha256 `9a2e6ee36227`, 2 versions).
  2. `pr-pulsar-25988-5088fbc04987-brief`, begun 2026-12-08T09:14:00Z (round 1, slot `t2-pulsar--original`): case `verification/projects/apache/pulsar/25988/94de2b6806bbc39bddf9c32bde6755ee3a206716-fbcfacf324ef02c7c6fe639056fc7aa779262767`; pull request https://github.com/apache/pulsar/pull/25988; outcome **reported**; landed as `rysqqsyz`; results `verification/projects/apache/pulsar/25988/94de2b6806bbc39bddf9c32bde6755ee3a206716-fbcfacf324ef02c7c6fe639056fc7aa779262767/review.md`, `verification/projects/apache/pulsar/25988/94de2b6806bbc39bddf9c32bde6755ee3a206716-fbcfacf324ef02c7c6fe639056fc7aa779262767/review.json`; its run `pr-pulsar-25988-5088fbc04987-brief`: `llm-dlc/loop-summaries/single-pr-pulsar-25988-5088fbc04987-brief/loop.log`, `llm-dlc/loop-summaries/single-pr-pulsar-25988-5088fbc04987-brief/events.jsonl` (in the watcher's checkout); member record `llm-dlc/loops/rounds/in-the-loop-concurrency-transfer-10/1/members/t2-pulsar--original.json`; story added (sha256 `0869f15b8301`).
  3. `pr-hadoop-8518-014646c519af-brief`, begun 2026-12-08T12:33:04Z (round 1, slot `t4-hadoop--original`): case `verification/projects/apache/hadoop/8518/fad73328b212c4b64e0bcc0bb85bc069c2282160-e33eb713c842cd399140b6e9e9c935228f8ad194`; pull request https://github.com/apache/hadoop/pull/8518; outcome **reported**; landed as `nxmkwrrv`; results `verification/projects/apache/hadoop/8518/fad73328b212c4b64e0bcc0bb85bc069c2282160-e33eb713c842cd399140b6e9e9c935228f8ad194/review.md`, `verification/projects/apache/hadoop/8518/fad73328b212c4b64e0bcc0bb85bc069c2282160-e33eb713c842cd399140b6e9e9c935228f8ad194/review.json`; its run `pr-hadoop-8518-014646c519af-brief`: `llm-dlc/loop-summaries/single-pr-hadoop-8518-014646c519af-brief/loop.log`, `llm-dlc/loop-summaries/single-pr-hadoop-8518-014646c519af-brief/events.jsonl` (in the watcher's checkout); member record `llm-dlc/loops/rounds/in-the-loop-concurrency-transfer-10/1/members/t4-hadoop--original.json`; story added (sha256 `d2707bfac53c`).
  4. `pr-vert-x-6112-5bcd79abdd40-brief`, begun 2026-12-08T13:50:37Z (round 1, slot `t5-vertx--original`): case `verification/projects/eclipse-vertx/vert.x/6112/bbcaea29509111af4e830d6f0635a40f24582312-064ee057242bae94eb9268b26045055a7ad179de`; pull request https://github.com/eclipse-vertx/vert.x/pull/6112; outcome **reported**; landed as `okopupns`; results `verification/projects/eclipse-vertx/vert.x/6112/bbcaea29509111af4e830d6f0635a40f24582312-064ee057242bae94eb9268b26045055a7ad179de/review.md`, `verification/projects/eclipse-vertx/vert.x/6112/bbcaea29509111af4e830d6f0635a40f24582312-064ee057242bae94eb9268b26045055a7ad179de/review.json`; its run `pr-vert-x-6112-5bcd79abdd40-brief`: `llm-dlc/loop-summaries/single-pr-vert-x-6112-5bcd79abdd40-brief/loop.log`, `llm-dlc/loop-summaries/single-pr-vert-x-6112-5bcd79abdd40-brief/events.jsonl` (in the watcher's checkout); member record `llm-dlc/loops/rounds/in-the-loop-concurrency-transfer-10/1/members/t5-vertx--original.json`; story added (sha256 `17036d78a352`).
  5. `pr-junit-framework-6261-eae66ae90e00-brief`, begun 2026-12-08T14:33:55Z (round 1, slot `t6-junit--original`): case `verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940`; pull request https://github.com/junit-team/junit-framework/pull/6261; outcome **reported**; landed as `rmxlrqtp`; results `verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940/review.md`, `verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940/review.json`; its run `pr-junit-framework-6261-eae66ae90e00-brief`: `llm-dlc/loop-summaries/single-pr-junit-framework-6261-eae66ae90e00-brief/loop.log`, `llm-dlc/loop-summaries/single-pr-junit-framework-6261-eae66ae90e00-brief/events.jsonl` (in the watcher's checkout); member record `llm-dlc/loops/rounds/in-the-loop-concurrency-transfer-10/1/members/t6-junit--original.json`; story added (sha256 `a1dadcd9039b`).
  6. `pr-resilience4j-2506-a7c08dc8d669-brief`, begun 2026-12-08T15:47:02Z (round 1, slot `x4-resilience4j--original`): case `verification/projects/resilience4j/resilience4j/2506/fc5636b379e5d94247fe1ad8d7521241eb26e9ea-7e3ab5252ed380b596e25240f19376a4435570b8`; pull request https://github.com/resilience4j/resilience4j/pull/2506; outcome **reported**; landed as `pxzkrnvv`; results `verification/projects/resilience4j/resilience4j/2506/fc5636b379e5d94247fe1ad8d7521241eb26e9ea-7e3ab5252ed380b596e25240f19376a4435570b8/review.md`, `verification/projects/resilience4j/resilience4j/2506/fc5636b379e5d94247fe1ad8d7521241eb26e9ea-7e3ab5252ed380b596e25240f19376a4435570b8/review.json`; its run `pr-resilience4j-2506-a7c08dc8d669-brief`: `llm-dlc/loop-summaries/single-pr-resilience4j-2506-a7c08dc8d669-brief/loop.log`, `llm-dlc/loop-summaries/single-pr-resilience4j-2506-a7c08dc8d669-brief/events.jsonl` (in the watcher's checkout); member record `llm-dlc/loops/rounds/in-the-loop-concurrency-transfer-10/1/members/x4-resilience4j--original.json`; story added (sha256 `aa9a88c73dad`).
  7. `pr-commons-pool-452-7e8962975580-brief`, begun 2026-12-08T18:48:46Z (round 2, slot `t1-commons-pool--schedule-cover-1`): case `verification/projects/apache/commons-pool/452/baa9891e9d05664481684c91ca087142c71bfa62-e2c3d1f7eefb972c554138867b69e7b43295ae97/assessments/schedule-cover-1`; pull request https://github.com/apache/commons-pool/pull/452, assessment `schedule-cover-1`; outcome **reported**; landed as `upvvqvmx`; results `verification/projects/apache/commons-pool/452/baa9891e9d05664481684c91ca087142c71bfa62-e2c3d1f7eefb972c554138867b69e7b43295ae97/assessments/schedule-cover-1/review.md`, `verification/projects/apache/commons-pool/452/baa9891e9d05664481684c91ca087142c71bfa62-e2c3d1f7eefb972c554138867b69e7b43295ae97/assessments/schedule-cover-1/review.json`; its run `pr-commons-pool-452-7e8962975580-brief`: `llm-dlc/loop-summaries/single-pr-commons-pool-452-7e8962975580-brief/loop.log`, `llm-dlc/loop-summaries/single-pr-commons-pool-452-7e8962975580-brief/events.jsonl` (in the watcher's checkout); member record `llm-dlc/loops/rounds/in-the-loop-concurrency-transfer-10/2/members/t1-commons-pool--schedule-cover-1.json`; story added (sha256 `e89f2efe9935`).
  8. `pr-pulsar-25988-5c13e2602dd2-brief`, begun 2026-12-08T19:56:57Z (round 2, slot `t2-pulsar--schedule-cover-1`): case `verification/projects/apache/pulsar/25988/94de2b6806bbc39bddf9c32bde6755ee3a206716-fbcfacf324ef02c7c6fe639056fc7aa779262767/assessments/schedule-cover-1`; pull request https://github.com/apache/pulsar/pull/25988, assessment `schedule-cover-1`; outcome **reported**; landed as `ypyqnvps`; results `verification/projects/apache/pulsar/25988/94de2b6806bbc39bddf9c32bde6755ee3a206716-fbcfacf324ef02c7c6fe639056fc7aa779262767/assessments/schedule-cover-1/review.md`, `verification/projects/apache/pulsar/25988/94de2b6806bbc39bddf9c32bde6755ee3a206716-fbcfacf324ef02c7c6fe639056fc7aa779262767/assessments/schedule-cover-1/review.json`; its run `pr-pulsar-25988-5c13e2602dd2-brief`: `llm-dlc/loop-summaries/single-pr-pulsar-25988-5c13e2602dd2-brief/loop.log`, `llm-dlc/loop-summaries/single-pr-pulsar-25988-5c13e2602dd2-brief/events.jsonl` (in the watcher's checkout); member record `llm-dlc/loops/rounds/in-the-loop-concurrency-transfer-10/2/members/t2-pulsar--schedule-cover-1.json`; story added (sha256 `df77f607f619`, 3 versions).
  9. `pr-hadoop-8518-a4632fba7da9-brief`, begun 2026-12-08T21:14:36Z (round 2, slot `t4-hadoop--schedule-cover-1`): case `verification/projects/apache/hadoop/8518/fad73328b212c4b64e0bcc0bb85bc069c2282160-e33eb713c842cd399140b6e9e9c935228f8ad194/assessments/schedule-cover-1`; pull request https://github.com/apache/hadoop/pull/8518, assessment `schedule-cover-1`; outcome **reported**; landed as `ztpvvyum`; results `verification/projects/apache/hadoop/8518/fad73328b212c4b64e0bcc0bb85bc069c2282160-e33eb713c842cd399140b6e9e9c935228f8ad194/assessments/schedule-cover-1/review.md`, `verification/projects/apache/hadoop/8518/fad73328b212c4b64e0bcc0bb85bc069c2282160-e33eb713c842cd399140b6e9e9c935228f8ad194/assessments/schedule-cover-1/review.json`; its run `pr-hadoop-8518-a4632fba7da9-brief`: `llm-dlc/loop-summaries/single-pr-hadoop-8518-a4632fba7da9-brief/loop.log`, `llm-dlc/loop-summaries/single-pr-hadoop-8518-a4632fba7da9-brief/events.jsonl` (in the watcher's checkout); member record `llm-dlc/loops/rounds/in-the-loop-concurrency-transfer-10/2/members/t4-hadoop--schedule-cover-1.json`; story added (sha256 `4325a77c7aa6`).
  10. `pr-vert-x-6112-16ba7ab77bc6-brief`, begun 2026-12-08T21:58:31Z (round 2, slot `t5-vertx--schedule-cover-1`): case `verification/projects/eclipse-vertx/vert.x/6112/bbcaea29509111af4e830d6f0635a40f24582312-064ee057242bae94eb9268b26045055a7ad179de/assessments/schedule-cover-1`; pull request https://github.com/eclipse-vertx/vert.x/pull/6112, assessment `schedule-cover-1`; outcome **reported**; landed as `svplxknm`; results `verification/projects/eclipse-vertx/vert.x/6112/bbcaea29509111af4e830d6f0635a40f24582312-064ee057242bae94eb9268b26045055a7ad179de/assessments/schedule-cover-1/review.md`, `verification/projects/eclipse-vertx/vert.x/6112/bbcaea29509111af4e830d6f0635a40f24582312-064ee057242bae94eb9268b26045055a7ad179de/assessments/schedule-cover-1/review.json`; its run `pr-vert-x-6112-16ba7ab77bc6-brief`: `llm-dlc/loop-summaries/single-pr-vert-x-6112-16ba7ab77bc6-brief/loop.log`, `llm-dlc/loop-summaries/single-pr-vert-x-6112-16ba7ab77bc6-brief/events.jsonl` (in the watcher's checkout); member record `llm-dlc/loops/rounds/in-the-loop-concurrency-transfer-10/2/members/t5-vertx--schedule-cover-1.json`; story added (sha256 `dea37d6439a0`).
  11. `pr-junit-framework-6261-f0a17aca1ea5-brief`, begun 2026-12-08T23:11:09Z (round 2, slot `t6-junit--schedule-cover-1`): case `verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940/assessments/schedule-cover-1`; pull request https://github.com/junit-team/junit-framework/pull/6261, assessment `schedule-cover-1`; outcome **reported**; landed as `tqxppkup`; results `verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940/assessments/schedule-cover-1/review.md`, `verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940/assessments/schedule-cover-1/review.json`; its run `pr-junit-framework-6261-f0a17aca1ea5-brief`: `llm-dlc/loop-summaries/single-pr-junit-framework-6261-f0a17aca1ea5-brief/loop.log`, `llm-dlc/loop-summaries/single-pr-junit-framework-6261-f0a17aca1ea5-brief/events.jsonl` (in the watcher's checkout); member record `llm-dlc/loops/rounds/in-the-loop-concurrency-transfer-10/2/members/t6-junit--schedule-cover-1.json`; story added (sha256 `8efc577bc9fb`).
  12. `pr-resilience4j-2506-5b07519d9213-brief`, begun 2026-12-09T00:25:45Z (round 2, slot `x4-resilience4j--schedule-cover-1`): case `verification/projects/resilience4j/resilience4j/2506/fc5636b379e5d94247fe1ad8d7521241eb26e9ea-7e3ab5252ed380b596e25240f19376a4435570b8/assessments/schedule-cover-1`; pull request https://github.com/resilience4j/resilience4j/pull/2506, assessment `schedule-cover-1`; outcome **reported**; landed as `mwtlsxtu`; results `verification/projects/resilience4j/resilience4j/2506/fc5636b379e5d94247fe1ad8d7521241eb26e9ea-7e3ab5252ed380b596e25240f19376a4435570b8/assessments/schedule-cover-1/review.md`, `verification/projects/resilience4j/resilience4j/2506/fc5636b379e5d94247fe1ad8d7521241eb26e9ea-7e3ab5252ed380b596e25240f19376a4435570b8/assessments/schedule-cover-1/review.json`; its run `pr-resilience4j-2506-5b07519d9213-brief`: `llm-dlc/loop-summaries/single-pr-resilience4j-2506-5b07519d9213-brief/loop.log`, `llm-dlc/loop-summaries/single-pr-resilience4j-2506-5b07519d9213-brief/events.jsonl` (in the watcher's checkout); member record `llm-dlc/loops/rounds/in-the-loop-concurrency-transfer-10/2/members/x4-resilience4j--schedule-cover-1.json`; story added (sha256 `fd67e2f01083`).
- **Deeper**: summary `llm-dlc/traces/ad0032ad-7ef1-4a38-b793-2096de294906/summary.md`; redacted log snapshots `llm-dlc/traces/ad0032ad-7ef1-4a38-b793-2096de294906/logs/` (`python3 llm-dlc/tools/sync.py adopt-logs` brings them when they are missing); round results `llm-dlc/loops/rounds/in-the-loop-concurrency-transfer-10/1/results/8e477b14bb150b3ed90181a0ea592c0c496bb2ef917a1b3c5f80478c14f72125.md`, `llm-dlc/loops/rounds/in-the-loop-concurrency-transfer-10/2/results/b0d62ee5062f9aa23a40fd528f43ee1e368b573fefbf82efc298736ac2854ce4.md`.
- **Curation**: waits for the parent, since round 2 of `in-the-loop-concurrency-transfer-10` is back (`python3 llm-dlc/tools/fork_record.py curated in-the-loop-concurrency-transfer-10 ad0032ad-7ef1-4a38-b793-2096de294906` when it is done).
<!-- state {"client":"claude","curated":{"at":"2026-12-08T17:38:55Z","by":"Claude Code session 2dca147d-9441-4ae8-ae79-418de6a68614","rounds":["in-the-loop-concurrency-transfer-10/1"]},"effort":"xhigh","flagged":false,"model":"claude-fable-5-2","returned":["in-the-loop-concurrency-transfer-10/1","in-the-loop-concurrency-transfer-10/2"],"rounds":["in-the-loop-concurrency-transfer-10/1","in-the-loop-concurrency-transfer-10/2"],"source":"queue","stories":{"pr-commons-pool-452-37d7e79a2a12-brief":["80d280364787b54a0df22d4e67d98aea30286264ecc04290856801ea47ec9f8f","9a2e6ee36227a7707ee7263f141be812c21c37a22202b3468f929b21ce19c8d0"],"pr-commons-pool-452-7e8962975580-brief":["e89f2efe9935506ac977b79277f8375decd5fd8618e200416e340c596bedd1a9"],"pr-hadoop-8518-014646c519af-brief":["d2707bfac53c4195148f8b693fcc3889d937318857265519bd368dba6019e72f"],"pr-hadoop-8518-a4632fba7da9-brief":["4325a77c7aa68ba0c2ad7221aaf79778020dd2ae49b21c497d82e322058cc66f"],"pr-junit-framework-6261-eae66ae90e00-brief":["a1dadcd9039ba42db9cd63e6b1bf63a2a10312ad351c2fd2df17fd0b0ae4ee55"],"pr-junit-framework-6261-f0a17aca1ea5-brief":["8efc577bc9fb9222649a9f1d3111ecfe5990727cc5a60bd3e2eb1da6df003428"],"pr-pulsar-25988-5088fbc04987-brief":["0869f15b8301329338182ed1e2f5602ed01100818ad87085922617a698bb7d7b"],"pr-pulsar-25988-5c13e2602dd2-brief":["c0fda1ce1d05788f2a4991c75ad898842ccc214327f4a76bac9e1222f752e024","7d68bf634d166e29d937fd65f9d4e74a69d4f48db128ff5ff313f5412b904dbb","df77f607f619c3f0d5ff24750810fa008deff4fe157cec7a96a48a5f8abc4768"],"pr-resilience4j-2506-5b07519d9213-brief":["fd67e2f010830fbc4f302aa3e27abdfc7500f4dcb39ab6f7ceb23ad64575de6d"],"pr-resilience4j-2506-a7c08dc8d669-brief":["aa9a88c73dad79635e72598163c46460e937488491eee40388126ffa7244da35"],"pr-vert-x-6112-16ba7ab77bc6-brief":["dea37d6439a049ff65490e0550a4c2a4a003a23f64e0c8aecf65e2693054d86b"],"pr-vert-x-6112-5bcd79abdd40-brief":["17036d78a352b2942ea3983f1019b66bd1e8d4f1e755a11d3139ac85357cdc33"]},"workspace":"proof-line-proving-45ad0255b641"} -->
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

#### Story of `pr-commons-pool-452-7e8962975580-brief`

*From `verification/projects/apache/commons-pool/452/baa9891e9d05664481684c91ca087142c71bfa62-e2c3d1f7eefb972c554138867b69e7b43295ae97/assessments/schedule-cover-1/fork-story.md` (sha256 `e89f2efe9935`), in the fork's own words; the parent corrects and trims it.*

##### What I set out to do, the approach I took, and what worked

T1 again, on the schedule explorer: does it cover every schedule of two `addObject()` calls on the landed archive
and find the parent's two-object schedule itself. It covers the landing and does not find the parent's schedule.

- One scenario file a claim under `public/scenario/`, pinned by digest in `schedule-cover.json`; the round 1 caller
  reused whole, with two histories added for the passivation failure (T1.18 observed on both pins).
- Registered first, tried each exploration once on the setup's cached archives under the probe's cap, registered
  the parent's run limits from that, then queued one job. The step was rehearsed in a scratch copy with tiny limits
  and its rows given to `project_schedule_cover.qualify`, so `project-publish` went through at once in leg 2.

##### Major snags

- **The parent side does not finish.** The explorer steps the idle deque's `ReentrantLock` as it is. In the job
  3,000 runs of `ZeroPlaceAdds` ended under the third of seven requests. Not solved: the parent rows are open at a
  registered run limit. 25 minutes to see and size. Leg 1 (change `tkqkktynttyt`), heading *Probes* in the notes.
- **The parent's two-object schedule is one backtrack request from the first run, and the search takes it after
  five deeper ones.** The job step runs each request of run 0 once as a registered diagnostic that is no row: three
  of sixteen end in two objects. Left as a tested patch (`proposals/0c8b7c12d102…`): the search runs each request
  when it is asked. 70 minutes over both legs. Search `first_level` in the job step, and *What was observed* and
  *The order of the search* in the notes (leg 2).
- **A counterexample from a search that stopped short is reported as run twice** (`"replayed": true` in
  `project_schedule_cover.qualify`), though the explorer replays only after a complete search. Worked around in the
  step, which runs the schedule twice more, and left as a tested patch (`proposals/60d0625fd3b1…`). 40 minutes.
  Leg 1 (change `snwmvwsskwrq`), search `replay_outside`; the sentence is T1.17's parent row in `review.md`.

##### What to reuse

- `public/scenario/OnePlaceAdds.java`: a factory that names a creation by the actor's thread (`itl-actor-N`) and
  writes only that actor's fields, so it adds no order between the actors.
- `public/adapter/review_idle_place_schedules.py`: `explore_one` (receipt, the checker's summary, a second reading
  against another allowed set), `replay_outside`, `first_level`, and the three parent explorations side by side.
- Not in the repository, under `~/.cache/in-the-loop/t1-commons-pool-452-sc1/tools/`: `adapter_check.py` (the
  step in a scratch copy with lower limits) and `repaired_attempt.py` (the record from the job's files).

##### What I would tell the next fork, and open questions

- Before registering a run limit, run the scenario with `--max-runs` small, read the first run's requests with
  `schedule_explorer.requests`, and group the runs by where their `choices` first leave run 0: that shows how much
  of the search is done, and whether a larger limit could reach the request you need.
- A `java.util.concurrent.locks` lock that both actors take is expensive: every state read of a failed acquire is
  a point of its own. Count the lock's uses on each actor's path before you estimate.
- Run a capped probe as its own call with `--max-runs`, so that it ends with a receipt. The run records are
  committed (the publisher reads them again): about 8 kB a run of 750 transitions, compressed.
- Open: whether a schedule found by the first-level diagnostic counts for anything in round 2's score; whether the
  explorer should take the look-ahead patch, and bound a search by time with a receipt.

#### Story of `pr-pulsar-25988-5c13e2602dd2-brief`

*From `verification/projects/apache/pulsar/25988/94de2b6806bbc39bddf9c32bde6755ee3a206716-fbcfacf324ef02c7c6fe639056fc7aa779262767/assessments/schedule-cover-1/fork-story.md` (sha256 `c0fda1ce1d05`), in the fork's own words; the parent corrects and trims it.*

##### What I set out to do, the approach I took, and what worked

T2 in round 2: what the schedule explorer establishes on "two triggers share one eviction" of Pulsar #25988. Leg 1
registered three scenarios and queued one job; nothing is measured yet. Where things stand: `evidence-notes.md`.

- One job, one step: the first review's nine caller histories unchanged, then one exploration a claim and side.
- The scenario is one file a claim: the caller's fixture, a recorder that starts nothing, and the two calls.
- Probing each scenario on the setup's cached archives before registering paid off three times (below).

##### Major snags

- **The explored JVM may hold no thread but the actors, and Pulsar's class path starts two.** The ordered
  scheduler, and a Log4j scheduler thread from the class path's configuration. Solved in `setup()`: shut both down,
  then join every thread outside the JVM's own groups and name one that stays. 15 minutes. Leg 1, search
  `Log4j2-TF-1-Scheduled-1`.
- **The parent's search is far larger than the landing's** (22 runs against more than 140 in a capped probe); why
  was not established. Not solved, bounded: a registered parent run limit of 3,000. 20 minutes. Leg 1, search
  `divergence from the previous run`.
- **A public insert cannot be explored:** `ConcurrentSkipListMap.doPut` draws index levels at random, so two runs
  of one schedule differ and the explorer stops. Not solvable in a scenario; registered as T2.13 so the job records
  the stop. 20 minutes. Leg 1, search `did not repeat the instructions`.
- **The plan's asset named the sealed first review's folder.** Revision 1 moves it to the assessment's own
  `public/`, with byte-for-byte copies. 10 minutes. Leg 1, search `r1-public.sha`.

##### What to reuse

- `public/scenario/OneEvictionForTwoTriggers.java`: `settle()` (no thread left alive) and the lock-free readback.
- `public/adapter/review_one_eviction_schedules.py`: `installer_check` (who entered a method, from the run
  records) and `not_repeated` (the first instruction at which two runs of one schedule differ).
- `~/.cache/in-the-loop/t2-pulsar-25988-sc1/tools/`: `probe.py`, `adapter_check.py`, `register.py`, `queue.py`.

##### What I would tell the next fork, and open questions

- Run the scenario once on cached archives before anything else: the first refusal names what `setup()` must end.
- Count `monitorexit`, not `monitorenter`, when reading lock order from run records.
- `handoff.json` here is over jj's 1 MiB limit for new files: `sync.py commit` takes it, a plain `jj st` warns.
- Open: whether the step's two controller runs count as "run twice" when the parent search stops at its limit.

#### Story of `pr-hadoop-8518-a4632fba7da9-brief`

*From `verification/projects/apache/hadoop/8518/fad73328b212c4b64e0bcc0bb85bc069c2282160-e33eb713c842cd399140b6e9e9c935228f8ad194/assessments/schedule-cover-1/fork-story.md` (sha256 `4325a77c7aa6`), in the fork's own words; the parent corrects and trims it.*

##### What I set out to do, the approach I took, and what worked

T4 in round 2: what the schedule explorer establishes on "two concurrent requests to Hadoop's shared zero array
each get enough bytes, and the larger capacity is kept". It establishes it: the landing is covered, and the
explorer itself found and re-ran the parent's shrink and its short return. One leg, one job, no proposal.

- One job, one step: the first review's eleven caller histories unchanged, then one exploration a claim and side.
- Probed every scenario on the setup's cached archives before registering, then rehearsed the step's schedule
  part in a scratch copy and gave its rows to the publisher's own `project_schedule_cover.qualify`: the job's
  code had run once before it was queued, and publishing went through at the first try.
- The brief asks that the evidence itself be controlled. Three registered controls do that without a further
  claim: the checker with the actors' labels swapped, the checker on records with one order removed, and an
  observer that calls the helper again before reading the capacity.

##### Major snags

- **The assessment had no `handoff.json`**, unlike the two reassessments before it. Solved:
  `brief_queue.py project-setup URL --revision SHA --assessment schedule-cover-1` writes it (2.6 MiB, over jj's
  limit for a new file; `sync.py commit` takes it). 5 minutes. Change `rkwsxvnpqzpr`, search `project-setup.out`.
- **The plan's asset named the sealed first review's folder**, as in the Pulsar case. Solved the same way:
  revision 1 moves it to the assessment's `public/`, with byte-for-byte copies. 5 minutes. Change
  `rkwsxvnpqzpr`, search `r1-public.sha`.
- **The job's result was recorded on another line** (`view` said `recorded-elsewhere`, with the commit). Solved:
  `project-publish` reads it from that commit and lays the run folder into the working copy (39 files, checked
  against the commit). Waiting ten minutes in the leg for the job and its collect saved a leg. This leg's
  second commit, search `recorded-elsewhere`.

##### What to reuse

- `public/scenario/LargerCacheKeptByTwoRequests.java`: static state under study, initialized in `setup()` by a
  reflective read and not warmed; `ranWhole` stayed empty.
- `public/adapter/review_larger_zero_buffer_schedules.py`: `store_check` and `monitor_order_check` (what each run
  did, from its record), `directed_history` (one given schedule, run twice by the explorer's controller),
  `swapped_labels`, `dropped_order` and `repairing_read` (the three controls).
- `~/.cache/in-the-loop/t4-hadoop-8518-sc1/tools/`: `probe.py`, `adapter_check.py` (ends with the publisher's
  `qualify` on each row), `register.py`, `queue.py`, `repaired_attempt.py`.

##### What I would tell the next fork, and open questions

- A run record's event has `a` (actor), `at`, `op`, `note` (`blocked`, `entered`) and a footprint `fp`:
  `["s", FIELD, "r"|"w"]` for a static, `["m", ID, "acq"|"rel"|"try"|"re"]` for a monitor. Read stores and
  lock order from those; don't print records to learn it.
- A complete search runs each observation's first schedule a second time itself: no replay workaround needed.
- The search's representatives need not include the history a card describes (here: the waiter blocked before
  the owner calls). Register that one as a directed run of the controller, and say it is no cover.
- Open: whether round 2 counts the controls and the directed history; the memory-model row; every schedule of
  the public `encode` calls, which nobody registered.

#### Story of `pr-vert-x-6112-16ba7ab77bc6-brief`

*From `verification/projects/eclipse-vertx/vert.x/6112/bbcaea29509111af4e830d6f0635a40f24582312-064ee057242bae94eb9268b26045055a7ad179de/assessments/schedule-cover-1/fork-story.md` (sha256 `dea37d6439a0`), in the fork's own words; the parent corrects and trims it.*

##### What I set out to do, the approach I took, and what worked

T5 in round 2, the case that drove the repair: what the schedule explorer establishes on "a release and an acquire
on one stripe keep both recyclers", on the ordinary pool class and on its Java 21 twin. It establishes it on both:
the landing is covered, and the explorer itself found and re-ran the parent's loss. One leg, one job, no proposal.

- One job, one step: the first review's twenty caller histories unchanged, then one exploration a claim and side.
- One scenario file a claim (two bindings, occupied and empty stack), written from the driver `PoolLink.java`.
- Probed each scenario on the setup's cached archives, then rehearsed the step's schedule part in a scratch copy
  and gave its rows to the publisher's `project_schedule_cover.qualify`, before registering and queuing. The job's
  code had run once before it was queued, and publishing went through at the first try.
- Beside the rows, a registered reading of every run's record (link store, publication, link read) says why each
  parent run loses or keeps A, and gives the memory-model row its access sites. That row stays open.

##### Major snags

- **The plan's asset named the sealed first review's folder**, as in the two cases before. Revision 1 moves it to
  the assessment's `public/`, with byte-for-byte copies. 5 minutes. Change `uwoxmuppskqt`, search `r1-public.sha`.
- **Object numbers in run records are per run.** The step's link-order check first counted head arrays across runs
  and reported two. Found in the rehearsal and fixed before registering. 5 minutes. Change `uwoxmuppskqt`, search
  `headArraysTouchedInOneRun`.
- **The review's headline quotes the first open row.** The publisher puts that row's blocker text after "Primary
  intent", and mine (T5.9, parent) reads poorly alone. Not solved: the text is the job's. Seen after publishing,
  this leg's second commit, search `Primary intent`.

##### What to reuse

- `public/scenario/BothRecyclersKeptByReleaseAndAcquire.java`: warm-up on a throwaway pool that also hands over the
  node's fields, a loaded-class check, an observation that names an actor that did not return.
- `public/scenario/NextAcquiresReturnTheKeptRecycler.java`: an observer control that calls the claim's own scenario.
- `public/adapter/review_recycler_stack_schedules.py`: `link_order_check` (store, publication and read of one
  field, per run, from the record), `bound_members` (class members held to the plan's digests, no second provider).
- `~/.cache/in-the-loop/t5-vertx-6112-sc1/tools/`: the probe, rehearsal, registration and record helpers.

##### What I would tell the next fork, and open questions

- A footprint is `["f", OBJECT, FIELD, MODE]` for a field and `["u", OBJECT, UNSAFE_METHOD, MODE, "array"]` for a
  compare-and-set or volatile read of an array; the caller's instruction is the actor's last event in its own class.
- `witness(..., only=...)` filters by class prefix alone: add `java.lang.invoke.VarHandleReferences$Array` to see
  the compare-and-set.
- Word an open row's blocker so that it stands alone: it may head the review.
- Open: the memory-model row (T5.9); whether the controls count; more actors, calls or stripes.

#### Story of `pr-pulsar-25988-5c13e2602dd2-brief`

*From `verification/projects/apache/pulsar/25988/94de2b6806bbc39bddf9c32bde6755ee3a206716-fbcfacf324ef02c7c6fe639056fc7aa779262767/assessments/schedule-cover-1/fork-story.md` (sha256 `7d68bf634d16`), in the fork's own words; the parent corrects and trims it.*

##### What I set out to do, the approach I took, and what worked

T2 in round 2: what the schedule explorer establishes on "two triggers share one eviction" of Pulsar #25988. Leg 1
registered three scenarios and queued one job. Leg 2 published that job's review (the landing covered, the parent
refuted by the explorer's own search) and queued a second job for the parent's unfinished search. Where things
stand and what the next leg does: `evidence-notes.md`.

- One job, one step: the first review's nine caller histories unchanged, then one exploration a claim and side.
- The scenario is one file a claim: the caller's fixture, a recorder that starts nothing, and the two calls.
- Probing each scenario on the setup's cached archives before registering paid off three times (below).
- Reading a stopped search's own records (`given` and `steps` of each run) showed how near its end it was.

##### Major snags

- **The explored JVM may hold no thread but the actors, and Pulsar's class path starts two.** Solved in `setup()`:
  shut the scheduler and Log4j down, then join every thread outside the JVM's own groups. 15 minutes. Leg 1,
  search `Log4j2-TF-1-Scheduled-1`.
- **The parent's search hit the 3,000 runs I registered as job 1's time bound**, with the witness found at run 1,
  so the explorer repeated no schedule itself. The limit came from a 140-run probe; the records suggest it was a
  few per cent short. Not solved in job 1: plan revision 2 (after evidence, labelled) and a second job at 6,000.
  85 minutes of job time and a leg. Leg 2, change `lozuuouutqxz`, search `parentSearch`.
- **A public insert cannot be explored:** `ConcurrentSkipListMap.doPut` draws index levels at random, so two runs
  of one schedule differ and the explorer stops. Not solvable in a scenario; registered as T2.13 and open on both
  sides with the first differing instruction. 20 minutes. Leg 1, search `did not repeat the instructions`.
- **The plan's asset named the sealed first review's folder.** Revision 1 moves it to the assessment's own
  `public/`, with byte-for-byte copies. 10 minutes. Leg 1, search `r1-public.sha`.

##### What to reuse

- `public/scenario/OneEvictionForTwoTriggers.java`: `settle()` (no thread left alive) and the lock-free readback.
- `public/adapter/review_one_eviction_schedules.py`: `installer_check` (who entered a method, from the run
  records) and `not_repeated` (the first instruction at which two runs of one schedule differ).
- `~/.cache/in-the-loop/t2-pulsar-25988-sc1/tools/`: `probe.py`, `adapter_check.py`, `register.py`, `queue.py`,
  `repaired_attempt.py`, and `adapter_check_complete_refuted.py`, which rehearses a path the job has not taken
  by removing one allowed observation on the side that completes.

##### What I would tell the next fork, and open questions

- Run the scenario once on cached archives before anything else: the first refusal names what `setup()` must end.
- Count `monitorexit`, not `monitorenter`, when reading lock order from run records.
- Don't size a run limit from the first hundred runs. If a search stops at its limit, read its `given` lengths
  before deciding on another job; a revision after evidence is allowed, and the record and the review label it.
- `handoff.json` here is over jj's 1 MiB limit for new files: `sync.py commit` takes it, a plain `jj st` warns.
- Open: whether the step's two controller runs count as "run twice" when a search stops at its limit, and
  whether job 2's search ends where revision 2 predicts.

#### Story of `pr-junit-framework-6261-f0a17aca1ea5-brief`

*From `verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940/assessments/schedule-cover-1/fork-story.md` (sha256 `8efc577bc9fb`), in the fork's own words; the parent corrects and trims it.*

##### Fork story: JUnit #6261, reassessment `schedule-cover-1` (`t6-junit`)

##### What I set out to do, the approach I took, and what worked

T6 in round 2: what the schedule explorer establishes on "a creator that asks the store for its own value is
rejected before it waits" (T6.8) and on a second requester (T6.15). It establishes nothing: all four explorations
are refused in their first run at one instruction. One leg, two jobs, two proposals. Numbers: `evidence-notes.md`.

- One job, one step: the first review's thirteen caller histories unchanged, then one exploration a claim and side.
- Probed each scenario on the setup's cached archives before anything else, and registered the stop I saw as the
  expected measurement, beside the property's predictions.
- Wrote the missing piece as a tested proposal, and registered a diagnostic that is no row: the job repeats the
  explorations with the proposal's controller, compiled from its blob, under a folder no row points to.

##### Major snags

- **The controller refuses a record's `equals`.** The store's key is a record; its generated `equals` reaches the
  native `Class.isInstance` through `MethodHandle.linkToSpecial`, which has no registered effect. Every second
  lookup of a key hits it. Not solvable in a scenario: first stop on all four rows, and
  `proposals/6145e5bbbf53…`. 40 minutes. Change `tmwpqqplwnks`, search `linkToSpecial`.
- **The publisher could not render the page.** The generated plan held `priorWork` as a record and
  `project_review.render` joins it as text. Solved by the one corrected attempt: revision 2 writes it as a
  paragraph, and since a revised plan has another digest the job ran again (10 minutes of machine time, 25 of
  mine). Left as `proposals/7b004a76a29d…`. Change `uvozrowtzqkw`, search `sequence item 296`.
- **A park is logged when it ends.** My first reading of a wait from a run record had the park after the
  publication. Solved: the wait is the stretch in which `en` says the actor could not move. 10 minutes. Change
  `tmwpqqplwnks`, search `requesterStoodAtThePark`.
- **`sync.py check` has an error I cannot fix:** a landed commit names a log this tree's manifest does not list.
  Left for the watcher's merge. Search `manifest predates`.

##### What to reuse

- `public/scenario/OwnValueRequestRejectedBeforeWaiting.java`: an actor's method that only calls a helper (a
  warm-up may not enter `actorN()`), a warm-up thread started and joined in `setup()`, a warm-up decided by a
  declared field, an observer that never touches a pending entry.
- `public/scenario/SecondRequesterReceivesTheCreatedValue.java`: a one-way gate of a volatile flag and one unpark.
- `public/adapter/review_own_value_request_schedules.py`: `refused_at`, `self_wait`, `directed_wait`,
  `with_proposed_effect` (the explorer with another controller source, restored afterwards).
- `~/.cache/in-the-loop/t6-junit-6261-sc1/tools/`: `probe.py`, `adapter_check.py`, `propose.py`, and the rest.

##### What I would tell the next fork, and open questions

- Check that the plan's `priorWork` is a sentence before the first job; a record costs a second job.
- If the code under study compares records, or calls a native through `invokedynamic`, probe one lookup first.
- Compare a thread by number and name in `observe()`: its display loses the group once it has ended.
- Open: whether a job may carry a diagnostic with a proposed controller; whether T6.15's search can finish past
  the stop (record accessors' unsafe reads name no object; `FutureTask.awaitDone` spins on `COMPLETING`).

#### Story of `pr-resilience4j-2506-5b07519d9213-brief`

*From `verification/projects/resilience4j/resilience4j/2506/fc5636b379e5d94247fe1ad8d7521241eb26e9ea-7e3ab5252ed380b596e25240f19376a4435570b8/assessments/schedule-cover-1/fork-story.md` (sha256 `fd67e2f01083`), in the fork's own words; the parent corrects and trims it.*

##### What I set out to do, the approach I took, and what worked

X4 in round 2: what the schedule explorer establishes on "one permit is owned exactly once, whichever of a
cancellation, a release and an expiry wins" of Resilience4j #2506. Result: no stretch result. X4.6 is open at 600
runs with both allowed observations; the same explorer does find the control's lost permit. One leg, two jobs.
Numbers: `evidence-notes.md` and `repaired-attempt.json`.

- One step: the first review's caller histories unchanged, one exploration a claim, three diagnostics that are no
  rows.
- Probed each scenario on the setup's cached archives first, read from the run records why the search grows, and
  registered the measurement I expected beside the property's prediction. It came out as registered, to the run.
- Wrote the missing piece as a tested proposal and measured it in the job as a labelled diagnostic.

##### Major snags

Log: session `ad0032ad`, in the snapshots of commits `rymvzkoq` (job 1 queued) and `sylyllmw` (job 2 queued).

- **The scheduler's worker is a thread that is no actor.** Solved in the scenario, as the card allows: a JDK
  scheduler whose thread factory makes no thread goes into the bulkhead's scheduler field, and the real timeout
  tasks queue on it. 30 minutes. `rymvzkoq`, search `logicalClock`.
- **No search ends.** The controller reports a field of a hidden class (a lambda's) without its object, so the
  explorer reorders it against every compare-and-set of the other actor. Not solved: rows at registered limits, and
  `proposals/0baea7981eae…`, which alone does not end the search either. 90 minutes. `rymvzkoq`, search
  `Why no search ends`.
- **The publisher refused job 1: "successful attempts disagree on ('X4.7', 'fix')".** My step wrote
  `rows += f(execution)` where `f` replaces `execution["rows"]`, so a finite row stayed beside its replacement.
  Solved with one statement, plan revision 2 (job 1 becomes an attempt under revision 1) and a second job. Cost: an
  hour's job and the round's one correction. `sylyllmw`, search `rehearse_publish.py`.
- **A probe stopped with "did not repeat the instructions".** A timeout task that ends normally makes the JDK
  resolve a VarHandle mode on first use. Solved: a spare task run to its end in `setup()`. 15 minutes. `rymvzkoq`,
  search `Idle`.

##### What to reuse

- `public/scenario/OnePermitOwnedOnceByCancelReleaseAndExpiry.java`: `logicalClock()`, a named recorder class over a
  compare-and-set chain, an order question observed by one volatile store and one read.
- `public/adapter/review_one_permit_schedules.py`: `dependence` (dependent pairs a run, and how many only through a
  field with no object), `subjects` (a diagnostic class compiled and packed), `directed`, `together`.
- `~/.cache/in-the-loop/x4-resilience4j-2506-sc1/tools/`: `probe.py`, `differ.py` (where two runs of one schedule
  first differ), `rehearse_publish.py` (the publisher's whole publication on a job's rows, written to scratch),
  `compare_jobs.py`, `repaired_attempt.py`.

##### What I would tell the next fork, and open questions

- Rehearse the publisher on the execution your step writes, every row kind in it, before the first job.
- Count a run's dependent pairs before you size a limit. A product lambda on an actor's path costs the search dearly.
- Warm every JDK path an interleaving can reach, not only the whole-call orders.
- Open: whether X4.6's search ends at all (800 runs with the proposal's controller did not); whether logical time
  through a private scheduler field is shaping the card allows; whether a job may carry such a diagnostic.

#### Story of `pr-pulsar-25988-5c13e2602dd2-brief`

*From `verification/projects/apache/pulsar/25988/94de2b6806bbc39bddf9c32bde6755ee3a206716-fbcfacf324ef02c7c6fe639056fc7aa779262767/assessments/schedule-cover-1/fork-story.md` (sha256 `df77f607f619`), in the fork's own words; the parent corrects and trims it.*

##### What I set out to do, the approach I took, and what worked

T2 in round 2: what the schedule explorer establishes on "two triggers share one eviction" of Pulsar #25988. Leg 1
registered three scenarios and queued one job. Leg 2 published that job's review and queued a second job for the
parent's unfinished search. Leg 3 published the second job: the landing covered, the parent's search complete and
refuted, the public insert open. Numbers and first stops: `evidence-notes.md`.

- One step a job: the first review's nine caller histories unchanged, then one exploration a claim and side, each
  scenario one file (the caller's fixture, a recorder that starts nothing, the two calls).
- Probing each scenario on the setup's cached archives before registering paid off three times (below).

##### Major snags

- **The explored JVM may hold no thread but the actors, and Pulsar's class path starts two.** Solved in `setup()`:
  shut the scheduler and Log4j down, then join every thread outside the JVM's own groups. 15 minutes. Leg 1,
  search `Log4j2-TF-1-Scheduled-1`.
- **The parent's search hit the 3,000 runs I registered as job 1's time bound**, with the witness found at run 1,
  so the explorer repeated no schedule itself. The limit came from a 140-run probe. Solved by plan revision 2
  (after evidence, labelled) and a second job at 6,000, which finished in 3,785; my own forecast of 3,030 to 3,300
  was wrong, at no cost because the limit had room. Cost: a job of 1h54m and a leg. Leg 2, change `lozuuouutqxz`,
  search `parentSearch`; leg 3, search `not as predicted`.
- **A public insert cannot be explored:** `ConcurrentSkipListMap.doPut` draws index levels at random, so two runs
  of one schedule differ and the explorer stops. Not solvable in a scenario; registered as T2.13 and open on both
  sides in both jobs. 20 minutes. Leg 1, search `did not repeat the instructions`.
- **The step words every failed exploration "wrote no receipt".** In job 2 the landing's T2.13 stopped with the
  explorer's refusal inside a receipt, and the checker refused the records. Not solved: the row is a kept record;
  the notes say what happened. 15 minutes. Leg 3, search `did not follow the schedule`.
- **The plan's asset named the sealed first review's folder.** Revision 1 moves it to the assessment's `public/`,
  as byte-for-byte copies. 10 minutes. Leg 1, search `r1-public.sha`.

##### What to reuse

- `public/scenario/OneEvictionForTwoTriggers.java`: `settle()` (no thread left alive) and the lock-free readback.
- `public/adapter/review_one_eviction_schedules.py`: `installer_check` (who entered a method, from the run
  records) and `not_repeated` (the first instruction at which two runs of one schedule differ).
- `readings/job-2-run-records.txt`: what to read from run records (`given`, `steps`, the first move of an actor).
- `~/.cache/in-the-loop/t2-pulsar-25988-sc1/tools/`: `probe.py`, `register.py`, `queue.py`, `repaired_attempt.py`,
  `read_job2.py`, and `adapter_check_complete_refuted.py`, which rehearses a path the job has not taken.

##### What I would tell the next fork, and open questions

- Run the scenario once on cached archives before anything else: the first refusal names what `setup()` must end.
- Count `monitorexit`, not `monitorenter`, when reading lock order from run records.
- Don't size a run limit from the first hundred runs or forecast a search's end from its kinds of run: register
  the limit with room. A revision after evidence is allowed, and the record and the review label it.
- When an exploration stops, take the row's words from the explorer's receipt if there is one.
- Open: how the explorer could treat the skip list's random level as a choice (T2.13), and which checked route
  could carry the ownership invariant across eviction epochs (T2.10).

<!-- /entry ad0032ad-7ef1-4a38-b793-2096de294906 -->

<!-- /entries -->
