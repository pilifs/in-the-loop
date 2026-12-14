# Proof Workflow review

Spring Boot #52282 · Copies and views retain default MIME mappings

## What this review found

**Changed by the merge, and registered as a defect — 1.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `B08.5` · The lazy owner changes from text/html to text/x-demo. Expect the view to return null then text/x-demo on the parent, and text/html twice on the landing. Under live view semantics each revision misses one read. The parent `6e3602f4a3d2` returned `view=null -> text/x-demo / owner=text/html -> text/x-demo / previous=text/html original=text/html`. The merge `aaca41eb4262` returned `view=text/html -> text/html / owner=text/html -> text/x-demo / previous=text/html original=text/html`. [Claim](#remaining-defect--b085) · [Evidence](runs/20261214-201315-spring-03-boot-obser-b08-74f8a1b1/observations.json) · candidate [`RC-7fec332c3a`](../../../../../review-candidates.md#rc-7fec332c3a)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

## Maintainer input

- Should unmodifiableMappings(lazyCopy(DEFAULT)) reflect the lazy owner’s first write, or is it intended to keep the mappings visible at construction? This decides whether the second HTML lookup in B08.5 is a defect.

**Parent `6e3602f4a3d2`.** The original JVM observation was `{"return": "html=null copySize=0 sourceSize=1021 equal=false copyMatchesTable=false sourceMatchesTable=true"}`.

**Landed revision `aaca41eb4262`.** The original JVM observation was `{"return": "html=text/html copySize=1021 sourceSize=1021 equal=true copyMatchesTable=true sourceMatchesTable=true"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/6e3602f4a3d208d15e48e250d28653c85d324d76...aaca41eb4262b0570d610d97e30857fb3cb17089) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/52282) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · B08.1

Null, empty copy, false → `text/html`, same nonzero size as `d`, true.

Read the copy and evaluate `d.equals(c)`.

A copy starts with the source entries. The packaged table contains the HTML mapping.

Falsifier — The merge copies only common extensions, loses HTML or compares unequal.

Alternative implementation — The merge copies only common extensions, loses HTML or compares unequal.

Distinguishing public observation — Read the copy and evaluate `d.equals(c)`. Null, empty copy, false → `text/html`, same nonzero size as `d`, true.

Independent control — B08.3 — An eager mapping already exposes its only entry to the copy operation.

Independent control — B08.3

- **parent** · finite original JVM · matched. {"return": "html=null copySize=0 sourceSize=1021 equal=false copyMatchesTable=false sourceMatchesTable=true"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b08-74f8a1b1/observations.json)
- **fix** · finite original JVM · matched. {"return": "html=text/html copySize=1021 sourceSize=1021 equal=true copyMatchesTable=true sourceMatchesTable=true"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b08-74f8a1b1/observations.json)

### Variation · B08.2

Parent still has the empty copy but reports true. Merge has the complete copy and reports true. Only the merge is symmetric.

Reverse only the comparison to `c.equals(d)`, retaining the same lookups.

A single successful direction can mask a comparison against empty storage.

Falsifier — The merge is asymmetric, or equality succeeds with a missing entry.

Alternative implementation — The merge is asymmetric, or equality succeeds with a missing entry.

Distinguishing public observation — Reverse only the comparison to `c.equals(d)`, retaining the same lookups. Parent still has the empty copy but reports true. Merge has the complete copy and reports true. Only the merge is symmetric.

Independent control — B08.3 — An eager mapping already exposes its only entry to the copy operation.

Independent control — B08.3

- **parent** · finite original JVM · matched. {"return": "html=null copySize=0 sourceSize=1021 equal=true copyMatchesTable=false sourceMatchesTable=true"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b08-74f8a1b1/observations.json)
- **fix** · finite original JVM · matched. {"return": "html=text/html copySize=1021 sourceSize=1021 equal=true copyMatchesTable=true sourceMatchesTable=true"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b08-74f8a1b1/observations.json)

### Control · B08.3

Both copies have size 1 and return `text/html`. Both equality directions are true.

Replace `d` with `new MimeMappings(Map.of("html", "text/html"))`.

An eager mapping already exposes its only entry to the copy operation.

Falsifier — An eager copy loses the mapping or equality.

Alternative implementation — An eager copy loses the mapping or equality.

Distinguishing public observation — Replace `d` with `new MimeMappings(Map.of("html", "text/html"))`. Both copies have size 1 and return `text/html`. Both equality directions are true.

Independent control — An eager mapping already exposes its only entry to the copy operation.

Independent control — B08.3

- **parent** · finite original JVM · matched. {"return": "html=text/html copySize=1 sourceSize=1 forward=true reverse=true"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b08-74f8a1b1/observations.json)
- **fix** · finite original JVM · matched. {"return": "html=text/html copySize=1 sourceSize=1 forward=true reverse=true"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b08-74f8a1b1/observations.json)

### Challenge · B08.4

Previous value null → `text/html`. Both copies now yield `text/x-demo` and both originals still yield `text/html`.

Replace `html` via `c.add("html", "text/x-demo")`. Read both tables again.

The return value witnesses a real copied entry. Mutating the copy must leave its source intact.

Falsifier — A lookup-only fallback cannot return the previous entry, or the original changes.

Alternative implementation — A fallback to common extensions could answer HTML without populating the copy. Replacement would then return null.

Distinguishing public observation — Compare every mapping against the packaged table, reverse the equality call, and read the lazy owner and its view across the first write.

Independent control — B08.3 — An eager mapping already exposes its only entry to the copy operation.

Independent control — B08.3

- **parent** · finite original JVM · matched. {"return": "previous=null copy=text/x-demo original=text/html"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b08-74f8a1b1/observations.json)
- **fix** · finite original JVM · matched. {"return": "previous=text/html copy=text/x-demo original=text/html"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b08-74f8a1b1/observations.json)

### Remaining defect · B08.5

The lazy owner changes from text/html to text/x-demo. Expect the view to return null then text/x-demo on the parent, and text/html twice on the landing. Under live view semantics each revision misses one read.

Set `l = MimeMappings.lazyCopy(d)` and `v = MimeMappings.unmodifiableMappings(l)`. Read `v.get("html")`, then update `l` to `text/x-demo` and read `v` again.

The API describes an unmodifiable view. The parent captures the initially empty local map. The merge captures the source map before the lazy copy switches backing maps.

Falsifier — Both reads track `l`, or the observed sequence differs from the prediction.

Alternative implementation — A view tied to the original storage can serve the first read, then miss a change when the lazy owner switches maps.

Distinguishing public observation — Set `l = MimeMappings.lazyCopy(d)` and `v = MimeMappings.unmodifiableMappings(l)`. Read `v.get("html")`, then update `l` to `text/x-demo` and read `v` again. Parent is predicted to return null then `text/x-demo`. Merge is predicted to return `text/html` then stale `text/html`. Neither follows `l` for both reads.

Independent control — B08.3 — An eager mapping already exposes its only entry to the copy operation.

Independent control — B08.3

- **parent** · finite original JVM · matched. {"return": "view=null -> text/x-demo / owner=text/html -> text/x-demo / previous=text/html original=text/html"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b08-74f8a1b1/observations.json)
- **fix** · finite original JVM · matched. {"return": "view=text/html -> text/html / owner=text/html -> text/x-demo / previous=text/html original=text/html"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b08-74f8a1b1/observations.json)

## Preservation and coverage

Registered controls include B08.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 1 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 26.4 minutes after submission.

[`20261214-201315-spring-03-boot-obser-b08-74f8a1b1` job specification](../../../../../jobs/2026/12/14/20261214-201315-spring-03-boot-obser-b08-74f8a1b1.json)

[Execution record and original classpath](runs/20261214-201315-spring-03-boot-obser-b08-74f8a1b1/execution.json)

Fresh caller. The shared Spring Boot profile at 3aff3aa005fa supplied the conditional build settings. No earlier verdict was reused.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
