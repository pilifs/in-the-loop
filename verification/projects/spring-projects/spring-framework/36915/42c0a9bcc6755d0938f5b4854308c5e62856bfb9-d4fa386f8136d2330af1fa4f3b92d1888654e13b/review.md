# Proof Workflow review

Spring Framework #36915 · A StAX reader checks the requested element name

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `42c0a9bcc675`.** The original JVM observation was `{"return": "ok event=1 name={urn:a}item factory=com.sun.xml.internal.stream.XMLInputFactoryImpl"}`.

**Landed revision `d4fa386f8136`.** The original JVM observation was `{"return": "javax.xml.stream.XMLStreamException cause=none event=1 name={urn:a}item factory=com.sun.xml.internal.stream.XMLInputFactoryImpl"}`.

[Landed comparison](https://github.com/spring-projects/spring-framework/compare/42c0a9bcc6755d0938f5b4854308c5e62856bfb9...d4fa386f8136d2330af1fa4f3b92d1888654e13b) · [Submitted PR](https://github.com/spring-projects/spring-framework/pull/36915) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · C04.1

Normal return → `XMLStreamException`. Both stay on the start of `{urn:a}item`.

Require `START_ELEMENT`, `urn:b`, `item`.

Compare the actual namespace from the XML declaration with the requested URI.

Falsifier — Wrong URI accepted after merge or cursor advance on either pin.

Alternative implementation — Wrong URI accepted after merge or cursor advance on either pin.

Distinguishing public observation — Require `START_ELEMENT`, `urn:b`, `item`. Normal return → `XMLStreamException`. Both stay on the start of `{urn:a}item`.

Independent control — C04.3 — The prefix names exactly this expanded name.

Independent control — C04.3

- **parent** · finite original JVM · matched. {"return": "ok event=1 name={urn:a}item factory=com.sun.xml.internal.stream.XMLInputFactoryImpl"} [Evidence](runs/20261214-130541-spring-01-core-obser-c04-bfc9b84e/observations.json)
- **fix** · finite original JVM · matched. {"return": "javax.xml.stream.XMLStreamException cause=none event=1 name={urn:a}item factory=com.sun.xml.internal.stream.XMLInputFactoryImpl"} [Evidence](runs/20261214-130541-spring-01-core-obser-c04-bfc9b84e/observations.json)

### Variation · C04.2

Both succeed and stay on the same start.

Change only the requested URI to `null`.

Null leaves the namespace unrestricted.

Falsifier — Either rejects the omitted constraint or changes the event.

Alternative implementation — Either rejects the omitted constraint or changes the event.

Distinguishing public observation — Change only the requested URI to `null`. Both succeed and stay on the same start.

Independent control — C04.3 — The prefix names exactly this expanded name.

Independent control — C04.3

- **parent** · finite original JVM · matched. {"return": "ok event=1 name={urn:a}item factory=com.sun.xml.internal.stream.XMLInputFactoryImpl"} [Evidence](runs/20261214-130541-spring-01-core-obser-c04-bfc9b84e/observations.json)
- **fix** · finite original JVM · matched. {"return": "ok event=1 name={urn:a}item factory=com.sun.xml.internal.stream.XMLInputFactoryImpl"} [Evidence](runs/20261214-130541-spring-01-core-obser-c04-bfc9b84e/observations.json)

### Control · C04.3

Both succeed and stay on the same start.

Require `START_ELEMENT`, `urn:a`, `item`.

The prefix names exactly this expanded name.

Falsifier — Either rejects the correct name.

Alternative implementation — Either rejects the correct name.

Distinguishing public observation — Require `START_ELEMENT`, `urn:a`, `item`. Both succeed and stay on the same start.

Independent control — The prefix names exactly this expanded name.

Independent control — C04.3

- **parent** · finite original JVM · matched. {"return": "ok event=1 name={urn:a}item factory=com.sun.xml.internal.stream.XMLInputFactoryImpl"} [Evidence](runs/20261214-130541-spring-01-core-obser-c04-bfc9b84e/observations.json)
- **fix** · finite original JVM · matched. {"return": "ok event=1 name={urn:a}item factory=com.sun.xml.internal.stream.XMLInputFactoryImpl"} [Evidence](runs/20261214-130541-spring-01-core-obser-c04-bfc9b84e/observations.json)

### Challenge · C04.4

First call succeeds → throws `XMLStreamException`. Both stay on the end and accept the corrected call.

Move to the matching `END_ELEMENT`, require `END_ELEMENT`, `urn:a`, `other`, then repeat with `item` without advancing.

The closing tag has the same expanded name. Validation leaves the cursor available for a retry.

Falsifier — The merge ignores the local name, or either side consumes the end tag.

Alternative implementation — The wrapper checks only event type, validates names only at a start tag or consumes a failed end tag.

Distinguishing public observation — Read event type and expanded name after each call and retry the same end event with its correct local name.

Independent control — C04.3 — The prefix names exactly this expanded name.

Independent control — C04.3

- **parent** · finite original JVM · matched. {"return": "ok event=2 name={urn:a}item retry=ok event=2 name={urn:a}item factory=com.sun.xml.internal.stream.XMLInputFactoryImpl"} [Evidence](runs/20261214-130541-spring-01-core-obser-c04-bfc9b84e/observations.json)
- **fix** · finite original JVM · matched. {"return": "javax.xml.stream.XMLStreamException cause=none event=2 name={urn:a}item retry=ok event=2 name={urn:a}item factory=com.sun.xml.internal.stream.XMLInputFactoryImpl"} [Evidence](runs/20261214-130541-spring-01-core-obser-c04-bfc9b84e/observations.json)

## Preservation and coverage

Registered controls include C04.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 47.8 minutes after submission.

Earlier stop in `20261214-130541-spring-01-core-obser-c04-5f890eb5`. prepare the runtime dependency reactor-core-3.9.0-SNAPSHOT.jar at its registered digest

[`20261214-130541-spring-01-core-obser-c04-5f890eb5` job specification](../../../../../jobs/2026/12/14/20261214-130541-spring-01-core-obser-c04-5f890eb5.json)

[`20261214-130541-spring-01-core-obser-c04-bfc9b84e` job specification](../../../../../jobs/2026/12/14/20261214-130541-spring-01-core-obser-c04-bfc9b84e.json)

[Execution record and original classpath](runs/20261214-130541-spring-01-core-obser-c04-bfc9b84e/execution.json)

Fresh namespace-aware JDK provider and Spring event adapter. No earlier caller or verdict reused.

[Job states, qualified conclusions and reproduction details](review.json)
