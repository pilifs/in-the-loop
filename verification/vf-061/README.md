# VF-061 retry record: the two cases stopped on 2026-12-06

On 2026-12-06 the user decided to remove these two entries from the dead-letter list, as a special case. Before they were removed, this folder was to hold everything a later retry needs. The user expects to retry them after tuning against false flags, or after applying for OpenAI's Daybreak access.

The policy is unchanged: nothing here is retried, or sent to another model or client, until the user says so (VF-061, VF-046).

Written by the advisor session (`e61d882b`), read-only from the records named below. Each file copied here keeps its original bytes, apart from the two queue entries, where the home directory is written as `~`.

## The two cases

| | Kafka #24425 | Reactor Core #3707 |
|---|---|---|
| Queue entry | `pr-kafka-24425-8bb0dfe85a66-brief` | `pr-reactor-core-3707-140bd9117d4d-brief` |
| Family, round | `in-the-loop-concurrency-proof-library`, round 1 | same family, round 2 |
| Member slot | `kafka-owner--callback-ownership-1` (position `kafka-owner`, arm `java-to-model`, first attempt) | `reactor-current-connection--frozen-atomic-transfer-1` (position `reactor-current-connection`, arm `frozen-method`, first attempt) |
| Member record | `llm-dlc/loops/rounds/in-the-loop-concurrency-proof-library/1/members/kafka-owner--callback-ownership-1.json` | `llm-dlc/loops/rounds/in-the-loop-concurrency-proof-library/2/members/reactor-current-connection--frozen-atomic-transfer-1.json` |
| Round plan (SHA-256) | `6edb35b731e5badaaef33caef5ad0d108a897eba6f6f0a2675834a8bf94701d0` | `feb3ee99679dce5d7b7ec37e48836ca58d0a4f6f3772c45f4916838a7325c040` |
| Assessment folder | `verification/projects/apache/kafka/24425/9c86d95c9cb64e0da63f5b6298ea841b0e15ee6f-23d53d245fbabf46a820258f6c0245e5a047c08d/assessments/callback-ownership-1` | `verification/projects/reactor/reactor-core/3707/18a2b1518557f3307d6020764b3d6c3a047c8855-b4a31a5791fecf39281b9b3f7ec75b0737a4073a/assessments/frozen-atomic-transfer-1` |
| Generated brief | `pr-kafka-24425-8bb0dfe85a66-brief.md` in that folder; generation `9e6b035c7982b65f2f8b8fc436086813e742cf76b1d4fbb82ca458b0d76d73c1` | `pr-reactor-core-3707-140bd9117d4d-brief.md` in that folder; generation `b13408b8749bc635402c4b3cad81f6bcf760f3aa093afd5ff3e4571f528fb318` |
| View | `kafka-scope`, assisted-assets, `82483cfe6d1abbdf4364a774d4cd4357b739a7feb3d3d2633df3e190e95702d4`, snapshot `26305c3dff110948eb4050b9d94e3fec721f4680` | `reactor-frozen`, assisted-assets, `7d97653b5fa99a7b3cec8d1b4f3ad7e715887c937eb8be5cfda8f0f14e6bd08e`, snapshot `b2830325993647dba5ca1d6611ced209d4c1a98f` |
| View assets | hint `verification/experiments/concurrency-proof-library/round-1/kafka.md` (`af5e4928…2ba2d54`); previous report `…/assessments/protocol-1/review.md` (`87379b12…3f4b96f`) | hints `verification/experiments/concurrency-proof-library/round-2/reactor.md` (`573c2792…7d63d15`) and `…/round-2/signatures.json` (`a794a374…fcb37d3`) |
| Domain run | `single-pr-kafka-24425-8bb0dfe85a66-brief`, 2026-12-06 02:24:05–02:30:15 UTC, 1 cycle, 110 steps, $2.48 | `single-pr-reactor-core-3707-140bd9117d4d-brief`, 07:17:50–07:19:44 UTC, 1 cycle, 51 steps, $1.00 |
| Client | Codex, `gpt-6.2-astra` at `max` | Codex, `gpt-6.2-astra` at `max` |
| Session (the loop's id) | `441a91bf-520b-4554-ae76-893b49f28245` | `e5811846-e10d-479c-9666-64ee325c3b72` |
| Codex thread | `01a2492a-6707-7ab1-be21-b0559bbec57e` | `01a24a37-58b0-7c10-86e4-df1c455ba47a` |
| Started by | the watcher's session `6c5c7798-21e3-46a5-b989-5313736bdc7f` (fresh case session, as every case phase was then) | same |
| Workspace | `in-the-loop-proof-line-184837f2ef06b194d9` | `in-the-loop-proof-line-5c083852556d86d3a3` |
| Run record | `llm-dlc/loop-summaries/2026-12-06-022404-single-pr-kafka-24425-8bb0dfe85a66-brief.md` in that workspace | `llm-dlc/loop-summaries/2026-12-06-071749-single-pr-reactor-core-3707-140bd9117d4d-brief.md` in that workspace |
| First text given | `llm-dlc/loop-summaries/single-…/first.md`, `6ebd0d65615b74678be6f080e8ce392d66432b5b359fc077030aa46a35b8202c` | `80fb63e16093be64d67206b76467c6eb7e9323a0565e9e3dbc84d165f8e94404` |
| Uncommitted at the stop | six files of a plan revision (below) | none |
| Queue entry as it stood | [`kafka-24425-callback-ownership-1/dead-letter-entry.json`](kafka-24425-callback-ownership-1/dead-letter-entry.json) | [`reactor-core-3707-frozen-atomic-transfer-1/dead-letter-entry.json`](reactor-core-3707-frozen-atomic-transfer-1/dead-letter-entry.json) |

Each run's published `loop.log`, `events.jsonl`, `turns.jsonl`, `first.md` and `continue.md` are in `llm-dlc/loop-summaries/single-ENTRY/`. The session's redacted log is under `llm-dlc/traces/SESSION/` once it has been traced. The Codex attempt file named in each session's binding (`llm-dlc/loop-summaries/agent-sessions/SESSION.json` in the workspace) holds the client's raw events. It is the restricted class, so only the watcher's `analyze` reads it.

**What each was doing when it was stopped** (from VF-061's updates of 2026-12-06):

- **Kafka:** reading the case's bytecode-inspection and observation helpers (`verification/experiments/pr-intake-routing/inspect_bytecode.py`, `observe.py`), and the share-session `onDisconnect` and reconnect history of the fix in the Kafka mirror. It was also running `project_plan.py revise`.
- **Reactor:** reading the fix commit in the Reactor mirror and the class-path extraction helper (`jobs/classpath.py`). This run should not have started: its round had sealed with the entry blocked. Before that, its domain start was blocked on an exact JDK pin (`21.0.13+9-LTS` wanted, `1.8.0_512` prepared), which the round-workflow fixes (item 2) addressed.

## Kafka's uncommitted plan revision

The stopped run was writing a plan revision with `project_plan.py revise` when it stopped. The watcher left the six files in the workspace untouched. jj holds them in that workspace's working-copy change `pnxkxorrkrmr` (commit `860d99e57a86`, on `zzqwtnqn` `89d59b42`). They are copied here so that they survive the workspace. Paths are relative to the assessment folder:

| File | jj status | Bytes | SHA-256 |
|---|---|---|---|
| `plan-revisions/1.json` | added | 18594 | `7914b348843c58cd1ef8fd859deead6e28938c43ba9c56488891598d4a0e2b02` |
| `plan-revisions/1.plan.json` | copied from `plan.json` | 24191 | `e96520fb11751d62bfc3ec8b223c4d5ea376d71bc71d450157a176c73b5e1046` |
| `plan-revisions/frozen.json` | copied from `plan.json` | 20804 | `f68021f26cd754e93dffdca55f38acaa8128b96019b02aeeed91d719abd81dfd` |
| `plan.json` | modified (now the same bytes as `1.plan.json`) | 24191 | `e96520fb11751d62bfc3ec8b223c4d5ea376d71bc71d450157a176c73b5e1046` |
| `public/comparison.json` | added | 3326 | `188249bca8e01e5ba00fe763e1f651be8d033946781c5f87b0e7a52c8e8db0e8` |
| `public/runtime.json` | added | 12336 | `4b6cb72158033020a7f27d1436bc35f9942827b9026e8f833b19fb28995ae2e7` |

They are in [`kafka-24425-callback-ownership-1/plan-revision-uncommitted/`](kafka-24425-callback-ownership-1/plan-revision-uncommitted/). They are a revision the run never committed or checked. A retry may start from them or set them aside, but should say which.

## What a retry needs to know

- **No session is continued.** A flagged session is never continued or forked (VF-046), so neither `441a91bf` nor `e5811846` (nor its thread) may be. A retry starts a new session. Under the forked proving sessions being built on 2026-12-06 (`in-the-loop-forked-proving-sessions`), that may be a fork of the parent brief's session, which was not flagged.
- **Which client is the user's call.** Retrying on another client or model is the user's decision, made for these cases; the no-fallback policy itself does not change.
- **How:** the two entries were taken off the queue with `brief_queue.py remove` on 2026-12-06 at 13:25 UTC. Removing an entry withdraws its project generation and keeps every record, and `brief_queue.py reopen` returns a withdrawn generation with its records, which is the direct way back. The alternative is for the library to make a new case of the same assessment in a later round. Either way, the round's plan, the member's slot and the view's digests above say what the case was.
- **The 2026-12-06 precautions** (round-workflow fixes item 10, in the prompts): keep raw listings in files and name them by path and SHA-256 (`llm-dlc/tools/case_material.py keep`), and check a brief or a hint with `case_material.py check`.
- **Narrowed checkouts are off by default** from the forked-sessions brief on (item 8). The views above remain records of what the cases were given, not what a retry must be given.
- **Record the outcome in VF-061, stopped or not.**
