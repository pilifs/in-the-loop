# Proof Workflow review

Spring Data Elasticsearch #2859 · Find a field by value in a query cache

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Two distinct SimpleField keys with keyword type. All writes to descriptors precede insertion. Unequal-key hash collisions are unconstrained. Commons 3.3.0-20240516.231221-283 from setup. No server execution or later revision is covered.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |

[Pinned source and consumers](routing.json)

**Parent `7a8a9a15f12a`.** The original JVM observation was `{"return": "equals=false/false, equalHashIfEqual=n/a"}`.

**Landed revision `205d74b6dbdf`.** The original JVM observation was `{"return": "equals=true/true, equalHashIfEqual=true"}`.

[Landed comparison](https://github.com/spring-projects/spring-data-elasticsearch/compare/7a8a9a15f12a43ebf28a40f2ec389cb6350ad401...205d74b6dbdfc640c212d3421ef31bf47e278401) · [Submitted PR](https://github.com/spring-projects/spring-data-elasticsearch/pull/2859) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · D01.1

Both directions give false → both give true with equal hash codes.

Compare the two descriptors. Commons 3.3.0-20240516.231221-283 from setup.

The same name, type and object path select the same query field. Equal keys must share a hash.

Falsifier — Asymmetric comparison or a merged pair with different hashes or unequal fields.

Alternative implementation — Asymmetric comparison or a merged pair with different hashes or unequal fields.

Distinguishing public observation — Compare the two descriptors. Both directions give false → both give true with equal hash codes.

Independent control — D01.3 · Compare each object with itself, then with null. Java equality is reflexive and excludes null.

Independent control — D01.3

- **parent** · finite original JVM · matched. {"return": "equals=false/false, equalHashIfEqual=n/a"} [Evidence](runs/20261215-023957-spring-05-data-obser-d01-d3bef6c1/observations.json)
- **fix** · finite original JVM · matched. {"return": "equals=true/true, equalHashIfEqual=true"} [Evidence](runs/20261215-023957-spring-05-data-obser-d01-d3bef6c1/observations.json)

### Variation · D01.2

False both ways on both revisions.

Change only the second path to `editors`. Commons 3.3.0-20240516.231221-283 from setup.

Two nested objects may have identically named properties.

Falsifier — An equality result that ignores the enclosing path.

Alternative implementation — An equality result that ignores the enclosing path.

Distinguishing public observation — Change only the second path to `editors`. False both ways on both revisions.

Independent control — D01.3 · Compare each object with itself, then with null. Java equality is reflexive and excludes null.

Independent control — D01.3

- **parent** · finite original JVM · matched. {"return": "equals=false/false, equalHashIfEqual=n/a"} [Evidence](runs/20261215-023957-spring-05-data-obser-d01-d3bef6c1/observations.json)
- **fix** · finite original JVM · matched. {"return": "equals=false/false, equalHashIfEqual=n/a"} [Evidence](runs/20261215-023957-spring-05-data-obser-d01-d3bef6c1/observations.json)

### Control · D01.3

Each returns true, then false on both.

Compare each object with itself, then with null. Commons 3.3.0-20240516.231221-283 from setup.

Java equality is reflexive and excludes null.

Falsifier — Either check returns the opposite boolean.

Alternative implementation — Either check returns the opposite boolean.

Distinguishing public observation — Compare each object with itself, then with null. Each returns true, then false on both.

Independent control — D01.3 · Compare each object with itself, then with null. Java equality is reflexive and excludes null.

Independent control — D01.3

- **parent** · finite original JVM · matched. {"return": "true/false, true/false"} [Evidence](runs/20261215-023957-spring-05-data-obser-d01-d3bef6c1/observations.json)
- **fix** · finite original JVM · matched. {"return": "true/false, true/false"} [Evidence](runs/20261215-023957-spring-05-data-obser-d01-d3bef6c1/observations.json)

### Challenge · D01.4

Parent reads null, then size 2 and value 7. Merge reads 7, then size 1 and value 9.

Put `(first,7)` in the map. Get with the second instance, put `(second,9)`, then read size and the value under the first. Commons 3.3.0-20240516.231221-283 from setup.

A second write through an equivalent key replaces the existing value.

Falsifier — Equality succeeds but the lookup misses or the second insertion grows the merged map.

Alternative implementation — Equality succeeds but the lookup misses or the second insertion grows the merged map.

Distinguishing public observation — Put `(first,7)` in the map. Get with the second instance, put `(second,9)`, then read size and the value under the first. Parent reads null, then size 2 and value 7. Merge reads 7, then size 1 and value 9.

Independent control — D01.3 · Compare each object with itself, then with null. Java equality is reflexive and excludes null.

Independent control — D01.3

- **parent** · finite original JVM · matched. {"return": "equals=false/false, equalHashIfEqual=n/a, get=null, size=2, first=7"} [Evidence](runs/20261215-023957-spring-05-data-obser-d01-d3bef6c1/observations.json)
- **fix** · finite original JVM · matched. {"return": "equals=true/true, equalHashIfEqual=true, get=7, size=1, first=9"} [Evidence](runs/20261215-023957-spring-05-data-obser-d01-d3bef6c1/observations.json)

### Formal obligation · D01.law

Two new keyword fields named name must compare symmetrically, be equal exactly for matching paths and share a hash whenever equal.

Choice 0 selects authors twice and 1 selects authors and editors. Expect [false,true] on the parent and [true,true] on the landing. Strict native check at unwind 32 and maximum array length 96. Commons 3.3.0-20240516.231221-283 from setup.

Value keys describe one indexed field by name, type and enclosing path. A caller can query in either direction.

Falsifier — Any admitted selector returning false refutes the property on that revision.

Alternative implementation — Different objects are always unequal, even on a shared path.

Distinguishing public observation — Choice 0 selects authors twice and 1 selects authors and editors. Expect [false,true] on the parent and [true,true] on the landing.

Independent control — D01.3 · Java equality is reflexive and excludes null.

Independent control — D01.3

- **parent** · finite original JVM · refuted by original JVM. 2 direct predicate readbacks. Violating input(s) 0. The strict checker remains open at `qualify the checker candidate violation independently`. [Evidence](runs/20261215-023957-spring-05-data-obser-d01-d3bef6c1/native-parent.json)
- **fix** · finite original JVM · matched on every replayed input. 2 direct predicate readbacks. The strict checker remains open at `qualify the checker candidate verified independently`. [Evidence](runs/20261215-023957-spring-05-data-obser-d01-d3bef6c1/native-fix.json)

## Preservation and coverage

Registered controls include D01.3.

The finite observations recorded 0 unexpected differences.

Direct JVM counterexamples refuted the proposed property D01.law.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 35.0 minutes after submission.

[`20261215-023957-spring-05-data-obser-d01-d3bef6c1` job specification](../../../../../jobs/2026/12/15/20261215-023957-spring-05-data-obser-d01-d3bef6c1.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261215-023957-spring-05-data-obser-d01-d3bef6c1/fresh-builds.json)

- fix spring-data-elasticsearch-5.3.0-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent spring-data-elasticsearch-5.3.0-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.

[Execution record and original classpath](runs/20261215-023957-spring-05-data-obser-d01-d3bef6c1/execution.json)

Fresh caller inputs. No prior comparison or result reused. Setup from verification/setups/spring-05-data at 7c86cd3e.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
