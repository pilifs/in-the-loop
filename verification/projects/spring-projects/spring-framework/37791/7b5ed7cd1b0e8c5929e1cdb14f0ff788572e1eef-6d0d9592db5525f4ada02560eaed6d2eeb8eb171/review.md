# Proof Workflow review

Spring Framework #37791 · Restore the caller’s request context after MockMvc failure

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `7b5ed7cd1b0e`.** The original JVM observation was `{"return": "calls=1 current=true result=java.lang.IllegalStateException same=true cause=null after=first"}`.

**Landed revision `6d0d9592db55`.** The original JVM observation was `{"return": "calls=1 current=true result=java.lang.IllegalStateException same=true cause=null after=sentinel"}`.

[Landed comparison](https://github.com/spring-projects/spring-framework/compare/7b5ed7cd1b0e8c5929e1cdb14f0ff788572e1eef...6d0d9592db5525f4ada02560eaed6d2eeb8eb171) · [Submitted PR](https://github.com/spring-projects/spring-framework/pull/37791) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · W06.1

Both propagate that exception. The failed request remains bound → the sentinel is restored.

Throw the precreated exception in `alwaysDo`.

The callback runs inside the request scope. Its exceptional exit must end that scope.

Falsifier — The caller sees the failed request or a cleared holder in place of the sentinel on the merge.

Alternative implementation — The caller sees the failed request or a cleared holder in place of the sentinel on the merge.

Distinguishing public observation — Throw the precreated exception in `alwaysDo`. Both propagate that exception. The failed request remains bound → the sentinel is restored.

Independent control — W06.3 — Restoring too early hides the active request from result actions.

Independent control — W06.3

- **parent** · finite original JVM · matched. {"return": "calls=1 current=true result=java.lang.IllegalStateException same=true cause=null after=first"} [Evidence](runs/20261214-155830-spring-02-web-observ-w06-64bbbaa0/observations.json)
- **fix** · finite original JVM · matched. {"return": "calls=1 current=true result=java.lang.IllegalStateException same=true cause=null after=sentinel"} [Evidence](runs/20261214-155830-spring-02-web-observ-w06-64bbbaa0/observations.json)

### Variation · W06.2

Same exception on both. The failed request remains bound → no binding remains.

Change only the initial binding to absent via `resetRequestAttributes()`.

With no prior value, restoring the caller means returning null.

Falsifier — Any new binding survives the failure on the merge.

Alternative implementation — Any new binding survives the failure on the merge.

Distinguishing public observation — Change only the initial binding to absent via `resetRequestAttributes()`. Same exception on both. The failed request remains bound → no binding remains.

Independent control — W06.3 — Restoring too early hides the active request from result actions.

Independent control — W06.3

- **parent** · finite original JVM · matched. {"return": "calls=1 current=true result=java.lang.IllegalStateException same=true cause=null after=first"} [Evidence](runs/20261214-155830-spring-02-web-observ-w06-64bbbaa0/observations.json)
- **fix** · finite original JVM · matched. {"return": "calls=1 current=true result=java.lang.IllegalStateException same=true cause=null after=absent"} [Evidence](runs/20261214-155830-spring-02-web-observ-w06-64bbbaa0/observations.json)

### Control · W06.3

Both record the current request inside the callback, return `OK` and expose the original sentinel afterwards.

Keep the sentinel and let the callback return normally.

Restoring too early hides the active request from result actions.

Falsifier — Callback sees the sentinel or caller sees the request after normal return.

Alternative implementation — Callback sees the sentinel or caller sees the request after normal return.

Distinguishing public observation — Keep the sentinel and let the callback return normally. Both record the current request inside the callback, return `OK` and expose the original sentinel afterwards.

Independent control — Restoring too early hides the active request from result actions.

Independent control — W06.3

- **parent** · finite original JVM · matched. {"return": "calls=1 current=true result=200 OK after=sentinel"} [Evidence](runs/20261214-155830-spring-02-web-observ-w06-64bbbaa0/observations.json)
- **fix** · finite original JVM · matched. {"return": "calls=1 current=true result=200 OK after=sentinel"} [Evidence](runs/20261214-155830-spring-02-web-observ-w06-64bbbaa0/observations.json)

### Challenge · W06.4

Both see the second request inside its action. The second call restores the first failed request → restores the original sentinel.

Following the intent failure, perform a successful `GET /` on a second standalone instance on that thread without rebinding.

A successful nested scope should restore exactly the state it inherited.

Falsifier — The second action sees stale attributes, or its return loses the sentinel on the merge.

Alternative implementation — A successful second call could hide the stale binding during dispatch and put it back on return.

Distinguishing public observation — Check exception identity, the request inside each result action and the inherited binding after each perform without rebinding.

Independent control — W06.3 — Restoring too early hides the active request from result actions.

Independent control — W06.3

- **parent** · finite original JVM · matched. {"return": "calls=1 current=true result=java.lang.IllegalStateException same=true cause=null after=first / calls=1 current=true result=200 OK distinct=true after=first"} [Evidence](runs/20261214-155830-spring-02-web-observ-w06-64bbbaa0/observations.json)
- **fix** · finite original JVM · matched. {"return": "calls=1 current=true result=java.lang.IllegalStateException same=true cause=null after=sentinel / calls=1 current=true result=200 OK distinct=true after=sentinel"} [Evidence](runs/20261214-155830-spring-02-web-observ-w06-64bbbaa0/observations.json)

## Preservation and coverage

Registered controls include W06.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 11.3 minutes after submission.

[`20261214-155830-spring-02-web-observ-w06-64bbbaa0` job specification](../../../../../jobs/2026/12/14/20261214-155830-spring-02-web-observ-w06-64bbbaa0.json)

[Execution record and original classpath](runs/20261214-155830-spring-02-web-observ-w06-64bbbaa0/execution.json)

Fresh fixture. Only the Spring build profile was reused, with no previous verdict.

[Job states, qualified conclusions and reproduction details](review.json)
