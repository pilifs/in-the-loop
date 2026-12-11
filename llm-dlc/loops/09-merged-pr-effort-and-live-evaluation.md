---
queue.kind: product
queue.client: codex
queue.model: gpt-6.2-astra
queue.effort: max
queue.session: abaf5e8b-2258-41fb-b177-52fb6a14dcb7
queue.proofMode: as-briefed
queue.setup: none
queue.generate: none
---

# 09 · Evaluate agent effort and the live merged-PR feed

**Decision.** Determine whether adaptive agent effort retains the material obligations a fixed-effort workflow would find, what evidence each policy obtains, and what each costs. Measure whether the Core feed keeps up with live merges. Use the results to decide whether Databind should progress beyond shadow mode. An unfavorable or underpowered result is a completed evaluation with a bounded conclusion.

**Order.** [06 · Merge discovery](06-merged-pr-discovery.md) supplies the reconciled Core and Databind populations. [07 · Continuous merged-PR verification](in-the-loop-continuous-merged-pr-verification-brief.md) supplies a working intake, the versioned effort policy, actual launch/evidence receipts and a supported operator entry point. After 07 operates, observation can run alongside [08 · Merge-intake hardening](in-the-loop-merge-intake-hardening-brief.md) with separate cursors, budget reservations and cohorts. Real-case runs in [03 · Event-driven commits hardening](03-event-driven-commits-hardening.md) and [05 · First-attempt evidence hardening](05-first-attempt-evidence-hardening.md), and the six disclosed PRs in 08, are commissioning evidence. This brief owns the independent evaluation and its preregistration. Freeze and reserve any overlapping evaluation population **before** a hardening setup agent, executor or evaluator receives that material, or select a fresh eligible window after commissioning. Record actual exposure for each arm. A numbered queue position never retroactively makes an exposed case blind. [Original evaluation requirements][original]

The shared Astra evaluator owns the protocol. Use fresh case sessions for the matched arms and an independent audit. Checkpoint and yield the parent session during live observation.

## Before exposure

1. Freeze a dated protocol with policy and profile revisions, effective fixed-effort baseline from the supported clients, rubric, evidence cutoff, sampling seed, budgets for each arm and independent audit, stopping rules and comparison criteria. Pin the adaptive effort policy version (`merged-subject-effort/v2`) and the SHA-256 of `llm-dlc/effort-policy.json` (plus any wave-level `effortPolicy` mapping used for the fixed-effort control arm) in the preregistration so the measured study evaluates the fixed policy rather than `merged-subject-effort/v1`. Record the allowed prior receipts and how an assessor traces them back to their availability at the relevant time. Freeze the no-peeking rule and isolate the attempts, with the same original pins, build inputs, time and checker bounds, and publication requirements for both arms. An equivalent external constraint must remain equal across arms. Record it if equivalence fails.
2. Identify revealed cases from briefs 01–08 and any concurrently active campaign in 10–14. Include hardening setup inputs, example links, duplicate PRs under alternate labels, campaign prompts, shared fixtures and prior reviews. The five historical Lean cards and the generated checksum assignments are disclosed. Reserve prospective subjects away from other owners until the independent first attempts are frozen. Label disclosed, otherwise preseen, assisted and genuinely unexposed work. Keep the identity-only roster accessible to the sampler, and arm outputs, assessor notes and adjudications private across arms until both first attempts are recorded. If an evaluation population was assessed before this freeze, label that comparison retrospective or start with a fresh eligible window. A chronological historical replay may use only demonstrably available precedents; record the temporal limits when reconstruction falls short.
3. Reserve the next consecutive live Core merges beginning at a published activation watermark for prospective follow-up. Allow inexpensive recording while admissions are paused. Establish independent eligibility/exclusion rules first, and keep a denominator for all observed merges including blocked or unadmitted cases. Do not substitute later, easier PRs for inconvenient first arrivals.

## Matched effort study

Use at least six eligible comparisons spanning routine and transfer work **if available**. Match the adaptive and current fixed policies on identical inputs and evidence cutoff. Give each arm a distinct, explicitly budgeted evaluation attempt under one source comparison, so retry deduplication suppresses accidental duplicates while both preregistered arms can run. Ensure neither arm learns from the other's questions, hints, receipts or repair. Use the current launch and publication machinery from [02 · Event-driven commits](02-event-driven-commits.md). Capture requested and effective settings and actual in-flight or completed work.

| Comparison | Evidence to capture |
| --- | --- |
| Which questions did the policy choose? | Independently inventory material consumers and obligations before grading the arms. Compare each isolated first choice to that inventory. Report omitted subjects and control quality; a weaker question cannot count as a cheaper success. |
| What could it establish? | On common frozen obligations, separate established, refuted, bounded, finite JVM, open and unsupported outcomes by parent/fix/paired scope. Verify evidence labels through the existing review path. Preserve job failures and stop reasons in the denominator. |
| What did it cost? | Report paired settled tokens and agent cost by phase, full versus reused inputs, setup and reruns, human interventions and repairs, unknown charges and evidence of capacity delay. Report reservation estimates, full-cohort spend and independent audit overhead separately. |

Independently audit every ambiguous or mixed exclusion plus a reproducible sample of at least five **other** cheap or excluded cases if available. Ask what actual runtime, packaging or downstream consumer and claim the cheaper path might have dropped. Publish the sample frame and actual denominators. **One material false exclusion suspends that fast route and triggers reassessment of affected rows**, retaining first-attempt evidence.

The provisional expansion target is at least **20% lower aggregate settled agent cost** on the matched cohort with every material obligation retained and all evidence labels supported. Give both aggregate arm totals, the paired deltas and actual sample size. Explain exclusions, unsuccessful runs, incomplete charges and invalid pairs. If fewer than six suitable pairs, fewer than five additional audit cases, insufficient budget, or a missing pre-exposure freeze limits inference, publish what was observed, identify the shortfall and preserve a prospective continuation checkpoint. Leave expansion pending where the gate remains open.

### Comparable spend and exposure (N22, N112, U14, U15, U39, U45, U57)

Record a case-local usage delta through the final turn, including attributable summary and compaction costs, for each measured arm. Separate inherited parent/session totals, reservations, settled charges and charges still unknown. Link attempts to the original allowance, any later allowance, its timing and reason, and the evidence already visible when it changed. Keep the original pair and its first outcome in the record. Report a post-outcome budget increase or assisted retry separately. Compute the primary saving from comparable settled arm totals, give the measured and missing denominators and the spend of excluded attempts where known. If missing charges or asymmetric limits could change the decision, leave the expansion gate open.

Exercise the calculation on a small synthetic pair with an inherited total, a missing final turn and a budget increase after an initial stop. Show that none can manufacture a saving. A zero eligible denominator yields an unavailable rate. For live or historical cases, record known exposure to the evaluation cases, answers or opposite-arm material, including through provider-shared memory. Record when independence cannot be established and preserve the protocol’s allowed, time-bounded precedents. Keep exposed or uncertain cases out of the blind comparison and retain them as labeled observations. Use the existing study protocol and operating controls.

## Prospective operation

Observe the first **ten consecutive** live Core merges or **fourteen days**, whichever comes first, from the recorded start. Use all base branches. Run catch-up and the live watcher through the operator's ordinary path. Track the source update watermark, independently reconciled merge frontier and as-of time. Exercise restart, outage recovery, drain/resume and independent reconciliation in an isolated replay alongside observation. Verify admissions can pause while durable receipts continue, with zero duplicate paid work on resumption.

Target **95% of live merges recorded within two healthy polling intervals**. Define a healthy interval before measuring. Report raw numerator and denominator, per-merge elapsed lag, outage and throttling time, and end-to-end latency inclusive of unhealthy periods. A pending reconciliation makes completeness provisional. A quiet window can qualify heartbeat and recovery. Report the actual number of live merges and leave claims requiring a larger population open. Persist the watermark, elapsed time and named operator command to resume observation without holding a queue-family slot for the entire window. Let eligible Lean and checksum entries proceed against their separate inputs and reservations while the clock runs. Record a checkpoint before yielding. Return for the bounded report at the stopping condition. The backlog sweep consumes the completed 01–09 handoff.

## Stopping point

Use the existing interval view and link the underlying receipts. Report reconciliation differences; assessment coverage and formal yield among all merges and behaviorally eligible merges; material unexamined subjects; existing versus newly earned evidence; settled cost and unknown charges; queue age and interventions. Compare eligible arrivals per week with completed reviews per week and show what the age of waiting novel work did. Project backlog and budget for admitting Databind using its shadow census and the observed capacity, with denominators and assumptions.

Deliver the frozen protocol, reproducible sampling and comparison commands, exact implementation/policy/profile revisions, matched per-arm observations, exclusion-audit results, live observation dates and next watermark, and a short operating recommendation. Explicitly decide whether to continue shadow intake, collect more evidence, amend a costly or unsafe policy, or propose expansion. Keep Databind in shadow until the operator reviews quality and capacity and chooses activation. An open observation can continue after this report from its recorded checkpoint. [Earlier quality and operating gates][original] · [Proof scheduler][scheduler] · [Original project selection and scope][selection]

[original]: https://github.com/pilifs/in-the-loop/blob/a6eaa2d85b6ba4e4c3027de3ee170438b2edd6fc/llm-dlc/loops/in-the-loop-continuous-merged-pr-verification-brief.md#L94-L116
[scheduler]: https://github.com/pilifs/in-the-loop/blob/a6eaa2d85b6ba4e4c3027de3ee170438b2edd6fc/llm-dlc/tools/proof_line.py
[selection]: https://github.com/pilifs/in-the-loop/blob/a6eaa2d85b6ba4e4c3027de3ee170438b2edd6fc/llm-dlc/loops/in-the-loop-repository-selection-2026-12-04.json
