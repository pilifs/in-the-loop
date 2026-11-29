# Servlet and reactive contexts select the application session timeout

Uses a non-primary provider, a WAR servlet context and a separate reactive context. The transplanted JDBC test also passed on the parent.

Spring Boot PR #49883 compares first parent `c44336780d96` with merge `e328ca98c0ec`. 4/4 registered predictions matched on both pins.

| Public history | Parent | Merge | Prediction on parent / merge |
|---|---|---|---|
| WAR provider, 4 s | 2 provider(s), NoUniqueBeanDefinitionException | 1 provider(s), user, 4 s | matched / matched |
| WAR provider, 9 s | 2 provider(s), NoUniqueBeanDefinitionException | 1 provider(s), user, 9 s | matched / matched |
| WAR default, with and without session property | 60 s / null (1 / 1 providers) | 60 s / null (1 / 1 providers) | matched / matched |
| Reactive provider, 4 s | 2 provider(s), NoUniqueBeanDefinitionException | 1 provider(s), user, 4 s | matched / matched |

The transplanted JDBC test passed on the parent. Direct WAR and reactive lookups were ambiguous there. On the merge each selected the supplied bean by identity.

The archived comparison verifies the collected measurement. The job manifest supplies the offline readiness view for the original caller.

[Caller](../../verification/merged-pr-links/t01-t10/callers/T03/PublicCaller.java) · [Original measurements](../../verification/merged-pr-links/t01-t10/measurements/T03.json) · [Reproduction job](../../verification/jobs/2026/11/29/20261129-214500-boot-t-public-t03-c5611542.json) · [Brief](../../llm-dlc/loops/spring-boot-merged-pr-links-t01-t10-brief.md) · [Merged PR](https://github.com/spring-projects/spring-boot/pull/49883)
