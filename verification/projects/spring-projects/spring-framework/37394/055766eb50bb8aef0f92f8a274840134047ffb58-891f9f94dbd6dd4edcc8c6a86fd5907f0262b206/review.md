# Proof Workflow review

Remove a colliding key through the map’s live key set

## What this review found

**Left in place by the pull request — 2.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `q5` · Both are predicted to return true and expose B. A removal through the entry view that removes the corresponding mapping should leave k absent. Both revisions returned `A|true|B|null|B`. [Claim](#remaining-defect--q5) · [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-373-4380cc07/observations.json) · candidate [`RC-a2f5c8d342`](../../../../../review-candidates.md#rc-a2f5c8d342)
- `q6` · Both are predicted to return false and leave A visible, yet erase the hidden B from the second map. Removing an absent view element should leave its backing state intact. Both revisions returned `A|false|A|A|null`. [Claim](#remaining-defect--q6) · [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-373-4380cc07/observations.json) · candidate [`RC-b192ee17de`](../../../../../review-candidates.md#rc-b192ee17de)

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `055766eb50bb`.** The original JVM observation was `{"return": "A|true|B|null|B"}`.

**Landed revision `891f9f94dbd6`.** The original JVM observation was `{"return": "A|true|null|null|null"}`.

[Landed comparison](https://github.com/spring-projects/spring-framework/compare/055766eb50bb8aef0f92f8a274840134047ffb58...891f9f94dbd6dd4edcc8c6a86fd5907f0262b206) · [Submitted PR](https://github.com/spring-projects/spring-framework/pull/37394) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Both initially show A and return true from removal. Parent then shows B, with only the second map retaining k. Landed has no k in any map.

Compose (A, B) and remove k.

Map.keySet is backed by the map. Removal of the key removes its mapping.

Falsifier — A false removal flag, wrong initial value, or a surviving landed mapping.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-spring-framework-373-4380cc07/change-plan/receipts/0307be15ef189fa5afd0af6546b42d7cef2eb0daa4ffdef08252f8045c641886.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-spring-framework-373-4380cc07/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "A|true|B|null|B"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-373-4380cc07/observations.json)
- **fix** · finite original JVM · matched. {"return": "A|true|null|null|null"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-373-4380cc07/observations.json)

### Variation · q2

Both initially show B. Parent returns true and reveals A. Landed returns true and removes k from both.

Reverse only the order in which the two maps are passed to compositeMap.

The first map supplies the visible mapping at a collision.

Falsifier — Reversal picks A initially or removal exposes A on the landed code.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-spring-framework-373-4380cc07/change-plan/receipts/201ea1f89202b45b1e523559943283cb302ea974394aded706fd7f7d62a2fb7e.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-spring-framework-373-4380cc07/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "B|true|A|A|null"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-373-4380cc07/observations.json)
- **fix** · finite original JVM · matched. {"return": "B|true|null|null|null"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-373-4380cc07/observations.json)

### Control · q3

Both return false and keep k mapped to A, with B still hidden.

Remove absent key z using the same live view.

Neither backing set contains z.

Falsifier — A mutation to either backing map or a true return.

Independent control — Independent expected readback: Neither backing set contains z.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-spring-framework-373-4380cc07/change-plan/receipts/6fca59df2c4798bc91f0367ecc942e419a03d5b3edc3856b13f6655baeeb15b5.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-spring-framework-373-4380cc07/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "A|false|A|A|B"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-373-4380cc07/observations.json)
- **fix** · finite original JVM · matched. {"return": "A|false|A|A|B"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-373-4380cc07/observations.json)

### Challenge · q4

Parent returns [true,true] and finally lacks k. Landed returns [true,false] and finally lacks k.

On fresh maps, keep the original key view and remove k twice.

A live view must reflect the first removal when called again.

Falsifier — An incorrect second boolean or k still present after both removals.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-spring-framework-373-4380cc07/change-plan/receipts/b7336a366a22ebc27ccd104d8ef3196437c1610f3021b2cabf5f3efc847f0998.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-spring-framework-373-4380cc07/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "A|true|true|null|null|null"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-373-4380cc07/observations.json)
- **fix** · finite original JVM · matched. {"return": "A|true|false|null|null|null"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-373-4380cc07/observations.json)

### Remaining defect · q5

Both are predicted to return true and expose B. A removal through the entry view that removes the corresponding mapping should leave k absent.

Remove Map.entry(k,A) through m.entrySet() on the original colliding maps, then inspect m.get(k).

The two Map.Entry objects differ in value. Removing the visible entry by equality does not match the hidden one.

Falsifier — Landed also removes the differently valued hidden mapping.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-spring-framework-373-4380cc07/change-plan/receipts/499f1ea3f07656e0b8b5c494d9a17be99cb18d3c304048eaf6e42fccf26d6821.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-spring-framework-373-4380cc07/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "A|true|B|null|B"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-373-4380cc07/observations.json)
- **fix** · finite original JVM · matched. {"return": "A|true|B|null|B"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-373-4380cc07/observations.json)

### Remaining defect · q6

Both are predicted to return false and leave A visible, yet erase the hidden B from the second map. Removing an absent view element should leave its backing state intact.

Remove Map.entry(k,B) from the composite entry set while A hides it. Inspect the second backing map.

FilteredCollection.remove removes from its delegate before testing visibility.

Falsifier — The hidden B survives the failed removal on the landed revision.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-spring-framework-373-4380cc07/change-plan/receipts/1d4d3bb74e1055d8c2bf5de0e01f5ab6e65ed56d862a5ce8fdc1eda846a3eb07.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-spring-framework-373-4380cc07/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "A|false|A|A|null"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-373-4380cc07/observations.json)
- **fix** · finite original JVM · matched. {"return": "A|false|A|A|null"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-373-4380cc07/observations.json)

### Formal obligation · general

Remove a colliding key through the map’s live key set

All supported public inputs, configurations and operation histories at this entry.

The PR reports the hidden value becoming visible through keySet. The regression calls the package-private CompositeMap constructor. The public factory reaches that same implementation. Checking only the removal boolean misses the bug. The entry-view prediction remains open.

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
The first useful job result arrived 44.6 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-spring-framework-373-4380cc07](runs/20261201-142000-java-pr-project-dept-spring-framework-373-4380cc07/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-spring-framework-373-4380cc07` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-spring-framework-373-4380cc07.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-spring-framework-373-4380cc07/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
