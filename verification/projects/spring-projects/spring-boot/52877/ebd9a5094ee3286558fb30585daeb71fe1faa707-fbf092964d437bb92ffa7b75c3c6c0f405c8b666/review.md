# Proof Workflow review

Spring Boot #52877 · Annotation updates preserve binding restrictions

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `ebd9a5094ee3`.** The original JVM observation was `{"return": "RA restricted=false marker=true / R restricted=true marker=false / start restricted=false marker=false"}`.

**Landed revision `fbf092964d43`.** The original JVM observation was `{"return": "RA restricted=true marker=true / R restricted=true marker=false / start restricted=false marker=false"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/ebd9a5094ee3286558fb30585daeb71fe1faa707...fbf092964d437bb92ffa7b75c3c6c0f405c8b666) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/52877) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · B01.1

Restriction absent → present. Both results carry the marker and the R intermediate stays restricted.

Apply R then A.

Updating annotations should change only that attribute of the descriptor.

Falsifier — The merged copy loses R, drops the marker or mutates its predecessor.

Alternative implementation — The merged copy loses R, drops the marker or mutates its predecessor.

Distinguishing public observation — Apply R then A. Restriction absent → present. Both results carry the marker and the R intermediate stays restricted.

Independent control — B01.3 — An annotation alone requests no restriction.

Independent control — B01.3

- **parent** · finite original JVM · matched. {"return": "RA restricted=false marker=true / R restricted=true marker=false / start restricted=false marker=false"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b01-ca026cf9/observations.json)
- **fix** · finite original JVM · matched. {"return": "RA restricted=true marker=true / R restricted=true marker=false / start restricted=false marker=false"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b01-ca026cf9/observations.json)

### Variation · B01.2

Both finish with the marker and restriction. The A intermediate remains unrestricted.

Reverse only the update order to A then R.

The two settings concern independent dimensions.

Falsifier — A disappears or the final target still permits direct matches.

Alternative implementation — A disappears or the final target still permits direct matches.

Distinguishing public observation — Reverse only the update order to A then R. Both finish with the marker and restriction. The A intermediate remains unrestricted.

Independent control — B01.3 — An annotation alone requests no restriction.

Independent control — B01.3

- **parent** · finite original JVM · matched. {"return": "AR restricted=true marker=true / A restricted=false marker=true / start restricted=false marker=false"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b01-ca026cf9/observations.json)
- **fix** · finite original JVM · matched. {"return": "AR restricted=true marker=true / A restricted=false marker=true / start restricted=false marker=false"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b01-ca026cf9/observations.json)

### Control · B01.3

Both show the marker and no restriction.

Apply only A to the fresh target.

An annotation alone requests no restriction.

Falsifier — The merged target invents R or loses its annotation.

Alternative implementation — The merged target invents R or loses its annotation.

Distinguishing public observation — Apply only A to the fresh target. Both show the marker and no restriction.

Independent control — An annotation alone requests no restriction.

Independent control — B01.3

- **parent** · finite original JVM · matched. {"return": "A restricted=false marker=true / start restricted=false marker=false"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b01-ca026cf9/observations.json)
- **fix** · finite original JVM · matched. {"return": "A restricted=false marker=true / start restricted=false marker=false"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b01-ca026cf9/observations.json)

### Challenge · B01.4

Bound to `blue` → `isBound()` false. The A-only target binds to `blue` on both.

Bind the R-then-A result to `x` with `new Binder(new MapConfigurationPropertySource(Map.of("x", "blue"))).bind("x", target)`.

The documented restriction excludes the sole direct match. No descendant exists.

Falsifier — The flag survives but the merged binder returns `blue`, or the unrestricted control stops binding.

Alternative implementation — A retained flag could be ignored by the binder. Reversing the operations could also hide an asymmetric copy.

Distinguishing public observation — Read the flag, marker and predecessors after each update. Compare direct binding of x to blue with and without the restriction.

Independent control — B01.3 — An annotation alone requests no restriction.

Independent control — B01.3

- **parent** · finite original JVM · matched. {"return": "RA restricted=false marker=true / R restricted=true marker=false / RA bound=blue / A bound=blue / start restricted=false marker=false"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b01-ca026cf9/observations.json)
- **fix** · finite original JVM · matched. {"return": "RA restricted=true marker=true / R restricted=true marker=false / RA unbound / A bound=blue / start restricted=false marker=false"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b01-ca026cf9/observations.json)

## Preservation and coverage

Registered controls include B01.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 16.8 minutes after submission.

[`20261214-201315-spring-03-boot-obser-b01-ca026cf9` job specification](../../../../../jobs/2026/12/14/20261214-201315-spring-03-boot-obser-b01-ca026cf9.json)

[Execution record and original classpath](runs/20261214-201315-spring-03-boot-obser-b01-ca026cf9/execution.json)

Fresh caller. The shared Spring Boot profile at 3aff3aa005fa supplied the conditional build settings. No earlier verdict was reused.

[Job states, qualified conclusions and reproduction details](review.json)
