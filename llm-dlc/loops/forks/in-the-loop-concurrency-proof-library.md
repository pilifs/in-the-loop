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
<!-- state {"entries":{"2916a362-aac0-459a-ad12-1f2a146d66b4":{"curated":{"at":"2026-12-07T05:49:47Z","by":"Codex thread 01a20c2d-af08-7933-a0ff-b6cdac9c99e4","rounds":["in-the-loop-concurrency-proof-library/5"]},"stories":{"pr-jackson-core-1825-e2749e428842-brief":["6ecf61aa12a068a7a81c46bf78c904893f39258fdb36d8df379090224be702af"]}},"441a91bf-520b-4554-ae76-893b49f28245":{"curated":{"at":"2026-12-06T15:44:03Z","by":"Codex thread 01a20c2d-af08-7933-a0ff-b6cdac9c99e4","rounds":["in-the-loop-concurrency-proof-library/1"]}},"5aaddcee-537c-4239-86b7-87e9d666f609":{"curated":{"at":"2026-12-06T15:44:04Z","by":"Codex thread 01a20c2d-af08-7933-a0ff-b6cdac9c99e4","rounds":["in-the-loop-concurrency-proof-library/2"]},"stories":{"pr-jackson-core-1825-0fd665985893-brief":["844d89f341cfe67ae66041baa9b93e8d44cc12c2290b637a7890d06ced589774"]}},"62f4709d-cd0f-469f-8440-1afef7729d8f":{"curated":{"at":"2026-12-06T15:44:04Z","by":"Codex thread 01a20c2d-af08-7933-a0ff-b6cdac9c99e4","rounds":["in-the-loop-concurrency-proof-library/3"]},"stories":{"pr-jackson-core-1825-c56f36d76d7b-brief":["d1ce677adbb95d36682febee9e9544a16e45018ec3c192c3f5f04f67d2953b78"]}},"76a1dcc6-0cb5-42bb-a4f2-d6c33f6f7d9c":{"curated":{"at":"2026-12-07T11:18:42Z","by":"Codex thread 01a20c2d-af08-7933-a0ff-b6cdac9c99e4","rounds":["in-the-loop-concurrency-proof-library/7"]},"stories":{"pr-jackson-core-1825-0561784f4790-brief":["4479b266cc64bc5909ee0437be4086260e9a212d89a3158296ce3cd64ef00407"]}},"87ae8399-7bbd-45b5-9eda-c211ae306c35":{"curated":{"at":"2026-12-07T09:01:24Z","by":"Codex thread 01a20c2d-af08-7933-a0ff-b6cdac9c99e4","rounds":["in-the-loop-concurrency-proof-library/6"]},"stories":{"pr-jackson-core-1825-e08e8f2d47ce-brief":["017ba6419dba69fb1a68615301a535a97282e97dcd02979d7a3131f208e197f8"]}},"e5811846":{"curated":{"at":"2026-12-06T15:44:04Z","by":"Codex thread 01a20c2d-af08-7933-a0ff-b6cdac9c99e4","rounds":["in-the-loop-concurrency-proof-library/2"]}},"f2d420a9-49cd-4193-81a1-867953f1d29d":{"curated":{"at":"2026-12-06T18:37:39Z","by":"Codex thread 01a20c2d-af08-7933-a0ff-b6cdac9c99e4","rounds":["in-the-loop-concurrency-proof-library/4"]},"stories":{"pr-jackson-core-1825-e23fc43d478d-brief":["f8f0118a2dcf1f73bdb27b6cbc036141275d22af2f80e56c30273782c28e2a26"]}},"f9db739d-0a58-4ec8-a96f-f566e1ab92b8":{"stories":{"pr-jackson-core-1825-f5629b01bee8-brief":["1274b002cfd2e0b769c61acd19090270e8df93cbb8024d60bc661f8f8e77f48a"]}}},"seed":{"held":["verification/vf-061/kafka-24425-callback-ownership-1/dead-letter-entry.json","verification/vf-061/reactor-core-3707-frozen-atomic-transfer-1/dead-letter-entry.json"],"parent":"in-the-loop-concurrency-proof-library","rounds":["1","2","3"]}} -->
<!-- /facts family -->

## The parent's section

### What the brief is after

For each successful Jackson pool link, can at most one release enter the callback for that installation? Follow the installation from the shared slot into the releasing invocation, including a relink of the same pool object. Round 7 derives both exchanges from the public entries of two already-running releases on one initialized receiver. A successful public link supplying that installation, effects after typed entry and the driver that creates both actors have separate obligations. [Brief](../in-the-loop-concurrency-proof-library-brief.md)

### What is settled

- On the repaired Jackson class, the strict checker established one linked release. Six serial histories per revision showed one exception-precedence difference. In round 3, 20 repaired JVM schedules bound both saved locals and callbacks to their installations. Selecting each installation in turn matched 98 of 656 abstract edges and 59 of 160 states. The Java interleaving denominator is unknown. [Campaign results](../in-the-loop-concurrency-proof-library-brief-results.md)
- Round 4 checks the interval after the release's exchange. In either order of the local store and the peer's successful link, the releaser keeps the detached installation and the shared cell acquires the new one. The proof assumes the old installation is already on the release's stack. Round 5 starts one instruction earlier and checks where that stack value came from. [Round 4 evidence](../../../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-4/evidence-notes.md)
- Round 5 used the frozen mailbox executor on the repaired Jackson class. The exchange saves the installation occupying the cell at that instant, or null when it is empty. A failed peer install leaves the old installation in place. Both recording pools satisfied the narrowed return in the receiver’s defining loader. The standard review checks 24 orders from eight prepared entries. The next release instruction loads local 1 at PC 16, and the peer branches at PC 21. That round left the input frames and the path to callback entry open. [Compiled endpoints and public-entry stop](../../../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-5/evidence-notes.md)
- Round 6 checked every labelled prefix for two releases starting at the repaired exchange. If A or B is installed, the first exchanger enters that exact pool once with the original recycler on each completed path. An empty slot gives two silent returns. The peer can run while a callback is parked at typed entry. Q10–Q12 and the callback body remain open. [Occupied and empty results](../../../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-6/review.md)
- Round 7 checked 74,572,680 completed orders and 291,844,641 prefixes from instruction zero of both repaired releases. The first exchanger reaches its installed A or B with the original recycler exactly once on completion. The other actor returns silently. An empty slot gives two silent returns. All seven positions of the peer’s operand loads were reachable for either first exchanger. Q10–Q12, the full driver and the callback body remain open. [Public entry review](../../../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-7/review.md)
- On the compiled mailbox, at most one take returns the reference from each successful installation across arbitrary sequences of prepared offers and takes. The checker verified all 3,872 edges from 1,630 reachable states, including a peer reinstalling the same object before an older return. Selecting the earlier and then the later installation gave the two distinct expected observations. [Cyclic proof and JVM controls](../in-the-loop-concurrency-proof-library-brief-results.md#arbitrary-histories-of-the-compiled-mailbox)
- For two non-reentrant actors, one slot and two pools, the abstract invariant holds at every reachable prefix for arbitrary operation counts. Jackson's compiled evidence has its own bounds. The separate volatile-publication fixture establishes the payload read for one publisher and reader. [Field methods](../../../examples/651-volatile-publication/README.md) · [Model registration](../../../examples/650-reference-array-atomics/protocol/protocol-question.json)
- Round 3 refused Reactor's view before generation. An earlier Reactor session and the Kafka callback session were stopped by the provider. Their public dispositions are the record. Any decision on a future retry belongs to the user. [Sealed round](../rounds/in-the-loop-concurrency-proof-library/3/results/c69fc957c6844e1717cac5b8bce243ec674ae5d681e0714b5d0c8742a208c1d8.md) · [Held cases](../../../verification/vf-061/README.md)

### Conventions

Use the exact comparison, toolchain roles and collector digests. For a conditional result record the entry assumptions, enabled instructions, exits and first public-entry blocker alongside the verdict. Record the per-claim starting cells and count a callback at the first instruction of the typed body. An erased bridge can still hold a pending delivery. Prefix multiplicities include orders that converge on the same frames. Preserve the unassigned local until its first store and admit an exchange even when the peer is at instruction zero. Compare each receipt with its own digest, then compare its source, execution and output inventory with the other collector form. Keep original measurements, publication stops and sealed reviews. A reassessment names its predecessor. The files in each entry's facts identify its landed evidence.

### Where things are

[Shared method and supported operations](../../../lib/README.md#bounded-schedule-coverage) · [Commissioning readers](../../../verification/experiments/concurrency-proof-library/commission.py) · [Round declarations and seals](../rounds/in-the-loop-concurrency-proof-library) · [Jackson maintainer question](../../../verification/review-candidates.md#rc-53d7a4ff54) · [Round 4 registration, bindings and readback](../../../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-4/evidence-notes.md) · [Round 5 review and loader evidence](../../../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-5/review.md) · [Round 6 evidence, graph and first attempts](../../../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-6/evidence-notes.md) · [Public entry registration and collector](../../../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-7/evidence-notes.md) · [Repeated-call registration and original mailbox collector](../../../verification/experiments/concurrency-proof-library/round-8/jackson.md)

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
- **Curation**: curated 2026-12-07T05:49:47Z by Codex thread 01a20c2d-af08-7933-a0ff-b6cdac9c99e4, for round 5 of `in-the-loop-concurrency-proof-library`.
<!-- state {"client":"codex","curated":{"at":"2026-12-07T05:49:47Z","by":"Codex thread 01a20c2d-af08-7933-a0ff-b6cdac9c99e4","rounds":["in-the-loop-concurrency-proof-library/5"]},"effort":"max","flagged":false,"model":"gpt-6.2-astra","returned":["in-the-loop-concurrency-proof-library/5"],"rounds":["in-the-loop-concurrency-proof-library/5"],"source":"queue","stories":{"pr-jackson-core-1825-e2749e428842-brief":["6ecf61aa12a068a7a81c46bf78c904893f39258fdb36d8df379090224be702af"]},"thread":"01a24ee6-d06d-73b1-a6c8-cbcb30dff645","workspace":"proof-line-proving-8cb52e890168"} -->
<!-- /facts 2916a362-aac0-459a-ad12-1f2a146d66b4 -->

#### Settled from round 5

From the two registered atomic call sites on the original repair, every exchange saved the installation actually in the cell or null. Both distinct recording pools passed the defining-loader cast and delivered the same recycler in the serial JVM controls. The five earlier paired caller measurements were reused by digest. [Review](../../../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-5/review.md)

The independent equations checked all 72 prefixes and 64 actor-labelled transitions across 24 complete orders. Selecting each possible installation gave 108 marked prefixes. Eight missing peer-first paths and two substitutions of a fresh installation on the same pool were rejected. The collector kept 16 outputs from its first job. [Evidence, controls and first attempts](../../../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-5/evidence-notes.md)

An empty exchange and failed CAS still each perform an actor step. Callback predictions assume a particular continuation after the compiled endpoints. The releaser next loads local 1 at PC 16, the peer branches at PC 21, and the strict public entry first stops at thread construction.

<!-- /entry 2916a362-aac0-459a-ad12-1f2a146d66b4 -->

<!-- entry 87ae8399-7bbd-45b5-9eda-c211ae306c35 -->
### `87ae8399` (codex; a fork of `c3caedf3`; round 6)

<!-- facts 87ae8399-7bbd-45b5-9eda-c211ae306c35 -->
- **Session** `87ae8399-7bbd-45b5-9eda-c211ae306c35` on codex (model `gpt-6.2-astra`, effort max), Codex thread `01a24f90-f125-7842-a25c-5b201dca56c9`: a fork of the parent session `c3caedf3-7925-4cdf-aaa2-f3c5885dabb1` (the brief `in-the-loop-concurrency-proof-library`, its run `in-the-loop-concurrency-proof-library`), taken 2026-12-07T08:13:47Z; fork life `round`. Key `in-the-loop-concurrency-proof-library/codex`.
- **Rounds**: 6 of `in-the-loop-concurrency-proof-library`. **Workspace** `proof-line-proving-8cb52e890168`, generation 0. **Began** 2026-12-07T08:13:47Z; **ended** 2026-12-07T08:58:04Z (round 6 of in-the-loop-concurrency-proof-library was sealed: a fork with the life `round` serves one round, and the next round forks the brief's session afresh).
- **Cost**: $12.85 over 4 turn(s) of 1 case run(s), 1 of them of unknown cost.
- **Case turns**: 1.
  1. `pr-jackson-core-1825-e08e8f2d47ce-brief`, begun 2026-12-07T08:13:47Z (round 6, slot `jackson-recycler--pool-link-coverage-6`): case `verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-6`; pull request https://github.com/fasterxml/jackson-core/pull/1825, assessment `pool-link-coverage-6`; outcome **reported**; landed as `szwsmqvm`; results `verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-6/review.md`, `verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-6/review.json`; its run `pr-jackson-core-1825-e08e8f2d47ce-brief`: `llm-dlc/loop-summaries/single-pr-jackson-core-1825-e08e8f2d47ce-brief/loop.log`, `llm-dlc/loop-summaries/single-pr-jackson-core-1825-e08e8f2d47ce-brief/events.jsonl` (in the watcher's checkout); member record `llm-dlc/loops/rounds/in-the-loop-concurrency-proof-library/6/members/jackson-recycler--pool-link-coverage-6.json`; story added (sha256 `017ba6419dba`).
- **Deeper**: summary `llm-dlc/traces/01a24f90-f125-7842-a25c-5b201dca56c9/summary.md`; redacted log snapshots `llm-dlc/traces/01a24f90-f125-7842-a25c-5b201dca56c9/logs/` (`python3 llm-dlc/tools/sync.py adopt-logs` brings them when they are missing); round results `llm-dlc/loops/rounds/in-the-loop-concurrency-proof-library/6/results/4ac514872a59855a493c4fa258ec7fb8e8e30dea0101c6018b30280baa651a59.md`.
- **Curation**: curated 2026-12-07T09:01:24Z by Codex thread 01a20c2d-af08-7933-a0ff-b6cdac9c99e4, for round 6 of `in-the-loop-concurrency-proof-library`.
<!-- state {"client":"codex","curated":{"at":"2026-12-07T09:01:24Z","by":"Codex thread 01a20c2d-af08-7933-a0ff-b6cdac9c99e4","rounds":["in-the-loop-concurrency-proof-library/6"]},"effort":"max","flagged":false,"model":"gpt-6.2-astra","returned":["in-the-loop-concurrency-proof-library/6"],"rounds":["in-the-loop-concurrency-proof-library/6"],"source":"queue","stories":{"pr-jackson-core-1825-e08e8f2d47ce-brief":["017ba6419dba69fb1a68615301a535a97282e97dcd02979d7a3131f208e197f8"]},"thread":"01a24f90-f125-7842-a25c-5b201dca56c9","workspace":"proof-line-proving-8cb52e890168"} -->
<!-- /facts 87ae8399-7bbd-45b5-9eda-c211ae306c35 -->

#### Settled from round 6

With either recording pool installed, the first clearing exchange supplied that pool and the original recycler to one typed callback on all 6,006 completed paths per pool. The empty start gave 252 pairs of silent returns. The proof preserves both actors’ private and suspended frames and counts the peer’s steps after typed entry. It covers 50,425 prefixes by multiplicity. [First review and coverage](../../../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-6/review.md)

The job loaded the fourth class, the erased argument interface, from the fixed JAR in its original loader. Its first and only execution passed in 73.3 seconds. Collector commit `4469f6a6b290` holds the receipt `3f92a91dfc65` and 15 verified outputs. [Bindings, JVM controls and replay](../../../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-6/evidence-notes.md)

One plan amendment added two public handoffs after typed entry and a serial deque control. The three original earlier-cut questions remain open. The full caller first stops at the platform thread constructor. The compiled interval ends at typed entry or normal return, before any callback-body effects. [Original and amended obligations](../../../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-6/plan-revisions/1.json)

<!-- /entry 87ae8399-7bbd-45b5-9eda-c211ae306c35 -->

<!-- entry 76a1dcc6-0cb5-42bb-a4f2-d6c33f6f7d9c -->
### `76a1dcc6` (codex; a fork of `c3caedf3`; round 7)

<!-- facts 76a1dcc6-0cb5-42bb-a4f2-d6c33f6f7d9c -->
- **Session** `76a1dcc6-0cb5-42bb-a4f2-d6c33f6f7d9c` on codex (model `gpt-6.2-astra`, effort max), Codex thread `01a25010-8dd7-72d3-9ed0-747c9eed06f6`: a fork of the parent session `c3caedf3-7925-4cdf-aaa2-f3c5885dabb1` (the brief `in-the-loop-concurrency-proof-library`, its run `in-the-loop-concurrency-proof-library`), taken 2026-12-07T10:33:10Z; fork life `round`. Key `in-the-loop-concurrency-proof-library/codex`.
- **Rounds**: 7 of `in-the-loop-concurrency-proof-library`. **Workspace** `proof-line-proving-8cb52e890168`, generation 0. **Began** 2026-12-07T10:33:10Z; **ended** 2026-12-07T11:15:24Z (round 7 of in-the-loop-concurrency-proof-library was sealed: a fork with the life `round` serves one round, and the next round forks the brief's session afresh).
- **Cost**: $12.55 over 4 turn(s) of 1 case run(s), 1 of them of unknown cost.
- **Case turns**: 1.
  1. `pr-jackson-core-1825-0561784f4790-brief`, begun 2026-12-07T10:33:10Z (round 7, slot `jackson-recycler--pool-link-coverage-7`): case `verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-7`; pull request https://github.com/fasterxml/jackson-core/pull/1825, assessment `pool-link-coverage-7`; outcome **reported**; landed as `lkktlnvu`; results `verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-7/review.md`, `verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-7/review.json`; its run `pr-jackson-core-1825-0561784f4790-brief`: `llm-dlc/loop-summaries/single-pr-jackson-core-1825-0561784f4790-brief/loop.log`, `llm-dlc/loop-summaries/single-pr-jackson-core-1825-0561784f4790-brief/events.jsonl` (in the watcher's checkout); member record `llm-dlc/loops/rounds/in-the-loop-concurrency-proof-library/7/members/jackson-recycler--pool-link-coverage-7.json`; story added (sha256 `4479b266cc64`).
- **Deeper**: summary `llm-dlc/traces/01a25010-8dd7-72d3-9ed0-747c9eed06f6/summary.md`; redacted log snapshots `llm-dlc/traces/01a25010-8dd7-72d3-9ed0-747c9eed06f6/logs/` (`python3 llm-dlc/tools/sync.py adopt-logs` brings them when they are missing); round results `llm-dlc/loops/rounds/in-the-loop-concurrency-proof-library/7/results/9f76dda5c91368b8c99a1628bd61bf8d52e0eb63a65a5b5f2f4346d84fa0d232.md`.
- **Curation**: curated 2026-12-07T11:18:42Z by Codex thread 01a20c2d-af08-7933-a0ff-b6cdac9c99e4, for round 7 of `in-the-loop-concurrency-proof-library`.
<!-- state {"client":"codex","curated":{"at":"2026-12-07T11:18:42Z","by":"Codex thread 01a20c2d-af08-7933-a0ff-b6cdac9c99e4","rounds":["in-the-loop-concurrency-proof-library/7"]},"effort":"max","flagged":false,"model":"gpt-6.2-astra","returned":["in-the-loop-concurrency-proof-library/7"],"rounds":["in-the-loop-concurrency-proof-library/7"],"source":"queue","stories":{"pr-jackson-core-1825-0561784f4790-brief":["4479b266cc64bc5909ee0437be4086260e9a212d89a3158296ce3cd64ef00407"]},"thread":"01a25010-8dd7-72d3-9ed0-747c9eed06f6","workspace":"proof-line-proving-8cb52e890168"} -->
<!-- /facts 76a1dcc6-0cb5-42bb-a4f2-d6c33f6f7d9c -->

**Settled.** From two repaired public method entries, each singly occupied starting cell gave one typed entry per completed path. The winning actor carried the installed pool and the original recycler. Every empty prefix was silent. Q15 used the separate recycler and adjacent buffer as its control. Q16 used the empty-release control. [Sealed round](../rounds/in-the-loop-concurrency-proof-library/7/results/9f76dda5c91368b8c99a1628bd61bf8d52e0eb63a65a5b5f2f4346d84fa0d232.md)

The 63.9-second proof step retained both first-exchanger witnesses with the peer still at instruction zero. An unassigned local stays distinct from a stored Java null. The checker rejected all six alterations. Collector receipt `8979b197d5c5` authenticates 11 outputs at source `a858a28e8030`. [Counts, controls and first attempts](../../../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-7/evidence-notes.md)

The occupied trace stops before the typed body executes. Q10 and Q11 need their earlier observations and both normal exits. Q12 needs its post-overlap borrower observation. Thread construction is still the full driver’s first stop. [Public review](../../../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-7/review.md)

<!-- /entry 76a1dcc6-0cb5-42bb-a4f2-d6c33f6f7d9c -->

<!-- entry f9db739d-0a58-4ec8-a96f-f566e1ab92b8 -->
### `f9db739d` (codex; a fork of `c3caedf3`; round 8)

<!-- facts f9db739d-0a58-4ec8-a96f-f566e1ab92b8 -->
- **Session** `f9db739d-0a58-4ec8-a96f-f566e1ab92b8` on codex (model `gpt-6.2-astra`, effort max), Codex thread `01a250a5-e45d-7461-9e68-12a4f8dfe23b`: a fork of the parent session `c3caedf3-7925-4cdf-aaa2-f3c5885dabb1` (the brief `in-the-loop-concurrency-proof-library`, its run `in-the-loop-concurrency-proof-library`), taken 2026-12-07T13:16:17Z; fork life `round`. Key `in-the-loop-concurrency-proof-library/codex`.
- **Rounds**: 8 of `in-the-loop-concurrency-proof-library`. **Workspace** `proof-line-proving-8cb52e890168`, generation 0. **Began** 2026-12-07T13:16:17Z; **ended** 2026-12-07T14:34:30Z (round 8 of in-the-loop-concurrency-proof-library was sealed: a fork with the life `round` serves one round, and the next round forks the brief's session afresh).
- **Cost**: $28.35 over 4 turn(s) of 1 case run(s), 1 of them of unknown cost.
- **Case turns**: 1.
  1. `pr-jackson-core-1825-f5629b01bee8-brief`, begun 2026-12-07T13:16:17Z (round 8, slot `jackson-recycler--pool-link-coverage-8`): case `verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-8`; pull request https://github.com/fasterxml/jackson-core/pull/1825, assessment `pool-link-coverage-8`; outcome **reported**; landed as `vwyrxtvz`; results `verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-8/review.md`, `verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-8/review.json`; its run `pr-jackson-core-1825-f5629b01bee8-brief`: `llm-dlc/loop-summaries/single-pr-jackson-core-1825-f5629b01bee8-brief/loop.log`, `llm-dlc/loop-summaries/single-pr-jackson-core-1825-f5629b01bee8-brief/events.jsonl` (in the watcher's checkout); member record `llm-dlc/loops/rounds/in-the-loop-concurrency-proof-library/8/members/jackson-recycler--pool-link-coverage-8.json`; story added (sha256 `1274b002cfd2`).
- **Deeper**: summary `llm-dlc/traces/01a250a5-e45d-7461-9e68-12a4f8dfe23b/summary.md`; redacted log snapshots `llm-dlc/traces/01a250a5-e45d-7461-9e68-12a4f8dfe23b/logs/` (`python3 llm-dlc/tools/sync.py adopt-logs` brings them when they are missing); round results `llm-dlc/loops/rounds/in-the-loop-concurrency-proof-library/8/results/e54d13f17a8b65fe74cb2abc6f079dc03c270311cdd9cbdd953f07d47181d339.md`.
- **Curation**: waits for the parent, since round 8 of `in-the-loop-concurrency-proof-library` is back (`python3 llm-dlc/tools/fork_record.py curated in-the-loop-concurrency-proof-library f9db739d-0a58-4ec8-a96f-f566e1ab92b8` when it is done).
<!-- state {"client":"codex","effort":"max","flagged":false,"model":"gpt-6.2-astra","returned":["in-the-loop-concurrency-proof-library/8"],"rounds":["in-the-loop-concurrency-proof-library/8"],"source":"queue","stories":{"pr-jackson-core-1825-f5629b01bee8-brief":["1274b002cfd2e0b769c61acd19090270e8df93cbb8024d60bc661f8f8e77f48a"]},"thread":"01a250a5-e45d-7461-9e68-12a4f8dfe23b","workspace":"proof-line-proving-8cb52e890168"} -->
<!-- /facts f9db739d-0a58-4ec8-a96f-f566e1ab92b8 -->

#### Story of `pr-jackson-core-1825-f5629b01bee8-brief`

*From `verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-8/fork-story.md` (sha256 `1274b002cfd2`), in the fork's own words; the parent corrects and trims it.*

##### What I set out to do, the approach I took, and what worked

I followed a successful link from the repaired public method through typed entry and all returns. I factored the two-actor graph at the single shared-cell access in each invocation. Each factor kept the complete JVM stack, including suspended callers. I registered the unrestricted histories and the quiescent waves separately and used the shared permission graph to check every enabled actor and marking choice.

##### Major snags

- A second installation can use the same pool object while the first actor still holds the earlier installation. The observer can identify the object but cannot distinguish occurrences from identity alone. I selected each successful CAS in turn, retained its mark in the original stack and checked the two delivery orders with fresh occurrence numbers. Both same-pool selections and the distinct-pool controls ran in the first job. In snapshot `938ac3217b6a`, search for `later A substituted`.
- The occupied-link exit formats the attempted pool. The peer can return and relink during that formatting. I followed the original non-null JDK path into a final leaf with a constant string result. The proof retained that actor until its exception reached its caller. The first 83.8-second proof step covered both domains and both JVM controls. In the same snapshot, search for `peer-during-formatting`.
- A closed wave needs the peer's real public return even after typed entry has occurred. I kept the public exits in the debugger record and rejected an early next wave. The publishing unit test separately admits the same overlap in the unrestricted domain. Search for `test_wave_needs_both_public_returns` in snapshot `0662a9efc1dd`.

##### What to reuse

- `permission-history.json`, `leaf-definition.zip` and `public/caller/LeafObserver.java` pin the leaf bytes and count typed entries without modifying the callback.
- `public/adapter/leaf_steps.py` binds the original instructions and JDK dispatch. `public/adapter/history_cover.py` supplies the independent local equations and both cyclic schedule domains.
- `readback/check_cover.py` reconstructed both complete transition digests and all event counts from the collected private frames in one second. `readback/collector.json` authenticates that check. `evidence-notes.md` links the original witnesses and open operations.

##### What I would tell the next fork, and open questions

A graph state needs both invocation boundaries and the selected installation's location. The losing CAS and the empty exchange are visible actor steps even when the shared slot stays unchanged. The counts apply to two initialized actors and the exact returning leaf. A more general callback, weak memory or creation of the actors needs its own binding. Q10–Q12 retain their original two-revision endpoints. The occupied-null precedence question remains with its maintainer candidate.

<!-- /entry f9db739d-0a58-4ec8-a96f-f566e1ab92b8 -->

<!-- /entries -->
