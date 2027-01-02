# Cleanup after the restructure

**Deferred items · started 1 January 2027 at Filip's word**

This page tracks the smaller things that the [restructure](restructure.md) leaves for later, so that the code still
reaches its target structure. Nothing here holds up the end of the restructure, and nobody starts an item until Filip says so.

Two kinds of work have pages of their own and don't belong here:

- the checker, the examples and the Java workflow, in the [Java plan](java-proof-restructure.md)
- session history, in the [session plan](session-restructure.md)

## Status

| ID | State | Deliverable | Why it waits, and what has to come first |
| --- | --- | --- | --- |
| D1 | Deferred | Move the tools for redaction, approvals, held results, promotion and sync out of `llm-dlc/tools` and [`factory/older/sync_commands`](factory/older/sync_commands/) to `build/publication/` and `build/commands/`, as the [folder map](restructure.md#folder-map) says. [These files](#the-files-of-d1) belong to it. This was row H2.23. | Filip, 1 January 2027: they will move later, and it's fine for now that they stay. Client hooks and allowed commands name `llm-dlc/tools/sync.py`, and the release's list of judging tools names others. Only Filip changes those, so the move needs a plan that Filip agrees to first. Comes after H2.18. |
| D2 | Deferred | Find the place of the loop helpers `feature-loop.sh`, `loop-common.sh`, `native-session.sh`, `run_common.py` and `queue_lock.py`, and move them. | A run starts `feature-loop.sh` by its path, and that loads `loop-common.sh`. People load `native-session.sh` by its path. The queue and the runs import the two modules by their bare names. Comes after C2 and H2.5. Move them while no run is at work. A comment in `feature-loop.sh` and one in `loop-common.sh` still name `factory/briefs/compaction_watch.py`, which is now in `build/orchestration/runs/`. |
| D3 | Deferred | Decide where `agy_guard.py` and `vm_inventory.py` belong. | The first is a client hook, so its path is in settings that only Filip changes. It can go with D1. The second is a tool for the machine and has no owner yet. |
| D4 | Deferred | Remove `raw_logs_until_itl.py`. | It is temporary. It can go once `itl` records every agent and has a check of its own that names logs without a complete copy (VF-147). |
| D5 | Open gap | Install Nextest in isolation and check it with real archives. | Filip dropped this check in the restructure. Its job is held, and row T3 of the [status](restructure.md#migration-status) records the gap. Cargo stays the fallback. |
| D6 | Open finding | Repair the offline OpenCode worker that sometimes misses a stop. | VF-219 in the [findings](verification/findings.md). Seen only with offline workers and scripted clients, in round `ink-q323`. |
| D7 | Filip's decision | Switch on the recording of agent turns for live clients. | It is built and off ([how to turn it on](build/orchestration/clients/README.md#record-the-turns-of-a-launch)). This was left open in P4.2. |
| D8 | Deferred | Show why a job failed inside the runner. | The watcher saw a summary in A2.4 that said only `error: ;`. The reason is in the job's `pipeline-error.json`. The runner leaves the exception's text out on purpose, because it can contain a job's data. So Filip decides first what may be shown, for example only the kind of error and the place in the code. |

### The files of D1

Until D1 starts nobody moves these. What they import keeps its present name. All are in `llm-dlc/tools` unless it says otherwise.

- Redaction: `redaction_rules`, `redactor`, `detections`, `trace_literals`, `profile_rules`
- Approvals: `delegation`, `decisions_store`, `policy_client`, `disclosure`, `review_attention`, `review_index`
- Held results: `held_policy`, `held_results`, `hold_impact`, `experiment_results`
- Promotion: `promotion`, `promotion_records`, `release_delivery`, `checkpoint`
- Sync: `sync_interfaces`, and [`factory/older/sync.py`](factory/older/sync.py) with its commands
- The [publication guard](llm-dlc/publication-guard.md): the package `publication_guard`. Filip's answer didn't name it. It stays like the others, but whether it moves later is a decision of its own.

## Add or close an item

- Add an item when a row of the restructure closes and leaves something small behind. Name the row, the reason and what has to come first.
- Write a finding in the [findings](verification/findings.md) and link it here. Don't describe a possible security problem on this page.
- Close an item with the revision that finished it. If Filip decides against one, keep the row and write down the decision.
- Before an item moves a folder or file, follow [the steps for a move](restructure.md#before-a-move).
