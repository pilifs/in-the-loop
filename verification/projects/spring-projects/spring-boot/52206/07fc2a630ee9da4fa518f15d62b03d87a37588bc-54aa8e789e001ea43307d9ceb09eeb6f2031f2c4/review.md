# Proof Workflow review

Spring Boot #52206 · Strict configuration names reject a dangling index

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `07fc2a630ee9`.** The original JVM observation was `{"return": "valid=true / ofIfValid=1 [foo] / of=1 [foo]"}`.

**Landed revision `54aa8e789e00`.** The original JVM observation was `{"return": "valid=false / ofIfValid=null / of=org.springframework.boot.context.properties.source.InvalidConfigurationPropertyNameException name=foo[ invalid=U+005B cause=null"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/07fc2a630ee9da4fa518f15d62b03d87a37588bc...54aa8e789e001ea43307d9ceb09eeb6f2031f2c4) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/52206) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · B02.1

True, non-null, one element `foo` → false, null, exception identifying `[`.

Pass `foo[` to all three methods.

An index needs a matching closing bracket even if its contents are empty.

Falsifier — The merge accepts the token or the three public methods disagree.

Alternative implementation — The merge accepts the token or the three public methods disagree.

Distinguishing public observation — Pass `foo[` to all three methods. True, non-null, one element `foo` → false, null, exception identifying `[`.

Independent control — B02.3 — The closed numeric index satisfies the strict grammar.

Independent control — B02.3

- **parent** · finite original JVM · matched. {"return": "valid=true / ofIfValid=1 [foo] / of=1 [foo]"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b02-c6453378/observations.json)
- **fix** · finite original JVM · matched. {"return": "valid=false / ofIfValid=null / of=org.springframework.boot.context.properties.source.InvalidConfigurationPropertyNameException name=foo[ invalid=U+005B cause=null"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b02-c6453378/observations.json)

### Variation · B02.2

True, non-null, zero elements → false, null, the same invalid character.

Change only the prefix from `foo` to empty, leaving `[`.

Removing the prefix cannot complete the index.

Falsifier — The merge silently normalizes `[` into an empty name.

Alternative implementation — The merge silently normalizes `[` into an empty name.

Distinguishing public observation — Change only the prefix from `foo` to empty, leaving `[`. True, non-null, zero elements → false, null, the same invalid character.

Independent control — B02.3 — The closed numeric index satisfies the strict grammar.

Independent control — B02.3

- **parent** · finite original JVM · matched. {"return": "valid=true / ofIfValid=0 [] / of=0 []"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b02-c6453378/observations.json)
- **fix** · finite original JVM · matched. {"return": "valid=false / ofIfValid=null / of=org.springframework.boot.context.properties.source.InvalidConfigurationPropertyNameException name=[ invalid=U+005B cause=null"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b02-c6453378/observations.json)

### Control · B02.3

Both accept it and expose two elements with numeric index `0` last.

Pass `foo[0]`.

The closed numeric index satisfies the strict grammar.

Falsifier — A strict entry rejects it or loses its index.

Alternative implementation — A strict entry rejects it or loses its index.

Distinguishing public observation — Pass `foo[0]`. Both accept it and expose two elements with numeric index `0` last.

Independent control — The closed numeric index satisfies the strict grammar.

Independent control — B02.3

- **parent** · finite original JVM · matched. {"return": "valid=true / ofIfValid=2 [foo, index(0)] / of=2 [foo, index(0)]"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b02-c6453378/observations.json)
- **fix** · finite original JVM · matched. {"return": "valid=true / ofIfValid=2 [foo, index(0)] / of=2 [foo, index(0)]"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b02-c6453378/observations.json)

### Challenge · B02.4

Append succeeds with two elements → throws `InvalidConfigurationPropertyNameException`. The receiver stays `app` on both.

Call `app.append("foo[")`, then read the original `app` again.

The suffix still has to be a valid element when composed with a valid parent.

Falsifier — The standalone parse rejects the suffix but merged append accepts it, or the receiver changes.

Alternative implementation — The strict parser might reject the dangling bracket while the single-element append path still discards it.

Distinguishing public observation — Read all three strict entry points, the original elements and their numeric index status. Check the appended name and the retained receiver.

Independent control — B02.3 — The closed numeric index satisfies the strict grammar.

Independent control — B02.3

- **parent** · finite original JVM · matched. {"return": "append=2 [app, foo] / receiver=app 1 [app]"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b02-c6453378/observations.json)
- **fix** · finite original JVM · matched. {"return": "append=org.springframework.boot.context.properties.source.InvalidConfigurationPropertyNameException name=foo[ invalid=U+005B cause=null / receiver=app 1 [app]"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b02-c6453378/observations.json)

## Preservation and coverage

Registered controls include B02.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 16.8 minutes after submission.

[`20261214-201315-spring-03-boot-obser-b02-c6453378` job specification](../../../../../jobs/2026/12/14/20261214-201315-spring-03-boot-obser-b02-c6453378.json)

[Execution record and original classpath](runs/20261214-201315-spring-03-boot-obser-b02-c6453378/execution.json)

Fresh caller. The shared Spring Boot profile at 3aff3aa005fa supplied the conditional build settings. No earlier verdict was reused.

[Job states, qualified conclusions and reproduction details](review.json)
