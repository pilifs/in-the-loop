# Parameter names and value diagnostics

The four-argument constructor on the [parent](https://github.com/spring-projects/spring-batch/blob/b848638e5798a19d847798891b586908426487b0/spring-batch-core/src/main/java/org/springframework/batch/core/job/parameters/JobParameter.java#L49-L64) checks the value twice. A valid value therefore passes with either identifying flag and a null name. The [landing](https://github.com/spring-projects/spring-batch/blob/d6ce9f60c3b89076224ed6ffc016b59bf1547b7e/spring-batch-core/src/main/java/org/springframework/batch/core/job/parameters/JobParameter.java#L49-L64) checks the name first. J01.4 enters the shorter overload with a valid name and a null value. Both versions reject it, but only the landing identifies the missing value. J01.3 supplies both required values.

## Framework input

The available 7.0.0 snapshot postdates the Batch change and lacked the requested RetryPolicy method. Both pins use the one [Spring Framework reconstruction](../../../../../readiness/receipts/c897ec9ed8a3d7200d303eec04c1d50b466c89394f23ac2da054adbb8b413430.json) at `830f846766e8`. The [rebuild job](../../../../../results/2026/12/14/20261214-210208-spring-04-batch-j01-rebuilt-inputs-2786db5c/result.json) identifies its inventory. The operation verified the 116-file tree `e317de999845` again for the caller. Spring Core at classpath position 28 matched the inventory and both executed classpaths by SHA-256.

The [first publisher check](first-publication-stop.json) looked for Assert in the downloaded bundle. The rebuild tree is a separate input. Keep the first load check below as evidence about that specific tree. The second observation pins the compiled parameter and caller classes directly. Published snapshot identity and other constructor types remain open.

## Evidence across the two registrations

[First plan](plan-revisions/frozen.json) · [First histories](first-registration/comparison.json) · [First launch](first-registration/runtime.json) · [First JVM readbacks](runs/20261215-000136-spring-04-batch-obse-j01-5fd500d7/observations.json) · [Plan revision](plan-revisions/1.json) · [Current plan](plan.json)

The initial check required the recorded origin for each selected provider. The table identifies supporting classes on the first launch. Positions start at zero. The digests of each external class file agree across the pair.

| Supporting class | Position | SHA-256 of the class |
|---|---:|---|
| `org.springframework.util.Assert` | 28 | `31df638cb18ac358f866cf983d67979570ec96d7aecc7a52c942786c17d822d4` |

The follow-up requires the same compiled caller bytes as the first execution. The input histories, independent control, expected values and falsifiers were kept unchanged. The [deployment](original-deployment.json) lists each archive in order with its digest.
