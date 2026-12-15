# Empty and omitted comment prefixes

The [parent builder](https://github.com/spring-projects/spring-batch/blob/5ee6699ce3197878daa2ae0de18fd3b1d5958d4b/spring-batch-infrastructure/src/main/java/org/springframework/batch/item/file/builder/FlatFileItemReaderBuilder.java#L513-L520) leaves the reader's initial prefix in place when the list is empty. The [landing](https://github.com/spring-projects/spring-batch/blob/e5855c7e6bfb70ed7aea359c8a297dd87a4e9b23/spring-batch-infrastructure/src/main/java/org/springframework/batch/item/file/builder/FlatFileItemReaderBuilder.java#L511-L519) passes the empty array through. The mapper records the text and physical line before returning that text. Each item, EOF and successful close are recorded separately. Explicit `#` still skips the first line while leaving the second at its original index.

The build starts from the pinned builder source and compiles its transitive Batch sources, 46 class files per pin. Spring Context 5.2.0.RELEASE brings the corresponding Spring libraries. Only the builder and its two nested builders differ in the two Batch archives. The direct reader's initial prefix is outside the builder claim.

## First stops and useful retries

1. The original Gradle build stopped resolving `io.spring.gradle:spring-io-plugin:0.0.5.RELEASE`. The public sources returned no artifact and the two Spring release endpoints required authentication. A verified copy of the plugin and its dependencies would permit another [original build attempt](../../../../../results/2026/12/14/20261214-211302-resolve-490f15a0c683-j10-build-the-jars/result.json).
2. The release matcher tried to read the mirror relative to its empty job home. Git exited 128 before any source comparison. The absence of a release result tells us nothing about whether a candidate matches. A retry needs the pinned mirror available in the matcher’s own view. [Parent first match](../../../../../results/2026/12/14/20261214-210208-spring-04-batch-pin-released-j10-parent-2d8aa400/logs/1-match.log) · [Parent second match](../../../../../results/2026/12/14/20261214-210208-spring-04-batch-pin-released-j10-parent-9c907795/logs/1-match.log) · [Landing first match](../../../../../results/2026/12/14/20261214-210208-spring-04-batch-pin-released-j10-259cdca6/logs/1-match.log) · [Landing second match](../../../../../results/2026/12/14/20261214-210208-spring-04-batch-pin-released-j10-4b9b72a6/logs/1-match.log).
3. The supplemental [reader source task](../../../../../setups/spring-04-batch/reader_sources.py) uses each pinned Gradle distribution only to resolve external libraries. It compiles with JDK 8 from the original revision and rejects dependencies supplying Batch classes. Neither the original build plugins nor the upstream tests ran. [Readiness operation](../../../../../readiness/cedb4c674e17034eb6ea6a2949608658607a2fe0c14927e54614815090bbfc92.json) · [Setup record](../../../../../setups/spring-04-batch/setup-record.md).
4. The [first publication check](first-publication-stop.json) treated the dependency providers on the explicit launch order as if they had to be project JARs. The first JVM run checked their load origins. The class check binds the caller and Batch providers by exact class bytes. Both launch orders came from `jobs/classpath.py write` on the same receipt.

## Evidence across the two registrations

[First plan](plan-revisions/frozen.json) · [First histories](first-registration/comparison.json) · [First launch](first-registration/runtime.json) · [First JVM readbacks](runs/20261215-000136-spring-04-batch-obse-j10-8cdb6be1/observations.json) · [Plan revision](plan-revisions/1.json) · [Current plan](plan.json)

The initial check required the recorded origin for each selected provider. The table identifies supporting classes on the first launch. Positions start at zero. The digests of each external class file agree across the pair.

| Supporting class | Position | SHA-256 of the class |
|---|---:|---|
| `org.springframework.core.io.ByteArrayResource` | 5 | `822af7d5e7c00a0b39be5af787c4aa70a1e3281a7f0bd4daad1bbcafa609d0af` |

The follow-up requires the same compiled caller bytes as the first execution. The input histories, independent control, expected values and falsifiers were kept unchanged. The [deployment](original-deployment.json) lists each archive in order with its digest.
