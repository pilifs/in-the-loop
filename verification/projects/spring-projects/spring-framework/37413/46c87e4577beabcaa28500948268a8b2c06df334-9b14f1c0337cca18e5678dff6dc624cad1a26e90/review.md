# Proof Workflow review

Spring Framework #37413 · A blank alias name still counts as a second supplied name

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `46c87e4577be`.** The original JVM observation was `{"return": "foo=v"}`.

**Landed revision `9b14f1c0337c`.** The original JVM observation was `{"return": "throws=org.springframework.core.annotation.AnnotationConfigurationException cause=none diagnostic=In @AliasFor declared on attribute 'bar' in annotation [PublicCaller.BlankValue], attribute 'attribute' and its alias 'value' are present with values of 'foo' and ' ', but only one is permitted."}`.

[Landed comparison](https://github.com/spring-projects/spring-framework/compare/46c87e4577beabcaa28500948268a8b2c06df334...9b14f1c0337cca18e5678dff6dc624cad1a26e90) · [Submitted PR](https://github.com/spring-projects/spring-framework/pull/37413) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · C08.1

Merged value `v` → `AnnotationConfigurationException` containing `but only one is permitted`.

`V` is one space and `A` is `foo`.

Both alias names are nonempty. The target’s existence cannot excuse duplicate selectors.

Falsifier — The merge returns a value or reports target lookup instead.

Alternative implementation — The merge returns a value or reports target lookup instead.

Distinguishing public observation — `V` is one space and `A` is `foo`. Merged value `v` → `AnnotationConfigurationException` containing `but only one is permitted`.

Independent control — C08.3 — Supplying two identical names still selects both attributes.

Independent control — C08.3

- **parent** · finite original JVM · matched. {"return": "foo=v"} [Evidence](runs/20261214-130541-spring-01-core-obser-c08-bef747ae/observations.json)
- **fix** · finite original JVM · matched. {"return": "throws=org.springframework.core.annotation.AnnotationConfigurationException cause=none diagnostic=In @AliasFor declared on attribute 'bar' in annotation [PublicCaller.BlankValue], attribute 'attribute' and its alias 'value' are present with values of 'foo' and ' ', but only one is permitted."} [Evidence](runs/20261214-130541-spring-01-core-obser-c08-bef747ae/observations.json)

### Variation · C08.2

Both return `foo() = v`.

Change only `V` to the empty string.

Empty is the annotation’s omission default. One valid selector remains.

Falsifier — Either rejects the declaration or leaves `foo` empty.

Alternative implementation — Either rejects the declaration or leaves `foo` empty.

Distinguishing public observation — Change only `V` to the empty string. Both return `foo() = v`.

Independent control — C08.3 — Supplying two identical names still selects both attributes.

Independent control — C08.3

- **parent** · finite original JVM · matched. {"return": "foo=v"} [Evidence](runs/20261214-130541-spring-01-core-obser-c08-bef747ae/observations.json)
- **fix** · finite original JVM · matched. {"return": "foo=v"} [Evidence](runs/20261214-130541-spring-01-core-obser-c08-bef747ae/observations.json)

### Control · C08.3

Both throw `AnnotationConfigurationException` containing `but only one is permitted`.

Set both `V` and `A` to `foo`.

Supplying two identical names still selects both attributes.

Falsifier — Either accepts equal names or changes failure category.

Alternative implementation — Either accepts equal names or changes failure category.

Distinguishing public observation — Set both `V` and `A` to `foo`. Both throw `AnnotationConfigurationException` containing `but only one is permitted`.

Independent control — Supplying two identical names still selects both attributes.

Independent control — C08.3

- **parent** · finite original JVM · matched. {"return": "throws=org.springframework.core.annotation.AnnotationConfigurationException cause=none diagnostic=In @AliasFor declared on attribute 'bar' in annotation [PublicCaller.RepeatedName], attribute 'attribute' and its alias 'value' are present with values of 'foo' and 'foo', but only one is permitted."} [Evidence](runs/20261214-130541-spring-01-core-obser-c08-bef747ae/observations.json)
- **fix** · finite original JVM · matched. {"return": "throws=org.springframework.core.annotation.AnnotationConfigurationException cause=none diagnostic=In @AliasFor declared on attribute 'bar' in annotation [PublicCaller.RepeatedName], attribute 'attribute' and its alias 'value' are present with values of 'foo' and 'foo', but only one is permitted."} [Evidence](runs/20261214-130541-spring-01-core-obser-c08-bef747ae/observations.json)

### Challenge · C08.4

Both throw `AnnotationConfigurationException`. Parent diagnostic contains `nonexistent`, merged diagnostic contains `but only one is permitted`.

Swap the intent’s selectors so `V` is `foo` and `A` is one space.

Selector exclusivity should be decided before resolving either name, regardless of which slot holds whitespace.

Falsifier — The merge still looks up a blank target or accepts the declaration.

Alternative implementation — Whitespace is treated as omission or is resolved as a target before the duplicate name check.

Distinguishing public observation — Use a different host per declaration and read the synthesized value or the exception type, cause and diagnostic.

Independent control — C08.3 — Supplying two identical names still selects both attributes.

Independent control — C08.3

- **parent** · finite original JVM · matched. {"return": "throws=org.springframework.core.annotation.AnnotationConfigurationException cause=none diagnostic=Attribute 'bar' in annotation [PublicCaller.BlankAttribute] is declared as an @AliasFor nonexistent attribute ' ' in annotation [PublicCaller.Base]."} [Evidence](runs/20261214-130541-spring-01-core-obser-c08-bef747ae/observations.json)
- **fix** · finite original JVM · matched. {"return": "throws=org.springframework.core.annotation.AnnotationConfigurationException cause=none diagnostic=In @AliasFor declared on attribute 'bar' in annotation [PublicCaller.BlankAttribute], attribute 'attribute' and its alias 'value' are present with values of ' ' and 'foo', but only one is permitted."} [Evidence](runs/20261214-130541-spring-01-core-obser-c08-bef747ae/observations.json)

## Preservation and coverage

Registered controls include C08.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 28.6 minutes after submission.

[`20261214-130541-spring-01-core-obser-c08-bef747ae` job specification](../../../../../jobs/2026/12/14/20261214-130541-spring-01-core-obser-c08-bef747ae.json)

[Execution record and original classpath](runs/20261214-130541-spring-01-core-obser-c08-bef747ae/execution.json)

Separate runtime host classes adapt Spring #37319 to composed aliases and diagnostic precedence.

[Job states, qualified conclusions and reproduction details](review.json)
