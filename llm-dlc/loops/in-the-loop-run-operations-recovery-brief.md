---
queue.kind: product
queue.setup: none
---
# Recover routine run handovers and publish completed work

## Outcome

A run starts on a revision with its trace references intact. A clean phase can hand over on an authorized ordinary poll. A completed job can be published again from its receipts after a rendering failure. The watcher sees which cases need a decision and can count how often a person had to intervene. Implement the following slices against the existing dispatcher, checker, publisher and job runner. Commit each verified slice. [Previous unattended-wave work](in-the-loop-proof-workflow-operations-brief-results.md)

## 1. Measure interventions and make alarms actionable (#22, #24, #34)

Use the existing queue journal and normalized client tool events to count manual watcher interventions, user wakeups, explicit permission denials and permission checks that returned no verdict. Key an occurrence to its run or round and its originating event or tool-call ID so repeated polls and restarts count it once. Keep reasons and counts free of command arguments and private transcript text. Report unavailable client telemetry as unknown. Take a baseline from the available records before changing notification behavior. [Queue state](../tools/queue_state.py) · [Tool outcomes](../tools/metrics.py)

Keep ordinary waits visible in status. Notify on transition to a state with an action for someone to take. A case can have a running job and a different job that will never start. Surface the stuck job immediately. In the pipeline report, distinguish unresolved action from historical and informational notes while retaining the underlying receipts. On 9 December the existing predicate selected 1,198 of 3,182 receipts, including 504 passed. A passed job with a failed collection hook can still require action. Test those distinctions using a few rows and two identical polls. [Phase states](../tools/proof_line.py) · [Watcher notification](../tools/brief_queue.py) · [Pipeline report](../../jobs/pipeline.py)

## 2. Make the starting revision consistent (Tier 1, trace-reference lag)

Follow one offending trailer from its writer through workspace creation and landing. Pulsar's first checked commit found six missing bindings on ancestors and zero missing payloads. Fix the point that exposed the inconsistent revision. Pin the exact eligible parent and check its committed manifest bindings before launch. Reuse the checked baseline and examine changes. Revalidate if the parent or member generation moves. A sibling can identify the producer of a missing binding. Its committed update must reach the selected line before that line can vouch for the digest. Report the affected member, revision, session and digest while independent members remain eligible. [Pulsar incident](../../verification/projects/apache/pulsar/25988/94de2b6806bbc39bddf9c32bde6755ee3a206716-fbcfacf324ef02c7c6fe639056fc7aa779262767/evidence-notes.md) · [Workspace creation](../tools/single_run.py) · [Trailer check](../tools/sync.py)

## 3. Give a clean handover another ordinary poll (#27)

On 7 December the Jackson round-6 generate run `pr-jackson-core-1825-e08e8f2d47ce-generate` exited successfully at 07:18:51 UTC. Its merge, change `yvonntls`, committed at 08:03:00 UTC. The **44m09s measures exit to merge**. The watcher reported in P151 that Claude Code's auto-mode permission classifier returned “no verdict” on five attempts to invoke Bash and that a user message gave it another turn. Attribute those details to P151. The queue journal records the handover and has no evidence of calls that never reached Python. [Queue journal](queue.jsonl)

Provide an operator-authorized way to keep ordinary queue polls alive across watcher turns. Reuse the dispatcher's existing poll, handover lock, generation checks, holds, budgets and clean-exit decision. Document who arms it, how to stop it and how it recovers on restart. Exercise it against a temporary queue. In an installation where only the watcher's session is authorized to call the queue, wake that watcher for a fresh permission check and leave the handover pending until an authorized call succeeds. An unavailable verdict grants no permission. Explicit denial, operator stop, sign-in and ambiguous completion retain their existing handling. Reserve `--finished` for the watcher's explicit decision. [Ordinary poll](../tools/brief_queue.py) · [Existing unattended-wave fixtures](../tools/test_wave_operations.py)

## 4. Keep scanner invalidation tied to findings (Tier 1) and fix the home boundary (#23)

The first byte-cache check took 217.14 seconds, verified 8,297 workspace files and used a new scanner fingerprint. A warm check took 9.62 seconds. Byte-verifier code lives in a fingerprinted scanner file. Isolate code that only identifies bytes from the scanner's actual dependencies. A verifier-only edit should preserve a warm scan. Changes to rules, finding semantics or redaction literals must invalidate the affected results. Preserve full audit bypass and mixed-version correctness. Extend the existing one-line policy A → B → A fixture and report any one-time migration cost separately. [Measured rollout](in-the-loop-trace-byte-cache-brief-results.md) · [Fingerprint inputs](../tools/detections.py)

Make the home-path change as a separate semantic edit. Test an exact home, its child, a longer username sharing the prefix and the dashed project-folder form. The longer username must still receive any applicable foreign-home treatment. Exercise the same values through redaction and commit refusal. Build made-up values from pieces at run time. Use the normal `sync.py stamp` for this policy change. [Recorded boundary issue](../../verification/findings.md) · [Redaction rules](../tools/redaction_rules.py)

## 5. Retry publication from evidence (Tier 1) and supply the job's search tool (#20)

JUnit's first job produced usable evidence. Its renderer's `priorWork` format fix and regression have since landed. Make a presentation failure retryable from the original plan, inputs and passed receipt. Prepare the JSON and Markdown before updating the published review. An interrupted update must recover to a consistent pair. Resilience4j's adapter instead emitted both finite and open rows for one claim and side. Exercise the adapter's final row assembly and preserve the publisher's refusal of contradictory evidence. When retained raw outputs suffice, record a corrected derivation with its provenance and keep the original attempt. A change to the measured claim, inputs or execution requires new evidence. The two historical reruns took about 10 and 58 job-minutes. [JUnit case notes](../../verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940/assessments/schedule-cover-1/evidence-notes.md) · [Resilience4j case notes](../../verification/projects/resilience4j/resilience4j/2506/fc5636b379e5d94247fe1ad8d7521241eb26e9ea-7e3ab5252ed380b596e25240f19376a4435570b8/assessments/schedule-cover-1/evidence-notes.md) · [Publisher](../tools/project_review.py)

Submission already warns about missing commands. Provide `rg` through the runner's supported tool environment. Exercise a one-line search in the same isolated step environment a job receives, with an empty home and its normal PATH. A missing tool must name the failed prerequisite. [Job steps](../../jobs/pipeline.py) · [Sandbox](../../jobs/sandbox.py)

## End-to-end acceptance

Drive the production transitions in process using an injected clock, a temporary directory, a stand-in launcher and one tiny job receipt. Reopen persisted state at the retry boundaries. Use callbacks to choose the order of events. Observe launches, committed state and output files. Extend the existing fixtures at the cheapest boundary that reproduces the defect.

1. Offer one member a parent with a missing binding. Supply the producer's committed update, change the selected parent during handover and poll again. Only the revalidated parent launches, once.
2. Arm the proposed polling path in the fixture, end its generate phase cleanly with no outstanding jobs, and withhold the watcher's call entirely. Advance the injected clock or deliver the completion event to that path. It must originate the ordinary poll itself. Restart it and deliver a duplicate wakeup. Expect one landing and one next-phase admission in total. With a hold, stale generation or recorded stop, expect zero admissions from that trigger. In watcher-only mode, the same wakeup can request attention but cannot land without an authorized watcher call.
3. Have the next phase wait on a job. Two polls leave the wait visible with zero actionable alarms. Make a sibling job stuck and expect one alert. Resolve it and deliver the passed receipt. Fail the first render, restart and publish from the same evidence. Expect a consistent review and zero job submissions on retry. A contradictory row must still block publication.
4. Read the intervention counts and attention report from the resulting events. Replaying the events must preserve the counts. Use separate unit controls for scanner identity, home matching and client outcomes. The isolated `rg` smoke covers the runner boundary.

## Stopping point

Each scoped incident has a verified change or an existing fix demonstrated through its production entry point. The results page gives one command for the small regression selection, its runtime, the expected and observed counts, and the isolated search result. Report handovers needing a person per completed case, false wait alarms and job minutes repeated for publication, identifying any historical data the records cannot supply. Record live observations when comparable work occurs naturally. The acceptance replay is sufficient to finish the run. Production activation of any independent poller is the operator's decision.
