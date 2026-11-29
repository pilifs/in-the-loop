# Span-start baggage and incoming remote baggage reach different observations

Reads named attributes on ended native spans and the actual parent of an exported server span. Each trial starts with an empty ambient context.

Spring Boot PR #51656 compares first parent `924d10733e3c` with merge `1dab448cc973`. 5/5 registered predictions matched on both pins.

| Public history | Parent | Merge | Prediction on parent / merge |
|---|---|---|---|
| Baggage current before start | t1=null, other=null | t1=v1, other=null | matched / matched |
| Baggage current only after start | t1=null, other=null | t1=null, other=null | matched / matched |
| No selected tag field | t1=null, other=null | t1=null, other=null | matched / matched |
| User processor selects other | t1=null, other=v2 | t1=null, other=v2 | matched / matched |
| Incoming W3C server span | t1=null, other=null, remote parent=true, SERVER | t1=null, other=null, remote parent=true, SERVER | matched / matched |

The merged native span picked up baggage current before span start. The exported server span retained its remote parent on both pins and had neither attribute.

The archived comparison verifies the collected measurement. The job manifest supplies the offline readiness view for the original caller.

[Caller](../../verification/merged-pr-links/t01-t10/callers/T04/PublicCaller.java) · [Original measurements](../../verification/merged-pr-links/t01-t10/measurements/T04.json) · [Reproduction job](../../verification/jobs/2026/11/29/20261129-214500-boot-t-public-t04-8732eff1.json) · [Brief](../../llm-dlc/loops/spring-boot-merged-pr-links-t01-t10-brief.md) · [Merged PR](https://github.com/spring-projects/spring-boot/pull/51656)
