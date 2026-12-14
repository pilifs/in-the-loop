# Proof Workflow review

Spring Framework #37711 · Consume an XML collection through its requested queue interface

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `bf18bcd4c977`.** The original JVM observation was `{"return": "size=2 set=true queue=false cast=java.lang.ClassCastException cause=null retained=2"}`.

**Landed revision `ef3426f03306`.** The original JVM observation was `{"return": "size=2 set=false queue=true polls=B,A,null empty=true"}`.

[Landed comparison](https://github.com/spring-projects/spring-framework/compare/bf18bcd4c977f83084a057ed8c3b31b20af969bd...ef3426f033060917e38d519c43dc47f30c036774) · [Submitted PR](https://github.com/spring-projects/spring-framework/pull/37711) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · W07.1

The caller’s cast throws `ClassCastException` → `poll` yields `B`, `A`, then null.

Read items with IDs `B, A` as a queue.

The requested interface must be usable and normal insertion into this FIFO queue follows XML order.

Falsifier — A set is returned, order changes, or a third item appears.

Alternative implementation — A set is returned, order changes, or a third item appears.

Distinguishing public observation — Read items with IDs `B, A` as a queue. The caller’s cast throws `ClassCastException` → `poll` yields `B`, `A`, then null.

Independent control — W07.3 — List binding already preserves document order and uses the same JAXB element mapping.

Independent control — W07.3

- **parent** · finite original JVM · matched. {"return": "size=2 set=true queue=false cast=java.lang.ClassCastException cause=null retained=2"} [Evidence](runs/20261214-155830-spring-02-web-observ-w07-d1d67a00/observations.json)
- **fix** · finite original JVM · matched. {"return": "size=2 set=false queue=true polls=B,A,null empty=true"} [Evidence](runs/20261214-155830-spring-02-web-observ-w07-d1d67a00/observations.json)

### Variation · W07.2

The same cast fails → `A`, `B`, then null.

Reverse just the two XML children to `A, B`.

Only the source order changed. Delivery must reverse with it.

Falsifier — The new queue still yields `B` first or loses an item.

Alternative implementation — The new queue still yields `B` first or loses an item.

Distinguishing public observation — Reverse just the two XML children to `A, B`. The same cast fails → `A`, `B`, then null.

Independent control — W07.3 — List binding already preserves document order and uses the same JAXB element mapping.

Independent control — W07.3

- **parent** · finite original JVM · matched. {"return": "size=2 set=true queue=false cast=java.lang.ClassCastException cause=null retained=2"} [Evidence](runs/20261214-155830-spring-02-web-observ-w07-d1d67a00/observations.json)
- **fix** · finite original JVM · matched. {"return": "size=2 set=false queue=true polls=A,B,null empty=true"} [Evidence](runs/20261214-155830-spring-02-web-observ-w07-d1d67a00/observations.json)

### Control · W07.3

Both yield a two-element list in order `B, A`.

Read the original document as `List<Item>` and access positions 0 and 1.

List binding already preserves document order and uses the same JAXB element mapping.

Falsifier — Either index is wrong, missing or accompanied by extra elements.

Alternative implementation — Either index is wrong, missing or accompanied by extra elements.

Distinguishing public observation — Read the original document as `List<Item>` and access positions 0 and 1. Both yield a two-element list in order `B, A`.

Independent control — List binding already preserves document order and uses the same JAXB element mapping.

Independent control — W07.3

- **parent** · finite original JVM · matched. {"return": "size=2 set=false list=B,A"} [Evidence](runs/20261214-155830-spring-02-web-observ-w07-d1d67a00/observations.json)
- **fix** · finite original JVM · matched. {"return": "size=2 set=false list=B,A"} [Evidence](runs/20261214-155830-spring-02-web-observ-w07-d1d67a00/observations.json)

### Challenge · W07.4

The deque cast fails → `A`, `B`, then empty.

Read the original document as `Deque<Item>`. Remove last, then first, then inspect emptiness.

A FIFO-only replacement cannot satisfy both ends of the requested subtype.

Falsifier — The result is only a queue, the tail is wrong or an element remains.

Alternative implementation — A replacement might expose a FIFO queue without implementing both deque operations, or sort rather than preserve insertion order.

Distinguishing public observation — Read the interface and size before casting, then poll through null or remove from opposite ends and check emptiness.

Independent control — W07.3 — List binding already preserves document order and uses the same JAXB element mapping.

Independent control — W07.3

- **parent** · finite original JVM · matched. {"return": "size=2 set=true deque=false cast=java.lang.ClassCastException cause=null retained=2"} [Evidence](runs/20261214-155830-spring-02-web-observ-w07-d1d67a00/observations.json)
- **fix** · finite original JVM · matched. {"return": "size=2 set=false deque=true last=A first=B empty=true"} [Evidence](runs/20261214-155830-spring-02-web-observ-w07-d1d67a00/observations.json)

## Preservation and coverage

Registered controls include W07.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 62.4 minutes after submission.

[`20261214-155830-spring-02-web-observ-w07-d1d67a00` job specification](../../../../../jobs/2026/12/14/20261214-155830-spring-02-web-observ-w07-d1d67a00.json)

## Setup limitation

Building the caller classpath stopped before compilation. The receipt 29de7a257a5c records no runtime scope of spring-test at the fix: it has spring-web. The caller-runtime task explicitly built the public mocks with the same source pair and retained both scopes.

- [Original landed-tests receipt](../../../../../readiness/receipts/29de7a257a5c4ad853ad7fd82cedae759e29d8d42f4318c8e7e45f4e211a3046.json)
- [Caller runtime with matching Spring Test](../../../../../readiness/receipts/5d39b3b4086282425c2adc1146e17134b8f26af702cb02def86229403804da50.json)

[Execution record and original classpath](runs/20261214-155830-spring-02-web-observ-w07-d1d67a00/execution.json)

New two-element XML document and public item class. Both deployments use the JAXB provider from the detached jaxbProvider scope of the W07 receipt.

[Job states, qualified conclusions and reproduction details](review.json)
