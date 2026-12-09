---
queue.kind: product
queue.generate: none
queue.setup: none
queue.client: codex
queue.model: gpt-6.2-astra
queue.effort: max
queue.session: abaf5e8b-2258-41fb-b177-52fb6a14dcb7
queue.proofMode: single-parent
queue.prompt: aspirational-product
queue.handover: compact
queue.handoverCompactAt: 450k
queue.workspace: foundation-domain-streams
queue.memory: 20G
queue.cycles: 0
queue.holdAfter: no
---

# 16 · Make a brief the durable record of its instructions, run settings and results

**When to run.** After the current 15-brief queue clears, including the Transfer-10 handoff and the Kafka campaign’s recorded disposition. Use the ordinary product workflow on the landed `develop` revision. This is an authored implementation brief with no planning or dedicated setup phase. The header uses settings the existing queue already accepts. Use this brief itself for the first live record.

**Outcome.** A maintainer who receives one Markdown file can see what was commissioned, which settings governed each phase, why they changed, and what actually ran. An operator can take a runnable copy to a clean checkout, preview the same plan and see exactly which host prerequisites remain. A completed brief can be passed to a colleague for review without access to the author’s queue database, chat or home directory.

## Start with a real discrepancy between copies

On the reviewed revision, the generated checksum brief explicitly names an Astra max parent session in prose. Its queue admission records eight machine-readable settings, including that exact session, Opus high setup, delegated proof mode and disabled generation. The earlier downloaded brief 12 called for a fresh domain session. These are different revisions of the instructions. The admission event establishes what was queued. Establish what actually launched from a start receipt. Preserve all three distinctions when converting this case. [Admitted Markdown][generated] · [Admission event][admission] · [Generation handoff][generation]

Recheck the implementation at kickoff. Today, `brief_queue.py` copies the file, merges entry overrides with flat single-line `queue.KEY` fields and resolves the rest from kind, queue and built-in defaults. Family members have a separate precedence and freeze point. Run records capture selected phase fields. The generated-brief check demands a leading H1, and setup notes are written back into visible copies. Trace one authored and one generated brief end to end before choosing the file representation. Build on the existing resolvers, writer and receipts. [Settings and precedence][settings] · [Parser and run receipts][parser] · [Generated-file validation and copying][generator] · [Member settings][members] · [Setup handoff][setup]

## What must travel in the file

| Part of the Markdown record | Required content and behavior |
|---|---|
| Brief identity and instructions | Versioned format, stable brief ID, revision, predecessor, intent or family role, human-editable body and acceptance criteria. Preserve queue and family IDs across renaming, renumbering or moving the file. A generated child, an amendment to the same brief and a newly commissioned run have distinct lineage. A handoff-only document identifies its existing owner. |
| Executable settings | Store the full effective configuration of every applicable phase in the file. Include enabled or disabled phases, client, model, effort, session selection and handover, prompt text, proof mode, workspace, resources, limits, placement and post-run behavior. Cover member defaults, round/position overrides, fork lifetime, worker-view and dependency rules when applicable. Store each choice’s origin. Embed the selected template and inline overrides, preserving multiline text and placeholders. A template name, external sidecar or mutable defaults file alone cannot reproduce the instructions. |
| Runtime bindings | For a value known only at execution, store the selection rule and binding point. Record the actual resolved session or fork, phase, attempt, revision and launch receipt when available. Distinguish an inactive phase, a deferred choice, an unavailable prerequisite and missing historical evidence. Capture the requested budget or resource envelope and the host’s admission decision separately. Machine capacity, source grants, credentials, live budgets and queue holds stay under the receiving host’s authority. |
| Changelog | Start with creation or a documented legacy import. For every material change record the prior and new revision, UTC timestamp, actor or producing workflow, affected field or section, meaningful before/after values or text change, reason and supporting event. Include changes to scope, settings, prompts, setup handoff, child/round policy and result corrections. Preserve earlier entries and correct errors with a new entry. Historical details that cannot be recovered remain unknown. |
| Runs and results | State what was established, failed, stayed open or is still running. Give the scope and caveats, with stable links or identifiers for the run, revision, comparison, review and evidence. Distinguish original attempts, retries, imported results and pending publication. Report observed usage with its source when available. Store large proofs, logs and artifacts through the existing evidence path. |

For a new-format brief, the admitted Markdown revision is authoritative for instructions and configured settings. The queue dispatches that revision and receipts establish what occurred. Rebuilding a queue index or exporting a new copy must preserve those roles. Treat the table as a completeness contract. Derive the inventory from the supported queue settings, phase-launch arguments and member resolver on the landed revision. Add a regression that fails when a new executable setting can affect a launch without being represented in the durable format. Put the instructions and outcome where a person can find them in an ordinary Markdown viewer.

## Implementation and rollout

1. **Run one authored brief end to end.** Admit an authored brief, capture its fully resolved plan and provenance, start it through the normal watcher, and export the resulting Markdown. Give each admitted definition an immutable revision. Keep run history and delivery annotations separately identifiable within the file so adding a result does not change the definition an attempt consumed. Define exactly which bytes the digest covers and exclude its own field. A copied file with the same ID, revision and content must resolve to the existing brief. A different payload claiming the same immutable revision must surface a conflict.
2. **Make subsequent edits durable.** Route supported source amendments, queue setting changes, inline prompt changes, setup notes and generated-file handoffs through the same revision logic. An edit supplies its expected predecessor. A stale or concurrent edit must be reconciled without losing either change or the authored prose. Preserve the original digest in sealed views. A running attempt and later retries record the definition they actually used. An intentional settings change for a future attempt gets a visible revision. Changing ambient defaults alone must not silently alter an admitted durable plan. Give operators an explicit way to adopt updated defaults, preview the diff and record the reason.
3. **Support both inputs and operating states.** Handle authored Markdown, PR lists, product-planning handoffs, generated children and delegated rounds. Validate the version and all executable keys before dispatch. An unsupported version or misspelled setting should produce a field-specific error and zero starts. Validate a generated document’s H1 and PR coverage against the actual body after parsing its header. Preserve list-to-child linkage, byte checks, round seals, completed setup and spent generation. Continue to accept legacy flat headers and headerless briefs. Provide a read-only inspection/migration preview, then convert selected records from the evidence available. For legacy entries still running, preserve existing launch and default-resolution behavior until an explicit adoption boundary. Missing old facts are legitimate output. Avoid rewriting historical receipts or requiring the entire archive to migrate before use.
4. **Integrate with the event-driven writer.** Use the accepted commit, stable event IDs, durable custody, retry and publication interfaces delivered earlier in the queue. The brief definition consumed at launch must already be durable. A result or log link can become available later. Applying the same event twice must produce one changelog/result entry. Delayed delivery must preserve causal order and any newer correction. An interrupted write must recover from the existing event and receipt. Keep remote publication and full-history scans off the commit and dispatch paths. Updating one brief should touch only that brief and the indexed events it needs.
5. **Make transfer and sharing ordinary operations.** Document the supported entry points for inspecting a file, seeing a revision diff, amending, exporting, checking portability, and explicitly queuing or resuming. Preview, import-for-inspection and opening a shared result have zero launch, release or spend side effects. A recipient with the same prerequisites can preview the pinned plan despite different local defaults. If a named session, tool or permitted artifact is unavailable, show the exact dependency. Record an intentional rebinding as an amendment. Distinguish a full runnable record from a shareable results copy whenever publication policy withholds executable or private fields. Preserve the source revision, result grades, withheld-field labels and approved evidence links in that copy. Enforce the existing worker-view and publication boundaries for private prompts, paths, traces and embargoed evaluator material, including older changelog values. [Round and view contract][workflow]

## Acceptance on real work

Use one fresh live path for the feature and the following retained examples for the other checks. Reconcile newer receipts at kickoff. Reuse paid planning, setup and historical proof work when testing their records.

| Case | Test and expected result |
|---|---|
| **Brief 16 itself** | Record its actual watcher/run identity and bootstrap revision. Through the supported path, amend a future instruction with a reason and exercise a conflicting stale edit in an isolated copy. Exercise at least one ordinary watcher dispatch or continuation after the feature lands and capture the revision it reads before execution. Use the next owed continuation of 16 if available, or one bounded authored smoke brief on the proof host. Publish the results against the consumed revision and label any bootstrap evidence recovered after launch. A second checkout can read its history and validate its settings. |
| **First-attempt evidence and continuous intake, briefs 04 and 07** | Exercise `previous` versus a fixed Fable session, different effort levels, the inherited member rule and 07’s exact family dependency used by 08. Change defaults and queue order in an isolated checkout. Preview must retain the admitted settings and show which session is fixed, late-bound or unavailable. Read an earlier launch by its own revision. Repeat with an inline multiline prompt and verify its exact text survives export/import. |
| **Generated checksum follow-up, brief 12** | Use the committed child and its generation/admission events. Reconstruct the earlier fresh-session proposal and the admitted pinned session with their distinct sources. Mark any unverified launch as unknown. Exercise the supported generator-to-child handoff on a retained fixture, including H1 validation, setup notes and a repeated landing. Expect one logical child, one generation lineage and zero repeat generation jobs. |
| **Transfer-10 handoff and Kafka, briefs 14 and 15** | Round-trip the three existing Transfer-10 reassessments, sealed predecessors and original family owner. Preserve the historical withdrawal and subsequent scheduling decision. Inspect twice with zero extra families, jobs or hold releases. For Kafka use a snapshot before the rounds 4–5 design decision. Preserve the unresolved choice and its operator owner. An export/import cannot silently choose a study arm or reveal sealed scoring material. |
| **A completed shareable result** | Use Spring Boot #51505 and the two-drive pilot. From the Markdown alone an independent reader can identify the cold-proof revision, eight passing outer jobs, five earlier failed attempts and the open service-account/timer handover. Resolve approved evidence links from a clean checkout. Delay publication, redeliver an event and rebuild the shared record. Expect the same logical history and result, one copy of each event and zero proof reruns. [Completed pilot][pilot] |

**Release gate.** Land the format, compatibility path, watcher integration and short operator reference on `develop`. Publish the runnable record for this brief and a shareable result for one completed case through the repository’s existing publication process. Include the exact inspect, diff, export and import-preview commands, source and result revisions, applicable evidence links, actual new starts and any historical gaps. A colleague should be able to explain which settings governed a chosen attempt and why its outcome changed using the exported file. That readback is the end-to-end acceptance check.

## Changelog

| Date (UTC) | Revision | Change |
|---|---|---|
| 2026-12-09 | 1 | Commissioned as post-queue brief 16. Initial scope covers in-file settings, revision history, results, compatibility and clean-checkout readback. |
| 2026-12-09 | 2 | Aligned frontmatter client/model/effort/session (`codex`, `gpt-6.2-astra`, `max`, `abaf5e8b-2258-41fb-b177-52fb6a14dcb7`) with the live queue entry. |

[settings]: https://github.com/pilifs/in-the-loop/blob/7039ade9d920538cc84a158320f9b7e52431e6bc/llm-dlc/tools/queue_settings.py#L18-L100
[parser]: https://github.com/pilifs/in-the-loop/blob/7039ade9d920538cc84a158320f9b7e52431e6bc/llm-dlc/tools/brief_queue.py#L406-L430
[generator]: https://github.com/pilifs/in-the-loop/blob/7039ade9d920538cc84a158320f9b7e52431e6bc/llm-dlc/tools/brief_queue.py#L2026-L2135
[members]: https://github.com/pilifs/in-the-loop/blob/7039ade9d920538cc84a158320f9b7e52431e6bc/llm-dlc/tools/round_handoff.py#L482-L543
[setup]: https://github.com/pilifs/in-the-loop/blob/7039ade9d920538cc84a158320f9b7e52431e6bc/.claude/skills/orchestrate-run/setup.md#L46-L55
[workflow]: https://github.com/pilifs/in-the-loop/blob/7039ade9d920538cc84a158320f9b7e52431e6bc/llm-dlc/project-proof.md#L55-L65
[generated]: https://github.com/pilifs/in-the-loop/blob/7039ade9d920538cc84a158320f9b7e52431e6bc/llm-dlc/loops/proof-follow-ups-brief.md#L1-L9
[admission]: https://github.com/pilifs/in-the-loop/blob/7039ade9d920538cc84a158320f9b7e52431e6bc/llm-dlc/loops/queue-journal/2026-12-09/20261209T123150.160928Z-8ffba565f5d6.json
[generation]: https://github.com/pilifs/in-the-loop/blob/7039ade9d920538cc84a158320f9b7e52431e6bc/llm-dlc/loops/queue-journal/2026-12-09/20261209T123150.151086Z-2c8a5e85fd04.json
[pilot]: https://github.com/pilifs/in-the-loop/blob/7039ade9d920538cc84a158320f9b7e52431e6bc/llm-dlc/loops/in-the-loop-proof-storage-two-drives-brief-results.md
