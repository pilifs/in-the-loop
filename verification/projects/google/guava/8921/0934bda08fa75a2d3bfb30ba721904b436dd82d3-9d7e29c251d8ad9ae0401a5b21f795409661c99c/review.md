# Proof Workflow review

Defer the legacy stack-trace lookup until its public API is used

**Parent `0934bda08fa7`.** The original JVM observation was `{"return": "root=true@1|lazy=false@0"}`.

**Landed revision `9d7e29c251d8`.** The original JVM observation was `{"return": "root=true@0|lazy=false@1"}`.

[Landed comparison](https://github.com/google/guava/compare/0934bda08fa75a2d3bfb30ba721904b436dd82d3...9d7e29c251d8ad9ae0401a5b21f795409661c99c) · [Submitted PR](https://github.com/google/guava/pull/8921) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Both return R by identity then false. Parent lookup counts per call are [1,0]. Landed counts are [0,1].

Call G then L, without prior initialization On OpenJDK 17.0.10+7 with a fresh non-bootstrap defining loader.

On the parent the outer class initializes before G runs. On landed only L requires the holder. Both cache the unsuccessful lookup.

Falsifier — A lookup during landed G, no lookup during landed L, a different trace on parent, or different public values.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-guava-8921-b45128db/change-plan/receipts/49ce9d490dda5c2d9e1970102834b2d4ccddf2cc07797910245e5e61b54b37f8.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-guava-8921-b45128db/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "root=true@1|lazy=false@0"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8921-b45128db/observations.json)
- **fix** · finite original JVM · matched. {"return": "root=true@0|lazy=false@1"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8921-b45128db/observations.json)

### Variation · q2

Both return false then R. Both have lookup counts [1,0].

Reverse only the calls to L then G On OpenJDK 17.0.10+7 with a fresh non-bootstrap defining loader.

Calling L first needs the legacy service on either implementation. Reading the root cause afterward never retries the initialized helper.

Falsifier — A second lookup during G, no lookup during initial L, or an incorrect return.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-guava-8921-b45128db/change-plan/receipts/ea3fac4bbd5d8aa23ba459998814fd5ffd1631037982178d80abd139e364c015.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-guava-8921-b45128db/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "lazy=false@1|root=true@0"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8921-b45128db/observations.json)
- **fix** · finite original JVM · matched. {"return": "lazy=false@1|root=true@0"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8921-b45128db/observations.json)

### Control · q3

Both return the very same exception.

Call getRootCause on an exception with no cause On OpenJDK 17.0.10+7 with a fresh non-bootstrap defining loader.

The terminal throwable in a one-element causal chain is its root.

Falsifier — A new exception object, a wrapper or null.

Independent control — Independent expected readback: The terminal throwable in a one-element causal chain is its root.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-guava-8921-b45128db/change-plan/receipts/2efccd2979d13c3878b8c43db2d73454a9f979b539a666a28e257893171e237a.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-guava-8921-b45128db/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "same=true"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8921-b45128db/observations.json)
- **fix** · finite original JVM · matched. {"return": "same=true"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8921-b45128db/observations.json)

### Challenge · q4

On this JDK both pins return [A,B] for the first list and [B,A] for the second. The first list still reads [A,B]. Its set(0,B) throws UnsupportedOperationException.

Set a throwable’s stack trace to two distinct synthetic frames [A,B]. Take lazyStackTrace(t), replace the throwable’s trace with [B,A], then take another list. On OpenJDK 17.0.10+7 with a fresh non-bootstrap defining loader.

The JDK 17 fallback takes a fresh array through getStackTrace and returns an unmodifiable view over that snapshot. Distinct synthetic frames make ordering and aliasing observable.

Falsifier — The first snapshot changes, either sequence is reordered, or the returned list accepts modification.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-guava-8921-b45128db/change-plan/receipts/7148b68f396862a7b6207dd073c758fab2e37780e6931cb941833cafec91bc5c.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-guava-8921-b45128db/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "A,B|B,A|A,B|UnsupportedOperationException"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8921-b45128db/observations.json)
- **fix** · finite original JVM · matched. {"return": "A,B|B,A|A,B|UnsupportedOperationException"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8921-b45128db/observations.json)

### Additional formal obligation · bounded-chains

The public root-cause API returns the identical terminal throwable for bounded acyclic chains.

Fresh OpenJDK 17.0.10+7. One terminal Exception and zero through eight enclosing Exception objects.

The fixture retains the terminal object before creating its enclosing objects. Each constructor adds one link.

Falsifier — A different object returned at any admitted chain length.

Independent control — q3

- **parent** · finite original JVM · matched on every replayed input. 9 direct predicate readbacks. The strict checker remains open at `the tool's own checker met 1 gap, a construct it does not implement as the JVM does, and refused it (--gaps strict): jdk-static-method:java.lang.Class.forName(Ljava/lang/String;ZLjava/lang/ClassLoader;)Ljava/lang/Class;@jdk-17.0.10 (java.lang.Class.forName(java.lang.String, boolean, java.lang.ClassLoader) at com.google.common.base.Throwables.getJla:489). It has no approximation under --gaps assume, since its value could only be made up: only a contract closes it (--gaps advised)`. [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8921-b45128db/native-parent.json)
- **fix** · finite original JVM · matched on every replayed input. 9 direct predicate readbacks. The strict checker remains open at `qualify the checker candidate verified independently`. [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8921-b45128db/native-fix.json)

### Formal obligation · general

Defer the legacy stack-trace lookup until its public API is used

All supported public inputs, configurations and operation histories at this entry.

The existing ThrowablesTest covers root-cause identity, lazy-mode availability, frame order and immutability. The two changed files are production copies. Identical public return values for G and L alone cannot reveal when reflection happened. Counts are source-derived predictions. The PR’s startup cost and shrinker benefits were not measured.

Falsifier — An in-domain caller observation contradicting the public contract.

Independent control — q3

- **parent** · open · open. The finite histories do not exhaust the general public domain.
- **fix** · open · open. The finite histories do not exhaust the general public domain.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 49.7 minutes after submission.

[Change-plan attempt 20261201-180000-java-pr-intake-2026-guava-8921-b45128db](runs/20261201-180000-java-pr-intake-2026-guava-8921-b45128db/change-plan/result.json)

[`20261201-180000-java-pr-intake-2026-guava-8921-b45128db` job specification](../../../../../jobs/2026/12/01/20261201-180000-java-pr-intake-2026-guava-8921-b45128db.json)

The supplemental build uses the same revision pair as the [original input lock](../../../../../setups/java-pr-intake-2026-11-30/input-lock.json). [Original setup record](../../../../../setups/java-pr-intake-2026-11-30/setup-record.json)

[Execution record and original classpath](runs/20261201-180000-java-pr-intake-2026-guava-8921-b45128db/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
