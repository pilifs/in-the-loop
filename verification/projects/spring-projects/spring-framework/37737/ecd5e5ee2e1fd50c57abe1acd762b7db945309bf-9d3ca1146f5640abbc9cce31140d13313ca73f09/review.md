# Proof Workflow review

Spring Framework #37737 · A null mapping still counts as a removal

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |

[Pinned source and consumers](routing.json)

**Parent `ecd5e5ee2e1f`.** The original JVM observation was `{"return": "before=true first=false present=false keys=[Keep] size=1 KEY=null KEEP=y / second=false present=false keys=[Keep] size=1 KEY=null KEEP=y"}`.

**Landed revision `9d3ca1146f56`.** The original JVM observation was `{"return": "before=true first=true present=false keys=[Keep] size=1 KEY=null KEEP=y / second=false present=false keys=[Keep] size=1 KEY=null KEEP=y"}`.

[Landed comparison](https://github.com/spring-projects/spring-framework/compare/ecd5e5ee2e1fd50c57abe1acd762b7db945309bf...9d3ca1146f5640abbc9cce31140d13313ca73f09) · [Submitted PR](https://github.com/spring-projects/spring-framework/pull/37737) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · C01.1

First return `false → true`. Both go from present to absent, retain `[Keep]` and return `false` on the second call.

Remove `KEY` twice, sampling state between calls.

A set removal reports a change in membership. A null old value is compatible with membership.

Falsifier — The merge returns false first, leaves a folded key present or reports a second change.

Alternative implementation — The merge returns false first, leaves a folded key present or reports a second change.

Distinguishing public observation — Remove `KEY` twice, sampling state between calls. First return `false → true`. Both go from present to absent, retain `[Keep]` and return `false` on the second call.

Independent control — C01.3 — The old mapping now has an unambiguous non-null value.

Independent control — C01.3

- **parent** · finite original JVM · matched. {"return": "before=true first=false present=false keys=[Keep] size=1 KEY=null KEEP=y / second=false present=false keys=[Keep] size=1 KEY=null KEEP=y"} [Evidence](runs/20261214-130541-spring-01-core-obser-c01-afa99228/observations.json)
- **fix** · finite original JVM · matched. {"return": "before=true first=true present=false keys=[Keep] size=1 KEY=null KEEP=y / second=false present=false keys=[Keep] size=1 KEY=null KEEP=y"} [Evidence](runs/20261214-130541-spring-01-core-obser-c01-afa99228/observations.json)

### Variation · C01.2

The first return remains `false → true`. Both leave `[Keep]`, the key absent and the second return false.

Change only the requested spelling to `Key` in both removals.

Exact and folded spellings designate one entry.

Falsifier — Exact case repairs the parent or changes the merged result.

Alternative implementation — Exact case repairs the parent or changes the merged result.

Distinguishing public observation — Change only the requested spelling to `Key` in both removals. The first return remains `false → true`. Both leave `[Keep]`, the key absent and the second return false.

Independent control — C01.3 — The old mapping now has an unambiguous non-null value.

Independent control — C01.3

- **parent** · finite original JVM · matched. {"return": "before=true first=false present=false keys=[Keep] size=1 KEY=null KEEP=y / second=false present=false keys=[Keep] size=1 KEY=null KEEP=y"} [Evidence](runs/20261214-130541-spring-01-core-obser-c01-afa99228/observations.json)
- **fix** · finite original JVM · matched. {"return": "before=true first=true present=false keys=[Keep] size=1 KEY=null KEEP=y / second=false present=false keys=[Keep] size=1 KEY=null KEEP=y"} [Evidence](runs/20261214-130541-spring-01-core-obser-c01-afa99228/observations.json)

### Control · C01.3

Both return true then false, with only `[Keep]` left after the first call.

Change only the original value to `x`.

The old mapping now has an unambiguous non-null value.

Falsifier — Either misses the first removal or touches the survivor.

Alternative implementation — Either misses the first removal or touches the survivor.

Distinguishing public observation — Change only the original value to `x`. Both return true then false, with only `[Keep]` left after the first call.

Independent control — The old mapping now has an unambiguous non-null value.

Independent control — C01.3

- **parent** · finite original JVM · matched. {"return": "before=true first=true present=false keys=[Keep] size=1 KEY=null KEEP=y / second=false present=false keys=[Keep] size=1 KEY=null KEEP=y"} [Evidence](runs/20261214-130541-spring-01-core-obser-c01-afa99228/observations.json)
- **fix** · finite original JVM · matched. {"return": "before=true first=true present=false keys=[Keep] size=1 KEY=null KEEP=y / second=false present=false keys=[Keep] size=1 KEY=null KEEP=y"} [Evidence](runs/20261214-130541-spring-01-core-obser-c01-afa99228/observations.json)

### Challenge · C01.4

Despite the different first return, both must expose `[Keep, key]`, size 2 and `z`.

After the original first removal, put `key → z` and iterate the retained view, then read `m.get("KEY")`.

A new insertion belongs at the end and must use the new spelling.

Falsifier — A stale spelling, wrong order or failed uppercase read on either side.

Alternative implementation — The folded index is stale, or the view caches the old spelling after removal.

Distinguishing public observation — Read the first change flag separately, then iterate the original view and query both uppercase keys after reinsertion.

Independent control — C01.3 — The old mapping now has an unambiguous non-null value.

Independent control — C01.3

- **parent** · finite original JVM · matched. {"return": "before=true first=false present=false keys=[Keep] size=1 KEY=null KEEP=y / put=null present=true keys=[Keep, key] size=2 KEY=z KEEP=y"} [Evidence](runs/20261214-130541-spring-01-core-obser-c01-afa99228/observations.json)
- **fix** · finite original JVM · matched. {"return": "before=true first=true present=false keys=[Keep] size=1 KEY=null KEEP=y / put=null present=true keys=[Keep, key] size=2 KEY=z KEEP=y"} [Evidence](runs/20261214-130541-spring-01-core-obser-c01-afa99228/observations.json)

## Preservation and coverage

Registered controls include C01.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 16.2 minutes after submission.

[`20261214-130541-spring-01-core-obser-c01-afa99228` job specification](../../../../../jobs/2026/12/14/20261214-130541-spring-01-core-obser-c01-afa99228.json)

[Execution record and original classpath](runs/20261214-130541-spring-01-core-obser-c01-afa99228/execution.json)

The retained key view follows Spring #37394. The Locale.ROOT map and folded readback adapt example 483 (#37351) to a null-valued removal and reinsertion.

[Job states, qualified conclusions and reproduction details](review.json)
