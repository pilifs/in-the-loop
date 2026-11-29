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

With a one-second readiness delay, the parent reported UP and the 100 ms merged watchdog closed the connection before readiness. Both revisions closed twice and logged a timeout after an early failure. The oversized-duration control stops after context construction.

The accepted duration exceeds the nanosecond representation. The worker outcome is left open.

The archived comparison verifies the collected measurement. The job manifest supplies the offline readiness view for the original caller.

[Caller](../../verification/merged-pr-links/t01-t10/callers/T09/PublicCaller.java) · [Original measurements](../../verification/merged-pr-links/t01-t10/measurements/T09.json) · [Reproduction job](../../verification/jobs/2026/11/29/20261129-214500-boot-t-public-t09-6023fd81.json) · [Brief](../../llm-dlc/loops/spring-boot-merged-pr-links-t01-t10-brief.md) · [Merged PR](https://github.com/spring-projects/spring-boot/pull/50957)
