# OTLP aggregation temporality follows the first bound property source

The consumer reads the exporter configuration on the original Boot 3.1 build. A measurement export and a collector are outside this comparison.

Spring Boot PR #34958 compares first parent `d4980ea9931c` with merge `5d49889bfde4`. 4/4 registered predictions matched on both pins.

| Public history | Parent | Merge | Prediction on parent / merge |
|---|---|---|---|
| Delta source first | CUMULATIVE, http://localhost:4318/v1/metrics | DELTA, http://localhost:4318/v1/metrics | matched / matched |
| Cumulative source first | CUMULATIVE, http://localhost:4318/v1/metrics | CUMULATIVE, http://localhost:4318/v1/metrics | matched / matched |
| No temporality in either source | CUMULATIVE, http://localhost:4318/v1/metrics | CUMULATIVE, http://localhost:4318/v1/metrics | matched / matched |
| Change only the lower-priority value | CUMULATIVE, http://localhost:4318/v1/metrics, same as first=true | DELTA, http://localhost:4318/v1/metrics, same as first=true | matched / matched |

With delta first the public exporter changed from CUMULATIVE to DELTA. Reversing the sources preserved CUMULATIVE on both pins and the export URL stayed fixed.

The archived comparison verifies the collected measurement. The job manifest supplies the offline readiness view for the original caller.

[Caller](../../verification/merged-pr-links/t01-t10/callers/T08/PublicCaller.java) · [Original measurements](../../verification/merged-pr-links/t01-t10/measurements/T08.json) · [Reproduction job](../../verification/jobs/2026/11/29/20261129-214500-boot-t-public-t08-c865318e.json) · [Brief](../../llm-dlc/loops/spring-boot-merged-pr-links-t01-t10-brief.md) · [Merged PR](https://github.com/spring-projects/spring-boot/pull/34958)
