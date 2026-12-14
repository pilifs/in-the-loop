# Proof Workflow review

Spring Boot #52991 · Changing exchange order preserves the newest records

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `a5a20ef7269b`.** The original JVM observation was `{"return": "[POST, GET] / [GET, DELETE]"}`.

**Landed revision `19fc0da6f849`.** The original JVM observation was `{"return": "[GET, POST] / [POST, DELETE]"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/a5a20ef7269b31a92eac23ff946ac61460006bb1...19fc0da6f84960233224b687af77b8e6fc2c49cd) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/52991) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · B09.1

Parent `[B,A]` then `[A,C]` → merge `[A,B]` then `[B,C]`.

Add A then B under default reverse order, call `setReverse(false)`, read, add C and read again.

Switching to chronological order places the oldest first and adding C evicts A.

Falsifier — The merge reorders only new entries or removes B.

Alternative implementation — The merge reorders only new entries or removes B.

Distinguishing public observation — Add A then B under default reverse order, call `setReverse(false)`, read, add C and read again. Parent `[B,A]` then `[A,C]` → merge `[A,B]` then `[B,C]`.

Independent control — B09.3 — The default order is newest first with the oldest evicted.

Independent control — B09.3

- **parent** · finite original JVM · matched. {"return": "[POST, GET] / [GET, DELETE]"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b09-c9ddccd5/observations.json)
- **fix** · finite original JVM · matched. {"return": "[GET, POST] / [POST, DELETE]"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b09-c9ddccd5/observations.json)

### Variation · B09.2

Parent `[A,B]` then `[B,C]` → merge `[B,A]` then `[A,C]`.

Reverse only the first two insertions to B then A.

Changing arrival order changes which identity is oldest. All timestamps are equal.

Falsifier — B survives the merged eviction or A and C are reversed.

Alternative implementation — B survives the merged eviction or A and C are reversed.

Distinguishing public observation — Reverse only the first two insertions to B then A. Parent `[A,B]` then `[B,C]` → merge `[B,A]` then `[A,C]`.

Independent control — B09.3 — The default order is newest first with the oldest evicted.

Independent control — B09.3

- **parent** · finite original JVM · matched. {"return": "[GET, POST] / [POST, DELETE]"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b09-c9ddccd5/observations.json)
- **fix** · finite original JVM · matched. {"return": "[POST, GET] / [GET, DELETE]"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b09-c9ddccd5/observations.json)

### Control · B09.3

Both give `[B,A]` then `[C,B]`.

Add A, B and C with no direction change. Read after B and after C.

The default order is newest first with the oldest evicted.

Falsifier — The unchanged direction reorders or retains A.

Alternative implementation — The unchanged direction reorders or retains A.

Distinguishing public observation — Add A, B and C with no direction change. Read after B and after C. Both give `[B,A]` then `[C,B]`.

Independent control — The default order is newest first with the oldest evicted.

Independent control — B09.3

- **parent** · finite original JVM · matched. {"return": "[POST, GET] / [DELETE, POST]"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b09-c9ddccd5/observations.json)
- **fix** · finite original JVM · matched. {"return": "[POST, GET] / [DELETE, POST]"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b09-c9ddccd5/observations.json)

### Challenge · B09.4

Parent `[A,C]` twice → merge `[C,B]` twice. The retained snapshot remains `[B,A]` on both.

Hold the `[B,A]` snapshot from before the switch in the intent history. After C, call `setReverse(true)` twice and read after each call.

Reapplying a setting is idempotent and an earlier list copy is independent of later writes.

Falsifier — A repeated setter reverses again, changes membership or rewrites the old snapshot.

Alternative implementation — Reversing on every setter would alter an already correct order. A live list would change the retained observation.

Distinguishing public observation — Read GET, POST and DELETE in repository order at capacity two. Check eviction, repeated setters and a retained snapshot with equal timestamps.

Independent control — B09.3 — The default order is newest first with the oldest evicted.

Independent control — B09.3

- **parent** · finite original JVM · matched. {"return": "before=[POST, GET] / switched=[POST, GET] / added=[GET, DELETE] / reversed=[GET, DELETE] / repeated=[GET, DELETE] / retained=[POST, GET]"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b09-c9ddccd5/observations.json)
- **fix** · finite original JVM · matched. {"return": "before=[POST, GET] / switched=[GET, POST] / added=[POST, DELETE] / reversed=[DELETE, POST] / repeated=[DELETE, POST] / retained=[POST, GET]"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b09-c9ddccd5/observations.json)

## Preservation and coverage

Registered controls include B09.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 26.9 minutes after submission.

[`20261214-201315-spring-03-boot-obser-b09-c9ddccd5` job specification](../../../../../jobs/2026/12/14/20261214-201315-spring-03-boot-obser-b09-c9ddccd5.json)

[Execution record and original classpath](runs/20261214-201315-spring-03-boot-obser-b09-c9ddccd5/execution.json)

Fresh caller. The shared Spring Boot profile at 3aff3aa005fa supplied the conditional build settings. No earlier verdict was reused.

[Job states, qualified conclusions and reproduction details](review.json)
