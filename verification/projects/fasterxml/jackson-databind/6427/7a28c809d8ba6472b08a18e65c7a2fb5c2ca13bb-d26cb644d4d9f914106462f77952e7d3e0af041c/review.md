# Proof Workflow review

A delegating varargs creator should receive the deserialized array as its fixed argument with element boundaries intact.

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `7a28c809d8ba`.** The original JVM returned `{"return": "1,String=a,Integer=1"}`.

**Landed revision `d26cb644d4d9`.** The original JVM returned `{"return": "2,String=a,Integer=1"}`.

[Landed comparison](https://github.com/FasterXML/jackson-databind/compare/7a28c809d8ba6472b08a18e65c7a2fb5c2ca13bb...d26cb644d4d9f914106462f77952e7d3e0af041c) · [Submitted PR](https://github.com/fasterxml/jackson-databind/pull/6427) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Before, expect one argument whose value is an array containing string "a" then integer 1. After, expect two arguments, the string followed by the integer.

Read `["a",1]` as the class above.

Java varargs can receive an existing array as a single fixed-arity argument. Its length and indexed elements identify whether another array was wrapped around it.

Falsifier — The landed field has length one, contains a nested array, or changes a type, value or position.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jackson-databind-642-222119e2/change-plan/receipts/7dc9d043caaa5f350e388e82a74f2ba8a37dc14bb20d703fd27a958c2c34ed64.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jackson-databind-642-222119e2/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "1,String=a,Integer=1"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-databind-642-222119e2/observations.json)
- **fix** · finite original JVM · matched. {"return": "2,String=a,Integer=1"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-databind-642-222119e2/observations.json)

### Variation · q2

Before, expect the same extra layer with integer then string inside. After, the two top-level arguments must be integer 1 then string "a".

Reverse only the JSON element order to `[1,"a"]`.

A JSON array preserves positions even when the constructor uses varargs.

Falsifier — Either revision normalizes the order, or only one landed ordering has the right depth.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jackson-databind-642-222119e2/change-plan/receipts/f3cd6d85cf0bf1311b07d9891ce963ef346ff2a925c7f93f9c26e5d408310a0f.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jackson-databind-642-222119e2/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "1,Integer=1,String=a"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-databind-642-222119e2/observations.json)
- **fix** · finite original JVM · matched. {"return": "2,Integer=1,String=a"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-databind-642-222119e2/observations.json)

### Control · q3

Both return id 7 and exactly the sequence ["a","b"].

Use a properties-based creator with two named parameters, integer id and trailing string varargs; read `{"id":7,"args":["a","b"]}`.

Property names identify the two constructor arguments and the JSON array gives the second argument its order.

Falsifier — An exception, lost id or nested/reordered strings on either pin.

Independent control — Independent expected readback: Property names identify the two constructor arguments and the JSON array gives the second argument its order.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jackson-databind-642-222119e2/change-plan/receipts/a273ca48ee0d167b509a833d613dadf4d3aef363686ad509c2612b8ff2cb702a.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jackson-databind-642-222119e2/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "7,[a, b]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-databind-642-222119e2/observations.json)
- **fix** · finite original JVM · matched. {"return": "7,[a, b]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-databind-642-222119e2/observations.json)

### Challenge · q4

Before, expect a mapping failure adapting the array to a single String. After, the factory receives a non-null zero-length array.

Keep the delegating mode, use an annotated public static factory accepting `String...`, and read `[]`. Inspect the array supplied to the factory.

A typed delegate both exposes an erroneous cast and distinguishes no elements from one null element.

Falsifier — The old factory receives an empty array or the landed one fails or receives a different shape.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jackson-databind-642-222119e2/change-plan/receipts/3d3b85fb6870f834fc653d8249b93ad4bf3a967a7112b548b186f81f4d27919a.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jackson-databind-642-222119e2/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "mapping failure"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-databind-642-222119e2/observations.json)
- **fix** · finite original JVM · matched. {"return": "length=0"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-databind-642-222119e2/observations.json)

### Formal obligation · general

A delegating varargs creator should receive the deserialized array as its fixed argument with element boundaries intact.

All supported inputs and caller histories at this public entry on the two pinned revisions.

The PR reports both the typed failure and the silent Object-array nesting. `DelegatingVarargsCreator6426Test` covers delegating constructors, factories and unaffected multi-argument paths. Merely obtaining a non-null instance misses an extra array level. The predictions use the arguments retained by the created object.

Falsifier — One in-domain caller history that contradicts the public contract.

Independent control — q3

- **parent** · open · open. The registered finite histories do not exhaust the public input and startup domain.
- **fix** · open · open. The registered finite histories do not exhaust the public input and startup domain.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 26.5 minutes after submission.

[Change-plan attempt 20261201-074000-java-pr-fast-follow-jackson-databind-642-222119e2](runs/20261201-074000-java-pr-fast-follow-jackson-databind-642-222119e2/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-jackson-databind-642-222119e2` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-jackson-databind-642-222119e2.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-jackson-databind-642-222119e2/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
