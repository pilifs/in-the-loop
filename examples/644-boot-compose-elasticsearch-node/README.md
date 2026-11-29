# The registered Elasticsearch Compose factory returns the mapped node

The loader reads the real factory registrations. Service metadata is in memory. The transplanted upstream predicate test also passed on the parent.

Spring Boot PR #50119 compares first parent `1e58a6e711e4` with merge `52e0d7e2338c`. 4/4 registered predictions matched on both pins.

| Public history | Parent | Merge | Prediction on parent / merge |
|---|---|---|---|
| Elastic namespaced image | absent | es.test,19200,HTTP,elastic,null (1 node) | matched / matched |
| Tag-only change | absent | es.test,19200,HTTP,elastic,null (1 node) | matched / matched |
| Previously supported official image | es.test,19200,HTTP,elastic,null (1 node) | es.test,19200,HTTP,elastic,null (1 node) | matched / matched |
| Explicit unrelated connection label | absent | absent | matched / matched |

The registered product factory returned one HTTP node at es.test:19200 for both new image tags on the merge. An explicit unrelated label suppressed the match on both revisions. The transplanted predicate test passed on the parent.

The archived comparison verifies the collected measurement. The job manifest supplies the offline readiness view for the original caller.

[Caller](../../verification/merged-pr-links/t01-t10/callers/T07/PublicCaller.java) · [Original measurements](../../verification/merged-pr-links/t01-t10/measurements/T07.json) · [Reproduction job](../../verification/jobs/2026/11/29/20261129-214500-boot-t-public-t07-5593c47c.json) · [Brief](../../llm-dlc/loops/spring-boot-merged-pr-links-t01-t10-brief.md) · [Merged PR](https://github.com/spring-projects/spring-boot/pull/50119)
