# Generation record — Apache Pulsar cache eviction

| Position | Pull request | State | Handoff |
|---|---|---|---|
| 1 of 1 | [apache/pulsar#25988](https://github.com/apache/pulsar/pull/25988) | written | [Brief](pr-pulsar-25988-5088fbc04987-brief.md) · [Routing](pr-pulsar-25988-5088fbc04987-brief.routing.json) · [Lookup](pr-pulsar-25988-5088fbc04987-brief.earlier-work.json) · [Plan](../../verification/projects/apache/pulsar/25988/94de2b6806bbc39bddf9c32bde6755ee3a206716-fbcfacf324ef02c7c6fe639056fc7aa779262767/plan.json) |

## Checks at authoring time

- Read the generation handoff, URL list and comparison. Passed one ordered record to both `brief_queue.py classify` and `earlier_work.py`, with the PR URL, parent `94de2b6806bbc39bddf9c32bde6755ee3a206716` and fix `fbcfacf324ef02c7c6fe639056fc7aa779262767`. Classification covered one changed Java file and matched the frozen decision `c61e8464e962cdcf41d662aa17a844757d08295c5ec47d73170365157dac87ab`. No audit, blocker or proposed routing correction.
- GitHub's PR record and timeline identify a single-commit landing on 2026-06-10 and give no separate problem report. The submitted head `891e76a85c13491b8560bac76919a3d2598218dc` has parent `7fc00c02adb973e8bc3f7e7df65eccd1e6517b7f`; the landing's parent is the recorded target tip. The submitted commit's sole file, ordered additions and removals, context lines and final blob match the local landed comparison. The retained aggregate diff is at `~/.cache/in-the-loop/agent-tmp/c252efbe-0d0d-4e13-8eab-6ef860ea943d/pulsar-25988-landed.diff`, SHA-256 `ce5a4b5a9d6a34b07c05a16afe465eb4385731bca2da4923bcac1b7d72befe1d`.
- Read both pinned trigger implementations, the public insert contract and implementation, size accounting, factory scheduler, periodic method, expiry check, PIP-430, module descriptor, existing cache-manager tests and Java 25 atomic-reference contract. The insert discards the optional. The strict size check precedes the marker read, worker cleanup completes the future before clearing, and the periodic writer uses the same executor. Those facts support the gates, the 97/98/99-byte controls and the two remaining-defect predictions.
- Read the lookup, T2 card, transfer registration, setup request, lock and build receipt. The lookup found this comparison and the reused builds-level task, no prior result, no withheld task for Pulsar and no fixture proposal. Both original class-member digests and side-specific runtime inventories are available. No upstream test ran in that task.
- Checked the ten plan claims against the ten brief rows, their controls and falsifiers, exact pins, local links, setup roles, class identities and required reuse sentence. The registered plan validates and the original receipt satisfies the route, compile, observation and checker input requirements. The case-material check found nothing in either Markdown file. The changed-file test selector found no tests for the five files. Authoring used source and existing records only.

## Four-rule counts

| Rule | Count |
|---|---|
| Variation rows | 1, of which 1 is a reversal. T2.2 changes only which of the two callers resumes first after both observed empty. |
| Orders left open | 1. In unconstrained histories the atomic contract gives neither actor priority to install. Gate order, queue order, worker cleanup order and selected future identities are fixed wherever the history defines them. |
| Observations needing more than plain public calls | 7 of 8 finite histories. T2.1–T2.4, T2.6 and T2.8 require a package-level call to observe the optional or its future. T2.7 requires controlled dispatch of a periodic pass. T2.5 uses serial public inserts and a passive admission recorder. The two additional rows require exhaustive SC coverage and induction, giving 9 of 10 rows if proof obligations are included. No broker, database, server or child process is a product prerequisite. |
| Remaining defect rows | 2, T2.7 for pending work across a periodic pass and T2.8 for access to an outstanding future after raising the threshold. Both predict the same limitation on both pins. |

## Open questions

The original-JVM schedule points and readbacks, the first unsupported operation (if any), the parent replay, the fixed-side SC coverage and the bounds removed by induction await verification. The scoped return-documentation question in T2.8 remains open even if the observed empty optional matches. All submitted positions are accounted for.
