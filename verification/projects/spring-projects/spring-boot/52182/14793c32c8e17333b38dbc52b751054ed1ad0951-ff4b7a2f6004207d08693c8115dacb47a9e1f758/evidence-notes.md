# A Unicode-escaped brace in a JSON list element

Spring Boot #52182 stops a brace inside a quoted string from counting as structure. It does not decode the JSON escape for the same brace, and neither does its parent. Row U07.5 registered that as a remaining defect before any run. Both pinned builds then returned what the row predicted.

## Reproduce U07.5

Use the pinned `core/spring-boot` module and its [recorded dependencies](original-deployment.json). The [full caller](public/caller/PublicCaller.java) constructs the basic parser directly. The essential call is below.

```java
String slash = Character.toString(92);
String input = "[\"" + slash + "u007b\",\"baz\"]";
var parsed = new org.springframework.boot.json.BasicJsonParser().parseList(input);
System.out.println(parsed);
```

The JSON sent to the parser is the 16 characters `["\u007b","baz"]`. The backslash is made at run time, so the Java compiler never sees an escape. [RFC 8259, section 7](https://www.rfc-editor.org/rfc/rfc8259#section-7) reads the six characters inside the first pair of quotes as one character, the opening brace. A reader that follows it returns `{` and then `baz`, as the landing does for the literal spelling in U07.1.

| Pin | [Original JVM observation](runs/20261221-120827-boot-u06-u10-json-co-u07-9a1003c9/observations.json) |
|---|---|
| `14793c32c8e1` (parent) | Two elements. The first is the five characters `u007b`, the second is `baz`. |
| `ff4b7a2f6004` (landing) | Two elements. The first is the five characters `u007b`, the second is `baz`. |

The caller also records that the input was 16 characters long with its backslash at index 2, so the escape reached the parser intact. The control U07.3 (`["x","baz"]`) returned `x` then `baz` on both pins. On the landing, U07.1 returned the literal brace as its own element, and U07.6 kept an escaped quote as data in front of a quoted brace. Of the spellings that carry a brace, the escaped one alone loses it.

## Why both revisions agree

The [parent tokenizer](https://github.com/spring-projects/spring-boot/blob/14793c32c8e17333b38dbc52b751054ed1ad0951/core/spring-boot/src/main/java/org/springframework/boot/json/BasicJsonParser.java#L121-L160) and the [landed tokenizer](https://github.com/spring-projects/spring-boot/blob/ff4b7a2f6004207d08693c8115dacb47a9e1f758/core/spring-boot/src/main/java/org/springframework/boot/json/BasicJsonParser.java#L121-L164) share the escape branch. At the top level a backslash is dropped and the next character is copied as it stands. That is right for `\"` and `\\` and for nothing else. The letter `u` is copied and the four hex digits follow as ordinary text. The change in #52182 moved the brace and bracket counting behind the in-string test and left this branch alone.

## Whose obligation this is

The [class documentation](https://github.com/spring-projects/spring-boot/blob/ff4b7a2f6004207d08693c8115dacb47a9e1f758/core/spring-boot/src/main/java/org/springframework/boot/json/BasicJsonParser.java#L18-L30) says the parser has limitations with respect to the JSON specification and gives string-only values as its example. That is the strongest reading against calling this a defect: a parser of last resort may leave an escape undecoded. The landing's [shared parser tests](https://github.com/spring-projects/spring-boot/blob/ff4b7a2f6004207d08693c8115dacb47a9e1f758/core/spring-boot/src/test/java/org/springframework/boot/json/AbstractJsonParserTests.java#L242-L331) cover the escaped quote and the escaped backslash and no other escape.

The maintainers settled the reading themselves. [#52528](https://github.com/spring-projects/spring-boot/pull/52528), "BasicJsonParser does not decode \b, \f, \n, \r, \t and \uXXXX escape sequences", was merged on 2 November 2026 with the label `type: bug` for 4.0.10 and forward-ported as [#52533](https://github.com/spring-projects/spring-boot/issues/52533) and [#52534](https://github.com/spring-projects/spring-boot/issues/52534). Its [tokenizer](https://github.com/spring-projects/spring-boot/blob/a8113be3b9b1263fbebafcf50c6c17d9341c68e6/core/spring-boot/src/main/java/org/springframework/boot/json/BasicJsonParser.java#L122-L187) converts the four hex digits of a top-level string, in the method the list reader and the map reader both use.

## Who can reach it

`BasicJsonParser` is a public class and `parseList` a public method. [`JsonParserFactory`](https://github.com/spring-projects/spring-boot/blob/ff4b7a2f6004207d08693c8115dacb47a9e1f758/core/spring-boot/src/main/java/org/springframework/boot/json/JsonParserFactory.java#L25-L33) returns this parser when neither Jackson nor Gson is on the class path, and Spring Boot then reads `SPRING_APPLICATION_JSON` and the Cloud Foundry service variables with it. The receipt is of the direct call. No application was started.

## Limits and what would reopen this

- One witness: one escape, the list reader, Temurin 25.0.5+8 and the two reconstructed `4.0.10-SNAPSHOT` archives. No released artifact was run.
- The witness was not run on `a8113be3b9b1`, the landing of #52528. Its [own comparison](../../52528/26538599508a0a95c00c41298f8f2356a5a0436b-a8113be3b9b1263fbebafcf50c6c17d9341c68e6/review.md) ran map values, and its parent holds the same source blob for this class as the landing here. Those rows agree with this one and settle nothing about it. That the later change repairs this list element is read from its source only.
- Upstream search, 21 December 2026: open and closed issues and pull requests of `spring-projects/spring-boot` for `BasicJsonParser`, alone and with `escape` and `unicode`. The exact matches are #52528 and its two forward ports. Related and distinct: #51907 to #51909 (escapes inside nested lists and maps), #14348 (an escaped quote), and the pull requests on colons in keys (#52545, #52665, #52794).
- Reopen with a successor assessment that runs the same list witness and the U07.3 control on `a8113be3b9b1` or on a release that contains #52528. Nothing is left to report upstream: the defect is older than this pull request and already repaired.
