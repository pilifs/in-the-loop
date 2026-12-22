# A colour converter started again without options keeps its first style

[Caller](public/caller/PublicCaller.java) · [Registered histories](plan.json) · [Deployment](original-deployment.json) · [JVM observations](runs/20261221-233646-boot-u16-u20-logging-u20-3473cc72/observations.json) · [Executed class path](runs/20261221-233646-boot-u16-u20-logging-u20-3473cc72/runtime.json)

Spring Boot #52228 moves the parsing of a `%clr` converter's options from every event to the converter's start. The start stores what it parsed only when there are options. The brief's row U20.5 registered, before any run, that a converter started a second time on an empty list would keep the first start's style on the landing. It did. The parent, which parses on every event, gave the level's own colour.

## Reproduce U20.5

Use the pinned `core/spring-boot` module on a class path with Logback, the deployment `logback`, with `AnsiOutput` forced on. These are the essential calls of the registered caller.

```java
ColorConverter converter = new ColorConverter();
converter.setChildConverter(new LiteralConverter<ILoggingEvent>("in"));
converter.setOptionList(List.of("bold, red"));
converter.start();
String first = converter.convert(warn);

converter.stop();
converter.setOptionList(List.of());
converter.start();
String second = converter.convert(warn);
```

`warn` is a Logback event of level WARN. `S(x)` below is the complete text: the escape character, `[`, x, `m`, `in`, the escape character and `[0;39m`.

| Pin | First conversion | After the second start |
|---|---|---|
| `43dfe6bb61d2` (parent) | `S(1;31)`, bold red | `S(33)`, the yellow of WARN |
| `4b6d48b07c61` (landing) | `S(1;31)`, bold red | `S(1;31)`, bold red |

The control U20.3 starts a new converter on an empty list and gives `S(33)` on both pins. U20.6 repeats the restart on three new converters. A second start on `blue` gives `S(34)` on both pins and one on `unknown` gives `S(33)` on both. A second start on a null list gives `S(33)` on the parent and `S(1;31)` on the landing. The stale style needs a second start that names no option at all.

## Why the revisions differ

The [parent](https://github.com/spring-projects/spring-boot/blob/43dfe6bb61d28ef0a4fae559d3984d77166b5757/core/spring-boot/src/main/java/org/springframework/boot/logging/logback/ColorConverter.java#L62-L83) reads the option list inside `transform`, for every event. The [landing](https://github.com/spring-projects/spring-boot/blob/4b6d48b07c615da0d0cd6a029ffc80307cda6531/core/spring-boot/src/main/java/org/springframework/boot/logging/logback/ColorConverter.java#L66-L95) keeps the parsed elements in a field. `start()` assigns the field inside the test for a non-empty list, nothing resets it, and `transform` reads the field alone.

## Whose obligation this is

Nothing in Logback's or Boot's documentation says a converter may be started twice on different options. A reader who expects `start()` to derive all its state from the current options sees a defect, and the parent behaved that way. The strongest reading against one is that Logback never does this to a converter: a layout [compiles its pattern at every start](https://github.com/qos-ch/logback/blob/v_1.5.38/logback-core/src/main/java/ch/qos/logback/core/pattern/PatternLayoutBase.java#L132-L154) and makes new converters for it. The pull request repairs a performance regression, and its tests start a converter at most once.

## Who can reach it

`ColorConverter` is a public class and `setOptionList`, `start`, `stop` and `convert` are public. The receipt is of these direct calls. On the ordinary route the stale style does not appear: U20.7 lays the same two events out through a `PatternLayout`, stops it, changes the pattern from `%clr(%msg){bold, red}` to `%clr(%msg)` and starts it again, and both pins give `S(1;31)` and then `S(33)`. That is one layout observed. That every Logback layout makes new converters at each start is read from the source linked above. No caller was found that restarts a converter it holds.

## Limits and what would reopen this

- One restart history with three variations and one layout, on Temurin 25.0.5+8, Logback 1.5.38 and the reconstructed `4.1.2-SNAPSHOT` archives of the pins. No released artifact was run.
- Timing, which is what the pull request changes, was not measured.
- Upstream search, 22 December 2026: open and closed issues and pull requests of `spring-projects/spring-boot` naming `ColorConverter` since July 2026. No exact match. Related and distinct: #52262 (the issue of this change), #52573 (open pull request, copying in `AnsiOutput` when disabled) and #52650 (closed pull request, CPU time when ANSI output is disabled).
- Reopen on a supported caller that starts one converter twice, or on a Logback release whose layouts keep their converters across a restart. Nothing is prepared for upstream.
