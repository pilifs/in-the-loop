# Proof Workflow review

Spring Framework #36965 · Generated Java expressions preserve non-finite floating values

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `2b5229ff8fa5`.** The original JVM observation was `{"return": "expression=[InfinityF] compiled=false errors=[compiler.err.cant.resolve.location]"}`.

**Landed revision `4a803961bc5f`.** The original JVM observation was `{"return": "expression=[java.lang.Float.POSITIVE_INFINITY] compiled=true type=java.lang.Float value=Infinity nan=false"}`.

[Landed comparison](https://github.com/spring-projects/spring-framework/compare/2b5229ff8fa5c7b2b117e85f2c72f6f2f1e62f78...4a803961bc5f80cb4f7126091f298e1e76b33020) · [Submitted PR](https://github.com/spring-projects/spring-framework/pull/36965) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · C05.1

`InfinityF`, compilation fails → `java.lang.Float.POSITIVE_INFINITY`, compiles and returns positive infinite `Float`.

Use `Float.POSITIVE_INFINITY`.

No binding for `InfinityF` exists in the fixture. The wrapper constant is typed and signed.

Falsifier — The merge fails compilation, widens to `Double` or loses the sign.

Alternative implementation — The merge fails compilation, widens to `Double` or loses the sign.

Distinguishing public observation — Use `Float.POSITIVE_INFINITY`. `InfinityF`, compilation fails → `java.lang.Float.POSITIVE_INFINITY`, compiles and returns positive infinite `Float`.

Independent control — C05.3 — One half is exactly representable. The suffix determines boxing.

Independent control — C05.3

- **parent** · finite original JVM · matched. {"return": "expression=[InfinityF] compiled=false errors=[compiler.err.cant.resolve.location]"} [Evidence](runs/20261214-130541-spring-01-core-obser-c05-d78075a0/observations.json)
- **fix** · finite original JVM · matched. {"return": "expression=[java.lang.Float.POSITIVE_INFINITY] compiled=true type=java.lang.Float value=Infinity nan=false"} [Evidence](runs/20261214-130541-spring-01-core-obser-c05-d78075a0/observations.json)

### Variation · C05.2

`-InfinityF`, fails → `java.lang.Float.NEGATIVE_INFINITY`, compiles and returns negative infinite `Float`.

Change only the sign of the infinity.

Negation reverses infinity’s sign and preserves its precision.

Falsifier — Same sign as the intent or different type on the merge.

Alternative implementation — Same sign as the intent or different type on the merge.

Distinguishing public observation — Change only the sign of the infinity. `-InfinityF`, fails → `java.lang.Float.NEGATIVE_INFINITY`, compiles and returns negative infinite `Float`.

Independent control — C05.3 — One half is exactly representable. The suffix determines boxing.

Independent control — C05.3

- **parent** · finite original JVM · matched. {"return": "expression=[-InfinityF] compiled=false errors=[compiler.err.cant.resolve.location]"} [Evidence](runs/20261214-130541-spring-01-core-obser-c05-d78075a0/observations.json)
- **fix** · finite original JVM · matched. {"return": "expression=[java.lang.Float.NEGATIVE_INFINITY] compiled=true type=java.lang.Float value=-Infinity nan=false"} [Evidence](runs/20261214-130541-spring-01-core-obser-c05-d78075a0/observations.json)

### Control · C05.3

Both emit `0.5F`, compile and return `Float` equal to 0.5.

Use finite `0.5f`.

One half is exactly representable. The suffix determines boxing.

Falsifier — Either produces a different expression or boxed value.

Alternative implementation — Either produces a different expression or boxed value.

Distinguishing public observation — Use finite `0.5f`. Both emit `0.5F`, compile and return `Float` equal to 0.5.

Independent control — One half is exactly representable. The suffix determines boxing.

Independent control — C05.3

- **parent** · finite original JVM · matched. {"return": "expression=[0.5F] compiled=true type=java.lang.Float value=0.5 nan=false"} [Evidence](runs/20261214-130541-spring-01-core-obser-c05-d78075a0/observations.json)
- **fix** · finite original JVM · matched. {"return": "expression=[0.5F] compiled=true type=java.lang.Float value=0.5 nan=false"} [Evidence](runs/20261214-130541-spring-01-core-obser-c05-d78075a0/observations.json)

### Challenge · C05.4

Parent emits `(double) NaN` and `NaNF`, both fail. Merge emits `java.lang.Double.NaN` and `java.lang.Float.NaN`, both compile with respective wrapper and `isNaN` true.

In separate compilations use `Double.NaN`, then `Float.NaN`.

Check wrapper type before the corresponding `isNaN` predicate. NaN has no equal numeric counterpart.

Falsifier — Either merged expression compiles into a finite or wrong-precision result, or fails.

Alternative implementation — The generated token looks plausible but javac rejects it or the result boxes at a different precision.

Distinguishing public observation — Compile each expression in isolation as Object, then inspect the actual wrapper, sign and NaN predicate.

Independent control — C05.3 — One half is exactly representable. The suffix determines boxing.

Independent control — C05.3

- **parent** · finite original JVM · matched. {"return": "expression=[(double) NaN] compiled=false errors=[compiler.err.cant.resolve.location] / expression=[NaNF] compiled=false errors=[compiler.err.cant.resolve.location]"} [Evidence](runs/20261214-130541-spring-01-core-obser-c05-d78075a0/observations.json)
- **fix** · finite original JVM · matched. {"return": "expression=[java.lang.Double.NaN] compiled=true type=java.lang.Double value=NaN nan=true / expression=[java.lang.Float.NaN] compiled=true type=java.lang.Float value=NaN nan=true"} [Evidence](runs/20261214-130541-spring-01-core-obser-c05-d78075a0/observations.json)

## Preservation and coverage

Registered controls include C05.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 17.5 minutes after submission.

[`20261214-130541-spring-01-core-obser-c05-d78075a0` job specification](../../../../../jobs/2026/12/14/20261214-130541-spring-01-core-obser-c05-d78075a0.json)

[Execution record and original classpath](runs/20261214-130541-spring-01-core-obser-c05-d78075a0/execution.json)

Fresh in-memory Java compiler and isolated class loader for each expression. No earlier caller or verdict reused.

[Job states, qualified conclusions and reproduction details](review.json)
