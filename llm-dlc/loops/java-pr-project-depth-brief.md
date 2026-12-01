# Java project depth — verification at the public API

## Objective

Observe what a caller can read from each landed change and its immediate predecessor. Each case distinguishes predictions on the two revisions from results reported upstream. The input lists bare pull request URLs. It names no comparison record or shared setup request. Each comparison uses the landed history, with the submitted head and reported target tip recorded separately.

## apache/commons-io#874 · commons-io #874 — Report a trailing UTF-16 encoding error at the read boundary

**Change and revisions.** Merged. [IO-780] Do not discard CharsetEncoder errors in ReaderInputStream. Compare parent `1902a0836dd358e95aab9c043c58b42572e65153` with landed `a49c6036ee0eff901238c117712d860ede36df60`. Submitted head `6df255f1271501d447bdbf89e62a339c9c50915a`. Target tip `a7011276ed44394c5ca40a3dc6779e436a719038`. [PR](https://github.com/apache/commons-io/pull/874) · [Immutable comparison](https://github.com/apache/commons-io/compare/1902a0836dd358e95aab9c043c58b42572e65153...a49c6036ee0eff901238c117712d860ede36df60)

**Public scenario.** Build a ReaderInputStream over a StringReader with a fresh UTF-8 CharsetEncoder explicitly configured to REPORT malformed input. Call read() until the second result or first exception. Use two Java UTF-16 code units, ASCII A followed by a lone high surrogate.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/commons-io#874.1 · Intent | A then U+D800, single-byte reads | Parent returns 65 then −1. Landed returns 65 then throws MalformedInputException (a CharacterCodingException). | A encodes as 0x41. The unfinished surrogate becomes malformed when the reader reaches EOF. IO-780 describes a discarded encoder result. | A missing prefix byte, normal EOF on landed, or an error before 65. |
| apache/commons-io#874.2 · Variation | Reverse only the order of the two code units | Both throw MalformedInputException on the first read. | The non-low-surrogate following the high surrogate establishes the error before flush. | Either returns a byte or EOF. |
| apache/commons-io#874.3 · Control | Use the valid pair U+D800 U+DC00 | Both return F0 90 80 80 in that order, then −1. | The pair is U+10000 under UTF-16 and has that four-byte UTF-8 encoding. | A replacement byte, exception, or different length. |
| apache/commons-io#874.4 · Challenge | Keep the intent input. Use read(byte[],1,1) into a three-byte array initially [7,7,7], twice | Both first return 1 with [7,65,7]. The second read returns −1 on the parent and throws on landed. The sentinels remain 7. | Reading a one-byte slice observes the same stream through the offset/count API and isolates the prefix from the next fill. | The slice or its neighbors disagree, or the landed bulk read silently ends. |
| apache/commons-io#874.5 · Remaining defect | After the intent's terminal outcome call read() once more on the same receiver | Parent stays at −1. Landed is predicted to return 65 a second time after the exception, although no input remains. | The failed fill throws after compact() and before flip(). The buffer still holds the previously consumed ASCII byte at index zero. Recovery after an encoding error is unspecified, so this is a bounded state prediction. | Landed throws again or returns EOF without repeating the byte. |

**Evidence and limits.** The PR reports silent EOF for a lone high surrogate. The landed test checks the exception through the constructor, builder and bulk read. It does not check delivery of the preceding valid byte or the post-error cursor. Those histories are predictions.

**Technical notes.** Commons IO Maven module, ReaderInputStreamTest.testCodingError. Pass an encoder instance so its error action is explicit. StringReader and a byte array suffice.

**Sources.** [ReaderInputStream.java](https://github.com/apache/commons-io/blob/a49c6036ee0eff901238c117712d860ede36df60/src/main/java/org/apache/commons/io/input/ReaderInputStream.java) · [ReaderInputStreamTest.java](https://github.com/apache/commons-io/blob/a49c6036ee0eff901238c117712d860ede36df60/src/test/java/org/apache/commons/io/input/ReaderInputStreamTest.java) · [IO-780](https://issues.apache.org/jira/browse/IO-780)

## apache/lucene#16382 · lucene #16382 — Keep escaped stars literal when consecutive wildcards collapse

**Change and revisions.** Merged. Collapse repeated wildcard asterisks. Compare parent `263c3a4765f031c41eab7395473b7cf677eb4d67` with landed `0c64c02c63d70b6addbf14bdf201dc49d85cf200`. Submitted head `8353efd96133f9aebfad05baaf1b577efe54d27d`. Target tip `8f47440d629058ae1ed85a033eeee702f2e83475`. [PR](https://github.com/apache/lucene/pull/16382) · [Immutable comparison](https://github.com/apache/lucene/compare/263c3a4765f031c41eab7395473b7cf677eb4d67...0c64c02c63d70b6addbf14bdf201dc49d85cf200)

**Public scenario.** Pass the term text `a**` to `WildcardQuery.toAutomaton(new Term("f", text))`. Use a public `CharacterRunAutomaton` over its determinized result. In order, test the empty string, `a`, `ab`, `ba` and `b`. Also compare raw state and transition counts to the corresponding one-star spelling. These tiny patterns exercise the query language entirely in memory.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/lucene#16382.1 · Intent | Pattern `a**`, then reference `a*` | Both return acceptance vector [false,true,true,false,false]. On the landed revision the two raw automata also have equal state and transition counts. The parent constructs separate wildcard segments and can have a larger raw graph. | Concatenating two arbitrary suffixes allows exactly the same suffixes as one. | Different acceptance for either spelling, or different raw counts after landing. |
| apache/lucene#16382.2 · Variation | Reverse the pattern's token order to `**a` only. The one-star reference is its mechanical collapse `*a`. Keep every candidate and its position fixed. | Both give [false,true,false,true,false]. The landed raw counts again match its one-star reference. | Reversing the tokens moves the required literal from the start to the end. | A revision accepts ab, rejects ba, or the landed graph differs in size from its reference. |
| apache/lucene#16382.3 · Control | Quote both stars in `a\*\*` (pattern text) and also probe the word `a**`. | Both accept only the literal three-character word among these inputs. | Backslash quotes the next wildcard. | Either revision accepts plain a or rejects literal a**. |
| apache/lucene#16382.4 · Challenge | For the original pattern use the independent public `Operations.run` on the determinized automaton for each candidate. | Both agree with the runner at every position. | The same language has two public membership observers. | A disagreement for any candidate. |

**Evidence and limits.** The PR's TestWildcardQuery compares languages and graph sizes and checks escaped stars separately. These bounded observations predict the public language and shape at both pins. Checking graph size alone misses a change to escaping.

**Technical notes.** Use lucene-core’s Term, WildcardQuery and automaton APIs. Operations.determinize with the library's ordinary work limit suffices for the fixed patterns. No index, service or timing measurement is needed.

**Sources.** [WildcardQuery.java](https://github.com/apache/lucene/blob/0c64c02c63d70b6addbf14bdf201dc49d85cf200/lucene/core/src/java/org/apache/lucene/search/WildcardQuery.java) · [TestWildcardQuery.java](https://github.com/apache/lucene/blob/0c64c02c63d70b6addbf14bdf201dc49d85cf200/lucene/core/src/test/org/apache/lucene/search/TestWildcardQuery.java) · [Issue #16134](https://github.com/apache/lucene/issues/16134)

## apache/avro#3813 · avro #3813 — Count nanoseconds on the negative side of the epoch

**Change and revisions.** [Merged PR](https://github.com/apache/avro/pull/3813). The negative-seconds branch now adjusts a fractional second by one billion nanoseconds. Landed comparison [4bec628b057d2c55447e8e228ceb20158b1c91a4 → 912ab25169ab829d5c523fd231b5abb286c4dbe1](https://github.com/apache/avro/compare/4bec628b057d2c55447e8e228ceb20158b1c91a4...912ab25169ab829d5c523fd231b5abb286c4dbe1). Submitted head `89c2201718ac028b957cb440d2c152e8617e42bd`; target tip `d77446e5d05cd68c28d09c1af800a428dea34e03`.

**Public scenario.** Use a new TimeConversions.TimestampNanosConversion, its getRecommendedSchema() and LogicalTypes.timestampNanos(). Call toLong on an Instant and use the same schema and logical type for readback.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/avro#3813.1 · Intent | Instant.EPOCH.minusNanos(1) | Parent 998999999L → landed −1L. | The instant is exactly one nanosecond before zero. The PR gives the historical value. | A different signed long on either pin. |
| apache/avro#3813.2 · Variation | Change only the offset from −1 ns to +1 ns. | Both return 1L. | Positive epoch seconds plus the nanosecond field need no negative adjustment. | Either returns zero, a negative value, or a different scale. |
| apache/avro#3813.3 · Control | Use Instant.ofEpochSecond(-1) with no fractional part. | Both return −1000000000L. | One whole second contains one billion nanoseconds. | A microsecond count or a value of the wrong sign. |
| apache/avro#3813.4 · Challenge | Pass the intent result to fromLong. | Parent returns EPOCH + 998999999 ns. Landed returns the original EPOCH − 1 ns exactly. | The decoder takes a quotient and remainder in nanoseconds and Instant normalizes the remainder. | The written number looks correct but its decoded Instant differs. |

**Evidence and limits.** The PR reports the parent result. TestTimeConversions asserts the two directions separately. Constructing only a Java Instant never exercises Avro’s conversion. The proposed round trip remains unmeasured.

**Technical notes.** The conversion and regression are in the Maven module lang/java/avro. The fixture uses java.time.Instant directly and has no timezone or container-file dependency.

**Sources.** [TimeConversions.java](https://github.com/apache/avro/blob/912ab25169ab829d5c523fd231b5abb286c4dbe1/lang/java/avro/src/main/java/org/apache/avro/data/TimeConversions.java) · [TimeConversions.java (parent)](https://github.com/apache/avro/blob/4bec628b057d2c55447e8e228ceb20158b1c91a4/lang/java/avro/src/main/java/org/apache/avro/data/TimeConversions.java) · [TestTimeConversions.java](https://github.com/apache/avro/blob/912ab25169ab829d5c523fd231b5abb286c4dbe1/lang/java/avro/src/test/java/org/apache/avro/data/TestTimeConversions.java) · [pom.xml](https://github.com/apache/avro/blob/912ab25169ab829d5c523fd231b5abb286c4dbe1/lang/java/avro/pom.xml) · [AVRO-4269](https://issues.apache.org/jira/browse/AVRO-4269).

## apache/parquet-java#3870 · parquet-java #3870 — Append into a partially filled ByteBuffer without losing its cursor

**Change and revisions.** Merged. GH-3869: Preserve destination state in single-buffer reads. Compare parent `567c0ec92533ef34f87b8bd9005f10e3c9fdc83d` with landed `eb6bfcfe314b7ca786b04cebbd2ed3b0eb48082e`. Submitted head `6d62012686ed520a7e4140deebfa9614c06bb22f`. Target tip `db9e61050651c2cb808abc05297a0033552850bc`. [PR](https://github.com/apache/parquet-java/pull/3870) · [Immutable comparison](https://github.com/apache/parquet-java/compare/567c0ec92533ef34f87b8bd9005f10e3c9fdc83d...eb6bfcfe314b7ca786b04cebbd2ed3b0eb48082e)

**Public scenario.** Wrap a heap ByteBuffer containing [1,2] with ByteBufferInputStream.wrap. Allocate an eight-byte destination, put byte 9, then call read(destination). Record the return count, position, limit, getPos(), and bytes using absolute indexes.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/parquet-java#3870.1 · Intent | One source [1,2] at destination position 1 | Both return 2 and consume 2. Parent leaves (position,limit)=(0,3), landed (3,8). Absolute bytes 0..2 are [9,1,2] on both. | Two bytes of input extend a one-byte prefix. The issue supplies this exact cursor discrepancy. | The count or bytes differ, or the landed limit shrinks. |
| apache/parquet-java#3870.2 · Variation | Reverse only the source bytes to [2,1] | Same counts and cursors on each respective revision. Absolute bytes become [9,2,1]. | The stream copies bytes in encounter order independently of cursor bookkeeping. | Data are reordered or reversing them changes the cursor. |
| apache/parquet-java#3870.3 · Control | Keep the payload [1,2], split into two one-byte sources | Both return 2 and leave (3,8) with [9,1,2]. | The public multi-buffer path already appends. The contract does not vary with physical segmentation. | Either path returns a different count, cursor or prefix. |
| apache/parquet-java#3870.4 · Challenge | Following the intent read, put byte 7 then flip once and drain via ByteBuffer.get() | Parent yields [7], landed [9,1,2,7]. | Relative put uses the returned cursor and flip bounds the readable interval. A count-only check cannot observe the lost prefix. | The independent consumer sees extra, lost or overwritten bytes on landed. |

**Evidence and limits.** Issue #3869 and the PR report twelve failing single-buffer cases and twelve passing multi-buffer controls before the fix, then all twenty-four passing. Those are upstream results. The second consumer and byte-order reversal remain predictions.

**Technical notes.** parquet-common, Maven. No Parquet file, codec or filesystem is involved. Use the public varargs wrap factory on both pins and a writable destination.

**Sources.** [ByteBufferInputStream.java](https://github.com/apache/parquet-java/blob/eb6bfcfe314b7ca786b04cebbd2ed3b0eb48082e/parquet-common/src/main/java/org/apache/parquet/bytes/ByteBufferInputStream.java) · [SingleBufferInputStream.java](https://github.com/apache/parquet-java/blob/eb6bfcfe314b7ca786b04cebbd2ed3b0eb48082e/parquet-common/src/main/java/org/apache/parquet/bytes/SingleBufferInputStream.java) · [TestByteBufferInputStreamRead.java](https://github.com/apache/parquet-java/blob/eb6bfcfe314b7ca786b04cebbd2ed3b0eb48082e/parquet-common/src/test/java/org/apache/parquet/bytes/TestByteBufferInputStreamRead.java) · [Issue #3869](https://github.com/apache/parquet-java/issues/3869)

## FasterXML/jackson-databind#6048 · jackson-databind #6048 — Apply the content deserializer before the string-list converter

**Change and revisions.** Merged. Apply content converters for String collection values (`StringCollectionDeserializer`). Compare parent `93a315d523ce8e065595984bad86e9547658245a` with landed `f0354a00b2eccc6aaca6c3a0d4d184d9a6c88625`. Submitted head `f177c3a13591aa6217c911ba034cfa64d7ee9f8b`. Target tip `93a315d523ce8e065595984bad86e9547658245a`. [PR](https://github.com/FasterXML/jackson-databind/pull/6048) · [Immutable comparison](https://github.com/FasterXML/jackson-databind/compare/93a315d523ce8e065595984bad86e9547658245a...f0354a00b2eccc6aaca6c3a0d4d184d9a6c88625)

**Public scenario.** Deserialize a bean with public `List<String> texts` through `JsonMapper.builder().build().readerFor(Bean.class).readValue(...)`. On its property specify both `@JsonDeserialize(contentUsing=Decorate.class, contentConverter=Lower.class)` arguments in one annotation. Decorate uppercases each ASCII value with Locale.ROOT and appends “!”. Lower lowercases it with Locale.ROOT. Read the actual bean list in encounter order.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| FasterXML/jackson-databind#6048.1 · Intent | JSON texts array ["ab","cd"] | Parent ["AB!","CD!"] → landed ["ab!","cd!"]. | Uppercase plus punctuation records the first callback and lowercase records the second. | Either revision gives another list, including plain lowercase without the exclamation marks. |
| FasterXML/jackson-databind#6048.2 · Variation | Reverse only the JSON array order to ["cd","ab"]. | Parent ["CD!","AB!"] → landed ["cd!","ab!"]. | A content converter acts independently on each element, without reordering the collection. | The returned list has different values or order. |
| FasterXML/jackson-databind#6048.3 · Control | Remove contentUsing, keeping Lower and the input ["AB","CD"]. | Both return ["ab","cd"]. | The converter alone operates on ordinary strings. | A revision leaves an uppercase element. |
| FasterXML/jackson-databind#6048.4 · Challenge | On the original input give the two callback objects one shared recording sink. | Parent records [D(ab),D(cd)]. Landed records [D(ab),C(AB!),D(cd),C(CD!)]. Check both the event order and the returned list. | Each list position consumes one scalar, and the converter receives that scalar's deserialized result. | Combined output appears right but a callback is repeated, skipped, or receives the raw value. |

**Evidence and limits.** The landed ConvertingDeserializerTest asserts the combined path on one element. The parent only looks for the converter in its unresolved-deserializer branch. The two-element callback history is a prediction beyond the singleton regression.

**Technical notes.** Jackson 3 tools.jackson.databind. The bean property must be a Collection of String to select the specialized deserializer. Use a fresh mapper for each bean configuration.

**Sources.** [StringCollectionDeserializer.java](https://github.com/FasterXML/jackson-databind/blob/f0354a00b2eccc6aaca6c3a0d4d184d9a6c88625/src/main/java/tools/jackson/databind/deser/jdk/StringCollectionDeserializer.java) · [ConvertingDeserializerTest.java](https://github.com/FasterXML/jackson-databind/blob/f0354a00b2eccc6aaca6c3a0d4d184d9a6c88625/src/test/java/tools/jackson/databind/convert/ConvertingDeserializerTest.java)

## spring-projects/spring-framework#37394 · spring-framework #37394 — Remove a colliding key through the map’s live key set

**Change and revisions.** [Merged PR](https://github.com/spring-projects/spring-framework/pull/37394). Removing from the composite set now visits both backing sets, in precedence order. Landed comparison [055766eb50bb8aef0f92f8a274840134047ffb58 → 891f9f94dbd6dd4edcc8c6a86fd5907f0262b206](https://github.com/spring-projects/spring-framework/compare/055766eb50bb8aef0f92f8a274840134047ffb58...891f9f94dbd6dd4edcc8c6a86fd5907f0262b206). Submitted head `751251815cc70f8ff34a55283ffaeb5fc4552a82`; target tip `9b93e5f635dd6576cf049f8e1f8f623968c88047`.

**Public scenario.** Create two mutable LinkedHashMaps, each containing only k, with values A and B respectively. Obtain m = CollectionUtils.compositeMap(first, second). Read m.get(k), remove k via m.keySet(), then inspect m and both maps. Use fresh maps for each history.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| spring-projects/spring-framework#37394.1 · Intent | Compose (A, B) and remove k. | Both initially show A and return true from removal. Parent then shows B, with only the second map retaining k. Landed has no k in any map. | Map.keySet is backed by the map. Removal of the key removes its mapping. | A false removal flag, wrong initial value, or a surviving landed mapping. |
| spring-projects/spring-framework#37394.2 · Variation | Reverse only the order in which the two maps are passed to compositeMap. | Both initially show B. Parent returns true and reveals A. Landed returns true and removes k from both. | The first map supplies the visible mapping at a collision. | Reversal picks A initially or removal exposes A on the landed code. |
| spring-projects/spring-framework#37394.3 · Control | Remove absent key z using the same live view. | Both return false and keep k mapped to A, with B still hidden. | Neither backing set contains z. | A mutation to either backing map or a true return. |
| spring-projects/spring-framework#37394.4 · Challenge | On fresh maps, keep the original key view and remove k twice. | Parent returns [true,true] and finally lacks k. Landed returns [true,false] and finally lacks k. | A live view must reflect the first removal when called again. | An incorrect second boolean or k still present after both removals. |
| spring-projects/spring-framework#37394.5 · Remaining defect | Remove Map.entry(k,A) through m.entrySet() on the original colliding maps, then inspect m.get(k). | Both are predicted to return true and expose B. A removal through the entry view that removes the corresponding mapping should leave k absent. | The two Map.Entry objects differ in value. Removing the visible entry by equality does not match the hidden one. | Landed also removes the differently valued hidden mapping. |

**Evidence and limits.** The PR reports the hidden value becoming visible through keySet. The regression calls the package-private CompositeMap constructor. The public factory reaches that same implementation. Checking only the removal boolean misses the bug. The entry-view prediction remains open.

**Technical notes.** Use spring-core and mutable maps with one key each. First-map precedence is observable from get without relying on map iteration.

**Sources.** [CompositeSet.java](https://github.com/spring-projects/spring-framework/blob/891f9f94dbd6dd4edcc8c6a86fd5907f0262b206/spring-core/src/main/java/org/springframework/util/CompositeSet.java) · [CompositeSet.java (parent)](https://github.com/spring-projects/spring-framework/blob/055766eb50bb8aef0f92f8a274840134047ffb58/spring-core/src/main/java/org/springframework/util/CompositeSet.java) · [CompositeMapTests.java](https://github.com/spring-projects/spring-framework/blob/891f9f94dbd6dd4edcc8c6a86fd5907f0262b206/spring-core/src/test/java/org/springframework/util/CompositeMapTests.java) · [spring-core.gradle](https://github.com/spring-projects/spring-framework/blob/891f9f94dbd6dd4edcc8c6a86fd5907f0262b206/spring-core/spring-core.gradle).

## FasterXML/jackson-core#1674 · jackson-core #1674 — Preserve Base64 text, padding and separator position at a line boundary

**Change and revisions.** Merged. Encode base64 into exactly-sized char[] instead of StringBuilder. Compare parent `1c360ab05ec5bd851961419e7b69cd87a47ec660` with landed `b3dcdf6352b5955b46f9df743d76182a9cf1b407`. Submitted head `7b50970ee6a1918a6de2e7e9557f20977bb3275c`. Target tip `1c360ab05ec5bd851961419e7b69cd87a47ec660`. [PR](https://github.com/FasterXML/jackson-core/pull/1674) · [Immutable comparison](https://github.com/FasterXML/jackson-core/compare/1c360ab05ec5bd851961419e7b69cd87a47ec660...b3dcdf6352b5955b46f9df743d76182a9cf1b407)

**Public scenario.** Construct a padded Base64Variant from the MIME alphabet with maximum line length four. Call the quoted encode overload with separator U+007E with bytes 01 02 03. Record the entire returned Java String including outer double quotes.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| FasterXML/jackson-core#1674.1 · Intent | 01 02 03, maximum four characters per line | Both return the characters `"AQID~"` including the two quotation marks and the trailing tilde. | One complete 24-bit group consumes four sextets and completes exactly one line before the closing quote. | Missing final separator, different sextets, or wrong quote position. |
| FasterXML/jackson-core#1674.2 · Variation | Reverse only the input bytes to 03 02 01 | Both produce `"AwIB~"`. | The same 24 bits in reverse byte order have sextets 0,48,8,1. | Reversed bytes are treated as the original sequence or change padding. |
| FasterXML/jackson-core#1674.3 · Control | Use just 01 02 with the same settings | Both produce `"AQI="`. | A two-byte tail needs one padding character and the partial-chunk path emits no separator. | Spurious separator or incorrect padding. |
| FasterXML/jackson-core#1674.4 · Challenge | Use the intent bytes with the default two-argument encode(input,false) on the same variant and decode the resulting sextets after removing the final two-character backslash-n separator | Both yield AQID followed by literal backslash and n. Decoding AQID yields 01 02 03. | The two-argument API's wire separator and the decoder provide a second public boundary. | Wrong separator representation or different decoded bytes. |
| FasterXML/jackson-core#1674.5 · Remaining defect | Use the three-argument overload on empty input, false, and a null separator | Parent returns the empty string. Landed is predicted to throw NullPointerException before inspecting the empty input. | The previous path never consults the separator for zero chunks. The new path unconditionally calls length(). The Javadoc gives no null behavior, so this tests compatibility. | Landed returns the parent's value or the parent rejects it. |

**Evidence and limits.** The PR describes an allocation change and promises identical text, including trailing separators. The pinned codec test supplies boundary examples. Output equality cannot establish allocation counts or the benchmark's speed. The bounded null case probes a separate compatibility edge.

**Technical notes.** jackson-core Maven module. Both variants and their string encoders are public. A locally constructed alphabet and three bytes suffice. Very large output remains outside the observed domain.

**Sources.** [Base64Variant.java](https://github.com/FasterXML/jackson-core/blob/b3dcdf6352b5955b46f9df743d76182a9cf1b407/src/main/java/tools/jackson/core/Base64Variant.java) · [Base64CodecTest.java](https://github.com/FasterXML/jackson-core/blob/b3dcdf6352b5955b46f9df743d76182a9cf1b407/src/test/java/tools/jackson/core/unittest/base64/Base64CodecTest.java)

## apache/logging-log4j2#4474 · logging-log4j2 #4474 — Reject unusable configuration keys at construction

**Change and revisions.** Merged. Reject a KeyValuePair with a null or empty key. Compare parent `a2ff4fa45e29be1df3fd25b8bb4bd866825fec4c` with landed `140ff0af9c1b56268bf42af2e48503fe1a6ae99a`. Submitted head `dc91653991bf0a6b8e069494730d623d02badc1d`. Target tip `953933a9b781d6e7400252e1bfe54dda166a9762`. [PR](https://github.com/apache/logging-log4j2/pull/4474) · [Immutable comparison](https://github.com/apache/logging-log4j2/compare/a2ff4fa45e29be1df3fd25b8bb4bd866825fec4c...140ff0af9c1b56268bf42af2e48503fe1a6ae99a)

**Public scenario.** Construct `new KeyValuePair(key,"v")` and read the two public getters, recording the exception type if construction rejects the key. Keep the same value on both pins.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/logging-log4j2#4474.1 · Intent | Null key | Parent constructs a pair returning (null,"v"). Landed throws IllegalArgumentException at construction. | The public entry represents a named configuration attribute and the landed constructor specifies the empty-key check. | Construction succeeds after landing or fails on the parent. |
| apache/logging-log4j2#4474.2 · Variation | Change only the key to the empty string. | Parent returns ("","v"). Landed throws IllegalArgumentException. | Empty and absent names share the same validation boundary. | The landed constructor distinguishes the two cases by accepting the empty key. |
| apache/logging-log4j2#4474.3 · Control | A one-space key and null value | Both return (" ",null) exactly. | Whitespace is a nonempty name, and the value is nullable. | The key is trimmed, the value is replaced, or construction throws. |
| apache/logging-log4j2#4474.4 · Challenge | Pass the original null key and "v" to ConfigurationBuilderFactory.newConfigurationBuilder().newKeyValuePair. | Parent returns a component builder. Landed throws IllegalArgumentException at the factory call. | The configuration API is a separate public route to the same attribute. | An invalid component survives the landed factory even though direct construction rejects it. |

**Evidence and limits.** The issue describes XML with an unusable key. The landed tests express the constructor and configuration-factory expectations. The PR says its local test runner was unavailable. A positive valid-key case alone misses the failure boundary.

**Technical notes.** Use log4j-core KeyValuePair and ConfigurationBuilderFactory in process. Both public construction routes expose validation without XML, logger startup or a filesystem.

**Sources.** [ConfigurationBuilderTest.java](https://github.com/apache/logging-log4j2/blob/140ff0af9c1b56268bf42af2e48503fe1a6ae99a/log4j-core-test/src/test/java/org/apache/logging/log4j/core/config/builder/ConfigurationBuilderTest.java) · [KeyValuePairTest.java](https://github.com/apache/logging-log4j2/blob/140ff0af9c1b56268bf42af2e48503fe1a6ae99a/log4j-core-test/src/test/java/org/apache/logging/log4j/core/util/KeyValuePairTest.java) · [ConfigurationBuilder.java](https://github.com/apache/logging-log4j2/blob/140ff0af9c1b56268bf42af2e48503fe1a6ae99a/log4j-core/src/main/java/org/apache/logging/log4j/core/config/builder/api/ConfigurationBuilder.java) · [DefaultConfigurationBuilder.java](https://github.com/apache/logging-log4j2/blob/140ff0af9c1b56268bf42af2e48503fe1a6ae99a/log4j-core/src/main/java/org/apache/logging/log4j/core/config/builder/impl/DefaultConfigurationBuilder.java) · [KeyValuePair.java](https://github.com/apache/logging-log4j2/blob/140ff0af9c1b56268bf42af2e48503fe1a6ae99a/log4j-core/src/main/java/org/apache/logging/log4j/core/util/KeyValuePair.java) · [Issue #3472](https://github.com/apache/logging-log4j2/issues/3472)

## apache/commons-io#905 · commons-io #905 — Count delegate reads once during BOM detection and single-byte reads

**Change and revisions.** [Merged PR](https://github.com/apache/commons-io/pull/905). The afterRead consumer now receives a count for each probed byte, and receives count or EOF for subsequent single-byte delegate reads. Landed comparison [b35bb9a9a4079fde3eafd9f87965c759e9de6bc8 → c2114db0c6abc7a6454787653291d3576317a265](https://github.com/apache/commons-io/compare/b35bb9a9a4079fde3eafd9f87965c759e9de6bc8...c2114db0c6abc7a6454787653291d3576317a265). Submitted head `762bd9fc2322d763e5726403b79e3caae3ab2f07`; target tip `b35bb9a9a4079fde3eafd9f87965c759e9de6bc8`.

**Public scenario.** Use BOMInputStream.builder().setInputStream(new ByteArrayInputStream(data)).setAfterRead(calls::add).get(), with the default UTF-8 BOM detection. Record calls starting at construction. Read one byte at a time through the first EOF.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/commons-io#905.1 · Intent | Use the four bytes A,B,C,D. | Both return [65,66,67,68,−1]. Parent callback trace [65,66,67] → landed [1,1,1,1,−1]. The first three events occur during get(). | BOM detection consumes three actual bytes. Replaying that prefix does not consume the delegate again. | Correct payload with byte values, duplicates, a missing fourth count, or a missing EOF in the landed trace. |
| apache/commons-io#905.2 · Variation | Reverse only the four input bytes to D,C,B,A. | Both return [68,67,66,65,−1]. Parent callbacks [68,67,66] → landed [1,1,1,1,−1]. | Byte identity changes the payload order while the number and order of delegate operations stay fixed. | A count follows the payload value or the replay returns the old byte order. |
| apache/commons-io#905.3 · Control | After construction clear calls, then read(dst,0,0). | Both return 0 and issue no callback. The next read still returns A. | A zero-length request need not consume any input. | A callback, nonzero length, or an advanced cursor. |
| apache/commons-io#905.4 · Challenge | On the same four-byte input use a four-byte bulk destination, then a second bulk read at EOF. | Both return 4 with ABCD and then −1. Including construction, parent callbacks [65,66,67,1,−1] → landed [1,1,1,1,−1]. | Only D came from the delegate during the first bulk call. | A count of four at bulk delivery double-counts the buffered prefix, or payload differs between the public read APIs. |

**Evidence and limits.** BOMInputStreamTest pins the probe count, buffered replay, bulk crossing and EOF. The earlier readBom passed byte values and read() omitted its delegate callback. Payload-only assertions cannot distinguish the two revisions.

**Technical notes.** The root Maven module’s Commons IO builder and a byte-array delegate suffice. Choose four non-BOM bytes so the three-byte probe is replayed.

**Sources.** [BOMInputStream.java](https://github.com/apache/commons-io/blob/c2114db0c6abc7a6454787653291d3576317a265/src/main/java/org/apache/commons/io/input/BOMInputStream.java) · [BOMInputStream.java (parent)](https://github.com/apache/commons-io/blob/b35bb9a9a4079fde3eafd9f87965c759e9de6bc8/src/main/java/org/apache/commons/io/input/BOMInputStream.java) · [BOMInputStreamTest.java](https://github.com/apache/commons-io/blob/c2114db0c6abc7a6454787653291d3576317a265/src/test/java/org/apache/commons/io/input/BOMInputStreamTest.java).

## apache/lucene#17045 · lucene #17045 — Preserve the complete unsigned ordering of clustered document IDs

**Change and revisions.** Merged. Sort clustered values with fewer passes in LSBRadixSorter. Compare parent `1a59f96fc6de143c32ac0a8c610f3d470f62d407` with landed `b5a4546a59645cf1d4280f84d58d4845e668c458`. Submitted head `10e8a4742a35db17473769c304f854ab8ef35e13`. Target tip `f2b061406c4b493a0645cde992acd763a8e94046`. [PR](https://github.com/apache/lucene/pull/17045) · [Immutable comparison](https://github.com/apache/lucene/compare/1a59f96fc6de143c32ac0a8c610f3d470f62d407...b5a4546a59645cf1d4280f84d58d4845e668c458)

**Public scenario.** Give a fresh public `LSBRadixSorter` an array of 65 clustered, distinct document IDs followed by a sentinel. Write the IDs in descending order from 1,000,064 through 1,000,000 and put 17 in the last slot. Call `sort(20, a, 65)` and read every slot. Reverse only those 65 inputs for the second observation.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/lucene#17045.1 · Intent | Sort the descending prefix, leaving the sentinel outside the requested length. | Both return an array whose first 65 entries are exactly 1,000,000 through 1,000,064 ascending, with 17 still last. | Each ID needs up to 20 bits, but the inclusive cluster spans 64. Subtracting and restoring its minimum must preserve every value. | An inversion, a shifted or missing ID, or a changed sentinel. |
| apache/lucene#17045.2 · Variation | Reverse only the order of the same 65 inputs. | Both retain the complete ascending prefix and trailing 17. | The two arrays are permutations of the identical cluster. | A different slot on either revision after the two sorts. |
| apache/lucene#17045.3 · Control | Give the sorter 32 values alternating between 0 and −1 and pass 32 bits. | Both produce sixteen zeros followed by sixteen −1 values. | In unsigned order the all-ones pattern follows zero. The prefix is long enough for the full-width radix path. | A different ordered sequence or multiplicity. |
| apache/lucene#17045.4 · Challenge | On fresh identical arrays, change only the allowed bit count from the known 20 to the documented unknown value 32. | Both calls on both pins yield identical full arrays, including the sentinel. | Supplying a conservative bit count can change which pass is taken while preserving the integer permutation. | Either result differs from the other or from the exact ascending prefix. |
| apache/lucene#17045.5 · Remaining defect | Give `sort(32, new int[]{0, -1}, 2)` a named array and inspect it afterwards. | Both are predicted to produce [−1, 0], contrary to the advertised unsigned ordering [0, −1]. | The short-prefix branch compares with signed `>`; −1 represents the largest unsigned int. | Either pin yields [0, −1]. |

**Evidence and limits.** The added tests compare clustered data against reference sorts and exercise the sparse document-ID builder. The PR reports timings on its own JMH fixture. Checking that the prefix is merely nondecreasing would miss uniformly displaced values and writes past the requested length. The short full-width prediction comes from reading the two insertion-sort implementations.

**Technical notes.** Lucene core, Gradle module `lucene/core`. A single in-memory public sort reaches the changed calculation. At length 65 the 30-element insertion-sort threshold is exceeded. No index, clock, or benchmark is needed to judge the output.

**Sources.** [LSBRadixSorter.java](https://github.com/apache/lucene/blob/b5a4546a59645cf1d4280f84d58d4845e668c458/lucene/core/src/java/org/apache/lucene/util/LSBRadixSorter.java) · [TestDocIdSetBuilder.java](https://github.com/apache/lucene/blob/b5a4546a59645cf1d4280f84d58d4845e668c458/lucene/core/src/test/org/apache/lucene/util/TestDocIdSetBuilder.java) · [TestLSBRadixSorter.java](https://github.com/apache/lucene/blob/b5a4546a59645cf1d4280f84d58d4845e668c458/lucene/core/src/test/org/apache/lucene/util/TestLSBRadixSorter.java)

## apache/parquet-java#3886 · parquet-java #3886 — Propagate non-strict merging into nested Parquet groups

**Change and revisions.** Merged. GH-1901: Honor the strict flag when merging nested group types. Compare parent `89e01ee32ade7add1a7202e84772b3a831a9904b` with landed `0902b0105b62fdc43d80abe3d3a059b0e8369010`. Submitted head `b33dd0ac5f9e77df6bb81f5ab7ef04e6869e8424`. Target tip `a449253a458a25a0ad122b250e9964072798527e`. [PR](https://github.com/apache/parquet-java/pull/3886) · [Immutable comparison](https://github.com/apache/parquet-java/compare/89e01ee32ade7add1a7202e84772b3a831a9904b...0902b0105b62fdc43d80abe3d3a059b0e8369010)

**Public scenario.** Construct the two MessageType schemas in TestMessageType. Left root L has required g containing required g1 with optional binary a. Right root R has the same structure with optional int32 a, followed by optional binary b in g. Call left.union(right,false). Read root name, g field names in order and the primitive at g.g1.a.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/parquet-java#3886.1 · Intent | L.union(R,false) | Parent throws IncompatibleSchemaModificationException. Landed gives root L, g children [g1,b], leaf a=BINARY and b=BINARY. | Receiver fields retain position, a matching primitive adopts the receiver physical type, and right-only b appends. | Landed throws, adopts INT32, or changes a field's position. |
| apache/parquet-java#3886.2 · Variation | Reverse only the ordered pair of input schemas. | Parent throws the same exception class. Landed gives root R, children [g1,b], leaf a=INT32 and b=BINARY. | The receiver changes and supplies the conflicting physical type. | A left-biased hard-coded result, missing b, or reordered children. |
| apache/parquet-java#3886.3 · Control | Set strict=true for L.union(R,true). | Both throw IncompatibleSchemaModificationException. | Strict merging requires matching primitive types. | A schema is returned on either pin. |
| apache/parquet-java#3886.4 · Challenge | For the original call re-read both input schemas after completion or failure. On the merge also look up b by its name and by its position in g. | Both inputs retain their names, field order and types. The merged schema's two b lookups yield the same optional binary field. | Union constructs a result. Consumers can navigate it through name and position independently. | Mutation of L/R or disagreement between named and indexed access. |

**Evidence and limits.** The PR reports its two-level regression failed before and passed after. The changed GroupType passes strict through recursive merges. Checking only a top-level conflict never enters that recursion.

**Technical notes.** All data are org.apache.parquet.schema values in parquet-column. Use their public union and group/primitive accessors. Neither file metadata nor a writer is required.

**Sources.** [GroupType.java](https://github.com/apache/parquet-java/blob/0902b0105b62fdc43d80abe3d3a059b0e8369010/parquet-column/src/main/java/org/apache/parquet/schema/GroupType.java) · [TestMessageType.java](https://github.com/apache/parquet-java/blob/0902b0105b62fdc43d80abe3d3a059b0e8369010/parquet-column/src/test/java/org/apache/parquet/schema/TestMessageType.java) · [Issue #1901](https://github.com/apache/parquet-java/issues/1901)

## FasterXML/jackson-databind#6197 · jackson-databind #6197 — Serialize AutoCloseable beans before closing them on caller-owned generators

**Change and revisions.** [Merged PR](https://github.com/FasterXML/jackson-databind/pull/6197). Mapper, writer and sequence cleanup now handle AutoCloseable values, including checked failures from close. Landed comparison [226e67c0c6ecd63fd1aee4f7d3cc52cf24388faf → fb784dfaebd3db62cdff8623313e36afd74a7ad4](https://github.com/FasterXML/jackson-databind/compare/226e67c0c6ecd63fd1aee4f7d3cc52cf24388faf...fb784dfaebd3db62cdff8623313e36afd74a7ad4). Submitted head `169e9a66c1c297bc5bd611a87f11eafba70e15a7`; target tip `226e67c0c6ecd63fd1aee4f7d3cc52cf24388faf`.

**Public scenario.** Build JsonMapper with SerializationFeature.CLOSE_CLOSEABLE. Use mapper.createGenerator(new StringWriter()). Make fresh beans implementing AutoCloseable only, each exposing one public String id and a close() which appends that ID to a separate log. For each bean call mapper.writeValue(g,bean), record the outcome even if it throws, then close g and parse the ordered root values.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| FasterXML/jackson-databind#6197.1 · Intent | Write beans A then B. | Parent throws ClassCastException for each, emits no root values and closes neither. Landed writes objects with ids [A,B] and logs closes [A,B]. | A caller opting into close-on-write expects one close for each completed serialization. The parent casts before writing. | An omitted or repeated close, changed order, or a successful write without the corresponding JSON. |
| FasterXML/jackson-databind#6197.2 · Variation | Reverse only the bean order to B then A. | Parent repeats the two cast failures with no output or closes. Landed root ids and close log are both [B,A]. | Distinct public values distinguish processing order. | A trace or root sequence retains the first order. |
| FasterXML/jackson-databind#6197.3 · Control | Use mapper.writer().writeValue(g,bean) with A. | Both emit one object with id A, close A once, and leave g open. | The PR reports that the ObjectWriter entry already accepted AutoCloseable. | Cast failure, missing JSON, missed close, or generator closure. |
| FasterXML/jackson-databind#6197.4 · Challenge | Use a bean with id A whose close throws a checked Exception. After catching the mapper failure, write the string sentinel S to the same g. | Parent fails the early cast and emits only S. Landed raises DatabindException after emitting A, retains the close failure as its cause, and emits S after the object. | Ownership of the generator remains with its caller. Parsing the sink distinguishes completion from premature failure. | An unusable generator, loss of the first landed root, wrong exception/cause, or reversed root order. |

**Evidence and limits.** The PR reports the mapper/writer discrepancy. CloseAutoCloseableTest also exercises independent writer and sequence paths. Checking that an exception occurred without reading the generator or the sink misses failures at different stages.

**Technical notes.** Jackson 3 uses tools.jackson packages. Keep the sink in memory and the close log outside the bean’s serializable properties.

**Sources.** [ObjectMapper.java](https://github.com/FasterXML/jackson-databind/blob/fb784dfaebd3db62cdff8623313e36afd74a7ad4/src/main/java/tools/jackson/databind/ObjectMapper.java) · [ObjectMapper.java (parent)](https://github.com/FasterXML/jackson-databind/blob/226e67c0c6ecd63fd1aee4f7d3cc52cf24388faf/src/main/java/tools/jackson/databind/ObjectMapper.java) · [ObjectWriter.java](https://github.com/FasterXML/jackson-databind/blob/fb784dfaebd3db62cdff8623313e36afd74a7ad4/src/main/java/tools/jackson/databind/ObjectWriter.java) · [SequenceWriter.java](https://github.com/FasterXML/jackson-databind/blob/fb784dfaebd3db62cdff8623313e36afd74a7ad4/src/main/java/tools/jackson/databind/SequenceWriter.java) · [CloseAutoCloseableTest.java](https://github.com/FasterXML/jackson-databind/blob/fb784dfaebd3db62cdff8623313e36afd74a7ad4/src/test/java/tools/jackson/databind/ser/CloseAutoCloseableTest.java).

## spring-projects/spring-framework#37401 · spring-framework #37401 — Make equality symmetric for a composite map's visible entries

**Change and revisions.** Merged. Honor `Map.equals()` and `Map.hashCode()` contracts in `CompositeMap`. Compare parent `9bcdf1ad352a3700eb2718dd71f6f56d8dac8de5` with landed `e47c6c4ddc9f88c901a93497dd225b21d20e8d80`. Submitted head `6929d7980fc6edd28897026ba34ccc5437832f9c`. Target tip `3a91d153165490b0736c9907fda1d8669c6ef3f4`. [PR](https://github.com/spring-projects/spring-framework/pull/37401) · [Immutable comparison](https://github.com/spring-projects/spring-framework/compare/9bcdf1ad352a3700eb2718dd71f6f56d8dac8de5...e47c6c4ddc9f88c901a93497dd225b21d20e8d80)

**Public scenario.** Create c with CollectionUtils.compositeMap over {a=1} and {b=2}, and an independent ordinary map e with those two entries. Test equality in each direction. For the hash-table observation use an ordinary HashSet and insert e first.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| spring-projects/spring-framework#37401.1 · Intent | c.equals(e) | Parent false → landed true. | Maps are equal exactly when they have the same key/value mappings. The objects were allocated independently. | Landed rejects the equal ordinary map or parent already accepts it. |
| spring-projects/spring-framework#37401.2 · Variation | Reverse only the receiver and argument to e.equals(c) | True on both. | The regular map checks the composite's visible key/value lookups. | Direction still changes the landed answer. |
| spring-projects/spring-framework#37401.3 · Control | Change e's value at b from 2 to 3 | Both return false for c.equals(e). | Equal keys and sizes do not compensate for differing values. | Landed ignores the changed value. |
| spring-projects/spring-framework#37401.4 · Challenge | Add e, then c, to an initially empty HashSet. Record both add results and size. Also read c.hashCode() | Parent [true,true], size 2. Landed [true,false], size 1, with hash 192. | A map's hash is the sum of key/value XOR hashes: (97 XOR 1)+(98 XOR 2)=192. Parent identity equality ensures distinct entries even in the event of a hash collision. | Equal maps occupy two slots on landed, or its hash differs from 192. |

**Evidence and limits.** The PR reports the asymmetric parent result. Landed tests include null values and a colliding hidden key. Comparing only the ordinary map to the composite would pass the parent. Readback through HashSet tests the joint equality and hash contract.

**Technical notes.** spring-core Gradle module. Equality and hashing are independent of enumeration order by the java.util.Map contract. All fixtures are local collections.

**Sources.** [CompositeMap.java](https://github.com/spring-projects/spring-framework/blob/e47c6c4ddc9f88c901a93497dd225b21d20e8d80/spring-core/src/main/java/org/springframework/util/CompositeMap.java) · [CompositeMapTests.java](https://github.com/spring-projects/spring-framework/blob/e47c6c4ddc9f88c901a93497dd225b21d20e8d80/spring-core/src/test/java/org/springframework/util/CompositeMapTests.java)
