# Proof Workflow review

Cancel synchronously inside onSubscribe before refCount(1) can connect

[Previous assessment](../../../../../../../experiments/java-pr-proof-transfer-20/reviews/18.md)

**Primary intent — the merge behaves as predicted; the parent did not behave as predicted.** First-parent pins only. The unresolved aggregate patch, multiple actors, stress and all schedules remain open.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `23630dfe55bc`.** The registered finite prediction was refuted. The original JVM observation was `{"return": "cancel returned connect next active disposed active disposed"}`.

**Landed revision `4879646289ba`.** The registered finite prediction was established. The original JVM observation was `{"return": "cancel returned next connect active disconnect disposed connect active disconnect disposed"}`.

[Landed comparison](https://github.com/reactor/reactor-core/compare/23630dfe55bc874ff4e2f375f04380d228f8ec46...4879646289bab14c87c9704fa518b1f1cd55152a) · [Submitted PR](https://github.com/reactor/reactor-core/pull/4440) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · early

The parent reaches upstream and cancels it. The fix avoids that connection. Later ordinary cycles still balance.

One cancel inside hookOnSubscribe, then two ordinary subscriptions closed after subscribe returns.

A subscriber that cancels before connection leaves no active demand. Record actual upstream subscribe and cancel callbacks separately.

Falsifier — Both connect, neither connects, callbacks are unbalanced, or either later cycle fails.

Alternative implementation — Both connect, neither connects, callbacks are unbalanced, or either later cycle fails.

Distinguishing public observation — One cancel inside hookOnSubscribe, then two ordinary subscriptions closed after subscribe returns.

Independent control — Both original deployments connect and disconnect once per complete cycle.

Independent control — cycles

- **parent** · finite original JVM · unexpected difference. {"return": "cancel returned connect next active disposed active disposed"} [Evidence](runs/20261213-144200-backlog-13-retained-4440-21241692/observations.json)
- **fix** · finite original JVM · matched. {"return": "cancel returned next connect active disconnect disposed connect active disconnect disposed"} [Evidence](runs/20261213-144200-backlog-13-retained-4440-21241692/observations.json)

### Control · cycles

Both original deployments connect and disconnect once per complete cycle.

Two sequential subscription and disposal cycles.

Each disposal follows one live connection, as in the original P18 control.

Falsifier — A missing or extra connection or disconnection.

Alternative implementation — A missing or extra connection or disconnection.

Distinguishing public observation — Two sequential subscription and disposal cycles.

Independent control — Both original deployments connect and disconnect once per complete cycle.

Independent control — cycles

- **parent** · finite original JVM · matched. {"return": "connect active disconnect disposed connect active disconnect disposed"} [Evidence](runs/20261213-144200-backlog-13-retained-4440-21241692/observations.json)
- **fix** · finite original JVM · matched. {"return": "connect active disconnect disposed connect active disconnect disposed"} [Evidence](runs/20261213-144200-backlog-13-retained-4440-21241692/observations.json)

## Preservation and coverage

Registered controls include cycles.

The finite observations recorded 1 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 30.4 minutes after submission.

[`20261213-144200-backlog-13-retained-4440-21241692` job specification](../../../../../../../jobs/2026/12/13/20261213-144200-backlog-13-retained-4440-21241692.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261213-144200-backlog-13-retained-4440-21241692/fresh-builds.json)

- fix reactor-core-3.8.10-SNAPSHOT.jar: changed META-INF/MANIFEST.MF
- parent reactor-core-3.8.10-SNAPSHOT.jar: changed META-INF/MANIFEST.MF

[Execution record and original classpath](runs/20261213-144200-backlog-13-retained-4440-21241692/execution.json)

Transfer-20 P18 observed two complete cycles. A single actor now cancels during subscription and then repeats those cycles.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
