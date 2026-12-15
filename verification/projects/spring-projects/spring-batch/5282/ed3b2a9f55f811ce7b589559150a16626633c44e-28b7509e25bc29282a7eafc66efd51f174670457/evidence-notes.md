# Cleanup when no JSON stream was acquired

J06.1 and J06.2 throw a new IOException from the resource's only acquisition attempt. Each reader exposed that exact object. The [Gson close method](https://github.com/spring-projects/spring-batch/blob/28b7509e25bc29282a7eafc66efd51f174670457/spring-batch-infrastructure/src/main/java/org/springframework/batch/infrastructure/item/json/GsonJsonObjectReader.java#L100-L108) and [Jackson close method](https://github.com/spring-projects/spring-batch/blob/28b7509e25bc29282a7eafc66efd51f174670457/spring-batch-infrastructure/src/main/java/org/springframework/batch/infrastructure/item/json/JacksonJsonObjectReader.java#L109-L117) now check for absent fields. On the parent a second failure escaped from close.

J06.3 opens `[]` for each provider, observes EOF and records whether close reached the stream. In J06.4 the public wrapper's open and close calls are caught independently. Its open failure keeps the injected object as the direct cause. Only the parent wraps a second error on close.

## Per-call class identity

The [first publication](first-publication-stop.json) required the named project provider whenever a call used a supporting library. J06.2 used only Jackson and the named provider was the Gson implementation. The revised route requires their shared Batch interface `JsonObjectReader` on every call. Each row still requires its actual implementation and library. Only the wrapper row requires `JsonItemReader`. Each required class and the independently compiled caller have an expected digest for each revision. No unrelated reader is constructed just to make a class load.

## Evidence across the two registrations

[First plan](plan-revisions/frozen.json) · [First histories](first-registration/comparison.json) · [First launch](first-registration/runtime.json) · [First JVM readbacks](runs/20261215-000136-spring-04-batch-obse-j06-20257527/observations.json) · [Plan revision](plan-revisions/1.json) · [Current plan](plan.json)

The initial check required the recorded origin for each selected provider. The table identifies supporting classes on the first launch. Positions start at zero. The digests of each external class file agree across the pair.

| Supporting class | Position | SHA-256 of the class |
|---|---:|---|
| `com.google.gson.Gson` | 27 | `208411ae0c3c0baabd716ab5cde7d3002ca4a969dd37e424b71965591ed9e4fd` |
| `tools.jackson.databind.json.JsonMapper` | 32 | `4eb8c3775c4fd5395480fc7581c6d1e173b908182eeb4d38f150d957bb957357` |
| `org.springframework.core.io.AbstractResource` | 1 | `026a7483580e95990a3051fad6de1a94cd052e7886782c522e23d0d7afc5494a` |

The follow-up requires the same compiled caller bytes as the first execution. The input histories, independent control, expected values and falsifiers were kept unchanged. The [deployment](original-deployment.json) lists each archive in order with its digest.
