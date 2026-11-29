# Bound elapsed-time budgets reach the retry policy factory

Reads the policy supplied to the consumer and the builder passed to a custom factory. The experiment uses no clock or scheduler.

Spring Boot PR #50891 compares first parent `e7741bf1522e` with merge `39bc9e91db80`. 4/4 registered predictions matched on both pins.

| Public history | Parent | Merge | Prediction on parent / merge |
|---|---|---|---|
| Bind 250 ms | policy 0 ms | policy 250 ms | matched / matched |
| Bind 750 ms | policy 0 ms | policy 750 ms | matched / matched |
| Framework default | policy 0 ms, independent default 0 ms | policy 0 ms, independent default 0 ms | matched / matched |
| Factory capture and 2 s override | builder 0 ms, policy 2000 ms | builder 250 ms, policy 2000 ms | matched / matched |

The unconfigured policy stayed unlimited on both pins. The custom factory saw the bound merged budget and still replaced it with two seconds.

The archived comparison verifies the collected measurement. The job manifest supplies the offline readiness view for the original caller.

[Caller](../../verification/merged-pr-links/t01-t10/callers/T02/PublicCaller.java) · [Original measurements](../../verification/merged-pr-links/t01-t10/measurements/T02.json) · [Reproduction job](../../verification/jobs/2026/11/29/20261129-214500-boot-t-public-t02-b76bc853.json) · [Brief](../../llm-dlc/loops/spring-boot-merged-pr-links-t01-t10-brief.md) · [Merged PR](https://github.com/spring-projects/spring-boot/pull/50891)
