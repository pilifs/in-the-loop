# The nanosecond reader rejects an earlier six-digit value

[Caller](public/caller/PublicCaller.java) · [Registered histories](plan.json) · [JVM readbacks](runs/20261215-023957-spring-05-data-obser-d08-af0b657a/observations.json) · [Executed classpath](runs/20261215-023957-spring-05-data-obser-d08-af0b657a/runtime.json) · [Review](review.md)

The two inputs differ by one nanosecond. The independent JDK reader finds a zero interval between the parent’s outputs and one nanosecond between the landing’s outputs. Both represent epoch second 1787885925. The sibling millisecond format keeps 643000000 ns.

## Read saved data before asking the formatter to write anything

```java
import java.time.Instant;
import org.springframework.data.elasticsearch.annotations.DateFormat;
import org.springframework.data.elasticsearch.core.convert.ElasticsearchDateConverter;

class SavedInstant {
    public static void main(String[] args) {
        var converter = ElasticsearchDateConverter.of(DateFormat.strict_date_optional_time_nanos);
        System.out.println(converter.parse("2026-08-28T02:58:45.643933Z", Instant.class));
    }
}
```

The checked caller takes each literal directly from its registration. The two strings independently match the D08.1 outputs.

| Literal fraction | Parent `cc7bd2b729ef` | Landing `cd1bd5246635` |
|---|---|---|
| D08.5 `.643933Z` | 643933000 ns | `DateTimeParseException` |
| D08.6 `.643933764Z` | `DateTimeParseException` | 643933764 ns |

The [six-digit pattern](https://github.com/spring-projects/spring-data-elasticsearch/blob/cc7bd2b729efbe05092fff16e91ef94feccdd189/src/main/java/org/springframework/data/elasticsearch/annotations/DateFormat.java#L90-L91) became a [nine-digit pattern](https://github.com/spring-projects/spring-data-elasticsearch/blob/cd1bd5246635e01033a37b3bd6d5ffadd25deba9/src/main/java/org/springframework/data/elasticsearch/annotations/DateFormat.java#L90-L91). The [converter’s retries](https://github.com/spring-projects/spring-data-elasticsearch/blob/cd1bd5246635e01033a37b3bd6d5ffadd25deba9/src/main/java/org/springframework/data/elasticsearch/core/convert/ElasticsearchDateConverter.java#L336-L358) change the target temporal type while retaining the same formatter. Neither parse failure had a cause. Formatting a JDK-parsed value immediately afterward still used the local width. A regression test can require accepting both saved widths while emitting nine digits.

**Deployment condition.** Reconstructed Spring Data 4.2.0-SNAPSHOT parent bea433eede5c and Commons bd0ccbb51254. The original setup stopped in test startup with the later parent POM. This observation covers the nanos converter itself. Entity-level fallbacks, historical published dependency bytes and any later fix remain open.
