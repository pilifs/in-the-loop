# Proof Workflow review

Spring Framework #37272 · Read the parsed MVC route alongside its existing text

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `12cf9b7d5420`.** The original JVM observation was `{"return": "status=200 body=7 text=/books/{id} parsed=absent"}`.

**Landed revision `f6e53b76ae80`.** The original JVM observation was `{"return": "status=200 body=7 text=/books/{id} parsed=PathPattern(/books/{id})"}`.

[Landed comparison](https://github.com/spring-projects/spring-framework/compare/12cf9b7d5420eb4f81be56aee5e7ad29727f4ba5...f6e53b76ae80d4cb2ec1eda6c409a9896c89aa29) · [Submitted PR](https://github.com/spring-projects/spring-framework/pull/37272) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · W09.1

Both report 200, body `7` and text `/books/{id}`. The second key is absent → a `PathPattern` whose `getPatternString()` matches the text.

Request `/books/7`.

The new attribute describes the route selected by the mapping. Its source template is independent of the concrete ID.

Falsifier — Only a string appears under the new key or the old text changes.

Alternative implementation — Only a string appears under the new key or the old text changes.

Distinguishing public observation — Request `/books/7`. Both report 200, body `7` and text `/books/{id}`. The second key is absent → a `PathPattern` whose `getPatternString()` matches the text.

Independent control — W09.3 — No parsed pattern was used in this configuration.

Independent control — W09.3

- **parent** · finite original JVM · matched. {"return": "status=200 body=7 text=/books/{id} parsed=absent"} [Evidence](runs/20261214-155830-spring-02-web-observ-w09-b2eb203c/observations.json)
- **fix** · finite original JVM · matched. {"return": "status=200 body=7 text=/books/{id} parsed=PathPattern(/books/{id})"} [Evidence](runs/20261214-155830-spring-02-web-observ-w09-b2eb203c/observations.json)

### Variation · W09.2

Both report 200 and body `8` with unchanged pattern text. The second key is absent → the same template as a `PathPattern`.

Replace only segment `7` with `8`.

The route is unchanged while the captured value changes.

Falsifier — The object or string is specialized to one ID.

Alternative implementation — The object or string is specialized to one ID.

Distinguishing public observation — Replace only segment `7` with `8`. Both report 200 and body `8` with unchanged pattern text. The second key is absent → the same template as a `PathPattern`.

Independent control — W09.3 — No parsed pattern was used in this configuration.

Independent control — W09.3

- **parent** · finite original JVM · matched. {"return": "status=200 body=8 text=/books/{id} parsed=absent"} [Evidence](runs/20261214-155830-spring-02-web-observ-w09-b2eb203c/observations.json)
- **fix** · finite original JVM · matched. {"return": "status=200 body=8 text=/books/{id} parsed=PathPattern(/books/{id})"} [Evidence](runs/20261214-155830-spring-02-web-observ-w09-b2eb203c/observations.json)

### Control · W09.3

Both return 200, `7`, the original text and no parsed pattern.

Keep `/books/7` and select the string matcher with `setPatternParser(null)`.

No parsed pattern was used in this configuration.

Falsifier — A synthetic parsed attribute appears or the old attribute vanishes.

Alternative implementation — A synthetic parsed attribute appears or the old attribute vanishes.

Distinguishing public observation — Keep `/books/7` and select the string matcher with `setPatternParser(null)`. Both return 200, `7`, the original text and no parsed pattern.

Independent control — No parsed pattern was used in this configuration.

Independent control — W09.3

- **parent** · finite original JVM · matched. {"return": "status=200 body=7 text=/books/{id} parsed=absent"} [Evidence](runs/20261214-155830-spring-02-web-observ-w09-b2eb203c/observations.json)
- **fix** · finite original JVM · matched. {"return": "status=200 body=7 text=/books/{id} parsed=absent"} [Evidence](runs/20261214-155830-spring-02-web-observ-w09-b2eb203c/observations.json)

### Challenge · W09.4

Parent has no object. The merge extracts `id=9` for the first path and returns null for the second.

After matching `/books/7`, call `matchAndExtract` on the exposed object with `PathContainer.parsePath("/books/9")` and then `/authors/9`.

A reusable route accepts another ID and enforces its fixed prefix.

Falsifier — A literal reconstruction rejects a new ID, or an overly broad pattern accepts another route.

Alternative implementation — The attribute might be a concrete path specialized to the first ID or an overly broad expression.

Distinguishing public observation — Read both route attributes with the HTTP result. Use the actual exposed pattern against a different book and an unrelated route.

Independent control — W09.3 — No parsed pattern was used in this configuration.

Independent control — W09.3

- **parent** · finite original JVM · matched. {"return": "status=200 body=7 text=/books/{id} parsed=absent"} [Evidence](runs/20261214-155830-spring-02-web-observ-w09-b2eb203c/observations.json)
- **fix** · finite original JVM · matched. {"return": "status=200 body=7 text=/books/{id} parsed=PathPattern(/books/{id}) book={id=9} authors=null"} [Evidence](runs/20261214-155830-spring-02-web-observ-w09-b2eb203c/observations.json)

## Preservation and coverage

Registered controls include W09.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 62.4 minutes after submission.

[`20261214-155830-spring-02-web-observ-w09-b2eb203c` job specification](../../../../../jobs/2026/12/14/20261214-155830-spring-02-web-observ-w09-b2eb203c.json)

## Setup limitation

Building the caller classpath stopped before compilation. The receipt 71b74e8a06b1 records no runtime scope of spring-test at the fix: it has spring-webmvc. The caller-runtime task explicitly built the public mocks with the same source pair and retained both scopes.

- [Original landed-tests receipt](../../../../../readiness/receipts/71b74e8a06b1879642b452ab8300f6d71ff5465cfd14d28b2edda8d28c6c67bc.json)
- [Caller runtime with matching Spring Test](../../../../../readiness/receipts/4e228b0d6b71f7a8ac47f8e95a274d3bfca701ee4681d8b5c65c76aee73c4224.json)

[Execution record and original classpath](runs/20261214-155830-spring-02-web-observ-w09-b2eb203c/execution.json)

Fresh fixture. Only the Spring build profile was reused, with no previous verdict.

[Job states, qualified conclusions and reproduction details](review.json)
