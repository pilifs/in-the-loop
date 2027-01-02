# Initial snapshot reconciliation, 14 December 2026

> The code for the fixed comparison of 9 December is no longer here. See [what went](../../../../llm-dlc/retired.md#one-off-measurements).

The [replay commands](README.md) produced two separate private candidates. No writer delivery,
exporter sequence or public generation was requested. The current candidate needs review of
four coverage gaps before release.

## Fixed December 9 comparison

The factory pin `4e07bdb48ec36416bc41059f9f892f837b4b41a0` and viewer pin
`988962cec84ee1e6f257e61adf52b981de3b2f64` agree on the source. The comparison read the 6,242
records from v1. The direct offline import and the upgrade with evidence backfills agreed on
all 5,553 v2 rows, including identical descriptor and row bytes. Neither has a resume cursor.

| Observation | Reconciliation |
| --- | --- |
| 3,342 jobs, 1,254 null statuses | Recovered 805 passed, 305 failed and 11 error from matching receipts. All 1,121 matched the flat index. The Jackson feed example passed. |
| 133 remaining nulls | 103 tests and 30 builds lacked receipts. 132 had evidence of failed readiness and one had a failed resolver without a sidecar. None acquired a result or proof. |
| Unmatched evidence | Three runner-search receipts lacked a specification at this pin and were quarantined. All 117 assembly attempts reconciled. |
| 685 changes | 1,172 review claim occurrences yielded 961 distinct change, revision and claim identities. Another 1,046 estimates from example labels explain the old 2,007 count. Four changes combine reviews and examples. |
| 118 candidates | Nine current register matches. No lost candidates, orphan decisions, stale classifications or unclassified citations. |
| 3,753 referenced evidence sidecars | 573 indexed task receipts matched. No orphan examples, sidecar conflicts or unsupported schemas. |
| Brief and landing duplicates | 35 repeated brief keys and 83 repeated landing keys. 207 of 208 case paths matched. The fixture has 264 landing rows for 116 keys. Last-write-wins retained 24 landed outcomes from 102 landed lines. Missing continuation metadata prevents a corrected count at this pin. |
| 46 viewer copy slots | Nine bracketed placeholders and four drafts. The proposed import remains private, separate from the seed. |

## Confirmed develop checkpoint

The new cut used `0ed8a0aeba4444900d70541ce259fcab01a78c0c`. The writer cursor preceded
the watcher observations. Twenty journal additions, seven cases added or ended and one landing
closed after the public commit time. The importer recorded them separately. All 7,098 rows
matched the current exporter over the same frozen watcher files and public tree.

| Scope | Result |
| --- | --- |
| Jobs | 3,676 specifications, 3,530 receipts, 213 assembly attempts and no orphan receipts. Of 146 unknown outcomes, 141 had failed readiness, four had a failed resolver and one had readiness without a job result. |
| Evidence | 705 changes, 1,400 distinct review claims, 4,211 sidecars and 575 task receipts. Three assessment histories differ in submission and publication order. Both orders are retained in the audit. No unsupported schemas or orphan examples. |
| Findings | 137 rows. Four of nine registered rows are current. No stale decisions, lost candidates or orphan citations. |
| Cases | 268 queue entries and 14 dead letters. 276 of 282 explicit links resolved. Three shared paths and ten additional discovered briefs. |
| Landing | The authoritative fold combined 554 complete lines including 315 continuations into 239 attempts. Outcomes were 201 landed, 19 refused, 15 nothing to land, two failed, one incomplete landing and one no landing. |
| History | 7,529 reachable commits over 43 UTC days. All 9,341 digested trailer bindings were listed. |
| Archives | 10,902 bindings including 793 reseals. 4,488 available, 6,390 pending and 24 withheld. Only 577 current session rows have a verified URL. |
| Usage | 72 exact and 380 estimated buckets. Daily totals agree with all six rollup measures. Rounding bucket shares changed API calls by −18, tool calls by −17, input tokens by −12, output by +1, cache reads by +10 and cache writes by −9. |

**Hold publication** until these scopes are resolved or explicitly accepted as incomplete.

* Queue replay of 2,217 events found 30 differences after five historical exceptions and
  37 separately evidenced completions. These comprise 20 unclassified actions, three missing
  names, three review-start checks, three snapshot differences and one transition out of order.
* Six newly referenced briefs were absent from the public checkpoint. Retain the cases and wait
  for a later public checkpoint to supply the briefs.
* One open session has a manifest but lacks metrics at the public pin. Both session and usage
  coverage are partial. A later checkpoint can supply the missing metrics.
* The factory has no site copy at this pin. A separate editorial decision is needed.

The integration regression uses a disposable writer, a small pinned tree and a private outbox.
After adoption the first scan emitted zero rows, a post-anchor completion emitted one, and the next
scan emitted zero. The ledger, deliveries and watcher input were unchanged by the importer.
Production validation used the exporter’s `init --dry-run` only.
