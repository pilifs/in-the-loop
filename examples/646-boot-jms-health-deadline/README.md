# JMS health exposes the start deadline and cleanup after an early failure

An in-process connection records start, metadata, close and the watchdog thread. The oversized-duration control measures binding and representability.

Spring Boot PR #50957 compares first parent `9d472e84717a` with merge `42e725db10c0`. 5/6 registered predictions matched on both pins.

| Public history | Parent | Merge | Prediction on parent / merge |
|---|---|---|---|
| 100 ms timeout, delayed readiness | UP, provider=probe, start,ready,metadata,close | DOWN, provider=null, start,close,start-threw,close | matched / matched |
| Immediate readiness | UP, provider=probe, start,ready,metadata,close | UP, provider=probe, start,ready,metadata,close | matched / matched |
| Default timeout, delayed readiness | UP, provider=probe, start,ready,metadata,close | UP, provider=probe, start,ready,metadata,close | matched / matched |
| Zero timeout at startup | present, 0 connections | IllegalArgumentException, 0 connections, positive-duration diagnostic=true | matched / matched |
| Early JMS failure and delayed cleanup | DOWN, early error=true, closes 1 → 2, timeout warnings=1 | DOWN, early error=true, closes 1 → 2, timeout warnings=1 | matched / matched |
| Positive duration beyond signed nanoseconds | Indicator created=true, fits signed nanoseconds=false, 0 connections | Indicator created=true, fits signed nanoseconds=false, 0 connections | open / open |

With delayed readiness, the merged watchdog closed the connection at 105.43 ms and start threw at 105.60 ms. After an immediate provider error, health returned in about 3 ms on both revisions. The watchdog warned and closed again at 5,002.34 ms on the parent and 104.10 ms on the merge. Times are measured from entry into the provider’s start method.

The parent contributor constructs the indicator with the connection factory alone. On that revision the configured duration cannot affect a healthy provider under the same schedule. The exact worker outcome at the large duration remains unmeasured.

The archived comparison verifies the collected measurement. The job manifest supplies the offline readiness view for the original caller.

[Caller](../../verification/merged-pr-links/t01-t10/callers/T09/PublicCaller.java) · [Original measurements](../../verification/merged-pr-links/t01-t10/measurements/T09.json) · [Reproduction job](../../verification/jobs/2026/11/29/20261129-214500-boot-t-public-t09-878376f3.json) · [Brief](../../llm-dlc/loops/spring-boot-merged-pr-links-t01-t10-brief.md) · [Merged PR](https://github.com/spring-projects/spring-boot/pull/50957)
