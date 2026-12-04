# Proof Workflow review

Check ordinary HashedWheelTimer submission, stop ownership and cleanup on both revisions.

**Primary intent — open on both revisions.** The ordinary two-revision recorder does not observe rejection and the pending counter within the overlap.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `45042366d326`.** Open. The ordinary two-revision recorder does not observe rejection and the pending counter within the overlap.

**Landed revision `751a5edc226a`.** Open. The ordinary two-revision recorder does not observe rejection and the pending counter within the overlap.

[Landed comparison](https://github.com/netty/netty/compare/45042366d326714decc35516aa458d0da57ec8a3...751a5edc226a9cc40eff7a8a550d42ae0463f75c) · [Submitted PR](https://github.com/netty/netty/pull/17610) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Preservation · ordinary

Exactly one queued handle is returned by identity and the task does not run.

Submit one distant task on a new timer, read pending before stop, and take back the unprocessed handles.

Independent checks use the identity of the submitted handle, the stop result, and a task execution counter.

Falsifier — A different registered return field on either revision or failure of the independently observed empty control.

Independent control — empty

- **parent** · finite original JVM · matched. {"return": "pendingBeforeStop=1|returned=true|size=1|fired=0"} [Evidence](runs/20261203-121500-verification-intake-netty-17610-5944f34d/observations.json)
- **fix** · finite original JVM · matched. {"return": "pendingBeforeStop=1|returned=true|size=1|fired=0"} [Evidence](runs/20261203-121500-verification-intake-netty-17610-5944f34d/observations.json)

### Control · empty

No handle or expiration is observed.

Start and stop an empty timer; count returned handles and callbacks.

Independent checks use the identity of the submitted handle, the stop result, and a task execution counter.

Falsifier — A different registered return field on either revision or failure of the independently observed empty control.

Independent control — empty

- **parent** · finite original JVM · matched. {"return": "unprocessed=0|fired=0"} [Evidence](runs/20261203-121500-verification-intake-netty-17610-5944f34d/observations.json)
- **fix** · finite original JVM · matched. {"return": "unprocessed=0|fired=0"} [Evidence](runs/20261203-121500-verification-intake-netty-17610-5944f34d/observations.json)

### Intent · overlap

On the fixed implementation a rejected submission leaves no pending handle.

Submission interrupted by shutdown.

Independent checks use the identity of the submitted handle, the stop result, and a task execution counter.

Falsifier — An in-domain outcome contrary to the registered statement.

Independent control — empty

- **parent** · open · open. The ordinary two-revision recorder does not observe rejection and the pending counter within the overlap.
- **fix** · open · open. The ordinary two-revision recorder does not observe rejection and the pending counter within the overlap.

### General obligation · schedules

Timer admission preserves lifecycle accounting across all schedules.

All supported thread histories.

Independent checks use the identity of the submitted handle, the stop result, and a task execution counter.

Falsifier — An in-domain outcome contrary to the registered statement.

Independent control — empty

- **parent** · open · open. No complete implementation schedule model has been registered.
- **fix** · open · open. No complete implementation schedule model has been registered.

## Preservation and coverage

Registered controls include empty.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 47.3 minutes after submission.

[`20261203-121500-verification-intake-netty-17610-5944f34d` job specification](../../../../../jobs/2026/12/03/20261203-121500-verification-intake-netty-17610-5944f34d.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261203-121500-verification-intake-netty-17610-5944f34d/fresh-builds.json)

- fix netty-common-4.2.19.Final-SNAPSHOT.jar: changed META-INF/io.netty.versions.properties
- parent netty-common-4.2.19.Final-SNAPSHOT.jar: changed META-INF/io.netty.versions.properties

[Execution record and original classpath](runs/20261203-121500-verification-intake-netty-17610-5944f34d/execution.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
