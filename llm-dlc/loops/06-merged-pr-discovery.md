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

# 06 · Discover and reconcile merged pull requests

**Outcome.** From a checkout with read-only upstream access, enroll a repository once. The collector produces a durable receipt for every merge, pins the comparison where the provider data supports it, and shows the exact population it has covered. This is the source of the roster consumed by [07 · Continuous merged-PR verification](in-the-loop-continuous-merged-pr-verification-brief.md). This brief makes zero agent starts and submits zero proof jobs.

**Order.** Read-only provider research, historical fixtures and work with a private cursor can proceed while [02 · Event-driven commits](02-event-driven-commits.md) is under way. Slot 06 is the integration point for the supported collector. If intake records or exports require a shared-line write, use 02's accepted writer path once available. Keep any earlier output replayable in isolation. Read-only collection can also run during the setup and real-case checks in [03](03-event-driven-commits-hardening.md) and [05](05-first-attempt-evidence-hardening.md). Reserve canonical admission, paid dispatch and proof-review publication for 07.

## Population and evidence

Use the merge timestamp, all base branches and the half-open UTC interval `[2026-11-01T00:00Z, 2026-12-01T00:00Z)`. The December 4 repository selection study compared 18 Spring, Jackson and Apache repositories and recorded these counts. Record which open selection questions this pilot answers, defers or declines. Preserve source observations so a later difference is reproducible. [Repository selection study][selection] · [Original pilot][parent]

| Repository | September | October | November | November outcome |
| --- | ---: | ---: | ---: | --- |
| FasterXML/jackson-core | 33 | 37 | 33 | All 33 identities reconciled. Expected base counts are `3.x` 17, `2.x` 5, `2.21` 5, `3.1` 4, `3.3` 1 and `2.18` 1. |
| FasterXML/jackson-databind | 52 | 35 | 66 | All 66 identities reconciled in shadow mode. Pass the roster to 07 for shadow assessment. |

Include bots, documentation, CI, maintenance, tests, backports and ambiguous comparisons. Match existing reviews to exact parent/fix pairs. For Core, the five known comparisons are #1818, #1821, #1838, #1839 and #1846. Mark imported evidence with its source and date. Record later reviews and known exposures separately. Check campaigns, shared fixtures and prompts before calling any of the other 28 comparisons cold. [Core upstream census][core-census] · [Databind upstream census][databind-census] · [Prior Core reviews][reviews]

## Execute

1. Record provider, numeric repository ID, display name, base-branch policy, starting time, polling cadence, shadow/execution setting and references to existing source/spend policy. Supply status, pause-admission, resume and interval-reconciliation operations. Pausing admissions, a runner outage, a saturated budget or an active product brief leaves discovery functional. Through the supported collector, link operator actions to their observation and coverage records.
2. Poll closed PRs ordered by recent update. Page to completion, verify that each PR actually merged, and re-read details before pinning. Persist the start time of a successful pass as the next update watermark. Use inclusive overlap. Keep that watermark separate from the frontier of merge-time intervals independently enumerated and fully reconciled. If throttled, respect provider backoff and retain the open frontier and age of the last successful read. Split capped search windows or use a complete paginated listing. Compare independently enumerated **identities** and report missing and extra rows even when totals coincide. [Provider listing][api-list] · [Pagination][pagination] · [API practice][practice] · [Search limits][search]
3. Key each logical merge by provider, numeric repository ID and PR number. Store original and current upstream locator, base branch, observed head and landing SHA, merge and discovery time, source provenance, and the resolver's immutable parent/fix pair. Reuse the product resolver for merge commits, squash and rebase landings. Emit a specific retryable pin blocker for an ambiguous aggregate. Two backports retain separate merge identities. Append a sourced superseding observation when pins change. Keep previous observations usable for historical reasoning. [Existing resolver][resolver]
4. Persist observations before offering them to any consumer. Make independent per-PR records and a read-only, human- and machine-readable interval view with population, IDs, unresolved pins, prior-review links, as-of time, coverage and lag. Replaying responses or restarting must not create duplicate logical merges or advance an incomplete frontier. Export the exact revision, enrollment and resumable cursors for the next brief. Reuse a landed event/intake primitive if it already provides these properties.
5. After the November roster, catch up from December 1 to a recorded activation watermark. Show how an operator continues from it with no gap. Future observations may accumulate in shadow mode. Hand off a stable roster, observation times and commissioning/exposure metadata. [09 · Effort and live evaluation](09-merged-pr-effort-and-live-evaluation.md) owns prospective sampling and its measurement window. Preserve the ability to reserve an untouched interval before assessment begins.

**Empty window control (U57).** Using the same reconciliation command, compare an independently confirmed window with zero eligible merges to a failed or truncated enumeration that returned zero rows. The first can advance the frontier and report a confirmed count of zero. The second keeps the frontier open and names the failed source. Express any rate with a zero denominator as unavailable. This control needs no proof worker.

## Stopping point

- Run the real collector against recorded multi-page responses and the independent upstream inventory. Cover equal timestamps spanning pages, unmerged closures, an old merged PR edited later, rename under the same numeric repository ID, truncated listings, throttling, late visibility, interrupted catch-up, ambiguous pins and a corrected pin. Stop before and after saving the cursor and replay. Require one receipt per logical merge and truthful coverage after each restart.
- Reconcile the November populations and Core branches above. Show every Core comparison's discovery/pinning/import disposition and the evidence behind any discrepancy. Verify each existing review against its pair. For a changed upstream record, show both observations and leave a mismatch visible until reconciled. Count zero paid executions throughout this brief, including after replay.
- Deliver the collector changes, source observations or replayable fixtures, roster digest, results of the independent identity comparison, last complete frontier, update cursor and one command each to enroll, inspect, pause admission, resume and reconcile. Include the queue/consumer interface and exact input identity to use in 07. The upstream data and permissions continue to belong to the operator's current setup.

[parent]: https://github.com/pilifs/in-the-loop/blob/a6eaa2d85b6ba4e4c3027de3ee170438b2edd6fc/llm-dlc/loops/in-the-loop-continuous-merged-pr-verification-brief.md#L11-L39
[selection]: https://github.com/pilifs/in-the-loop/blob/a6eaa2d85b6ba4e4c3027de3ee170438b2edd6fc/llm-dlc/loops/in-the-loop-repository-selection-2026-12-04.json
[reviews]: https://github.com/pilifs/in-the-loop/tree/c6f9cff539b5c8b9a3a1c639549bd0ea763b4e29/verification/projects/fasterxml/jackson-core
[resolver]: https://github.com/pilifs/in-the-loop/blob/a6eaa2d85b6ba4e4c3027de3ee170438b2edd6fc/llm-dlc/tools/project_pr.py
[core-census]: https://github.com/FasterXML/jackson-core/pulls?q=is%3Apr+is%3Amerged+merged%3A2026-11-01..2026-11-30
[databind-census]: https://github.com/FasterXML/jackson-databind/pulls?q=is%3Apr+is%3Amerged+merged%3A2026-11-01..2026-11-30
[api-list]: https://docs.github.com/en/rest/pulls/pulls#list-pull-requests
[pagination]: https://docs.github.com/en/rest/using-the-rest-api/using-pagination-in-the-rest-api
[practice]: https://docs.github.com/en/rest/using-the-rest-api/best-practices-for-using-the-rest-api
[search]: https://docs.github.com/en/rest/search/search#about-search
