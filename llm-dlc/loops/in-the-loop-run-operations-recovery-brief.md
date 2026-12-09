---
queue.kind: product
queue.client: codex
queue.model: gpt-6.2-astra
queue.effort: max
queue.session: abaf5e8b-2258-41fb-b177-52fb6a14dcb7
queue.proofMode: single-parent
queue.setup: none
queue.generate: none
---

# 01 · Run operations recovery before the commit redesign

**Foundation for the commit writer · `pilifs/in-the-loop` · December 9, 2026**

## Outcome and handoff

An operator can see which job needs attention, count interventions from recorded evidence, and prepare a corrected review from the original proof receipt. A verifier-only edit preserves valid scanner findings. The job runner can execute `rg` inside an isolated step. These improvements ship through today’s entry points and have their own acceptance tests. The companion brief uses those same tests when it takes ownership of landing, publication and cross-turn polling. [Event-driven commits and trace publication](02-event-driven-commits.md) · [Reviewed develop revision][pin]

Implement the slices below independently and commit each verified change. Capture the operational baseline first. If a fix has already landed, demonstrate it through the affected caller and add only the missing regression. The existing dispatcher already lands clean phases on an authorized poll. The missing behavior in the Jackson incident was getting another authorized poll. [Previous unattended-wave results][wave-results]

The two-drive storage pilot has since landed. Reuse its existing storage-status and restore receipts wherever they cover these fixtures. Record any outstanding service-account handover with its storage owner. At kickoff, check the proof host’s current hold state and use the isolated rehearsal queue for incident replay. [Storage pilot result](https://github.com/pilifs/in-the-loop/blob/23c8981ef6acb4aa76353013d25a3ca40fe3571d/llm-dlc/loops/in-the-loop-proof-storage-two-drives-brief-results.md) · [Recorded queue hold](https://github.com/pilifs/in-the-loop/blob/23c8981ef6acb4aa76353013d25a3ca40fe3571d/llm-dlc/loops/queue-journal/2026-12-09/20261209T102809.206679Z-77d17d0d97ca.json)

### First handoff to the writer

Capture the current intervention and wait baseline, preserve the reproducible Pulsar and Jackson inputs, and report the source revision plus the commands that reproduce them. This is the point at which [02 can start its writer and custody work](02-event-driven-commits.md). With one execution slot, give the writer the next available turn at that handoff. The remaining fixes can land independently. Finish review preparation before 02 wires automatic publication, and run the scanner controls before its streaming redactor cuts over. [04 consumes the same prepared-review interface](pr-first-attempt-evidence-brief.md).

## 1. Count interventions and identify the job that needs action (#22, #24, #34)

- Read the existing queue journal and normalized client tool outcomes. Count manual watcher interventions, user wakeups, explicit permission denials and checks that returned no verdict separately. Identify each observation by run or round plus its source event or client tool-call ID. Preserve provenance when both sources describe one intervention. If an older record lacks enough identity or telemetry, report coverage as unknown. Export typed reasons and counts without command arguments, raw error strings or transcript text. Record the baseline window, number of completed cases and number with observable client telemetry. [Queue records][queue] · [Client outcomes][metrics]
- Compute an actionable reason for each job and surface it through the existing status, report and authorized watcher notification paths. Show a running job and its stuck sibling together. Show an unresolved collection-hook failure even when the job passed. Retain ordinary waits, cleared incidents and informational notes in status and receipts. Emit one alert when a reason becomes actionable, suppress it on repeated unchanged polls, and let a genuinely new occurrence after resolution alert again. Reuse the current watcher’s persisted notification state and keep its dispatch and admission decisions intact. [Phase classification][phase] · [Watcher][watch] · [Pipeline report][report]
- The supplied December 9 baseline selected **1,198 of 3,182 receipts**, including **504 passed**. A passing job can still need action. Record the old and new counts on the same snapshot with examples of unresolved, cleared and informational rows. Use a controllable small fixture for the pass/fail test.

**Acceptance.** Two identical polls of a waiting job generate zero actionable alerts. A stuck sibling appearing alongside it generates one. Reopen existing state and poll again for zero additional alerts. Resolve it, then introduce a new blocker and observe one new alert. Replay an explicit denial, a no-verdict outcome, a user wakeup and a duplicate source event. Counts remain stable across restart, and a missing client record remains unknown. No test requires a new dispatcher or a live notification recipient.

## 2. Preserve the Pulsar and Jackson incidents as reproducible inputs (Tier 1, #27)

| Incident | Deliver now | Handoff to the companion brief |
| --- | --- | --- |
| Pulsar #25988 | Follow one offending trailer from its producer through workspace creation to the tree checked. The first checked commit reported six missing ancestor bindings and zero missing payloads. Construct a small pinned history with an affected member, a valid peer and an available payload whose binding is committed only on a sibling. Identify the member, candidate parent SHA, session, digest and producer using a scoped checker or fixture. Show that the first tree lacks the binding and a later tree containing the producer update has it. | Hand over the reproducer, both commit SHAs, their tree IDs and the expected diagnoses. Another checkout must be able to reconstruct or fetch the fixture commits and inspect their ancestry and trailers. The writer will admit the producer’s change and the launcher will select and revalidate the exact eligible parent. [Case notes][pulsar] · [Workspace creation][workspace] |
| Jackson round 6 | Preserve `pr-jackson-core-1825-e08e8f2d47ce-generate` as the reference case. On December 7 it exited successfully at 07:18:51 UTC and change `yvonntls` committed at 08:03:00 UTC. **44m09s is exit to merge.** Watcher report P151 attributed five Bash attempts without a permission verdict and a fresh turn to a user message. The queue journal can corroborate the handover. It cannot count calls that never reached Python. Reuse the temporary-wave fixture with an injected clock and a stand-in launcher. Withhold the watcher call, then explicitly invoke one authorized ordinary poll. Record the before/after counts of landings and admissions. | Hand over the fixture, observed counts and authorization conditions. The companion must originate a fresh ordinary poll when armed and permitted, and preserve the watcher-only path where applicable. [Queue journal][journal] · [Wave fixture][wave-test] |

Keep these checks usable off the live queue. Collect evidence of where the bad parent entered the workflow. Production changes to parent selection, launch gating, binding repair or cross-turn polling belong to the companion. In particular, `watch` calls the dispatcher and can land work. Use a read-only status path to diagnose an incident. [Watcher implementation][watch]

## 3. Separate byte-verifier edits from scanner policy, then fix the home boundary (#23)

First isolate code used solely to identify compressed or uncompressed bytes from the scanner’s actual dependencies. Keep scanner behavior, rule inputs, literal identity, Python/tool versions as applicable, and the identity of the code each running process actually loaded. A change to the verifier that could affect trust in an object must revalidate that object before reusing findings against its verified digest. Old and new processes sharing state must never label a result with another scanner’s identity. Keep full-audit bypass. In the recorded rollout the cold check took 217.14 seconds and verified 8,297 workspace files. The warm check took 9.62 seconds. Use counters and verdict parity to isolate this change. [Measurements][perf] · [Fingerprint inputs][detections] · [Verifier and scanner][redactor]

Make the home-path fix in a **separate semantic commit** using the normal `sync.py stamp`. Exercise the exact configured home, a child, a longer username with the same prefix, and the dashed project-folder form. Check emitted redaction and commit refusal. The foreign-home rule still applies where appropriate. Construct made-up values from parts at runtime. [Rules][rules] · [Findings register][findings]

**Acceptance.** The existing one-line policy A → B → A fixture produces the same findings, redaction bytes and allow/refuse decisions as a full audit. A verifier-only edit preserves eligible warm findings after byte verification. A rule, finding-semantic or literal change invalidates the affected results. Exercise overlapping old/new processes, full audit and altered bytes. Report any first migration cost separately. The later capture worker can reuse this contract unchanged. [Performance fixtures][perf-test]

## 4. Make review preparation retryable from retained evidence (Tier 1)

Use the existing project publisher’s collection, qualification and rendering code. Freeze the assessment, registration, plan revision and digest, source and job identities, collected receipt, and verified retained outputs before preparing the review. Prepare JSON, Markdown and any review-owned files referenced by them in a private working directory. Resolve paths as the production reader does. Check referenced digests, contradictory claim/side rows and the existing stale-receipt guard. Both the current publisher and the future delivery worker should call this preparation path. [Project publisher][publisher]

- **JUnit #6261.** The first execution supplied usable evidence. The structured `priorWork` rendering fix and regression already landed. Exercise that input. Inject a rendering failure after generating the candidate JSON, reopen the same evidence, and invoke preparation again through the production path. The last visible review and its referenced outputs must survive the failed preparation byte-for-byte. The corrected candidate must validate with the original receipt, zero proof submissions and zero new proof executions. [JUnit evidence][junit]
- **Resilience4j #2506.** Exercise the adapter’s final assembly through the publisher using the case’s finite and open rows for X4.7 on the fix side. The historical case correction exists. Keep the refusal when both contradictory rows reach the publisher. If retained raw bytes suffice, record a corrected derivation with input hashes, adapter version, reason and link to the original attempt and stop. A changed claim, input, execution or missing raw observation needs new evidence before the new conclusion can be published. The historical repeat jobs cost roughly 10 minutes for JUnit and 58 for Resilience4j. Report actual reruns in the fixture. [Resilience4j evidence][resilience]

Deliver the explicit same-receipt retry and private staged output through the current single-publisher path. The companion owns automatic redelivery and the durable, guarded switch that makes a complete review visible after interruption or a race.

## 5. Provide the job’s search tool (#20)

Supply `rg` through the runner’s supported tool environment. Submission already warns about missing commands. Run a one-line search for known text through a real isolated job step, with its normal PATH and an empty home. Record the resolved executable, exit status and expected matching line. Exercise the missing-tool path and require it to name `rg` as the failed prerequisite. Update tool-environment guidance if it still describes the old behavior. [Runner step environment][runner] · [Job sandbox][sandbox]

## Additional precursor checks from reported incidents

The Pulsar and Jackson fixture handoff above still releases brief 02. Run these small checks in their owning paths alongside subsequent writer work.

- **A pending review must render (N52).** Feed the existing publisher a queued job with an explicit JSON `"why": null`, then collect its result. Before collection, both review formats show the job awaiting its receipt, with its claim open. Preserve the last valid review when preparation fails. After collection, retry from the same evidence and count zero replacement proof jobs. Use the JUnit or Commons Pool case structure.
- **Distinguish a waiting case from a missing observation (N105–N107).** Extend the existing intervention fixture with a fork waiting on an active job and a collected case now waiting for a sibling to release the shared proving session, a genuinely absent or unreadable receipt/head, and a permission check that supplied no verdict. Show the information source and last observation in each row. Neither ordinary wait produces an actionable alarm. An unreadable receipt remains visible with its own reason. An unknown result retains its reason and the established authorization policy. Count interventions only from observable events.
- **Save the baseline before it rotates (N108).** Copy the small, scrubbed incident timing and counter excerpt used in this brief's handoff, including observation window, source revision and denominators. Reopening the handoff after log rotation must reproduce the reported figures.
- **Make help safe to invoke (N64).** On a clean temporary checkout, route `sync.py push --help` and an unsupported option through the public entry point with a recording substitute for external effects. Preserve documented pass-through arguments. Help succeeds, the unsupported option returns a usage error, and both have zero test starts, journal mutations, uploads or ref changes. Also exercise an ordinary authorized call with a stand-in remote to prove routing still works. The existing dirty-checkout refusal is a separate control.
- **Check the configured agy guard (N80, N96).** When this client is selected, extend the existing private-state rule to the finding-value catalog. Exercise the declared direct-read and shell-reference guards, with a harmless synthetic catalog and an ordinary readable file through the supported adapter. The ordinary file is readable and the catalog read is denied. A missing interpreter or wrong hook path makes the affected guarded operation unavailable with a named cause. Use manufactured paths and data, record the decision only, and keep existing person-only controls. This fixture qualifies the supported interface, with no claim of same-user host isolation.

## Stopping point

Use a temporary queue, a controllable clock, a stand-in launcher and a tiny collected receipt to run the alert, handover and review-preparation cases. Reopen state at each retry boundary. Supply one command for the small regression selection, revision, runtime, expected and observed counts, and the isolated search result. Report manual handovers per completed case, false wait alarms and proof-job minutes repeated for presentation, with denominator and telemetry coverage. Label incident timings, fixture observations and any naturally occurring live results separately. The repeatable rehearsal is sufficient to finish this brief.

Hand the next executor the landed revisions, the fixture entry points, the Pulsar fixture builder and pinned commit identities, the Jackson authorization cases, the review preparation callable and its input/output identities, and the before/after counts. The companion’s acceptance tests extend these same fixtures through authoritative launch and publication. Independent polling remains an explicit operator activation after its cutover rehearsal.

[pin]: https://github.com/pilifs/in-the-loop/tree/90ae2dab96277848ca42907f742e086f56d38a43
[wave-results]: https://github.com/pilifs/in-the-loop/blob/90ae2dab96277848ca42907f742e086f56d38a43/llm-dlc/loops/in-the-loop-proof-workflow-operations-brief-results.md#L27-L84
[queue]: https://github.com/pilifs/in-the-loop/blob/90ae2dab96277848ca42907f742e086f56d38a43/llm-dlc/tools/queue_state.py
[metrics]: https://github.com/pilifs/in-the-loop/blob/90ae2dab96277848ca42907f742e086f56d38a43/llm-dlc/tools/metrics.py
[phase]: https://github.com/pilifs/in-the-loop/blob/90ae2dab96277848ca42907f742e086f56d38a43/llm-dlc/tools/proof_line.py#L635-L667
[watch]: https://github.com/pilifs/in-the-loop/blob/90ae2dab96277848ca42907f742e086f56d38a43/llm-dlc/tools/brief_queue.py#L2642-L2686
[report]: https://github.com/pilifs/in-the-loop/blob/90ae2dab96277848ca42907f742e086f56d38a43/jobs/pipeline.py#L5061-L5106
[pulsar]: https://github.com/pilifs/in-the-loop/blob/90ae2dab96277848ca42907f742e086f56d38a43/verification/projects/apache/pulsar/25988/94de2b6806bbc39bddf9c32bde6755ee3a206716-fbcfacf324ef02c7c6fe639056fc7aa779262767/evidence-notes.md#L178-L185
[workspace]: https://github.com/pilifs/in-the-loop/blob/90ae2dab96277848ca42907f742e086f56d38a43/llm-dlc/tools/single_run.py#L188-L205
[journal]: https://github.com/pilifs/in-the-loop/blob/90ae2dab96277848ca42907f742e086f56d38a43/llm-dlc/loops/queue.jsonl
[wave-test]: https://github.com/pilifs/in-the-loop/blob/90ae2dab96277848ca42907f742e086f56d38a43/llm-dlc/tools/test_wave_operations.py#L205-L263
[perf]: https://github.com/pilifs/in-the-loop/blob/90ae2dab96277848ca42907f742e086f56d38a43/llm-dlc/loops/in-the-loop-trace-byte-cache-brief-results.md#L43-L53
[detections]: https://github.com/pilifs/in-the-loop/blob/90ae2dab96277848ca42907f742e086f56d38a43/llm-dlc/tools/detections.py#L60-L127
[redactor]: https://github.com/pilifs/in-the-loop/blob/90ae2dab96277848ca42907f742e086f56d38a43/llm-dlc/tools/redactor.py
[rules]: https://github.com/pilifs/in-the-loop/blob/90ae2dab96277848ca42907f742e086f56d38a43/llm-dlc/tools/redaction_rules.py
[findings]: https://github.com/pilifs/in-the-loop/blob/90ae2dab96277848ca42907f742e086f56d38a43/verification/findings.md
[perf-test]: https://github.com/pilifs/in-the-loop/blob/90ae2dab96277848ca42907f742e086f56d38a43/llm-dlc/tools/test_performance.py
[publisher]: https://github.com/pilifs/in-the-loop/blob/90ae2dab96277848ca42907f742e086f56d38a43/llm-dlc/tools/project_review.py#L873-L995
[junit]: https://github.com/pilifs/in-the-loop/blob/90ae2dab96277848ca42907f742e086f56d38a43/verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940/assessments/schedule-cover-1/evidence-notes.md#L10-L31
[resilience]: https://github.com/pilifs/in-the-loop/blob/90ae2dab96277848ca42907f742e086f56d38a43/verification/projects/resilience4j/resilience4j/2506/fc5636b379e5d94247fe1ad8d7521241eb26e9ea-7e3ab5252ed380b596e25240f19376a4435570b8/assessments/schedule-cover-1/evidence-notes.md#L169-L185
[runner]: https://github.com/pilifs/in-the-loop/blob/90ae2dab96277848ca42907f742e086f56d38a43/jobs/pipeline.py#L2147-L2178
[sandbox]: https://github.com/pilifs/in-the-loop/blob/90ae2dab96277848ca42907f742e086f56d38a43/jobs/sandbox.py
