# Two equal Criteria keys can reach different map buckets

A key built with a field named `a` stops matching a freshly built key for `b` in a map, even though both keys now describe `b` and compare equal in both directions. The change that caches the hash also leaves the enclosing key unaware when a retained child changes. Both histories finish all mutations **before** constructing the map.

[Caller](public/caller/PublicCaller.java) · [Registered histories](plan.json) · [JVM readbacks](runs/20261215-023957-spring-05-data-obser-d04-6b4c6045/observations.json) · [Executed classpath](runs/20261215-023957-spring-05-data-obser-d04-6b4c6045/runtime.json) · [Review](review.md)

## Reproduce with the public API

```java
import java.util.HashMap;
import org.springframework.data.elasticsearch.core.query.Criteria;
import org.springframework.data.elasticsearch.core.query.SimpleField;

class KeyLookup {
    static void read(Criteria key, Criteria probe) {
        var cache = new HashMap<Criteria, Integer>();
        cache.put(key, 7);
        System.out.println(key.equals(probe) + " " + probe.equals(key)
                + " " + (key.hashCode() == probe.hashCode())
                + " " + cache.get(key) + " " + cache.get(probe));
    }

    public static void main(String[] args) {
        var field = new SimpleField("a");
        var key = new Criteria(field);
        field.setName("b");
        read(key, new Criteria("b"));

        var child = new Criteria("b");
        var chain = new Criteria("a").and(child);
        child.not();
        read(chain, new Criteria("a").and(new Criteria("b").not()));
    }
}
```

The checked caller records the same five values for selectors `rename` and `late-child`. It also reads back the field name or the second node’s negation before inserting.

| Input | Parent `9aa65560cc9e` | Landing `c0dd082f4e28` |
|---|---|---|
| D04.5 rename the retained field | `true true true 7 7` | `true true false 7 null` |
| D04.6 negate the attached child | `true true true 7 7` | `true true false 7 null` |
| D04.7 negate it before attachment | `true true true 7 7` | `true true true 7 7` |

## Why the timing matters

The [parent hash](https://github.com/spring-projects/spring-data-elasticsearch/blob/9aa65560cc9e4c865c6f5ddc4d11170424917a8f/src/main/java/org/springframework/data/elasticsearch/core/query/Criteria.java#L889-L901) reads the field and the other chain members on demand. The [landing](https://github.com/spring-projects/spring-data-elasticsearch/blob/c0dd082f4e28a2cf13ee656f11036946e9d5c8bc/src/main/java/org/springframework/data/elasticsearch/core/query/Criteria.java#L912-L952) compares live state but returns a saved hash. It computes that hash at [construction](https://github.com/spring-projects/spring-data-elasticsearch/blob/c0dd082f4e28a2cf13ee656f11036946e9d5c8bc/src/main/java/org/springframework/data/elasticsearch/core/query/Criteria.java#L109-L117) and again at [attachment](https://github.com/spring-projects/spring-data-elasticsearch/blob/c0dd082f4e28a2cf13ee656f11036946e9d5c8bc/src/main/java/org/springframework/data/elasticsearch/core/query/Criteria.java#L272-L279). [Negation](https://github.com/spring-projects/spring-data-elasticsearch/blob/c0dd082f4e28a2cf13ee656f11036946e9d5c8bc/src/main/java/org/springframework/data/elasticsearch/core/query/Criteria.java#L198-L202) refreshes the affected child only. The direct negation lookup D04.4 succeeds on both revisions. The stale parent in D04.6 isolates propagation through a retained child.

D04.1–2 count field hash invocations after construction. Two and five reads each cost zero additional field hashes on the landing. No elapsed time is inferred.

**Deployment condition.** Reconstructed Spring Data 4.0.0-SNAPSHOT parent e357e6ada5b8 and Commons 44f0f3188be2. The original consumer stopped at compilation with the later snapshot. Both original project revisions used the same reconstructed dependencies. The historical published dependency bytes, concurrency and later releases remain outside the observation.
