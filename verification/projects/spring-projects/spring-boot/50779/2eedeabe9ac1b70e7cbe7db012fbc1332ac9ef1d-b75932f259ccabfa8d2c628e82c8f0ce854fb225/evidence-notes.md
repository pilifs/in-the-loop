# A bridge installed in place of Boot's is removed at cleanup

[Caller](public/caller/PublicCaller.java) · [Registered histories](plan.json) · [Deployment](original-deployment.json) · [JVM observations](runs/20261221-233646-boot-u16-u20-logging-u16-525504a6/observations.json) · [Executed class path](runs/20261221-233646-boot-u16-u20-logging-u16-525504a6/runtime.json)

Spring Boot #50779 makes a logging system remember that it installed a JUL bridge, and remove a bridge at cleanup only then. It remembers that it installed one, not which one. The brief's row U16.5 registered, before any run, that a bridge the application installs in place of Boot's would still be removed on both revisions. Both pinned builds removed it.

## Reproduce U16.5

Use the pinned `core/spring-boot` module on a class path with Logback and without Log4j, the deployment `logback`. The root starts with no handler. These are the essential calls of the registered caller.

```java
LoggingSystem system = new LogbackLoggingSystem(loader);
Logger root = LogManager.getLogManager().getLogger("");

system.beforeInitialize();                      // Boot installs its bridge
root.removeHandler(root.getHandlers()[0]);      // the application takes it off the root
SLF4JBridgeHandler.install();                   // and installs one of its own
system.cleanUp();
```

After each step the caller reads the root's handlers by count, class and object identity.

| Pin | After `beforeInitialize()` | After the replacement | After `cleanUp()` |
|---|---|---|---|
| `2eedeabe9ac1` (parent) | One handler, Boot's | One handler, a different object | None |
| `b75932f259cc` (landing) | One handler, Boot's | One handler, a different object | None |

U16.8 repeats the history on `Log4J2LoggingSystem` with `Log4jBridgeHandler.install(false, null, true)`, on a class path without Logback, with the same result on both pins. The controls U16.3 and U16.6 omit the application's part: each system installs one bridge and removes it. U16.1 and U16.4 show what the pull request repaired: a bridge the application installed before Boot looked survives cleanup on the landing and not on the parent.

## Why both revisions agree

The landing adds one boolean to each system. [`LogbackLoggingSystem`](https://github.com/spring-projects/spring-boot/blob/b75932f259ccabfa8d2c628e82c8f0ce854fb225/core/spring-boot/src/main/java/org/springframework/boot/logging/logback/LogbackLoggingSystem.java#L142-L175) sets it when it installs and [reads it in `cleanUp()`](https://github.com/spring-projects/spring-boot/blob/b75932f259ccabfa8d2c628e82c8f0ce854fb225/core/spring-boot/src/main/java/org/springframework/boot/logging/logback/LogbackLoggingSystem.java#L336-L347). The removal itself is unchanged and goes by class. `SLF4JBridgeHandler.uninstall()` [removes every instance on the root](https://github.com/qos-ch/slf4j/blob/v_2.0.18/jul-to-slf4j/src/main/java/org/slf4j/bridge/SLF4JBridgeHandler.java#L143-L151), and Boot's [Log4j2 removal](https://github.com/spring-projects/spring-boot/blob/b75932f259ccabfa8d2c628e82c8f0ce854fb225/core/spring-boot/src/main/java/org/springframework/boot/logging/log4j2/Log4J2LoggingSystem.java#L220-L229) closes and removes every `Log4jBridgeHandler`. In this history the boolean is true, so the landing takes the parent's path.

## Whose obligation this is

The pull request states its aim: Boot was "tearing down a handler it never installed", and the change "tracks whether the bridge handler was installed by Spring Boot and only removes it during cleanup when that is the case". Read by its first half, the replacement is a handler Boot never installed and should stay. Read by its second half, Boot did install a bridge in this lifecycle and the removal is the designed case. That second reading is the strongest one against a defect, and the pull request describes its own scope as the asymmetry between installing and removing. Its two new tests, one for each system, install the application's bridge before `beforeInitialize()`. No documentation says which handler a cleanup may remove.

## Who can reach it

`SLF4JBridgeHandler.install()`, `Log4jBridgeHandler.install(...)` and the JUL root's `removeHandler` are public, and so are the two logging systems. The receipt is of these direct calls. No shipped caller was found that removes Boot's bridge and installs its own between Boot's `beforeInitialize()` and `cleanUp()`. A bridge the application installs before Boot looks is the case the landing now respects (U16.1 and U16.4).

## Limits and what would reopen this

- Two witnesses, one on each backend, with an emptied JUL root, Temurin 25.0.5+8 and the reconstructed `4.0.8-SNAPSHOT` archives of the pins. No application context was started and no released artifact was run.
- The behaviour is older than this pull request and the same on both pins. Nothing here is a regression.
- Upstream search, 22 December 2026: open and closed issues and pull requests of `spring-projects/spring-boot` for `SLF4JBridgeHandler` and `Log4jBridgeHandler` since July 2026. No exact match. Related and distinct: #33697 (open, the bridge is uninstalled too early during context close), #50969 (open pull request, restoring the default JUL root handler on Logback cleanup) and #52233 (open pull request, cleaning up the logging system after beans are destroyed).
- Reopen on a supported caller that replaces Boot's bridge during a lifecycle, or on a maintainer statement of which handler a cleanup owns. Nothing is prepared for upstream.
