# Spring Framework · Live collections, metadata and resource ownership

**10 merged pull requests · 41 claims · spring-projects/spring-framework**

## Objective

Can a caller trust both the reported result and the state that remains? Start with a null-valued key that disappears despite a false return. Follow that distinction through live views, annotation metadata, generated Java and the ownership of registered MBeans.

Every expected outcome is a prediction for the stated inputs. Record each side separately. A result on a later Spring revision cannot settle a claim here.

| Case | Merged PR | What the caller should be able to observe |
|---|---|---|
| **C01** | [#37737](https://github.com/spring-projects/spring-framework/pull/37737) | A null mapping still counts as a removal |
| **C02** | [#37865](https://github.com/spring-projects/spring-framework/pull/37865) | Bulk removal respects key spelling rules at equal sizes |
| **C03** | [#37395](https://github.com/spring-projects/spring-framework/pull/37395) | Primitive annotation arrays retain element order in diagnostics |
| **C04** | [#36915](https://github.com/spring-projects/spring-framework/pull/36915) | A StAX reader checks the requested element name |
| **C05** | [#36965](https://github.com/spring-projects/spring-framework/pull/36965) | Generated Java expressions preserve non-finite floating values |
| **C06** | [#37437](https://github.com/spring-projects/spring-framework/pull/37437) | Retry policy text shows only active timeouts |
| **C07** | [#37415](https://github.com/spring-projects/spring-framework/pull/37415) | The default collector advertises identity finishing |
| **C08** | [#37413](https://github.com/spring-projects/spring-framework/pull/37413) | A blank alias name still counts as a second supplied name |
| **C09** | [#36919](https://github.com/spring-projects/spring-framework/pull/36919) | Render method parameters from versioned class metadata |
| **C10** | [#37702](https://github.com/spring-projects/spring-framework/pull/37702) | Destroying an exporter leaves ignored MBeans in place |

## Setup and shared fixtures

Start from `jobs/profiles/spring-projects/spring-framework.json` and the Gradle wrapper at each revision. The profile proposes JDK 25 with 17, 21 and 25 toolchains. Prepare `spring-core` for the first nine cases and matching `spring-context` dependencies for the last. Use a full JDK for compilation and a private in-process MBean server for lifecycle observations.

Use the original module on each side with the same independently compiled caller wherever the API permits. Record the ordered classpath, compiler and runtime JDKs, artifact digests and resources. Reuse a deployment only when its pins and inputs match. Isolate static or thread-local state between histories. A fallback or partial build needs an explicit coverage limit.

For an imported whole brief, register any missing comparisons inside the owning setup workspace, using the exact URLs and pins in these sections. Use one setup request with distinct case identities. Preserve the first stop on any withheld position and continue independent cases.

**EW-1 and EW-3** · Use a fresh `LinkedCaseInsensitiveMap<String>` under `Locale.ROOT`. Insert `Key` before `Keep`, retain the live view, and log return value, key order and lookups after each mutation. Adapt the folded-key readback from `examples/483-spring-case-map-retry`. Replace its failed computation with each removal history.

**EW-2** · Share the annotation class loader and a small runtime marker factory. Use independent receivers for array rendering, stream collection and alias resolution. A shared annotation instance would hide the distinction between raw attributes and synthesized metadata.

## Evidence to return

Register every claim, control and challenge before measurement. Keep a fresh receiver per row except where a history explicitly retains state. Read sequences in the specified order. Capture exception type, cause and subsequent state separately. Record the plausible alternative that each challenge can distinguish.

Report bounded proof, counterexample, finite JVM observation and open question separately. A test result or isolated example cannot establish a universal property. Report which behavior changed as intended, which stayed fixed, which differed unexpectedly and what remains outside the evidence. For each case, record in the results page what earlier evidence or fixture the run reused, from which path and at which revision, or that it reused none.

## C01 · spring-projects/spring-framework#37737 — A null mapping still counts as a removal

The live key view reports a successful removal even when the old value was null.

**Merged [#37737](https://github.com/spring-projects/spring-framework/pull/37737)** · [Full comparison](https://github.com/spring-projects/spring-framework/compare/ecd5e5ee2e1fd50c57abe1acd762b7db945309bf...9d3ca1146f5640abbc9cce31140d13313ca73f09) · [Routing](#comparison-index)

Parent `ecd5e5ee2e1fd50c57abe1acd762b7db945309bf` → landed `9d3ca1146f5640abbc9cce31140d13313ca73f09`

**Public scenario.** Create a fresh `LinkedCaseInsensitiveMap<String>(Locale.ROOT)` with `Key → null`, then `Keep → y`. Retain `s = m.keySet()`. Record `m.containsKey("KEY")`, the result of `s.remove("KEY")`, then `m.containsKey("key")`, the ordered keys in `s` and a second identical removal.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| C01.1 · Intent | Remove `KEY` twice, sampling state between calls. | First return `false → true`. Both go from present to absent, retain `[Keep]` and return `false` on the second call. | A set removal reports a change in membership. A null old value is compatible with membership. | The merge returns false first, leaves a folded key present or reports a second change. |
| C01.2 · Variation | Change only the requested spelling to `Key` in both removals. | The first return remains `false → true`. Both leave `[Keep]`, the key absent and the second return false. | Exact and folded spellings designate one entry. | Exact case repairs the parent or changes the merged result. |
| C01.3 · Control | Change only the original value to `x`. | Both return true then false, with only `[Keep]` left after the first call. | The old mapping now has an unambiguous non-null value. | Either misses the first removal or touches the survivor. |
| C01.4 · Challenge | After the original first removal, put `key → z` and iterate the retained view, then read `m.get("KEY")`. | Despite the different first return, both must expose `[Keep, key]`, size 2 and `z`. | A new insertion belongs at the end and must use the new spelling. | A stale spelling, wrong order or failed uppercase read on either side. |

**Evidence and limits.** The PR and landed message describe the false result even though the key disappears. No test changed at this pin. A size-only check would pass before the fix.

**Technical notes.** `spring-core` only. Use a mutable map populated by `put`, since `Map.of` rejects null values. Preserve the original view through reinsertion.

**Earlier work and fixture.** `verification/projects/spring-projects/spring-framework/37394/055766eb50bb8aef0f92f8a274840134047ffb58-891f9f94dbd6dd4edcc8c6a86fd5907f0262b206/review.md` — Reuse the retained key view and backing-map readback. Use a single case-folding map here. EW-1 and EW-3 add a null value and check the retained view after reinsertion.

**Sources.** [Parent source](https://github.com/spring-projects/spring-framework/blob/ecd5e5ee2e1fd50c57abe1acd762b7db945309bf/spring-core/src/main/java/org/springframework/util/LinkedCaseInsensitiveMap.java) · [LinkedCaseInsensitiveMap.java](https://github.com/spring-projects/spring-framework/blob/9d3ca1146f5640abbc9cce31140d13313ca73f09/spring-core/src/main/java/org/springframework/util/LinkedCaseInsensitiveMap.java) · [spring-core/spring-core.gradle](https://github.com/spring-projects/spring-framework/blob/9d3ca1146f5640abbc9cce31140d13313ca73f09/spring-core/spring-core.gradle)

## C02 · spring-projects/spring-framework#37865 — Bulk removal respects key spelling rules at equal sizes

Bulk key and entry removal should match the map’s case-insensitive lookup regardless of the argument’s size.

**Merged [#37865](https://github.com/spring-projects/spring-framework/pull/37865)** · [Full comparison](https://github.com/spring-projects/spring-framework/compare/968d10cb65b8b851b7acfb28886f912749c0a069...6f5ec3a05eefe07b3c7f6f07fb806d3da543dea0) · [Routing](#comparison-index)

Parent `968d10cb65b8b851b7acfb28886f912749c0a069` → landed `6f5ec3a05eefe07b3c7f6f07fb806d3da543dea0`

**Public scenario.** Populate `LinkedCaseInsensitiveMap<String>(Locale.ROOT)` in order with `Key → x`, `Keep → y`. Call `m.keySet().removeAll(List.of("KEY", "Other"))`. Capture the return, ordered surviving keys and `m.containsKey("key")`. Repeat each row on a fresh map.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| C02.1 · Intent | Equal sizes, one case-only match and one miss. | `false, [Key, Keep], true → true, [Keep], false`. | The argument contains exactly one folded map key. A miss cannot spare it. | The merge preserves `Key`, loses `Keep` or reports no change. |
| C02.2 · Variation | Drop only `Other` so the argument is smaller. | Both give `true, [Keep], false`. | The same key is selected below the size boundary. | Either misses a case-only match with the shorter list. |
| C02.3 · Control | Keep two arguments and change `KEY` to `Key`. | Both give `true, [Keep], false`. | Ordinary string equality now also matches. | Either retains the exact key or removes both. |
| C02.4 · Challenge | Use `entrySet().removeAll` with the two entries `KEY → x` and `KEEP → wrong`. | `false, [Key, Keep], true → true, [Keep], false`. The value for `Keep` stays `y` on both. | Entry removal requires both the folded key and equal value. | The merge removes by key alone or fails to remove the matching pair. |
| C02.5 · Remaining defect | Retain `s = m.keySet()` and pass this live two-element view to `s.removeAll(s)`. Read the final order even on exception. | Parent should return true with `[]`. At this landing expect `ConcurrentModificationException` with `[Keep]` on a fail-fast OpenJDK iterator. Desired result is true with `[]` on both. | The merge iterates a live view while removing through the map. The maintainer identified this in the PR discussion. | A normal empty result on the landing disproves this prediction. Record any other partial state separately. |

**Evidence and limits.** The landed tests cover independent key and entry collections. The maintainer reports a follow-up in [52781fc](https://github.com/spring-projects/spring-framework/commit/52781fca7394bd405c18e42cff5d485ffa08ddae) for self-removal. Treat that as a known, pin-specific regression. A singleton argument alone bypasses the size boundary.

**Technical notes.** `spring-core` with a recorded OpenJDK build. The exception prediction concerns this iterator implementation, with one thread. Keep the follow-up outside the comparison. The self-removal row is a historical check on the original landing. Exclude the subsequent repair.

**Earlier work and fixture.** `verification/projects/spring-projects/spring-framework/37401/9bcdf1ad352a3700eb2718dd71f6f56d8dac8de5-e47c6c4ddc9f88c901a93497dd225b21d20e8d80/review.md` — Reuse the independent entry and value oracle. Check surviving values after removal. EW-1 and EW-3 add bulk key and entry views, equal sizes and a self-argument.

**Sources.** [Parent source](https://github.com/spring-projects/spring-framework/blob/968d10cb65b8b851b7acfb28886f912749c0a069/spring-core/src/main/java/org/springframework/util/LinkedCaseInsensitiveMap.java) · [LinkedCaseInsensitiveMap.java](https://github.com/spring-projects/spring-framework/blob/6f5ec3a05eefe07b3c7f6f07fb806d3da543dea0/spring-core/src/main/java/org/springframework/util/LinkedCaseInsensitiveMap.java) · [LinkedCaseInsensitiveMapTests.java](https://github.com/spring-projects/spring-framework/blob/6f5ec3a05eefe07b3c7f6f07fb806d3da543dea0/spring-core/src/test/java/org/springframework/util/LinkedCaseInsensitiveMapTests.java) · [spring-core/spring-core.gradle](https://github.com/spring-projects/spring-framework/blob/6f5ec3a05eefe07b3c7f6f07fb806d3da543dea0/spring-core/spring-core.gradle)

## C03 · spring-projects/spring-framework#37395 — Primitive annotation arrays retain element order in diagnostics

`AnnotationAttributes.toString()` should display the actual primitive values in entry and index order.

**Merged [#37395](https://github.com/spring-projects/spring-framework/pull/37395)** · [Full comparison](https://github.com/spring-projects/spring-framework/compare/9b93e5f635dd6576cf049f8e1f8f623968c88047...afaa8fddc869ff2b1f991720f114babc1fe49152) · [Routing](#comparison-index)

Parent `9b93e5f635dd6576cf049f8e1f8f623968c88047` → landed `afaa8fddc869ff2b1f991720f114babc1fe49152`

**Public scenario.** Construct `a = new AnnotationAttributes()`. Put `codes` with `v = new int[]{2, 7}`, then `tag` with `ok`. Call `a.toString()` and record the full string. For each parent prediction, `I(v)` denotes `String.valueOf(v)` on that exact primitive array in the same process.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| C03.1 · Intent | Render the two entries as inserted. | `{codes=I(v), tag=ok} → {codes=[2, 7], tag=ok}` after substituting the runtime identity string on the left. | Read indices 0 and 1 directly and retain key order. | The merge loses an index, changes separators or includes an array identity. |
| C03.2 · Variation | Reverse only the array elements to `[7, 2]`. | `{codes=I(v), tag=ok} → {codes=[7, 2], tag=ok}`. | An annotation array is ordered. Reversal must survive formatting. | The merge sorts values or still shows `[2, 7]`. |
| C03.3 · Control | Substitute `Integer[]{2, 7}`. | Both give `{codes=[2, 7], tag=ok}`. | An object array already has bracketed element rendering. | Boxed values change representation or `tag` moves. |
| C03.4 · Challenge | After the first rendering, change `v[1]` to `9`, read `a.get("codes")` and render again. | Both retain the same array object. The parent repeats its first text and the merge gives `{codes=[2, 9], tag=ok}`. | An alias to the stored array sees the update. Identity remains constant. | Stale merged text, a replaced object or a mutated first element. |

**Evidence and limits.** The PR reports identity-style primitive rendering and changed just the implementation. The maintainer added tests [separately](https://github.com/spring-projects/spring-framework/commit/cd219151ab7b8fd5a408c04c526c28c423f39e6c). A test checking only for a bracket would accept the old array identity.

**Technical notes.** `spring-core`. Use ordinary arrays and one map instance per history. Compute the identity reference at runtime and avoid comparing its hash across runs.

**Earlier work and fixture.** EW-2 adds a mutable primitive array and a second rendering of the same attributes. Use `jobs/profiles/spring-projects/spring-framework.json` for toolchain selection. No earlier verdict transfers.

**Sources.** [Parent source](https://github.com/spring-projects/spring-framework/blob/9b93e5f635dd6576cf049f8e1f8f623968c88047/spring-core/src/main/java/org/springframework/core/annotation/AnnotationAttributes.java) · [AnnotationAttributes.java](https://github.com/spring-projects/spring-framework/blob/afaa8fddc869ff2b1f991720f114babc1fe49152/spring-core/src/main/java/org/springframework/core/annotation/AnnotationAttributes.java) · [spring-core/spring-core.gradle](https://github.com/spring-projects/spring-framework/blob/afaa8fddc869ff2b1f991720f114babc1fe49152/spring-core/spring-core.gradle)

## C04 · spring-projects/spring-framework#36915 — A StAX reader checks the requested element name

`require` should verify a supplied namespace and local name even when the event type is correct.

**Merged [#36915](https://github.com/spring-projects/spring-framework/pull/36915)** · [Full comparison](https://github.com/spring-projects/spring-framework/compare/42c0a9bcc6755d0938f5b4854308c5e62856bfb9...d4fa386f8136d2330af1fa4f3b92d1888654e13b) · [Routing](#comparison-index)

Parent `42c0a9bcc6755d0938f5b4854308c5e62856bfb9` → landed `d4fa386f8136d2330af1fa4f3b92d1888654e13b`

**Public scenario.** With a namespace-aware `XMLInputFactory`, create an `XMLEventReader` over `<p:item xmlns:p="urn:a"/>`, then wrap it with `StaxUtils.createEventStreamReader`. Advance to `START_ELEMENT`. Call `require(type, namespace, local)` and record success or exception and the current event and expanded name immediately afterward.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| C04.1 · Intent | Require `START_ELEMENT`, `urn:b`, `item`. | Normal return → `XMLStreamException`. Both stay on the start of `{urn:a}item`. | Compare the actual namespace from the XML declaration with the requested URI. | Wrong URI accepted after merge or cursor advance on either pin. |
| C04.2 · Variation | Change only the requested URI to `null`. | Both succeed and stay on the same start. | Null leaves the namespace unrestricted. | Either rejects the omitted constraint or changes the event. |
| C04.3 · Control | Require `START_ELEMENT`, `urn:a`, `item`. | Both succeed and stay on the same start. | The prefix names exactly this expanded name. | Either rejects the correct name. |
| C04.4 · Challenge | Move to the matching `END_ELEMENT`, require `END_ELEMENT`, `urn:a`, `other`, then repeat with `item` without advancing. | First call succeeds → throws `XMLStreamException`. Both stay on the end and accept the corrected call. | The closing tag has the same expanded name. Validation leaves the cursor available for a retry. | The merge ignores the local name, or either side consumes the end tag. |

**Evidence and limits.** The upstream regression verifies namespace and local-name checks at a start tag. The end-tag retry adds a caller-visible state check. A type mismatch alone already failed on the parent.

**Technical notes.** `spring-core` and JDK `java.xml`. Hold the StAX provider fixed. Use the Spring adapter over an event reader so the provider’s native stream reader cannot answer in its place.

**Earlier work and fixture.** Use `jobs/profiles/spring-projects/spring-framework.json` for toolchain selection. No earlier verdict transfers.

**Sources.** [Parent source](https://github.com/spring-projects/spring-framework/blob/42c0a9bcc6755d0938f5b4854308c5e62856bfb9/spring-core/src/main/java/org/springframework/util/xml/AbstractXMLStreamReader.java) · [AbstractXMLStreamReader.java](https://github.com/spring-projects/spring-framework/blob/d4fa386f8136d2330af1fa4f3b92d1888654e13b/spring-core/src/main/java/org/springframework/util/xml/AbstractXMLStreamReader.java) · [XMLEventStreamReaderTests.java](https://github.com/spring-projects/spring-framework/blob/d4fa386f8136d2330af1fa4f3b92d1888654e13b/spring-core/src/test/java/org/springframework/util/xml/XMLEventStreamReaderTests.java) · [spring-core/spring-core.gradle](https://github.com/spring-projects/spring-framework/blob/d4fa386f8136d2330af1fa4f3b92d1888654e13b/spring-core/spring-core.gradle)

## C05 · spring-projects/spring-framework#36965 — Generated Java expressions preserve non-finite floating values

Code generated for non-finite floats and doubles should be valid Java expressions with the original type and value.

**Merged [#36965](https://github.com/spring-projects/spring-framework/pull/36965)** · [Full comparison](https://github.com/spring-projects/spring-framework/compare/2b5229ff8fa5c7b2b117e85f2c72f6f2f1e62f78...4a803961bc5f80cb4f7126091f298e1e76b33020) · [Routing](#comparison-index)

Parent `2b5229ff8fa5c7b2b117e85f2c72f6f2f1e62f78` → landed `4a803961bc5f80cb4f7126091f298e1e76b33020`

**Public scenario.** Render `ValueCodeGenerator.withDefaults().generateCode(value).toString()`. Insert the unmodified expression into a fresh static method returning `Object` in an otherwise empty class. Compile in memory with `ToolProvider.getSystemJavaCompiler()` and invoke on success. Record expression, compilation status, boxed class and value.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| C05.1 · Intent | Use `Float.POSITIVE_INFINITY`. | `InfinityF`, compilation fails → `java.lang.Float.POSITIVE_INFINITY`, compiles and returns positive infinite `Float`. | No binding for `InfinityF` exists in the fixture. The wrapper constant is typed and signed. | The merge fails compilation, widens to `Double` or loses the sign. |
| C05.2 · Variation | Change only the sign of the infinity. | `-InfinityF`, fails → `java.lang.Float.NEGATIVE_INFINITY`, compiles and returns negative infinite `Float`. | Negation reverses infinity’s sign and preserves its precision. | Same sign as the intent or different type on the merge. |
| C05.3 · Control | Use finite `0.5f`. | Both emit `0.5F`, compile and return `Float` equal to 0.5. | One half is exactly representable. The suffix determines boxing. | Either produces a different expression or boxed value. |
| C05.4 · Challenge | In separate compilations use `Double.NaN`, then `Float.NaN`. | Parent emits `(double) NaN` and `NaNF`, both fail. Merge emits `java.lang.Double.NaN` and `java.lang.Float.NaN`, both compile with respective wrapper and `isNaN` true. | Check wrapper type before the corresponding `isNaN` predicate. NaN has no equal numeric counterpart. | Either merged expression compiles into a finite or wrong-precision result, or fails. |

**Evidence and limits.** The PR describes unresolved identifiers and the regression compares generated text. In-memory compilation and boxed readback test whether a consumer can use it. A string containing `Infinity` is insufficient.

**Technical notes.** `spring-core` on the PR’s `7.0.x` target, with its relocated JavaPoet 0.10.0 and a full JDK with `jdk.compiler`. Treat a missing compiler as an unmet prerequisite. Use independent units with annotation processing off so one bad expression cannot mask a control. Use a package with no fields named NaN or Infinity, compile each expression independently, and keep the compiler diagnostic separate from the library return value.

**Earlier work and fixture.** Use `jobs/profiles/spring-projects/spring-framework.json` for toolchain selection. No earlier verdict transfers.

**Sources.** [Parent source](https://github.com/spring-projects/spring-framework/blob/2b5229ff8fa5c7b2b117e85f2c72f6f2f1e62f78/spring-core/src/main/java/org/springframework/aot/generate/ValueCodeGeneratorDelegates.java) · [ValueCodeGeneratorDelegates.java](https://github.com/spring-projects/spring-framework/blob/4a803961bc5f80cb4f7126091f298e1e76b33020/spring-core/src/main/java/org/springframework/aot/generate/ValueCodeGeneratorDelegates.java) · [ValueCodeGeneratorTests.java](https://github.com/spring-projects/spring-framework/blob/4a803961bc5f80cb4f7126091f298e1e76b33020/spring-core/src/test/java/org/springframework/aot/generate/ValueCodeGeneratorTests.java) · [spring-core/spring-core.gradle](https://github.com/spring-projects/spring-framework/blob/4a803961bc5f80cb4f7126091f298e1e76b33020/spring-core/spring-core.gradle)

## C06 · spring-projects/spring-framework#37437 — Retry policy text shows only active timeouts

A configured nonzero timeout becomes visible in the policy description while a disabled timeout remains implicit.

**Merged [#37437](https://github.com/spring-projects/spring-framework/pull/37437)** · [Full comparison](https://github.com/spring-projects/spring-framework/compare/f19cc58ee11496c2344bec06332c42c345b1dd26...b7edfc513e2eac6ddbccf3d4dca3a30ad4f43356) · [Routing](#comparison-index)

Parent `f19cc58ee11496c2344bec06332c42c345b1dd26` → landed `b7edfc513e2eac6ddbccf3d4dca3a30ad4f43356`

**Public scenario.** Build a fresh `RetryPolicy.builder().timeout(d).build()` and read `getTimeout()`, `getBackOff()` and `toString()` in that order. Below, substitute `B` with the full string from `getBackOff().toString()` on the same policy. The getter must equal `d` for every row.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| C06.1 · Intent | Set `d = Duration.ofMillis(42)`. | `DefaultRetryPolicy[backOff=B] → DefaultRetryPolicy[timeout=PT0.042S, backOff=B]`. | 42 milliseconds is 0.042 seconds. Use the duration’s ISO rendering. | The merge loses the fraction or omits or duplicates the field. |
| C06.2 · Variation | Change only `d` to `Duration.ZERO`. | Both give `DefaultRetryPolicy[backOff=B]` with zero from the timeout getter. | Zero disables the timeout and should have no diagnostic field. | Either renders `timeout=PT0S` or changes the getter. |
| C06.3 · Control | Leave the builder at defaults, with no `timeout` call. | Both have zero timeout and render `DefaultRetryPolicy[backOff=B]`. | Default and explicitly disabled describe the same configuration. | Default output and explicit-zero output differ on either side. |
| C06.4 · Challenge | Add `.includes(IOException.class)` before the original timeout and call `shouldRetry(new IOException())` after rendering. | Both return true. Both start with `DefaultRetryPolicy[includes=[java.io.IOException], ` then the parent has `backOff=B]` and the merge has `timeout=PT0.042S, backOff=B]`. | Enabled filters precede the timeout, which precedes the backoff. Reporting must leave the inclusion active. | Missing filter, reordered fields or the included exception no longer qualifies. |

**Evidence and limits.** The timeout regression checks the 42 ms getter and complete description. The PR title emphasizes zero, but the landed change also introduces the nonzero field. Checking the getter alone misses the difference.

**Technical notes.** `spring-core` with `org.springframework.core.retry.RetryPolicy` and `java.time.Duration`. Compare rendered state without sleeping or executing a retry.

**Earlier work and fixture.** Use `jobs/profiles/spring-projects/spring-framework.json` for toolchain selection. No earlier verdict transfers.

**Sources.** [Parent source](https://github.com/spring-projects/spring-framework/blob/f19cc58ee11496c2344bec06332c42c345b1dd26/spring-core/src/main/java/org/springframework/core/retry/DefaultRetryPolicy.java) · [DefaultRetryPolicy.java](https://github.com/spring-projects/spring-framework/blob/b7edfc513e2eac6ddbccf3d4dca3a30ad4f43356/spring-core/src/main/java/org/springframework/core/retry/DefaultRetryPolicy.java) · [RetryPolicyTests.java](https://github.com/spring-projects/spring-framework/blob/b7edfc513e2eac6ddbccf3d4dca3a30ad4f43356/spring-core/src/test/java/org/springframework/core/retry/RetryPolicyTests.java) · [spring-core/spring-core.gradle](https://github.com/spring-projects/spring-framework/blob/b7edfc513e2eac6ddbccf3d4dca3a30ad4f43356/spring-core/spring-core.gradle)

## C07 · spring-projects/spring-framework#37415 — The default collector advertises identity finishing

The default merged-annotation collector advertises identity finishing while the explicit-finisher overload conservatively omits that flag.

**Merged [#37415](https://github.com/spring-projects/spring-framework/pull/37415)** · [Full comparison](https://github.com/spring-projects/spring-framework/compare/2c4183c327bf700b704cbb5d64c569df9ebfd1a5...bba8142174471a8b3370bfca8cb6ddaa7514a789) · [Routing](#comparison-index)

Parent `2c4183c327bf700b704cbb5d64c569df9ebfd1a5` → landed `bba8142174471a8b3370bfca8cb6ddaa7514a789`

**Public scenario.** Declare a runtime-retained `@Tag` annotation with a single `String value()` member. Put `@Tag("a")` and `@Tag("b")` on separate marker classes. Read each via `MergedAnnotations.from(type).get(Tag.class)` and make an ordered sequential stream. Check `characteristics().contains(IDENTITY_FINISH)` on the selected `MergedAnnotationCollectors.toMultiValueMap` collector, collect, then read the `value` list. Record whether two calls to `Function.identity()` yield the same object in the chosen runtime.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| C07.1 · Intent | Use the no-argument collector on `[a, b]`. | Expect flag `false → true` and list `[a, b]` on both. | The default accumulated map is already the final result. A sequential ordered collector preserves encounter order. | The merge omits the flag or either side changes the values. |
| C07.2 · Variation | Reverse only stream order. | Flag `false → true` with `[b, a]` on both. | The finishing rule is independent of encounter order. | Flag depends on input order or the second list remains `[a, b]`. |
| C07.3 · Control | Use an explicit finisher that adds `done → true` to the map and returns it. | Both omit the flag, preserve `[a, b]` and return `done` list `[true]`. | A nontrivial finisher must run exactly once for the completed result. | The flag is set, the marker is absent or duplicated, or order changes. |
| C07.4 · Challenge | Use the overload with an explicit `Function.identity()` and `[a, b]`. | Parent flag depends on its reference comparison with the JDK identity function. Either flag is permitted there. Merge must omit it. Both return `[a, b]`. | The JDK defines identity by result, with no guarantee of a shared function instance. The merged explicit overload treats all supplied finishers alike. | The merge advertises identity or either result loses a value. |

**Evidence and limits.** The added tests check flags on three overload choices. Collection alone can look correct even when a flag is missing. Treat the predicted parent default as a runtime observation because lambda identity is implementation-dependent.

**Technical notes.** `spring-core`, JDK streams and runtime annotation retention. Use an explicit `<Tag>` type witness when required. Hold the JDK build constant.

**Earlier work and fixture.** `verification/projects/spring-projects/spring-framework/37319/cc8f1d348de70df2acd0c5a3c769742d81f30ee4-46da05492d831a8b8353e0f311de85d8987ce34b/review.md` — Reuse runtime-retained markers and ordered stream readback. Here the question concerns the collector finisher. EW-2 adds an encounter-ordered stream and a visible finisher.

**Sources.** [Parent source](https://github.com/spring-projects/spring-framework/blob/2c4183c327bf700b704cbb5d64c569df9ebfd1a5/spring-core/src/main/java/org/springframework/core/annotation/MergedAnnotationCollectors.java) · [MergedAnnotationCollectors.java](https://github.com/spring-projects/spring-framework/blob/bba8142174471a8b3370bfca8cb6ddaa7514a789/spring-core/src/main/java/org/springframework/core/annotation/MergedAnnotationCollectors.java) · [MergedAnnotationCollectorsTests.java](https://github.com/spring-projects/spring-framework/blob/bba8142174471a8b3370bfca8cb6ddaa7514a789/spring-core/src/test/java/org/springframework/core/annotation/MergedAnnotationCollectorsTests.java) · [spring-core/spring-core.gradle](https://github.com/spring-projects/spring-framework/blob/bba8142174471a8b3370bfca8cb6ddaa7514a789/spring-core/spring-core.gradle)

## C08 · spring-projects/spring-framework#37413 — A blank alias name still counts as a second supplied name

A nonempty `value` and `attribute` on one `@AliasFor` declaration must be rejected together, including whitespace-only strings.

**Merged [#37413](https://github.com/spring-projects/spring-framework/pull/37413)** · [Full comparison](https://github.com/spring-projects/spring-framework/compare/46c87e4577beabcaa28500948268a8b2c06df334...9b14f1c0337cca18e5678dff6dc624cad1a26e90) · [Routing](#comparison-index)

Parent `46c87e4577beabcaa28500948268a8b2c06df334` → landed `9b14f1c0337cca18e5678dff6dc624cad1a26e90`

**Public scenario.** Define runtime `@Base` with `String foo() default ""`. A runtime composed annotation carries `@Base`, with `String bar() default "v"` and `@AliasFor(annotation=Base.class, value=V, attribute=A)` on `bar`. Use distinct annotation and host classes per pair. Call `AnnotatedElementUtils.getMergedAnnotation(host, Base.class)` and read `foo()` or record the exception type and diagnostic.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| C08.1 · Intent | `V` is one space and `A` is `foo`. | Merged value `v` → `AnnotationConfigurationException` containing `but only one is permitted`. | Both alias names are nonempty. The target’s existence cannot excuse duplicate selectors. | The merge returns a value or reports target lookup instead. |
| C08.2 · Variation | Change only `V` to the empty string. | Both return `foo() = v`. | Empty is the annotation’s omission default. One valid selector remains. | Either rejects the declaration or leaves `foo` empty. |
| C08.3 · Control | Set both `V` and `A` to `foo`. | Both throw `AnnotationConfigurationException` containing `but only one is permitted`. | Supplying two identical names still selects both attributes. | Either accepts equal names or changes failure category. |
| C08.4 · Challenge | Swap the intent’s selectors so `V` is `foo` and `A` is one space. | Both throw `AnnotationConfigurationException`. Parent diagnostic contains `nonexistent`, merged diagnostic contains `but only one is permitted`. | Selector exclusivity should be decided before resolving either name, regardless of which slot holds whitespace. | The merge still looks up a blank target or accepts the declaration. |

**Evidence and limits.** Issue #37404 and the landed message describe the asymmetric parent outcome. The public tests assert the merged diagnostic. Checking only exception type misses the challenge.

**Technical notes.** `spring-core` reflection with the same compiled annotations at each pin. Retain runtime metadata and the literal single space. Use separate types so an earlier lookup cannot warm a different variant.

**Earlier work and fixture.** `verification/projects/spring-projects/spring-framework/37319/cc8f1d348de70df2acd0c5a3c769742d81f30ee4-46da05492d831a8b8353e0f311de85d8987ce34b/review.md` — Reuse isolated host classes and direct annotation lookup, with a composed alias as the new fixture. EW-2 adds separate composed annotation types for the two selector spellings.

**Sources.** [Parent source](https://github.com/spring-projects/spring-framework/blob/46c87e4577beabcaa28500948268a8b2c06df334/spring-core/src/main/java/org/springframework/core/annotation/AnnotationTypeMapping.java) · [AnnotationTypeMapping.java](https://github.com/spring-projects/spring-framework/blob/9b14f1c0337cca18e5678dff6dc624cad1a26e90/spring-core/src/main/java/org/springframework/core/annotation/AnnotationTypeMapping.java) · [AnnotatedElementUtilsTests.java](https://github.com/spring-projects/spring-framework/blob/9b14f1c0337cca18e5678dff6dc624cad1a26e90/spring-core/src/test/java/org/springframework/core/annotation/AnnotatedElementUtilsTests.java) · [spring-core/spring-core.gradle](https://github.com/spring-projects/spring-framework/blob/9b14f1c0337cca18e5678dff6dc624cad1a26e90/spring-core/spring-core.gradle) · [Related #37404](https://github.com/spring-projects/spring-framework/issues/37404)

## C09 · spring-projects/spring-framework#36919 — Render method parameters from versioned class metadata

Method diagnostics should preserve parameter order, array dimensions and package names for callers using the JDK class-file reader.

**Merged [#36919](https://github.com/spring-projects/spring-framework/pull/36919)** · [Full comparison](https://github.com/spring-projects/spring-framework/compare/34ed7a5e2262a0999b41215aa8f805c32780245b...6316c06a9772a88001e73f04b595eb10ee42f4cb) · [Routing](#comparison-index)

Parent `34ed7a5e2262a0999b41215aa8f805c32780245b` → landed `6316c06a9772a88001e73f04b595eb10ee42f4cb`

**Public scenario.** Compile a top-level `demo.Probe` with one public instance method `String sample(String[] names, int count)` marked with a runtime method annotation `demo.Tag`. Use `MetadataReaderFactory.create(Probe.class.getClassLoader()).getMetadataReader("demo.Probe").getAnnotationMetadata().getAnnotatedMethods("demo.Tag")`. Require exactly one method. Read its `toString()` and `getReturnTypeName()`. Prefix each argument list below with `public java.lang.String demo.Probe.sample` and require return name `java.lang.String` throughout.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| C09.1 · Intent | Read the declared `String[], int` signature. | `(.String[],.int)` → `(java.lang.String[],int)`. | The reflective parameter classes give the qualified component and primitive names in declaration order. | Either parameter is missing or wrongly qualified on the merge. |
| C09.2 · Variation | Reverse only the two parameters. Compile in a fresh fixture directory with the same class name. | `(.int,.String[])` → `(int,java.lang.String[])`. | The descriptor records the reversed parameter sequence. | The result reuses the original order or retains a leading dot. |
| C09.3 · Control | Use one ordinary reference parameter `String`. | Both render `(java.lang.String)` with the same prefix and return name. | A non-array reference already exposes a package directly. | Package, return type or modifiers change. |
| C09.4 · Challenge | Change the array to `String[][]` and obtain the same method through reflection. Join `Class.getTypeName()` values with commas. | `(.String[][],.int)` → `(java.lang.String[][],int)`. Only the merge should match the independent joined list. | The array rank comes from its descriptor and its package from the innermost component. | The merge loses a dimension or diverges from reflection. |

**Evidence and limits.** The landed regression checks a reference array and a primitive. Checking only the return type misses both parameter faults. The reversed signature and second array dimension are additional predictions.

**Technical notes.** Use the actual multi-release `spring-core` JAR and a common JDK 25. Confirm the [JDK 24+ factory delegate](https://github.com/spring-projects/spring-framework/blob/6316c06a9772a88001e73f04b595eb10ee42f4cb/spring-core/src/main/java24/org/springframework/core/type/classreading/MetadataReaderFactoryDelegate.java) selects the class-file reader. An ASM-only execution misses the changed class. Keep the annotation visible in each fixture loader.

**Earlier work and fixture.** Use `jobs/profiles/spring-projects/spring-framework.json` for toolchain selection. No earlier verdict transfers.

**Sources.** [Parent source](https://github.com/spring-projects/spring-framework/blob/34ed7a5e2262a0999b41215aa8f805c32780245b/spring-core/src/main/java24/org/springframework/core/type/classreading/ClassFileMethodMetadata.java) · [ClassFileMethodMetadata.java](https://github.com/spring-projects/spring-framework/blob/6316c06a9772a88001e73f04b595eb10ee42f4cb/spring-core/src/main/java24/org/springframework/core/type/classreading/ClassFileMethodMetadata.java) · [AbstractMethodMetadataTests.java](https://github.com/spring-projects/spring-framework/blob/6316c06a9772a88001e73f04b595eb10ee42f4cb/spring-core/src/test/java/org/springframework/core/type/AbstractMethodMetadataTests.java) · [spring-core/spring-core.gradle](https://github.com/spring-projects/spring-framework/blob/6316c06a9772a88001e73f04b595eb10ee42f4cb/spring-core/spring-core.gradle)

## C10 · spring-projects/spring-framework#37702 — Destroying an exporter leaves ignored MBeans in place

An exporter must unregister only resources it actually registered and must not announce an ignored registration.

**Merged [#37702](https://github.com/spring-projects/spring-framework/pull/37702)** · [Full comparison](https://github.com/spring-projects/spring-framework/compare/f2b1a54b5d721e06ab35fe5280cfd75ae468cdf9...162f89b12a31a8a441cfc5b70a41f28a5eac716f) · [Routing](#comparison-index)

Parent `f2b1a54b5d721e06ab35fe5280cfd75ae468cdf9` → landed `162f89b12a31a8a441cfc5b70a41f28a5eac716f`

**Public scenario.** Use `MBeanServerFactory.newMBeanServer()` with public standard `ProbeMBean` and `Probe` exposing `getName()`. Pre-register `foreign` at `A = test:type=A`, leaving `B = test:type=B` free. Configure `MBeanExporter` with this server and `IGNORE_EXISTING`, call `afterPropertiesSet()`, then `registerManagedResource(probe, objectName)` with `candidate` at A and `owned` at B. Read the `Name` attributes, call `destroy()`, then check `isRegistered` and reread survivors.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| C10.1 · Intent | Attempt A, then B. | Both show `[foreign, owned]` before destroy. Afterward neither name survives → A alone survives with `foreign`. | The exporter obtained B only. An ignored collision cannot transfer ownership. | The merge removes A, replaces its value or leaves B registered. |
| C10.2 · Variation | Reverse only the registration calls to B, then A. Read by name in A, B order. | Again both show `[foreign, owned]`, then neither survives → only `A = foreign` survives. | Inserting an unrelated owned name first cannot transfer ownership of A. | Either prediction differs with call order. |
| C10.3 · Control | Set `REPLACE_EXISTING` instead and attempt A then B. | Both expose `[candidate, owned]` and remove both on destroy. | Successful replacement gives the exporter responsibility for both resources. | Either leaves a registration behind or exposes the old value. |
| C10.4 · Challenge | Add a single nonthrowing `MBeanExporterListener` via `setListeners` before A then B under `IGNORE_EXISTING`. Log registration (+) and removal (−). | `[+A, +B, −A, −B] → [+B, −B]`. Final registrations match the intent. | Exporter callbacks should track its actual work. These pins traverse tracked names in insertion order. | An A callback survives on the merge, a B event is lost or order differs. |

**Evidence and limits.** The upstream test covers exporter startup with a configured bean map and describes loss after destroy. The public runtime-registration path also delegates to `doRegister`. Readback before destruction alone would miss the problem.

**Technical notes.** `spring-context` and its matching dependencies with `java.management`. A private in-process JMX registry is required to observe real name collisions and ownership after cleanup. Use a new registry per row and no remote transport or application context. Keep the registry local and release any surviving foreign fixture after recording the final state.

**Earlier work and fixture.** Use `jobs/profiles/spring-projects/spring-framework.json` for toolchain selection. No earlier verdict transfers.

**Sources.** [Parent source](https://github.com/spring-projects/spring-framework/blob/f2b1a54b5d721e06ab35fe5280cfd75ae468cdf9/spring-context/src/main/java/org/springframework/jmx/support/MBeanRegistrationSupport.java) · [MBeanRegistrationSupport.java](https://github.com/spring-projects/spring-framework/blob/162f89b12a31a8a441cfc5b70a41f28a5eac716f/spring-context/src/main/java/org/springframework/jmx/support/MBeanRegistrationSupport.java) · [MBeanExporterTests.java](https://github.com/spring-projects/spring-framework/blob/162f89b12a31a8a441cfc5b70a41f28a5eac716f/spring-context/src/test/java/org/springframework/jmx/export/MBeanExporterTests.java) · [spring-context/spring-context.gradle](https://github.com/spring-projects/spring-framework/blob/162f89b12a31a8a441cfc5b70a41f28a5eac716f/spring-context/spring-context.gradle)

## Comparison index

Every behavioral row targets `shipped-runtime` for callers of the shipped API. The route is `build-proof`. Its minimum input is the original module, ordered dependencies and observation JVM. Tests and documentation supply evidence about intent. Unobserved branches, secondary modules and broader performance effects remain outside the claims. The case order and decision digests identify the corresponding entries in the accompanying routing record.

| Case | Runtime subject | Files in comparison | Decision SHA-256 |
|---|---|---:|---|
| C01 | `subject-af0190bfc1b8` | 1 | `eaf9ec07e5626e8d1df66239cc9e9c85d1402a43f3e5b351201b1123f0c74a60` |
| C02 | `subject-af0190bfc1b8` | 2 | `1ef0e6099ff564a422869c80364c693aee79ebd97f2f3861b70556efc799252a` |
| C03 | `subject-af0190bfc1b8` | 1 | `d10929739eda37bc985ace07dc028d8e755c9322260fa9ded3c01b9641bcee67` |
| C04 | `subject-af0190bfc1b8` | 2 | `f8cb7a52ce7eb14c1cf7bbf377133666b44349595f307a3778fe36073051b0da` |
| C05 | `subject-af0190bfc1b8` | 2 | `2d0864a0b30f2b71235a40875bb67f61646fc9fbce8f02ce6a5dc484f3fc202d` |
| C06 | `subject-af0190bfc1b8` | 2 | `139a688efc68b07468d6fc96d3387c85bfca9d7effa0be4b693630602d91648b` |
| C07 | `subject-af0190bfc1b8` | 2 | `e4f55bba0ed980a095d6eb3788825141bd11887f3a0cda45eaeb9f6b0161cf0f` |
| C08 | `subject-af0190bfc1b8` | 2 | `b457df79b583463e7ee2df8f885af17735aac97b120a57e0c78ca7de0eead055` |
| C09 | `subject-af0190bfc1b8` | 2 | `764294e480f51cb0b68f39c68382cf80d4cf86e32216894da8d044c164aec3be` |
| C10 | `subject-af0190bfc1b8` | 2 | `7a91320f151740998c9456eba3fac79d42edbeb52c300dc1206f10be127e8232` |

## Stopping point

Account for all ten comparisons and all 41 rows. For each, publish the strongest justified result with its pins, bounds, controls and evidence path, or name the first unmet prerequisite and what would make a retry useful. Preserve disagreements with the predictions. Keep later repairs and unrelated changes outside these comparisons.
