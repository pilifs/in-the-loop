# Proof Workflow review

Spring Data Elasticsearch #2859 · Find a field by value in a query cache on the complete registered selector domain

## Receipt qualification

Qualifier `first-attempt-evidence/v1`.

**D01.law** · Two new keyword fields named name must compare symmetrically, be equal exactly for matching paths and share a hash whenever equal.

Compare with an independent public observation at every selector. Run false after the same call, under the same guard and bounds. Require a concrete admitted witness.

- Parent — All 2 selectors observed. Property false at 0. Packaged checker grade `not requested`. Native checker grade `original JVM refutation`.
- Fix — All 2 selectors observed. Property held for every selector. Packaged checker grade `not requested`. Native checker grade `qualified bounded proof`.

Remaining scope — Only the enumerated choices and this pinned JVM are covered. No other names, path lengths, cluster calls or application deployments were tested.

Every registered selector was observed on this deployment. Further checker time would address a stronger question about other inputs, environments or schedules.

[Collector for 20261215-032603-spring-05-data-contr-d01-5b700b85](runs/20261215-032603-spring-05-data-contr-d01-5b700b85/collector.json)

[Previous assessment](../../review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** New controls on the original selector domain. The first native receipts remain in the original review. No other inputs or schedules were inferred.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |

[Pinned source and consumers](routing.json)

**Parent `7a8a9a15f12a`.** All 2 registered selectors were observed. The property was false at 0.

**Landed revision `205d74b6dbdf`.** All 2 registered selectors were observed. The property held at each selector.

[Landed comparison](https://github.com/spring-projects/spring-data-elasticsearch/compare/7a8a9a15f12a43ebf28a40f2ec389cb6350ad401...205d74b6dbdfc640c212d3421ef31bf47e278401) · [Submitted PR](https://github.com/spring-projects/spring-data-elasticsearch/pull/2859) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · D01.law

Two new keyword fields named name must compare symmetrically, be equal exactly for matching paths and share a hash whenever equal.

Choice 0 selects authors twice and 1 selects authors and editors. Expect [false,true] on the parent and [true,true] on the landing. Strict native check at unwind 32 and maximum array length 96. Commons 3.3.0-20240516.231221-283 from setup.

Value keys describe one indexed field by name, type and enclosing path. A caller can query in either direction. Compare with an independent public observation at every selector. Run false after the same call, under the same guard and bounds. Require a concrete admitted witness.

Falsifier — Any admitted selector returning false refutes the property on that revision.

Alternative implementation — Different objects are always unequal, even on a shared path.

Distinguishing public observation — Choice 0 selects authors twice and 1 selects authors and editors. Expect [false,true] on the parent and [true,true] on the landing.

Independent control — D01.3 · Java equality is reflexive and excludes null.

Independent control — D01.3

- **parent** · finite-selector/v1 · matched. [Evidence](runs/20261215-032603-spring-05-data-contr-d01-5b700b85/collector.json)
- **fix** · finite-selector/v1 · matched. [Evidence](runs/20261215-032603-spring-05-data-contr-d01-5b700b85/collector.json)

### Control · D01.3

For each selector also retrieve a fresh descriptor from a real map. Self lookup must succeed, self equality must hold and comparison with null must fail.

Choice 0 selects authors twice and 1 selects authors and editors. Expect [false,true] on the parent and [true,true] on the landing. Strict native check at unwind 32 and maximum array length 96. Commons 3.3.0-20240516.231221-283 from setup.

The separate Java driver requires agreement with a distinct public call at each selector and retains the original control.

Falsifier — A missing selector, an unexpected exception or disagreement with the public control.

Independent control — D01.3

- **parent** · original observation control · matched. [Evidence](runs/20261215-032603-spring-05-data-contr-d01-5b700b85/collector.json)
- **fix** · original observation control · matched. [Evidence](runs/20261215-032603-spring-05-data-contr-d01-5b700b85/collector.json)

## Preservation and coverage

Registered controls include D01.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

The control job recompiled the original predicate from a24b4abf16cb, checked the complete class inventory and supplied a second oracle. Registered in 66f4ffbe372a.

[Job states, qualified conclusions and reproduction details](review.json)
