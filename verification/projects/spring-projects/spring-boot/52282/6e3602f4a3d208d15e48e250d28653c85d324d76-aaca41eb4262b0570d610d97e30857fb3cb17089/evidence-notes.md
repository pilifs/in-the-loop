# The default table behind the MIME lookups

The [parent](https://github.com/spring-projects/spring-boot/blob/6e3602f4a3d208d15e48e250d28653c85d324d76/module/spring-boot-web-server/src/main/resources/org/springframework/boot/web/server/mime-mappings.properties) and [landing](https://github.com/spring-projects/spring-boot/blob/aaca41eb4262b0570d610d97e30857fb3cb17089/module/spring-boot-web-server/src/main/resources/org/springframework/boot/web/server/mime-mappings.properties) contain the same 29,269-byte resource. Its Git blob is `951aec0f86c1e787858aa2a70058faab4d31e888`. Both web-server JARs in the [setup inventories](handoff.json) contain `org/springframework/boot/web/server/mime-mappings.properties` with the same SHA-256 as that blob’s contents, `40224d462404c0108585268763812fd2443cfc3022c4f5afee752cf0c30d8034`.

The table has 1,021 distinct keys including `html=text/html`. A single HTML lookup can be satisfied by the implementation’s small common table. Checking the full collection against the packaged properties distinguishes that shortcut from a complete copy.

The [setup job](../../../../../results/2026/12/14/20261214-185432-spring-03-boot-b08-landed-tests-d3944aa9/result.json) ran 21 parent tests and 24 landed tests. Three landed tests failed when transplanted to the parent. They concern copying defaults, symmetric equality and making the defaults unmodifiable. A view held through its lazy owner’s first write needs its own observation.

## A view across the lazy owner's first write

The [caller](public/caller/PublicCaller.java) records the view, its owner, the value returned by the write and the original default. The critical sequence in B08.5 uses `org.springframework.boot.web.server.MimeMappings`.

```java
var owner = MimeMappings.lazyCopy(MimeMappings.DEFAULT);
var view = MimeMappings.unmodifiableMappings(owner);
String before = view.get("html");
String old = owner.add("html", "text/x-demo");
String after = view.get("html");
String current = owner.get("html");
```

| Pin | View before | Value replaced | View after | Owner after |
|---|---|---|---|---|
| `6e3602f4a3d2` | null | `text/html` | `text/x-demo` | `text/x-demo` |
| `aaca41eb4262` | `text/html` | `text/html` | `text/html` | `text/x-demo` |

[Both JVMs](runs/20261214-201315-spring-03-boot-obser-b08-74f8a1b1/observations.json) read `text/html` from the owner before the write and from the original after it. The table and the write succeeded. The difference lies in what the view follows.

The [parent constructor](https://github.com/spring-projects/spring-boot/blob/6e3602f4a3d208d15e48e250d28653c85d324d76/module/spring-boot-web-server/src/main/java/org/springframework/boot/web/server/MimeMappings.java#L73-L76) wraps the lazy object's initially empty local map. The [landed constructor](https://github.com/spring-projects/spring-boot/blob/aaca41eb4262b0570d610d97e30857fb3cb17089/module/spring-boot-web-server/src/main/java/org/springframework/boot/web/server/MimeMappings.java#L73-L77) obtains its map through `getMap()`. At construction that returns the source's populated table. The [first write](https://github.com/spring-projects/spring-boot/blob/aaca41eb4262b0570d610d97e30857fb3cb17089/module/spring-boot-web-server/src/main/java/org/springframework/boot/web/server/MimeMappings.java#L342-L381) switches the lazy owner to its local copy. The view still reads the source table.

The [API describes an unmodifiable view](https://github.com/spring-projects/spring-boot/blob/aaca41eb4262b0570d610d97e30857fb3cb17089/module/spring-boot-web-server/src/main/java/org/springframework/boot/web/server/MimeMappings.java#L150-L159). If reads must follow the supplied object, the regression should require `before` to equal `text/html` and `after` to equal `current`. If the contract permits a snapshot, the second read on the landing is consistent with that interpretation. The [registered question](plan.json) is limited to this distinction.
