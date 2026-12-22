# Proof Workflow review

Spring Boot #50225 · Preserve milliseconds in scheduler shutdown limits

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows U49.1 to U49.4 are the brief’s. Rows U49.5 to U49.7 were added by this run and registered with them, before any measurement. The observations are of `ThreadPoolTaskSchedulerBuilder` in the two pinned spring-boot-project/spring-boot archives (3.5.15-SNAPSHOT) with Spring Framework 6.2.18 on Temurin 17.0.21+9. The pins are on the 3.5.x line, whose Gradle 8.14.4 does not run on Java 25, so setup built and tested them on Temurin 17.0.21+9 (its J3), and the caller is compiled and run on that JDK too. The class path is the module’s runtime scope as setup recorded it. The receiver is a subclass of `ThreadPoolTaskScheduler` that overrides the two public setters, records what each is given and passes it on. An effective limit is the argument of the millisecond setter, or the argument of the second setter times 1000. A sentinel says that neither was called. U49.5 and U49.6 start the scheduler’s executor and shut the scheduler down with no task submitted. The executor then has no thread and terminates at once, so a wait that is asked for returns immediately, and nothing is timed. The executor comes from the scheduler’s own `createExecutor` hook and records `awaitTermination`. U49.7 gives the same period to `ThreadPoolTaskExecutorBuilder`, which already converted to milliseconds at the parent. That builder converts `keepAlive` to whole seconds at both pins, because the executor has a second setter alone: this is not a row. `SimpleAsyncTaskSchedulerBuilder`, the `spring.task.scheduling.shutdown.await-termination-period` property and a shutdown with running tasks are outside the rows.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `37186284e411`.** The original JVM observation was `{"return": "awaitTerminationPeriod 50 ms: the scheduler received 1 setter call(s), an effective limit of 0 ms; configure returned the supplied scheduler: true"}`.

**Landed revision `fa8765717de5`.** The original JVM observation was `{"return": "awaitTerminationPeriod 50 ms: the scheduler received 1 setter call(s), an effective limit of 50 ms; configure returned the supplied scheduler: true"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/37186284e411489c96455cf627c53c69aa44b7b9...fa8765717de572ca9db3fb27f50e8fbe1046ef56) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/50225) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · U49.1

The recorder receives `0` → `50` ms.

Configure `n = 50`.

Fifty milliseconds is a positive interval shorter than one whole second.

Falsifier — The merged call leaves the recorder unset or records zero.

Alternative implementation — The merged call leaves the recorder unset or records zero.

Distinguishing public observation — Configure `n = 50`. The recorder receives `0` → `50` ms.

Independent control — U49.3 — Two seconds is exactly representable through either unit.

Independent control — U49.3

- **parent** · finite original JVM · matched. {"return": "awaitTerminationPeriod 50 ms: the scheduler received 1 setter call(s), an effective limit of 0 ms; configure returned the supplied scheduler: true"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u49-675acc1b/observations.json)
- **fix** · finite original JVM · matched. {"return": "awaitTerminationPeriod 50 ms: the scheduler received 1 setter call(s), an effective limit of 50 ms; configure returned the supplied scheduler: true"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u49-675acc1b/observations.json)

### Variation · U49.2

The effective limit is `1000` → `1050` ms.

Change only `n` to `1050`.

The extra second contributes exactly 1000 ms and leaves the original 50 ms remainder.

Falsifier — The merge records `1000`, `50` or a seconds-scaled value.

Alternative implementation — The merge records `1000`, `50` or a seconds-scaled value.

Distinguishing public observation — Change only `n` to `1050`. The effective limit is `1000` → `1050` ms.

Independent control — U49.3 — Two seconds is exactly representable through either unit.

Independent control — U49.3

- **parent** · finite original JVM · matched. {"return": "awaitTerminationPeriod 1050 ms: the scheduler received 1 setter call(s), an effective limit of 1000 ms; configure returned the supplied scheduler: true"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u49-675acc1b/observations.json)
- **fix** · finite original JVM · matched. {"return": "awaitTerminationPeriod 1050 ms: the scheduler received 1 setter call(s), an effective limit of 1050 ms; configure returned the supplied scheduler: true"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u49-675acc1b/observations.json)

### Control · U49.3

Both record `2000` ms and return the supplied scheduler.

Use `n = 2000`.

Two seconds is exactly representable through either unit.

Falsifier — A changed whole-second limit or a replacement scheduler.

Alternative implementation — A changed whole-second limit or a replacement scheduler.

Distinguishing public observation — Use `n = 2000`. Both record `2000` ms and return the supplied scheduler.

Independent control — Two seconds is exactly representable through either unit.

Independent control — U49.3

- **parent** · finite original JVM · matched. {"return": "awaitTerminationPeriod 2000 ms: the scheduler received 1 setter call(s), an effective limit of 2000 ms; configure returned the supplied scheduler: true"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u49-675acc1b/observations.json)
- **fix** · finite original JVM · matched. {"return": "awaitTerminationPeriod 2000 ms: the scheduler received 1 setter call(s), an effective limit of 2000 ms; configure returned the supplied scheduler: true"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u49-675acc1b/observations.json)

### Challenge · U49.4

The readbacks are `[2000, 0]` → `[2050, 50]` ms in call order.

Keep the builder for `50`, derive a second with `awaitTerminationPeriod(Duration.ofMillis(2050))` and configure fresh recorders from the derived builder then the first.

The builder returns a new configuration. Changing its period must leave the retained configuration usable.

Falsifier — The first builder takes on the derived setting, or only one merged configuration preserves its remainder.

Alternative implementation — The merge could keep the period in state that the derived builder shares, so that the kept builder takes on 2050 ms, or could preserve the remainder on one of the two configurations alone. Two receivers configured in the stated order tell these apart.

Distinguishing public observation — Keep the builder made with `awaitTerminationPeriod(Duration.ofMillis(50))`, derive a second builder from it with 2050 ms, and configure a new recording scheduler from the derived builder and then another from the kept one. Read the effective limit each scheduler received, in milliseconds.

Independent control — U49.3 — Two seconds is exactly representable through either unit.

Independent control — U49.3

- **parent** · finite original JVM · matched. {"return": "awaitTerminationPeriod returned another builder: true; configured from the derived builder (2050 ms) and then from the kept one (50 ms): effective limits [2000 ms, 0 ms]"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u49-675acc1b/observations.json)
- **fix** · finite original JVM · matched. {"return": "awaitTerminationPeriod returned another builder: true; configured from the derived builder (2050 ms) and then from the kept one (50 ms): effective limits [2050 ms, 50 ms]"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u49-675acc1b/observations.json)

### Challenge · U49.5

`[no wait, 1000 ms, 2000 ms]` → `[50 ms, 1050 ms, 2000 ms]`, each asked once in milliseconds.

Configure a recording scheduler for each of 50, 1050 and 2000 ms, start its executor and call `shutdown()` with no task submitted. Read what the executor’s `awaitTermination` is asked.

The scheduler waits on shutdown only when its limit is above zero, and then asks its executor for exactly that limit in milliseconds. A limit of zero means that it does not wait at all.

Falsifier — The parent waits for the 50 ms period, the merge does not, or a wait is asked more than once.

Alternative implementation — A limit that is recorded by a setter could be read differently where it is used. On the parent a period under one second does not become a shorter wait: it becomes no wait, because zero means not waiting.

Distinguishing public observation — Configure a recording scheduler for each of 50, 1050 and 2000 ms, start its executor and call `shutdown()` with no task submitted. Read what the executor’s `awaitTermination` is asked. `[no wait, 1000 ms, 2000 ms]` → `[50 ms, 1050 ms, 2000 ms]`, each asked once in milliseconds.

Independent control — U49.3 — Two seconds is exactly representable through either unit.

Independent control — U49.3

- **parent** · finite original JVM · matched. {"return": "on shutdown, by configured period: 50 ms: the executor is not asked to wait | 1050 ms: the executor is asked [awaitTermination(1000, MILLISECONDS) = 1000 ms] | 2000 ms: the executor is asked [awaitTermination(2000, MILLISECONDS) = 2000 ms]"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u49-675acc1b/observations.json)
- **fix** · finite original JVM · matched. {"return": "on shutdown, by configured period: 50 ms: the executor is asked [awaitTermination(50, MILLISECONDS) = 50 ms] | 1050 ms: the executor is asked [awaitTermination(1050, MILLISECONDS) = 1050 ms] | 2000 ms: the executor is asked [awaitTermination(2000, MILLISECONDS) = 2000 ms]"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u49-675acc1b/observations.json)

### Variation · U49.6

Both record 0 ms and neither asks the executor to wait.

Configure a period of 999,999 ns, one nanosecond under a millisecond, and shut the scheduler down as in U49.5.

The scheduler holds its limit in whole milliseconds. A period under one millisecond has zero of them, whichever unit the builder converts through.

Falsifier — Either revision records a limit above zero, leaves the limit unset, or asks for a wait.

Alternative implementation — The merge could be read as preserving any positive period. Below one millisecond the period is still lost, and the scheduler still does not wait.

Distinguishing public observation — Configure a period of 999,999 ns, one nanosecond under a millisecond, and shut the scheduler down as in U49.5. Both record 0 ms and neither asks the executor to wait.

Independent control — U49.3 — Two seconds is exactly representable through either unit.

Independent control — U49.3

- **parent** · finite original JVM · matched. {"return": "a period of 999999 ns: the scheduler received 1 setter call(s), an effective limit of 0 ms; on shutdown the executor is not asked to wait"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u49-675acc1b/observations.json)
- **fix** · finite original JVM · matched. {"return": "a period of 999999 ns: the scheduler received 1 setter call(s), an effective limit of 0 ms; on shutdown the executor is not asked to wait"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u49-675acc1b/observations.json)

### Variation · U49.7

The executor receives 50 ms on both. The scheduler receives `0` → `50` ms.

Give the same 50 ms period to `ThreadPoolTaskExecutorBuilder` and to `ThreadPoolTaskSchedulerBuilder`, each configuring a recording receiver.

The executor builder of the same module already passed milliseconds at the parent. The pull request brings the scheduler builder in line with it.

Falsifier — The executor builder truncates on either revision, or the two builders still disagree on the merge.

Alternative implementation — The loss could have been in how Boot’s builders handle durations in general, and the merge could then have fixed one of several places. The neighbouring builder shows the parent was inconsistent with itself on this one input.

Distinguishing public observation — Give the same 50 ms period to `ThreadPoolTaskExecutorBuilder` and to `ThreadPoolTaskSchedulerBuilder`, each configuring a recording receiver. The executor receives 50 ms on both. The scheduler receives `0` → `50` ms.

Independent control — U49.3 — Two seconds is exactly representable through either unit.

Independent control — U49.3

- **parent** · finite original JVM · matched. {"return": "awaitTerminationPeriod 50 ms on both builders: ThreadPoolTaskExecutorBuilder gave its executor 1 setter call(s), an effective limit of 50 ms; ThreadPoolTaskSchedulerBuilder gave its scheduler 1 setter call(s), an effective limit of 0 ms"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u49-675acc1b/observations.json)
- **fix** · finite original JVM · matched. {"return": "awaitTerminationPeriod 50 ms on both builders: ThreadPoolTaskExecutorBuilder gave its executor 1 setter call(s), an effective limit of 50 ms; ThreadPoolTaskSchedulerBuilder gave its scheduler 1 setter call(s), an effective limit of 50 ms"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u49-675acc1b/observations.json)

## Preservation and coverage

Registered controls include U49.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 32.0 minutes after submission.

[`20261222-121722-boot-u46-u50-customi-u49-675acc1b` job specification](../../../../../jobs/2026/12/22/20261222-121722-boot-u46-u50-customi-u49-675acc1b.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261222-121722-boot-u46-u50-customi-u49-675acc1b/fresh-builds.json)

- fix spring-boot-3.5.15-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent spring-boot-3.5.15-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.

[Execution record and original classpath](runs/20261222-121722-boot-u46-u50-customi-u49-675acc1b/execution.json)

examples/639-boot-retry-policy-budget (as of c998f984f008), the fixture the brief names, holds the record of a comparison of a retry policy’s time budget and no caller source of its own. What is taken from it is the comparison of a duration at a boundary, read as a number at the receiver and not as elapsed time. The receiver here is a task scheduler, and the boundary is a whole second. No file, observation or verdict of it is reused. The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the conditional buildSrc rule at setup.

[Job states, qualified conclusions and reproduction details](review.json)
