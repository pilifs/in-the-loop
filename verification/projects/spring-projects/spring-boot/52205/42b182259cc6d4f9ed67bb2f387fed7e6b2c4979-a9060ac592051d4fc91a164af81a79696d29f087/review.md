# Proof Workflow review

Spring Boot #52205 · Equivalent origin-tracked resources share a map entry

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `42b182259cc6`.** The original JVM observation was `{"return": "distinct=true a.equals(b)=false sameHash=true"}`.

**Landed revision `a9060ac59205`.** The original JVM observation was `{"return": "distinct=true a.equals(b)=true sameHash=true"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/42b182259cc6d4f9ed67bb2f387fed7e6b2c4979...a9060ac592051d4fc91a164af81a79696d29f087) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/52205) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · B07.1

False → true, with equal hashes on both.

Call `a.equals(b)` and compare hash codes.

The resource and origin are identical, so distinct wrappers describe the same value.

Falsifier — The merge still distinguishes equal pairs or gives them different hashes.

Alternative implementation — The merge still distinguishes equal pairs or gives them different hashes.

Distinguishing public observation — Call `a.equals(b)` and compare hash codes. False → true, with equal hashes on both.

Independent control — B07.3 — A different origin distinguishes otherwise identical resources.

Independent control — B07.3

- **parent** · finite original JVM · matched. {"return": "distinct=true a.equals(b)=false sameHash=true"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b07-53bc4c86/observations.json)
- **fix** · finite original JVM · matched. {"return": "distinct=true a.equals(b)=true sameHash=true"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b07-53bc4c86/observations.json)

### Variation · B07.2

False → true, matching the first direction on each revision.

Reverse only the equality call to `b.equals(a)`.

Equality must be symmetric.

Falsifier — The reverse call disagrees or stays false on the merge.

Alternative implementation — The reverse call disagrees or stays false on the merge.

Distinguishing public observation — Reverse only the equality call to `b.equals(a)`. False → true, matching the first direction on each revision.

Independent control — B07.3 — A different origin distinguishes otherwise identical resources.

Independent control — B07.3

- **parent** · finite original JVM · matched. {"return": "distinct=true b.equals(a)=false sameHash=true"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b07-53bc4c86/observations.json)
- **fix** · finite original JVM · matched. {"return": "distinct=true b.equals(a)=true sameHash=true"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b07-53bc4c86/observations.json)

### Control · B07.3

Both equality directions are false on both revisions.

Keep `r` but construct `b` with TWO.

A different origin distinguishes otherwise identical resources.

Falsifier — The merge ignores provenance.

Alternative implementation — The merge ignores provenance.

Distinguishing public observation — Keep `r` but construct `b` with TWO. Both equality directions are false on both revisions.

Independent control — A different origin distinguishes otherwise identical resources.

Independent control — B07.3

- **parent** · finite original JVM · matched. {"return": "distinct=true a.equals(b)=false b.equals(a)=false"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b07-53bc4c86/observations.json)
- **fix** · finite original JVM · matched. {"return": "distinct=true a.equals(b)=false b.equals(a)=false"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b07-53bc4c86/observations.json)

### Challenge · B07.4

Parent returns null on the second put, size 2 and `old` via `a`. Merge returns `old`, size 1 and `new` via `a`.

Insert `a` with value `old` into a `HashMap`. Put `b` with `new` and read back through `a`.

A map replaces the entry for an equal key. Equal hashes alone cannot force replacement.

Falsifier — Direct equality passes but replacement, cardinality or retrieval fails.

Alternative implementation — Two unequal keys can have the same hash. Both entries would survive the second put.

Distinguishing public observation — Check distinct wrappers, both equality directions and hashes. Read the prior value, cardinality and both lookups after replacing a map entry.

Independent control — B07.3 — A different origin distinguishes otherwise identical resources.

Independent control — B07.3

- **parent** · finite original JVM · matched. {"return": "distinct=true previous=null size=2 a=old b=new"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b07-53bc4c86/observations.json)
- **fix** · finite original JVM · matched. {"return": "distinct=true previous=old size=1 a=new b=new"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b07-53bc4c86/observations.json)

## Preservation and coverage

Registered controls include B07.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 26.6 minutes after submission.

[`20261214-201315-spring-03-boot-obser-b07-53bc4c86` job specification](../../../../../jobs/2026/12/14/20261214-201315-spring-03-boot-obser-b07-53bc4c86.json)

[Execution record and original classpath](runs/20261214-201315-spring-03-boot-obser-b07-53bc4c86/execution.json)

Fresh caller. The shared Spring Boot profile at 3aff3aa005fa supplied the conditional build settings. No earlier verdict was reused.

[Job states, qualified conclusions and reproduction details](review.json)
