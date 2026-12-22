# Two nulls the GELF repair leaves beside `short_message`

[Caller](public/caller/PublicCaller.java) · [Event helper](public/caller/EncodedEvent.java) · [Reader](public/caller/JsonPaths.java) · [Registered histories](plan.json) · [Deployment](original-deployment.json) · [JVM observations](runs/20261222-020556-boot-u21-u25-diagnos-u24-e0ee4313/observations.json) · [Executed class path](runs/20261222-020556-boot-u21-u25-diagnos-u24-e0ee4313/runtime.json)

Spring Boot #52507 writes the placeholder `(blank)` as the GELF `short_message` of a Logback event whose message is null, where the parent wrote a JSON null. This run added row U24.6 and registered it before any measurement: when an exception is attached, two neighbouring fields would keep a null after the merge. `full_message` would still begin with the text `null`, and `_error_message` would still be a JSON null for an exception without a message. Both did, on both pins.

## Reproduce U24.6

Use the pinned `core/spring-boot` archive with its recorded runtime class path, which holds Logback 1.5.38. These are the essential calls of the registered caller.

```java
LoggerContext context = new LoggerContext();
context.putObject(Environment.class.getName(),
        new MockEnvironment().withProperty("spring.application.name", "cart"));
StructuredLogEncoder encoder = new StructuredLogEncoder();
encoder.setContext(context);
encoder.setFormat("gelf");
encoder.start();

LoggingEvent event = new LoggingEvent();      // fixed instant, INFO, thread main, logger example.Cart, empty MDC
event.setMessage(null);
event.setThrowableProxy(new ThrowableProxy(new RuntimeException("boom")));
byte[] first = encoder.encode(event);

event = new LoggingEvent();                   // the same fixed values
event.setMessage("hold");
event.setThrowableProxy(new ThrowableProxy(new RuntimeException()));
byte[] second = encoder.encode(event);
```

The caller reads each record with a strict Jackson reader that takes no part in writing it.

| Event | Field | `ada21161199a` (parent) | `0b8c2a7ef227` (landing) |
|---|---|---|---|
| Null message, `RuntimeException("boom")` | `short_message` | JSON null | `"(blank)"` |
| | `full_message`, before the first frame | `null`, an empty line, `java.lang.RuntimeException: boom` | The same |
| | `_error_message` | `"boom"` | `"boom"` |
| Message `hold`, `RuntimeException()` | `short_message` | `"hold"` | `"hold"` |
| | `full_message`, before the first frame | `hold`, an empty line, `java.lang.RuntimeException` | The same |
| | `_error_message` | JSON null | JSON null |

The two events separate the causes. The word `null` at the start of `full_message` comes from the missing log message, and the JSON null at `_error_message` from the exception's own missing message. The brief's row U24.4 has both at once.

## Why the fields differ

The [landing](https://github.com/spring-projects/spring-boot/blob/0b8c2a7ef227e008fdc3dc397f8987bf4c90f5f7/core/spring-boot/src/main/java/org/springframework/boot/logging/logback/GraylogExtendedLogFormatStructuredLogFormatter.java#L78-L119) reads the message inside the placeholder method, so a null reaches the test for text. It left the other two fields as they were. `full_message` is [the formatted message joined to the stack trace as text](https://github.com/spring-projects/spring-boot/blob/0b8c2a7ef227e008fdc3dc397f8987bf4c90f5f7/core/spring-boot/src/main/java/org/springframework/boot/logging/logback/Extractor.java#L32-L34), and Java writes a null reference in a string as `null`. `_error_message` adapts the throwable with `as(...)`, and [Boot's `JsonWriter` does not call an adapter for a null value](https://github.com/spring-projects/spring-boot/blob/0b8c2a7ef227e008fdc3dc397f8987bf4c90f5f7/core/spring-boot/src/main/java/org/springframework/boot/json/JsonWriter.java#L715-L725): it writes the member with a JSON null. That is the mechanism the pull request describes for `short_message`.

## Whose obligation this is

The pull request states the first leftover itself: *`full_message` is unchanged and still starts with `null` when there's a stack trace.* It repairs the field Graylog rejects and says so. Under that reading neither leftover is a defect of this change, and that is the strongest reading against one.

The reading for a defect has two parts. The [GELF payload specification](https://archivedocs.graylog.org/en/latest/pages/gelf.html) gives an additional field the type *string (UTF-8) or number*, which a JSON null at `_error_message` does not meet. And a reader of the full message sees the word `null` where the application logged nothing.

## Who can reach it

Any application that logs through Logback with `logging.structured.format.*=gelf` and writes `log.error(ex.getMessage(), ex)` for an exception without a message produces both at once. The pull request reports that the merged output of that call is accepted by the `GelfDecoder` of `graylog2-server` 7.2.1. Read from that decoder's source, [a null additional field is skipped](https://github.com/Graylog2/graylog2-server/blob/7.2.1/graylog2-server/src/main/java/org/graylog2/inputs/codecs/GelfDecoder.java#L176-L178) and `full_message` is stored as the text it carries. No Graylog server was run here.

## Limits and what would reopen this

- Two events on Temurin 25.0.5+8, Logback 1.5.38 and the reconstructed `4.0.10-SNAPSHOT` archives of the pins. No released artifact and no Graylog server was run. The Log4j2 formatter is outside this row.
- Upstream on 22 December 2026: `main` at `4f153f065644` has the same lines. A search of open and closed issues and pull requests of `spring-projects/spring-boot` for GELF with `null`, `full_message` and `short_message` found no report of either leftover. Related and distinct: #52507 (this change), its forward ports #52546 and #52547, and #42158 (the pull request that added the format).
- Reopen on a GELF consumer that rejects or mis-shows either field. Nothing is prepared for upstream.
