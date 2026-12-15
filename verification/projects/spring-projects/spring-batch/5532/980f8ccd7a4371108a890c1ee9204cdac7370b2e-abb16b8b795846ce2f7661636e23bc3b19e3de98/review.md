# Proof Workflow review

Spring Batch #5532 · Deliver skip callbacks to an annotation-only listener

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `980f8ccd7a43`.** The original JVM observation was `{"return": "COMPLETED skips=3 (1,1,1) written=[] events=[]"}`.

**Landed revision `abb16b8b7958`.** The original JVM observation was `{"return": "COMPLETED skips=3 (1,1,1) written=[] events=[read(R), process(P,P), write(W,W)]"}`.

[Landed comparison](https://github.com/spring-projects/spring-batch/compare/980f8ccd7a4371108a890c1ee9204cdac7370b2e...abb16b8b795846ce2f7661636e23bc3b19e3de98) · [Submitted PR](https://github.com/spring-projects/spring-batch/pull/5532) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · J08.1

Both finish `COMPLETED` with three skips. Callback log `[]` → `[read(R),process(P,P),write(W,W)]`.

Consume `[R,P,W]` then EOF.

The source sequence fixes failure phase and message. A chunk size of one serializes the observations.

Falsifier — Skipped counts agree but an event is absent, duplicated or misattributed.

Alternative implementation — Skipped counts agree but an event is absent, duplicated or misattributed.

Distinguishing public observation — Consume `[R,P,W]` then EOF. Both finish `COMPLETED` with three skips. Callback log `[]` → `[read(R),process(P,P),write(W,W)]`.

Independent control — J08.3 — Consume `[A,B]` with no failures. Neither item met a skip condition.

Independent control — J08.3

- **parent** · finite original JVM · matched. {"return": "COMPLETED skips=3 (1,1,1) written=[] events=[]"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j08-a1bd335c/observations.json)
- **fix** · finite original JVM · matched. {"return": "COMPLETED skips=3 (1,1,1) written=[] events=[read(R), process(P,P), write(W,W)]"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j08-a1bd335c/observations.json)

### Variation · J08.2

Both complete with three skips. `[]` → `[write(W,W),process(P,P),read(R)]`.

Reverse only the tokens to `[W,P,R]`.

Single-item execution preserves encounter order even when phases reverse.

Falsifier — An order fixed by annotation type or a dropped final read skip.

Alternative implementation — An order fixed by annotation type or a dropped final read skip.

Distinguishing public observation — Reverse only the tokens to `[W,P,R]`. Both complete with three skips. `[]` → `[write(W,W),process(P,P),read(R)]`.

Independent control — J08.3 — Consume `[A,B]` with no failures. Neither item met a skip condition.

Independent control — J08.3

- **parent** · finite original JVM · matched. {"return": "COMPLETED skips=3 (1,1,1) written=[] events=[]"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j08-a1bd335c/observations.json)
- **fix** · finite original JVM · matched. {"return": "COMPLETED skips=3 (1,1,1) written=[] events=[write(W,W), process(P,P), read(R)]"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j08-a1bd335c/observations.json)

### Control · J08.3

Both complete, write `[A,B]` in order, report zero skips and emit no skip events.

Consume `[A,B]` with no failures.

Neither item met a skip condition.

Falsifier — A false callback or a lost successful item.

Alternative implementation — A false callback or a lost successful item.

Distinguishing public observation — Consume `[A,B]` with no failures. Both complete, write `[A,B]` in order, report zero skips and emit no skip events.

Independent control — Consume `[A,B]` with no failures. Neither item met a skip condition.

Independent control — J08.3

- **parent** · finite original JVM · matched. {"return": "COMPLETED skips=0 (0,0,0) written=[A, B] events=[]"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j08-a1bd335c/observations.json)
- **fix** · finite original JVM · matched. {"return": "COMPLETED skips=0 (0,0,0) written=[A, B] events=[]"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j08-a1bd335c/observations.json)

### Challenge · J08.4

Every run completes with three skips. Each parent log is empty. Each merge log contains only its own corresponding event from intent, once.

On `[R,P,W]`, run three fresh steps, each with just one of the three annotated methods.

One recognized method can enable a proxy for all methods. Isolating each one tests independent discovery.

Falsifier — The three-method case works but any single annotation stays silent.

Alternative implementation — The three-method case works but any single annotation stays silent.

Distinguishing public observation — On `[R,P,W]`, run three fresh steps, each with just one of the three annotated methods. Every run completes with three skips. Each parent log is empty. Each merge log contains only its own corresponding event from intent, once.

Independent control — J08.3 — Consume `[A,B]` with no failures. Neither item met a skip condition.

Independent control — J08.3

- **parent** · finite original JVM · matched. {"return": "R=COMPLETED skips=3 (1,1,1) written=[] events=[] / P=COMPLETED skips=3 (1,1,1) written=[] events=[] / W=COMPLETED skips=3 (1,1,1) written=[] events=[]"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j08-a1bd335c/observations.json)
- **fix** · finite original JVM · matched. {"return": "R=COMPLETED skips=3 (1,1,1) written=[] events=[read(R)] / P=COMPLETED skips=3 (1,1,1) written=[] events=[process(P,P)] / W=COMPLETED skips=3 (1,1,1) written=[] events=[write(W,W)]"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j08-a1bd335c/observations.json)

## Preservation and coverage

Registered controls include J08.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 27.3 minutes after submission.

[`20261215-000136-spring-04-batch-obse-j08-a1bd335c` job specification](../../../../../jobs/2026/12/15/20261215-000136-spring-04-batch-obse-j08-a1bd335c.json)

[Execution record and original classpath](runs/20261215-000136-spring-04-batch-obse-j08-a1bd335c/execution.json)

Fresh caller and inputs. No earlier verdict or caller reused. The material comes from verification/setups/spring-04-batch at e1514b7bc219.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
