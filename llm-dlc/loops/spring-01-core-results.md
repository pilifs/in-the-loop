# Spring Framework · Live collections, metadata and resource ownership

**All 41 registered histories ran on both original revisions.** The 82 JVM observations matched their registered predictions. In 27 histories the public observation differed across the pair. Fourteen were stable, including all ten independent controls. These are finite observations on the pinned JVM. The symbolic proof count is zero.

**One predicted regression was reproduced.** With two keys, passing the retained key set to its own `removeAll` cleared the parent map. At the #37865 landing it threw after removing one key. That is a concrete counterexample to complete self-removal at this pin. The later follow-up falls outside the comparison. [C02.5 review](../../verification/projects/spring-projects/spring-framework/37865/968d10cb65b8b851b7acfb28886f912749c0a069-6f5ec3a05eefe07b3c7f6f07fb806d3da543dea0/review.md)

The returned value and remaining state sometimes told different stories. In #37737, both maps lost their null mapping even though the parent reported failure. In #37702, both servers still exposed the foreign MBean immediately after a collision. Only the landed exporter preserved it through destruction. [Null mapping](../../verification/projects/spring-projects/spring-framework/37737/ecd5e5ee2e1fd50c57abe1acd762b7db945309bf-9d3ca1146f5640abbc9cce31140d13313ca73f09/review.md) · [Exporter lifecycle](../../verification/projects/spring-projects/spring-framework/37702/f2b1a54b5d721e06ab35fe5280cfd75ae468cdf9-162f89b12a31a8a441cfc5b70a41f28a5eac716f/review.md)

Each case below links the original comparison, its predictions, independently compiled caller, per-side observations and executed classpath. The third row is the unchanged control in each case. The last section links the four original stops and their recovery.

## C01 · Removing a key whose value is null

[C01 · #37737](../../verification/projects/spring-projects/spring-framework/37737/ecd5e5ee2e1fd50c57abe1acd762b7db945309bf-9d3ca1146f5640abbc9cce31140d13313ca73f09/review.md) · `ecd5e5ee2e1f` → `9d3ca1146f56` · [Plan](../../verification/projects/spring-projects/spring-framework/37737/ecd5e5ee2e1fd50c57abe1acd762b7db945309bf-9d3ca1146f5640abbc9cce31140d13313ca73f09/plan.json) · [Caller](../../verification/projects/spring-projects/spring-framework/37737/ecd5e5ee2e1fd50c57abe1acd762b7db945309bf-9d3ca1146f5640abbc9cce31140d13313ca73f09/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-framework/37737/ecd5e5ee2e1fd50c57abe1acd762b7db945309bf-9d3ca1146f5640abbc9cce31140d13313ca73f09/runs/20261214-130541-spring-01-core-obser-c01-afa99228/observations.json) · [Ordered artifacts](../../verification/projects/spring-projects/spring-framework/37737/ecd5e5ee2e1fd50c57abe1acd762b7db945309bf-9d3ca1146f5640abbc9cce31140d13313ca73f09/runs/20261214-130541-spring-01-core-obser-c01-afa99228/runtime.json)

The return value changed. Membership, order, the surviving value `Keep → y` and the next operation agreed. Each row retains the same key view with `Locale.ROOT`.

| Row | Request | Parent | Landing |
|---|---|---|---|
| C01.1 | Remove `KEY` twice | `false`, then `false` | `true`, then `false` |
| C01.2 | Remove `Key` twice | `false`, then `false` | `true`, then `false` |
| C01.3 · Control | Start with value `x` | `true`, then `false` | `true`, then `false` |
| C01.4 | Remove, then put `key → z` | `false`, then `[Keep, key]`, size 2, `KEY → z` | `true`, then the same order, size and lookup |

Both maps went from present to absent on the first removal, leaving only `Keep`. Checking size alone would have missed the difference. The retained view follows [#37394](../../verification/projects/spring-projects/spring-framework/37394/055766eb50bb8aef0f92f8a274840134047ffb58-891f9f94dbd6dd4edcc8c6a86fd5907f0262b206/review.md). The locale, folded membership and value readback adapt [Example 483](../../examples/483-spring-case-map-retry/caller/PublicCaller.java).

## C02 · Bulk removal and a live self-argument

[C02 · #37865](../../verification/projects/spring-projects/spring-framework/37865/968d10cb65b8b851b7acfb28886f912749c0a069-6f5ec3a05eefe07b3c7f6f07fb806d3da543dea0/review.md) · `968d10cb65b8` → `6f5ec3a05eef` · [Plan](../../verification/projects/spring-projects/spring-framework/37865/968d10cb65b8b851b7acfb28886f912749c0a069-6f5ec3a05eefe07b3c7f6f07fb806d3da543dea0/plan.json) · [Caller](../../verification/projects/spring-projects/spring-framework/37865/968d10cb65b8b851b7acfb28886f912749c0a069-6f5ec3a05eefe07b3c7f6f07fb806d3da543dea0/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-framework/37865/968d10cb65b8b851b7acfb28886f912749c0a069-6f5ec3a05eefe07b3c7f6f07fb806d3da543dea0/runs/20261214-130541-spring-01-core-obser-c02-05face36/observations.json) · [Ordered artifacts](../../verification/projects/spring-projects/spring-framework/37865/968d10cb65b8b851b7acfb28886f912749c0a069-6f5ec3a05eefe07b3c7f6f07fb806d3da543dea0/runs/20261214-130541-spring-01-core-obser-c02-05face36/runtime.json)

**C02.5 is a counterexample to complete self-removal on this landing.** The parent returned `true` and emptied the map. The landing removed `Key`, then threw `ConcurrentModificationException` with no cause. The live view still contained `Keep` and its value was `y`. The landing iterates the supplied collection while removing through the map. Here that collection is the same live view. The PR discussion already identifies this case. The review records candidate `RC-5a79621490`. [Original observations](../../verification/projects/spring-projects/spring-framework/37865/968d10cb65b8b851b7acfb28886f912749c0a069-6f5ec3a05eefe07b3c7f6f07fb806d3da543dea0/review.md)

| Row | Argument to removeAll | Parent result and keys | Landing result and keys |
|---|---|---|---|
| C02.1 | `[KEY, Other]` | `false [Key, Keep]` | `true [Keep]` |
| C02.2 | `[KEY]` | `true [Keep]` | `true [Keep]` |
| C02.3 · Control | `[Key, Other]` | `true [Keep]` | `true [Keep]` |
| C02.4 | Entries `KEY → x`, `KEEP → wrong` | `false [Key, Keep]` | `true [Keep]` |
| C02.5 · Remaining defect | Retained `s.removeAll(s)` | `true []` | Exception with `[Keep]` |

Folded membership agreed with the listed keys after every call, including the exceptional exit. The mismatched pair in C02.4 left `Keep → y` on both pins.

The entry challenge reads the surviving value independently. It adapts [#37401](../../verification/projects/spring-projects/spring-framework/37401/9bcdf1ad352a3700eb2718dd71f6f56d8dac8de5-e47c6c4ddc9f88c901a93497dd225b21d20e8d80/review.md) and the folded readback in [Example 483](../../examples/483-spring-case-map-retry/caller/PublicCaller.java). The self-argument uses one thread and the iterator in the pinned OpenJDK build. The maintainer identified a later fix for this case. [Follow-up 52781fca7394](https://github.com/spring-projects/spring-framework/commit/52781fca7394bd405c18e42cff5d485ffa08ddae)

## C03 · Primitive arrays in annotation diagnostics

[C03 · #37395](../../verification/projects/spring-projects/spring-framework/37395/9b93e5f635dd6576cf049f8e1f8f623968c88047-afaa8fddc869ff2b1f991720f114babc1fe49152/review.md) · `9b93e5f635dd` → `afaa8fddc869` · [Plan](../../verification/projects/spring-projects/spring-framework/37395/9b93e5f635dd6576cf049f8e1f8f623968c88047-afaa8fddc869ff2b1f991720f114babc1fe49152/plan.json) · [Caller](../../verification/projects/spring-projects/spring-framework/37395/9b93e5f635dd6576cf049f8e1f8f623968c88047-afaa8fddc869ff2b1f991720f114babc1fe49152/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-framework/37395/9b93e5f635dd6576cf049f8e1f8f623968c88047-afaa8fddc869ff2b1f991720f114babc1fe49152/runs/20261214-130541-spring-01-core-obser-c03-3ccb39ea/observations.json) · [Ordered artifacts](../../verification/projects/spring-projects/spring-framework/37395/9b93e5f635dd6576cf049f8e1f8f623968c88047-afaa8fddc869ff2b1f991720f114babc1fe49152/runs/20261214-130541-spring-01-core-obser-c03-3ccb39ea/runtime.json)

Here `I(v)` means the identity string obtained from that exact array in the same JVM. Each cell gives the complete value of `codes` in the output `{codes=…, tag=ok}`. The observation receipt retains the full strings and the identity reference.

| Row | Input | Parent | Landing |
|---|---|---|---|
| C03.1 | Primitive 2, 7 | `I(v)` | `[2, 7]` |
| C03.2 | Primitive 7, 2 | `I(v)` | `[7, 2]` |
| C03.3 · Control | Boxed 2, 7 | `[2, 7]` | `[2, 7]` |
| C03.4 | Set index 1 to 9 after the first read | `I(v)` twice | `[2, 7]`, then `[2, 9]` |

Both revisions stored the original array and preserved its first element. This case used a fresh attributes map and arrays, with no earlier fixture or verdict.

## C04 · Requiring an expanded XML name

[C04 · #36915](../../verification/projects/spring-projects/spring-framework/36915/42c0a9bcc6755d0938f5b4854308c5e62856bfb9-d4fa386f8136d2330af1fa4f3b92d1888654e13b/review.md) · `42c0a9bcc675` → `d4fa386f8136` · [Plan](../../verification/projects/spring-projects/spring-framework/36915/42c0a9bcc6755d0938f5b4854308c5e62856bfb9-d4fa386f8136d2330af1fa4f3b92d1888654e13b/plan.json) · [Caller](../../verification/projects/spring-projects/spring-framework/36915/42c0a9bcc6755d0938f5b4854308c5e62856bfb9-d4fa386f8136d2330af1fa4f3b92d1888654e13b/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-framework/36915/42c0a9bcc6755d0938f5b4854308c5e62856bfb9-d4fa386f8136d2330af1fa4f3b92d1888654e13b/runs/20261214-130541-spring-01-core-obser-c04-bfc9b84e/observations.json) · [Ordered artifacts](../../verification/projects/spring-projects/spring-framework/36915/42c0a9bcc6755d0938f5b4854308c5e62856bfb9-d4fa386f8136d2330af1fa4f3b92d1888654e13b/runs/20261214-130541-spring-01-core-obser-c04-bfc9b84e/runtime.json)

Every call left the cursor on the same event and expanded name `{urn:a}item`. Both exceptions had a null cause.

| Row | Constraint | Parent | Landing |
|---|---|---|---|
| C04.1 | Start, `urn:b`, `item` | Accepted | `XMLStreamException` |
| C04.2 | Start, omitted namespace, `item` | Accepted | Accepted |
| C04.3 · Control | Start, `urn:a`, `item` | Accepted | Accepted |
| C04.4 | End, `urn:a`, `other`, then `item` | Accepted twice | `XMLStreamException`, then accepted without advancing |

The namespace-aware JDK provider supplied events to Spring’s `XMLEventStreamReader`. The observation reads the cursor immediately after each call. This case used a fresh XML document and adapter, with no earlier fixture or verdict.

## C05 · Compiling generated floating-point expressions

[C05 · #36965](../../verification/projects/spring-projects/spring-framework/36965/2b5229ff8fa5c7b2b117e85f2c72f6f2f1e62f78-4a803961bc5f80cb4f7126091f298e1e76b33020/review.md) · `2b5229ff8fa5` → `4a803961bc5f` · [Plan](../../verification/projects/spring-projects/spring-framework/36965/2b5229ff8fa5c7b2b117e85f2c72f6f2f1e62f78-4a803961bc5f80cb4f7126091f298e1e76b33020/plan.json) · [Caller](../../verification/projects/spring-projects/spring-framework/36965/2b5229ff8fa5c7b2b117e85f2c72f6f2f1e62f78-4a803961bc5f80cb4f7126091f298e1e76b33020/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-framework/36965/2b5229ff8fa5c7b2b117e85f2c72f6f2f1e62f78-4a803961bc5f80cb4f7126091f298e1e76b33020/runs/20261214-130541-spring-01-core-obser-c05-d78075a0/observations.json) · [Ordered artifacts](../../verification/projects/spring-projects/spring-framework/36965/2b5229ff8fa5c7b2b117e85f2c72f6f2f1e62f78-4a803961bc5f80cb4f7126091f298e1e76b33020/runs/20261214-130541-spring-01-core-obser-c05-d78075a0/runtime.json)

Each expression went unmodified into its own in-memory Java class with an `Object` return type and annotation processing off. Each reported compiler failure carried `compiler.err.cant.resolve.location`. Successful rows show the class of the returned object.

| Row | Input | Parent | Landing |
|---|---|---|---|
| C05.1 | Positive float infinity | `InfinityF` failed | `java.lang.Float.POSITIVE_INFINITY` compiled to positive infinite `Float` |
| C05.2 | Negative float infinity | `-InfinityF` failed | `java.lang.Float.NEGATIVE_INFINITY` compiled to negative infinite `Float` |
| C05.3 · Control | Finite float | `0.5F` compiled to `Float` 0.5 | `0.5F` compiled to `Float` 0.5 |
| C05.4 | Double NaN, then float NaN | `(double) NaN` and `NaNF` both failed | `java.lang.Double.NaN` and `java.lang.Float.NaN` compiled to `Double` and `Float`. Both passed the corresponding NaN check. |

This case used a new compiler fixture and isolated loaders on the original 7.0.x builds with JavaPoet 0.10.0. It reused no earlier fixture or verdict.

## C06 · What the retry policy prints and still does

[C06 · #37437](../../verification/projects/spring-projects/spring-framework/37437/f19cc58ee11496c2344bec06332c42c345b1dd26-b7edfc513e2eac6ddbccf3d4dca3a30ad4f43356/review.md) · `f19cc58ee114` → `b7edfc513e2e` · [Plan](../../verification/projects/spring-projects/spring-framework/37437/f19cc58ee11496c2344bec06332c42c345b1dd26-b7edfc513e2eac6ddbccf3d4dca3a30ad4f43356/plan.json) · [Caller](../../verification/projects/spring-projects/spring-framework/37437/f19cc58ee11496c2344bec06332c42c345b1dd26-b7edfc513e2eac6ddbccf3d4dca3a30ad4f43356/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-framework/37437/f19cc58ee11496c2344bec06332c42c345b1dd26-b7edfc513e2eac6ddbccf3d4dca3a30ad4f43356/runs/20261214-130541-spring-01-core-obser-c06-3fc68215/observations.json) · [Ordered artifacts](../../verification/projects/spring-projects/spring-framework/37437/f19cc58ee11496c2344bec06332c42c345b1dd26-b7edfc513e2eac6ddbccf3d4dca3a30ad4f43356/runs/20261214-130541-spring-01-core-obser-c06-3fc68215/runtime.json)

The getter agreed with the requested duration on every row. The table gives the complete contents inside `DefaultRetryPolicy[…]`, with `B` standing for that instance’s full `getBackOff().toString()` in the receipt.

| Row | Timeout on both pins | Parent fields | Landing fields |
|---|---|---|---|
| C06.1 | 42 ms | `backOff=B` | `timeout=PT0.042S, backOff=B` |
| C06.2 | Explicit zero | `backOff=B` | `backOff=B` |
| C06.3 · Control | Default zero | `backOff=B` | `backOff=B` |
| C06.4 | 42 ms with filter | `includes=[java.io.IOException], backOff=B` | `includes=[java.io.IOException], timeout=PT0.042S, backOff=B` |

After rendering C06.4, `shouldRetry(new IOException())` returned `true` on both pins.

Each row used a fresh policy and its own backoff text. No retry or sleep ran. There was no earlier fixture or verdict.

## C07 · Identity finishing and encounter order

[C07 · #37415](../../verification/projects/spring-projects/spring-framework/37415/2c4183c327bf700b704cbb5d64c569df9ebfd1a5-bba8142174471a8b3370bfca8cb6ddaa7514a789/review.md) · `2c4183c327bf` → `bba814217447` · [Plan](../../verification/projects/spring-projects/spring-framework/37415/2c4183c327bf700b704cbb5d64c569df9ebfd1a5-bba8142174471a8b3370bfca8cb6ddaa7514a789/plan.json) · [Caller](../../verification/projects/spring-projects/spring-framework/37415/2c4183c327bf700b704cbb5d64c569df9ebfd1a5-bba8142174471a8b3370bfca8cb6ddaa7514a789/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-framework/37415/2c4183c327bf700b704cbb5d64c569df9ebfd1a5-bba8142174471a8b3370bfca8cb6ddaa7514a789/runs/20261214-130541-spring-01-core-obser-c07-189c426d/observations.json) · [Ordered artifacts](../../verification/projects/spring-projects/spring-framework/37415/2c4183c327bf700b704cbb5d64c569df9ebfd1a5-bba8142174471a8b3370bfca8cb6ddaa7514a789/runs/20261214-130541-spring-01-core-obser-c07-189c426d/runtime.json)

| Row | Collector | Parent flag and values | Landing flag and values |
|---|---|---|---|
| C07.1 | Default | `false [a, b]` | `true [a, b]` |
| C07.2 | Default, reversed | `false [b, a]` | `true [b, a]` |
| C07.3 · Control | Explicit marker finisher | `false [a, b]`, `done=[true]` | `false [a, b]`, `done=[true]` |
| C07.4 | Explicit `Function.identity()` | `true [a, b]` | `false [a, b]` |

Two calls to `Function.identity()` returned the same object on this Temurin build. The parent prediction for C07.4 allowed either flag. Each sequential collection retained encounter order. The marker appeared exactly once for the nontrivial finisher. Runtime-retained marker classes and ordered stream readback adapt [#37319](../../verification/projects/spring-projects/spring-framework/37319/cc8f1d348de70df2acd0c5a3c769742d81f30ee4-46da05492d831a8b8353e0f311de85d8987ce34b/review.md).

## C08 · Whitespace and alias resolution

[C08 · #37413](../../verification/projects/spring-projects/spring-framework/37413/46c87e4577beabcaa28500948268a8b2c06df334-9b14f1c0337cca18e5678dff6dc624cad1a26e90/review.md) · `46c87e4577be` → `9b14f1c0337c` · [Plan](../../verification/projects/spring-projects/spring-framework/37413/46c87e4577beabcaa28500948268a8b2c06df334-9b14f1c0337cca18e5678dff6dc624cad1a26e90/plan.json) · [Caller](../../verification/projects/spring-projects/spring-framework/37413/46c87e4577beabcaa28500948268a8b2c06df334-9b14f1c0337cca18e5678dff6dc624cad1a26e90/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-framework/37413/46c87e4577beabcaa28500948268a8b2c06df334-9b14f1c0337cca18e5678dff6dc624cad1a26e90/runs/20261214-130541-spring-01-core-obser-c08-bef747ae/observations.json) · [Ordered artifacts](../../verification/projects/spring-projects/spring-framework/37413/46c87e4577beabcaa28500948268a8b2c06df334-9b14f1c0337cca18e5678dff6dc624cad1a26e90/runs/20261214-130541-spring-01-core-obser-c08-bef747ae/runtime.json)

Here `duplicate` denotes an `AnnotationConfigurationException` containing `but only one is permitted`. The exception rows all had a null cause.

| Row | `value`, `attribute` | Parent | Landing |
|---|---|---|---|
| C08.1 | One space, `foo` | `foo() = v` | Duplicate |
| C08.2 | Empty, `foo` | `foo() = v` | `foo() = v` |
| C08.3 · Control | `foo`, `foo` | Duplicate | Duplicate |
| C08.4 | `foo`, one space | `AnnotationConfigurationException` for a nonexistent attribute | Duplicate |

C08.4 changed which check rejected the declaration. Exception type alone would hide it. The fixture adapts the isolated hosts of [#37319](../../verification/projects/spring-projects/spring-framework/37319/cc8f1d348de70df2acd0c5a3c769742d81f30ee4-46da05492d831a8b8353e0f311de85d8987ce34b/review.md). Each pair has distinct runtime types, with the marker and host loaded together.

## C09 · Versioned method metadata

[C09 · #36919](../../verification/projects/spring-projects/spring-framework/36919/34ed7a5e2262a0999b41215aa8f805c32780245b-6316c06a9772a88001e73f04b595eb10ee42f4cb/review.md) · `34ed7a5e2262` → `6316c06a9772` · [Plan](../../verification/projects/spring-projects/spring-framework/36919/34ed7a5e2262a0999b41215aa8f805c32780245b-6316c06a9772a88001e73f04b595eb10ee42f4cb/plan.json) · [Caller](../../verification/projects/spring-projects/spring-framework/36919/34ed7a5e2262a0999b41215aa8f805c32780245b-6316c06a9772a88001e73f04b595eb10ee42f4cb/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-framework/36919/34ed7a5e2262a0999b41215aa8f805c32780245b-6316c06a9772a88001e73f04b595eb10ee42f4cb/runs/20261214-130541-spring-01-core-obser-c09-0adfe3c6/observations.json) · [Ordered artifacts](../../verification/projects/spring-projects/spring-framework/36919/34ed7a5e2262a0999b41215aa8f805c32780245b-6316c06a9772a88001e73f04b595eb10ee42f4cb/runs/20261214-130541-spring-01-core-obser-c09-0adfe3c6/runtime.json)

Every read yielded one annotated method, the prefix `public java.lang.String demo.Probe.sample` and return type `java.lang.String`. The table gives the rest of the exact diagnostic.

| Row | Fixture | Parent | Landing and independent reflection |
|---|---|---|---|
| C09.1 | Reference array and primitive | `(.String[],.int)` | `(java.lang.String[],int)` |
| C09.2 | Reverse the two parameters | `(.int,.String[])` | `(int,java.lang.String[])` |
| C09.3 · Control | Ordinary reference | `(java.lang.String)` | `(java.lang.String)` |
| C09.4 | Two dimensions | `(.String[][],.int)` | `(java.lang.String[][],int)` |

The first setup attempt ran 114 tests across the two pins and retained zero module JARs. Naming `spring-core` explicitly yielded the two multi-release JARs in receipt `2189b48d6426`. The corrected collector stored the inventories separately when four outputs could not be applied. The handoff verified the original collector digests. The transplanted test run recorded zero failures. [First C09 setup](../../verification/readiness/receipts/acec6919d92817242dabe6ad831057fa06b16226debb5caae9bb7d81076afc62.json) · [Recovered inventories](../../verification/projects/spring-projects/spring-framework/36919/34ed7a5e2262a0999b41215aa8f805c32780245b-6316c06a9772a88001e73f04b595eb10ee42f4cb/handoff.json)

On both pins JDK 25 loaded `ClassFileMetadataReaderFactory` and `ClassFileMethodMetadata`. The caller recorded `META-INF/versions/24` for the factory delegate and method metadata. The sole changed archive entry was `ClassFileMethodMetadata$Source.class` under that version. The four fresh `demo.Probe` classes had distinct digests, each identical across its pair. All used identical `demo.Tag` bytes. This case used fresh fixtures and no earlier verdict. [Runtime marker](../../verification/projects/spring-projects/spring-framework/36919/34ed7a5e2262a0999b41215aa8f805c32780245b-6316c06a9772a88001e73f04b595eb10ee42f4cb/public/fixtures/Tag.java)

## C10 · Which MBeans the exporter owns

[C10 · #37702](../../verification/projects/spring-projects/spring-framework/37702/f2b1a54b5d721e06ab35fe5280cfd75ae468cdf9-162f89b12a31a8a441cfc5b70a41f28a5eac716f/review.md) · `f2b1a54b5d72` → `162f89b12a31` · [Plan](../../verification/projects/spring-projects/spring-framework/37702/f2b1a54b5d721e06ab35fe5280cfd75ae468cdf9-162f89b12a31a8a441cfc5b70a41f28a5eac716f/plan.json) · [Caller](../../verification/projects/spring-projects/spring-framework/37702/f2b1a54b5d721e06ab35fe5280cfd75ae468cdf9-162f89b12a31a8a441cfc5b70a41f28a5eac716f/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-framework/37702/f2b1a54b5d721e06ab35fe5280cfd75ae468cdf9-162f89b12a31a8a441cfc5b70a41f28a5eac716f/runs/20261214-130541-spring-01-core-obser-c10-02aa9f1b/observations.json) · [Ordered artifacts](../../verification/projects/spring-projects/spring-framework/37702/f2b1a54b5d721e06ab35fe5280cfd75ae468cdf9-162f89b12a31a8a441cfc5b70a41f28a5eac716f/runs/20261214-130541-spring-01-core-obser-c10-02aa9f1b/runtime.json)

| Row | Registration order and policy | Both before destroy, A then B | Parent after destroy | Landing after destroy |
|---|---|---|---|---|
| C10.1 | A, B · ignore | `foreign, owned` | Both absent | A alone, `foreign` |
| C10.2 | B, A · ignore | `foreign, owned` | Both absent | A alone, `foreign` |
| C10.3 · Control | A, B · replace | `candidate, owned` | Both absent | Both absent |
| C10.4 | A, B · ignore with listener | `foreign, owned` | Both absent | A alone, `foreign` |

The listener recorded `[+A, +B, -A, -B]` on the parent and `[+B, -B]` on the landing. The parent reported the ignored registration and removed the foreign object. The landed exporter reported and removed only the object it registered.

Each row used its own private in-process server. The fixture read registrations by name before and after destroy, then removed surviving test objects. No earlier lifecycle fixture or verdict was reused.

## Inputs, original attempts and scope

The plans at `67c2e5b79fe9` registered 41 histories before measurement. All ten routing decisions reproduced the SHA-256 values in the brief, including both commits of C09. Each comparison names the exact setup case and the original pull request. The local mirror lacked a submitted-head ref for C02. Every result uses the supplied parent and landing. [Registered brief](spring-01-core.md) · [Comparison index](../../verification/project-submissions/4b4eebe30ab4eae7d4193c92fba1782fcd41cf593373c288db7ca934f3b77234/e0685199ef21df739e7d714c69f8b09eae7ea8bbae3ead609778d7f0b6792824.json) · [Input lock](../../verification/setups/spring-01-core/input-lock.json)

Each build used the Gradle distribution pinned by that revision’s wrapper, with JDKs 17, 21 and 25 available as their actual versions. One caller compilation against the landed module on Eclipse Temurin 25.0.5+8-LTS served both sides of each comparison. The launcher started a separate JVM per row and revision, verified the specified classes loaded from the original module and recorded the original classpath order, artifact digests and caller classes. The collector and alias cases loaded Spring and their runtime markers together. The attribute array, stream markers and alias hosts had separate lifetimes.

The 18 core deployments each have 26 classpath entries. The two context deployments have 35 each, including the five matching Spring sibling modules. In the setup inventories, only the primary module differed in each pair. Across 33 paired archives, 32 of 16,181 corresponding members changed, all class files. These are archive comparisons, with no claim about coverage of all changed methods. The input lock identifies the revisions by Git object ID. Five were unsigned and the signing keys for the other fifteen were outside the prepared keyring. [Setup record](../../verification/setups/spring-01-core/setup-record.md) · [Observation jobs](../../verification/experiments/spring-01-core/observations.manifest.json)

### Where the first jobs stopped

Six comparisons succeeded on their first attempt. Four jobs stopped before invoking a caller. The replacements at `981688ed10ee` used identical plans, public callers, fixtures, deployment declarations and readiness receipts. They resolved files by the digests in those receipts.

| Case and original execution | First lookup that failed | What made the next attempt possible |
|---|---|---|
| [C02](../../verification/projects/spring-projects/spring-framework/37865/968d10cb65b8b851b7acfb28886f912749c0a069-6f5ec3a05eefe07b3c7f6f07fb806d3da543dea0/runs/20261214-130541-spring-01-core-obser-c02-8d295e05/execution.json) | `reactor-core-3.9.1-SNAPSHOT.jar` | Use the exact bundle entry `reactor-core-3.9.1-20261209.070611-1.jar`. |
| [C04](../../verification/projects/spring-projects/spring-framework/36915/42c0a9bcc6755d0938f5b4854308c5e62856bfb9-d4fa386f8136d2330af1fa4f3b92d1888654e13b/runs/20261214-130541-spring-01-core-obser-c04-5f890eb5/execution.json) | `reactor-core-3.9.0-SNAPSHOT.jar` | Use `reactor-core-3.9.0-20261110.081737-24.jar` from this task’s bundle. |
| [C06](../../verification/projects/spring-projects/spring-framework/37437/f19cc58ee11496c2344bec06332c42c345b1dd26-b7edfc513e2eac6ddbccf3d4dca3a30ad4f43356/runs/20261214-130541-spring-01-core-obser-c06-f90e9b2e/execution.json) | `reactor-core-3.9.0-SNAPSHOT.jar` | Resolve the same timestamped filename against C06’s own digest and bundle. |
| [C10](../../verification/projects/spring-projects/spring-framework/37702/f2b1a54b5d721e06ab35fe5280cfd75ae468cdf9-162f89b12a31a8a441cfc5b70a41f28a5eac716f/runs/20261214-130541-spring-01-core-obser-c10-17065559/execution.json) | `spring-javapoet-repack-0.10.0.jar` | Keep the generated JavaPoet and Objenesis JARs by digest before Gradle’s work tree goes away. Resolve the timestamped Micrometer dependencies through the same classpath reader. |

The worker now shares dependency lookup with the classpath command. Tests cover different JARs with one filename, a changed retained file, the previous filename-based layout and a snapshot with different storage and launch names. [Classpath resolution](../../jobs/classpath.py) · [Project worker](../tools/project_worker.py) · [Batch history](../../verification/batches/spring-01-core-observations.json)

### Evidence reuse and replay

The fixture references above and the [Spring profile](../../jobs/profiles/spring-projects/spring-framework.json) were read at repository revision `00a2381f3d85`. Each case used the profile for setup. Example 483 compared `06c597ed6fa8` with `1b4955e49f06`. The earlier #37394, #37401 and #37319 links name both full source pins in their paths. The observations here all came from the ten new pairs.

The audit checked all 34 collected outputs across 14 attempts and all 538 ordered classpath entries. In separate copies of the reviews, changing a control left the dependent claims open. Changing each of the 31 other landing observations in turn refuted that prediction. The original reviews retain the observed values. All ten reports reopened by URL and landed revision. Each execution record identifies the job, and the JSON review names its source revision. Read the current grades from the published reviews with the ordered comparison index.

```sh
python3 llm-dlc/tools/brief_queue.py routing-report verification/project-submissions/4b4eebe30ab4eae7d4193c92fba1782fcd41cf593373c288db7ca934f3b77234/e0685199ef21df739e7d714c69f8b09eae7ea8bbae3ead609778d7f0b6792824.json
```

## Stopping point

Reached for ten comparisons, 41 registered histories and 82 original JVM observations. The 14 observation job receipts include four preserved classpath stops and ten successful measurements. All 41 predictions qualified with their controls. No row awaits a retry or an interpretation of maintainer intent.

The conclusions cover only these arguments, receivers, observation order and JDK. They leave other maps, iterator implementations, concurrent access, XML providers, numeric domains, annotation hierarchies, class-file readers and MBean replacement races open. The self-removal counterexample applies to the specified landing. No later repair was measured.
