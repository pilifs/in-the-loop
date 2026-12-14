# A Unicode-escaped colon in a JSON key

The basic parser now decodes escapes in a string value, including a nested value. In a quoted name, decoding can expose a colon before the parser decides where the name ends.

## Reproduce B06.5

Use the pinned `core/spring-boot` module and its [recorded dependencies](original-deployment.json). The [full caller](public/caller/PublicCaller.java) selects the basic parser directly. The essential call is below.

```java
String slash = Character.toString(92);
String input = "{\"a" + slash + "u003Ab\":\"v\"}";
var parsed = new org.springframework.boot.json.BasicJsonParser().parseMap(input);
System.out.println(parsed.keySet());
System.out.println(parsed.get("a:b"));
```

The JSON sent to the parser is `{"a\u003Ab":"v"}`. The colon encoded by the six characters inside the quotes belongs to the name. A reader that preserves the name returns one entry, `a:b` mapped to `v`. The runtime construction keeps the Java source lexer out of the decoding step.

| Pin | [Original JVM observation](runs/20261214-201315-spring-03-boot-obser-b06-2e0bd02b/observations.json) |
|---|---|
| `26538599508a` | One key `au003Ab` mapped to the string `v`. The `a:b` lookup returned null. |
| `a8113be3b9b1` | No map returned. `JsonParseException` with cause `IllegalStateException`. |

Both fail the requested lookup. The change introduces an exception for this input on a path that previously returned a map with an incorrect key. B06.3 checks the same parser and a literal value. B06.4 checks that a backslash produced by decoding in a nested value survives as data.

## Why the two revisions differ

The [parent tokenizer](https://github.com/spring-projects/spring-boot/blob/26538599508a0a95c00c41298f8f2356a5a0436b/core/spring-boot/src/main/java/org/springframework/boot/json/BasicJsonParser.java#L122-L139) drops the backslash and keeps the letter and digits. The [landed tokenizer](https://github.com/spring-projects/spring-boot/blob/a8113be3b9b1263fbebafcf50c6c17d9341c68e6/core/spring-boot/src/main/java/org/springframework/boot/json/BasicJsonParser.java#L122-L188) decodes U+003A in the pair. The [map reader](https://github.com/spring-projects/spring-boot/blob/a8113be3b9b1263fbebafcf50c6c17d9341c68e6/core/spring-boot/src/main/java/org/springframework/boot/json/BasicJsonParser.java#L70-L88) then splits at the first colon. Its field-name check sees a fragment without a closing quote. [AbstractJsonParser](https://github.com/spring-projects/spring-boot/blob/a8113be3b9b1263fbebafcf50c6c17d9341c68e6/core/spring-boot/src/main/java/org/springframework/boot/json/AbstractJsonParser.java#L41-L50) wraps that failure.

A regression test can require exactly `Map.of("a:b", "v")` and keep the nested escape case beside it. This observation applies to the basic implementation at these two pins. It says nothing about which parser a particular application selects.
