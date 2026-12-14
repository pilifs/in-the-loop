# Proof Workflow review

Spring Framework #37806 · Recover a fallback view after a publisher fails

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `598765ffabfb`.** The original JVM observation was `{"return": "initialNull=true dispatch=null resume=skipped status=400 fallback=1"}`.

**Landed revision `41da9d6b1dca`.** The original JVM observation was `{"return": "initialNull=true dispatch=/ resume=view=error reason=bad status=400 fallback=1"}`.

[Landed comparison](https://github.com/spring-projects/spring-framework/compare/598765ffabfb92a3228f99cacdcec726ee20dba0...41da9d6b1dca0936ba71ea60d5ef7512e95703c6) · [Submitted PR](https://github.com/spring-projects/spring-framework/pull/37806) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · W05.1

No dispatch on the signal → dispatch to `/`, view `error`, reason `bad`, status 400.

Signal `IllegalArgumentException("bad")` before any data.

The adapter must receive a `ModelAndView` to render the fallback. A status change alone cannot carry the model.

Falsifier — A missing dispatch, null view or dropped reason on the merge.

Alternative implementation — A missing dispatch, null view or dropped reason on the merge.

Distinguishing public observation — Signal `IllegalArgumentException("bad")` before any data. No dispatch on the signal → dispatch to `/`, view `error`, reason `bad`, status 400.

Independent control — W05.3 — Normal completion ends the empty body without an error handler.

Independent control — W05.3

- **parent** · finite original JVM · matched. {"return": "initialNull=true dispatch=null resume=skipped status=400 fallback=1"} [Evidence](runs/20261214-155830-spring-02-web-observ-w05-e3d2eadb/observations.json)
- **fix** · finite original JVM · matched. {"return": "initialNull=true dispatch=/ resume=view=error reason=bad status=400 fallback=1"} [Evidence](runs/20261214-155830-spring-02-web-observ-w05-e3d2eadb/observations.json)

### Variation · W05.2

No dispatch → `/` with view `error`, reason `late`, status 400.

Change only the exception message to `late`.

The provider projects the exact message for this request.

Falsifier — A stale reason or missing view.

Alternative implementation — A stale reason or missing view.

Distinguishing public observation — Change only the exception message to `late`. No dispatch → `/` with view `error`, reason `late`, status 400.

Independent control — W05.3 — Normal completion ends the empty body without an error handler.

Independent control — W05.3

- **parent** · finite original JVM · matched. {"return": "initialNull=true dispatch=null resume=skipped status=400 fallback=1"} [Evidence](runs/20261214-155830-spring-02-web-observ-w05-e3d2eadb/observations.json)
- **fix** · finite original JVM · matched. {"return": "initialNull=true dispatch=/ resume=view=error reason=late status=400 fallback=1"} [Evidence](runs/20261214-155830-spring-02-web-observ-w05-e3d2eadb/observations.json)

### Control · W05.3

Both dispatch to `/`, resume with null view and status 200, and invoke no fallback.

Complete the same sink empty without an error.

Normal completion ends the empty body without an error handler.

Falsifier — An error view appears or the normal completion stalls.

Alternative implementation — An error view appears or the normal completion stalls.

Distinguishing public observation — Complete the same sink empty without an error. Both dispatch to `/`, resume with null view and status 200, and invoke no fallback.

Independent control — Normal completion ends the empty body without an error handler.

Independent control — W05.3

- **parent** · finite original JVM · matched. {"return": "initialNull=true dispatch=/ resume=null status=200 fallback=0"} [Evidence](runs/20261214-155830-spring-02-web-observ-w05-e3d2eadb/observations.json)
- **fix** · finite original JVM · matched. {"return": "initialNull=true dispatch=/ resume=null status=200 fallback=0"} [Evidence](runs/20261214-155830-spring-02-web-observ-w05-e3d2eadb/observations.json)

### Challenge · W05.4

Both dispatch to `/`. The adapter throws `ServletException` carrying that object as cause → throws the identical original `IllegalArgumentException`.

Keep the original exception object but change the predicate to match only `IllegalStateException`.

The final landed test explicitly requires identity on an unmatched error. The earlier response error path wraps non-servlet exceptions.

Falsifier — A wrapper remains after the merge, a fallback runs, or the cause changes on the parent.

Alternative implementation — A fallback could set status 400 without dispatching a view. An unmatched failure could be wrapped again.

Distinguishing public observation — Read the dispatched path immediately after the synchronous signal, resume only on dispatch and compare the view, model, status, fallback count and exception identity.

Independent control — W05.3 — Normal completion ends the empty body without an error handler.

Independent control — W05.3

- **parent** · finite original JVM · matched. {"return": "initialNull=true dispatch=/ resume=jakarta.servlet.ServletException same=false cause=java.lang.IllegalArgumentException causeSame=true status=200 fallback=0"} [Evidence](runs/20261214-155830-spring-02-web-observ-w05-e3d2eadb/observations.json)
- **fix** · finite original JVM · matched. {"return": "initialNull=true dispatch=/ resume=java.lang.IllegalArgumentException same=true cause=null causeSame=false status=200 fallback=0"} [Evidence](runs/20261214-155830-spring-02-web-observ-w05-e3d2eadb/observations.json)

## Preservation and coverage

Registered controls include W05.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 79.7 minutes after submission.

[`20261214-155830-spring-02-web-observ-w05-e3d2eadb` job specification](../../../../../jobs/2026/12/14/20261214-155830-spring-02-web-observ-w05-e3d2eadb.json)

## Setup limitation

Building the caller classpath stopped before compilation. The receipt c968b51144b8 records no runtime scope of spring-test at the fix: it has spring-webmvc. The caller-runtime task explicitly built the public mocks with the same source pair and retained both scopes.

- [Original landed-tests receipt](../../../../../readiness/receipts/c968b51144b8c99251d950ada61a9878cc9094cdeee0c781e4e2cabcfd1be166.json)
- [Caller runtime with matching Spring Test](../../../../../readiness/receipts/a1c29dc8efac5f70ce765290245cdcc385fd48bc51503175347ac73f562210ce.json)

[Execution record and original classpath](runs/20261214-155830-spring-02-web-observ-w05-e3d2eadb/execution.json)

Adapt the request setup and error predicate from HandlerFunctionAdapterTests at 41da9d6b1dca. Use public servlet mocks and a fresh sink per invocation.

[Job states, qualified conclusions and reproduction details](review.json)
