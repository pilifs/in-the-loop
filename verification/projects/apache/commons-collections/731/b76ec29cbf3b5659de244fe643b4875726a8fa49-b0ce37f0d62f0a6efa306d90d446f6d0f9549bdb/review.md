# Proof Workflow review

Check ordered bulk insertion with a null value transformer, value-hook dispatch, nested decorators, and the two regressions in the attached test JAR.

**Primary intent — covered.** The caller histories cover one seeded list-backed map, the registered input orders, the two field settings and one decorator stack. General behavior for other maps, iterables and transformers remains open. The archive checks cover the three named zero-argument methods.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| published-test-tooling | artifact-check |

[Pinned source and consumers](routing.json)

**Parent `b76ec29cbf3b`.** The original JVM observation was `{"return": "java.lang.NullPointerException / [seed] / [seed] / 1"}`.

**Landed revision `b0ce37f0d62f`.** The original JVM observation was `{"return": "true / [seed,a,a,b] / [seed,a,a,b] / 4"}`.

[Landed comparison](https://github.com/apache/commons-collections/compare/b76ec29cbf3b5659de244fe643b4875726a8fa49...b0ce37f0d62f0a6efa306d90d446f6d0f9549bdb) · [Submitted PR](https://github.com/apache/commons-collections/pull/731) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

NPE, [seed] → true, [seed,a,a,b].

Bulk insert [a,a,b] with both transformers null.

The factory defines null as identity. Appending those three strings to the seeded list gives four entries.

Falsifier — A parent write or normal return, a landed exception or false return, or either readback with different contents or size.

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "java.lang.NullPointerException / [seed] / [seed] / 1"} [Evidence](runs/20261203-224012-pr-commons-collect-7-review-389b922a/observations.json)
- **fix** · finite original JVM · matched. {"return": "true / [seed,a,a,b] / [seed,a,a,b] / 4"} [Evidence](runs/20261203-224012-pr-commons-collect-7-review-389b922a/observations.json)

### Variation · q2

NPE, [seed] → true, [seed,b,a,a].

Reverse only the order of the three input values to [b,a,a]. Keep the seed, key, null transformers, list implementation, call and readbacks fixed.

The existing prefix stays first. Each subsequent list position comes from the corresponding input position.

Falsifier — Parent mutation, a different outcome on either side, or the landing returning Q1’s order after reversal.

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "java.lang.NullPointerException / [seed] / [seed] / 1"} [Evidence](runs/20261203-224012-pr-commons-collect-7-review-389b922a/observations.json)
- **fix** · finite original JVM · matched. {"return": "true / [seed,b,a,a] / [seed,b,a,a] / 4"} [Evidence](runs/20261203-224012-pr-commons-collect-7-review-389b922a/observations.json)

### Control · q3

Both revisions return [true,true,true] and leave [seed,a,a,b].

On the ordinary null-transformer wrapper use the three scalar puts for [a,a,b].

Each insertion increases the backing list size by one, even when the key and value repeat.

Falsifier — An exception, any false return, a missing duplicate or a mismatch in the retained list, decorator readback or total size.

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "[true,true,true] / [seed,a,a,b] / [seed,a,a,b] / 4"} [Evidence](runs/20261203-224012-pr-commons-collect-7-review-389b922a/observations.json)
- **fix** · finite original JVM · matched. {"return": "[true,true,true] / [seed,a,a,b] / [seed,a,a,b] / 4"} [Evidence](runs/20261203-224012-pr-commons-collect-7-review-389b922a/observations.json)

### Challenge · q4

Parent bulk gives NPE and [seed] with null, then true and [seed,field/a,field/b] with the configured field. Landed bulk gives true and [seed,hook/a,hook/b] in both cases. Both scalar puts return true and store [seed,hook/a,hook/b] in each comparison on both pins.

Subclass TransformedMultiValuedMap<String,String> using its protected constructor. Override transformValue(v) to return "hook/"+v. Bulk insert [a,b] on two fresh instances. Keep the key transformer null. First pass a null value transformer to super, then a transformer returning "field/"+v. Run the scalar comparison for each.

The override ignores the field. Scalar dispatch and the two distinct prefixes independently identify which conversion actually ran.

Falsifier — A field prefix, raw value or exception on the landing, either scalar comparison losing the hook, or a different parent result.

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "java.lang.NullPointerException / [seed] / [seed] / 1 || true / [seed,field/a,field/b] / [seed,field/a,field/b] / 3 || [true,true] / [seed,hook/a,hook/b] / [seed,hook/a,hook/b] / 3 || [true,true] / [seed,hook/a,hook/b] / [seed,hook/a,hook/b] / 3"} [Evidence](runs/20261203-224012-pr-commons-collect-7-review-389b922a/observations.json)
- **fix** · finite original JVM · matched. {"return": "true / [seed,hook/a,hook/b] / [seed,hook/a,hook/b] / 3 || true / [seed,hook/a,hook/b] / [seed,hook/a,hook/b] / 3 || [true,true] / [seed,hook/a,hook/b] / [seed,hook/a,hook/b] / 3 || [true,true] / [seed,hook/a,hook/b] / [seed,hook/a,hook/b] / 3"} [Evidence](runs/20261203-224012-pr-commons-collect-7-review-389b922a/observations.json)

### Remaining defect · q5

Parent bulk gives NPE and [seed]. Landed bulk is predicted to return true and store [seed,a,b]. The two scalar puts both return true and store [seed,inner/a,inner/b] on both pins.

Use transformingMap(base, null, v -> "inner/"+v) for the inner decorator and transformingMap(inner, null, null) for the outer decorator. Insert [a,b] through the outer decorator. Compare bulk and scalar on fresh copies of the same stack.

The inner decorator promises conversion of additions. Scalar insertion through both wrappers supplies a public oracle. The landed bulk path adds to the inner map’s get view, which can bypass its insertion method.

Falsifier — If landed bulk stores both prefixed values like the scalar calls, the predicted defect is refuted. A different return, exception, list or scalar baseline also contradicts the stated witness.

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "java.lang.NullPointerException / [seed] / [seed] / 1 || [true,true] / [seed,inner/a,inner/b] / [seed,inner/a,inner/b] / 3"} [Evidence](runs/20261203-224012-pr-commons-collect-7-review-389b922a/observations.json)
- **fix** · finite original JVM · matched. {"return": "true / [seed,a,b] / [seed,a,b] / 3 || [true,true] / [seed,inner/a,inner/b] / [seed,inner/a,inner/b] / 3"} [Evidence](runs/20261203-224012-pr-commons-collect-7-review-389b922a/observations.json)

### Intent · q6

Parent [absent,absent] → landing [test,test].

In the attached test JAR, look up testPutAllIterableWithNullTransformers and then testPutAllIterableAppliesTransformValueOverride on TransformedMultiValuedMapTest.

The two zero-argument Jupiter regressions were added in the landing. The unchanged POM binds test-jar. A consumer inspects the class that was actually packaged.

Falsifier — A method already present on the parent, or a missing or unannotated method on the landing.

Independent control — q7

- **parent** · finite original JVM · matched. {"return": "[absent,absent]"} [Evidence](runs/20261203-224012-pr-commons-collect-7-review-389b922a/observations.json)
- **fix** · finite original JVM · matched. {"return": "[test,test]"} [Evidence](runs/20261203-224012-pr-commons-collect-7-review-389b922a/observations.json)

### Control · q7

test on both revisions.

In each attached JAR independently look up testKeyTransformedMap on that same class.

Both source blobs declare this pre-existing zero-argument Jupiter test. It checks the consumer’s ability to read the correct class and annotation.

Falsifier — A verified original JAR lacks the class entry, or its class lacks the control method or annotation.

Independent control — q7

- **parent** · finite original JVM · matched. {"return": "test"} [Evidence](runs/20261203-224012-pr-commons-collect-7-review-389b922a/observations.json)
- **fix** · finite original JVM · matched. {"return": "test"} [Evidence](runs/20261203-224012-pr-commons-collect-7-review-389b922a/observations.json)

## Preservation and coverage

Registered controls include q3, q7.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 741.8 minutes after submission.

[First failed operation](runs/20261203-224012-pr-commons-collect-7-review-389b922a/first-stop.json)

[`20261203-224012-pr-commons-collect-7-review-389b922a` job specification](../../../../../jobs/2026/12/03/20261203-224012-pr-commons-collect-7-review-389b922a.json)

[Execution record and original classpath](runs/20261203-224012-pr-commons-collect-7-review-389b922a/execution.json)

The caller reuses the retained-collection readback from Example 539 and the reversed input order from Commons Collections #696. The provenance, revisions and reusable change-plan code are listed in the [evidence notes](evidence-notes.md).

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
