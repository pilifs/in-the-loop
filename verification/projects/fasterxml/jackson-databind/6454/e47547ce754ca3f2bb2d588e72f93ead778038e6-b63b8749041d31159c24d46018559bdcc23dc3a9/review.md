# Proof Workflow review

Filtering the only member of a singleton container should leave an empty array when singleton unwrapping is enabled.

## What this review found

**Changed by the merge, and registered as a defect — 2.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `q5` · Before, predict the path identifies v and element index 0. After, predict failure while checking emptiness carries the property but loses index 0. The parent `e47547ce754c` returned `path=true,true`. The merge `b63b8749041d` returned `path=true,false`. [Claim](#remaining-defect--q5) · [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-databind-645-d3008538/observations.json) · candidate [`RC-356f6a84f3`](../../../../../review-candidates.md#rc-356f6a84f3)
- `q6` · Before, expect no complete value for v. After, predict v=[] instead of the scalar x. The parent `e47547ce754c` returned `read error`. The merge `b63b8749041d` returned `[START_OBJECT, a, 1, v, START_ARRAY, END_ARRAY, END_OBJECT]`. [Claim](#remaining-defect--q6) · [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-databind-645-d3008538/observations.json) · candidate [`RC-0f61cd03cb`](../../../../../review-candidates.md#rc-0f61cd03cb)

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `e47547ce754c`.** The original JVM returned `{"return": "read error"}`.

**Landed revision `b63b8749041d`.** The original JVM returned `{"return": "[START_OBJECT, a, 1, v, START_ARRAY, END_ARRAY, END_OBJECT]"}`.

[Landed comparison](https://github.com/FasterXML/jackson-databind/compare/e47547ce754ca3f2bb2d588e72f93ead778038e6...b63b8749041d31159c24d46018559bdcc23dc3a9) · [Submitted PR](https://github.com/fasterxml/jackson-databind/pull/6454) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Before, the issue reports a property name v with no value and the reader rejects the document. After, expect an object with numeric a=1 followed by v=[], closing object, then end of input.

Request property order [a,v].

Filtering removes all candidate values. The PR retains the container and the JSON grammar requires each emitted name to have one value.

Falsifier — The merge omits v, emits null, leaves malformed output or changes property order.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jackson-databind-645-d3008538/change-plan/receipts/85a742a452b3242e3c698b1540e7ff135dee32d06f8c71d223e3b1e3a8d31940.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jackson-databind-645-d3008538/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "read error"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-databind-645-d3008538/observations.json)
- **fix** · finite original JVM · matched. {"return": "[START_OBJECT, a, 1, v, START_ARRAY, END_ARRAY, END_OBJECT]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-databind-645-d3008538/observations.json)

### Variation · q2

Before, the issue reports a write error on the next property because v lacks a value. After, expect v=[], then numeric a=1, closing object and end of input.

Reverse only the requested property order to [v,a].

A complete empty array satisfies the outstanding value before the next name, whichever property runs first.

Falsifier — The write still fails after the merge or completes with a different sequence.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jackson-databind-645-d3008538/change-plan/receipts/b856e24e5566fcebd44fee875f5c7f4ff622cadf8701ef594f8e4553f31b49b7.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jackson-databind-645-d3008538/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "write error"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-databind-645-d3008538/observations.json)
- **fix** · finite original JVM · matched. {"return": "[START_OBJECT, v, START_ARRAY, END_ARRAY, a, 1, END_OBJECT]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-databind-645-d3008538/observations.json)

### Control · q3

Both serialize a=1 followed by v as the scalar string x.

Keep the first property order and set v to a singleton containing "x".

One retained element is eligible for singleton unwrapping.

Falsifier — The kept singleton is lost or unnecessarily wrapped.

Independent control — Independent expected readback: One retained element is eligible for singleton unwrapping.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jackson-databind-645-d3008538/change-plan/receipts/5e710348bf61abf383a6c089dd6bd3a62c2ff4ac164d1e187493d6fb86d8299a.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jackson-databind-645-d3008538/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[START_OBJECT, a, 1, v, x, END_OBJECT]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-databind-645-d3008538/observations.json)
- **fix** · finite original JVM · matched. {"return": "[START_OBJECT, a, 1, v, x, END_OBJECT]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-databind-645-d3008538/observations.json)

### Challenge · q4

Both serialize a=1 followed by an array v with sole element x.

Use v=["x",""] with the first property order, then parse the output independently.

Unwrapping is determined from an original singleton. A two-element input remains an array even when one value is filtered.

Falsifier — v becomes a scalar, both inputs survive, or input ends before the array/object closing tokens.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jackson-databind-645-d3008538/change-plan/receipts/2e3208275f9775de073246af256c654ed08d6e4c1fb0dd0313ab8429adfd706e.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jackson-databind-645-d3008538/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[START_OBJECT, a, 1, v, START_ARRAY, x, END_ARRAY, END_OBJECT]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-databind-645-d3008538/observations.json)
- **fix** · finite original JVM · matched. {"return": "[START_OBJECT, a, 1, v, START_ARRAY, x, END_ARRAY, END_OBJECT]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-databind-645-d3008538/observations.json)

### Remaining defect · q5

Before, predict the path identifies v and element index 0. After, predict failure while checking emptiness carries the property but loses index 0.

Replace the inclusion filter with a contentFilter whose equals("x") throws an identifiable exception. Give v one x, specify value inclusion ALWAYS and inspect the public mapping exception path.

Indexed container serialization ordinarily identifies the element causing a failure. The PR notes the new preliminary check propagates the filter error without the element-index wrapper.

Falsifier — The landed diagnostic still retains index 0 for this early failure, or the old path already lacks that index.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jackson-databind-645-d3008538/change-plan/receipts/10d31834cb9334842995e9836abc43a00e3d290b60e29ba9f8c242a4e0c5c14d.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jackson-databind-645-d3008538/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "path=true,true"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-databind-645-d3008538/observations.json)
- **fix** · finite original JVM · matched. {"return": "path=true,false"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-databind-645-d3008538/observations.json)

### Remaining defect · q6

Before, expect no complete value for v. After, predict v=[] instead of the scalar x.

Keep both flags and content NON_EMPTY. Serialize v declared Iterable<String>, backed by an Iterable whose iterator() always returns the same iterator initially holding just x. Make v the last property and keep property inclusion ALWAYS.

The retained element is the only value and passes the filter. hasSingleElement consumes it before the serializer obtains an iterator again; IterableSerializer documents this re-iteration assumption.

Falsifier — The merge writes exactly one scalar x and a complete object from this single-pass source.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jackson-databind-645-d3008538/change-plan/receipts/0b1720e160425252f2da33c68d1022cbc52a775e44cdab23fbd781f7667429ab.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jackson-databind-645-d3008538/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "read error"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-databind-645-d3008538/observations.json)
- **fix** · finite original JVM · matched. {"return": "[START_OBJECT, a, 1, v, START_ARRAY, END_ARRAY, END_OBJECT]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-databind-645-d3008538/observations.json)

### Formal obligation · general

Filtering the only member of a singleton container should leave an empty array when singleton unwrapping is enabled.

All supported inputs and caller histories at this public entry on the two pinned revisions.

Issue #6299 reports malformed output for v last and a generator exception for v first. JsonIncludeUnwrapSingle6299Test exercises multiple serializers. Success from the writer alone cannot establish the token shape. The failure-path prediction is distinct from filtering a valid value.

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
The first useful job result arrived 26.7 minutes after submission.

[Change-plan attempt 20261201-074000-java-pr-fast-follow-jackson-databind-645-d3008538](runs/20261201-074000-java-pr-fast-follow-jackson-databind-645-d3008538/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-jackson-databind-645-d3008538` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-jackson-databind-645-d3008538.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-jackson-databind-645-d3008538/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
