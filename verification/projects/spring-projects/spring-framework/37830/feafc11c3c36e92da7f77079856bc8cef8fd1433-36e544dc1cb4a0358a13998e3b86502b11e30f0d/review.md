# Proof Workflow review

Spring Framework #37830 · Distinguish an unchecked checkbox from an omitted field

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `feafc11c3c36`.** The original JVM observation was `{"return": "errors=[] newsletter=null"}`.

**Landed revision `36e544dc1cb4`.** The original JVM observation was `{"return": "errors=[] newsletter=false"}`.

[Landed comparison](https://github.com/spring-projects/spring-framework/compare/feafc11c3c36e92da7f77079856bc8cef8fd1433...36e544dc1cb4a0358a13998e3b86502b11e30f0d) · [Submitted PR](https://github.com/spring-projects/spring-framework/pull/37830) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · W04.1

`null` → `false`.

Submit only `_newsletter=visible`.

A visible checkbox with no selected value has the binder’s empty Boolean value, distinct from absence.

Falsifier — The merge leaves it unset, sets true, or reports a conversion error.

Alternative implementation — The merge leaves it unset, sets true, or reports a conversion error.

Distinguishing public observation — Submit only `_newsletter=visible`. `null` → `false`.

Independent control — W04.3 — The explicit field takes precedence over either fallback.

Independent control — W04.3

- **parent** · finite original JVM · matched. {"return": "errors=[] newsletter=null"} [Evidence](runs/20261214-155830-spring-02-web-observ-w04-d9e68fff/observations.json)
- **fix** · finite original JVM · matched. {"return": "errors=[] newsletter=false"} [Evidence](runs/20261214-155830-spring-02-web-observ-w04-d9e68fff/observations.json)

### Variation · W04.2

`null` → `true`.

Add only the field default `!newsletter=on` to that form.

An explicit default supplies a value before the marker is considered.

Falsifier — The marker overrides the default or the default is ignored.

Alternative implementation — The marker overrides the default or the default is ignored.

Distinguishing public observation — Add only the field default `!newsletter=on` to that form. `null` → `true`.

Independent control — W04.3 — The explicit field takes precedence over either fallback.

Independent control — W04.3

- **parent** · finite original JVM · matched. {"return": "errors=[] newsletter=null"} [Evidence](runs/20261214-155830-spring-02-web-observ-w04-d9e68fff/observations.json)
- **fix** · finite original JVM · matched. {"return": "errors=[] newsletter=true"} [Evidence](runs/20261214-155830-spring-02-web-observ-w04-d9e68fff/observations.json)

### Control · W04.3

Both bind `false`.

Include `newsletter=off` alongside `!newsletter=on` and `_newsletter=visible`.

The explicit field takes precedence over either fallback.

Falsifier — A fallback replaces the submitted value.

Alternative implementation — A fallback replaces the submitted value.

Distinguishing public observation — Include `newsletter=off` alongside `!newsletter=on` and `_newsletter=visible`. Both bind `false`.

Independent control — The explicit field takes precedence over either fallback.

Independent control — W04.3

- **parent** · finite original JVM · matched. {"return": "errors=[] newsletter=false"} [Evidence](runs/20261214-155830-spring-02-web-observ-w04-d9e68fff/observations.json)
- **fix** · finite original JVM · matched. {"return": "errors=[] newsletter=false"} [Evidence](runs/20261214-155830-spring-02-web-observ-w04-d9e68fff/observations.json)

### Challenge · W04.4

Both return `null`.

Keep the original marker form. Change only the binder’s marker prefix to `__` via `setFieldMarkerPrefix`.

The single underscore no longer marks this field. Omission must stay distinguishable from unchecked.

Falsifier — A hard-coded prefix still resets the omitted field to false.

Alternative implementation — The resolver might always consume single-underscore markers or give the marker priority over an explicit default.

Distinguishing public observation — Await construct with a five-second bound, read errors before the boxed Boolean and change only the marker prefix in the challenge.

Independent control — W04.3 — The explicit field takes precedence over either fallback.

Independent control — W04.3

- **parent** · finite original JVM · matched. {"return": "errors=[] newsletter=null"} [Evidence](runs/20261214-155830-spring-02-web-observ-w04-d9e68fff/observations.json)
- **fix** · finite original JVM · matched. {"return": "errors=[] newsletter=null"} [Evidence](runs/20261214-155830-spring-02-web-observ-w04-d9e68fff/observations.json)

## Preservation and coverage

Registered controls include W04.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 54.5 minutes after submission.

[`20261214-155830-spring-02-web-observ-w04-d9e68fff` job specification](../../../../../jobs/2026/12/14/20261214-155830-spring-02-web-observ-w04-d9e68fff.json)

## Setup limitation

Building the caller classpath stopped before compilation. The receipt 2d9ee6bb7573 records no runtime scope of spring-test at the fix: it has spring-web. The caller-runtime task explicitly built the public mocks with the same source pair and retained both scopes.

- [Original landed-tests receipt](../../../../../readiness/receipts/2d9ee6bb75732ddd5c392cb359f0af82a621ee49eeb5195d91669229570ceb13.json)
- [Caller runtime with matching Spring Test](../../../../../readiness/receipts/23d5fa3d67091c419d196643715e3c667242874137538a8f76324696fa068437.json)

[Execution record and original classpath](runs/20261214-155830-spring-02-web-observ-w04-d9e68fff/execution.json)

Adapt the nullable record and construct-only readback from WebExchangeDataBinderTests at 36e544dc1cb4. Use public Spring Test mocks and a new one-field form.

[Job states, qualified conclusions and reproduction details](review.json)
