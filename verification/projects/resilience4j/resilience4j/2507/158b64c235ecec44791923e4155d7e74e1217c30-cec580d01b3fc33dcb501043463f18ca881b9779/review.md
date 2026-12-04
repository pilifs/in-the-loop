# Proof Workflow review

Check whether a derived thread-pool bulkhead config isolates its base and sibling, preserves its ordered strategy instances, and duplicates a registration when its builder is reused.

**Primary intent — covered.** The seven histories cover the stated public calls on the two pinned JVM deployments. The separate queue-isolation obligation ranges over every nonnegative int capacity for the first history.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

## Maintainer input

- Is repeated build() on a configured ThreadPoolBulkheadConfig.Builder supported? Its Javadoc gives no reuse guarantee.

**Parent `158b64c235ec`.** The original JVM observation was `{"return": "pre=50[A] base=50[ABC] child=50[ABC] same=true"}`.

**Landed revision `cec580d01b3f`.** The original JVM observation was `{"return": "pre=10[A] base=10[A] child=50[ABC] same=false"}`.

[Landed comparison](https://github.com/resilience4j/resilience4j/compare/158b64c235ecec44791923e4155d7e74e1217c30...cec580d01b3fc33dcb501043463f18ca881b9779) · [Submitted PR](https://github.com/resilience4j/resilience4j/pull/2507) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent should give pre=50[A] base=50[ABC] child=50[ABC] same=true. Landed should give pre=10[A] base=10[A] child=50[ABC] same=false.

Starting from the retained base, call d = from(base).queueCapacity(50).contextPropagator(B,C). Snapshot the base before d.build(). Build once and read base and child.

One child requests 50 and two extra registrations. The base was configured for 10 with A alone. The reporter observed the analogous scalar write-through, and the regression requires a distinct result.

Falsifier — A different pre-build value, an altered base on the fix, shared config identity on the fix, or a lost, duplicated or reordered registration.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261203-224308-pr-resilience4j-2507-review-8bedd101/change-plan/receipts/0e6b6ff385ffb7f2023c7d013b6a3672e37b2c8bc96ea932f9182285733a329f.json) · [Change plan](runs/20261203-224308-pr-resilience4j-2507-review-8bedd101/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "pre=50[A] base=50[ABC] child=50[ABC] same=true"} [Evidence](runs/20261203-224308-pr-resilience4j-2507-review-8bedd101/observations.json)
- **fix** · finite original JVM · matched. {"return": "pre=10[A] base=10[A] child=50[ABC] same=false"} [Evidence](runs/20261203-224308-pr-resilience4j-2507-review-8bedd101/observations.json)

### Variation · q2

Parent should give pre=50[A] base=50[ACB] child=50[ACB] same=true. Landed should give pre=10[A] base=10[A] child=50[ACB] same=false.

Repeat row 1 on a fresh fixture. Reverse only the two arguments of the instance overload to contextPropagator(C,B).

A predates the overrides. The two supplied instances have reversed positions in the input array. Reading list elements by index distinguishes the histories.

Falsifier — A moves from the first slot, B still precedes C, or any queue or identity result differs from row 1.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261203-224308-pr-resilience4j-2507-review-8bedd101/change-plan/receipts/2d2723ce43a3aff6b391a2a9c06ae86dbd989a4a36cb5c099a57c30c635ca24a.json) · [Change plan](runs/20261203-224308-pr-resilience4j-2507-review-8bedd101/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "pre=50[A] base=50[ACB] child=50[ACB] same=true"} [Evidence](runs/20261203-224308-pr-resilience4j-2507-review-8bedd101/observations.json)
- **fix** · finite original JVM · matched. {"return": "pre=10[A] base=10[A] child=50[ACB] same=false"} [Evidence](runs/20261203-224308-pr-resilience4j-2507-review-8bedd101/observations.json)

### Control · q3

Both revisions should give pre=10[A] base=10[A] child=50[ABC] same=false.

Keep the same base. Construct the child independently with custom(), the same explicit settings, queue 50 and one contextPropagator(A,B,C) call. Snapshot the base before and after building the child.

The caller creates two builders from scratch and explicitly assigns every field. This establishes the observer’s queue, reference and sequence readings independently of the copy constructor.

Falsifier — Either pin changes the retained base, aliases the two configs, or returns different settings or element identities.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261203-224308-pr-resilience4j-2507-review-8bedd101/change-plan/receipts/f6a3a800c827dc09c645c1ac7c84bdfe46d528e341f19e9804995bb094fa90dd.json) · [Change plan](runs/20261203-224308-pr-resilience4j-2507-review-8bedd101/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "pre=10[A] base=10[A] child=50[ABC] same=false"} [Evidence](runs/20261203-224308-pr-resilience4j-2507-review-8bedd101/observations.json)
- **fix** · finite original JVM · matched. {"return": "pre=10[A] base=10[A] child=50[ABC] same=false"} [Evidence](runs/20261203-224308-pr-resilience4j-2507-review-8bedd101/observations.json)

### Challenge · q4

Parent should give base=50[ABCD] first=50[ABCD] sibling=50[ABCD] allSame=true. Landed should give base=10[A] first=50[ABC] sibling=10[AD] allDistinct=true.

Complete row 1. Retain its child as first. From the same base build sibling = from(base).contextPropagator(D).build(). Read base, first and sibling again, in that order.

The two consumers supplied disjoint overrides to a common template. Only the first requested 50, B and C. Only the sibling requested D. Re-reading the first child detects a shared mutable list even if the config objects are distinct.

Falsifier — On the fix the sibling inherits 50, B or C, D reaches the base or first child, or any two configs alias. A different parent record also refutes the paired prediction.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261203-224308-pr-resilience4j-2507-review-8bedd101/change-plan/receipts/f6e51835e98c66f44086658a980ceb0add73560ba0a83549712562281854ee43.json) · [Change plan](runs/20261203-224308-pr-resilience4j-2507-review-8bedd101/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "base=50[ABCD] first=50[ABCD] sibling=50[ABCD] allSame=true"} [Evidence](runs/20261203-224308-pr-resilience4j-2507-review-8bedd101/observations.json)
- **fix** · finite original JVM · matched. {"return": "base=10[A] first=50[ABC] sibling=10[AD] allDistinct=true"} [Evidence](runs/20261203-224308-pr-resilience4j-2507-review-8bedd101/observations.json)

### Challenge · q5

Parent should give first=IAE baseMaxCore=4/5 base=10[A] retry=IAE. Landed should give first=IAE baseMaxCore=4/2 base=10[A] retry=4/2,10[A],distinct.

On a fresh base call from(base).coreThreadPoolSize(5).build(). Catch the build exception, read base max/core and queue/list, then try from(base).build() with no overrides. Read its settings if it succeeds.

Core 5 exceeds max 4, so the first build must fail on both sides. The later caller requested the original valid template. Its success tests whether a rejected override escaped.

Falsifier — Failure at the setter, a different exception, or a fix that leaves core 5 or rejects the second caller. Unexpected parent recovery refutes the parent prediction.

Independent control — q6

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261203-224308-pr-resilience4j-2507-review-8bedd101/change-plan/receipts/1be42311237ec0b57488c092144abc45d56f0d31c9558d87a54d346aebfa5945.json) · [Change plan](runs/20261203-224308-pr-resilience4j-2507-review-8bedd101/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "first=IAE baseMaxCore=4/5 base=10[A] retry=IAE"} [Evidence](runs/20261203-224308-pr-resilience4j-2507-review-8bedd101/observations.json)
- **fix** · finite original JVM · matched. {"return": "first=IAE baseMaxCore=4/2 base=10[A] retry=4/2,10[A],distinct"} [Evidence](runs/20261203-224308-pr-resilience4j-2507-review-8bedd101/observations.json)

### Control · q6

Both revisions should give setters=ok build=IAE baseMaxCore=4/2 base=10[A].

Keep a valid base. Configure a second custom() builder from scratch with the base settings except core 5 and max 4. Record whether its setters finish, which exception build() throws and the retained base state.

The independent builder has an invalid core/max pair. The unchanged upstream validation test checks this relation. The separately built base still has a valid pair.

Falsifier — A setter rejects 5, the invalid build returns or throws a different exception, or the unrelated base changes.

Independent control — q6

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261203-224308-pr-resilience4j-2507-review-8bedd101/change-plan/receipts/2cd2e2939c87c1543a3eb1e52236604e8fec7bc33ac66faf762d23c4adf9c1d0.json) · [Change plan](runs/20261203-224308-pr-resilience4j-2507-review-8bedd101/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "setters=ok build=IAE baseMaxCore=4/2 base=10[A]"} [Evidence](runs/20261203-224308-pr-resilience4j-2507-review-8bedd101/observations.json)
- **fix** · finite original JVM · matched. {"return": "setters=ok build=IAE baseMaxCore=4/2 base=10[A]"} [Evidence](runs/20261203-224308-pr-resilience4j-2507-review-8bedd101/observations.json)

### Remaining defect · q7

Parent should give once=10[AB] base=10[ABB] first=10[ABB] second=10[ABB] firstIsSecond=true. Landed should give once=10[AB] base=10[A] first=10[ABB] second=10[ABB] firstIsSecond=true.

On a fresh base set d = from(base).contextPropagator(B). Build once, retain first and snapshot its list. Without another setter call, build second on the same d. Re-read base, first and second.

The caller registered B once. A single registration predicts one slot if the builder may be reused. Both pinned build methods append pending instances on every call and return their stored config.

Falsifier — On the fix, a second build that preserves the first result as [AB], returns just [AB] itself, or rejects reuse refutes the predicted duplicate. A different identity or sequence refutes the exact record.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261203-224308-pr-resilience4j-2507-review-8bedd101/change-plan/receipts/35f89aded007090b2955cc0e52c72f8e96a4875aba3def872a10e3634a7cb02c.json) · [Change plan](runs/20261203-224308-pr-resilience4j-2507-review-8bedd101/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "once=10[AB] base=10[ABB] first=10[ABB] second=10[ABB] firstIsSecond=true"} [Evidence](runs/20261203-224308-pr-resilience4j-2507-review-8bedd101/observations.json)
- **fix** · finite original JVM · matched. {"return": "once=10[AB] base=10[A] first=10[ABB] second=10[ABB] firstIsSecond=true"} [Evidence](runs/20261203-224308-pr-resilience4j-2507-review-8bedd101/observations.json)

### Formal obligation · queue-isolation

Does a single derivation isolate the retained base and preserve the requested child settings for every nonnegative int queue capacity? The parent is expected to violate the predicate and the landed revision to satisfy it.

A fresh 4/2/10 base with A and handler H as in q1. Replace 50 with any Java int from 0 through 2147483647. Read the base after the setters, build once, and inspect the base and child. Strict unwind 32, array bound 96. Direct JVM witnesses use 0, 10, 50 and 2147483647.

Only the derived builder requests the new queue capacity and the additional B and C registrations. The independent custom() history q3 produces exactly those settings with two distinct configs. A capacity of 10 still requires distinct objects and independent lists.

Falsifier — Any admissible capacity for which the base loses 10[A] before or after build, the two configs alias, the child loses the requested capacity or the exact [A,B,C] references, or any required max/core, duration, flag or handler changes.

Independent control — q3

- **parent** · finite original JVM · refuted by original JVM. 4 direct predicate readbacks. Violating input(s) 0, 10, 50, 2147483647. The strict checker remains open at `the tool's own checker met 1 gap, a construct it does not implement as the JVM does, and refused it (--gaps strict): jdk-static-method:java.time.Duration.ofSeconds(J)Ljava/time/Duration;@jdk-21.0.13 (java.time.Duration.ofSeconds(long) at PublicCaller.<clinit>:15). It has no approximation under --gaps assume, since its value could only be made up: only a contract closes it (--gaps advised)`. [Evidence](runs/20261203-224308-pr-resilience4j-2507-review-8bedd101/native-parent.json)
- **fix** · finite original JVM · matched on every replayed input. 4 direct predicate readbacks. The strict checker remains open at `the tool's own checker met 1 gap, a construct it does not implement as the JVM does, and refused it (--gaps strict): jdk-static-method:java.time.Duration.ofSeconds(J)Ljava/time/Duration;@jdk-21.0.13 (java.time.Duration.ofSeconds(long) at PublicCaller.<clinit>:15). It has no approximation under --gaps assume, since its value could only be made up: only a contract closes it (--gaps advised)`. [Evidence](runs/20261203-224308-pr-resilience4j-2507-review-8bedd101/native-fix.json)

## Preservation and coverage

Registered controls include q3, q6.

The finite observations recorded 0 unexpected differences.

Direct JVM counterexamples refuted the proposed property queue-isolation.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 1 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 910.7 minutes after submission.

[Change-plan attempt 20261203-224308-pr-resilience4j-2507-review-8bedd101](runs/20261203-224308-pr-resilience4j-2507-review-8bedd101/change-plan/result.json)

[`20261203-224308-pr-resilience4j-2507-review-8bedd101` job specification](../../../../../jobs/2026/12/03/20261203-224308-pr-resilience4j-2507-review-8bedd101.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261203-224308-pr-resilience4j-2507-review-8bedd101/fresh-builds.json)

- fix resilience4j-bulkhead-0.1.0-SNAPSHOT.jar: changed META-INF/MANIFEST.MF
- fix resilience4j-core-0.1.0-SNAPSHOT.jar: changed META-INF/MANIFEST.MF
- parent resilience4j-bulkhead-0.1.0-SNAPSHOT.jar: changed META-INF/MANIFEST.MF
- parent resilience4j-core-0.1.0-SNAPSHOT.jar: changed META-INF/MANIFEST.MF

[Execution record and original classpath](runs/20261203-224308-pr-resilience4j-2507-review-8bedd101/execution.json)

All seven histories use this comparison’s Gradle and Java 21 setup at repository revision `c43085dff4c4294734e88e345e76734913da650c`. The caller and its strategy objects were written for #2507. No measured bulkhead result or project fixture was reused from another review. [Setup record](../../../../../setups/pr-resilience4j-2507-4668470137f7/setup-record.md) · [Earlier-work lookup](../../../../../../llm-dlc/loops/pr-resilience4j-2507-4668470137f7-brief.earlier-work.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
