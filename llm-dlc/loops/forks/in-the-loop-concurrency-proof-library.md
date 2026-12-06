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
- **Seeded from history**: rounds 1, 2, 3 of `in-the-loop-concurrency-proof-library`, from their results receipts and the kept entries `verification/vf-061/kafka-24425-callback-ownership-1/dead-letter-entry.json`, `verification/vf-061/reactor-core-3707-frozen-atomic-transfer-1/dead-letter-entry.json` (`fork_record.py seed`). Those cases ran one fresh session each: 4 have an entry below, 2 of them flagged by the provider.
- **Cases of those rounds with no session**: 3.
  - round 1, slot `jackson-recycler--pool-link-coverage-1`: pull request https://github.com/fasterxml/jackson-core/pull/1825, assessment `pool-link-coverage-1`; outcome **blocked** (step at notes); no session: its proof never began; case `verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-1`.
  - round 1, slot `kafka-owner--protocol-1`: pull request https://github.com/apache/kafka/pull/24425, assessment `protocol-1`; outcome **refused**: the review it observes is not on the landed line as named, reported for this question; no session: its proof never began.
  - round 3, slot `reactor-current-connection--frozen-atomic-transfer-2`: pull request https://github.com/reactor/reactor-core/pull/3707, assessment `frozen-atomic-transfer-2`; outcome **refused** (view): its view cannot be given as declared: verification/projects/reactor/reactor-core/3707/18a2b1518557f3307d6020764b3d6c3a047c8855-b4a31a5791fecf39281b9b3f7ec75b0737a4073a/assessments/frozen-atomic-transf...; no session: its proof never began.
<!-- state {"entries":{"441a91bf-520b-4554-ae76-893b49f28245":{},"5aaddcee-537c-4239-86b7-87e9d666f609":{"stories":{"pr-jackson-core-1825-0fd665985893-brief":["844d89f341cfe67ae66041baa9b93e8d44cc12c2290b637a7890d06ced589774"]}},"62f4709d-cd0f-469f-8440-1afef7729d8f":{"stories":{"pr-jackson-core-1825-c56f36d76d7b-brief":["d1ce677adbb95d36682febee9e9544a16e45018ec3c192c3f5f04f67d2953b78"]}},"e5811846":{}},"seed":{"held":["verification/vf-061/kafka-24425-callback-ownership-1/dead-letter-entry.json","verification/vf-061/reactor-core-3707-frozen-atomic-transfer-1/dead-letter-entry.json"],"parent":"in-the-loop-concurrency-proof-library","rounds":["1","2","3"]}} -->
<!-- /facts family -->

## The parent's section

### What the brief is after

*(the parent writes this)*

### What is settled

*(results and decisions a fork can build on without checking again, each with the record that shows it)*

### Conventions

*(names, layouts and habits the family's cases share)*

### Where things are

*(scripts, harnesses, hint files and models, by path)*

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
- **Curation**: nothing to curate: the session was flagged, and it left no story.
<!-- state {"client":"codex","effort":"max","flagged":true,"model":"gpt-6.2-astra","rounds":["in-the-loop-concurrency-proof-library/1"],"seed":{"held":"verification/vf-061/kafka-24425-callback-ownership-1/dead-letter-entry.json","parent":"in-the-loop-concurrency-proof-library","round":"1","slot":"kafka-owner-\u002dcallback-ownership-1"},"source":"seed"} -->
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
- **Curation**: seeded from history; the parent has not curated it.
<!-- state {"client":"codex","flagged":false,"model":"gpt-6.2-astra","rounds":["in-the-loop-concurrency-proof-library/2"],"seed":{"parent":"in-the-loop-concurrency-proof-library","round":"2","slot":"jackson-recycler-\u002dpool-link-coverage-2"},"source":"seed","stories":{"pr-jackson-core-1825-0fd665985893-brief":["844d89f341cfe67ae66041baa9b93e8d44cc12c2290b637a7890d06ced589774"]},"thread":"01a249b9-487f-7993-aa9d-3f1fae0b1957"} -->
<!-- /facts 5aaddcee-537c-4239-86b7-87e9d666f609 -->

#### Story of `pr-jackson-core-1825-0fd665985893-brief`

*From `verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-2/review.json` (sha256 `844d89f341cf`), the case's reported review and not the session's own words; the parent has not curated it.*

##### What I set out to do, the approach I took, and what worked

Observe pool ownership and exception dispatch on both original Jackson Core builds. Check the repaired release’s exchange of the exact receiver’s pool reference with null on one serial path.

Primary outcome: covered. Side conclusions: 12 finite original JVM, 1 formal proof, 1 open.

##### Major snags

- None is named in the review.

##### What to reuse

- Prior work it built on: The pool recorder adapts the ordered events in Jackson Core #1695 and the argument-identity check in #1693. The exact fixture paths, evidence revisions and the limits of example 650 are recorded in [the case evidence notes](evidence-notes.md).
- Its evidence notes: `verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-2/evidence-notes.md`.
- The hint files it was given: `verification/experiments/concurrency-proof-library/round-2/jackson.md`, `verification/experiments/concurrency-proof-library/round-2/qualified.json`, `verification/experiments/concurrency-proof-library/round-2/signatures.json`, `verification/setups/pr-jackson-core-1825-c5af6af50249/setup-record.md`.

##### What I would tell the next fork, and open questions

- Remaining defect (`q6`): Parent enters the handler with exactly IllegalStateException. Fix bypasses it with exactly NullPointerException. Both give (true,0) at catch and then (false,1) with only A(r,false) after a normal release.
- Open, for the maintainer: When an already-linked recycler receives withPool(null), should the existing owner take precedence so callers can catch IllegalStateException, or is rejecting null first with NullPointerException the intended behavior?
- Limitation: Keep the first missing bytecode or JDK binding and its raw receipt if the qualified transition cannot be reached.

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
- **Curation**: nothing to curate: the session was flagged, and it left no story.
<!-- state {"client":"codex","effort":"max","flagged":true,"model":"gpt-6.2-astra","rounds":["in-the-loop-concurrency-proof-library/2"],"seed":{"held":"verification/vf-061/reactor-core-3707-frozen-atomic-transfer-1/dead-letter-entry.json","parent":"in-the-loop-concurrency-proof-library","round":"2","slot":"reactor-current-connection-\u002dfrozen-atomic-transfer-1"},"source":"seed"} -->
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
- **Curation**: seeded from history; the parent has not curated it.
<!-- state {"client":"codex","flagged":false,"model":"gpt-6.2-astra","rounds":["in-the-loop-concurrency-proof-library/3"],"seed":{"parent":"in-the-loop-concurrency-proof-library","round":"3","slot":"jackson-recycler-\u002dpool-link-coverage-3"},"source":"seed","stories":{"pr-jackson-core-1825-c56f36d76d7b-brief":["d1ce677adbb95d36682febee9e9544a16e45018ec3c192c3f5f04f67d2953b78"]},"thread":"01a24a60-c086-7eb0-897f-663b6e0d921d"} -->
<!-- /facts 62f4709d-cd0f-469f-8440-1afef7729d8f -->

#### Story of `pr-jackson-core-1825-c56f36d76d7b-brief`

*From `verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-3/review.json` (sha256 `d1ce677adbb9`), the case's reported review and not the session's own words; the parent has not curated it.*

##### What I set out to do, the approach I took, and what worked

Follow a detached pool link across a new installation before callback entry, including a second installation of the identical pool.

Primary outcome: covered. Side conclusions: 14 finite original JVM, 2 open.

##### Major snags

- A publication stop: The publisher refused the finite JVM observation because the source comparison encoded a Unicode apostrophe as a JSON escape. The worker serializes its parsed comparison as UTF-8 before measurement. The caller sources match, and writing the identical JSON value with the worker encoding gives the recorded digest. (`verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-3/first-publication-stop.json`).

##### What to reuse

- Prior work it built on: Adapt EW-1 (#1695) and #1693's callback identity check. Reuse the setup, six serial histories, original strict exchange and model controls with their own paths, revisions and bounds.
- Its evidence notes: `verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-3/evidence-notes.md`.
- Its protocol model `pool-link-permission`: `verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-3/model.manifest.json`.
- The hint files it was given: `examples/650-reference-array-atomics/protocol/model-runs/20261206-063809-check-every-transition-of-the-single-slo-5440fefee7b2/controls.json`, `examples/650-reference-array-atomics/protocol/protocol-question.json`, `verification/experiments/concurrency-proof-library/round-2/signatures.json`, `verification/experiments/concurrency-proof-library/round-3/jackson.md`, `verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-2/evidence-notes.md`, `verification/setups/pr-jackson-core-1825-c5af6af50249/setup-record.md`.

##### What I would tell the next fork, and open questions

- Remaining defect (`q6`): Parent enters the duplicate handler with IllegalStateException. Fix reaches the outer handler with NullPointerException. Both show (true,0) at catch and (false,1) after the sole A(r,false) delivery.
- Open, for the maintainer: When an already-linked recycler receives withPool(null), should the existing owner take precedence so callers can catch IllegalStateException, or is rejecting null first with NullPointerException the intended behavior?
- Limitation: prepare and run the registered claim on its original deployment

<!-- /entry 62f4709d-cd0f-469f-8440-1afef7729d8f -->

<!-- /entries -->
