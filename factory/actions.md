# Every action, and what itl records of it

An action changes something: a file, a store, a process or something outside this machine. `itl` is meant to record every one of them.
`python3 factory parity show` counts this list, and `python3 factory parity show 3` shows what is still missing in area 3.

| In itl | Meaning |
|---|---|
| itself | The code that acts tells `itl`, with who, when and what led to it |
| in part | The same, but something is missing, or only some of the ways to do it are recorded |
| copied | A program copies it into `itl` afterwards, mostly without who and when |
| missing | `itl` knows nothing of it |

- **Change a row in the same commit that changes what `itl` gets,** and add a row for a new action. A quick test notices a function that is gone.
- **"Kept today"** names the older record. The ledger, the landing record and the landing journal belong to the [commit writer](../llm-dlc/README.md). "Nowhere" means that nothing lasting is left, so a dark run could never be compared.
- **The numbers of the areas** are the order in which they move to `itl`.
- The list comes from an audit of 23 December 2026, which read the code of every action.

## 1 Follow-up work after a landing

| Action | Carried out by | Kept today | In itl |
|---|---|---|---|
| Ask for a page to be rendered | `llm-dlc/tools/writer_projections.py` `schedule` | ledger | copied |
| Notice new evidence for a review | `llm-dlc/tools/writer_projections.py` `schedule` | ledger | copied |
| Publish a rendered page or a review | `llm-dlc/tools/writer_projections.py` `render` | ledger | copied |
| Say what a landed job result asks of people | `build/landing/rules/landings.py` `receipt_fact` | ledger | copied |
| Raise a problem of a job | `build/orchestration/queue/writer_attention.py` `record_job_actions` | ledger | copied |
| Clear a problem of a job | `build/orchestration/queue/writer_attention.py` `record_job_actions` | ledger | copied |
| Create the local operational store | `build/observability/database.py` `init` | private database | missing |
| Advance recorded actions, jobs and receipts | `build/observability/project.py` `catch_up` | private database | missing |
| Observe local job states and retained attempts | `build/observability/local.py` `Session` | private database | missing |
| Project retained brief and run events | `build/observability/activity_events.py` `catch_up` | private database | missing |
| Publish a verified observation of the briefing inputs | `build/observability/briefing.py` `publish` | private database | missing |
| Publish a private pairs observation | `build/observability/pairs.py` `publish` | private database | missing |
| Record invented briefing inputs and project the rehearsal | `build/orchestration/pairs/pair_briefing_store.py` `update` | private fixture database | missing |
| Record an isolated campaign queue decision and its reservation | `build/orchestration/campaigns/campaign_queue.py` `_write` | temporary Work journal | itself |
| Serve a disposable board and briefing | `build/orchestration/pairs/pair_briefing_rehearsal.py` `main` | temporary home and two Unix sockets | missing |
| Pair an invented operator for one briefing | `build/orchestration/pairs/pair_briefing_auth.py` `exchange` | memory only | missing |
| Reserve a synthetic review | `build/orchestration/pairs/pair_briefing_journal.py` `accept` | temporary Work journal and private manifest | itself |
| Claim or renew the scripted review | `build/orchestration/pairs/pair_briefing_journal.py` `claim` | temporary Work journal | itself |
| Settle the scripted review and release its slot | `build/orchestration/pairs/pair_briefing_journal.py` `finish` | temporary Work journal and private receipt | itself |
| Refuse or permit a private pairs observation | `build/observability/pairs_policy.py` `configure` | local operator setting | missing |
| Start or stop the private pairs listener | `build/orchestration/pairs/pairs_provider.py` `serve` | local Unix socket | missing |
| Replace the operational views after verified replay | `build/observability/maintenance.py` `_rebuild` | private database | missing |
| Note an intervention in a run | `build/orchestration/queue/writer_attention.py` `record_report` | ledger | copied |
| Count the interventions of a period | `build/orchestration/queue/writer_attention.py` `record_report` | ledger | copied |
| Retry a piece of work by hand | `factory/older/sync_commands/writer.py` `run` | ledger | in part |
| Close old work by a plan | `build/landing/service/writer_backlog.py` `reconcile` | ledger | in part |
| Upload a landing's logs to the private archive | `build/landing/writer_effects.py` `transfer` | archive journal | in part |
| Delay a page, or cover it by a later one | `llm-dlc/tools/writer_projections.py` `schedule` | ledger | in part |
| Take, keep, retry and finish a piece of work | `build/landing/writer_ledger.py` `claim` | ledger | in part |
| Give follow-up work to `itl`, or take it back | `build/observability/effects.py` `hand_over` | writer's control file | missing |

## 2 Reviews

| Action | Carried out by | Kept today | In itl |
|---|---|---|---|
| Record what people decided about findings | `llm-dlc/tools/writer_projections.py` `choose` | ledger | copied |
| Record the judgments that landed with a case | `llm-dlc/tools/judged_results.py` `recorded` | decisions file | copied |
| Mark a judgment as complete | `llm-dlc/tools/judged_results.py` `judge` | the case's file | missing |
| Hold a possible security problem | `llm-dlc/tools/held_results.py` `add` | private file | missing |
| Clear, keep or restore a hold policy | `llm-dlc/tools/held_policy.py` `apply` | authoritative private hold and setting history | missing |
| Save the local hold comparison for the writer line | `llm-dlc/tools/hold_impact.py` `_read` | private counts | missing |
| Refresh the local review inventory | `llm-dlc/tools/review_index.py` `replace` | private SQLite file | missing |
| Schedule, acknowledge, reopen or undo a review group | `llm-dlc/tools/review_attention.py` `apply` | private action history | missing |
| Ask for a review | `llm-dlc/tools/writer_reviews.py` `register` | ledger | copied |
| Let review evidence wait, or block it | `llm-dlc/tools/writer_reviews.py` `intake` | ledger | in part |

## 3 Jobs and setup

| Action | Carried out by | Kept today | In itl |
|---|---|---|---|
| Check development sources with configured linters | `build/checks/source_lint.py` `run` | local diagnostics | missing |
| Install a pinned development tool individually or during group sync | `build/checks/toolchains.py` `publish` | user tool directory | missing |
| Submit a job | `build/jobs/pipeline.py` `cmd_submit` | job file | in part |
| Submit a batch, move or withdraw a row | `build/jobs/pipeline.py` `cmd_submit_manifest` | job file | itself |
| Resubmit or supersede a job | `build/jobs/pipeline.py` `cmd_resubmit` | job file | itself |
| Ask for a readiness | `build/jobs/pipeline.py` `cmd_submit` | job file | in part |
| Answer a readiness request with a resolution job | `build/jobs/pipeline.py` `cmd_resolve` | job file | in part |
| Set or clear a priority | `build/jobs/pipeline.py` `cmd_prioritize` | priorities file | missing |
| Announce a commit to the runner | `build/jobs/pipeline.py` `cmd_nudge` | job times | missing |
| Ask for a collection now | `build/jobs/pipeline.py` `request_collection` | nowhere | missing |
| Stop admission (drain) | `build/jobs/pipeline.py` `cmd_drain` | nowhere | missing |
| Admit jobs again | `build/jobs/pipeline.py` `cmd_admit` | nowhere | missing |
| Give or withdraw early-setup permits | `build/orchestration/queue/brief_queue.py` `write_permits` | nowhere | missing |
| Allow a source | `build/jobs/pipeline.py` `answer_source` | machine grants and committed source decisions | missing |
| Approve a stand-in for a source | `build/jobs/pipeline.py` `answer_source` | machine grants and committed source decisions | missing |
| Commit pending or earlier source decisions | `build/jobs/source_grants.py` `record` | verification/source-grants | missing |
| Start a runner | `build/orchestration/queue/queue_keeping.py` `ensure_runner` | nowhere | missing |
| Hand the runner over to landed code, or refuse | `build/jobs/pipeline.py` `handed_over` | handover log | missing |
| End a runner | `build/jobs/pipeline.py` `cmd_run` | nowhere | missing |
| Remove a dead runner's claim | `build/jobs/pipeline.py` `_release_dead_owners` | nowhere | missing |
| Hold, block, postpone or refuse a job | `build/jobs/pipeline.py` `cmd_run` | decision files | in part |
| Bind a returned job to a guarded worker command | `core/engine/cli/src/events/worker/jobs.rs` `stage` | submission and returned job | in part |
| Admit a job | `build/jobs/pipeline.py` `permit_claim` | attempt file | copied |
| Open an attempt | `build/jobs/attempts.py` `begin` | attempt file | in part |
| Allocate and lease the attempt's storage | `build/jobs/storage.py` `allocate` | storage journal | missing |
| Prepare the work folder, lay needed files | `build/jobs/pipeline.py` `prepare` | result | in part |
| Start a step | `build/jobs/pipeline.py` `run_steps` | result | missing |
| Stop a step (stalled, ceiling, cancelled) | `build/jobs/pipeline.py` `stop` | result | in part |
| Stop the newest job for the machine's memory | `build/jobs/pipeline.py` `relieve` | result | in part |
| Take or give back a download turn | `build/jobs/readiness.py` `turn` | nowhere | missing |
| Slow down for a host, or speed up again | `build/jobs/readiness.py` `note_host_throttle` | nowhere | missing |
| Fetch a file from an outside source | `build/jobs/readiness.py` `authorise` | readiness receipt | missing |
| Seal originals and upload them | `verification/capture.py` `sealed_run` | archive journal | in part |
| Stage the result | `build/jobs/pipeline.py` `finish_result` | result | itself |
| Finish the attempt | `build/jobs/pipeline.py` `_execute` | attempt file | itself |
| Delete an attempt's work folder | `build/jobs/attempts.py` `release` | attempt file | missing |
| Hand the work folder to a review | `build/jobs/storage_review.py` `handoff` | storage journal | missing |
| Give the claim back | `build/jobs/pipeline.py` `release` | nowhere | missing |
| Recognise and seal an interrupted attempt | `build/jobs/pipeline.py` `recover` | attempt file | missing |
| Run a release rehearsal | `build/jobs/pipeline.py` `admit_rehearsal` | result | in part |
| Collect a result: apply, keep or refuse its outputs | `build/jobs/pipeline.py` `collect_locked` | result | in part |
| Run a hook after a collect | `build/jobs/pipeline.py` `cmd_collect` | nowhere | missing |
| Delete the staged copy | `build/jobs/pipeline.py` `release_admitted` | storage journal | missing |
| Set an unsealed result aside | `build/jobs/pipeline.py` `release_staged` | a folder | missing |
| Delete a kept work folder (prune) | `build/jobs/pipeline.py` `prune_workdirs` | attempt file | missing |
| Save the outputs of old failed runs | `build/jobs/pipeline.py` `recover_kept_outputs` | archive journal | missing |
| Give the queue's upkeep to the service | `build/landing/writer_maintenance.py` `configure` | ledger | missing |
| Start and settle an operation of the keeper | `build/orchestration/queue/keeper_receipts.py` `begin` | keeper's state | copied |
| Raise or clear a keeper problem | `build/orchestration/queue/keeper_receipts.py` `observe` | ledger | copied |
| Deliver results to a session | `build/orchestration/queue/queue_keeping.py` `_mail` | nowhere | missing |
| Drop the note "collected, not committed" | `build/orchestration/queue/queue_keeping.py` `_retire_marker` | nowhere | missing |
| Write or change a setup request | `projects/java-proof-workflow/workloads/setup.py` `edit_request` | setup files | missing |
| Ask for one more task | `projects/java-proof-workflow/workloads/setup.py` `_add` | setup files | missing |
| Map a planned task to the project's | `projects/java-proof-workflow/workloads/setup.py` `_map` | setup files | missing |
| Record or replace a judgment | `projects/java-proof-workflow/workloads/setup.py` `_judge` | setup files | missing |
| Pin the inputs, with signature checks | `projects/java-proof-workflow/workloads/setup.py` `pin` | result | missing |
| Clone or update a mirror | `build/jobs/storage.py` `project_writer` | storage journal | missing |
| Match released inputs | `projects/java-proof-workflow/workloads/setup.py` `released` | result | missing |
| Install a JDK or a tool distribution | `projects/java-proof-workflow/workloads/setup.py` `install_distribution` | nowhere | missing |
| Resolve what a job needs: ready, or withheld | `build/jobs/readiness.py` `resolve` | readiness receipt | in part |
| Publish a bundle | `build/jobs/readiness.py` `_resolve` | readiness receipt | in part |
| Keep a tree that a task produced | `build/jobs/readiness.py` `produce` | readiness receipt | missing |
| Restore an input from the archive | `build/jobs/readiness.py` `restore_ready` | storage journal | missing |
| Bring a receipt to its short form | `build/jobs/readiness.py` `slim_file` | readiness receipt | missing |

## 4 Brief queue

| Action | Carried out by | Kept today | In itl |
|---|---|---|---|
| Add a brief | `build/orchestration/queue/brief_queue.py` `queued` | queue log | copied |
| Admit after preview | `planning/intake/intake_delivery.py` `_apply` | intake receipt | in part |
| Admit automatically | `planning/intake/intake_delivery.py` `_apply` | intake receipt | in part |
| Amend a brief | `planning/intake/intake_delivery.py` `_apply` | intake receipt | in part |
| Change the review of a stopped domain | `planning/intake/intake_delivery.py` `_apply` | queue log | missing |
| Restart an untouched domain | `planning/intake/brief_intake.py` `restart_domain` | queue log | copied |
| Finish an interrupted admission | `planning/intake/intake_delivery.py` `finish` | intake receipt | in part |
| Change an entry's settings | `build/orchestration/queue/brief_queue.py` `cli_set` | queue log | missing |
| Point an entry at another run | `build/orchestration/queue/brief_queue.py` `cli_set` | queue log | copied |
| Change the queue's defaults | `build/orchestration/queue/brief_queue.py` `cli_defaults` | queue log | missing |
| Move an entry | `build/orchestration/queue/brief_queue.py` `cli_move` | queue log | missing |
| Remove an entry | `build/orchestration/queue/brief_queue.py` `cli_remove` | queue log | copied |
| Hold the queue | `build/orchestration/queue/brief_queue.py` `cli_hold` | queue log | copied |
| Resume the queue | `build/orchestration/queue/brief_queue.py` `cli_resume` | queue log | copied |
| Hold the queue automatically | `build/orchestration/queue/brief_queue.py` `next_steps` | queue log | copied |
| Set an entry aside | `build/orchestration/queue/brief_queue.py` `cmd_hold_entry` | queue log | copied |
| Return an entry | `build/orchestration/queue/brief_queue.py` `cmd_release` | queue log | copied |
| Archive an entry | `build/orchestration/queue/brief_queue.py` `cli_archive` | queue log | missing |
| Change the machine's limits | `build/orchestration/queue/brief_queue.py` `cli_machine` | queue log | missing |
| Limit or pause early setups | `build/orchestration/queue/early_dispatch.py` `configure` | queue log | missing |
| Allow, retry or skip an early setup | `build/orchestration/queue/early_dispatch.py` `configure` | queue log | copied |
| Decide about withheld evidence | `build/orchestration/queue/preparation_withheld.py` `command` | queue log | copied |
| Upgrade or roll back a setup | `build/orchestration/queue/preparation_upgrade.py` `command` | setup receipt | missing |
| Start an early setup | `build/orchestration/queue/early_dispatch.py` `poll` | queue log | copied |
| Accept an early setup | `build/orchestration/queue/early_dispatch.py` `accept` | queue log | copied |
| Declare a run finished | `build/orchestration/runs/writer_runs.py` `_finish` | ledger | copied |
| Start a setup | `build/orchestration/queue/brief_queue.py` `launch_setup` | queue log | copied |
| Start a domain | `build/orchestration/queue/brief_queue.py` `step` | queue log | copied |
| Start a review | `build/orchestration/queue/brief_queue.py` `_start_review_step` | queue log | copied |
| Start a final pass | `build/orchestration/queue/brief_queue.py` `_start_final_step` | queue log | copied |
| Skip or warn about a review | `build/orchestration/queue/brief_queue.py` `_start_review_step` | queue log | copied |
| Waive a review | `build/orchestration/queue/brief_queue.py` `cli_waive_review` | queue log | copied |
| Save an agent's work, reset its workspace | `build/orchestration/runs/final_review.py` `preserve_partial` | run folder | missing |
| Land a phase | `build/orchestration/queue/brief_queue.py` `land_phase` | queue log | copied |
| Put review notes into the brief | `build/orchestration/queue/brief_queue.py` `step` | queue log | missing |
| Copy review notes to an outside file | `build/orchestration/queue/brief_queue.py` `_mirror_review_notes` | queue log | copied |
| Push a checkpoint after a brief | `build/orchestration/queue/brief_queue.py` `checkpoint` | queue log | copied |
| Clean up after a brief | `build/orchestration/queue/brief_queue.py` `cleanup` | queue log | copied |
| Mark a brief done | `build/orchestration/queue/brief_queue.py` `next_steps` | queue log | copied |
| Restart the queue with new code | `build/orchestration/queue/brief_queue.py` `hand_over` | queue log | missing |
| Write the files of a proof project | `llm-dlc/tools/project_plan.py` `observe_plan` | project files | in part |
| Change a brief file directly | `build/orchestration/runs/brief_records.py` `main` | brief file | missing |
| Replace an approved brief | `build/orchestration/runs/writer_runs.py` `replace_brief` | ledger | copied |
| Give the service the queue | `build/orchestration/queue/writer_polls.py` `configure` | ledger | copied |
| Acknowledge a notice | `build/orchestration/runs/conductor.py` `cmd_commands` | nowhere | missing |

## 5 Runs

| Action | Carried out by | Kept today | In itl |
|---|---|---|---|
| Start or continue a leg | `build/orchestration/runs/single_run.py` `cmd_loop` | ledger | itself |
| Make or move a workspace | `build/orchestration/runs/single_run.py` `workspace_folder` | nowhere | missing |
| Reserve a session on the machine | `build/orchestration/queue/machine_budget.py` `reserve` | nowhere | missing |
| Answer whether a run goes on | `build/orchestration/runs/single_run.py` `cmd_answer` | decision files | in part |
| Decide after a cycle, including silence | `core/orchestration/cycle_decision.py` `decide` | decision files and decided event | itself |
| Stop at the cycle count | `llm-dlc/tools/feature-loop.sh` `next_cycle` | run folder | in part |
| End a turn at a compaction | `build/observability/recording/loop_events.py` `check_compaction` | decision files | in part |
| Change the continue message | `build/orchestration/runs/single_run.py` `cmd_message` | run folder | missing |
| Change the cycle count | `build/orchestration/runs/single_run.py` `cmd_cycles` | nowhere | missing |
| Change the summary interval | `build/orchestration/runs/single_run.py` `main` | nowhere | missing |
| Stop a run after its cycle | `build/orchestration/runs/single_run.py` `cmd_stop` | ledger | copied |
| Stop a run now | `build/orchestration/runs/single_run.py` `cmd_stop` | ledger | copied |
| Settle a run whose controller vanished | `build/orchestration/runs/writer_runs.py` `reconcile_domain` | ledger | copied |
| End a stuck wait | `build/orchestration/runs/single_run.py` `cmd_unhang` | run folder | missing |
| Keep the jobs: collect, admit setup jobs, start the runner | `build/orchestration/queue/queue_keeping.py` `keep` | keeper's state | in part |
| Start an upload | `build/orchestration/queue/queue_keeping.py` `transfer_cases` | archive journal | missing |
| Land a run by hand | `build/orchestration/runs/single_run.py` `cmd_land` | ledger | copied |
| Write setup notes | `build/orchestration/runs/single_run.py` `cmd_notes` | run folder | missing |
| Tell a person to sign in | `build/orchestration/runs/single_run.py` `tell_person` | nowhere | missing |
| Record the end of a leg | `build/orchestration/runs/single_run.py` `cmd_loop` | ledger | itself |
| Start a turn | `build/observability/recording/claude_events.py` `launch` | run folder | itself |
| Run an isolated OpenCode or Pi turn | `build/orchestration/clients/managed_worker.py` `run` | private session binding | in part |
| Compact an isolated OpenCode or Pi session | `build/orchestration/clients/managed_worker.py` `run` | private session binding | missing |
| Reconcile an interrupted offline attempt | `build/orchestration/clients/managed_worker.py` `reconcile` | private session binding and completion | missing |
| Confirm a worker checkpoint and its tool pairs | `build/observability/recording/client_events.py` `worker_checkpoint` | private checkpoint and session binding | in part |
| Capture a verified offline transcript prefix | `build/orchestration/clients/offline_transcript.py` `capture` | private transcript and session binding | missing |
| Write the closing summary | `llm-dlc/tools/feature-loop.sh` `summarize` | run folder | itself |
| Stop a turn | `llm-dlc/tools/feature-loop.sh` `interrupted` | nowhere | in part |
| Compact a session | `llm-dlc/tools/feature-loop.sh` `compact_session` | run folder | itself |
| Run the hooks after a turn | `build/orchestration/clients/agent_client.py` `after_turn` | run folder | missing |
| Work in a session | `core/engine/cli/src/events/hooks.rs` `receive` | the client's own log | itself |
| Record the watcher's decision | `build/orchestration/runs/conductor.py` `record_decision` | decision files | missing |
| Record the user's review or answer | `build/libs/decisions.py` `cmd_review` | decision files | missing |
| Select a run's parent | `build/orchestration/runs/writer_runs.py` `select_parent` | ledger | copied |
| Change the recording policy | `build/libs/managed_recording.py` `main` | nowhere | missing |
| Seal a leg's recording | `llm-dlc/tools/recording_archive.py` `seal` | run folder | missing |

## 6 Archive and proof storage

| Action | Carried out by | Kept today | In itl |
|---|---|---|---|
| Set up a volume, or bind a verified copy | `build/jobs/storage.py` `initialize` | storage journal | missing |
| Allocate a scratch folder | `build/jobs/storage.py` `allocate` | storage journal | missing |
| Lease and finish a scratch folder | `build/jobs/storage.py` `lease` | storage journal | missing |
| Take back a dead process's lease | `build/jobs/storage.py` `reconcile_leases` | storage journal | missing |
| Publish an input into the volume | `build/jobs/storage.py` `publish` | storage journal | missing |
| Reference an input, or hold it for a queued job | `build/jobs/storage.py` `reference` | storage journal | missing |
| Reserve space for a collection, and complete it | `build/jobs/storage.py` `collected` | storage journal | missing |
| Decide what happens to a scratch folder | `build/jobs/storage.py` `record_review` | storage journal | missing |
| Report what could be released | `build/jobs/storage.py` `plan` | storage journal | missing |
| Release to the recycle folder | `build/jobs/storage.py` `release` | storage journal | missing |
| Undo a release, or call an input back | `build/jobs/storage.py` `undo` | storage journal | missing |
| Purge released data | `build/jobs/storage.py` `purge` | storage journal | missing |
| Seal an input in the archive | `build/jobs/replay_storage.py` `seal` | storage journal | missing |
| Rebuild the journal, or rescan | `build/jobs/storage.py` `reconcile` | storage journal | missing |
| Rename a project | `build/jobs/storage.py` `rename_project` | storage journal | missing |
| Practise a restore | `build/jobs/storage_drill.py` `run` | storage journal | missing |
| Set or clear the low-space hold | `build/jobs/storage_capacity.py` `capacity` | storage journal | missing |
| Copy a mirror into the volume | `build/jobs/replay_storage.py` `migrate_mirror` | storage journal | missing |
| Accept a service run | `build/jobs/storage_service.py` `accept` | nowhere | missing |
| Seal an original, a growing file or a redacted log | `build/publication/archive/artifacts.py` `capture` | archive journal | missing |
| Record a missing input | `build/publication/archive/artifacts.py` `missing` | archive journal | missing |
| Number or take over an attempt of a job | `build/publication/archive/artifacts.py` `begin_attempt` | archive journal | copied |
| Upload an object | `build/publication/archive/artifacts.py` `upload_object` | archive journal | in part |
| Write intent, receipt or stub to the store | `build/publication/archive/artifacts.py` `_finalize` | archive journal | missing |
| Publish the mark of a withdrawal or closure | `build/publication/archive/artifacts.py` `_publish_marks` | archive journal | missing |
| Put a bulk proof input straight into the store | `build/publication/archive/artifacts.py` `install_object` | archive journal | missing |
| Withdraw items | `build/publication/archive/artifacts.py` `cmd_withdraw` | archive journal | missing |
| Close a log to readers | `build/publication/archive/artifacts.py` `close_log` | archive journal | missing |
| Reopen a log | `build/publication/archive/artifacts.py` `reopen_log` | archive journal | missing |
| Analyse a restricted item | `build/publication/archive/artifacts.py` `analyze` | archive journal | missing |
| Verify that a withheld log can be restored | `build/publication/archive/artifacts.py` `analyze` | archive journal | missing |
| Upload something first, or again | `build/publication/archive/artifacts.py` `retry_now` | nowhere | missing |
| Recover what was waiting for its upload | `build/publication/archive/artifacts.py` `recover` | archive journal | missing |
| Start or hand over the uploader | `build/publication/archive/artifacts.py` `kick` | nowhere | missing |
| Test the store's credentials | `build/publication/archive/artifacts.py` `canary` | nowhere | missing |
| Ask for a copy of a session log | `build/publication/archive/capture_store.py` `request_capture` | nowhere | missing |
| Seal a part of a session log | `build/publication/archive/capture_store.py` `save_cut` | capture store | missing |
| Seal or verify an explicit offline worker checkpoint | `factory/older/sync_commands/writer.py` `offline_capture` | private capture store | missing |
| Bring logs back from the archive | `factory/older/sync.py` `adopt_logs` | nowhere | missing |

## 7 Redaction and publication

| Action | Carried out by | Kept today | In itl |
|---|---|---|---|
| Propose a value | `factory/older/sync_commands/allow.py` `run` | allow-list | missing |
| Drop an allowed value | `factory/older/sync_commands/allow.py` `run` | nowhere | missing |
| Allow a value | `factory/older/sync_commands/allow.py` `run` | allow-list | missing |
| Add an allowed value directly | `factory/older/sync_commands/allow.py` `run` | allow-list | missing |
| Vouch for unrecorded decisions | `factory/older/sync_commands/allow.py` `run` | allow-list | missing |
| Rename all allowed values under a new key | `factory/older/sync.py` `rekey_allowlist` | allow-list | missing |
| Accept a finding as a false alarm | `factory/older/sync_commands/review.py` `run` | list of reviewed findings | missing |
| Approve by delegation | `llm-dlc/tools/delegation.py` `approve` | delegation log | missing |
| Withhold a log before publication | `llm-dlc/tools/delegation.py` `_withhold` | fact files | missing |
| Mask a value | `llm-dlc/tools/delegation.py` `mask` | delegation log | missing |
| Escalate to a person | `llm-dlc/tools/delegation.py` `escalate` | delegation files | missing |
| Close an escalation | `llm-dlc/tools/delegation.py` `close` | delegation files | missing |
| Ask for delegation | `llm-dlc/tools/delegation.py` `cmd_delegate` | delegation files | missing |
| Grant delegation | `llm-dlc/tools/delegation.py` `cmd_delegate` | delegation files | missing |
| End delegation | `llm-dlc/tools/delegation.py` `cmd_delegate` | delegation files | missing |
| Stamp the rules | `factory/older/sync_commands/stamp.py` `run` | the rules' file | missing |
| Stamp the rules as equivalent | `factory/older/sync.py` `stamp_equivalent` | the rules' file | missing |
| Judge a log | `llm-dlc/tools/promotion.py` `record_decisions` | fact files | missing |
| Forget or prune scan results | `llm-dlc/tools/detections.py` `forget` | nowhere | missing |
| Create the machine's keys | `factory/older/sync.py` `finding_key` | nowhere | missing |
| Answer the disclosure question | `llm-dlc/tools/finding_disclosure.py` `record` | the guard's rehearsal | missing |
| Raise a concern | `llm-dlc/tools/publication_guard/__init__.py` `concern` | the guard's rehearsal | missing |
| Register an output | `llm-dlc/tools/publication_guard/__init__.py` `register` | the guard's rehearsal | missing |
| Hold, keep, coordinate, release or withdraw an output | `llm-dlc/tools/publication_guard/__init__.py` `decide` | the guard's rehearsal | missing |
| Ask for a new look at an answer | `llm-dlc/tools/finding_disclosure.py` `reconsider` | the guard's rehearsal | missing |
| Pause the guard | `llm-dlc/tools/publication_guard/__init__.py` `pause` | the guard's rehearsal | missing |
| Render the public line | `llm-dlc/tools/publication_guard/projection.py` `deliver` | the guard's rehearsal | missing |
| Send a guarded output | `llm-dlc/tools/publication_guard/__init__.py` `egress` | the guard's rehearsal | missing |
| Accept a new public boundary | `llm-dlc/tools/publication_guard/gates.py` `acknowledge` | the guard's rehearsal | missing |
| Install the guard | `llm-dlc/tools/publication_guard/__init__.py` `rehearsal` | the guard's rehearsal | missing |
| Run the manifest checks and request the tested checkpoint | `build/landing/service/checkpoint_scripts.py` `publish` | watcher recording and checkpoint receipt | in part |
| Request a checkpoint | `build/landing/writer_publication.py` `request_checkpoint` | ledger | copied |
| Push `develop` | `llm-dlc/tools/checkpoint.py` `_checkpoint` | checkpoint receipt | copied |
| Accept that a later push covered a request | `build/landing/writer_publication.py` `checkpoint_effect` | ledger | in part |
| Create `develop` on the remote | `llm-dlc/tools/checkpoint.py` `bootstrap` | nowhere | missing |
| Bind commits to logs and jobs | `llm-dlc/tools/checkpoint.py` `bind` | binding files | missing |
| Request a promotion | `build/landing/writer_publication.py` `record_request` | ledger | copied |
| Authorize each public log | `build/landing/writer_publication.py` `record_request` | ledger | copied |
| Publish a log | `build/landing/writer_publication.py` `publish` | fact files | copied |
| Seal a log again before upload | `build/publication/archive/trace_uploader.py` `sealed_again` | fact files | in part |
| Take back a put that lost to a withdrawal | `build/landing/writer_publication.py` `publish` | fence | missing |
| Take a public log down | `factory/older/sync_commands/unpublish.py` `run` | fact files | in part |
| Take over a workspace's marks of withheld logs | `llm-dlc/tools/promotion.py` `withheld_here` | fact files | missing |
| Pass the test gate, or skip it | `llm-dlc/tools/promotion.py` `gate` | gate file | missing |
| Seal the release inventory | `llm-dlc/tools/promotion.py` `_cut` | archive journal | missing |
| Make the tag object | `llm-dlc/tools/promotion.py` `make_tag` | the tag | missing |
| Push `main` and the tag | `llm-dlc/tools/promotion.py` `push` | the tag | copied |
| Send the tag alone | `llm-dlc/tools/promotion.py` `_cut` | release state | missing |
| Name the tag, move local refs | `llm-dlc/tools/promotion.py` `name_tag` | Git's refs | missing |
| Seal the release receipt | `llm-dlc/tools/promotion.py` `_cut` | archive journal | missing |
| Restore publication facts | `llm-dlc/tools/promotion.py` `restore_facts` | nowhere | missing |
| Render pages after a release | `llm-dlc/tools/promotion.py` `cmd_render` | the pages | missing |
| Rehearse a promotion, sweep old ones | `build/landing/rehearsal.py` `_rehearse` | rehearsal file | missing |
| Move the workspace of promotions | `llm-dlc/tools/promotion.py` `tests_checkout` | nowhere | missing |
| Run a publishing consumer by hand | `factory/older/sync_commands/writer.py` `run` | ledger | in part |
| Deploy the CDN Worker | a person, by hand | nowhere | missing |
| Report or clear a wrong file at a public address | `build/publication/archive/transfers.py` `note_public` | transfer log | missing |

## 8 Landing

| Action | Carried out by | Kept today | In itl |
|---|---|---|---|
| Switch ordinary Git recording on or off | `core/engine/cli/src/agents/git.rs` `run` | Git hooks and private manifest | missing |
| Observe an ordinary Git commit | `core/engine/cli/src/events/observations.rs` `commit` | Git object | in part |
| Record an amend or rebase mapping | `core/engine/cli/src/events/observations.rs` `rewrite` | Git rewrite notification | in part |
| Ask to land a commit, or prepare a private one | `build/landing/commit_writer.py` `request` | landing record | in part |
| Relay prepared commits and landing outcomes after the writer releases its lock | `build/landing/landing_relay.py` `deliver` | landing record and shared journal cursor | copied |
| Bind a commit operation to its recorded caller or managed attempt | `build/landing/commit_origin.py` `observe` | landing record | in part |
| Record the incoming tip and selected resolutions | `build/landing/writer_workspace.py` `_integration` | landing record | in part |
| Land a commit | `build/landing/commit_writer.py` `_admit` | landing record | copied |
| Close a request whose commit is there already | `build/landing/commit_writer.py` `_admit` | landing record | copied |
| Set up the writer | `build/landing/commit_writer.py` `initialize` | landing journal | copied |
| Import the records from before the writer | `build/landing/service/writer_migration.py` `import_record` | ledger | copied |
| Look which old pins could go | `build/landing/service/writer_gc.py` `collect` | ledger | copied |
| Remove old pins | `build/landing/service/writer_gc.py` `collect` | ledger | copied |
| Take over a push that was under way | `build/landing/service/writer_migration.py` `import_record` | ledger | copied |
| Refuse a landing before its request | `build/landing/writer_workspace.py` `land_candidate` | landing record | missing |
| Refuse a brief's landing before its request | `build/landing/writer_workspace.py` `land` | landing record | missing |
| Refuse a commit before its request | `build/landing/writer_commit.py` `commit` | nowhere | missing |
| Refuse a landing because the work has an owner | `build/landing/landing_record.py` `turn_away` | landing record | missing |
| Refuse a landing after its checks, or during a pause | `build/landing/commit_writer.py` `_admit` | landing record | in part |
| Restart a landing because the line moved | `build/landing/commit_writer.py` `pending` | landing record | in part |
| Give up a request | `build/landing/landing_record.py` `tend` | landing record | missing |
| Close a private commit that another landing brought in | `build/landing/landing_record.py` `_brought_in` | landing record | missing |
| Repair a step that a crash cut off | `build/landing/commit_writer.py` `settle_step` | nowhere | missing |
| Pause the writer or let it go on | `build/landing/commit_writer.py` `set_mode` | landing journal | missing |
| Back up the writer's records | `build/landing/service/writer_recovery.py` `backup` | backup folder | missing |
| Restore the writer's records | `build/landing/service/writer_recovery.py` `restore` | backup folder | missing |
| Roll the writer back | `build/landing/service/writer_recovery.py` `rollback` | ledger | in part |
| Abandon empty heads | `factory/older/sync_commands/writer.py` `_prune_heads` | nowhere | missing |
| Rebuild the ledger, or catch up from Git | `build/landing/commit_writer.py` `reconcile` | nowhere | missing |
| Move the main checkout to the new line | `build/landing/writer_workspace.py` `refresh` | nowhere | missing |
| Remove the workspace of a settled conflict | `build/landing/writer_workspace.py` `_retire_resolution` | nowhere | missing |
