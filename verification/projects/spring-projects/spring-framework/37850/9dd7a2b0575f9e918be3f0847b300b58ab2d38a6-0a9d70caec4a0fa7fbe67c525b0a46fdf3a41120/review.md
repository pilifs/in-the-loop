# Proof Workflow review

Spring Framework #37850 · Read absent and repeated trace headers without losing a value

**Primary intent — the property holds on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `9dd7a2b0575f`.** The original JVM observation was `{"return": "all=[] headers=[] scalar=null first=null"}`.

**Landed revision `0a9d70caec4a`.** The original JVM observation was `{"return": "all=[] headers=[] scalar=null first=null"}`.

[Landed comparison](https://github.com/spring-projects/spring-framework/compare/9dd7a2b0575f9e918be3f0847b300b58ab2d38a6...0a9d70caec4a0fa7fbe67c525b0a46fdf3a41120) · [Submitted PR](https://github.com/spring-projects/spring-framework/pull/37850) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · W02.1

Both yield `[]` and a null scalar.

Add no `X-Trace` header.

The request has no supplied values. Looking ahead in an empty enumeration cannot create one.

Falsifier — A placeholder value, exception or non-null scalar.

Alternative implementation — A placeholder value, exception or non-null scalar.

Distinguishing public observation — Add no `X-Trace` header. Both yield `[]` and a null scalar.

Independent control — W02.3 — The getter projects this fixture’s enumeration and first-value access.

Independent control — W02.3

- **parent** · finite original JVM · matched. {"return": "all=[] headers=[] scalar=null first=null"} [Evidence](runs/20261214-155830-spring-02-web-observ-w02-6a5b6b08/observations.json)
- **fix** · finite original JVM · matched. {"return": "all=[] headers=[] scalar=null first=null"} [Evidence](runs/20261214-155830-spring-02-web-observ-w02-6a5b6b08/observations.json)

### Variation · W02.2

Both yield `[""]` and scalar `""`.

Change only the header value sequence from absent to a single empty string.

A supplied empty value occupies one position and differs from absence.

Falsifier — The result collapses to zero values or returns null.

Alternative implementation — The result collapses to zero values or returns null.

Distinguishing public observation — Change only the header value sequence from absent to a single empty string. Both yield `[""]` and scalar `""`.

Independent control — W02.3 — The getter projects this fixture’s enumeration and first-value access.

Independent control — W02.3

- **parent** · finite original JVM · matched. {"return": "all=[\"\"] headers=[\"\"] scalar=\"\" first=\"\""} [Evidence](runs/20261214-155830-spring-02-web-observ-w02-6a5b6b08/observations.json)
- **fix** · finite original JVM · matched. {"return": "all=[\"\"] headers=[\"\"] scalar=\"\" first=\"\""} [Evidence](runs/20261214-155830-spring-02-web-observ-w02-6a5b6b08/observations.json)

### Control · W02.3

Both yield `[A,B]` and scalar `A`.

Add `A` then `B` as two values of the same header. Repeat on a fresh request with B then A and read [B,A] and scalar B.

The getter projects this fixture’s enumeration and first-value access.

Falsifier — A consumed first item, swapped order or joined string.

Alternative implementation — A consumed first item, swapped order or joined string.

Distinguishing public observation — Add `A` then `B` as two values of the same header. Repeat on a fresh request with B then A and read [B,A] and scalar B. Both yield `[A,B]` and scalar `A`.

Independent control — The getter projects this fixture’s enumeration and first-value access.

Independent control — W02.3

- **parent** · finite original JVM · matched. {"return": "all=[\"A\", \"B\"] headers=[\"A\", \"B\"] scalar=\"A\" first=\"A\" / reversed all=[\"B\", \"A\"] headers=[\"B\", \"A\"] scalar=\"B\" first=\"B\""} [Evidence](runs/20261214-155830-spring-02-web-observ-w02-6a5b6b08/observations.json)
- **fix** · finite original JVM · matched. {"return": "all=[\"A\", \"B\"] headers=[\"A\", \"B\"] scalar=\"A\" first=\"A\" / reversed all=[\"B\", \"A\"] headers=[\"B\", \"A\"] scalar=\"B\" first=\"B\""} [Evidence](runs/20261214-155830-spring-02-web-observ-w02-6a5b6b08/observations.json)

### Challenge · W02.4

Both retain `[]` for the first result, then yield `[B,A,B]` and scalar `B` for the new lookup.

Read the absent header, append `B`, `A`, `B` to the same request, then repeat the lookup on the same context. Reiterate the earlier result.

The earlier collection is a snapshot. A new call reads the current carrier, including repetitions.

Falsifier — An empty result is cached across calls, an old result changes, or a duplicate disappears.

Alternative implementation — A cached empty iterable would hide new values. A live view would change when iterated again.

Distinguishing public observation — Compare the full getter with a fresh enumeration and the scalar with getHeader, reverse the control and inspect both readings after mutation.

Independent control — W02.3 — The getter projects this fixture’s enumeration and first-value access.

Independent control — W02.3

- **parent** · finite original JVM · matched. {"return": "all=[] headers=[] scalar=null first=null / all=[\"B\", \"A\", \"B\"] headers=[\"B\", \"A\", \"B\"] scalar=\"B\" first=\"B\" / retained=[]"} [Evidence](runs/20261214-155830-spring-02-web-observ-w02-6a5b6b08/observations.json)
- **fix** · finite original JVM · matched. {"return": "all=[] headers=[] scalar=null first=null / all=[\"B\", \"A\", \"B\"] headers=[\"B\", \"A\", \"B\"] scalar=\"B\" first=\"B\" / retained=[]"} [Evidence](runs/20261214-155830-spring-02-web-observ-w02-6a5b6b08/observations.json)

## Preservation and coverage

Registered controls include W02.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 79.8 minutes after submission.

[`20261214-155830-spring-02-web-observ-w02-6a5b6b08` job specification](../../../../../jobs/2026/12/14/20261214-155830-spring-02-web-observ-w02-6a5b6b08.json)

## Setup limitation

Building the caller classpath stopped before compilation. The receipt 8638b10b059e records no runtime scope of spring-test at the fix: it has spring-web. The caller-runtime task explicitly built the public mocks with the same source pair and retained both scopes.

- [Original landed-tests receipt](../../../../../readiness/receipts/8638b10b059eb982b00a55e3251563f15f56512789f44a1c2b54511555559cd8.json)
- [Caller runtime with matching Spring Test](../../../../../readiness/receipts/673ab0c97e93df6ddfe6e556d8615019529ac5b0355f8e51b0faeb691cf6bb8a.json)

[Execution record and original classpath](runs/20261214-155830-spring-02-web-observ-w02-6a5b6b08/execution.json)

EW-1. The servlet factory is the same Java source in the W02 and W03 callers. Each pair compiles it independently. No earlier result transfers.

[Job states, qualified conclusions and reproduction details](review.json)
