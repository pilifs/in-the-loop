# Proof Workflow review

Spring Boot #49942 · Classify a malformed environment filter as a request error

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows U32.1 to U32.4 are the brief’s. Rows U32.5 to U32.6 were added by this run and registered with them, before any measurement. The observations are of `EnvironmentEndpoint` in the two pinned spring-boot-actuator archives (3.5.14-SNAPSHOT) with Spring Framework 6.2.17 on Temurin 17.0.21+9. The pins are on the 3.5.x line, whose Gradle 8.14.4 does not run on Java 25, so setup built and tested them on Temurin 17.0.21+9 (its J4), and the caller is compiled and run on that JDK too. U32.1 to U32.5 call the endpoint and its web extension directly. U32.6 calls the handler that `WebMvcEndpointHandlerMapping` registers for `GET /actuator/env`, with a request double: it shows the exception Spring MVC’s adapter throws, a response-status exception with status 400 on the merge. No servlet container, dispatcher or HTTP client takes part, so no status line is read, and the 500 of the parent is what a container makes of an exception the handler lets through. The WebFlux and Jersey adapters, the `env/{toMatch}` operation, sanitizing and other patterns that fail to parse are outside the rows. Only the property source named `sample` is read from a report. The class path is the module’s runtime scope as setup recorded it. The sibling jars built from the same two pins differ between the sides in their bytes and not in their entries (setup’s J8); the changed module’s jar alone differs in what it holds. It holds jffi 1.3.9 as two files, the jar and its native classifier, and no library at two versions.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `b36edad27d31`.** The original JVM observation was `{"return": "pattern [: throws java.util.regex.PatternSyntaxException with getPattern() [, description Unclosed character class and index 0; cause none"}`.

**Landed revision `a35de5597919`.** The original JVM observation was `{"return": "pattern [: throws org.springframework.boot.actuate.endpoint.InvalidEndpointRequestException with message Failed to parse regular expression: [ and reason Invalid regular expression; cause java.util.regex.PatternSyntaxException with getPattern() [, description Unclosed character class and index 0; cause none"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/b36edad27d3139cbb0971de1224454311cf20bd4...a35de55979193dc307e136d457a53e8fdc4f8aae) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/49942) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · U32.1

A direct `PatternSyntaxException` → `InvalidEndpointRequestException` whose message contains `Failed to parse regular expression: [` and whose direct cause is a `PatternSyntaxException`.

Pass the unmatched bracket `[` as the pattern.

Java rejects an unclosed character class. The endpoint’s request exception distinguishes bad input for the web adapter.

Falsifier — A normal report, an unwrapped parser exception or a missing cause on the merge.

Alternative implementation — A normal report, an unwrapped parser exception or a missing cause on the merge.

Distinguishing public observation — Pass the unmatched bracket `[` as the pattern. A direct `PatternSyntaxException` → `InvalidEndpointRequestException` whose message contains `Failed to parse regular expression: [` and whose direct cause is a `PatternSyntaxException`.

Independent control — U32.3 — Only the first fixture key matches the anchored expression.

Independent control — U32.3

- **parent** · finite original JVM · matched. {"return": "pattern [: throws java.util.regex.PatternSyntaxException with getPattern() [, description Unclosed character class and index 0; cause none"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u32-1644282a/observations.json)
- **fix** · finite original JVM · matched. {"return": "pattern [: throws org.springframework.boot.actuate.endpoint.InvalidEndpointRequestException with message Failed to parse regular expression: [ and reason Invalid regular expression; cause java.util.regex.PatternSyntaxException with getPattern() [, description Unclosed character class and index 0; cause none"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u32-1644282a/observations.json)

### Variation · U32.2

The parser exception escapes → a request exception wraps it and names `(`.

Change only the pattern to `(`.

An unclosed group is a separate grammar error in Java regular expressions.

Falsifier — Only the bracket case is classified correctly or the diagnostic names the wrong pattern.

Alternative implementation — Only the bracket case is classified correctly or the diagnostic names the wrong pattern.

Distinguishing public observation — Change only the pattern to `(`. The parser exception escapes → a request exception wraps it and names `(`.

Independent control — U32.3 — Only the first fixture key matches the anchored expression.

Independent control — U32.3

- **parent** · finite original JVM · matched. {"return": "pattern (: throws java.util.regex.PatternSyntaxException with getPattern() (, description Unclosed group and index 1; cause none"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u32-1644282a/observations.json)
- **fix** · finite original JVM · matched. {"return": "pattern (: throws org.springframework.boot.actuate.endpoint.InvalidEndpointRequestException with message Failed to parse regular expression: ( and reason Invalid regular expression; cause java.util.regex.PatternSyntaxException with getPattern() (, description Unclosed group and index 1; cause none"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u32-1644282a/observations.json)

### Control · U32.3

On both revisions `sample` contributes only `demo.a`, with value `red`.

Pass `^demo[.]a$`.

Only the first fixture key matches the anchored expression.

Falsifier — Missing `demo.a`, an incorrect value or leakage of `demo.b`.

Alternative implementation — Missing `demo.a`, an incorrect value or leakage of `demo.b`.

Distinguishing public observation — Pass `^demo[.]a$`. On both revisions `sample` contributes only `demo.a`, with value `red`.

Independent control — Only the first fixture key matches the anchored expression.

Independent control — U32.3

- **parent** · finite original JVM · matched. {"return": "pattern ^demo[.]a$: returns sample {demo.a=String(3)=red}"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u32-1644282a/observations.json)
- **fix** · finite original JVM · matched. {"return": "pattern ^demo[.]a$: returns sample {demo.a=String(3)=red}"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u32-1644282a/observations.json)

### Challenge · U32.4

Both return only `demo.b=blue` then only `demo.a=red` on the successful calls. The intervening `[` is available directly → through the cause.

Reuse one endpoint for `^demo[.]b$`, `[`, then `^demo[.]a$`. Read `getPattern()` from the direct or wrapped parse failure.

Each request supplies its own pattern. The failure must describe its own input without changing the fixture.

Falsifier — A stale filter on the last call or a parser diagnostic that cannot recover `[`.

Alternative implementation — The endpoint could keep the last compiled filter, or a failed parse could leave state that changes the next report. One call per endpoint would show neither.

Distinguishing public observation — Call one endpoint three times, with `^demo[.]b$`, `[` and `^demo[.]a$`. Read the `sample` source of each report. For the failure record the thrown type, its cause, and `getPattern()`, the description and the index of the parser’s exception.

Independent control — U32.3 — Only the first fixture key matches the anchored expression.

Independent control — U32.3

- **parent** · finite original JVM · matched. {"return": "pattern ^demo[.]b$: returns sample {demo.b=String(4)=blue} | pattern [: throws java.util.regex.PatternSyntaxException with getPattern() [, description Unclosed character class and index 0; cause none | pattern ^demo[.]a$: returns sample {demo.a=String(3)=red}"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u32-1644282a/observations.json)
- **fix** · finite original JVM · matched. {"return": "pattern ^demo[.]b$: returns sample {demo.b=String(4)=blue} | pattern [: throws org.springframework.boot.actuate.endpoint.InvalidEndpointRequestException with message Failed to parse regular expression: [ and reason Invalid regular expression; cause java.util.regex.PatternSyntaxException with getPattern() [, description Unclosed character class and index 0; cause none | pattern ^demo[.]a$: returns sample {demo.a=String(3)=red}"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u32-1644282a/observations.json)

### Variation · U32.5

`[` gives a direct `PatternSyntaxException` → an `InvalidEndpointRequestException` caused by it. `^demo[.]a$` returns only `demo.a=red` on both.

Call `new EnvironmentEndpointWebExtension(endpoint, Show.ALWAYS, Set.of()).environment(SecurityContext.NONE, pattern)` with `[` and then with `^demo[.]a$`.

A web application reads the environment through this extension, which hands the pattern to the same parsing code of the endpoint.

Falsifier — The extension still lets the parser’s exception escape on the merge, or returns another report than the endpoint.

Alternative implementation — The merge could classify the failure on the endpoint’s own read operation alone. The web extension, which is what an HTTP request reaches, would then fail as before.

Distinguishing public observation — Call `new EnvironmentEndpointWebExtension(endpoint, Show.ALWAYS, Set.of()).environment(SecurityContext.NONE, pattern)` with `[` and then with `^demo[.]a$`. `[` gives a direct `PatternSyntaxException` → an `InvalidEndpointRequestException` caused by it. `^demo[.]a$` returns only `demo.a=red` on both.

Independent control — U32.3 — Only the first fixture key matches the anchored expression.

Independent control — U32.3

- **parent** · finite original JVM · matched. {"return": "pattern [: throws java.util.regex.PatternSyntaxException with getPattern() [, description Unclosed character class and index 0; cause none | pattern ^demo[.]a$: returns sample {demo.a=String(3)=red}"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u32-1644282a/observations.json)
- **fix** · finite original JVM · matched. {"return": "pattern [: throws org.springframework.boot.actuate.endpoint.InvalidEndpointRequestException with message Failed to parse regular expression: [ and reason Invalid regular expression; cause java.util.regex.PatternSyntaxException with getPattern() [, description Unclosed character class and index 0; cause none | pattern ^demo[.]a$: returns sample {demo.a=String(3)=red}"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u32-1644282a/observations.json)

### Challenge · U32.6

For `[` the handler lets a `PatternSyntaxException` through → it throws a `ResponseStatusException` with status `400 BAD_REQUEST` and reason `Invalid regular expression`, caused by the request exception. `^demo[.]a$` returns only `demo.a=red` on both.

Discover the endpoint and its web extension with `WebEndpointDiscoverer`, register them in a `WebMvcEndpointHandlerMapping` under `/actuator`, and call the handler registered for `GET /actuator/env` with a request double whose only parameter is `pattern`. Use `[` and then `^demo[.]a$`.

Spring MVC’s actuator adapter turns an `InvalidEndpointRequestException` into a bad-request response and passes any other exception on. This is the classification the pull request describes as 400 in place of 500.

Falsifier — The merged handler throws anything but a bad-request status exception for `[`, or the parent’s handler already classifies it.

Alternative implementation — The request exception could be lost on the way to the web adapter: wrapped by the reflective invocation, or thrown where the adapter does not catch it. The endpoint would then be right and the HTTP answer unchanged.

Distinguishing public observation — Discover the endpoint and its web extension with `WebEndpointDiscoverer`, register them in a `WebMvcEndpointHandlerMapping` under `/actuator`, and call the handler registered for `GET /actuator/env` with a request double whose only parameter is `pattern`. Use `[` and then `^demo[.]a$`. For `[` the handler lets a `PatternSyntaxException` through → it throws a `ResponseStatusException` with status `400 BAD_REQUEST` and reason `Invalid regular expression`, caused by the request exception. `^demo[.]a$` returns only `demo.a=red` on both.

Independent control — U32.3 — Only the first fixture key matches the anchored expression.

Independent control — U32.3

- **parent** · finite original JVM · matched. {"return": "pattern [: throws java.util.regex.PatternSyntaxException with getPattern() [, description Unclosed character class and index 0; cause none | pattern ^demo[.]a$: returns sample {demo.a=String(3)=red}"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u32-1644282a/observations.json)
- **fix** · finite original JVM · matched. {"return": "pattern [: throws org.springframework.boot.actuate.endpoint.web.servlet.AbstractWebMvcEndpointHandlerMapping$InvalidEndpointBadRequestException (a ResponseStatusException) with status 400 BAD_REQUEST and reason Invalid regular expression; cause org.springframework.boot.actuate.endpoint.InvalidEndpointRequestException with message Failed to parse regular expression: [ and reason Invalid regular expression; cause java.util.regex.PatternSyntaxException with getPattern() [, description Unclosed character class and index 0; cause none | pattern ^demo[.]a$: returns sample {demo.a=String(3)=red}"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u32-1644282a/observations.json)

## Preservation and coverage

Registered controls include U32.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 44.3 minutes after submission.

[`20261222-054808-boot-u31-u35-actuato-u32-1644282a` job specification](../../../../../jobs/2026/12/22/20261222-054808-boot-u31-u35-actuato-u32-1644282a.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261222-054808-boot-u31-u35-actuato-u32-1644282a/fresh-builds.json)

- fix spring-boot-3.5.14-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- fix spring-boot-actuator-3.5.14-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent spring-boot-3.5.14-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent spring-boot-actuator-3.5.14-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.

[Execution record and original classpath](runs/20261222-054808-boot-u31-u35-actuato-u32-1644282a/execution.json)

examples/621-boot-jersey-management-json/caller/PublicCaller.java (as of 34da303ab808), the fixture the brief names, reads a management endpoint at the boundary an application exposes. What is kept is that boundary: the thrown endpoint exception is inspected before any status code is inferred. Its HTTP transport, Jersey, Tomcat and beans are not used, and no observation or verdict of it is reused. Doubles.java is reused byte for byte from verification/projects/spring-projects/spring-boot/52524/4f67ceb843a890b56bf37cdcd0144729c1f553de-ada21161199a13bab8044c4898915f6f08af1ddc/public/caller/Doubles.java (registered at 47c473de4db4, SHA-256 21e5ab0b9b70): JDK dynamic proxies that answer false, zero, an empty container or null unless the caller says otherwise, so no mocking library and no agent runs in the observation JVM. Here one stands in for the servlet request of U32.6. Recorder.java is reused byte for byte from verification/projects/spring-projects/spring-boot/52179/686fa06c0e1d285a87dc13c8669f04b1fb7716f3-a6332d94a1f07bbe302db96c7e03022f95f238c9/public/caller/Recorder.java (registered at 94c1a335194c, SHA-256 b68e670b1c15): it writes a text with every character outside printable ASCII as its code unit, and a value with its class. The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the conditional buildSrc rule at setup.

[Job states, qualified conclusions and reproduction details](review.json)
