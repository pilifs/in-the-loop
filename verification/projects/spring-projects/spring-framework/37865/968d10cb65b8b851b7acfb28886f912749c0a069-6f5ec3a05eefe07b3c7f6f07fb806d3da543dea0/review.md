# Proof Workflow review

Spring Framework #37865 · Bulk removal respects key spelling rules at equal sizes

## What this review found

**Changed by the merge, and registered as a defect — 1.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `C02.5` · Parent should return true with `[]`. At this landing expect `ConcurrentModificationException` with `[Keep]` on a fail-fast OpenJDK iterator. Desired result is true with `[]` on both. The parent `968d10cb65b8` returned `return=true keys=[] present=false size=0 KEY=null KEEP=null`. The merge `6f5ec3a05eef` returned `throws=java.util.ConcurrentModificationException cause=none keys=[Keep] present=false size=1 KEY=null KEEP=y`. [Claim](#remaining-defect--c025) · [Evidence](runs/20261214-130541-spring-01-core-obser-c02-05face36/observations.json) · candidate [`RC-5a79621490`](../../../../../review-candidates.md#rc-5a79621490)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `968d10cb65b8`.** The original JVM observation was `{"return": "return=false keys=[Key, Keep] present=true size=2 KEY=x KEEP=y"}`.

**Landed revision `6f5ec3a05eef`.** The original JVM observation was `{"return": "return=true keys=[Keep] present=false size=1 KEY=null KEEP=y"}`.

[Landed comparison](https://github.com/spring-projects/spring-framework/compare/968d10cb65b8b851b7acfb28886f912749c0a069...6f5ec3a05eefe07b3c7f6f07fb806d3da543dea0) · [Submitted PR](https://github.com/spring-projects/spring-framework/pull/37865) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · C02.1

`false, [Key, Keep], true → true, [Keep], false`.

Equal sizes, one case-only match and one miss.

The argument contains exactly one folded map key. A miss cannot spare it.

Falsifier — The merge preserves `Key`, loses `Keep` or reports no change.

Alternative implementation — The merge preserves `Key`, loses `Keep` or reports no change.

Distinguishing public observation — Equal sizes, one case-only match and one miss. `false, [Key, Keep], true → true, [Keep], false`.

Independent control — C02.3 — Ordinary string equality now also matches.

Independent control — C02.3

- **parent** · finite original JVM · matched. {"return": "return=false keys=[Key, Keep] present=true size=2 KEY=x KEEP=y"} [Evidence](runs/20261214-130541-spring-01-core-obser-c02-05face36/observations.json)
- **fix** · finite original JVM · matched. {"return": "return=true keys=[Keep] present=false size=1 KEY=null KEEP=y"} [Evidence](runs/20261214-130541-spring-01-core-obser-c02-05face36/observations.json)

### Variation · C02.2

Both give `true, [Keep], false`.

Drop only `Other` so the argument is smaller.

The same key is selected below the size boundary.

Falsifier — Either misses a case-only match with the shorter list.

Alternative implementation — Either misses a case-only match with the shorter list.

Distinguishing public observation — Drop only `Other` so the argument is smaller. Both give `true, [Keep], false`.

Independent control — C02.3 — Ordinary string equality now also matches.

Independent control — C02.3

- **parent** · finite original JVM · matched. {"return": "return=true keys=[Keep] present=false size=1 KEY=null KEEP=y"} [Evidence](runs/20261214-130541-spring-01-core-obser-c02-05face36/observations.json)
- **fix** · finite original JVM · matched. {"return": "return=true keys=[Keep] present=false size=1 KEY=null KEEP=y"} [Evidence](runs/20261214-130541-spring-01-core-obser-c02-05face36/observations.json)

### Control · C02.3

Both give `true, [Keep], false`.

Keep two arguments and change `KEY` to `Key`.

Ordinary string equality now also matches.

Falsifier — Either retains the exact key or removes both.

Alternative implementation — Either retains the exact key or removes both.

Distinguishing public observation — Keep two arguments and change `KEY` to `Key`. Both give `true, [Keep], false`.

Independent control — Ordinary string equality now also matches.

Independent control — C02.3

- **parent** · finite original JVM · matched. {"return": "return=true keys=[Keep] present=false size=1 KEY=null KEEP=y"} [Evidence](runs/20261214-130541-spring-01-core-obser-c02-05face36/observations.json)
- **fix** · finite original JVM · matched. {"return": "return=true keys=[Keep] present=false size=1 KEY=null KEEP=y"} [Evidence](runs/20261214-130541-spring-01-core-obser-c02-05face36/observations.json)

### Challenge · C02.4

`false, [Key, Keep], true → true, [Keep], false`. The value for `Keep` stays `y` on both.

Use `entrySet().removeAll` with the two entries `KEY → x` and `KEEP → wrong`.

Entry removal requires both the folded key and equal value.

Falsifier — The merge removes by key alone or fails to remove the matching pair.

Alternative implementation — The implementation tests the argument with ordinary equality, drops a mismatched value or treats a live argument like a snapshot.

Distinguishing public observation — Observe the result or exception, ordered survivors and both backing values after the call, even on failure.

Independent control — C02.3 — Ordinary string equality now also matches.

Independent control — C02.3

- **parent** · finite original JVM · matched. {"return": "return=false keys=[Key, Keep] present=true size=2 KEY=x KEEP=y"} [Evidence](runs/20261214-130541-spring-01-core-obser-c02-05face36/observations.json)
- **fix** · finite original JVM · matched. {"return": "return=true keys=[Keep] present=false size=1 KEY=null KEEP=y"} [Evidence](runs/20261214-130541-spring-01-core-obser-c02-05face36/observations.json)

### Remaining defect · C02.5

Parent should return true with `[]`. At this landing expect `ConcurrentModificationException` with `[Keep]` on a fail-fast OpenJDK iterator. Desired result is true with `[]` on both.

Retain `s = m.keySet()` and pass this live two-element view to `s.removeAll(s)`. Read the final order even on exception.

The merge iterates a live view while removing through the map. The maintainer identified this in the PR discussion.

Falsifier — A normal empty result on the landing disproves this prediction. Record any other partial state separately.

Alternative implementation — The implementation tests the argument with ordinary equality, drops a mismatched value or treats a live argument like a snapshot.

Distinguishing public observation — Observe the result or exception, ordered survivors and both backing values after the call, even on failure.

Independent control — C02.3 — Ordinary string equality now also matches.

Independent control — C02.3

- **parent** · finite original JVM · matched. {"return": "return=true keys=[] present=false size=0 KEY=null KEEP=null"} [Evidence](runs/20261214-130541-spring-01-core-obser-c02-05face36/observations.json)
- **fix** · finite original JVM · matched. {"return": "throws=java.util.ConcurrentModificationException cause=none keys=[Keep] present=false size=1 KEY=null KEEP=y"} [Evidence](runs/20261214-130541-spring-01-core-obser-c02-05face36/observations.json)

## Preservation and coverage

Registered controls include C02.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 47.8 minutes after submission.

Earlier stop in `20261214-130541-spring-01-core-obser-c02-8d295e05`. prepare the runtime dependency reactor-core-3.9.1-SNAPSHOT.jar at its registered digest

[`20261214-130541-spring-01-core-obser-c02-8d295e05` job specification](../../../../../jobs/2026/12/14/20261214-130541-spring-01-core-obser-c02-8d295e05.json)

[`20261214-130541-spring-01-core-obser-c02-05face36` job specification](../../../../../jobs/2026/12/14/20261214-130541-spring-01-core-obser-c02-05face36.json)

[Execution record and original classpath](runs/20261214-130541-spring-01-core-obser-c02-05face36/execution.json)

The independent key and value checks follow Spring #37401. The folded lookups adapt example 483 (#37351) to bulk operations and a live self-argument.

[Job states, qualified conclusions and reproduction details](review.json)
