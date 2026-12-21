# Follow one change across the Java factory

This map identifies working code at [1ea7f9df7](https://github.com/pilifs/in-the-loop/commit/1ea7f9df7141655f0711d3cc5a201c9efe11da69). Start from the latest checkout and update the map as you learn. The [factory walkthrough](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/ARCHITECTURE.md#the-path-the-project-is-built-around) describes the current path. The narrower plan for transferring `notify` is useful background. This brief prioritizes getting the whole event path working.

Choose one small case with setup, a job result and a review. Follow the ordinary successful path first. Add a second input where a branch would otherwise be missing. An ordinary proof need not generate an approved finding. Use a separate, clearly marked local example to exercise that branch.

## 1. PR merged and revision discovered

[Merge discovery](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/llm-dlc/tools/merge_discovery.py) already records `MergeObserved` and `MergeReadFinished`. [Merge intake](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/llm-dlc/tools/merge_intake.py) connects a selected observation to work. Preserve the source repository identity, PR, revisions, resolution or blocker and any superseding observation. A merge at the source, its discovery here and the factory decision to act can occur separately.

Start with a recorded response or a synthetic provider. Let the next stage refer to the exact source observation it used. Discovery alone must never schedule a paid leg.

## 2. Brief admitted and settings resolved

Follow [intake](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/llm-dlc/tools/brief_intake.py), [queue settings](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/llm-dlc/tools/queue_settings.py), [intake delivery](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/llm-dlc/tools/intake_delivery.py) and [lifecycle](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/llm-dlc/tools/brief_lifecycle.py). Connect the durable brief identity, revision and definition digest to admission. Retain the effective settings and their origins. Distinguish a preview from acceptance and a session preference from its eventual binding.

Let an agent see the settings that governed a particular run after defaults have changed. Keep private intake notes and prompt bodies out of the ordinary event projection.

## 3. Agent launched and context supplied

[Run control](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/llm-dlc/tools/writer_runs.py) carries `ContinueRun` and `LaunchAgentLeg` commands plus `AgentLegStarted` and `AgentLegEnded` facts. Connect [the client adapter](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/llm-dlc/tools/agent_client.py) and [capture store](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/llm-dlc/tools/capture_store.py) while the workspace is available.

Show which run, phase, session and invocation an action belonged to. Record the actual context references at the point of supply when available. Distinguish selecting instructions, delivering them and any claim about how a model used them. A controller launch alone cannot establish all three. Link an exact permitted log version when present. Use the same session primitives as the [ordinary checkout](sessions.md).

## 4. Job queued, admitted and retried

Trace [manifest submission](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/jobs/batch.py), [the in-memory observer](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/jobs/batch_observation.py), [direct submissions and execution](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/jobs/pipeline.py) and [shared brief evidence](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/llm-dlc/tools/batch_evidence.py). Preserve logical request, physical attempt, row or direct job, actual returned job, work identity, prerequisite and outcome. Retain reuse even when nothing new lands. Let the runtime continue to control resources and retries.

Start by submitting the same tiny manifest twice. Then use a job shared by two claims. One execution can satisfy several requests. The user should see one piece of work and the people or steps that requested it. Existing map history can identify earlier work, but it cannot recover an unrecorded submitter.

## 5. Claim registered and checker executed

[Plan validation](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/llm-dlc/tools/project_plan.py), [registered plans and collected outputs](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/llm-dlc/tools/project_evidence.py) and [the worker](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/llm-dlc/tools/project_worker.py) own the Java evidence. Carry comparison, assessment, plan revision, claim, guard, side, method and attempt through the job and applied outputs. Keep the initial registration and any later refinement.

Show a claim before its checker returns. Then show the actual attempt and result. A prepared command, a process exit and a valid collected artifact each establish different facts.

## 6. Claim established, refuted or open

Use the [Java qualification path](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/llm-dlc/tools/project_review.py). Preserve parent and candidate independently, with each conclusion's exact scope, supporting attempts and unresolved blockers. The existing reader can report a counterexample on the original JVM while the formal conclusion remains open. Keep both. Never derive a proof verdict from a job status.

Build the event that the Java application can stand behind. Give a consumer enough to show how the conclusion was reached or revised. Keep the logic of what qualifies as a proof in Java-specific code.

## 7. Commit landed and review accepted

Start with [Git authority](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/llm-dlc/tools/commit_writer.py), [receipt observations](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/llm-dlc/tools/writer_attention.py), [projection selection](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/llm-dlc/tools/writer_projections.py) and [review acceptance](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/llm-dlc/tools/writer_reviews.py). `CommitLanded` can create several independent obligations. `SubmissionSatisfied` creates no new landing deliveries. `ReviewEvidenceAvailable` says a review can consider new material. A review-specific `ViewPublished` records a later outcome.

Preserve commit identity, submission and review identities, selected inputs and the accepted output. Show the sessions associated with the commit using the ordinary link mechanism where applicable. Integrate through existing ownership boundaries. Avoid adding a new global consumer to `EFFECTS` merely to index history, since reconciliation can schedule past work.

## 8. Finding approved and evidence published

Follow [finding decisions](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/llm-dlc/tools/finding_decisions.py), [disclosure](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/llm-dlc/tools/finding_disclosure.py), [publication controls](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/llm-dlc/publication-guard.md) and [destination handling](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/llm-dlc/tools/writer_publication.py). A counterexample, a finding, a choice to file, permission to release particular bytes and confirmed delivery have different owners.

Use synthetic content and a local destination. Demonstrate approval for one version, a completed local delivery and a second item that stays private. Show the allowed public summary only. Record the destination receipt against the exact released version. Never contact an upstream project or expose actual restricted contents.

## 9. Metrics, dashboards and viewer

Look at [projection scheduling](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/llm-dlc/tools/writer_projections.py), [viewer invalidations](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/llm-dlc/tools/viewer_export/ledger_reader.py), [staging](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/llm-dlc/tools/viewer_export/records_engine.py) and [delivery](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/llm-dlc/tools/viewer_export/outbox.py). A requested refresh can remain pending. Several changes can be covered by one view. A rendered view can precede delivery.

Move a useful existing reader onto ITL events. A brief lifecycle panel, a job progress view or a projection backlog are good candidates. Clear only that disposable derived state and rebuild it from the recorded history at the same cutoff. Compare the useful output with the current reader. Keep the viewer contract stable. No viewer deployment is needed.

## Join the histories without inventing a clock

The discovery journal, writer ledger, Git objects, provider recordings and ITL worktree histories have different identities and ordering. Keep each source's position and version. Use explicit links across sources. A finished review may reference several attempts and earlier admissions. An event can have multiple inputs even if a native record contains only one cause.

Give each family a maintained recording or import path, a link into the same workflow and a consumer that uses the result. One integrated view may consume several families. Do not force a fictitious linear chain or implement nine separate frameworks.
