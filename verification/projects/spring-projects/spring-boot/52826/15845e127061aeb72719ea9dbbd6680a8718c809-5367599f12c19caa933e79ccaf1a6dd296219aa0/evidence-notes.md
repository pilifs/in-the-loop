# Listing JUL loggers fails once after a logger nobody holds is reclaimed

[Caller](public/caller/PublicCaller.java) · [Registered histories](plan.json) · [Deployment](original-deployment.json) · [JVM observations](runs/20261221-233646-boot-u16-u20-logging-u17-7c1b4447/observations.json) · [Executed class path](runs/20261221-233646-boot-u16-u20-logging-u17-7c1b4447/runtime.json)

Spring Boot #52826 stops `JavaLoggingSystem.getLoggerConfiguration(String)` from creating a logger for every name it is asked about. The list method beside it asks for every name the JDK lists, and the JDK can still list the name of a logger it has reclaimed. Row U17.8 registered, before any run, that the landing's list would then throw. It threw once. The parent returned its list.

## Reproduce U17.8

Use the pinned `core/spring-boot` module on a class path with no other logging backend, the deployment `jul`. These are the essential calls of the registered caller.

```java
JavaLoggingSystem system = new JavaLoggingSystem(PublicCaller.class.getClassLoader());
system.beforeInitialize();
system.initialize(new LoggingInitializationContext(null), null, null);
system.setLogLevel(LoggingSystem.ROOT_LOGGER_NAME, LogLevel.DEBUG);

// A logger nobody holds. The weak reference tells when the JVM has reclaimed it.
WeakReference<Logger> own = new WeakReference<>(Logger.getLogger("brief.transient"));
for (int i = 0; own.get() != null && i < 50; i++) {
    System.gc();
    Thread.sleep(20);
}
boolean listed = Collections.list(LogManager.getLogManager().getLoggerNames()).contains("brief.transient");

system.getLoggerConfigurations();   // first call
system.getLoggerConfigurations();   // second call
```

The caller stops on a failed precondition if 50 collections do not reclaim the logger. On both pins the logger was reclaimed and the JDK still listed its name.

| Pin | First call | Second call |
|---|---|---|
| `15845e127061` (parent) | The list, with `(brief.transient, null, DEBUG)` in it | The same |
| `5367599f12c1` (landing) | `java.lang.NullPointerException` with no cause | A list with no entry of that name |

The control U17.3 reads the root by the JDK's own empty name and returns `(ROOT, DEBUG, DEBUG)` on both pins. U17.6 reads the list in a history without a reclaimed logger, and it returns on both pins with the root first. The landing's list failed only here, where a listed name had lost its logger.

## Why the revisions differ

Both revisions build the list the same way: [the parent](https://github.com/spring-projects/spring-boot/blob/15845e127061aeb72719ea9dbbd6680a8718c809/core/spring-boot/src/main/java/org/springframework/boot/logging/java/JavaLoggingSystem.java#L126-L134) and [the landing](https://github.com/spring-projects/spring-boot/blob/5367599f12c19caa933e79ccaf1a6dd296219aa0/core/spring-boot/src/main/java/org/springframework/boot/logging/java/JavaLoggingSystem.java#L123-L131) add the single lookup's answer for every name of `LogManager.getLoggerNames()` and sort the result. The lookup is what changed.

- The [parent's lookup](https://github.com/spring-projects/spring-boot/blob/15845e127061aeb72719ea9dbbd6680a8718c809/core/spring-boot/src/main/java/org/springframework/boot/logging/java/JavaLoggingSystem.java#L137-L147) calls `Logger.getLogger(name)`. It creates a logger when none is registered and never returns null, so every listed name gets a record.
- The [landing's lookup](https://github.com/spring-projects/spring-boot/blob/5367599f12c19caa933e79ccaf1a6dd296219aa0/core/spring-boot/src/main/java/org/springframework/boot/logging/java/JavaLoggingSystem.java#L134-L144) calls `LogManager.getLogger(name)`, which creates nothing, and returns null when the JDK has no logger. For a reclaimed logger the list receives null.
- The [comparator](https://github.com/spring-projects/spring-boot/blob/5367599f12c19caa933e79ccaf1a6dd296219aa0/core/spring-boot/src/main/java/org/springframework/boot/logging/LoggerConfigurationComparator.java#L31-L39) reads the name of every entry it sorts.

The same lookup removes the stale name from the JDK's registry, which is why the second call returns a list. The receipt holds the exception's class and that it has no cause. It does not hold a stack trace: that the comparator is where it is thrown is read from this source.

## Whose obligation this is

`LoggingSystem.getLoggerConfigurations()` is documented to [return the current configuration of all the system's loggers](https://github.com/spring-projects/spring-boot/blob/5367599f12c19caa933e79ccaf1a6dd296219aa0/core/spring-boot/src/main/java/org/springframework/boot/logging/LoggingSystem.java#L125-L133). Nothing there allows a failure. The JDK states the case in the documentation of [`LogManager.getLoggerNames()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.logging/java/util/logging/LogManager.html): a returned name does nothing to keep its logger from being garbage collected, and a caller that passes the name to `LogManager.getLogger()` "must check the return value … for null".

The strongest reading against a defect is that the pull request did what [its issue](https://github.com/spring-projects/spring-boot/issues/52646) asked. The single lookup was meant to answer null for a name without a logger, and it does (U17.4). That reading covers the single lookup and not the list. The change kept the list calling the single lookup without the check the JDK asks for, and neither the issue nor the pull request discusses a listed name without a logger.

## Who can reach it

`JavaLoggingSystem` and `getLoggerConfigurations()` are public. The receipt is of the direct call. Actuator's [`LoggersEndpoint.loggers()`](https://github.com/spring-projects/spring-boot/blob/5367599f12c19caa933e79ccaf1a6dd296219aa0/module/spring-boot-actuator/src/main/java/org/springframework/boot/actuate/logging/LoggersEndpoint.java#L62-L69) calls the same method for `GET /actuator/loggers`, and the issue behind this pull request describes that deployment: JUL chosen as Boot's logging system and the loggers endpoint exposed. No application or endpoint was started here.

The input needs a logger that application or library code obtained with `Logger.getLogger(name)` and did not keep, and a garbage collection before the list is read. The JDK holds its loggers weakly. Boot [keeps the loggers whose level it set](https://github.com/spring-projects/spring-boot/blob/5367599f12c19caa933e79ccaf1a6dd296219aa0/core/spring-boot/src/main/java/org/springframework/boot/logging/java/JavaLoggingSystem.java#L113-L120), so those are not affected. The failure repairs itself: the failing call clears the stale name. How often a running application meets it was not measured.

## Which versions carry it

Read from source on 22 December 2026, none of them run:

| Revision | Lookup the list uses | Null check in the list |
|---|---|---|
| `v4.0.10` (19 November 2026) | Creating, as on the parent | Not needed |
| `v4.0.11`, `v4.1.4`, `v4.2.1` (18 December 2026) | Not creating, as on the landing | None |
| `main` at `4f153f065644` (21 December 2026) | Not creating | None |

`v4.0.11` is 199 commits ahead of the landing and none behind. The file's later commits on `main` are a header change and the two commits of #53029.

## Limits and what would reopen this

- One witness: one reclaimed logger, Temurin 25.0.5+8 and the two reconstructed `4.0.11-SNAPSHOT` archives of the pins. No released artifact was run, and no Actuator endpoint.
- The row forces the collection. It shows that the failure follows from a reclaimed logger whose name is listed. It does not show how soon a collector reclaims one in service.
- Upstream search, 22 December 2026: open and closed issues and pull requests of `spring-projects/spring-boot` for `getLoggerConfigurations`, `LoggerConfigurationComparator`, `getLoggerNames`, for `JavaLoggingSystem` with `NullPointerException` and with `garbage collected`, and every thread naming `JavaLoggingSystem` since July 2026. No exact match. Related and distinct: #52646 with its forward ports #52839 and #52840 (the change itself), #53029 with #53170 and #53171 (the encoding of a log file path), #8639 (a different failure of the loggers endpoint, 2017) and #51910 (insight into the logging system's health, open).
- Next check: a successor assessment that runs this witness and the U17.3 control on the released 4.0.11, 4.1.4 or 4.2.1 archives, and a call of the loggers endpoint of a started application on JUL. A report upstream is for the user to file. An agent prepares it and files nothing.
