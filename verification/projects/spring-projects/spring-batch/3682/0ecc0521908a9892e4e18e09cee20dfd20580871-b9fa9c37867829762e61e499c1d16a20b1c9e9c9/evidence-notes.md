# Restart from the saved context

The [landed direct constructor](https://github.com/spring-projects/spring-batch/blob/b9fa9c37867829762e61e499c1d16a20b1c9e9c9/spring-batch-infrastructure/src/main/java/org/springframework/batch/item/json/JsonItemReader.java#L68-L75) assigns the default context prefix. The parent opens the underlying resource before it tries to look up the key, so the caller closes even after an opening error. The parent saved no checkpoint for an unnamed reader. Both versions used only the explicit key when given `importA`.

The caller reads the actual integer from the fixed key. It closes the first reader and passes the untouched context into `open` on a new reader with its own Jackson object reader and fresh stream. On the landing the next two calls return item 2 and EOF.

Both sides use the transitive Batch sources of JsonItemReader and JacksonJsonObjectReader, 18 class files per pin. Jackson Databind, Core and Annotations are 2.10.1. The pins declare a Spring version override. This build uses Spring Core 5.2.4.RELEASE in place of the historical 5.2.4.BUILD-SNAPSHOT. Only JsonItemReader.class differs in the two Batch archives.

## First stops and useful retries

1. The original Gradle build stopped resolving `io.spring.gradle:spring-io-plugin:0.0.5.RELEASE`. The public sources returned no artifact and the two Spring release endpoints required authentication. A verified copy of the plugin and its dependencies would permit another [original build attempt](../../../../../results/2026/12/14/20261214-211302-resolve-f496324f03d6-j09-build-the-jars/result.json).
2. The release matcher tried to read the mirror relative to its empty job home. Git exited 128 before any source comparison. The absence of a release result tells us nothing about whether a candidate matches. A retry needs the pinned mirror available in the matcher’s own view. [Parent first match](../../../../../results/2026/12/14/20261214-210208-spring-04-batch-pin-released-j09-parent-b6d34ccf/logs/1-match.log) · [Parent second match](../../../../../results/2026/12/14/20261214-210208-spring-04-batch-pin-released-j09-parent-6d2289c2/logs/1-match.log) · [Landing first match](../../../../../results/2026/12/14/20261214-210208-spring-04-batch-pin-released-j09-8294d25f/logs/1-match.log) · [Landing second match](../../../../../results/2026/12/14/20261214-210208-spring-04-batch-pin-released-j09-cf469892/logs/1-match.log).
3. The supplemental [reader source task](../../../../../setups/spring-04-batch/reader_sources.py) uses each pinned Gradle distribution only to resolve external libraries. It compiles with JDK 8 from the original revision and rejects dependencies supplying Batch classes. Neither the original build plugins nor the upstream tests ran. [Readiness operation](../../../../../readiness/c443740407d0cfb95cdd5241af96ff7a7250d44692d096b6445f30fef4168030.json) · [Setup record](../../../../../setups/spring-04-batch/setup-record.md).
4. The [first publication check](first-publication-stop.json) treated the dependency providers on the explicit launch order as if they had to be project JARs. The first JVM run checked their load origins. The class check binds the caller and Batch providers by exact class bytes. Both launch orders came from `jobs/classpath.py write` on the same receipt.

## Evidence across the two registrations

[First plan](plan-revisions/frozen.json) · [First histories](first-registration/comparison.json) · [First launch](first-registration/runtime.json) · [First JVM readbacks](runs/20261215-000136-spring-04-batch-obse-j09-7b410e43/observations.json) · [Plan revision](plan-revisions/1.json) · [Current plan](plan.json)

The initial check required the recorded origin for each selected provider. The table identifies supporting classes on the first launch. Positions start at zero. The digests of each external class file agree across the pair.

| Supporting class | Position | SHA-256 of the class |
|---|---:|---|
| `com.fasterxml.jackson.databind.ObjectMapper` | 2 | `e3dd6dbc378634567f29ce97c5da2cece65c2e58333af4113723666bd13f5227` |
| `org.springframework.core.io.ByteArrayResource` | 1 | `822af7d5e7c00a0b39be5af787c4aa70a1e3281a7f0bd4daad1bbcafa609d0af` |

The follow-up requires the same compiled caller bytes as the first execution. The input histories, independent control, expected values and falsifiers were kept unchanged. The [deployment](original-deployment.json) lists each archive in order with its digest.
