# Proof Workflow review

Spring Batch #5046 · Forward the stream lifecycle through a mapping writer

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| documentation | pinned-source |
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `114f0f3148f6`.** The original JVM observation was `{"return": "[write[1, 3]] / c={} / d={}"}`.

**Landed revision `63c970d41350`.** The original JVM observation was `{"return": "[open(c), write[1, 3], update(c), close] / c={} / d={}"}`.

[Landed comparison](https://github.com/spring-projects/spring-batch/compare/114f0f3148f6e0225b960343029dec5994645838...63c970d413508552a9c01cfeb34efa7ae4d20c1d) · [Submitted PR](https://github.com/spring-projects/spring-batch/pull/5046) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · J05.1

`[write(1,3)]` → `[open(c),write(1,3),update(c),close]`, exactly once each.

Use the stream-capable downstream.

The decorator contract includes downstream state management. The lengths follow directly from the two strings.

Falsifier — Missing, duplicate or reordered calls, or a substituted context.

Alternative implementation — Missing, duplicate or reordered calls, or a substituted context.

Distinguishing public observation — Use the stream-capable downstream. `[write(1,3)]` → `[open(c),write(1,3),update(c),close]`, exactly once each.

Independent control — J05.3 — Supply a plain recording `ItemWriter<Integer>` without stream methods. An ordinary writer offers no lifecycle callbacks.

Independent control — J05.3

- **parent** · finite original JVM · matched. {"return": "[write[1, 3]] / c={} / d={}"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j05-5afe164f/observations.json)
- **fix** · finite original JVM · matched. {"return": "[open(c), write[1, 3], update(c), close] / c={} / d={}"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j05-5afe164f/observations.json)

### Variation · J05.2

`[write(3,1)]` → `[open(c),write(3,1),update(c),close]`.

Reverse only the chunk to `["bbb","a"]`.

A pointwise mapping retains encounter order.

Falsifier — Sorted, stale or reversed lengths.

Alternative implementation — Sorted, stale or reversed lengths.

Distinguishing public observation — Reverse only the chunk to `["bbb","a"]`. `[write(3,1)]` → `[open(c),write(3,1),update(c),close]`.

Independent control — J05.3 — Supply a plain recording `ItemWriter<Integer>` without stream methods. An ordinary writer offers no lifecycle callbacks.

Independent control — J05.3

- **parent** · finite original JVM · matched. {"return": "[write[3, 1]] / c={} / d={}"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j05-5afe164f/observations.json)
- **fix** · finite original JVM · matched. {"return": "[open(c), write[3, 1], update(c), close] / c={} / d={}"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j05-5afe164f/observations.json)

### Control · J05.3

Only `[write(1,3)]` reaches the downstream on both and the caller finishes normally.

Supply a plain recording `ItemWriter<Integer>` without stream methods.

An ordinary writer offers no lifecycle callbacks.

Falsifier — A cast failure, skipped write or duplicate write.

Alternative implementation — A cast failure, skipped write or duplicate write.

Distinguishing public observation — Supply a plain recording `ItemWriter<Integer>` without stream methods. Only `[write(1,3)]` reaches the downstream on both and the caller finishes normally.

Independent control — Supply a plain recording `ItemWriter<Integer>` without stream methods. An ordinary writer offers no lifecycle callbacks.

Independent control — J05.3

- **parent** · finite original JVM · matched. {"return": "[write[1, 3]] / c={} / d={}"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j05-5afe164f/observations.json)
- **fix** · finite original JVM · matched. {"return": "[write[1, 3]] / c={} / d={}"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j05-5afe164f/observations.json)

### Challenge · J05.4

Parent leaves both empty. Merge stores `2` in `d` alone, with event order `open(c),write(1,3),update(d),close`.

Pass a different context `d` at update. Have the downstream write the number of items to key `seen` on its update argument.

The checkpoint belongs to the argument of update. Reading both contexts exposes a cached open argument.

Falsifier — A missing count, a write into `c`, or an incorrect downstream count.

Alternative implementation — A missing count, a write into `c`, or an incorrect downstream count.

Distinguishing public observation — Pass a different context `d` at update. Have the downstream write the number of items to key `seen` on its update argument. Parent leaves both empty. Merge stores `2` in `d` alone, with event order `open(c),write(1,3),update(d),close`.

Independent control — J05.3 — Supply a plain recording `ItemWriter<Integer>` without stream methods. An ordinary writer offers no lifecycle callbacks.

Independent control — J05.3

- **parent** · finite original JVM · matched. {"return": "[write[1, 3]] / c={} / d={}"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j05-5afe164f/observations.json)
- **fix** · finite original JVM · matched. {"return": "[open(c), write[1, 3], update(d), close] / c={} / d={seen=2}"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j05-5afe164f/observations.json)

## Preservation and coverage

Registered controls include J05.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 17.1 minutes after submission.

[`20261215-000136-spring-04-batch-obse-j05-5afe164f` job specification](../../../../../jobs/2026/12/15/20261215-000136-spring-04-batch-obse-j05-5afe164f.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261215-000136-spring-04-batch-obse-j05-5afe164f/fresh-builds.json)

- fix spring-batch-infrastructure-6.0.0-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent spring-batch-infrastructure-6.0.0-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.

[Execution record and original classpath](runs/20261215-000136-spring-04-batch-obse-j05-5afe164f/execution.json)

Fresh caller and inputs. No earlier verdict or caller reused. The material comes from verification/setups/spring-04-batch at e1514b7bc219.

[Job states, qualified conclusions and reproduction details](review.json)
