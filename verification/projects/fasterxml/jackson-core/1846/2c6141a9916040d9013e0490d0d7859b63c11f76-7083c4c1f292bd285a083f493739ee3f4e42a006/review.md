# Proof Workflow review

A filtering parser retaining non-null path elements should expose each included scalar under its correct property name.

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `2c6141a99160`.** The original JVM returned `{"return": "[START_OBJECT, 2, END_OBJECT, EOF]"}`.

**Landed revision `7083c4c1f292`.** The original JVM returned `{"return": "[START_OBJECT, b, 2, END_OBJECT, EOF]"}`.

[Landed comparison](https://github.com/FasterXML/jackson-core/compare/2c6141a9916040d9013e0490d0d7859b63c11f76...7083c4c1f292bd285a083f493739ee3f4e42a006) · [Submitted PR](https://github.com/fasterxml/jackson-core/pull/1846) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent yields `[START_OBJECT, VALUE_NUMBER_INT(2), END_OBJECT]` then EOF. Merge yields `[START_OBJECT, PROPERTY_NAME(b), VALUE_NUMBER_INT(2), END_OBJECT]` then EOF.

Read `{"a":1,"b":2}`.

JSON requires a name for each object value. Filtering out `a` leaves exactly the `b` member.

Falsifier — The parent already emits `b`, or the merge loses or reorders any surviving token.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jackson-core-1846-2a6cfa23/change-plan/receipts/94dbce56bcbb18db26f0d875d48d825646c3f8254270196eb3863bd2bb9dd496.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jackson-core-1846-2a6cfa23/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[START_OBJECT, 2, END_OBJECT, EOF]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-core-1846-2a6cfa23/observations.json)
- **fix** · finite original JVM · matched. {"return": "[START_OBJECT, b, 2, END_OBJECT, EOF]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-core-1846-2a6cfa23/observations.json)

### Variation · q2

Both emit `[START_OBJECT, PROPERTY_NAME(b), VALUE_NUMBER_INT(2), END_OBJECT]` then EOF.

Reverse only input member order to `{"b":2,"a":1}`.

A first matching property uses the main token path on both pins. The projected object is the same.

Falsifier — Either stream contains `a`, omits `b`, or changes its position relative to `2`.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jackson-core-1846-2a6cfa23/change-plan/receipts/d8d775c2cb91f9905d9a85452c009229cc0b3bf4b90783f0dbe0866b946ec011.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jackson-core-1846-2a6cfa23/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[START_OBJECT, b, 2, END_OBJECT, EOF]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-core-1846-2a6cfa23/observations.json)
- **fix** · finite original JVM · matched. {"return": "[START_OBJECT, b, 2, END_OBJECT, EOF]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-core-1846-2a6cfa23/observations.json)

### Control · q3

Both produce the same four-token, named `b` projection and EOF.

For the original object use `INCLUDE_ALL_AND_PATH`.

This inclusion policy already preserves the path to a fully included value.

Falsifier — The parent or merge yields a bare integer.

Independent control — Independent expected readback: This inclusion policy already preserves the path to a fully included value.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jackson-core-1846-2a6cfa23/change-plan/receipts/32de14f0bc34fd9620fdf4ec1cfbd9eae6e06e344be7e9d0cd3bd0cb370fe0e8.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jackson-core-1846-2a6cfa23/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[START_OBJECT, b, 2, END_OBJECT, EOF]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-core-1846-2a6cfa23/observations.json)
- **fix** · finite original JVM · matched. {"return": "[START_OBJECT, b, 2, END_OBJECT, EOF]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-core-1846-2a6cfa23/observations.json)

### Challenge · q4

Parent fails when asked to write `2` into the open object before a name. Merge closes successfully and reparses as one `b` property with integer `2`.

Copy the original-order filtered events in order to a real in-memory JSON generator and parse the output again.

An independent JSON writer enforces object structure, and the reader checks the retained property’s value.

Falsifier — A valid parent result or an unwritable or differently populated merged object.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jackson-core-1846-2a6cfa23/change-plan/receipts/10063fa1cb8033c83e4c74074268fcb5a3df2ae2464fd1f8091e561245cb48da.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jackson-core-1846-2a6cfa23/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "writer rejected"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-core-1846-2a6cfa23/observations.json)
- **fix** · finite original JVM · matched. {"return": "[START_OBJECT, b, 2, END_OBJECT, EOF]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-core-1846-2a6cfa23/observations.json)

### Formal obligation · general

A filtering parser retaining non-null path elements should expose each included scalar under its correct property name.

All supported inputs and caller histories at this public entry on the two pinned revisions.

The PR attributes the missing property name to the secondary token loop after an excluded sibling. `BasicParserFilteringTest` checks the exact merge tokens and a parser-to-writer copy. Comparing returned scalar values alone would accept the malformed parent stream.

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
The first useful job result arrived 26.3 minutes after submission.

[Change-plan attempt 20261201-074000-java-pr-fast-follow-jackson-core-1846-2a6cfa23](runs/20261201-074000-java-pr-fast-follow-jackson-core-1846-2a6cfa23/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-jackson-core-1846-2a6cfa23` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-jackson-core-1846-2a6cfa23.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-jackson-core-1846-2a6cfa23/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
