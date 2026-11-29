# Console colors preserve option order across two logging backends

Two foregrounds in an INFO event make order visible. A parent-compiled Logback subclass supplies a marker through the original protected overload.

Spring Boot PR #49285 compares first parent `bd663c155165` with merge `bf1b0f6e32a9`. 5/5 registered predictions matched on both pins.

| Public history | Parent | Merge | Prediction on parent / merge |
|---|---|---|---|
| Red then blue | ESC[32minESC[0;39m | ESC[31;34minESC[0;39m | matched / matched |
| Blue then red | ESC[32minESC[0;39m | ESC[34;31minESC[0;39m | matched / matched |
| Single red | ESC[31minESC[0;39m | ESC[31minESC[0;39m | matched / matched |
| Logback layout, red then blue | ESC[31minESC[0;39m | ESC[31;34minESC[0;39m | matched / matched |
| Existing single-style subclass | marker | ESC[31minESC[0;39m | matched / matched |

The single-red subclass emitted its marker on the parent and Boot's ordinary ANSI sequence on the merge. Reversing two colors reversed the merged escape sequence.

The archived comparison verifies the collected measurement. The job manifest supplies the offline readiness view for the original caller.

[Caller](../../verification/merged-pr-links/t01-t10/callers/T01/PublicCaller.java) · [Original measurements](../../verification/merged-pr-links/t01-t10/measurements/T01.json) · [Reproduction job](../../verification/jobs/2026/11/29/20261129-214500-boot-t-public-t01-f8ef7081.json) · [Brief](../../llm-dlc/loops/spring-boot-merged-pr-links-t01-t10-brief.md) · [Merged PR](https://github.com/spring-projects/spring-boot/pull/49285)
