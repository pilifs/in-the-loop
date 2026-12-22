# Proof Workflow review

Spring Boot #52878 · Pass an unlimited export timeout to OpenTelemetry

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows U50.1 to U50.4 are the brief’s. Rows U50.5 to U50.8 were added by this run and registered with them, before any measurement. The observations are of `OpenTelemetryEnvironmentVariables`, through the public constructor of `OpenTelemetryEnvironmentVariableEnvironmentPostProcessor`, in the two pinned module/spring-boot-opentelemetry archives (4.1.4-SNAPSHOT) with Spring Framework 7.0.11 and the OpenTelemetry SDK 1.62.0 on Temurin 25.0.5+8. The class path is the module’s testRuntimeClasspath as setup recorded it (its J2 and J5): the runtime scope does not hold Boot Test’s context runners. The same names stand in the same order on both sides, and the changed module’s own jar is first. No JUnit engine runs in a history, and no mocking library is called. The public constructor reads `System.getenv`, so the variables are set on the observation JVM itself (setup’s J7). The launcher option that does this was added for this case (`environment` in runtime.json). A history’s environment holds the launcher’s own five variables and the deployment’s, and nothing of the machine’s. Every answer begins with the `OTEL_` variables that the JVM reports about itself. The three deployments share one class path: the brief’s three variables, `OTEL_EXPORTER_OTLP_TIMEOUT=0` alone, and none. U50.5, U50.7 and U50.8 read a number from the text that the SDK’s processor or exporter gives of itself (`exporterTimeoutNanos`, `timeoutNanos`); the landed test reads the same value from a private field. U50.7 gives the exporter an endpoint on the local discard port. No record is emitted in any history, so nothing connects and nothing is exported. The consumers of the tracing and metrics timeouts are in other modules, which are not on this class path: for those two the rows stop at the mapped text and its conversion. A timeout that expires, the gRPC transport and a `SpringApplication` that runs the post-processor itself are outside the rows.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `cfdaceca6eba`.** The original JVM observation was `{"return": "OTEL_ variables of this JVM {OTEL_BLRP_EXPORT_TIMEOUT=0, OTEL_BSP_EXPORT_TIMEOUT=0, OTEL_EXPORTER_OTLP_LOGS_TIMEOUT=250}; management.opentelemetry.logging.export.timeout = PT2562047788015215H30M7S; Duration.parse gives 9223372036854775807 s and 0 ns; toNanos() throws java.lang.ArithmeticException(long overflow)"}`.

**Landed revision `7af5fd93030c`.** The original JVM observation was `{"return": "OTEL_ variables of this JVM {OTEL_BLRP_EXPORT_TIMEOUT=0, OTEL_BSP_EXPORT_TIMEOUT=0, OTEL_EXPORTER_OTLP_LOGS_TIMEOUT=250}; management.opentelemetry.logging.export.timeout = PT2562047H47M16.854775807S; Duration.parse gives 9223372036 s and 854775807 ns; toNanos() returns 9223372036854775807"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/cfdaceca6eba4bc587ef71950ef6f9e48068babc...7af5fd93030caeb1216c75819b49ee162bf73953) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/52878) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · U50.1

Parent maps to `Long.MAX_VALUE` seconds and `toNanos()` throws `ArithmeticException` → merge converts successfully to exactly `Long.MAX_VALUE` nanoseconds.

Read `management.opentelemetry.logging.export.timeout`.

Zero means unlimited per the PR. A signed long cannot hold its maximum value multiplied by a billion. Its maximum nanosecond count is representable.

Falsifier — The merge overflows, returns zero or truncates the limit.

Alternative implementation — The merge overflows, returns zero or truncates the limit.

Distinguishing public observation — Read `management.opentelemetry.logging.export.timeout`. Parent maps to `Long.MAX_VALUE` seconds and `toNanos()` throws `ArithmeticException` → merge converts successfully to exactly `Long.MAX_VALUE` nanoseconds.

Independent control — U50.3 — The exporter received 250 milliseconds. Each millisecond contributes one million nanoseconds.

Independent control — U50.3

- **parent** · finite original JVM · matched. {"return": "OTEL_ variables of this JVM {OTEL_BLRP_EXPORT_TIMEOUT=0, OTEL_BSP_EXPORT_TIMEOUT=0, OTEL_EXPORTER_OTLP_LOGS_TIMEOUT=250}; management.opentelemetry.logging.export.timeout = PT2562047788015215H30M7S; Duration.parse gives 9223372036854775807 s and 0 ns; toNanos() throws java.lang.ArithmeticException(long overflow)"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u50-76d73b79/observations.json)
- **fix** · finite original JVM · matched. {"return": "OTEL_ variables of this JVM {OTEL_BLRP_EXPORT_TIMEOUT=0, OTEL_BSP_EXPORT_TIMEOUT=0, OTEL_EXPORTER_OTLP_LOGS_TIMEOUT=250}; management.opentelemetry.logging.export.timeout = PT2562047H47M16.854775807S; Duration.parse gives 9223372036 s and 854775807 ns; toNanos() returns 9223372036854775807"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u50-76d73b79/observations.json)

### Variation · U50.2

Parent overflows on conversion → merge returns `Long.MAX_VALUE` nanoseconds.

Change only the property selector to `management.opentelemetry.tracing.export.timeout` in the same environment.

The span and log processors have the same zero-timeout convention and both received zero.

Falsifier — The span timeout is missing or the merged conversion differs from the log timeout.

Alternative implementation — The span timeout is missing or the merged conversion differs from the log timeout.

Distinguishing public observation — Change only the property selector to `management.opentelemetry.tracing.export.timeout` in the same environment. Parent overflows on conversion → merge returns `Long.MAX_VALUE` nanoseconds.

Independent control — U50.3 — The exporter received 250 milliseconds. Each millisecond contributes one million nanoseconds.

Independent control — U50.3

- **parent** · finite original JVM · matched. {"return": "OTEL_ variables of this JVM {OTEL_BLRP_EXPORT_TIMEOUT=0, OTEL_BSP_EXPORT_TIMEOUT=0, OTEL_EXPORTER_OTLP_LOGS_TIMEOUT=250}; management.opentelemetry.tracing.export.timeout = PT2562047788015215H30M7S; Duration.parse gives 9223372036854775807 s and 0 ns; toNanos() throws java.lang.ArithmeticException(long overflow)"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u50-76d73b79/observations.json)
- **fix** · finite original JVM · matched. {"return": "OTEL_ variables of this JVM {OTEL_BLRP_EXPORT_TIMEOUT=0, OTEL_BSP_EXPORT_TIMEOUT=0, OTEL_EXPORTER_OTLP_LOGS_TIMEOUT=250}; management.opentelemetry.tracing.export.timeout = PT2562047H47M16.854775807S; Duration.parse gives 9223372036 s and 854775807 ns; toNanos() returns 9223372036854775807"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u50-76d73b79/observations.json)

### Control · U50.3

Both return 250,000,000 nanoseconds.

Select `management.opentelemetry.logging.export.otlp.timeout` for the finite exporter setting.

The exporter received 250 milliseconds. Each millisecond contributes one million nanoseconds.

Falsifier — Either maps the exporter to infinity or scales it by a different unit.

Alternative implementation — Either maps the exporter to infinity or scales it by a different unit.

Distinguishing public observation — Select `management.opentelemetry.logging.export.otlp.timeout` for the finite exporter setting. Both return 250,000,000 nanoseconds.

Independent control — The exporter received 250 milliseconds. Each millisecond contributes one million nanoseconds.

Independent control — U50.3

- **parent** · finite original JVM · matched. {"return": "OTEL_ variables of this JVM {OTEL_BLRP_EXPORT_TIMEOUT=0, OTEL_BSP_EXPORT_TIMEOUT=0, OTEL_EXPORTER_OTLP_LOGS_TIMEOUT=250}; management.opentelemetry.logging.export.otlp.timeout = PT0.25S; Duration.parse gives 0 s and 250000000 ns; toNanos() returns 250000000"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u50-76d73b79/observations.json)
- **fix** · finite original JVM · matched. {"return": "OTEL_ variables of this JVM {OTEL_BLRP_EXPORT_TIMEOUT=0, OTEL_BSP_EXPORT_TIMEOUT=0, OTEL_EXPORTER_OTLP_LOGS_TIMEOUT=250}; management.opentelemetry.logging.export.otlp.timeout = PT0.25S; Duration.parse gives 0 s and 250000000 ns; toNanos() returns 250000000"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u50-76d73b79/observations.json)

### Challenge · U50.4

Parent startup fails with an arithmetic overflow in the cause chain → merge starts and exposes one processor.

Feed the original mapped log processor string directly to `ApplicationContextRunner.withPropertyValues` for the same key with `OpenTelemetrySdkAutoConfiguration` and `OpenTelemetryLoggingAutoConfiguration`. Inspect startup and request `BatchLogRecordProcessor`.

The SDK needs a duration it can consume. Successful parsing alone leaves the failing conversion untested.

Falsifier — The merged context fails to start with the mapped timeout, or starts without the expected processor.

Alternative implementation — The mapped text could parse as a duration and still be unusable: the SDK converts the duration to nanoseconds when it builds the processor. Parsing alone would pass on both revisions. Handing the mapped text to the SDK shows whether an application with the variable set can start.

Distinguishing public observation — Take the text that the post-processor mapped for `management.opentelemetry.logging.export.timeout` and give it, under the same key, to a context that holds `OpenTelemetrySdkAutoConfiguration` and `OpenTelemetryLoggingAutoConfiguration`. Read whether the context starts, the last cause if it does not, and the number of `BatchLogRecordProcessor` beans if it does.

Independent control — U50.3 — The exporter received 250 milliseconds. Each millisecond contributes one million nanoseconds.

Independent control — U50.3

- **parent** · finite original JVM · matched. {"return": "OTEL_ variables of this JVM {OTEL_BLRP_EXPORT_TIMEOUT=0, OTEL_BSP_EXPORT_TIMEOUT=0, OTEL_EXPORTER_OTLP_LOGS_TIMEOUT=250}; management.opentelemetry.logging.export.timeout = PT2562047788015215H30M7S handed to a context; the context failed to start; root cause java.lang.ArithmeticException(long overflow); the innermost bean that could not be created is openTelemetryBatchLogRecordProcessor"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u50-76d73b79/observations.json)
- **fix** · finite original JVM · matched. {"return": "OTEL_ variables of this JVM {OTEL_BLRP_EXPORT_TIMEOUT=0, OTEL_BSP_EXPORT_TIMEOUT=0, OTEL_EXPORTER_OTLP_LOGS_TIMEOUT=250}; management.opentelemetry.logging.export.timeout = PT2562047H47M16.854775807S handed to a context; the context started; BatchLogRecordProcessor beans 1"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u50-76d73b79/observations.json)

### Variation · U50.5

No processor, because the context does not start → `exporterTimeoutNanos=9223372036854775807`.

Repeat U50.4 and read the nanoseconds that the started processor reports in its own text.

The processor stores the timeout it was given in nanoseconds and prints it. The largest signed 64-bit value is the SDK’s own stand-in for no limit.

Falsifier — The merged processor reports another number, or the parent’s context starts.

Alternative implementation — A context that starts could hold a processor with a shortened or default timeout: the SDK could have clamped the value, or Boot could have dropped the property. The processor’s own report says what it received.

Distinguishing public observation — Repeat U50.4 and read the nanoseconds that the started processor reports in its own text. No processor, because the context does not start → `exporterTimeoutNanos=9223372036854775807`.

Independent control — U50.3 — The exporter received 250 milliseconds. Each millisecond contributes one million nanoseconds.

Independent control — U50.3

- **parent** · finite original JVM · matched. {"return": "OTEL_ variables of this JVM {OTEL_BLRP_EXPORT_TIMEOUT=0, OTEL_BSP_EXPORT_TIMEOUT=0, OTEL_EXPORTER_OTLP_LOGS_TIMEOUT=250}; management.opentelemetry.logging.export.timeout = PT2562047788015215H30M7S handed to a context; the context failed to start; root cause java.lang.ArithmeticException(long overflow); the innermost bean that could not be created is openTelemetryBatchLogRecordProcessor"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u50-76d73b79/observations.json)
- **fix** · finite original JVM · matched. {"return": "OTEL_ variables of this JVM {OTEL_BLRP_EXPORT_TIMEOUT=0, OTEL_BSP_EXPORT_TIMEOUT=0, OTEL_EXPORTER_OTLP_LOGS_TIMEOUT=250}; management.opentelemetry.logging.export.timeout = PT2562047H47M16.854775807S handed to a context; the context started; BatchLogRecordProcessor beans 1; the processor reports exporterTimeoutNanos=9223372036854775807"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u50-76d73b79/observations.json)

### Variation · U50.6

All three overflow on conversion → all three convert to `Long.MAX_VALUE` nanoseconds.

Start the JVM with `OTEL_EXPORTER_OTLP_TIMEOUT=0` alone and read the three exporter timeouts it maps to: tracing, logging and metrics.

The general exporter variable is the fallback of the three signal-specific ones, and every timeout goes through the one method that the pull request changes.

Falsifier — One of the three keys is missing, keeps the old text, or converts to another number.

Alternative implementation — The merge could reach the two batch processor variables of the brief alone. The exporter timeouts are read through a fallback, and metrics maps to a key outside the `management.opentelemetry` namespace.

Distinguishing public observation — Start the JVM with `OTEL_EXPORTER_OTLP_TIMEOUT=0` alone and read the three exporter timeouts it maps to: tracing, logging and metrics. All three overflow on conversion → all three convert to `Long.MAX_VALUE` nanoseconds.

Independent control — U50.3 — The exporter received 250 milliseconds. Each millisecond contributes one million nanoseconds.

Independent control — U50.3

- **parent** · finite original JVM · matched. {"return": "OTEL_ variables of this JVM {OTEL_EXPORTER_OTLP_TIMEOUT=0}; management.opentelemetry.tracing.export.otlp.timeout = PT2562047788015215H30M7S; Duration.parse gives 9223372036854775807 s and 0 ns; toNanos() throws java.lang.ArithmeticException(long overflow) | management.opentelemetry.logging.export.otlp.timeout = PT2562047788015215H30M7S; Duration.parse gives 9223372036854775807 s and 0 ns; toNanos() throws java.lang.ArithmeticException(long overflow) | management.otlp.metrics.export.read-timeout = PT2562047788015215H30M7S; Duration.parse gives 9223372036854775807 s and 0 ns; toNanos() throws java.lang.ArithmeticException(long overflow)"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u50-76d73b79/observations.json)
- **fix** · finite original JVM · matched. {"return": "OTEL_ variables of this JVM {OTEL_EXPORTER_OTLP_TIMEOUT=0}; management.opentelemetry.tracing.export.otlp.timeout = PT2562047H47M16.854775807S; Duration.parse gives 9223372036 s and 854775807 ns; toNanos() returns 9223372036854775807 | management.opentelemetry.logging.export.otlp.timeout = PT2562047H47M16.854775807S; Duration.parse gives 9223372036 s and 854775807 ns; toNanos() returns 9223372036854775807 | management.otlp.metrics.export.read-timeout = PT2562047H47M16.854775807S; Duration.parse gives 9223372036 s and 854775807 ns; toNanos() returns 9223372036854775807"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u50-76d73b79/observations.json)

### Challenge · U50.7

Startup fails with an arithmetic overflow, in the bean `otlpHttpLogRecordExporter` → the context starts with one `OtlpHttpLogRecordExporter`, which reports `timeoutNanos=9223372036854775807`.

In that JVM give the mapped logging exporter timeout, with an endpoint, to a context that also holds `OtlpLoggingAutoConfiguration`, and read the HTTP exporter’s own text.

The exporter builder converts the duration to nanoseconds when the timeout is set. Its HTTP client takes a timeout in milliseconds, and the SDK caps what it passes on.

Falsifier — The merged context fails to start, or the exporter reports another timeout.

Alternative implementation — The largest nanosecond value could pass the builder and fail further down: an HTTP client limits its timeouts to an `int` of milliseconds, which the merged value exceeds by far. The exporter is a second consumer, with its own conversion.

Distinguishing public observation — In that JVM give the mapped logging exporter timeout, with an endpoint, to a context that also holds `OtlpLoggingAutoConfiguration`, and read the HTTP exporter’s own text. Startup fails with an arithmetic overflow, in the bean `otlpHttpLogRecordExporter` → the context starts with one `OtlpHttpLogRecordExporter`, which reports `timeoutNanos=9223372036854775807`.

Independent control — U50.3 — The exporter received 250 milliseconds. Each millisecond contributes one million nanoseconds.

Independent control — U50.3

- **parent** · finite original JVM · matched. {"return": "OTEL_ variables of this JVM {OTEL_EXPORTER_OTLP_TIMEOUT=0}; management.opentelemetry.logging.export.otlp.timeout = PT2562047788015215H30M7S handed to a context; the context failed to start; root cause java.lang.ArithmeticException(long overflow); the innermost bean that could not be created is otlpHttpLogRecordExporter"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u50-76d73b79/observations.json)
- **fix** · finite original JVM · matched. {"return": "OTEL_ variables of this JVM {OTEL_EXPORTER_OTLP_TIMEOUT=0}; management.opentelemetry.logging.export.otlp.timeout = PT2562047H47M16.854775807S handed to a context; the context started; OtlpHttpLogRecordExporter beans 1; the exporter reports timeoutNanos=9223372036854775807 and connectTimeoutNanos=10000000000"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u50-76d73b79/observations.json)

### Variation · U50.8

On both, none of the three keys exists, and the processor reports `exporterTimeoutNanos=30000000000`.

Start the JVM with no `OTEL_` variable, read the three keys of U50.1 to U50.3 and start the context of U50.4 without the property.

The post-processor adds a property only for a variable that is set. Boot’s default export timeout is 30 seconds.

Falsifier — A key exists without its variable, or the default differs between the revisions.

Alternative implementation — The mapped values of the other rows could come from defaults or from the machine’s environment and not from the registered variables. The same class path without them shows the difference is the variables’.

Distinguishing public observation — Start the JVM with no `OTEL_` variable, read the three keys of U50.1 to U50.3 and start the context of U50.4 without the property. On both, none of the three keys exists, and the processor reports `exporterTimeoutNanos=30000000000`.

Independent control — U50.3 — The exporter received 250 milliseconds. Each millisecond contributes one million nanoseconds.

Independent control — U50.3

- **parent** · finite original JVM · matched. {"return": "OTEL_ variables of this JVM {}; management.opentelemetry.logging.export.timeout: getRequiredProperty throws java.lang.IllegalStateException | management.opentelemetry.tracing.export.timeout: getRequiredProperty throws java.lang.IllegalStateException | management.opentelemetry.logging.export.otlp.timeout: getRequiredProperty throws java.lang.IllegalStateException; a context without the property: the context started; BatchLogRecordProcessor beans 1; the processor reports exporterTimeoutNanos=30000000000"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u50-76d73b79/observations.json)
- **fix** · finite original JVM · matched. {"return": "OTEL_ variables of this JVM {}; management.opentelemetry.logging.export.timeout: getRequiredProperty throws java.lang.IllegalStateException | management.opentelemetry.tracing.export.timeout: getRequiredProperty throws java.lang.IllegalStateException | management.opentelemetry.logging.export.otlp.timeout: getRequiredProperty throws java.lang.IllegalStateException; a context without the property: the context started; BatchLogRecordProcessor beans 1; the processor reports exporterTimeoutNanos=30000000000"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u50-76d73b79/observations.json)

## Preservation and coverage

Registered controls include U50.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 32.0 minutes after submission.

[`20261222-121722-boot-u46-u50-customi-u50-76d73b79` job specification](../../../../../jobs/2026/12/22/20261222-121722-boot-u46-u50-customi-u50-76d73b79.json)

[Execution record and original classpath](runs/20261222-121722-boot-u46-u50-customi-u50-76d73b79/execution.json)

examples/623-boot-otlp-signal-defaults/caller/PublicCaller.java (as of 34da303ab808), the fixture the brief names, starts a context with the OpenTelemetry logging auto-configurations, emits a record and reads what an HTTP collector of its own received, signal by signal. What is kept is that context and the separate settings of each signal. The collector is replaced, as the brief asks: this caller reads the SDK’s processor and the duration it was given, and nothing is exported. No observation or verdict of it is reused. The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the conditional buildSrc rule at setup.

[Job states, qualified conclusions and reproduction details](review.json)
