# Fork record: in-the-loop-concurrency-proof-library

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
- **Family** `in-the-loop-concurrency-proof-library`. This page is `llm-dlc/loops/forks/in-the-loop-concurrency-proof-library.md`; new entries and stories follow `llm-dlc/fork-record-template.md`.
- **Proving session of `in-the-loop-concurrency-proof-library/codex` now**: none (its next case starts one), in the workspace `proof-line-proving-8cb52e890168`.
- **Seeded from history**: rounds 1, 2, 3 of `in-the-loop-concurrency-proof-library`, from their results receipts and the kept entries `verification/vf-061/kafka-24425-callback-ownership-1/dead-letter-entry.json`, `verification/vf-061/reactor-core-3707-frozen-atomic-transfer-1/dead-letter-entry.json` (`fork_record.py seed`). Those cases ran one fresh session each: 4 have an entry below, 2 of them flagged by the provider.
- **Cases of those rounds with no session**: 3.
  - round 1, slot `jackson-recycler--pool-link-coverage-1`: pull request https://github.com/fasterxml/jackson-core/pull/1825, assessment `pool-link-coverage-1`; outcome **blocked** (step at notes); no session: its proof never began; case `verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-1`.
  - round 1, slot `kafka-owner--protocol-1`: pull request https://github.com/apache/kafka/pull/24425, assessment `protocol-1`; outcome **refused**: the review it observes is not on the landed line as named, reported for this question; no session: its proof never began.
  - round 3, slot `reactor-current-connection--frozen-atomic-transfer-2`: pull request https://github.com/reactor/reactor-core/pull/3707, assessment `frozen-atomic-transfer-2`; outcome **refused** (view): its view cannot be given as declared: verification/projects/reactor/reactor-core/3707/18a2b1518557f3307d6020764b3d6c3a047c8855-b4a31a5791fecf39281b9b3f7ec75b0737a4073a/assessments/frozen-atomic-transf...; no session: its proof never began.
<!-- state {"entries":{"2916a362-aac0-459a-ad12-1f2a146d66b4":{"stories":{"pr-jackson-core-1825-e2749e428842-brief":["6ecf61aa12a068a7a81c46bf78c904893f39258fdb36d8df379090224be702af"]}},"441a91bf-520b-4554-ae76-893b49f28245":{"curated":{"at":"2026-12-06T15:44:03Z","by":"Codex thread 01a20c2d-af08-7933-a0ff-b6cdac9c99e4","rounds":["in-the-loop-concurrency-proof-library/1"]}},"5aaddcee-537c-4239-86b7-87e9d666f609":{"curated":{"at":"2026-12-06T15:44:04Z","by":"Codex thread 01a20c2d-af08-7933-a0ff-b6cdac9c99e4","rounds":["in-the-loop-concurrency-proof-library/2"]},"stories":{"pr-jackson-core-1825-0fd665985893-brief":["844d89f341cfe67ae66041baa9b93e8d44cc12c2290b637a7890d06ced589774"]}},"62f4709d-cd0f-469f-8440-1afef7729d8f":{"curated":{"at":"2026-12-06T15:44:04Z","by":"Codex thread 01a20c2d-af08-7933-a0ff-b6cdac9c99e4","rounds":["in-the-loop-concurrency-proof-library/3"]},"stories":{"pr-jackson-core-1825-c56f36d76d7b-brief":["d1ce677adbb95d36682febee9e9544a16e45018ec3c192c3f5f04f67d2953b78"]}},"e5811846":{"curated":{"at":"2026-12-06T15:44:04Z","by":"Codex thread 01a20c2d-af08-7933-a0ff-b6cdac9c99e4","rounds":["in-the-loop-concurrency-proof-library/2"]}},"f2d420a9-49cd-4193-81a1-867953f1d29d":{"curated":{"at":"2026-12-06T18:37:39Z","by":"Codex thread 01a20c2d-af08-7933-a0ff-b6cdac9c99e4","rounds":["in-the-loop-concurrency-proof-library/4"]},"stories":{"pr-jackson-core-1825-e23fc43d478d-brief":["f8f0118a2dcf1f73bdb27b6cbc036141275d22af2f80e56c30273782c28e2a26"]}}},"seed":{"held":["verification/vf-061/kafka-24425-callback-ownership-1/dead-letter-entry.json","verification/vf-061/reactor-core-3707-frozen-atomic-transfer-1/dead-letter-entry.json"],"parent":"in-the-loop-concurrency-proof-library","rounds":["1","2","3"]}} -->
<!-- /facts family -->

## The parent's section

### What the brief is after

For each successful Jackson pool link, can at most one release enter the callback for that installation? Track the installation even when the same pool is installed again. To carry the model invariant to the public caller, a compiled proof must establish the input frames and account for each enabled actor step and callback in its domain. [Brief](../in-the-loop-concurrency-proof-library-brief.md)

### What is settled

- On the repaired Jackson class, the strict checker established one linked release. Six serial histories per revision showed one exception-precedence difference. In round 3, 20 repaired JVM schedules bound both saved locals and callbacks to their installations. Selecting each installation in turn matched 98 of 656 abstract edges and 59 of 160 states. The Java interleaving denominator is unknown. [Campaign results](../in-the-loop-concurrency-proof-library-brief-results.md)
- Round 4 checks the interval after the release's exchange. In either order of the local store and the peer's successful link, the releaser keeps the detached installation and the shared cell acquires the new one. The proof assumes the old installation is already on the release's stack. Thread construction, derivation of that premise and the continuation through callback entry remain open. [Round 4 evidence](../../../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-4/evidence-notes.md)
- The standard review and subject index now publish the conditional interval with its original public-entry blocker. The shared executor also admits an earlier clearing exchange and both outcomes of an installing CAS. The numbered mailbox checked 24 complete orders from eight entries. Binding the earlier interval to Jackson requires its actual operands, narrowed return type and defining loader. [Commissioning results](../in-the-loop-concurrency-proof-library-brief-results.md#where-the-exchanged-installation-comes-from)
- For two non-reentrant actors, one slot and two pools, the abstract invariant holds at every reachable prefix for arbitrary operation counts. Jackson's compiled evidence has its own bounds. The separate volatile-publication fixture establishes the payload read for one publisher and reader. [Field methods](../../../examples/651-volatile-publication/README.md) · [Model registration](../../../examples/650-reference-array-atomics/protocol/protocol-question.json)
- Round 3 refused Reactor's view before generation. An earlier Reactor session and the Kafka callback session were stopped by the provider. Their public dispositions are the record. Any decision on a future retry belongs to the user. [Sealed round](../rounds/in-the-loop-concurrency-proof-library/3/results/c69fc957c6844e1717cac5b8bce243ec674ae5d681e0714b5d0c8742a208c1d8.md) · [Held cases](../../../verification/vf-061/README.md)

### Conventions

Use the exact comparison, toolchain roles and collector digests. For a conditional result record the entry assumptions, enabled instructions, exits and first public-entry blocker alongside the verdict. Keep original measurements, publication stops and sealed reviews. A reassessment names its predecessor. The files in each entry's facts identify its landed evidence.

### Where things are

[Shared method and supported operations](../../../lib/README.md#bounded-schedule-coverage) · [Commissioning readers](../../../verification/experiments/concurrency-proof-library/commission.py) · [Round declarations and seals](../rounds/in-the-loop-concurrency-proof-library) · [Jackson maintainer question](../../../verification/review-candidates.md#rc-53d7a4ff54) · [Round 4 registration, bindings and readback](../../../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-4/evidence-notes.md) · [Repaired exchange assessment scope](../../../verification/experiments/concurrency-proof-library/round-5/jackson.md)

## Past fork sessions

One entry for each session that worked this family's cases, oldest first.

<!-- entries -->
<!-- entry 441a91bf-520b-4554-ae76-893b49f28245 -->
### `441a91bf` (codex; a session of its own; round 1)

<!-- facts 441a91bf-520b-4554-ae76-893b49f28245 -->
- **Session** `441a91bf-520b-4554-ae76-893b49f28245` on codex (model `gpt-6.2-astra`, effort max): a fresh session of its own for this one case, not a fork. The family's cases ran one session each before its proving sessions were forks (seeded from history).
- **Flagged by the provider**: a provider's filter stopped it, and its case is held by policy since 2026-12-06T02:34:58Z (the queue's entry as it stood: `verification/vf-061/kafka-24425-callback-ownership-1/dead-letter-entry.json`). It is never continued or forked (VF-046), `ask` refuses it, and nothing of its content is here.
- **Rounds**: 1 of `in-the-loop-concurrency-proof-library` (sealed 2026-12-06T02:36:38Z). **Workspace**: its case's own. **Began** and **ended**: not on record.
- **Cost**: $2.48 over 1 turn(s) (the round's receipt).
- **Case turns**: 1.
  1. `pr-kafka-24425-8bb0dfe85a66-brief` (round 1, slot `kafka-owner--callback-ownership-1`): case `verification/projects/apache/kafka/24425/9c86d95c9cb64e0da63f5b6298ea841b0e15ee6f-23d53d245fbabf46a820258f6c0245e5a047c08d/assessments/callback-ownership-1`; pull request https://github.com/apache/kafka/pull/24425, assessment `callback-ownership-1`; outcome **held by policy**; round 1 was sealed with it blocked; nothing landed; its run `pr-kafka-24425-8bb0dfe85a66-brief`; member record `llm-dlc/loops/rounds/in-the-loop-concurrency-proof-library/1/members/kafka-owner--callback-ownership-1.json`; no story.
- **Deeper**: its trace summary alone, not on record. Its logs are not for reading, and it is never forked.
- **Curation**: curated 2026-12-06T15:44:03Z by Codex thread 01a20c2d-af08-7933-a0ff-b6cdac9c99e4, for round 1 of `in-the-loop-concurrency-proof-library`.
<!-- state {"client":"codex","curated":{"at":"2026-12-06T15:44:03Z","by":"Codex thread 01a20c2d-af08-7933-a0ff-b6cdac9c99e4","rounds":["in-the-loop-concurrency-proof-library/1"]},"effort":"max","flagged":true,"model":"gpt-6.2-astra","rounds":["in-the-loop-concurrency-proof-library/1"],"seed":{"held":"verification/vf-061/kafka-24425-callback-ownership-1/dead-letter-entry.json","parent":"in-the-loop-concurrency-proof-library","round":"1","slot":"kafka-owner-\u002dcallback-ownership-1"},"source":"seed"} -->
<!-- /facts 441a91bf-520b-4554-ae76-893b49f28245 -->

<!-- /entry 441a91bf-520b-4554-ae76-893b49f28245 -->

<!-- entry 5aaddcee-537c-4239-86b7-87e9d666f609 -->
### `5aaddcee` (codex; a session of its own; round 2)

<!-- facts 5aaddcee-537c-4239-86b7-87e9d666f609 -->
- **Session** `5aaddcee-537c-4239-86b7-87e9d666f609` on codex (model `gpt-6.2-astra`, effort not on record), Codex thread `01a249b9-487f-7993-aa9d-3f1fae0b1957`: a fresh session of its own for this one case, not a fork. The family's cases ran one session each before its proving sessions were forks (seeded from history).
- **Rounds**: 2 of `in-the-loop-concurrency-proof-library` (sealed 2026-12-06T05:56:14Z). **Workspace**: its case's own. **Began** and **ended**: not on record.
- **Cost**: $14.04 over 3 turn(s) (the round's receipt).
- **Case turns**: 1.
  1. `pr-jackson-core-1825-0fd665985893-brief` (round 2, slot `jackson-recycler--pool-link-coverage-2`): case `verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-2`; pull request https://github.com/fasterxml/jackson-core/pull/1825, assessment `pool-link-coverage-2`; outcome **reported**; landed as `uzkzrxpu`; results `verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-2/review.md`, `verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-2/review.json`; its run `pr-jackson-core-1825-0fd665985893-brief`; member record `llm-dlc/loops/rounds/in-the-loop-concurrency-proof-library/2/members/jackson-recycler--pool-link-coverage-2.json`; story seeded from its review (sha256 `844d89f341cf`).
- **Deeper**: summary `llm-dlc/traces/01a249b9-487f-7993-aa9d-3f1fae0b1957/summary.md`; redacted log snapshots `llm-dlc/traces/01a249b9-487f-7993-aa9d-3f1fae0b1957/logs/` (`python3 llm-dlc/tools/sync.py adopt-logs` brings them when they are missing); round results `llm-dlc/loops/rounds/in-the-loop-concurrency-proof-library/2/results/4c72542080ba9d42c719001c4cac47bf5d72e964a349cec02c6b162d50361512.md`.
- **Curation**: curated 2026-12-06T15:44:04Z by Codex thread 01a20c2d-af08-7933-a0ff-b6cdac9c99e4, for round 2 of `in-the-loop-concurrency-proof-library`.
<!-- state {"client":"codex","curated":{"at":"2026-12-06T15:44:04Z","by":"Codex thread 01a20c2d-af08-7933-a0ff-b6cdac9c99e4","rounds":["in-the-loop-concurrency-proof-library/2"]},"flagged":false,"model":"gpt-6.2-astra","rounds":["in-the-loop-concurrency-proof-library/2"],"seed":{"parent":"in-the-loop-concurrency-proof-library","round":"2","slot":"jackson-recycler-\u002dpool-link-coverage-2"},"source":"seed","stories":{"pr-jackson-core-1825-0fd665985893-brief":["844d89f341cfe67ae66041baa9b93e8d44cc12c2290b637a7890d06ced589774"]},"thread":"01a249b9-487f-7993-aa9d-3f1fae0b1957"} -->
<!-- /facts 5aaddcee-537c-4239-86b7-87e9d666f609 -->

#### Settled from round 2

The landed review records six original-JVM histories on each revision and one nonvacuous strict proof on the repaired class. A linked release exchanged A for null and entered A once with the exact recycler already unlinked. The proof admitted one actor, with unwind 32 and maximum array length 96.

The first numbered attempt reached the checker. Receipt ingestion rejected its example identifier. A comparison-qualified identifier admitted the retry on the same property. A second actor's actions were outside this proof. [Evidence and both attempts](../../../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-2/evidence-notes.md)

With an existing owner, `withPool(null)` raised `IllegalStateException` on the parent and `NullPointerException` on the fix. The owner survived in both. A Jackson maintainer can classify the changed handler precedence. [Registered question](../../../verification/review-candidates.md#rc-53d7a4ff54)

<!-- /entry 5aaddcee-537c-4239-86b7-87e9d666f609 -->

<!-- entry e5811846 -->
### `e5811846` (codex; a session of its own; round 2)

<!-- facts e5811846 -->
- **Session** `e5811846` (the record that holds this case names its session by these eight characters) on codex (model `gpt-6.2-astra`, effort max): a fresh session of its own for this one case, not a fork. The family's cases ran one session each before its proving sessions were forks (seeded from history).
- **Flagged by the provider**: a provider's filter stopped it, and its case is held by policy since 2026-12-06T07:32:07Z (the queue's entry as it stood: `verification/vf-061/reactor-core-3707-frozen-atomic-transfer-1/dead-letter-entry.json`). It is never continued or forked (VF-046), `ask` refuses it, and nothing of its content is here.
- **Rounds**: 2 of `in-the-loop-concurrency-proof-library` (sealed 2026-12-06T05:56:14Z). **Workspace**: its case's own. **Began** and **ended**: not on record.
- **Cost**: not on record in the round's receipt: it ran after its round was sealed.
- **Case turns**: 1.
  1. `pr-reactor-core-3707-140bd9117d4d-brief` (round 2, slot `reactor-current-connection--frozen-atomic-transfer-1`): case `verification/projects/reactor/reactor-core/3707/18a2b1518557f3307d6020764b3d6c3a047c8855-b4a31a5791fecf39281b9b3f7ec75b0737a4073a/assessments/frozen-atomic-transfer-1`; pull request https://github.com/reactor/reactor-core/pull/3707, assessment `frozen-atomic-transfer-1`; outcome **held by policy**; round 2 was sealed with it blocked; nothing landed; its run `pr-reactor-core-3707-140bd9117d4d-brief`; member record `llm-dlc/loops/rounds/in-the-loop-concurrency-proof-library/2/members/reactor-current-connection--frozen-atomic-transfer-1.json`; no story.
- **Deeper**: its trace summary alone, not on record. Its logs are not for reading, and it is never forked.
- **Curation**: curated 2026-12-06T15:44:04Z by Codex thread 01a20c2d-af08-7933-a0ff-b6cdac9c99e4, for round 2 of `in-the-loop-concurrency-proof-library`.
<!-- state {"client":"codex","curated":{"at":"2026-12-06T15:44:04Z","by":"Codex thread 01a20c2d-af08-7933-a0ff-b6cdac9c99e4","rounds":["in-the-loop-concurrency-proof-library/2"]},"effort":"max","flagged":true,"model":"gpt-6.2-astra","rounds":["in-the-loop-concurrency-proof-library/2"],"seed":{"held":"verification/vf-061/reactor-core-3707-frozen-atomic-transfer-1/dead-letter-entry.json","parent":"in-the-loop-concurrency-proof-library","round":"2","slot":"reactor-current-connection-\u002dfrozen-atomic-transfer-1"},"source":"seed"} -->
<!-- /facts e5811846 -->

<!-- /entry e5811846 -->

<!-- entry 62f4709d-cd0f-469f-8440-1afef7729d8f -->
### `62f4709d` (codex; a session of its own; round 3)

<!-- facts 62f4709d-cd0f-469f-8440-1afef7729d8f -->
- **Session** `62f4709d-cd0f-469f-8440-1afef7729d8f` on codex (model `gpt-6.2-astra`, effort not on record), Codex thread `01a24a60-c086-7eb0-897f-663b6e0d921d`: a fresh session of its own for this one case, not a fork. The family's cases ran one session each before its proving sessions were forks (seeded from history).
- **Rounds**: 3 of `in-the-loop-concurrency-proof-library` (sealed 2026-12-06T09:02:32Z). **Workspace**: its case's own. **Began** and **ended**: not on record.
- **Cost**: $19.70 over 3 turn(s) (the round's receipt).
- **Case turns**: 1.
  1. `pr-jackson-core-1825-c56f36d76d7b-brief` (round 3, slot `jackson-recycler--pool-link-coverage-3`): case `verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-3`; pull request https://github.com/fasterxml/jackson-core/pull/1825, assessment `pool-link-coverage-3`; outcome **reported**; landed as `xllkuwyw`; results `verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-3/review.md`, `verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-3/review.json`; its run `pr-jackson-core-1825-c56f36d76d7b-brief`; member record `llm-dlc/loops/rounds/in-the-loop-concurrency-proof-library/3/members/jackson-recycler--pool-link-coverage-3.json`; story seeded from its review (sha256 `d1ce677adbb9`).
- **Deeper**: summary `llm-dlc/traces/01a24a60-c086-7eb0-897f-663b6e0d921d/summary.md`; redacted log snapshots `llm-dlc/traces/01a24a60-c086-7eb0-897f-663b6e0d921d/logs/` (`python3 llm-dlc/tools/sync.py adopt-logs` brings them when they are missing); round results `llm-dlc/loops/rounds/in-the-loop-concurrency-proof-library/3/results/c69fc957c6844e1717cac5b8bce243ec674ae5d681e0714b5d0c8742a208c1d8.md`.
- **Curation**: curated 2026-12-06T15:44:04Z by Codex thread 01a20c2d-af08-7933-a0ff-b6cdac9c99e4, for round 3 of `in-the-loop-concurrency-proof-library`.
<!-- state {"client":"codex","curated":{"at":"2026-12-06T15:44:04Z","by":"Codex thread 01a20c2d-af08-7933-a0ff-b6cdac9c99e4","rounds":["in-the-loop-concurrency-proof-library/3"]},"flagged":false,"model":"gpt-6.2-astra","rounds":["in-the-loop-concurrency-proof-library/3"],"seed":{"parent":"in-the-loop-concurrency-proof-library","round":"3","slot":"jackson-recycler-\u002dpool-link-coverage-3"},"source":"seed","stories":{"pr-jackson-core-1825-c56f36d76d7b-brief":["d1ce677adbb95d36682febee9e9544a16e45018ec3c192c3f5f04f67d2953b78"]},"thread":"01a24a60-c086-7eb0-897f-663b6e0d921d"} -->
<!-- /facts 62f4709d-cd0f-469f-8440-1afef7729d8f -->

#### Settled from round 3

Seven caller questions produced fourteen finite JVM observations. On the repaired classes, 20 controlled schedules followed the installation supplying a callback. Ten same-pool schedules rejected a swapped installation identity even though the public event was identical. Forty marked histories matched 98 of the 656 checked abstract transitions. [Prefix collector](../../../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-3/prefix-collector.json) · [Evidence notes](../../../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-3/evidence-notes.md)

The first scheduled attempt stopped with JDWP error 35 while reading callback arguments. The successful retry kept that attempt. A comparison-encoding difference also stopped initial publication. The model job passed under the assembly job directory. The sealed review reports its model open because its reader looked in the other layout. A separate receipt qualifies the abstract result. [First publication stop](../../../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-3/first-publication-stop.json) · [Model readback](../../../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-3/model-readback.json)

Q8 stays open. The checked schedules intervened after the local store. The uncovered cut has the exchanged owner on the operand stack before the store with the peer still enabled. The strict two-actor caller stopped earlier at platform thread construction. The abstract proof removes the operation-count bound only for its model. Q6 retains the same maintainer question as round 2. [Sealed review](../../../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-3/review.md)

<!-- /entry 62f4709d-cd0f-469f-8440-1afef7729d8f -->

<!-- entry f2d420a9-49cd-4193-81a1-867953f1d29d -->
### `f2d420a9` (codex; a fork of `c3caedf3`; round 4)

<!-- facts f2d420a9-49cd-4193-81a1-867953f1d29d -->
- **Session** `f2d420a9-49cd-4193-81a1-867953f1d29d` on codex (model `gpt-6.2-astra`, effort max), Codex thread `01a24c7a-40a7-7dc2-9c9c-94e8faaadf53`: a fork of the parent session `c3caedf3-7925-4cdf-aaa2-f3c5885dabb1` (the brief `in-the-loop-concurrency-proof-library`, its run `in-the-loop-concurrency-proof-library`), taken 2026-12-06T17:50:08Z; fork life `round`. Key `in-the-loop-concurrency-proof-library/codex`.
- **Rounds**: 4 of `in-the-loop-concurrency-proof-library`. **Workspace** `proof-line-proving-8cb52e890168`, generation 0. **Began** 2026-12-06T17:50:08Z; **ended** 2026-12-06T18:33:24Z (round 4 of in-the-loop-concurrency-proof-library was sealed: a fork with the life `round` serves one round, and the next round forks the brief's session afresh).
- **Cost**: $12.72 over 4 turn(s) of 1 case run(s), 1 of them of unknown cost.
- **Case turns**: 1.
  1. `pr-jackson-core-1825-e23fc43d478d-brief`, begun 2026-12-06T17:50:08Z (round 4, slot `jackson-recycler--pool-link-coverage-4`): case `verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-4`; pull request https://github.com/fasterxml/jackson-core/pull/1825, assessment `pool-link-coverage-4`; outcome **reported**; landed as `lzrknztv`; results `verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-4/review.md`, `verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-4/review.json`; its run `pr-jackson-core-1825-e23fc43d478d-brief`: `llm-dlc/loop-summaries/single-pr-jackson-core-1825-e23fc43d478d-brief/loop.log`, `llm-dlc/loop-summaries/single-pr-jackson-core-1825-e23fc43d478d-brief/events.jsonl` (in the watcher's checkout); member record `llm-dlc/loops/rounds/in-the-loop-concurrency-proof-library/4/members/jackson-recycler--pool-link-coverage-4.json`; story added (sha256 `f8f0118a2dcf`).
- **Deeper**: summary `llm-dlc/traces/01a24c7a-40a7-7dc2-9c9c-94e8faaadf53/summary.md`; redacted log snapshots `llm-dlc/traces/01a24c7a-40a7-7dc2-9c9c-94e8faaadf53/logs/` (`python3 llm-dlc/tools/sync.py adopt-logs` brings them when they are missing); round results `llm-dlc/loops/rounds/in-the-loop-concurrency-proof-library/4/results/ee44f0ab4600f6d7206c22ad761d1460f1310aa0ad223cd8053ca9890665f746.md`.
- **Curation**: curated 2026-12-06T18:37:39Z by Codex thread 01a20c2d-af08-7933-a0ff-b6cdac9c99e4, for round 4 of `in-the-loop-concurrency-proof-library`.
<!-- state {"client":"codex","curated":{"at":"2026-12-06T18:37:39Z","by":"Codex thread 01a20c2d-af08-7933-a0ff-b6cdac9c99e4","rounds":["in-the-loop-concurrency-proof-library/4"]},"effort":"max","flagged":false,"model":"gpt-6.2-astra","returned":["in-the-loop-concurrency-proof-library/4"],"rounds":["in-the-loop-concurrency-proof-library/4"],"source":"queue","stories":{"pr-jackson-core-1825-e23fc43d478d-brief":["f8f0118a2dcf1f73bdb27b6cbc036141275d22af2f80e56c30273782c28e2a26"]},"thread":"01a24c7a-40a7-7dc2-9c9c-94e8faaadf53","workspace":"proof-line-proving-8cb52e890168"} -->
<!-- /facts f2d420a9-49cd-4193-81a1-867953f1d29d -->

#### Settled from round 4

Q1–Q5 requalified ten original-JVM observations from round 3. The plan revision bound the landed-test environment before the queued two-frame check. That job rebuilt the original classes and checked the repaired store and peer CAS in both orders. Each of eight marked cases covered five prefixes. Two same-pool substitutions and four omitted peer edges were rejected. [Registered frame domain](../../../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-4/frame-question.json) · [Collected coverage](../../../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-4/frame-readback.json)

The sealed aggregate kept Q8-local open while its execution row and independent readback established the conditional result. The fork retained that reporting discrepancy and a publisher proposal. The next instructions are the release's local load at PC 16 and the peer's success branch at PC 21. Reaching the input frames, including the old installation's provenance, still requires a separate proof from the public caller. [Review and first stops](../../../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-4/evidence-notes.md)

<!-- /entry f2d420a9-49cd-4193-81a1-867953f1d29d -->

<!-- entry 2916a362-aac0-459a-ad12-1f2a146d66b4 -->
### `2916a362` (codex; a fork of `c3caedf3`; round 5)

<!-- facts 2916a362-aac0-459a-ad12-1f2a146d66b4 -->
- **Session** `2916a362-aac0-459a-ad12-1f2a146d66b4` on codex (model `gpt-6.2-astra`, effort max), Codex thread `01a24ee6-d06d-73b1-a6c8-cbcb30dff645`: a fork of the parent session `c3caedf3-7925-4cdf-aaa2-f3c5885dabb1` (the brief `in-the-loop-concurrency-proof-library`, its run `in-the-loop-concurrency-proof-library`), taken 2026-12-07T05:07:58Z; fork life `round`. Key `in-the-loop-concurrency-proof-library/codex`.
- **Rounds**: 5 of `in-the-loop-concurrency-proof-library`. **Workspace** `proof-line-proving-8cb52e890168`, generation 0. **Began** 2026-12-07T05:07:58Z; **ended** 2026-12-07T05:47:16Z (round 5 of in-the-loop-concurrency-proof-library was sealed: a fork with the life `round` serves one round, and the next round forks the brief's session afresh).
- **Cost**: $12.49 over 4 turn(s) of 1 case run(s), 1 of them of unknown cost.
- **Case turns**: 1.
  1. `pr-jackson-core-1825-e2749e428842-brief`, begun 2026-12-07T05:07:58Z (round 5, slot `jackson-recycler--pool-link-coverage-5`): case `verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-5`; pull request https://github.com/fasterxml/jackson-core/pull/1825, assessment `pool-link-coverage-5`; outcome **reported**; landed as `lkwxopsx`; results `verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-5/review.md`, `verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-5/review.json`; its run `pr-jackson-core-1825-e2749e428842-brief`: `llm-dlc/loop-summaries/single-pr-jackson-core-1825-e2749e428842-brief/loop.log`, `llm-dlc/loop-summaries/single-pr-jackson-core-1825-e2749e428842-brief/events.jsonl` (in the watcher's checkout); member record `llm-dlc/loops/rounds/in-the-loop-concurrency-proof-library/5/members/jackson-recycler--pool-link-coverage-5.json`; story added (sha256 `6ecf61aa12a0`).
- **Deeper**: summary `llm-dlc/traces/01a24ee6-d06d-73b1-a6c8-cbcb30dff645/summary.md`; redacted log snapshots `llm-dlc/traces/01a24ee6-d06d-73b1-a6c8-cbcb30dff645/logs/` (`python3 llm-dlc/tools/sync.py adopt-logs` brings them when they are missing); round results `llm-dlc/loops/rounds/in-the-loop-concurrency-proof-library/5/results/23bdb7a2d9156d96fee49161969a140677e20340d5426128d07f6e0eb1be206c.md`.
- **Curation**: waits for the parent, since round 5 of `in-the-loop-concurrency-proof-library` is back (`python3 llm-dlc/tools/fork_record.py curated in-the-loop-concurrency-proof-library 2916a362-aac0-459a-ad12-1f2a146d66b4` when it is done).
<!-- state {"client":"codex","effort":"max","flagged":false,"model":"gpt-6.2-astra","returned":["in-the-loop-concurrency-proof-library/5"],"rounds":["in-the-loop-concurrency-proof-library/5"],"source":"queue","stories":{"pr-jackson-core-1825-e2749e428842-brief":["6ecf61aa12a068a7a81c46bf78c904893f39258fdb36d8df379090224be702af"]},"thread":"01a24ee6-d06d-73b1-a6c8-cbcb30dff645","workspace":"proof-line-proving-8cb52e890168"} -->
<!-- /facts 2916a362-aac0-459a-ad12-1f2a146d66b4 -->

#### Story of `pr-jackson-core-1825-e2749e428842-brief`

*From `verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-5/fork-story.md` (sha256 `6ecf61aa12a0`), in the fork's own words; the parent corrects and trims it.*

##### What I set out to do, the approach I took, and what worked

I moved the checked entry back to the clearing exchange. I requalified Q1–Q5 from their original paired collector, then checked both initial slot states, both peer identities and both actor assignments on the repaired class.
The closed equations in `installation_origin.py` compare the whole frame and array at each prefix. Choosing each possible installation in turn ties those prefixes to the original permission graph.

##### Major snags

- Jackson narrows the exchange's Object result to RecyclerPool. The mailbox's return type could not qualify this cast. I compiled the existing recording fixture, resolved RecyclerPool through the receiver's defining loader and matched the loaded classes to the retained bytes. Both distinct instances passed identity, cast and serial delivery controls. This fit inside the one 52.9-second job. In the registration snapshot `f7f72022a969`, search for `PoolReturnType.java`.
- The historical reader grades the measurements against their own predecessor. I first verified those receipts under the old registration, then independently checked the current predictions, controls and paired receipts against the same bytes. That cost one readback and zero repeated schedules. In the same snapshot, search for `different finite caller evidence`.
- My cross-check initially compared the assembly receipt's file digest with the published receipt's digest. Each form has its own digest. Checking each against its own record and then comparing source, execution, fulfillment and all 16 outputs resolved this in one metadata read. In the publication snapshot `74cb3d983ab0`, search for `published collector digest`.

##### What to reuse

- `exchange-question.json` pins the plan, handoff, checker, prior collectors, original caller and loader observer.
- `exchange_ownership.py` binds the original deployment. Its outputs `jvm-return-types.txt` and `return-classes.zip` support offline checks of the actual narrowed return.
- `llm-dlc/tools/project_frame_transfer.py` qualifies both interval registrations. Its tests mutate a missing peer, a self-loop label, an installation origin, a terminal prediction, a loader and a descriptor.
- `evidence-notes.md` points to the old attempts and the compiled exit instructions. The shared-page wording is available in `proposals/conditional-exchange-documentation.patch`.

##### What I would tell the next fork, and open questions

A failed occupied CAS still consumes the peer's operands and returns false. An empty exchange still returns null. Keep their actor labels even when the permission state is identical on both sides of the edge.
The next compiled steps are the release's load at PC 16 and the peer's branch at PC 21. Carry the saved mark through those paths before attributing a callback to it.
Public thread construction, derivation of the starting frames, callback completion and the Java memory model remain open. The earlier question about exception precedence on an occupied null link stays with RC-53d7a4ff54.

<!-- /entry 2916a362-aac0-459a-ad12-1f2a146d66b4 -->

<!-- /entries -->
