# Spring Boot · Configuration, value semantics and diagnostics

**10 merged pull requests · 43 claims · spring-projects/spring-boot**

## Objective

Track information that can disappear as a value crosses an API boundary. Check restrictions after copying, property keys and origins after parsing, exact units at signed limits, hash lookup, eviction after reordering and the final character of a stack trace.

Every expected outcome is a prediction for the stated inputs. Record each side separately. A result on a later Spring revision cannot settle a claim here.

| Case | Merged PR | What the caller should be able to observe |
|---|---|---|
| **B01** | [#52877](https://github.com/spring-projects/spring-boot/pull/52877) | Annotation updates preserve binding restrictions |
| **B02** | [#52206](https://github.com/spring-projects/spring-boot/pull/52206) | Strict configuration names reject a dangling index |
| **B03** | [#52989](https://github.com/spring-projects/spring-boot/pull/52989) | Escaped key spaces distinguish adjacent properties |
| **B04** | [#52657](https://github.com/spring-projects/spring-boot/pull/52657) | Document separators keep the next indented property |
| **B05** | [#52557](https://github.com/spring-projects/spring-boot/pull/52557) | Microsecond output keeps the full signed range |
| **B06** | [#52528](https://github.com/spring-projects/spring-boot/pull/52528) | JSON string escapes decode once at the scalar boundary |
| **B07** | [#52205](https://github.com/spring-projects/spring-boot/pull/52205) | Equivalent origin-tracked resources share a map entry |
| **B08** | [#52282](https://github.com/spring-projects/spring-boot/pull/52282) | Copies and views retain default MIME mappings |
| **B09** | [#52991](https://github.com/spring-projects/spring-boot/pull/52991) | Changing exchange order preserves the newest records |
| **B10** | [#52992](https://github.com/spring-projects/spring-boot/pull/52992) | Stack traces keep their final characters at the exact limit |

## Setup and shared fixtures

Start with `jobs/profiles/spring-projects/spring-boot.json` and the pinned Gradle wrapper. The profile proposes JDK 25. Its conditional buildSrc exclusion applies only where its predicate holds. Preserve resource bytes and line endings. Choose the module named by each build link, including the separate web server and actuator modules.

Use the original module on each side with the same independently compiled caller wherever the API permits. Record the ordered classpath, compiler and runtime JDKs, artifact digests and resources. Reuse a deployment only when its pins and inputs match. Isolate static or thread-local state between histories. A fallback or partial build needs an explicit coverage limit.

For an imported whole brief, register any missing comparisons inside the owning setup workspace, using the exact URLs and pins in these sections. Use one setup request with distinct case identities. Preserve the first stop on any withheld position and continue independent cases.

**EW-1** · Build a `ByteArrayResource` from explicit ISO-8859-1 bytes, call `PropertiesPropertySourceLoader.load`, then inspect sources in returned order. The two cases share this caller. The loader source at the merge of #52657 and the parent of #52989 has Git blob `6d97623efcef7236afdda4c3de0dfd0d9e7f7256`. Build each pinned pair independently.

## Evidence to return

Register every claim, control and challenge before measurement. Keep a fresh receiver per row except where a history explicitly retains state. Read sequences in the specified order. Capture exception type, cause and subsequent state separately. Record the plausible alternative that each challenge can distinguish.

Report bounded proof, counterexample, finite JVM observation and open question separately. A test result or isolated example cannot establish a universal property. Report which behavior changed as intended, which stayed fixed, which differed unexpectedly and what remains outside the evidence. For each case, record in the results page what earlier evidence or fixture the run reused, from which path and at which revision, or that it reused none.

## B01 · spring-projects/spring-boot#52877 — Annotation updates preserve binding restrictions

A caller can replace annotations without allowing a previously excluded direct configuration value.

**Merged [#52877](https://github.com/spring-projects/spring-boot/pull/52877)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/ebd9a5094ee3286558fb30585daeb71fe1faa707...fbf092964d437bb92ffa7b75c3c6c0f405c8b666) · [Routing](#comparison-index)

Parent `ebd9a5094ee3286558fb30585daeb71fe1faa707` → landed `fbf092964d437bb92ffa7b75c3c6c0f405c8b666`

**Public scenario.** Start each history with `Bindable.of(String.class)`. Let R add `Bindable.BindRestriction.NO_DIRECT_PROPERTY` via `withBindRestrictions` and A apply `withAnnotations(marker)` using a runtime marker taken from an annotated class. Keep each returned target. Read `hasBindRestriction`, `getAnnotation` and the original target separately.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| B01.1 · Intent | Apply R then A. | Restriction absent → present. Both results carry the marker and the R intermediate stays restricted. | Updating annotations should change only that attribute of the descriptor. | The merged copy loses R, drops the marker or mutates its predecessor. |
| B01.2 · Variation | Reverse only the update order to A then R. | Both finish with the marker and restriction. The A intermediate remains unrestricted. | The two settings concern independent dimensions. | A disappears or the final target still permits direct matches. |
| B01.3 · Control | Apply only A to the fresh target. | Both show the marker and no restriction. | An annotation alone requests no restriction. | The merged target invents R or loses its annotation. |
| B01.4 · Challenge | Bind the R-then-A result to `x` with `new Binder(new MapConfigurationPropertySource(Map.of("x", "blue"))).bind("x", target)`. | Bound to `blue` → `isBound()` false. The A-only target binds to `blue` on both. | The documented restriction excludes the sole direct match. No descendant exists. | The flag survives but the merged binder returns `blue`, or the unrestricted control stops binding. |

**Evidence and limits.** The PR reports the R-then-A flag loss and notes that the framework normally uses the reverse order. The regression reads the flag. Earlier issue #18218 concerns annotation loss on value updates. Binding a real scalar checks whether the preserved flag matters to consumers.

**Technical notes.** `core/spring-boot` with Spring Core and the normal binding conversion dependencies. Use a marker with no conversion semantics. The [Binder lookup](https://github.com/spring-projects/spring-boot/blob/fbf092964d437bb92ffa7b75c3c6c0f405c8b666/core/spring-boot/src/main/java/org/springframework/boot/context/properties/bind/Binder.java) handles the direct-match rule without application startup.

**Earlier work and fixture.** Use `jobs/profiles/spring-projects/spring-boot.json` for the conditional Gradle buildSrc rule. No prior result covers these pins.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/ebd9a5094ee3286558fb30585daeb71fe1faa707/core/spring-boot/src/main/java/org/springframework/boot/context/properties/bind/Bindable.java) · [Bindable.java](https://github.com/spring-projects/spring-boot/blob/fbf092964d437bb92ffa7b75c3c6c0f405c8b666/core/spring-boot/src/main/java/org/springframework/boot/context/properties/bind/Bindable.java) · [BindableTests.java](https://github.com/spring-projects/spring-boot/blob/fbf092964d437bb92ffa7b75c3c6c0f405c8b666/core/spring-boot/src/test/java/org/springframework/boot/context/properties/bind/BindableTests.java) · [core/spring-boot/build.gradle](https://github.com/spring-projects/spring-boot/blob/fbf092964d437bb92ffa7b75c3c6c0f405c8b666/core/spring-boot/build.gradle) · [Related #18218](https://github.com/spring-projects/spring-boot/issues/18218)

## B02 · spring-projects/spring-boot#52206 — Strict configuration names reject a dangling index

Callers can distinguish a complete property name from one ending just after an opening bracket.

**Merged [#52206](https://github.com/spring-projects/spring-boot/pull/52206)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/07fc2a630ee9da4fa518f15d62b03d87a37588bc...54aa8e789e001ea43307d9ceb09eeb6f2031f2c4) · [Routing](#comparison-index)

Parent `07fc2a630ee9da4fa518f15d62b03d87a37588bc` → landed `54aa8e789e001ea43307d9ceb09eeb6f2031f2c4`

**Public scenario.** For each string, call `ConfigurationPropertyName.isValid`, `ofIfValid` and `of` independently. Record validity, nullability, parsed elements or `InvalidConfigurationPropertyNameException` and its invalid characters. Also retain `ConfigurationPropertyName.of("app")` as an append receiver.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| B02.1 · Intent | Pass `foo[` to all three methods. | True, non-null, one element `foo` → false, null, exception identifying `[`. | An index needs a matching closing bracket even if its contents are empty. | The merge accepts the token or the three public methods disagree. |
| B02.2 · Variation | Change only the prefix from `foo` to empty, leaving `[`. | True, non-null, zero elements → false, null, the same invalid character. | Removing the prefix cannot complete the index. | The merge silently normalizes `[` into an empty name. |
| B02.3 · Control | Pass `foo[0]`. | Both accept it and expose two elements with numeric index `0` last. | The closed numeric index satisfies the strict grammar. | A strict entry rejects it or loses its index. |
| B02.4 · Challenge | Call `app.append("foo[")`, then read the original `app` again. | Append succeeds with two elements → throws `InvalidConfigurationPropertyNameException`. The receiver stays `app` on both. | The suffix still has to be a valid element when composed with a valid parent. | The standalone parse rejects the suffix but merged append accepts it, or the receiver changes. |

**Evidence and limits.** The PR reports that the parent drops an empty final element. The landed tests distinguish strict creation from lenient `adapt`. An `adapt` result alone cannot establish strict validity. The append history exercises a second public entry.

**Technical notes.** `core/spring-boot`, Spring Core and plain `String` inputs. Compare individual elements using `Form.ORIGINAL` and count them even when the rendered string retains source punctuation.

**Earlier work and fixture.** Use `jobs/profiles/spring-projects/spring-boot.json` for the conditional Gradle buildSrc rule. No prior result covers these pins.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/07fc2a630ee9da4fa518f15d62b03d87a37588bc/core/spring-boot/src/main/java/org/springframework/boot/context/properties/source/ConfigurationPropertyName.java) · [ConfigurationPropertyName.java](https://github.com/spring-projects/spring-boot/blob/54aa8e789e001ea43307d9ceb09eeb6f2031f2c4/core/spring-boot/src/main/java/org/springframework/boot/context/properties/source/ConfigurationPropertyName.java) · [ConfigurationPropertyNameTests.java](https://github.com/spring-projects/spring-boot/blob/54aa8e789e001ea43307d9ceb09eeb6f2031f2c4/core/spring-boot/src/test/java/org/springframework/boot/context/properties/source/ConfigurationPropertyNameTests.java) · [core/spring-boot/build.gradle](https://github.com/spring-projects/spring-boot/blob/54aa8e789e001ea43307d9ceb09eeb6f2031f2c4/core/spring-boot/build.gradle)

## B03 · spring-projects/spring-boot#52989 — Escaped key spaces distinguish adjacent properties

Unescaped separator space is ignored while an escaped space remains part of the lookup key.

**Merged [#52989](https://github.com/spring-projects/spring-boot/pull/52989)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/0274313ccd4ecc8a669bcb0c5c447afa6cb4e51b...a5a20ef7269b31a92eac23ff946ac61460006bb1) · [Routing](#comparison-index)

Parent `0274313ccd4ecc8a669bcb0c5c447afa6cb4e51b` → landed `a5a20ef7269b31a92eac23ff946ac61460006bb1`

**Public scenario.** Use `new PropertiesPropertySourceLoader().load("keys", new ByteArrayResource(data))` with ISO-8859-1 text. The two physical lines are `plain=first` and `plain\ =second`, separated by LF. The second line contains one backslash then a space. On the single source, read `getProperty` first for `plain`, then for `plain` plus one space. Use an explicit byte array for the backslash-u variant to avoid compiler escape processing.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| B03.1 · Intent | Load the lines in the stated order. | `(second, null)` → `(first, second)`. | `java.util.Properties.load` treats escaped whitespace as key data, so the two assignments name distinct keys. | Either merged lookup misses its value or returns the other value. |
| B03.2 · Variation | Reverse only the two physical lines. | `(first, null)` → `(first, second)`. | A collision depends on the last assignment. Distinct keys do not. | Reversal changes either merged lookup. |
| B03.3 · Control | Remove only the backslash from the second line of the original fixture. | Both give `(second, null)`. | Unescaped separator whitespace ends the key and the last assignment wins. | The loader treats padding as a second key. |
| B03.4 · Challenge | Spell the escaped space as the literal six characters `\u0020` in the original input. Compare the same two lookups with `Properties.load`. | `(second, null)` → `(first, second)`, with merged results equal to the JDK reader. | Equivalent escape spellings should yield the same decoded key. | The merge handles a backslash-space but collapses its Unicode equivalent. |

**Evidence and limits.** The PR describes a collision. Its changed fixture feeds [the Java properties comparison](https://github.com/spring-projects/spring-boot/blob/a5a20ef7269b31a92eac23ff946ac61460006bb1/core/spring-boot/src/test/java/org/springframework/boot/env/OriginTrackedPropertiesLoaderTests.java) with list expansion disabled. The proposed public readback keeps the default expansion and avoids list syntax. A nonempty map alone hides the overwrite.

**Technical notes.** `core/spring-boot` with Spring Core. Use the [public property source loader](https://github.com/spring-projects/spring-boot/blob/a5a20ef7269b31a92eac23ff946ac61460006bb1/core/spring-boot/src/main/java/org/springframework/boot/env/PropertiesPropertySourceLoader.java) and a resource without an XML filename. Use one actual backslash in each resource escape. The classifier leaves the non-UTF-8 test resource open under `subject-54c12695335f`. Its two ISO-8859-1 byte sequences match the pinned Git blob IDs. Keep those bytes intact and verify test-resource placement separately from the executable loader question.

**Earlier work and fixture.** EW-1 adds the two distinct key spellings and a JDK properties oracle. Use `jobs/profiles/spring-projects/spring-boot.json` for the conditional Gradle buildSrc rule. No prior result covers these pins.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/0274313ccd4ecc8a669bcb0c5c447afa6cb4e51b/core/spring-boot/src/main/java/org/springframework/boot/env/OriginTrackedPropertiesLoader.java) · [OriginTrackedPropertiesLoader.java](https://github.com/spring-projects/spring-boot/blob/a5a20ef7269b31a92eac23ff946ac61460006bb1/core/spring-boot/src/main/java/org/springframework/boot/env/OriginTrackedPropertiesLoader.java) · [test-properties.properties](https://github.com/spring-projects/spring-boot/blob/a5a20ef7269b31a92eac23ff946ac61460006bb1/core/spring-boot/src/test/resources/org/springframework/boot/env/test-properties.properties) · [core/spring-boot/build.gradle](https://github.com/spring-projects/spring-boot/blob/a5a20ef7269b31a92eac23ff946ac61460006bb1/core/spring-boot/build.gradle)

## B04 · spring-projects/spring-boot#52657 — Document separators keep the next indented property

An allowed space at the end of a document separator must preserve the next property and its source coordinates.

**Merged [#52657](https://github.com/spring-projects/spring-boot/pull/52657)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/574496a65b73da4589fee7e42929e213fb85d4f9...3b8d0143a891e4d4cd04ae1c6c507155fbb33c08) · [Routing](#comparison-index)

Parent `574496a65b73da4589fee7e42929e213fb85d4f9` → landed `3b8d0143a891e4d4cd04ae1c6c507155fbb33c08`

**Public scenario.** Pass ISO-8859-1 `ByteArrayResource` data to `new PropertiesPropertySourceLoader().load("docs", resource)`. Use three LF-separated lines, `a=a`, `#---` plus one space, and two spaces followed by `b=b`. Read both keys with `getProperty` in each returned source, in list order. Braces below give the only present key and value.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| B04.1 · Intent | Load the original document pair. | `[{a=a}]` → `[{a=a}, {b=b}]`. | The separator delimits two nonempty documents. Leading padding precedes the second key. | The second source disappears, merges with the first or loses `b`. |
| B04.2 · Variation | Reverse which assignment occupies each slot, keeping the separator and indentation fixed. | `[{b=b}]` → `[{b=b}, {a=a}]`. | Only the slot after the separator is exposed to the cursor error. | The merge sorts documents by key or loses the new second assignment. |
| B04.3 · Control | Drop only the trailing space after `#---`. | Both return `[{a=a}, {b=b}]` in that order. | An unpadded separator already marks a document boundary. | A source vanishes or contains both keys. |
| B04.4 · Challenge | Remove indentation only, keeping the separator space. Read `OriginLookup.getOrigin(second, "b")` as `TextResourceOrigin` and format `getLocation()`. | Both return both documents in order. The one-based value position changes from `3:9` to `3:3`. | The value starts after the two characters `b=` on physical line three. | Correct values with stale column 9, missing origin or an incorrect line on the merge. |

**Evidence and limits.** The PR reports both the lost line and the stale column. Landed tests inspect the internal loader. The public source and origin retrieval check that indexing survives wrapping. A check of the document count alone misses the coordinate error.

**Technical notes.** `core/spring-boot` with Spring Core. The [public loader](https://github.com/spring-projects/spring-boot/blob/3b8d0143a891e4d4cd04ae1c6c507155fbb33c08/core/spring-boot/src/main/java/org/springframework/boot/env/PropertiesPropertySourceLoader.java) returns origin-aware sources. [Location formatting](https://github.com/spring-projects/spring-boot/blob/3b8d0143a891e4d4cd04ae1c6c507155fbb33c08/core/spring-boot/src/main/java/org/springframework/boot/origin/TextResourceOrigin.java) adds one to each zero-based coordinate.

**Earlier work and fixture.** EW-1 adds a document boundary, indentation and origin coordinates. Use `jobs/profiles/spring-projects/spring-boot.json` for the conditional Gradle buildSrc rule. No prior result covers these pins.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/574496a65b73da4589fee7e42929e213fb85d4f9/core/spring-boot/src/main/java/org/springframework/boot/env/OriginTrackedPropertiesLoader.java) · [OriginTrackedPropertiesLoader.java](https://github.com/spring-projects/spring-boot/blob/3b8d0143a891e4d4cd04ae1c6c507155fbb33c08/core/spring-boot/src/main/java/org/springframework/boot/env/OriginTrackedPropertiesLoader.java) · [OriginTrackedPropertiesLoaderTests.java](https://github.com/spring-projects/spring-boot/blob/3b8d0143a891e4d4cd04ae1c6c507155fbb33c08/core/spring-boot/src/test/java/org/springframework/boot/env/OriginTrackedPropertiesLoaderTests.java) · [core/spring-boot/build.gradle](https://github.com/spring-projects/spring-boot/blob/3b8d0143a891e4d4cd04ae1c6c507155fbb33c08/core/spring-boot/build.gradle)

## B05 · spring-projects/spring-boot#52557 — Microsecond output keeps the full signed range

Durations representable as a signed count of microseconds should print without overflowing an intermediate nanosecond count.

**Merged [#52557](https://github.com/spring-projects/spring-boot/pull/52557)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/7c1bef5e4d7d74642eca5defe24beec37f57810f...9ef5b48b9a077778763fc95224136c3aec843144) · [Routing](#comparison-index)

Parent `7c1bef5e4d7d74642eca5defe24beec37f57810f` → landed `9ef5b48b9a077778763fc95224136c3aec843144`

**Public scenario.** Create a `Duration` with `Duration.of(m, ChronoUnit.MICROS)`. Call `DurationStyle.SIMPLE.print(duration, ChronoUnit.MICROS)` and retain either the exact string or exception class. For readback use `DurationStyle.SIMPLE.parse(text)`.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| B05.1 · Intent | Take `m = Long.MAX_VALUE`. | `ArithmeticException` → `9223372036854775807us`. | The requested count fits exactly even though multiplying it by 1,000 exceeds `long`. | The merge throws, wraps around or prints a different unit. |
| B05.2 · Variation | Change only `m` to `Long.MIN_VALUE`. | `ArithmeticException` → `-9223372036854775808us`. | The negative endpoint is a valid signed count in its own right. | The merged result clips the endpoint or loses the sign. |
| B05.3 · Control | Print `Duration.ofNanos(-1999)` in the same unit. | Both return `-1us`. | Discarding a fractional microsecond truncates toward zero. | The result is `-2us`, unsigned or fractional. |
| B05.4 · Challenge | Add 999 ns to the positive endpoint, print and parse. Separately add 1,000 ns to that original endpoint and print. | Parent throws in both prints. Merge round-trips the first to exactly `m` microseconds and throws `ArithmeticException` on the second. | The final representable bucket spans 1,000 consecutive nanosecond counts. The next whole microsecond is out of range. | The merge rounds up early, silently saturates, or emits text that cannot be parsed back. |

**Evidence and limits.** The PR reports the positive endpoint on a main snapshot. The 4.0.x tests cover both signs, fractions and actual result overflow. A successful print of a small input gives no evidence about the intermediate range.

**Technical notes.** `core/spring-boot` with JDK `Duration` and `ChronoUnit`. Construct the endpoints directly in microseconds. Compute expected counts independently using integer division with arbitrary precision if needed.

**Earlier work and fixture.** Use `jobs/profiles/spring-projects/spring-boot.json` for the conditional Gradle buildSrc rule. No prior result covers these pins.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/7c1bef5e4d7d74642eca5defe24beec37f57810f/core/spring-boot/src/main/java/org/springframework/boot/convert/DurationStyle.java) · [DurationStyle.java](https://github.com/spring-projects/spring-boot/blob/9ef5b48b9a077778763fc95224136c3aec843144/core/spring-boot/src/main/java/org/springframework/boot/convert/DurationStyle.java) · [DurationStyleTests.java](https://github.com/spring-projects/spring-boot/blob/9ef5b48b9a077778763fc95224136c3aec843144/core/spring-boot/src/test/java/org/springframework/boot/convert/DurationStyleTests.java) · [core/spring-boot/build.gradle](https://github.com/spring-projects/spring-boot/blob/9ef5b48b9a077778763fc95224136c3aec843144/core/spring-boot/build.gradle)

## B06 · spring-projects/spring-boot#52528 — JSON string escapes decode once at the scalar boundary

The basic parser should decode a Unicode escape or a control escape into the character a caller expects, including inside nested objects.

**Merged [#52528](https://github.com/spring-projects/spring-boot/pull/52528)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/26538599508a0a95c00c41298f8f2356a5a0436b...a8113be3b9b1263fbebafcf50c6c17d9341c68e6) · [Routing](#comparison-index)

Parent `26538599508a0a95c00c41298f8f2356a5a0436b` → landed `a8113be3b9b1263fbebafcf50c6c17d9341c68e6`

**Public scenario.** Call `new BasicJsonParser().parseMap(text)` on the exact JSON text shown. Each displayed backslash is a literal input character. Observe the returned keys, the Java type and exact string at each named path, or the exception class. Construct the text at runtime to avoid Java source Unicode substitution.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| B06.1 · Intent | Parse `{"a":"x\u0026y"}`. | String `xu0026y` → string `x&y` at `a`. | Hexadecimal 0026 denotes the ampersand. | The merge returns the hex digits, a literal escape or a non-string. |
| B06.2 · Variation | Change only the escape to `\n` in `{"a":"x\ny"}`. | String `xny` → `x`, one LF, `y` in a three-character string. | The JSON newline escape denotes U+000A. | The merge retains the letter n, emits two characters for the escape or drops it. |
| B06.3 · Control | Parse `{"a":"x&y"}`. | Both return the string `x&y`. | The literal character needs no decoding. | Either reader modifies already decoded text. |
| B06.4 · Challenge | Parse `{"outer":{"a":"x\u005Cny"}}` and read `outer.a`. | String `xu005Cny` → the four characters x, backslash, n, y. | U+005C supplies a backslash as data. A second decoding pass would turn the following n into a line break. | The merged nested result has a newline, residual hex digits or no backslash. |
| B06.5 · Remaining defect | Parse `{"a\u003Ab":"v"}`. Require one key `a:b` with value `v`. | Parent is predicted to use `au003Ab` as the key. Merge is predicted to throw `JsonParseException`. Both lack the requested lookup. | U+003A in a quoted name is data. Token decoding precedes splitting at the first colon, so the decoded key can be split prematurely. | The expected key and value are recovered, or either revision differs from the predicted failure mode. |

**Evidence and limits.** The PR and shared parser tests cover values. Earlier issue #51907 describes a double decode in nested data. The key prediction follows from `tokenize` and `parseMapInternal`, with errors translated by [AbstractJsonParser](https://github.com/spring-projects/spring-boot/blob/a8113be3b9b1263fbebafcf50c6c17d9341c68e6/core/spring-boot/src/main/java/org/springframework/boot/json/AbstractJsonParser.java). It is unobserved. Checking one flat scalar cannot decide it.

**Technical notes.** `core/spring-boot` with Spring Core. Instantiate the shipped basic implementation directly so classpath-dependent Jackson or Gson selection cannot answer for it. Restrict the question to string keys and values. Construct JSON escapes as runtime characters so the Java source lexer cannot consume a Unicode escape before the parser sees it.

**Earlier work and fixture.** Use `jobs/profiles/spring-projects/spring-boot.json` for the conditional Gradle buildSrc rule. No prior result covers these pins.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/26538599508a0a95c00c41298f8f2356a5a0436b/core/spring-boot/src/main/java/org/springframework/boot/json/BasicJsonParser.java) · [BasicJsonParser.java](https://github.com/spring-projects/spring-boot/blob/a8113be3b9b1263fbebafcf50c6c17d9341c68e6/core/spring-boot/src/main/java/org/springframework/boot/json/BasicJsonParser.java) · [AbstractJsonParserTests.java](https://github.com/spring-projects/spring-boot/blob/a8113be3b9b1263fbebafcf50c6c17d9341c68e6/core/spring-boot/src/test/java/org/springframework/boot/json/AbstractJsonParserTests.java) · [core/spring-boot/build.gradle](https://github.com/spring-projects/spring-boot/blob/a8113be3b9b1263fbebafcf50c6c17d9341c68e6/core/spring-boot/build.gradle) · [Related #51907](https://github.com/spring-projects/spring-boot/issues/51907)

## B07 · spring-projects/spring-boot#52205 — Equivalent origin-tracked resources share a map entry

Two wrappers for the same resource and origin should compare equally and work as interchangeable collection keys.

**Merged [#52205](https://github.com/spring-projects/spring-boot/pull/52205)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/42b182259cc6d4f9ed67bb2f387fed7e6b2c4979...a9060ac592051d4fc91a164af81a79696d29f087) · [Routing](#comparison-index)

Parent `42b182259cc6d4f9ed67bb2f387fed7e6b2c4979` → landed `a9060ac592051d4fc91a164af81a79696d29f087`

**Public scenario.** Create `r = new ClassPathResource("one.txt")` without opening it. Use a local enum implementing `Origin` with constants ONE and TWO. Obtain distinct wrappers `a` and `b` by separately calling `OriginTrackedResource.of(r, ONE)`. Compare both directions, hash codes and collection use.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| B07.1 · Intent | Call `a.equals(b)` and compare hash codes. | False → true, with equal hashes on both. | The resource and origin are identical, so distinct wrappers describe the same value. | The merge still distinguishes equal pairs or gives them different hashes. |
| B07.2 · Variation | Reverse only the equality call to `b.equals(a)`. | False → true, matching the first direction on each revision. | Equality must be symmetric. | The reverse call disagrees or stays false on the merge. |
| B07.3 · Control | Keep `r` but construct `b` with TWO. | Both equality directions are false on both revisions. | A different origin distinguishes otherwise identical resources. | The merge ignores provenance. |
| B07.4 · Challenge | Insert `a` with value `old` into a `HashMap`. Put `b` with `new` and read back through `a`. | Parent returns null on the second put, size 2 and `old` via `a`. Merge returns `old`, size 1 and `new` via `a`. | A map replaces the entry for an equal key. Equal hashes alone cannot force replacement. | Direct equality passes but replacement, cardinality or retrieval fails. |

**Evidence and limits.** The PR describes a comparison against the wrong object in the wrapper. The prior test inadvertently repeated self-comparison. Its corrected distinct-wrapper assertion motivates an actual collection lookup. No resource contents participate.

**Technical notes.** `core/spring-boot` and Spring Core `ClassPathResource`. Keep both resources non-writable and use the same classloader. The [Origin contract](https://github.com/spring-projects/spring-boot/blob/a9060ac592051d4fc91a164af81a79696d29f087/core/spring-boot/src/main/java/org/springframework/boot/origin/Origin.java) calls for meaningful equality and hashing.

**Earlier work and fixture.** Use `jobs/profiles/spring-projects/spring-boot.json` for the conditional Gradle buildSrc rule. No prior result covers these pins.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/42b182259cc6d4f9ed67bb2f387fed7e6b2c4979/core/spring-boot/src/main/java/org/springframework/boot/origin/OriginTrackedResource.java) · [OriginTrackedResource.java](https://github.com/spring-projects/spring-boot/blob/a9060ac592051d4fc91a164af81a79696d29f087/core/spring-boot/src/main/java/org/springframework/boot/origin/OriginTrackedResource.java) · [OriginTrackedResourceTests.java](https://github.com/spring-projects/spring-boot/blob/a9060ac592051d4fc91a164af81a79696d29f087/core/spring-boot/src/test/java/org/springframework/boot/origin/OriginTrackedResourceTests.java) · [core/spring-boot/build.gradle](https://github.com/spring-projects/spring-boot/blob/a9060ac592051d4fc91a164af81a79696d29f087/core/spring-boot/build.gradle)

## B08 · spring-projects/spring-boot#52282 — Copies and views retain default MIME mappings

A copy of the default mapping table should expose the same MIME types and compare equally in both directions before mutation.

**Merged [#52282](https://github.com/spring-projects/spring-boot/pull/52282)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/6e3602f4a3d208d15e48e250d28653c85d324d76...aaca41eb4262b0570d610d97e30857fb3cb17089) · [Routing](#comparison-index)

Parent `6e3602f4a3d208d15e48e250d28653c85d324d76` → landed `aaca41eb4262b0570d610d97e30857fb3cb17089`

**Public scenario.** Obtain `d = MimeMappings.DEFAULT` and `c = new MimeMappings(d)`. Read `c.get("html")`, compare `getAll().size()` with the source size, and compare the two objects. Keep a fresh pair for each history. Use the actual packaged mappings.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| B08.1 · Intent | Read the copy and evaluate `d.equals(c)`. | Null, empty copy, false → `text/html`, same nonzero size as `d`, true. | A copy starts with the source entries. The packaged table contains the HTML mapping. | The merge copies only common extensions, loses HTML or compares unequal. |
| B08.2 · Variation | Reverse only the comparison to `c.equals(d)`, retaining the same lookups. | Parent still has the empty copy but reports true. Merge has the complete copy and reports true. Only the merge is symmetric. | A single successful direction can mask a comparison against empty storage. | The merge is asymmetric, or equality succeeds with a missing entry. |
| B08.3 · Control | Replace `d` with `new MimeMappings(Map.of("html", "text/html"))`. | Both copies have size 1 and return `text/html`. Both equality directions are true. | An eager mapping already exposes its only entry to the copy operation. | An eager copy loses the mapping or equality. |
| B08.4 · Challenge | Replace `html` via `c.add("html", "text/x-demo")`. Read both tables again. | Previous value null → `text/html`. Both copies now yield `text/x-demo` and both originals still yield `text/html`. | The return value witnesses a real copied entry. Mutating the copy must leave its source intact. | A lookup-only fallback cannot return the previous entry, or the original changes. |
| B08.5 · Remaining defect | Set `l = MimeMappings.lazyCopy(d)` and `v = MimeMappings.unmodifiableMappings(l)`. Read `v.get("html")`, then update `l` to `text/x-demo` and read `v` again. | Parent is predicted to return null then `text/x-demo`. Merge is predicted to return `text/html` then stale `text/html`. Neither follows `l` for both reads. | The API describes an unmodifiable view. The parent captures the initially empty local map. The merge captures the source map before the lazy copy switches backing maps. | Both reads track `l`, or the observed sequence differs from the prediction. |

**Evidence and limits.** The PR and tests cover default copies, static unmodifiable views and asymmetric equality. The lazy mutation prediction extends those tests. Its contract premise is that a view tracks the supplied mappings after a write through the owner. Record the two reads even if snapshot semantics are later accepted.

**Technical notes.** `module/spring-boot-web-server` with Spring Core. Include the [pinned MIME table](https://github.com/spring-projects/spring-boot/blob/aaca41eb4262b0570d610d97e30857fb3cb17089/module/spring-boot-web-server/src/main/resources/org/springframework/boot/web/server/mime-mappings.properties). A missing resource is a deployment issue. No web container is required.

**Earlier work and fixture.** Use `jobs/profiles/spring-projects/spring-boot.json` for the conditional Gradle buildSrc rule. No prior result covers these pins.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/6e3602f4a3d208d15e48e250d28653c85d324d76/module/spring-boot-web-server/src/main/java/org/springframework/boot/web/server/MimeMappings.java) · [MimeMappings.java](https://github.com/spring-projects/spring-boot/blob/aaca41eb4262b0570d610d97e30857fb3cb17089/module/spring-boot-web-server/src/main/java/org/springframework/boot/web/server/MimeMappings.java) · [MimeMappingsTests.java](https://github.com/spring-projects/spring-boot/blob/aaca41eb4262b0570d610d97e30857fb3cb17089/module/spring-boot-web-server/src/test/java/org/springframework/boot/web/server/MimeMappingsTests.java) · [module/spring-boot-web-server/build.gradle](https://github.com/spring-projects/spring-boot/blob/aaca41eb4262b0570d610d97e30857fb3cb17089/module/spring-boot-web-server/build.gradle)

## B09 · spring-projects/spring-boot#52991 — Changing exchange order preserves the newest records

Changing display direction on a populated exchange repository should reorder existing entries without changing which exchange is evicted next.

**Merged [#52991](https://github.com/spring-projects/spring-boot/pull/52991)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/a5a20ef7269b31a92eac23ff946ac61460006bb1...19fc0da6f84960233224b687af77b8e6fc2c49cd) · [Routing](#comparison-index)

Parent `a5a20ef7269b31a92eac23ff946ac61460006bb1` → landed `19fc0da6f84960233224b687af77b8e6fc2c49cd`

**Public scenario.** Set capacity 2 on a fresh `InMemoryHttpExchangeRepository`. Construct `HttpExchange` instances A, B and C using the public constructor. Use `HttpExchange.Request` methods GET, POST and DELETE respectively, identical URI and headers, a 200 `Response`, fixed `Instant.EPOCH`, and null optional fields. Read each `findAll()` in list order via `getRequest().getMethod()`.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| B09.1 · Intent | Add A then B under default reverse order, call `setReverse(false)`, read, add C and read again. | Parent `[B,A]` then `[A,C]` → merge `[A,B]` then `[B,C]`. | Switching to chronological order places the oldest first and adding C evicts A. | The merge reorders only new entries or removes B. |
| B09.2 · Variation | Reverse only the first two insertions to B then A. | Parent `[A,B]` then `[B,C]` → merge `[B,A]` then `[A,C]`. | Changing arrival order changes which identity is oldest. All timestamps are equal. | B survives the merged eviction or A and C are reversed. |
| B09.3 · Control | Add A, B and C with no direction change. Read after B and after C. | Both give `[B,A]` then `[C,B]`. | The default order is newest first with the oldest evicted. | The unchanged direction reorders or retains A. |
| B09.4 · Challenge | Hold the `[B,A]` snapshot from before the switch in the intent history. After C, call `setReverse(true)` twice and read after each call. | Parent `[A,C]` twice → merge `[C,B]` twice. The retained snapshot remains `[B,A]` on both. | Reapplying a setting is idempotent and an earlier list copy is independent of later writes. | A repeated setter reverses again, changes membership or rewrites the old snapshot. |

**Evidence and limits.** The PR reports that the parent evicts the wrong exchange. The regression checks both direction changes. Holding an old result extends it to test list independence. A capacity-only check passes even if the newest record was discarded.

**Technical notes.** `module/spring-boot-actuator`. Use the [public exchange constructor](https://github.com/spring-projects/spring-boot/blob/19fc0da6f84960233224b687af77b8e6fc2c49cd/module/spring-boot-actuator/src/main/java/org/springframework/boot/actuate/web/exchanges/HttpExchange.java) with URI `https://example.test/`, remote address `127.0.0.1` and empty maps. Keep this history single-threaded and in memory.

**Earlier work and fixture.** Use `jobs/profiles/spring-projects/spring-boot.json` for the conditional Gradle buildSrc rule. No prior result covers these pins.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/a5a20ef7269b31a92eac23ff946ac61460006bb1/module/spring-boot-actuator/src/main/java/org/springframework/boot/actuate/web/exchanges/InMemoryHttpExchangeRepository.java) · [InMemoryHttpExchangeRepository.java](https://github.com/spring-projects/spring-boot/blob/19fc0da6f84960233224b687af77b8e6fc2c49cd/module/spring-boot-actuator/src/main/java/org/springframework/boot/actuate/web/exchanges/InMemoryHttpExchangeRepository.java) · [InMemoryHttpExchangeRepositoryTests.java](https://github.com/spring-projects/spring-boot/blob/19fc0da6f84960233224b687af77b8e6fc2c49cd/module/spring-boot-actuator/src/test/java/org/springframework/boot/actuate/web/exchanges/InMemoryHttpExchangeRepositoryTests.java) · [module/spring-boot-actuator/build.gradle](https://github.com/spring-projects/spring-boot/blob/19fc0da6f84960233224b687af77b8e6fc2c49cd/module/spring-boot-actuator/build.gradle)

## B10 · spring-projects/spring-boot#52992 — Stack traces keep their final characters at the exact limit

A fitting diagnostic should remain complete. Only truncated traces should spend three characters on an ellipsis.

**Merged [#52992](https://github.com/spring-projects/spring-boot/pull/52992)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/dde2debdb0985a0e62e174c9c949cd356c2f8e24...0274313ccd4ecc8a669bcb0c5c447afa6cb4e51b) · [Routing](#comparison-index)

Parent `dde2debdb0985a0e62e174c9c949cd356c2f8e24` → landed `0274313ccd4ecc8a669bcb0c5c447afa6cb4e51b`

**Public scenario.** Give an exception exactly one synthetic stack frame using `setStackTrace`. Configure `StandardStackTracePrinter.rootLast()` with `withLineSeparator("\n")`, `withFormatter(t -> "head")` and `withFrameFormatter(f -> "frame")`. The full string is `head\n\tat frame\n` (15 characters). Call `withMaximumLength(k).printStackTraceToString(error)` and read every character, including the final LF.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| B10.1 · Intent | Set `k = 15`, the exact rendered length. | The first 12 characters plus `...` → the full 15 characters including LF. | The two output lines occupy 5 and 10 characters. No character needs removal. | The merge adds dots or omits the final LF. |
| B10.2 · Variation | Change only the cap to 14. | Both give the first 11 characters plus `...`, total length 14. | One character over budget requires the omission marker inside the cap. | Either output exceeds 14, omits the dots or retains the wrong prefix. |
| B10.3 · Control | Set the cap to 18. | Both produce the full 15-character string. | There is even room for a three-character reserve. | Extra dots or a changed frame appear. |
| B10.4 · Challenge | Set `k = 8`, exactly the first line plus three characters. Also print into a fresh `StringBuilder` with `printStackTrace`. | Parent `head\n` → merge `head\n...` through both public entries. | A complete first line can conceal an omitted second one. The marker still fits exactly. | The merged first line survives but missing frames are unmarked, or the two entries differ. |
| B10.5 · Boundary | Set `k = 2` and observe construction before printing. | Parent accepts the cap and prints the empty string → merge throws `IllegalArgumentException` at configuration. | The landed minimum is three characters, as asserted in the regression. | The merge silently emits an empty or abbreviated marker. |

**Evidence and limits.** The PR reports early truncation and discusses shortening the marker for tiny limits. The landed code and test instead reject limits below three. Length alone cannot distinguish a fitting trace from an equally long truncated string.

**Technical notes.** `core/spring-boot` and JDK `Throwable`. Use a single frame such as `new StackTraceElement("Demo", "run", "Demo.java", 1)` with no cause, suppressed exceptions or hashes. Fixed formatters remove environment-sensitive text.

**Earlier work and fixture.** Use `jobs/profiles/spring-projects/spring-boot.json` for the conditional Gradle buildSrc rule. No prior result covers these pins.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/dde2debdb0985a0e62e174c9c949cd356c2f8e24/core/spring-boot/src/main/java/org/springframework/boot/logging/StandardStackTracePrinter.java) · [StandardStackTracePrinter.java](https://github.com/spring-projects/spring-boot/blob/0274313ccd4ecc8a669bcb0c5c447afa6cb4e51b/core/spring-boot/src/main/java/org/springframework/boot/logging/StandardStackTracePrinter.java) · [StandardStackTracePrinterTests.java](https://github.com/spring-projects/spring-boot/blob/0274313ccd4ecc8a669bcb0c5c447afa6cb4e51b/core/spring-boot/src/test/java/org/springframework/boot/logging/StandardStackTracePrinterTests.java) · [core/spring-boot/build.gradle](https://github.com/spring-projects/spring-boot/blob/0274313ccd4ecc8a669bcb0c5c447afa6cb4e51b/core/spring-boot/build.gradle)

## Comparison index

Every behavioral row targets `shipped-runtime` for callers of the shipped API. The route is `build-proof`. Its minimum input is the original module, ordered dependencies and observation JVM. Tests and documentation supply evidence about intent. Unobserved branches, secondary modules and broader performance effects remain outside the claims. The case order and decision digests identify the corresponding entries in the accompanying routing record.

| Case | Runtime subject | Files in comparison | Decision SHA-256 |
|---|---|---:|---|
| B01 | `subject-af0190bfc1b8` | 2 | `f254905059f75f1e9009e821b64490e1903eed02edd252e18de6bde9b2ab4852` |
| B02 | `subject-af0190bfc1b8` | 2 | `c35d456177e1e85e1a0190c8058e6e7550a7e3a1fde594feb3be497d6746c860` |
| B03 | `subject-af0190bfc1b8` | 2 | `652f6faa30f6b9b2e82f4c27354eedb99760047d22d15d26a97cb7807c6840b6` |
| B04 | `subject-af0190bfc1b8` | 2 | `24fd8c89e84cbc2b983d3e5a66639ab99a35791b761e8db15d0e11660d03c951` |
| B05 | `subject-af0190bfc1b8` | 3 | `ea39c2d0dce13faa3cd5d7ae780624ba2738085fe4795100509687fde5df8fa5` |
| B06 | `subject-af0190bfc1b8` | 2 | `0827773e7ca3ca6342c552c9a561be9eea297aa343804b06d8b91316df51c2ff` |
| B07 | `subject-af0190bfc1b8` | 2 | `71b0eb86bd87d5acc23d4b71e8606ec3ed32b28b46339514691eaa01e491878b` |
| B08 | `subject-af0190bfc1b8` | 2 | `adeac000076328fed24964b32e6c70cad0c605545975b5a8ddf0df59960be97a` |
| B09 | `subject-af0190bfc1b8` | 2 | `e1ebca12a97e41840751c4f0f7d4e6223b2db9912ef0dfeb73ff8442d75c643c` |
| B10 | `subject-af0190bfc1b8` | 2 | `ccd9f6feec73d2d91a4ad465722aedf2ca49ff7c6284b3ec513fcb34e76f91f2` |

## Stopping point

Account for all ten comparisons and all 43 rows. For each, publish the strongest justified result with its pins, bounds, controls and evidence path, or name the first unmet prerequisite and what would make a retry useful. Preserve disagreements with the predictions. Keep later repairs and unrelated changes outside these comparisons.
