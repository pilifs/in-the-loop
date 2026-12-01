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
| apache/commons-io#874.5 · Remaining defect | After the intent's terminal outcome call read() once more on the same receiver | Parent stays at −1. With the ordinary OpenJDK heap ByteBuffer implementation, landed is predicted to return 65 a second time after the exception, although no input remains. | The failed fill throws after compact() and before flip(). OpenJDK's heap compact with zero remaining does not overwrite index zero. ByteBuffer does not specify that unused storage, and the reader does not promise recovery after an encoding error. | Landed throws again or returns EOF without repeating the byte. |

**Evidence and limits.** The PR reports silent EOF for a lone high surrogate. The landed test checks the exception through the constructor, builder and bulk read. It does not check delivery of the preceding valid byte or the post-error cursor. Those histories are predictions.

**Technical notes.** Commons IO Maven module, ReaderInputStreamTest.testCodingError. Pass an encoder instance so its error action is explicit. StringReader and a byte array suffice.

**Sources.** [ReaderInputStream.java](https://github.com/apache/commons-io/blob/a49c6036ee0eff901238c117712d860ede36df60/src/main/java/org/apache/commons/io/input/ReaderInputStream.java) · [ReaderInputStreamTest.java](https://github.com/apache/commons-io/blob/a49c6036ee0eff901238c117712d860ede36df60/src/test/java/org/apache/commons/io/input/ReaderInputStreamTest.java) · [IO-780](https://issues.apache.org/jira/browse/IO-780)

## apache/lucene#16382 · lucene #16382 — Keep escaped stars literal when consecutive wildcards collapse

**Change and revisions.** Merged. Collapse repeated wildcard asterisks. Compare parent `263c3a4765f031c41eab7395473b7cf677eb4d67` with landed `0c64c02c63d70b6addbf14bdf201dc49d85cf200`. Submitted head `8353efd96133f9aebfad05baaf1b577efe54d27d`. Target tip `8f47440d629058ae1ed85a033eeee702f2e83475`. [PR](https://github.com/apache/lucene/pull/16382) · [Immutable comparison](https://github.com/apache/lucene/compare/263c3a4765f031c41eab7395473b7cf677eb4d67...0c64c02c63d70b6addbf14bdf201dc49d85cf200)

**Public scenario.** Pass the term text `a**` to `WildcardQuery.toAutomaton(new Term("f", text))`. Use a public `CharacterRunAutomaton` over its determinized result. In order, test the empty string, `a`, `ab`, `ba` and `b`. Also compare raw state and transition counts to the corresponding one-star spelling. These tiny patterns exercise the query language entirely in memory.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/lucene#16382.1 · Intent | Pattern `a**`, then reference `a*` | Both return acceptance vector [false,true,true,false,false]. On the landed revision the two raw automata also have equal state and transition counts. For these tiny raw automata the construction predicts (states,transitions)=(4,6) on the parent and (3,3) on landed for a**. | Concatenating two arbitrary suffixes allows exactly the same suffixes as one. | Different acceptance for either spelling, or different raw counts after landing. |
| apache/lucene#16382.2 · Variation | Reverse the pattern's token order to `**a` only. The one-star reference is its mechanical collapse `*a`. Keep every candidate and its position fixed. | Both give [false,true,false,true,false]. For **a the predicted raw counts are (3,5) on the parent and (2,2) on landed, where they match the one-star reference. | Reversing the tokens moves the required literal from the start to the end. | A revision accepts ab, rejects ba, or the landed graph differs in size from its reference. |
| apache/lucene#16382.3 · Control | Quote both stars in `a\*\*` (pattern text) and also probe the word `a**`. | Both accept only the literal three-character word among these inputs. | Backslash quotes the next wildcard. | Either revision accepts plain a or rejects literal a**. |
| apache/lucene#16382.4 · Challenge | For the original pattern use the independent public `Operations.run` on the determinized automaton for each candidate. | Both agree with the runner at every position. | The same language has two public membership observers. | A disagreement for any candidate. |

**Evidence and limits.** The PR's TestWildcardQuery compares languages and graph sizes and checks escaped stars separately. These bounded observations predict the public language and shape at both pins. Checking graph size alone misses a change to escaping.

**Technical notes.** Use lucene-core’s Term, WildcardQuery and automaton APIs. Operations.determinize with the library's ordinary work limit suffices for the fixed patterns. No index, service or timing measurement is needed.

**Sources.** [WildcardQuery.java](https://github.com/apache/lucene/blob/0c64c02c63d70b6addbf14bdf201dc49d85cf200/lucene/core/src/java/org/apache/lucene/search/WildcardQuery.java) · [TestWildcardQuery.java](https://github.com/apache/lucene/blob/0c64c02c63d70b6addbf14bdf201dc49d85cf200/lucene/core/src/test/org/apache/lucene/search/TestWildcardQuery.java) · [Issue #16134](https://github.com/apache/lucene/issues/16134) · [Automata.java](https://github.com/apache/lucene/blob/0c64c02c63d70b6addbf14bdf201dc49d85cf200/lucene/core/src/java/org/apache/lucene/util/automaton/Automata.java) · [Operations.java](https://github.com/apache/lucene/blob/0c64c02c63d70b6addbf14bdf201dc49d85cf200/lucene/core/src/java/org/apache/lucene/util/automaton/Operations.java)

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

**Public scenario.** Wrap a heap ByteBuffer containing [1,2] with ByteBufferInputStream.wrap. Allocate an eight-byte destination, put byte 9, then call read(destination). Record the return count, position, limit, stream.position(), and bytes using absolute indexes.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/parquet-java#3870.1 · Intent | One source [1,2] at destination position 1 | Both return 2 and consume 2. Parent leaves (position,limit)=(0,3), landed (3,8). Absolute bytes 0..2 are [9,1,2] on both. | Two bytes of input extend a one-byte prefix. The issue supplies this exact cursor discrepancy. | The count or bytes differ, or the landed limit shrinks. |
| apache/parquet-java#3870.2 · Variation | Reverse only the source bytes to [2,1] | Same counts and cursors on each respective revision. Absolute bytes become [9,2,1]. | The stream copies bytes in encounter order independently of cursor bookkeeping. | Data are reordered or reversing them changes the cursor. |
| apache/parquet-java#3870.3 · Control | Keep the payload [1,2], split into two one-byte sources | Both return 2 and leave (3,8) with [9,1,2]. | The public multi-buffer path already appends. The contract does not vary with physical segmentation. | Either path returns a different count, cursor or prefix. |
| apache/parquet-java#3870.4 · Challenge | Following the intent read, put byte 7 then flip once and drain via ByteBuffer.get() | Parent yields [7], landed [9,1,2,7]. | Relative put uses the returned cursor and flip bounds the readable interval. A count-only check cannot observe the lost prefix. | The independent consumer sees extra, lost or overwritten bytes on landed. |

**Evidence and limits.** Issue #3869 and the PR report twelve failing single-buffer cases and twelve passing multi-buffer controls before the fix, then all twenty-four passing. Those are upstream results. Two further public boundaries follow from the source. With unread source bytes and destination position=limit=2, both return 0. The parent flips to (0,2) and landed keeps (2,2). With an exhausted source and a fresh destination at position 1, limit 8, parent returns 0 and flips to (0,1). Landed returns −1 and retains (1,8). The second consumer, boundary states and byte-order reversal remain predictions.

**Technical notes.** parquet-common, Maven. No Parquet file, codec or filesystem is involved. Use the public varargs wrap factory on both pins and a writable destination.

**Sources.** [ByteBufferInputStream.java](https://github.com/apache/parquet-java/blob/eb6bfcfe314b7ca786b04cebbd2ed3b0eb48082e/parquet-common/src/main/java/org/apache/parquet/bytes/ByteBufferInputStream.java) · [SingleBufferInputStream.java](https://github.com/apache/parquet-java/blob/eb6bfcfe314b7ca786b04cebbd2ed3b0eb48082e/parquet-common/src/main/java/org/apache/parquet/bytes/SingleBufferInputStream.java) · [TestByteBufferInputStreamRead.java](https://github.com/apache/parquet-java/blob/eb6bfcfe314b7ca786b04cebbd2ed3b0eb48082e/parquet-common/src/test/java/org/apache/parquet/bytes/TestByteBufferInputStreamRead.java) · [Issue #3869](https://github.com/apache/parquet-java/issues/3869) · [MultiBufferInputStream.java](https://github.com/apache/parquet-java/blob/eb6bfcfe314b7ca786b04cebbd2ed3b0eb48082e/parquet-common/src/main/java/org/apache/parquet/bytes/MultiBufferInputStream.java)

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
| spring-projects/spring-framework#37394.6 · Remaining defect | Remove Map.entry(k,B) from the composite entry set while A hides it. Inspect the second backing map. | Both are predicted to return false and leave A visible, yet erase the hidden B from the second map. Removing an absent view element should leave its backing state intact. | FilteredCollection.remove removes from its delegate before testing visibility. | The hidden B survives the failed removal on the landed revision. |

**Evidence and limits.** The PR reports the hidden value becoming visible through keySet. The regression calls the package-private CompositeMap constructor. The public factory reaches that same implementation. Checking only the removal boolean misses the bug. The entry-view prediction remains open.

**Technical notes.** Use spring-core and mutable maps with one key each. First-map precedence is observable from get without relying on map iteration.

**Sources.** [CompositeSet.java](https://github.com/spring-projects/spring-framework/blob/891f9f94dbd6dd4edcc8c6a86fd5907f0262b206/spring-core/src/main/java/org/springframework/util/CompositeSet.java) · [CompositeSet.java (parent)](https://github.com/spring-projects/spring-framework/blob/055766eb50bb8aef0f92f8a274840134047ffb58/spring-core/src/main/java/org/springframework/util/CompositeSet.java) · [CompositeMapTests.java](https://github.com/spring-projects/spring-framework/blob/891f9f94dbd6dd4edcc8c6a86fd5907f0262b206/spring-core/src/test/java/org/springframework/util/CompositeMapTests.java) · [CompositeMap.java](https://github.com/spring-projects/spring-framework/blob/891f9f94dbd6dd4edcc8c6a86fd5907f0262b206/spring-core/src/main/java/org/springframework/util/CompositeMap.java) · [FilteredMap.java](https://github.com/spring-projects/spring-framework/blob/891f9f94dbd6dd4edcc8c6a86fd5907f0262b206/spring-core/src/main/java/org/springframework/util/FilteredMap.java) · [FilteredCollection.java](https://github.com/spring-projects/spring-framework/blob/891f9f94dbd6dd4edcc8c6a86fd5907f0262b206/spring-core/src/main/java/org/springframework/util/FilteredCollection.java) · [spring-core.gradle](https://github.com/spring-projects/spring-framework/blob/891f9f94dbd6dd4edcc8c6a86fd5907f0262b206/spring-core/spring-core.gradle).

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

**Evidence and limits.** The PR describes an allocation change and promises identical text, including trailing separators. The pinned codec test supplies boundary examples. Output equality cannot establish allocation counts or the benchmark's speed. The PR description's general preservation claim has one explicit exception. The parent returns the empty string for empty input, no quotes and a null separator. The landed overload explicitly rejects null with NullPointerException before encoding. Its Javadoc and test document this compatibility change.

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
| apache/lucene#17045.1 · Intent | Sort the descending prefix, leaving the sentinel outside the requested length. | On both, the mutated array contains exactly 1,000,000 through 1,000,064 ascending in the first 65 slots, with 17 still last. | Each ID needs up to 20 bits, but the inclusive cluster spans 64. Subtracting and restoring its minimum must preserve every value. | An inversion, a shifted or missing ID, or a changed sentinel. |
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

## FasterXML/jackson-core#1636 · jackson-core #1636 — Compare decoded JSON Pointer prefixes in their direction of travel

**Change and revisions.** Merged. New JsonPointer method:  public boolean startsWith(JsonPointer other) . Compare parent `a599dc31b38fb1d7764661df2b36459244e96c64` with landed `a983197a26f9279f64bbafcc6d26799ff5a008b3`. Submitted head `faa84133cfd74c4af5d59d1f137b7b64814aeb88`. Target tip `a599dc31b38fb1d7764661df2b36459244e96c64`. [PR](https://github.com/FasterXML/jackson-core/pull/1636) · [Immutable comparison](https://github.com/FasterXML/jackson-core/compare/a599dc31b38fb1d7764661df2b36459244e96c64...a983197a26f9279f64bbafcc6d26799ff5a008b3)

**Public scenario.** Use JsonPointer.compile on "/a~1b/0" and "/a~1b". Check availability of the public startsWith(JsonPointer) member by Class.getMethod on each library, then invoke it when present. As an independent before-and-after oracle, traverse the pointers with getMatchingProperty and tail and compare complete decoded segments.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| FasterXML/jackson-core#1636.1 · Intent | Long pointer startsWith short pointer | Parent lacks the member (NoSuchMethodException at lookup). The common traversal returns true. Landed member returns true. | The decoded segments are ["a/b","0"] and ["a/b"]. | The new member rejects this prefix or exposes a different segment sequence. |
| FasterXML/jackson-core#1636.2 · Variation | Reverse only the receiver and argument pointers. | Lookup is still absent on the parent and traversal returns false. Landed returns false. | A one-segment pointer cannot start with a two-segment pointer. | True for the reversal on the landed API. |
| FasterXML/jackson-core#1636.3 · Control | On both revisions compile /abc and /ab and read the first matching property of each. | Getters return abc and ab. The common prefix oracle rejects the pair. The landed member also returns false. | Prefixes match entire segments. | Either decoded value is damaged or the new API accepts a partial segment. |
| FasterXML/jackson-core#1636.4 · Challenge | On the landed pin compare /~0x and /~x in both directions. On both pins first read their property strings and their equals result. | Both strings decode to ~x and equals is false on both. The landed member returns true in both directions. | The documented permissive treatment of an unrecognized escape lets different spellings denote the same property. | Representation equality and logical-prefix comparison become indistinguishable. |

**Evidence and limits.** The landed JsonPointerStartsWithTest and API documentation distinguish segment identity from raw string identity. Looking only for the new signature cannot establish either order sensitivity or logical comparison.

**Technical notes.** Use tools.jackson.core.JsonPointer, introduced method since 3.3. Reflection distinguishes absence on the parent while keeping the other observations executable on both revisions.

**Sources.** [JsonPointer.java](https://github.com/FasterXML/jackson-core/blob/a983197a26f9279f64bbafcc6d26799ff5a008b3/src/main/java/tools/jackson/core/JsonPointer.java) · [JsonPointerStartsWithTest.java](https://github.com/FasterXML/jackson-core/blob/a983197a26f9279f64bbafcc6d26799ff5a008b3/src/test/java/tools/jackson/core/unittest/jsonptr/JsonPointerStartsWithTest.java) · [PointerFromContextTest.java](https://github.com/FasterXML/jackson-core/blob/a983197a26f9279f64bbafcc6d26799ff5a008b3/src/test/java/tools/jackson/core/unittest/jsonptr/PointerFromContextTest.java) · [Issue #1637](https://github.com/FasterXML/jackson-core/issues/1637)

## apache/logging-log4j2#4245 · logging-log4j2 #4245 — Render an empty CSV row for a message with null parameters

**Change and revisions.** [Merged PR](https://github.com/apache/logging-log4j2/pull/4245). The layout supplies an empty parameter array to Commons CSV when the message returns null. Landed comparison [668c0ccaa358b1afa4b5fcaa8004370a0fa95c7c → abcb38f9ccbe52542b660f939cef4066b6012c66](https://github.com/apache/logging-log4j2/compare/668c0ccaa358b1afa4b5fcaa8004370a0fa95c7c...abcb38f9ccbe52542b660f939cef4066b6012c66). Submitted head `411009632404fcd0ee9dffd0fb008cd61eb1d031`; target tip `04c93c1d33f7d0fc46fe4f390ea1968e8d93c485`.

**Public scenario.** Use CsvParameterLayout.createDefaultLayout() and Log4jLogEvent.newBuilder().setMessage(message).build(). Read layout.toSerializable(event). Denote the layout’s configured record separator by R. A message fixture can return fixed text and vary only getParameters().

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/logging-log4j2#4245.1 · Intent | Message returns null parameters and text plain. | Parent throws NullPointerException. Landed returns exactly R. | A parameter layout emits fields from the parameters. With none, only the record terminator remains. | Empty output, a literal null field, formatted message text, or an exception on the landed revision. |
| apache/logging-log4j2#4245.2 · Variation | Change only the parameters result from null to new Object[0]. | Both return exactly R. | The empty array denotes the same arity through a different representation. | Different record terminators or an added field. |
| apache/logging-log4j2#4245.3 · Control | Return a two-element array [A,B]. | Both return A,B followed by R, with A first. | Commons CSV writes fields in input order. | Reversal, dropped field, or unquoted additional delimiter. |
| apache/logging-log4j2#4245.4 · Challenge | Use the intent event with CsvParameterLayout.createLayout(CSVFormat.DEFAULT.withRecordSeparator("~")). | Parent throws NullPointerException. Landed returns the single character ~. | Empty rows must honor the caller’s configured terminator. | A hard-coded newline, dropped row, or an escaped terminator. |

**Evidence and limits.** Issue #4243 reports the exception and missing appender output. The landed test asserts the plain SimpleMessage result directly. Merely checking for successful logging can hide an omitted row.

**Technical notes.** The formatter lives in log4j-core and the regression in log4j-core-test. Use the Commons CSV API on the pinned Log4j classpath. No logger configuration, file appender, or server is needed.

**Sources.** [CsvParameterLayout.java](https://github.com/apache/logging-log4j2/blob/abcb38f9ccbe52542b660f939cef4066b6012c66/log4j-core/src/main/java/org/apache/logging/log4j/core/layout/CsvParameterLayout.java) · [CsvParameterLayout.java (parent)](https://github.com/apache/logging-log4j2/blob/668c0ccaa358b1afa4b5fcaa8004370a0fa95c7c/log4j-core/src/main/java/org/apache/logging/log4j/core/layout/CsvParameterLayout.java) · [CsvParameterLayoutTest.java](https://github.com/apache/logging-log4j2/blob/abcb38f9ccbe52542b660f939cef4066b6012c66/log4j-core-test/src/test/java/org/apache/logging/log4j/core/layout/CsvParameterLayoutTest.java) · [Issue 4243](https://github.com/apache/logging-log4j2/issues/4243).

## apache/avro#3908 · avro #3908 — Return no conversion when a registered Java class has no logical type

**Change and revisions.** Merged. AVRO-4321: Fix NPE on getConversionByClass. Compare parent `a7e0078d22191f48f752950f3647cb3e5b292ce1` with landed `cb1ebc20506c30eb652b565847bf77dd97b75893`. Submitted head `a905c12bebdc470a82bfe4747019823dcbd2e995`. Target tip `cd998891e595bf8b2444f538e84d9fd7a0336a3f`. [PR](https://github.com/apache/avro/pull/3908) · [Immutable comparison](https://github.com/apache/avro/compare/a7e0078d22191f48f752950f3647cb3e5b292ce1...cb1ebc20506c30eb652b565847bf77dd97b75893)

**Public scenario.** Create a fresh GenericData and explicitly register a Conversions.DecimalConversion instance d with addLogicalTypeConversion. Look up BigDecimal.class through the two-argument overload. Keep a LogicalTypes.decimal(8,2) for the named lookup.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/avro#3908.1 · Intent | Registered BigDecimal.class with null logical type | Parent throws NullPointerException → landed returns null. | With no logical type there is no name to select. The parent reaches getName() only when it finds the class registration. | Landed throws or returns a conversion. |
| apache/avro#3908.2 · Variation | Change only the logical-type argument to decimal(8,2) | Both return the same instance d. | The registration is keyed by both the class identity and the logical type's name. | Null, an exception or a different object. |
| apache/avro#3908.3 · Control | A locally declared empty marker class with no registration, null type | Both return null. | There is no conversion map for the marker, so the old path never consults the logical type. | Either revision throws for an absent registration. |
| apache/avro#3908.4 · Challenge | After the intent lookup (catch the parent's exception), read getConversionFor(decimal(8,2)) and then getConversionFor(null) on that same data model | Both return d then null. | The independently indexed name-based lookup is public and the failed or empty query should leave registration intact. | The valid registration disappears or the second result is non-null. |

**Evidence and limits.** The landed regression uses ReflectData.get() and its default BigDecimal registration. Explicit registration removes service-discovery differences from the public GenericData case. An unregistered datum alone never reaches the changed branch.

**Technical notes.** lang/java/avro Maven module. Use Avro's built-in Conversions.DecimalConversion and java.math.BigDecimal. No generated records or schemas on disk are needed.

**Sources.** [GenericData.java](https://github.com/apache/avro/blob/cb1ebc20506c30eb652b565847bf77dd97b75893/lang/java/avro/src/main/java/org/apache/avro/generic/GenericData.java) · [TestReflectData.java](https://github.com/apache/avro/blob/cb1ebc20506c30eb652b565847bf77dd97b75893/lang/java/avro/src/test/java/org/apache/avro/reflect/TestReflectData.java) · [AVRO-4321](https://issues.apache.org/jira/browse/AVRO-4321)

## apache/lucene#16582 · lucene #16582 — Collapse equivalent index and doc-values alternatives while preserving matches

**Change and revisions.** Merged. Rewrite full-coverage doc-values range queries to FieldExistsQuery. Compare parent `bc9adc96cc58d1e20761d961a2ab865eaede3962` with landed `a4d32c044e06430dd9ad452cc41ff4f6550073ef`. Submitted head `09228f3ba059f6091629c11cbb5f9a6aacf5a740`. Target tip `bc9adc96cc58d1e20761d961a2ab865eaede3962`. [PR](https://github.com/apache/lucene/pull/16582) · [Immutable comparison](https://github.com/apache/lucene/compare/bc9adc96cc58d1e20761d961a2ab865eaede3962...a4d32c044e06430dd9ad452cc41ff4f6550073ef)

**Public scenario.** Create an IndexSearcher on an empty MultiReader and two distinct, equal TermQuery instances A and B for f:x. They each rewrite to themselves. Call new IndexOrDocValuesQuery(A,B).rewrite(searcher) once. Inspect the returned type and identity. Only the last claim needs documents.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/lucene#16582.1 · Intent | Supply equivalent alternatives A then B. | Parent returns its wrapper. Landed returns A by identity. | Either leaf matches precisely f:x. Once the rewrites compare equal the first alternative suffices. | The landed result remains wrapped or chooses a different object. |
| apache/lucene#16582.2 · Variation | Reverse only the ordered alternatives to B then A. | Parent returns the reversed wrapper. Landed returns B by identity. | The implementation picks the first of the equal alternatives. | The second leaf is returned, or either pin changes the represented term. |
| apache/lucene#16582.3 · Control | Use the same match-all leaf on both sides. | Both return a MatchAllDocsQuery. | Match-all simplification predates this PR. | A wrapper remains on either pin. |
| apache/lucene#16582.4 · Challenge | On a single in-memory segment index three documents in order with indexed sorted numeric field f=[100, absent, 102]. Rewrite SortedNumericDocValuesField.newSlowRangeQuery("f",0,250) and search in Sort.INDEXORDER. | Parent preserves its range query. Landed rewrites to FieldExistsQuery("f"). Both give ordered document IDs [0,2]. | All stored values fit the range, but doc 1 lacks the field. | Match-all leaks the absent document, another hit order appears, or the landed range stays wrapped. |

**Evidence and limits.** TestIndexOrDocValuesQuery and TestDocValuesQueries assert the sparse-field rewrite. The two distinct equal term objects isolate the public selection rule on a simpler receiver. A rewrite class alone cannot establish hit preservation.

**Technical notes.** lucene-core. The first three calls need only an empty reader. For the hit challenge use a ByteBuffersDirectory, IndexWriter and the default codec supporting SortedNumericDocValuesField.indexedField, then DirectoryReader.open(writer). The actual index supplies the doc-values min/max and presence counts.

**Sources.** [SortedNumericDocValuesRangeQuery.java](https://github.com/apache/lucene/blob/a4d32c044e06430dd9ad452cc41ff4f6550073ef/lucene/core/src/java/org/apache/lucene/document/SortedNumericDocValuesRangeQuery.java) · [IndexOrDocValuesQuery.java](https://github.com/apache/lucene/blob/a4d32c044e06430dd9ad452cc41ff4f6550073ef/lucene/core/src/java/org/apache/lucene/search/IndexOrDocValuesQuery.java) · [IndexSortSortedNumericDocValuesRangeQuery.java](https://github.com/apache/lucene/blob/a4d32c044e06430dd9ad452cc41ff4f6550073ef/lucene/core/src/java/org/apache/lucene/search/IndexSortSortedNumericDocValuesRangeQuery.java) · [PointRangeQuery.java](https://github.com/apache/lucene/blob/a4d32c044e06430dd9ad452cc41ff4f6550073ef/lucene/core/src/java/org/apache/lucene/search/PointRangeQuery.java) · [TestDocValuesQueries.java](https://github.com/apache/lucene/blob/a4d32c044e06430dd9ad452cc41ff4f6550073ef/lucene/core/src/test/org/apache/lucene/search/TestDocValuesQueries.java) · [TestIndexOrDocValuesQuery.java](https://github.com/apache/lucene/blob/a4d32c044e06430dd9ad452cc41ff4f6550073ef/lucene/core/src/test/org/apache/lucene/search/TestIndexOrDocValuesQuery.java) · [TestIndexSortSortedNumericDocValuesRangeQuery.java](https://github.com/apache/lucene/blob/a4d32c044e06430dd9ad452cc41ff4f6550073ef/lucene/core/src/test/org/apache/lucene/search/TestIndexSortSortedNumericDocValuesRangeQuery.java)

## apache/commons-io#887 · commons-io #887 — Accept mixed option types when opening an in-memory channel

**Change and revisions.** [Merged PR](https://github.com/apache/commons-io/pull/887). The builder tests for WRITE and APPEND by identity. It previously sorted and searched the heterogeneous OpenOption array. Landed comparison [e92868f9f146e15a42133ad7c84b17e69a5dc758 → a3fa2e73455b38b678fbba4ffe8a1702e3438a14](https://github.com/apache/commons-io/compare/e92868f9f146e15a42133ad7c84b17e69a5dc758...a3fa2e73455b38b678fbba4ffe8a1702e3438a14). Submitted head `30638e63769901ce5fc1083831856f509096f61e`; target tip `6c3164e8795802895c2ca9a3216659556b4aa5a2`.

**Public scenario.** Start with a fresh byte array [10,20]. Call ByteArraySeekableByteChannel.builder().setByteArray(data).setOpenOptions(options).get(). Write [30], seek back to zero, and read the resulting bytes.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/commons-io#887.1 · Intent | Options [WRITE,NOFOLLOW_LINKS], using StandardOpenOption and LinkOption. | Parent fails to construct with ClassCastException. Landed writes one byte and reads [30,20]. | Java enum constants from unrelated enum classes cannot be sorted by their natural comparison. Only WRITE affects writability here. | Failure on either landed write or readback, or changed length. |
| apache/commons-io#887.2 · Variation | Reverse only the options to [NOFOLLOW_LINKS,WRITE]. | Parent still fails construction with ClassCastException. Landed again reads [30,20]. | Option membership is invariant under reversal. | The writable result depends on enumeration order. |
| apache/commons-io#887.3 · Control | Use READ alone. Attempt a write, then read. | Both throw NonWritableChannelException, leave position zero, and read [10,20]. | A read-only channel must reject writes without modifying bytes. | Successful write or changed position/content. |
| apache/commons-io#887.4 · Challenge | With [NOFOLLOW_LINKS,READ], observe the same read-only post-failure state. | Parent throws ClassCastException before yielding a channel. Landed constructs, rejects the write and reads [10,20]. | An unrelated option must not grant write access. | A writable mixed read-only channel or loss of the original bytes. |
| apache/commons-io#887.5 · Remaining defect | Use APPEND alone and write [30] immediately to the existing two-byte array. | Both are predicted to read back [30,20] at length 2. Reading APPEND in its standard end-of-content sense would produce [10,20,30]. | The constructor only sets a writable flag and positional writes start at zero. This tests the meaning of APPEND beyond accepting that option. | The landed channel appends without an explicit seek and has length 3. |

**Evidence and limits.** ByteArraySeekableByteChannelTest covers heterogeneous read-only and writable option arrays. The PR reports its test run. A successful get() alone cannot establish access permissions or byte preservation. APPEND semantics on this in-memory channel remain a separate question.

**Technical notes.** Use Commons IO’s root Maven artifact, java.nio.file.LinkOption.NOFOLLOW_LINKS, and byte-array origins. No filesystem is involved.

**Sources.** [ByteArraySeekableByteChannel.java](https://github.com/apache/commons-io/blob/a3fa2e73455b38b678fbba4ffe8a1702e3438a14/src/main/java/org/apache/commons/io/channels/ByteArraySeekableByteChannel.java) · [ByteArraySeekableByteChannel.java (parent)](https://github.com/apache/commons-io/blob/e92868f9f146e15a42133ad7c84b17e69a5dc758/src/main/java/org/apache/commons/io/channels/ByteArraySeekableByteChannel.java) · [ByteArraySeekableByteChannelTest.java](https://github.com/apache/commons-io/blob/a3fa2e73455b38b678fbba4ffe8a1702e3438a14/src/test/java/org/apache/commons/io/channels/ByteArraySeekableByteChannelTest.java) · [IO-894](https://issues.apache.org/jira/browse/IO-894).

## apache/parquet-java#3915 · parquet-java #3915 — Keep binary bounds and skip work on repeated bound instances

**Change and revisions.** Merged. GH-3913: Avoid Comparing Equal Binary Statistics Values. Compare parent `e6079db9ab9cded591550b9d5953043b41872061` with landed `7b7840097ea5d26332d4290a07479d2c23c1ce54`. Submitted head `723d973d57f658518dc4ad55724cc3231eaec2d3`. Target tip `6cf8332a53891149b619ef9fe4fae91ba1c6c559`. [PR](https://github.com/apache/parquet-java/pull/3915) · [Immutable comparison](https://github.com/apache/parquet-java/compare/e6079db9ab9cded591550b9d5953043b41872061...7b7840097ea5d26332d4290a07479d2c23c1ce54)

**Public scenario.** Use `new BinaryStatistics()` and distinct recording spies on actual `Binary.fromConstantByteArray` values L=[10] and H=[30], as in the landed regression. Seed with L then H. Clear interactions, update L then H, and capture interaction counts before inspecting bounds. Read `genericGetMin()`, `genericGetMax()` and the bound bytes in that order. Repeat on fresh statistics with only the final update order reversed.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/parquet-java#3915.1 · Intent | Update the already-established bounds in order L, H. | Parent calls into the value spies during comparison. Merge records zero calls during these two updates. Both retain the exact L and H objects as min and max with bytes [10] and [30]. | Reusing the identical bound cannot improve either extremum. The regression checks no interactions before readback. | A call on the merge, no calls on the parent, or a changed bound identity or value. |
| apache/parquet-java#3915.2 · Variation | Reverse only the two measured updates to H, L. | Both retain the same ordered min/max pair (L,H); positive comparison interactions before become zero after. | The extrema of the fixed values do not depend on which bound was repeated first. | Either order changes a bound or only one ordering eliminates calls. |
| apache/parquet-java#3915.3 · Control | Pass one new constant Binary instance with content [10], distinct from L. | Both retain L and H by identity and continue to examine value bytes through the comparison path. | Byte equality does not replace an existing equal extremum under the strict comparison. | The new equal instance displaces L, or the equal bytes produce a higher maximum. |
| apache/parquet-java#3915.4 · Challenge | On fresh statistics use a reused one-byte backing array holding 10, update once, mutate its storage to 30 and update the same reused Binary again. Read min/max, then mutate the array to 20 without another update and read again. | Both read [10]/[30] in that order on both reads. | Reusable storage is copied into the bounds. The second update represents a new value and subsequent caller writes cannot alter either snapshot. | One bound tracks a later caller write or the second maximum stays at 10. |

**Evidence and limits.** The added tests spy on constant Binary values and inspect both bounds. The reused-storage check follows the public input through a second read after a caller mutation. Min/max values alone would miss the comparison work on equal instances. No local runtime call or timing was made.

**Technical notes.** Parquet’s `parquet-column` module and its existing Mockito test fixture suffice. Capture interactions after seeding and before any getter inspects a spy. The shipped no-argument constructor selects the binary comparator. No Parquet writer or filesystem is involved.

**Sources.** [BinaryStatistics.java](https://github.com/apache/parquet-java/blob/7b7840097ea5d26332d4290a07479d2c23c1ce54/parquet-column/src/main/java/org/apache/parquet/column/statistics/BinaryStatistics.java) · [TestStatistics.java](https://github.com/apache/parquet-java/blob/7b7840097ea5d26332d4290a07479d2c23c1ce54/parquet-column/src/test/java/org/apache/parquet/column/statistics/TestStatistics.java) · [Issue #3913](https://github.com/apache/parquet-java/issues/3913)

## FasterXML/jackson-databind#6462 · jackson-databind #6462 — Update an AtomicReference when the value deserializer has no update opinion

**Change and revisions.** Merged. Fix #6461: treat a `null` `supportsUpdate()` as "may update" in `ReferenceTypeDeserializer`. Compare parent `03bfcb7481207dc53e6d09be6389bad77576f0e4` with landed `1019408ac599fe3a283791a64fad6f2f5cb58b3c`. Submitted head `77c4e9deed515735e92121d4268241f0d61e1f05`. Target tip `03bfcb7481207dc53e6d09be6389bad77576f0e4`. [PR](https://github.com/FasterXML/jackson-databind/pull/6462) · [Immutable comparison](https://github.com/FasterXML/jackson-databind/compare/03bfcb7481207dc53e6d09be6389bad77576f0e4...1019408ac599fe3a283791a64fad6f2f5cb58b3c)

**Public scenario.** Register a StringDeserializer subclass through SimpleModule on a Jackson 2 ObjectMapper. Its supportsUpdate returns a configurable Boolean. Make an AtomicReference<String> holding "a", then call mapper.readerForUpdating(ref).readValue on the JSON string "b". Record the return identity and ref.get() even after failure.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| FasterXML/jackson-databind#6462.1 · Intent | supportsUpdate returns null. | Parent fails with NullPointerException at the update decision (inspect the cause if wrapped) and ref still contains "a". Landed returns the original ref containing "b". | Null means capability unknown. The pinned test asserts reference identity and content. | A different value or reference is returned, or the failed call modifies its input. |
| FasterXML/jackson-databind#6462.2 · Variation | Change only the update opinion to Boolean.TRUE. | Both return the original ref containing "b". | An affirmative response selects the merge route on both pins. | Either pin throws or fails to update the supplied holder. |
| FasterXML/jackson-databind#6462.3 · Control | Use Boolean.FALSE with the same input. | Both return the original holder with a newly deserialized "b". | The value may be replaced while its enclosing reference is updated. | The supplied reference retains "a" or identity changes. |
| FasterXML/jackson-databind#6462.4 · Challenge | Keep the null opinion and add a second Java alias pointing to the original holder. Read that alias immediately after the call. | Parent alias remains "a" after failure. Landed alias reads "b". | Observation through an independent alias distinguishes mutation from a replacement holder. | The return looks right but the alias has stale contents. |
| FasterXML/jackson-databind#6462.5 · Remaining defect | Keep the null opinion and change the holder's initial value to null. | Parent still fails and the original remains empty. Landed is predicted to return a different AtomicReference holding "b" while the original stays empty. | The empty-content branch calls referenceValue, bypassing updateReference. This loses the updating reader's holder identity. | Landed fills the original and returns that same reference. |

**Evidence and limits.** The issue and landed regression cover the unknown opinion with non-null prior content. The older failure and the new empty-holder prediction follow different branches. Reading only the returned contents hides the second discrepancy.

**Technical notes.** Jackson 2 com.fasterxml.jackson.databind, src/main ReferenceTypeDeserializer. Use the registration and reader pattern in JDKAtomicTypesDeserTest. Choose a fresh holder for every call.

**Sources.** [ReferenceTypeDeserializer.java](https://github.com/FasterXML/jackson-databind/blob/1019408ac599fe3a283791a64fad6f2f5cb58b3c/src/main/java/com/fasterxml/jackson/databind/deser/std/ReferenceTypeDeserializer.java) · [JDKAtomicTypesDeserTest.java](https://github.com/FasterXML/jackson-databind/blob/1019408ac599fe3a283791a64fad6f2f5cb58b3c/src/test/java/com/fasterxml/jackson/databind/deser/jdk/JDKAtomicTypesDeserTest.java) · [Issue #6461](https://github.com/FasterXML/jackson-databind/issues/6461)

## spring-projects/spring-framework#37599 · spring-framework #37599 — Freeze handler selectors when a predicate is built

**Change and revisions.** [Merged PR](https://github.com/spring-projects/spring-framework/pull/37599). HandlerTypePredicate now copies the builder’s base packages, assignable types and annotations. Landed comparison [b34ac80089f828a65a86a8453eb95d2e206fee5e → a5e9021c0c1b0814f6e56f36a79d7169895cc29c](https://github.com/spring-projects/spring-framework/compare/b34ac80089f828a65a86a8453eb95d2e206fee5e...a5e9021c0c1b0814f6e56f36a79d7169895cc29c). Submitted head `4fa7e5e34dfa84c8e2dc87da5c6fbe13a1d39c9c`; target tip `4892cf7a93ce3c679c92c00c383f0caf76645cb6`.

**Public scenario.** Initialize HandlerTypePredicate.builder().basePackage("org.example.api"). Let B mean build and retain p, and M mean add basePackage("java.lang") to that builder. After both operations test String.class against p and against a fresh build q.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| spring-projects/spring-framework#37599.1 · Intent | Perform B then M. | Parent [p(String),q(String)] = [true,true] → landed [false,true]. | Only the later predicate was built with a package matching java.lang.String. | Both landed predicates change together or the newly built one cannot see the added package. |
| spring-projects/spring-framework#37599.2 · Variation | Reverse only the operations to M then B. | Both give [true,true]. | Both builds now follow the builder mutation. | The retained predicate fails to include a selector present at its construction. |
| spring-projects/spring-framework#37599.3 · Control | Perform B then M but test a concrete org.example.api.Controller fixture. | Both p and q match on both revisions. | The original package was included throughout. | Earlier selectors disappear when the builder gains a package. |
| spring-projects/spring-framework#37599.4 · Challenge | With B then M use a fresh second builder mutation assignableType(Runnable.class). Test a fixture outside both packages implementing Runnable against the same p and a new build. | Parent gives [true,true], landed [false,true]. | Selector sources are disjunctive and share the same snapshot boundary. | A package-only defensive copy leaves the earlier predicate matching the added type. |

**Evidence and limits.** The PR reports a failing assertion before the change. HandlerTypePredicateTests exercises all three collections. Testing only the newest build misses mutation of predicates already in use.

**Technical notes.** The public predicate and builder in spring-web operate on Class objects. No MVC registration or application context is needed.

**Sources.** [HandlerTypePredicate.java](https://github.com/spring-projects/spring-framework/blob/a5e9021c0c1b0814f6e56f36a79d7169895cc29c/spring-web/src/main/java/org/springframework/web/method/HandlerTypePredicate.java) · [HandlerTypePredicate.java (parent)](https://github.com/spring-projects/spring-framework/blob/b34ac80089f828a65a86a8453eb95d2e206fee5e/spring-web/src/main/java/org/springframework/web/method/HandlerTypePredicate.java) · [HandlerTypePredicateTests.java](https://github.com/spring-projects/spring-framework/blob/a5e9021c0c1b0814f6e56f36a79d7169895cc29c/spring-web/src/test/java/org/springframework/web/method/HandlerTypePredicateTests.java) · [spring-web.gradle](https://github.com/spring-projects/spring-framework/blob/a5e9021c0c1b0814f6e56f36a79d7169895cc29c/spring-web/spring-web.gradle).

## apache/lucene#16593 · lucene #16593 — Preserve the candidate window when masking live documents in bulk

**Change and revisions.** Merged. Implement Bits#applyMask in bulk for DenseLiveDocs and SparseLiveDocs. Compare parent `8e3801b7655a01b4b47653e0e9c264a0f67cfeca` with landed `25c489a9babe1e08b76dd2a10b6d3609b0d34f39`. Submitted head `6737f50b82cccc8a3fae3d02a69c560aefe7c58f`. Target tip `c2f95d9c193e40566781dff6e85d5624b3e09857`. [PR](https://github.com/apache/lucene/pull/16593) · [Immutable comparison](https://github.com/apache/lucene/compare/8e3801b7655a01b4b47653e0e9c264a0f67cfeca...25c489a9babe1e08b76dd2a10b6d3609b0d34f39)

**Public scenario.** Use DenseLiveDocs.builder(liveBits,68).build() twice. Set all 68 bits except 65 for mask A and except 66 for B. Start a four-bit FixedBitSet with all bits set. Apply each public Bits.applyMask(window,64) in turn and enumerate the remaining local indices in increasing order after each call.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/lucene#16593.1 · Intent | A then B, window based at 64 | Both give [0,2,3] then [0,3]. | Each surviving local index i requires both a candidate bit and a live bit at 64+i. A clears local 1 and B clears local 2. | A cleared local bit survives or a previously cleared one reappears. |
| apache/lucene#16593.2 · Variation | Reverse only the sequence of masks to B then A | Both give [0,1,3] then [0,3]. | The intermediate state records which deletion applied first. Intersections commute in the final state. | A reversed intermediate sequence or a different final membership. |
| apache/lucene#16593.3 · Control | Use a mask with no deletions on the original four candidates | Both retain [0,1,2,3]. | Applying a true mask is the identity even in the last window. | A trailing document is dropped or an index outside the window appears. |
| apache/lucene#16593.4 · Challenge | Replace the backing representation for A and B with SparseLiveDocs.builder(deletedBits,68).build(), each with only its respective deleted bit; retain A then B | Both give the two intent sequences. For each of 64..67 check get(doc) against the known deletion before applying either mask. | The sparse representation stores deleted bits and the dense representation stores live bits, so a mistaken complement changes individual readback. | Sparse get or the resulting ordered window differs from the explicit oracle. |

**Evidence and limits.** The PR changes dense intersection and sparse subtraction from per-candidate to bulk operations. The live-doc tests and benchmark cover implementation paths. These calls can refute a semantic regression, but supply no timing evidence.

**Technical notes.** lucene/core Gradle module. The shipped dense and sparse builders accept ordinary in-memory bitsets. No index or reader is necessary. Enumerate set bits in increasing index order with the public FixedBitSet API.

**Sources.** [Bits.java](https://github.com/apache/lucene/blob/25c489a9babe1e08b76dd2a10b6d3609b0d34f39/lucene/core/src/java/org/apache/lucene/util/Bits.java) · [DenseLiveDocs.java](https://github.com/apache/lucene/blob/25c489a9babe1e08b76dd2a10b6d3609b0d34f39/lucene/core/src/java/org/apache/lucene/util/DenseLiveDocs.java) · [SparseLiveDocs.java](https://github.com/apache/lucene/blob/25c489a9babe1e08b76dd2a10b6d3609b0d34f39/lucene/core/src/java/org/apache/lucene/util/SparseLiveDocs.java) · [TestLiveDocs.java](https://github.com/apache/lucene/blob/25c489a9babe1e08b76dd2a10b6d3609b0d34f39/lucene/core/src/test/org/apache/lucene/util/TestLiveDocs.java)

## apache/logging-log4j2#4420 · logging-log4j2 #4420 — Merge duplicate syslog structured-data IDs with deterministic field precedence

**Change and revisions.** Merged. Fix merging of structured data elements with the same SD-ID in `Rfc5424Layout`. Compare parent `5077b39cefdd83aaddff50d01a4d737ccb318e07` with landed `0abfa7ded449895129656ad80b946b3bb2869606`. Submitted head `7c4b8f19473eaf1a0673af497b5c6ffe139cae9f`. Target tip `fa95dbb53261dde1f1f13a5c56d6cde8b2f9596d`. [PR](https://github.com/apache/logging-log4j2/pull/4420) · [Immutable comparison](https://github.com/apache/logging-log4j2/compare/5077b39cefdd83aaddff50d01a4d737ccb318e07...0abfa7ded449895129656ad80b946b3bb2869606)

**Public scenario.** Use Rfc5424Layout.newBuilder().build() and a Log4jLogEvent holding a StructuredDataCollectionMessage. Make messages A and B with bare ID "Transfer" and type "Audit". Give A the fields Key=one and A=x, B the fields Key=two and B=y. Extract the one Transfer element from toSerializable(event). Check exact parameter order and the value of the duplicate key.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/logging-log4j2#4420.1 · Intent | Messages [A,B]. | Parent fails at merge with NullPointerException. Landed emits [Transfer@32473 A="x" B="y" Key="two"] once. | The later map overwrites Key, the default enterprise number qualifies the ID, and serialization sorts parameter names. | Two elements, wrong final Key, changed order or an exception on the landed pin. |
| apache/logging-log4j2#4420.2 · Variation | Reverse only the message order to [B,A]. | Parent again fails. Landed emits [Transfer@32473 A="x" B="y" Key="one"] once. | Reversal changes key precedence while preserving alphabetical parameter order. | Key remains two or the parameters are emitted in insertion order. |
| apache/logging-log4j2#4420.3 · Control | Use A alone. | Both emit [Transfer@32473 A="x" Key="one"] once. | A single element requires formatting but no union. | Either revision loses a field or changes its output order. |
| apache/logging-log4j2#4420.4 · Challenge | On the original history use explicit ID Transfer@32473 for both messages. Read both input maps again after formatting. | Parent raises UnsupportedOperationException. Landed emits the original expected element and leaves both inputs unchanged. | The spelling now already contains the enterprise number. An immutable message map must be copied before union. | The landed string depends on ID spelling, or formatting mutates either source. |
| apache/logging-log4j2#4420.5 · Remaining defect | Put login=joe into event context data, use message ID mdc with Amount=1, and set mdcPrefix="ctx." and eventPrefix="evt.". | Parent fails merging that bare ID. Landed is predicted to emit ctx.Amount followed by ctx.login, losing the event-specific prefix. | The builder documents distinct sources for those two prefixes. The merged element retains a single prefix from its MDC predecessor. | The merged output uses evt.Amount and ctx.login exactly once each. |

**Evidence and limits.** The PR reports two exception types under a reflection-based run with assertion stand-ins. The landed tests cover distinct fields, both ID spellings and an MDC collision. A substring test of two disjoint fields cannot establish repeated-key precedence or source-specific prefixes.

**Technical notes.** Use log4j-api plus log4j-core, both in process. Fresh layout and event objects suffice. Ignore the timestamp/header and inspect the single SD element, preserving its parameter order.

**Sources.** [Rfc5424LayoutTest.java](https://github.com/apache/logging-log4j2/blob/0abfa7ded449895129656ad80b946b3bb2869606/log4j-core-test/src/test/java/org/apache/logging/log4j/core/layout/Rfc5424LayoutTest.java) · [Rfc5424Layout.java](https://github.com/apache/logging-log4j2/blob/0abfa7ded449895129656ad80b946b3bb2869606/log4j-core/src/main/java/org/apache/logging/log4j/core/layout/Rfc5424Layout.java)

## apache/avro#3822 · avro #3822 — Keep the enum default and declaration order through an IDL round trip

**Change and revisions.** [Merged PR](https://github.com/apache/avro/pull/3822). Both rebased commits comprise the landed change. The IDL writer now follows the closing enum brace with the declared default when present. Landed comparison [87212a6d47247a30dff247d16386d722c56d4390 → 326950f40c1172f7564c757b0e51c39883721083](https://github.com/apache/avro/compare/87212a6d47247a30dff247d16386d722c56d4390...326950f40c1172f7564c757b0e51c39883721083). Submitted head `a052a75ea7e960ab61b63cb8f0d10be5daa6ac22`; target tip `87212a6d47247a30dff247d16386d722c56d4390`.

**Public scenario.** Create Schema.createEnum("Status",null,"naming",symbols,"ACTIVE"). Call IdlUtils.writeIdlProtocol on a StringWriter, parse its UTF-8 bytes with a fresh IdlReader, and look up naming.Status with getNamedSchemas(). Observe getEnumSymbols() in order and getEnumDefault().

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/avro#3822.1 · Intent | Use symbols [ACTIVE,INACTIVE]. | Both retain that symbol order. Parent default null → landed ACTIVE. The landed declaration ends with `} = ACTIVE;`. | Symbol position and default are independent parts of an Avro enum schema. | Default lost or changed, or ordered symbols change after parsing. |
| apache/avro#3822.2 · Variation | Reverse only the symbol list to [INACTIVE,ACTIVE]. | Both read that reversed order. Parent still gives null, landed still gives ACTIVE, now the second symbol. | A default is selected by declared symbol, not inferred from ordinal zero. | Landed picks INACTIVE or normalizes the symbols into a different order. |
| apache/avro#3822.3 · Control | Use the no-default createEnum overload with the original symbols. | Both yield [ACTIVE,INACTIVE] and a null default, with no default suffix. | Omitting a default in the schema must not invent one. | A synthesized default or reordered declaration. |
| apache/avro#3822.4 · Challenge | On the original input use IdlUtils.writeIdlSchema, parse the result, then inspect getMainSchema(). | Both retain [ACTIVE,INACTIVE]. Parent again loses the default; landed returns ACTIVE. | Standalone schema output must carry the same enum metadata as a protocol declaration. | One output form preserves the fallback and the other loses it. |

**Evidence and limits.** The test checks both the textual clause and re-reading named schemas. The PR describes the loss in the previous writer. Finding ACTIVE somewhere in the file is insufficient because it already occurs in the symbols.

**Technical notes.** Use the lang/java/idl Maven module and the matching Avro schema API. The IDL parser accepts a byte-array stream. The pinned test resource includes a second enum without a default.

**Sources.** [IdlUtils.java](https://github.com/apache/avro/blob/326950f40c1172f7564c757b0e51c39883721083/lang/java/idl/src/main/java/org/apache/avro/idl/IdlUtils.java) · [IdlUtils.java (parent)](https://github.com/apache/avro/blob/87212a6d47247a30dff247d16386d722c56d4390/lang/java/idl/src/main/java/org/apache/avro/idl/IdlUtils.java) · [TestIdlUtils.java](https://github.com/apache/avro/blob/326950f40c1172f7564c757b0e51c39883721083/lang/java/idl/src/test/java/org/apache/avro/idl/TestIdlUtils.java) · [idl_utils_test_enum_default.avdl](https://github.com/apache/avro/blob/326950f40c1172f7564c757b0e51c39883721083/lang/java/idl/src/test/resources/org/apache/avro/idl/idl_utils_test_enum_default.avdl) · [Idl.g4](https://github.com/apache/avro/blob/326950f40c1172f7564c757b0e51c39883721083/share/idl_grammar/org/apache/avro/idl/Idl.g4) · [pom.xml](https://github.com/apache/avro/blob/326950f40c1172f7564c757b0e51c39883721083/lang/java/idl/pom.xml) · [AVRO-4332](https://issues.apache.org/jira/browse/AVRO-4332).

## FasterXML/jackson-core#1695 · jackson-core #1695 — Close the underlying UTF-8 stream even when pending bytes cannot be written

**Change and revisions.** Merged. Release resources in `UTF8Writer.close()` when flush of pending content fails. Compare parent `bed91e176ec56a132c08bf55e8377954fdd79670` with landed `05ad83b681e60f5724c1a72094065d28a2069f74`. Submitted head `09619b6b2a808bf6704cbe9a25671daa345a76f6`. Target tip `bed91e176ec56a132c08bf55e8377954fdd79670`. [PR](https://github.com/FasterXML/jackson-core/pull/1695) · [Immutable comparison](https://github.com/FasterXML/jackson-core/compare/bed91e176ec56a132c08bf55e8377954fdd79670...05ad83b681e60f5724c1a72094065d28a2069f74)

**Public scenario.** Construct UTF8Writer with the regression's public IOContext, UTF8 encoding and a recording BufferRecycler. Use a local OutputStream whose bulk write records its bytes then throws the same IOException W on every call. Its close records C and succeeds. Write ASCII a followed by b, then invoke close() twice, recording each result and the encoding-buffer release.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| FasterXML/jackson-core#1695.1 · Intent | Buffered a,b, stream refuses writes | Parent throws W on both closes, records write[61,62] twice (hex), no C or release. Landed throws W then returns normally, records write[61,62], C, release in order. | The output bytes follow UTF-8. A close that unwinds must still release ownership once. | Missing cleanup on landed, a retried write or different first exception. |
| FasterXML/jackson-core#1695.2 · Variation | Reverse only the input characters to b,a | Each revision has its intent trace with bytes [62,61] on every attempted write. | Reversal changes encoding order without changing ownership or the failure. | Cleanup order changes or the prefix is reordered. |
| FasterXML/jackson-core#1695.3 · Control | Allow writes and closes to succeed | Both write [61,62] once and close once. Parent records write, release, C. Landed records write, C, release. Second close succeeds on both. | The two implementations place the recycler callback on opposite sides of the underlying close on the success path. | Duplicate output, wrong callback order, or failure after successful close. |
| FasterXML/jackson-core#1695.4 · Challenge | Make close of the underlying stream throw a distinct IOException K as well as write throwing W | Parent reports W alone and never calls C. Landed reports the original W with exactly [K] in getSuppressed(), then releases the buffer. | Java try-with-resources preserves the primary failure and attaches the close failure in order. | W is replaced by K, or K vanishes or appears twice. |
| FasterXML/jackson-core#1695.5 · Remaining defect | Retain write failure W and successful stream close. In the recording recycler throw a distinct unchecked R when releasing BYTE_WRITE_ENCODING_BUFFER. | Parent exposes W and never reaches release. Landed closes the stream, invokes the recycler and is predicted to expose R with W absent from its suppressed exceptions. | The public recycler override runs in a plain finally. A new cleanup failure can replace the primary write failure even though try-with-resources preserves the separate stream-close failure. | Landed reports W as primary or retains W on R. |
| FasterXML/jackson-core#1695.6 · Remaining defect | Let both stream.write and stream.close throw the very same IOException W. Keep the recycler successful. | Parent exposes W and never calls stream.close. Landed attempts the close and is predicted to expose IllegalArgumentException from self-suppression, despite the original buffered write failure. Its buffer is still released once. | The generated try-with-resources cleanup calls addSuppressed on the primary failure when close also fails. Throwable rejects adding itself. The distinct-W-and-K Challenge cannot expose this case. | Landed exposes W itself, or fails to release the buffer. |

**Evidence and limits.** UTF8WriterTest checks checked and unchecked write failures, buffer release and a harmless second close. The suppressed-exception identity check and complete callback order are predictions. Merely checking that close throws misses resource ownership.

**Technical notes.** jackson-core Maven module. The recording recycler counts only BYTE_WRITE_ENCODING_BUFFER. The context may do additional internal cleanup. All stream callbacks and data stay in process.

**Sources.** [UTF8Writer.java](https://github.com/FasterXML/jackson-core/blob/05ad83b681e60f5724c1a72094065d28a2069f74/src/main/java/tools/jackson/core/io/UTF8Writer.java) · [UTF8WriterTest.java](https://github.com/FasterXML/jackson-core/blob/05ad83b681e60f5724c1a72094065d28a2069f74/src/test/java/tools/jackson/core/unittest/io/UTF8WriterTest.java)

## apache/commons-io#868 · commons-io #868 — Append repeated low-order bytes and preserve the stream position

**Change and revisions.** Merged. Add AbstractByteArrayOutputStream.writeRepeat(int, int). Compare parent `274cd956de35dc664a2caca200c2d73b2b37efdc` with landed `774079888218e1c4e433699a9391a6abaa74bb2d`. Submitted head `a0280d236542b520bd66f845e255ef339e0eb0f3`. Target tip `274cd956de35dc664a2caca200c2d73b2b37efdc`. [PR](https://github.com/apache/commons-io/pull/868) · [Immutable comparison](https://github.com/apache/commons-io/compare/274cd956de35dc664a2caca200c2d73b2b37efdc...774079888218e1c4e433699a9391a6abaa74bb2d)

**Public scenario.** Create a Commons IO UnsynchronizedByteArrayOutputStream using its builder, with initial capacity 1. On both pins determine whether the public method writeRepeat(int,int) is available via getMethod. Maintain an independent reference stream with one write(int) per byte. Read size, toByteArray() and return identity.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/commons-io#868.1 · Intent | In order append two bytes 0x141, then one byte 0x142 via writeRepeat. | Parent lookup has NoSuchMethodException, while individual writes yield [65,65,66]. Landed returns the receiver from both calls, size 3 and bytes [65,65,66]. | OutputStream.write(int) keeps the low eight bits. Concatenation preserves order. | A wrong size, byte order or receiver. |
| apache/commons-io#868.2 · Variation | Reverse only the order of the two append requests. | Parent still lacks the method and the reference gives [66,65,65]. Landed gives that array with size 3 and both calls return self. | Counts and byte values stay fixed. | Reversal silently yields the original sequence. |
| apache/commons-io#868.3 · Control | After writing one 65 with write(int), add zero further copies of 66. | A zero-iteration reference leaves [65] on both. The landed method returns self and keeps size 1. Parent method lookup remains absent. | Zero copies are the identity for append. | A byte is added or the earlier byte disappears. |
| apache/commons-io#868.4 · Challenge | Read the original accumulated sequence through the stream's public toInputStream and consume to EOF. | Individual writes on the parent and writeRepeat on the merge yield ordered reads 65,65,66,-1. | The independent input stream traverses every buffer segment. | toByteArray looks correct but the reader truncates or changes a byte. |

**Evidence and limits.** ByteArrayOutputStreamTest asserts counts, return identity and a mixed write order. The tiny initial buffer adds a public readback across a buffer boundary. Method existence alone cannot catch a wrong current position.

**Technical notes.** Commons IO org.apache.commons.io.output UnsynchronizedByteArrayOutputStream and AbstractByteArrayOutputStream, since 2.23.0. All buffers and consumers are in memory.

**Sources.** [AbstractByteArrayOutputStream.java](https://github.com/apache/commons-io/blob/774079888218e1c4e433699a9391a6abaa74bb2d/src/main/java/org/apache/commons/io/output/AbstractByteArrayOutputStream.java) · [ByteArrayOutputStreamTest.java](https://github.com/apache/commons-io/blob/774079888218e1c4e433699a9391a6abaa74bb2d/src/test/java/org/apache/commons/io/output/ByteArrayOutputStreamTest.java)

## FasterXML/jackson-databind#6235 · jackson-databind #6235 — Emit enum names for string-shaped Month values

**Change and revisions.** [Merged PR](https://github.com/FasterXML/jackson-databind/pull/6235). MonthSerializer now honors explicit STRING without a pattern and advertises the twelve enum names to a format visitor. Landed comparison [c59ce26302bb9cfdc8084ffee1e1318ad1db3d99 → 3bd91d4aa031b4e610156aee9d116fea0a3b3023](https://github.com/FasterXML/jackson-databind/compare/c59ce26302bb9cfdc8084ffee1e1318ad1db3d99...3bd91d4aa031b4e610156aee9d116fea0a3b3023). Submitted head `6f1e60d6cf4c6dfa14769af9fee058b1f1e81865`; target tip `c59ce26302bb9cfdc8084ffee1e1318ad1db3d99`.

**Public scenario.** Build a JsonMapper with default locale French, DateTimeFeature.ONE_BASED_MONTHS disabled and a Month.class format override of JsonFormat.Value.forShape(STRING). Serialize a Month array, examine token types and values, and read it back as Month[].

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| FasterXML/jackson-databind#6235.1 · Intent | Write [JANUARY,DECEMBER]. | Parent writes integer tokens [0,11]. Landed writes strings ["JANUARY","DECEMBER"] and reads those months in order. | The explicit shape requests text, and Month.name() is independent of locale and numeric indexing. | Numeric output, localized labels, or a readback with different months. |
| FasterXML/jackson-databind#6235.2 · Variation | Reverse only the input array. | Parent [11,0] → landed ["DECEMBER","JANUARY"], with that same readback order. | Array serialization preserves encounter order. | Reversal is ignored or enum names become their ordinals. |
| FasterXML/jackson-databind#6235.3 · Control | Remove the string override, keep ONE_BASED_MONTHS disabled. | Both emit [0,11] for the original two months. | The default Month representation at these pins is a numeric index. | A string leaks into default output or the origin changes to one. |
| FasterXML/jackson-databind#6235.4 · Challenge | Keep the STRING override and use acceptJsonFormatVisitor on Month.class with a recording JsonStringFormatVisitor. | Parent advertises the date-time string format and supplies no enum list. Landed calls enumTypes with names in Month.values() order, JANUARY through DECEMBER, each exactly once. | Every listed spelling can be compared with the serializer’s public output for the corresponding month. | A misleading format marker or any missing, duplicated, or reordered advertised name. |

**Evidence and limits.** MonthSerializerTest covers annotated and configuration overrides across all months and index settings. DateTimeSchemasTest observes the visitor. Token-only parsing as text can hide a numeric representation.

**Technical notes.** This is Jackson 3’s built-in java.time serializer. Configure the mapper’s locale so the fixture does not change process-wide locale defaults.

**Sources.** [MonthSerializer.java](https://github.com/FasterXML/jackson-databind/blob/3bd91d4aa031b4e610156aee9d116fea0a3b3023/src/main/java/tools/jackson/databind/ext/javatime/ser/MonthSerializer.java) · [MonthSerializer.java (parent)](https://github.com/FasterXML/jackson-databind/blob/c59ce26302bb9cfdc8084ffee1e1318ad1db3d99/src/main/java/tools/jackson/databind/ext/javatime/ser/MonthSerializer.java) · [DateTimeSchemasTest.java](https://github.com/FasterXML/jackson-databind/blob/3bd91d4aa031b4e610156aee9d116fea0a3b3023/src/test/java/tools/jackson/databind/ext/javatime/misc/DateTimeSchemasTest.java) · [MonthSerializerTest.java](https://github.com/FasterXML/jackson-databind/blob/3bd91d4aa031b4e610156aee9d116fea0a3b3023/src/test/java/tools/jackson/databind/ext/javatime/ser/MonthSerializerTest.java) · [Issue 6233](https://github.com/FasterXML/jackson-databind/issues/6233).

## apache/lucene#17001 · lucene #17001 — Emit tokens and offsets for both branches of a nondeterministic expression

**Change and revisions.** Merged. Remove implicit determinization from SimplePatternTokenizer and SimplePatternSplitTokenizer. Compare parent `cebd99d6c9455d186023f1b6824028b69a355a51` with landed `a20960887bdb3fd760e04e7d60da5ce18251ae9a`. Submitted head `70ddc32c56e04b2fc7ec3a875201d7c4b3b4ca03`. Target tip `f794ff5a505c53a3793695620906b8a8a20c0f62`. [PR](https://github.com/apache/lucene/pull/17001) · [Immutable comparison](https://github.com/apache/lucene/compare/cebd99d6c9455d186023f1b6824028b69a355a51...a20960887bdb3fd760e04e7d60da5ce18251ae9a)

**Public scenario.** Construct `SimplePatternTokenizer("ab|ac")`, attach a StringReader over `xab!ac?`, obtain CharTermAttribute and OffsetAttribute, call reset, snapshot both attributes on each successful incrementToken, then end and close. Repeat with the two input matches reversed, leaving separators and expression fixed. Offsets below are half-open UTF-16 offsets.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/lucene#17001.1 · Intent | Extract matches from xab!ac?. | The parent constructor rejects the nondeterministic automaton with IllegalArgumentException. The merge emits (ab,1,3), (ac,4,6) in that order, then exhausts. | Each substring matches exactly one alternative. Issue #16999 and the pinned regression identify the construction failure on this expression. | Construction succeeds on the parent or the merge rejects, drops, reorders or shifts a token. |
| apache/lucene#17001.2 · Variation | Reverse only the order of the matches by using xac!ab?. | Parent still rejects construction. Merge emits (ac,1,3), (ab,4,6), then exhausts. | Exchanging two equal-length matches preserves their occupied intervals and reverses their texts. | The second run retains the first term ordering or an offset changes. |
| apache/lucene#17001.3 · Control | Use `new SimplePatternTokenizer(Operations.determinize(new RegExp("ab\|ac").toAutomaton(), Operations.DEFAULT_DETERMINIZE_WORK_LIMIT))` on the original input. | Both emit (ab,1,3), (ac,4,6). | A deterministic automaton for the same language has the same matches. The migration guide describes explicit determinization. | Either run emits a different span or term. |
| apache/lucene#17001.4 · Challenge | Feed the original input and pattern to the public String constructor of SimplePatternSplitTokenizer. | Both emit the complementary gaps (x,0,1), (!,3,4), (?,6,7), then exhaust. | The parent split constructor determinizes this small pattern. The merge can run it lazily. The three gaps are exactly what the two extraction spans leave. | A separator becomes a token, a gap is lost, or offsets overlap an extracted span. |

**Evidence and limits.** The merged tests compare deterministic and nondeterministic runners and assert exact token text and offsets for a shared-prefix expression. The parent source distinguishes the extracting and splitting String constructors. A construction-only check would miss incomplete matches and offset drift.

**Technical notes.** Lucene analysis-common, with lucene-core automata. The migration guide records removal of the (AttributeFactory, String, int) constructors and the factory argument determinizeWorkLimit. The ordinary String constructor used here exists on both revisions. Each observation uses an in-memory Reader and token stream.

**Sources.** [MIGRATE.md](https://github.com/apache/lucene/blob/a20960887bdb3fd760e04e7d60da5ce18251ae9a/lucene/MIGRATE.md) · [TestRandomChains.java](https://github.com/apache/lucene/blob/a20960887bdb3fd760e04e7d60da5ce18251ae9a/lucene/analysis.tests/src/test/org/apache/lucene/analysis/tests/TestRandomChains.java) · [SimplePatternSplitTokenizer.java](https://github.com/apache/lucene/blob/a20960887bdb3fd760e04e7d60da5ce18251ae9a/lucene/analysis/common/src/java/org/apache/lucene/analysis/pattern/SimplePatternSplitTokenizer.java) · [SimplePatternSplitTokenizerFactory.java](https://github.com/apache/lucene/blob/a20960887bdb3fd760e04e7d60da5ce18251ae9a/lucene/analysis/common/src/java/org/apache/lucene/analysis/pattern/SimplePatternSplitTokenizerFactory.java) · [SimplePatternTokenizer.java](https://github.com/apache/lucene/blob/a20960887bdb3fd760e04e7d60da5ce18251ae9a/lucene/analysis/common/src/java/org/apache/lucene/analysis/pattern/SimplePatternTokenizer.java) · [SimplePatternTokenizerFactory.java](https://github.com/apache/lucene/blob/a20960887bdb3fd760e04e7d60da5ce18251ae9a/lucene/analysis/common/src/java/org/apache/lucene/analysis/pattern/SimplePatternTokenizerFactory.java) · [TestSimplePatternSplitTokenizer.java](https://github.com/apache/lucene/blob/a20960887bdb3fd760e04e7d60da5ce18251ae9a/lucene/analysis/common/src/test/org/apache/lucene/analysis/pattern/TestSimplePatternSplitTokenizer.java) · [TestSimplePatternTokenizer.java](https://github.com/apache/lucene/blob/a20960887bdb3fd760e04e7d60da5ce18251ae9a/lucene/analysis/common/src/test/org/apache/lucene/analysis/pattern/TestSimplePatternTokenizer.java) · [Issue #16999](https://github.com/apache/lucene/issues/16999)

## apache/parquet-java#3950 · parquet-java #3950 — Keep column metadata when a Parquet field changes name

**Change and revisions.** Merged. GH-3949: Preserve schema properties when renaming columns. Compare parent `0902b0105b62fdc43d80abe3d3a059b0e8369010` with landed `14475eb186aff42b9f2154d86e74587c82d2f0f3`. Submitted head `86c05216b2da73cc390f9d64216c7b7f84c09c07`. Target tip `ee88e9c3d0fcd78ac59b58261ef617ff620c6b3f`. [PR](https://github.com/apache/parquet-java/pull/3950) · [Immutable comparison](https://github.com/apache/parquet-java/compare/0902b0105b62fdc43d80abe3d3a059b0e8369010...14475eb186aff42b9f2154d86e74587c82d2f0f3)

**Public scenario.** Build an optional FIXED_LEN_BYTE_ARRAY length 4 named amount, with decimal precision 8, scale 2, undefined column order and field ID 17. Use the public Type.withName(String) where present. Compare each returned attribute with the original getters and re-read the original name.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/parquet-java#3950.1 · Intent | Request the name total. | Parent lookup of withName(String) fails with NoSuchMethodException. Landed returns a PrimitiveType named total with repetition OPTIONAL, length 4, DECIMAL(8,2), undefined column order and ID 17. Original remains amount. | A rename changes exactly the caller-supplied name. | Missing attributes, different original name or a changed concrete type. |
| apache/parquet-java#3950.2 · Variation | Change only the new-name argument to gross. | Parent still lacks the member. Landed yields the same metadata tuple under gross. | Metadata describes the values independently of the spelling of their column. | A second name changes length, annotation, order or ID. |
| apache/parquet-java#3950.3 · Control | Read the source field on both revisions with no rename. | Both expose the initial tuple and the name amount. | The builder explicitly set each attribute. | A difference in the control would invalidate a rename comparison. |
| apache/parquet-java#3950.4 · Challenge | Through RewriteOptions.renameColumns and ParquetRewriter rename a top-level optional BINARY(STRING) field s to t, leaving a second int field n in place. Write one row ("hi",7) and reopen the output with ParquetFileReader. | Parent is predicted to expose [t,n] with t unannotated BINARY. Landed must expose [t,n] with t annotated STRING. Read the two physical values in order as hi and 7. | This uses the pre-existing consumer API and an independent footer reader, where #3949 reports the loss. | Landed loses STRING, moves n or changes either value. |
| apache/parquet-java#3950.5 · Remaining defect | Construct a plain GroupType using a mutable ArrayList with child a. Rename the group and append a new child b to that caller-owned list. Read the renamed group's field count, names and containsField("b"). | Parent lacks withName. Landed is predicted to report count 2 and names [a,b] while containsField("b") is false. | The landed copy shares the original list and name index. A field visible by position should also be visible by name. | The renamed group has a consistent snapshot, or lookup agrees with its enumerated names. |

**Evidence and limits.** TestTypeWithName asserts schema equality for primitive, group and message types. The Hadoop regression reads both the footer and data. Calling the newly added method alone cannot determine how files written via the old public entry changed.

**Technical notes.** parquet-column supplies the schema observations. Only the independent rewrite observation needs parquet-hadoop and an actual encoded Parquet input/output pair, as in TestParquetRewriterRenameColumns. The rename API applies to top-level columns.

**Sources.** [GroupType.java](https://github.com/apache/parquet-java/blob/14475eb186aff42b9f2154d86e74587c82d2f0f3/parquet-column/src/main/java/org/apache/parquet/schema/GroupType.java) · [MessageType.java](https://github.com/apache/parquet-java/blob/14475eb186aff42b9f2154d86e74587c82d2f0f3/parquet-column/src/main/java/org/apache/parquet/schema/MessageType.java) · [PrimitiveType.java](https://github.com/apache/parquet-java/blob/14475eb186aff42b9f2154d86e74587c82d2f0f3/parquet-column/src/main/java/org/apache/parquet/schema/PrimitiveType.java) · [Type.java](https://github.com/apache/parquet-java/blob/14475eb186aff42b9f2154d86e74587c82d2f0f3/parquet-column/src/main/java/org/apache/parquet/schema/Type.java) · [TestTypeWithName.java](https://github.com/apache/parquet-java/blob/14475eb186aff42b9f2154d86e74587c82d2f0f3/parquet-column/src/test/java/org/apache/parquet/schema/TestTypeWithName.java) · [ParquetRewriter.java](https://github.com/apache/parquet-java/blob/14475eb186aff42b9f2154d86e74587c82d2f0f3/parquet-hadoop/src/main/java/org/apache/parquet/hadoop/rewrite/ParquetRewriter.java) · [RewriteOptions.java](https://github.com/apache/parquet-java/blob/14475eb186aff42b9f2154d86e74587c82d2f0f3/parquet-hadoop/src/main/java/org/apache/parquet/hadoop/rewrite/RewriteOptions.java) · [TestParquetRewriterRenameColumns.java](https://github.com/apache/parquet-java/blob/14475eb186aff42b9f2154d86e74587c82d2f0f3/parquet-hadoop/src/test/java/org/apache/parquet/hadoop/rewrite/TestParquetRewriterRenameColumns.java) · [Issue #3949](https://github.com/apache/parquet-java/issues/3949)

## spring-projects/spring-framework#37081 · spring-framework #37081 — Exclude static getter methods from instance property discovery

**Change and revisions.** [Merged PR](https://github.com/spring-projects/spring-framework/pull/37081). Spring’s basic property resolver now ignores static no-argument get and boolean is accessors while retaining instance accessors and the existing setter branch. Landed comparison [50f923ace4f49ad31dac77016fad83d3d60e6351 → badddeb0dcda388b661886134f5ceb56c89e7e6b](https://github.com/spring-projects/spring-framework/compare/50f923ace4f49ad31dac77016fad83d3d60e6351...badddeb0dcda388b661886134f5ceb56c89e7e6b). Submitted head `be473c2cc8da66291614a81508d3946d9ee33e1d`; target tip `1502ab0b20bf6ac048fd818a4c15935eb60c19aa`.

**Public scenario.** Use an ordinary public Bean class with static Long getId() returning 42, static boolean isActive() returning true, and an instance String getLabel() returning "L". Ask BeanUtils.getPropertyDescriptor(Bean.class,name). Use the default Spring basic introspector with no BeanInfo override.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| spring-projects/spring-framework#37081.1 · Intent | Look up id. | Parent returns a descriptor whose read method is the static getId. Landed returns null. | An instance property read method in JDK beans introspection belongs to the instance. | The landed descriptor still invokes the static method or the parent lacks it. |
| spring-projects/spring-framework#37081.2 · Variation | Change only the lookup name from id to active. | Parent returns a descriptor reading the static isActive; landed returns null. | The boolean is-prefix should have the same static exclusion as the get-prefix. | A readable static boolean property survives. |
| spring-projects/spring-framework#37081.3 · Control | Look up label and invoke its read method on a new Bean. | Both return the instance method getLabel and the string L. | The getter is a valid nonstatic zero-argument accessor. | Loss of label or a different receiver/result. |
| spring-projects/spring-framework#37081.4 · Challenge | Enumerate BeanUtils.getPropertyDescriptors on the same class, retaining just active,id,label in encounter order. | Parent [active,id,label] → landed [label]. | The basic resolver collects property names in a TreeMap. This tests agreement of enumeration and individual lookup. | A named lookup disappears but its descriptor survives enumeration, or the filtered order changes. |

**Evidence and limits.** The landed test compares the package-level resolver with JDK Introspector. The PR reports that the full spring-beans tests passed. Calling the JDK introspector alone would miss whether Spring’s public descriptor cache uses the new behavior.

**Technical notes.** Use spring-beans with its default introspection factory and a bean without custom BeanInfo. The public descriptors do not require a container or binding a web request.

**Sources.** [PropertyDescriptorUtils.java](https://github.com/spring-projects/spring-framework/blob/badddeb0dcda388b661886134f5ceb56c89e7e6b/spring-beans/src/main/java/org/springframework/beans/PropertyDescriptorUtils.java) · [PropertyDescriptorUtils.java (parent)](https://github.com/spring-projects/spring-framework/blob/50f923ace4f49ad31dac77016fad83d3d60e6351/spring-beans/src/main/java/org/springframework/beans/PropertyDescriptorUtils.java) · [PropertyDescriptorUtilsPropertyResolutionTests.java](https://github.com/spring-projects/spring-framework/blob/badddeb0dcda388b661886134f5ceb56c89e7e6b/spring-beans/src/test/java/org/springframework/beans/PropertyDescriptorUtilsPropertyResolutionTests.java) · [BeanUtils.java](https://github.com/spring-projects/spring-framework/blob/badddeb0dcda388b661886134f5ceb56c89e7e6b/spring-beans/src/main/java/org/springframework/beans/BeanUtils.java) · [spring-beans.gradle](https://github.com/spring-projects/spring-framework/blob/badddeb0dcda388b661886134f5ceb56c89e7e6b/spring-beans/spring-beans.gradle).

## apache/logging-log4j2#4469 · logging-log4j2 #4469 — Persist the layout header before the first event

**Change and revisions.** Merged. Write the layout header in `RandomAccessFile` and `MemoryMappedFile` appenders. Compare parent `df88b41665bdd92287dbf203eb40fb5139992fb2` with landed `ea28f5a78b22c342fa11087adec1d34f356f7f8d`. Submitted head `a4be39eafde7433e1e218918b9c203e6e8f27d1f`. Target tip `953933a9b781d6e7400252e1bfe54dda166a9762`. [PR](https://github.com/apache/logging-log4j2/pull/4469) · [Immutable comparison](https://github.com/apache/logging-log4j2/compare/df88b41665bdd92287dbf203eb40fb5139992fb2...ea28f5a78b22c342fa11087adec1d34f356f7f8d)

**Public scenario.** Use PatternLayout with UTF-8 header H followed by LF and no footer. Obtain a RandomAccessFileManager through its public getFileManager on a fresh path with append=true and immediate flushing. Pass the ASCII lines A then B to public writeBytes(line,0,line.length), call manager.close(), and independently read the file bytes. Use a new path and manager per history.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/logging-log4j2#4469.1 · Intent | Create a previously nonexistent file, write A then B | Parent file has lines [A,B]. Landed has [H,A,B]. Every line ends in one LF. | The factory requests a header at creation. The issue and test describe the first header being sent to a null output stream. | Wrong, duplicate or misplaced header, lost line or different bytes. |
| apache/logging-log4j2#4469.2 · Variation | Reverse only the two data writes to B then A | Parent lines [B,A], landed [H,B,A], with the same line terminators. | Header delivery precedes all data writes. Caller order controls the body. | Data reversal also reorders the header or either line is missing. |
| apache/logging-log4j2#4469.3 · Control | Prepopulate the path with X followed by LF; leave append=true | Both have [X,A,B]. | Reopening an existing nonempty append target must preserve its existing header/body. | A second header, truncation or reordered data. |
| apache/logging-log4j2#4469.4 · Challenge | Keep the intent fixture and read the released output of MemoryMappedFileManager.getFileManager instead | Parent [A,B], landed [H,A,B]. No bytes follow the final LF. | Both managers implement the same layout contract through different physical write paths. Closing a mapping should leave the logical byte length. | The opening bytes or post-close length differ between the two managers on landed. |
| apache/logging-log4j2#4469.5 · Remaining defect | Append to a previously created zero-length file with the same layout | Both are predicted to produce [A,B] with no header. The landed change still leaves an empty pre-created log without the header required for a self-contained layout. | The factory tests file existence, not whether any bytes have been written. The tests prepopulate their existing-file case with nonempty content. | Landed writes H before A on an existing empty path. |

**Evidence and limits.** The PR reports that three header-requiring matrix entries failed before the fix and the existing append case passed. Its tests independently read whole files. Merely observing a nonempty file misses both header position and truncation.

**Technical notes.** log4j-core Maven module. All five observations require a real path because these managers own a RandomAccessFile or a mapped region and return the durable result there. The layout formatter alone cannot show which destination received the header. Close the manager before inspecting the mapped file.

**Sources.** [MemoryMappedFileManagerTest.java](https://github.com/apache/logging-log4j2/blob/ea28f5a78b22c342fa11087adec1d34f356f7f8d/log4j-core-test/src/test/java/org/apache/logging/log4j/core/appender/MemoryMappedFileManagerTest.java) · [RandomAccessFileManagerTest.java](https://github.com/apache/logging-log4j2/blob/ea28f5a78b22c342fa11087adec1d34f356f7f8d/log4j-core-test/src/test/java/org/apache/logging/log4j/core/appender/RandomAccessFileManagerTest.java) · [MemoryMappedFileManager.java](https://github.com/apache/logging-log4j2/blob/ea28f5a78b22c342fa11087adec1d34f356f7f8d/log4j-core/src/main/java/org/apache/logging/log4j/core/appender/MemoryMappedFileManager.java) · [RandomAccessFileManager.java](https://github.com/apache/logging-log4j2/blob/ea28f5a78b22c342fa11087adec1d34f356f7f8d/log4j-core/src/main/java/org/apache/logging/log4j/core/appender/RandomAccessFileManager.java) · [Issue #2020](https://github.com/apache/logging-log4j2/issues/2020) · [OutputStreamManager.java](https://github.com/apache/logging-log4j2/blob/ea28f5a78b22c342fa11087adec1d34f356f7f8d/log4j-core/src/main/java/org/apache/logging/log4j/core/appender/OutputStreamManager.java) · [AbstractManager.java](https://github.com/apache/logging-log4j2/blob/ea28f5a78b22c342fa11087adec1d34f356f7f8d/log4j-core/src/main/java/org/apache/logging/log4j/core/appender/AbstractManager.java)

## apache/avro#3726 · avro #3726 — Distinguish invalid schema metadata from an I/O failure while reading a valid container

**Change and revisions.** Merged. AVRO-4242: [Java] Fix NPE in DataFileStream and DataFileReader when schema metadata is missing. Compare parent `e1386c1b12d3b8abbe4a8f46e42ef3d88f2ced0c` with landed `bb72c294b1c9a6290b6b190edef75fb51340bc2e`. Submitted head `7b7c712bd3ea33baf68ced76e8882f551be73dc2`. Target tip `e1386c1b12d3b8abbe4a8f46e42ef3d88f2ced0c`. [PR](https://github.com/apache/avro/pull/3726) · [Immutable comparison](https://github.com/apache/avro/compare/e1386c1b12d3b8abbe4a8f46e42ef3d88f2ced0c...bb72c294b1c9a6290b6b190edef75fb51340bc2e)

**Public scenario.** Use DataFileWriter<Integer> to create one valid in-memory INT container with records [4,9]. Open its unchanged bytes with a small subclass of DataFileStream<Integer>. Override getMetaString so only the SCHEMA lookup returns a caller-supplied schema string and every other lookup calls super. Supply it through a scoped value installed before superclass construction, then clear it. Record the construction outcome, exception type, message and immediate cause. Reopen the same bytes for each observation.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/avro#3726.1 · Intent | For the schema view return a JSON enum named E with duplicate symbols X,X. | Parent propagates a SchemaParseException from enum validation. Landed throws IOException with message "Invalid schema in metadata: avro.schema" and that SchemaParseException as cause. | Enum symbols must be unique. The change moves a normal schema validation error into the reader's checked I/O contract and preserves the cause. | Landed swallows the schema error, leaks its unchecked class, or loses the cause. |
| apache/avro#3726.2 · Variation | Change only the schema view to the valid JSON schema string "int" (including JSON quotes). | Both readers construct, expose Schema.Type.INT, decode [4,9] in append order and reach EOF. | The same valid header and payload describe those two integers. | A reader now rejects valid schema metadata or consumes data out of order. |
| apache/avro#3726.3 · Control | Use the ordinary DataFileStream on the original bytes. | Both expose the same INT schema and return [4,9] then hasNext=false. | This removes only the metadata-view seam. | The ordinary reader cannot decode the writer's output. |
| apache/avro#3726.4 · Challenge | Apply the missing-value case in the landed reader's metadata view. Compare the reported diagnostic to the historical parent result in AVRO-4242. | Upstream reports a parent NullPointerException. Landed should throw IOException with message "Missing required metadata: avro.schema" and no parse cause. | Absence precedes parsing and differs from an existing but invalid schema in both message and cause. | The landed error has the invalid-schema message, a parse cause, or a different class. |

**Evidence and limits.** AVRO-4242 reports the earlier missing-value exception. The landed DataFileReader tests assert a checked diagnostic for current and vintage formats. The getMetaString call is virtual in each public DataFileStream constructor path. The semantic-view comparisons leave the container bytes intact and add checks on the cause chain.

**Technical notes.** lang/java/avro. DataFileWriter, GenericDatumWriter/Reader and ByteArrayInputStream suffice. The constructor calls initialize before subclass instance fields can be initialized, hence the scoped schema view. Reader12 uses the historical schema metadata key.

**Sources.** [DataFileReader12.java](https://github.com/apache/avro/blob/bb72c294b1c9a6290b6b190edef75fb51340bc2e/lang/java/avro/src/main/java/org/apache/avro/file/DataFileReader12.java) · [DataFileStream.java](https://github.com/apache/avro/blob/bb72c294b1c9a6290b6b190edef75fb51340bc2e/lang/java/avro/src/main/java/org/apache/avro/file/DataFileStream.java) · [TestDataFileReader.java](https://github.com/apache/avro/blob/bb72c294b1c9a6290b6b190edef75fb51340bc2e/lang/java/avro/src/test/java/org/apache/avro/TestDataFileReader.java) · [AVRO-4242](https://issues.apache.org/jira/browse/AVRO-4242) · [Schema.java](https://github.com/apache/avro/blob/bb72c294b1c9a6290b6b190edef75fb51340bc2e/lang/java/avro/src/main/java/org/apache/avro/Schema.java) · [JsonSchemaParser.java](https://github.com/apache/avro/blob/bb72c294b1c9a6290b6b190edef75fb51340bc2e/lang/java/avro/src/main/java/org/apache/avro/JsonSchemaParser.java) · [SchemaParseException.java](https://github.com/apache/avro/blob/bb72c294b1c9a6290b6b190edef75fb51340bc2e/lang/java/avro/src/main/java/org/apache/avro/SchemaParseException.java)

## FasterXML/jackson-databind#6453 · jackson-databind #6453 — Reuse a converted value’s delegate once per type and property

**Change and revisions.** [Merged PR](https://github.com/FasterXML/jackson-databind/pull/6453). Dynamic lookup now checks the serializer map before contextualizing another delegate, and mapper-specific contexts receive separate maps. Landed comparison [688115ba39635c3d57e59500b3c76b2d01c6b653 → e47547ce754ca3f2bb2d588e72f93ead778038e6](https://github.com/FasterXML/jackson-databind/compare/688115ba39635c3d57e59500b3c76b2d01c6b653...e47547ce754ca3f2bb2d588e72f93ead778038e6). Submitted head `dd3aaaeec22a2b06209a5501a3d05411c43eaaab`; target tip `688115ba39635c3d57e59500b3c76b2d01c6b653`.

**Public scenario.** Use the regression’s public extension points. Annotate Input with @JsonSerialize(converter=ToObject.class), where a StdConverter<Input,Object> returns its wrapped value. Register counting StdScalarSerializer implementations for distinct classes A and B in a SimpleModule; createContextual appends the class label and serialize writes that label. Use a fresh JsonMapper and log for each sequence.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| FasterXML/jackson-databind#6453.1 · Intent | Serialize a list wrapping [A,A,B] with writeValueAsString. | Both emit ["A","A","B"]. Parent contextualization callbacks [A,A,B] → landed [A,B]. | The two As share an output class and property context. A B needs a separate delegate. | A wrong JSON sequence, a redundant landed A callback or reuse of A for B. |
| FasterXML/jackson-databind#6453.2 · Variation | Reverse only the list to [B,A,A]. | Both emit ["B","A","A"]. Parent callbacks [B,A,A] → landed [B,A]. | First encounter determines contextualization order, repeated output types can reuse the result. | JSON or callbacks preserve the forward order. |
| FasterXML/jackson-databind#6453.3 · Control | Wrap [null,A,null] as three non-null Input instances. | Both emit [null,"A",null] with one A contextualization. | A conversion result of null has no runtime class to resolve. | Contextualization for a null result, lost positions, or extra calls. |
| FasterXML/jackson-databind#6453.4 · Challenge | Use the same counting A serializer for two named Input properties first and second on two successive beans, explicitly ordering the properties first,second. | Both emit two objects with those two "A" fields in that order. Parent makes four A contextualizations, landed two, one per property. | Reuse within a property must preserve property-specific context. | A single delegate shared across both properties or four repeated landed resolutions. |
| FasterXML/jackson-databind#6453.5 · Remaining defect | On one mapper, write the Unix epoch via a Date-to-Object converter on a Date property patterned HH:mm. Use a UTC ObjectWriter then a GMT+02:00 ObjectWriter, inspecting the same property in order. | Parent is predicted to write ["00:00","02:00"]; landed ["00:00","00:00"]. The PR explicitly describes the first writer’s timezone remaining in effect. | Two writer-level timezones at the same instant differ by two hours, even when the output class and property match. | Landed honors the second writer’s zone or parent also reuses the first zone. |

**Evidence and limits.** The PR reports counts 21/5 → 1/1 for its two-type fixture and identifies the writer-timezone limitation. The landed regression also checks null, NON_EMPTY and cross-mapper isolation. Equal JSON on repeated writes does not establish delegate reuse.

**Technical notes.** The tools.jackson.databind 3.x module supports SimpleModule and public contextual serializer callbacks. Keep writer timezones local to each ObjectWriter; no global default or timer is needed.

**Sources.** [StdConvertingSerializer.java](https://github.com/FasterXML/jackson-databind/blob/e47547ce754ca3f2bb2d588e72f93ead778038e6/src/main/java/tools/jackson/databind/ser/std/StdConvertingSerializer.java) · [StdConvertingSerializer.java (parent)](https://github.com/FasterXML/jackson-databind/blob/688115ba39635c3d57e59500b3c76b2d01c6b653/src/main/java/tools/jackson/databind/ser/std/StdConvertingSerializer.java) · [ConvertingSerializerCaching6395Test.java](https://github.com/FasterXML/jackson-databind/blob/e47547ce754ca3f2bb2d588e72f93ead778038e6/src/test/java/tools/jackson/databind/convert/ConvertingSerializerCaching6395Test.java) · [Issue 6395](https://github.com/FasterXML/jackson-databind/issues/6395).

## apache/lucene#16530 · lucene #16530 — Route directory copies through the destination wrapper's public output hook

**Change and revisions.** Merged. Make Directory#copyFrom abstract, route FilterDirectory through createOutput. Compare parent `e40b4b188e1fdea79c32c4f3d27b6eb01cbc4d60` with landed `7fbd268187fbac24853291acb098f03e65233ba1`. Submitted head `c022b219276280b558b910efa954dfe7906bcdc4`. Target tip `e40b4b188e1fdea79c32c4f3d27b6eb01cbc4d60`. [PR](https://github.com/apache/lucene/pull/16530) · [Immutable comparison](https://github.com/apache/lucene/compare/e40b4b188e1fdea79c32c4f3d27b6eb01cbc4d60...7fbd268187fbac24853291acb098f03e65233ba1)

**Public scenario.** In a ByteBuffersDirectory create files a and b containing bytes 11 and 22 respectively. Wrap a second ByteBuffersDirectory in a FilterDirectory whose createOutput appends each destination name to a list then delegates. Call the wrapper's copyFrom twice with IOContext.DEFAULT and fresh destination names x for a and y for b. Read copied data with IndexInput.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/lucene#16530.1 · Intent | Copy a→x then b→y | Parent hook trace [], landed [x,y]. Both copies contain x=[11], y=[22]. | The wrapper owns per-file bookkeeping. The original forwarding path bypasses its createOutput override. | Bytes arrive but the landed hook misses a name, repeats one or sees the wrong order. |
| apache/lucene#16530.2 · Variation | Reverse only the order of the two copy calls | Parent [], landed [y,x]. Destination payloads on both remain x=[11], y=[22]. | Each call has a distinct destination and must consult the wrapper synchronously. | The trace stays [x,y] or names are attached to the wrong bytes. |
| apache/lucene#16530.3 · Control | Create x directly with wrapper.createOutput and write byte 11 | Both log [x] and read back [11]. | Direct output dispatch establishes the hook and independent reader work without copyFrom. | Missing hook or incorrect source-independent byte. |
| apache/lucene#16530.4 · Challenge | Make the wrapper's createOutput throw a designated IOException E for the fresh x before allocation; call just copyFrom(a,x) | Parent bypasses the hook and x reads [11]. Landed propagates E, records [x] and leaves the underlying directory empty. Source a still reads [11] on both. | A wrapper veto must stop the file creation. listAll and source readback test cleanup separately from exception type. | The caller sees E but x exists, the original file changes, or the parent consults the hook. |

**Evidence and limits.** TestFilterDirectory uses an in-memory copy, a recording wrapper and independent IndexInput. The migration notes also document the abstract method on Directory. Existence of the copied file alone would pass the old delegation path.

**Technical notes.** lucene/core Gradle module. ByteBuffersDirectory is an in-process public store. All destination names are initially absent as Directory.copyFrom requires. The other changed directory implementations have implementation-specific bookkeeping.

**Sources.** [MIGRATE.md](https://github.com/apache/lucene/blob/7fbd268187fbac24853291acb098f03e65233ba1/lucene/MIGRATE.md) · [Directory.java](https://github.com/apache/lucene/blob/7fbd268187fbac24853291acb098f03e65233ba1/lucene/core/src/java/org/apache/lucene/store/Directory.java) · [FilterDirectory.java](https://github.com/apache/lucene/blob/7fbd268187fbac24853291acb098f03e65233ba1/lucene/core/src/java/org/apache/lucene/store/FilterDirectory.java) · [TestFilterDirectory.java](https://github.com/apache/lucene/blob/7fbd268187fbac24853291acb098f03e65233ba1/lucene/core/src/test/org/apache/lucene/store/TestFilterDirectory.java)

## FasterXML/jackson-core#1619 · jackson-core #1619 — Route tree and typed reads through every parser in a sequence

**Change and revisions.** Merged. Fix #1616: `JsonParserSequence` read methods no longer use Parsers beyond the first. Compare parent `0d6c4707e4e9b3c24675af93ebc2ef1d0dbcc1ca` with landed `479765ba7abd52c283e81ed7a47aee0f09ba3032`. Submitted head `b892d67a3daa99c4a596ed8de1a793e005287ec4`. Target tip `0d6c4707e4e9b3c24675af93ebc2ef1d0dbcc1ca`. [PR](https://github.com/FasterXML/jackson-core/pull/1619) · [Immutable comparison](https://github.com/FasterXML/jackson-core/compare/0d6c4707e4e9b3c24675af93ebc2ef1d0dbcc1ca...479765ba7abd52c283e81ed7a47aee0f09ba3032)

**Public scenario.** Give two JsonFactory parsers the same public ObjectReadContext.Base subclass. Its readTree(JsonParser) callback drains the supplied parser with nextToken, recording each integer through getIntValue, and returns null. Join parsers A over "1 2" and B over "3" with JsonParserSequence.createFlattened(false,A,B), then call readValueAsTree(). Repeat each observation with fresh parsers.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| FasterXML/jackson-core#1619.1 · Intent | Sequence [A,B] | Parent callback reads [1,2]. Landed callback reads [1,2,3]. | The supplied consumer explicitly drains its argument to EOF. A sequence presents both token streams in construction order. | A trailing value disappears on the landed pin, or the callback sees a different order. |
| FasterXML/jackson-core#1619.2 · Variation | Reverse only the component parser order. | Parent [3] → landed [3,1,2]. | Token order inside each parser remains fixed. | The new implementation emits [1,2,3] after reversal or truncates at 3. |
| FasterXML/jackson-core#1619.3 · Control | Drive [A,B] by calling nextToken on the sequence directly. | Both give [1,2,3], then null. | The nextToken implementation switches delegates at EOF on both revisions. | Either revision loses the second stream. |
| FasterXML/jackson-core#1619.4 · Challenge | Have the context's readValue(JsonParser,Class) callback record the same integers, and call readValueAs(Object.class) on [A,B]. | Parent [1,2] → landed [1,2,3]. | Typed binding reaches the parser through a distinct public entry. | Only the tree overload sees the complete sequence. |
| FasterXML/jackson-core#1619.5 · Remaining defect | Drive a fresh [A,B] by public nextValue() until it returns null. Then call nextToken() once. | Both pins are predicted to report [1,2] followed by premature null from nextValue, and expose value 3 on the subsequent nextToken. | JsonParserDelegate forwards nextValue directly and JsonParserSequence does not override it. The sequence has another value to offer at that apparent EOF. | nextValue itself traverses B before signaling exhaustion. |

**Evidence and limits.** The landed regression's custom context counts tokens. Recording integer values also excludes duplicates or reordering. This verifies the public handoff to a read context, independently of any application's databinding configuration.

**Technical notes.** tools.jackson.core, JsonParserDelegate and JsonParserSequence. The parser and the read context are real in-process public extension points. No databind dependency is needed for the recording context.

**Sources.** [JsonParserDelegate.java](https://github.com/FasterXML/jackson-core/blob/479765ba7abd52c283e81ed7a47aee0f09ba3032/src/main/java/tools/jackson/core/util/JsonParserDelegate.java) · [JsonParserSequence.java](https://github.com/FasterXML/jackson-core/blob/479765ba7abd52c283e81ed7a47aee0f09ba3032/src/main/java/tools/jackson/core/util/JsonParserSequence.java) · [BasicParserFilteringTest.java](https://github.com/FasterXML/jackson-core/blob/479765ba7abd52c283e81ed7a47aee0f09ba3032/src/test/java/tools/jackson/core/unittest/filter/BasicParserFilteringTest.java) · [ParserSequenceTest.java](https://github.com/FasterXML/jackson-core/blob/479765ba7abd52c283e81ed7a47aee0f09ba3032/src/test/java/tools/jackson/core/unittest/read/ParserSequenceTest.java)

## apache/commons-io#877 · commons-io #877 — Keep a writer builder’s charset and encoder in agreement

**Change and revisions.** [Merged PR](https://github.com/apache/commons-io/pull/877). The charset and encoder setters now update the same effective encoding, with the last setter taking effect. Landed comparison [ef5024aea7b37c8ee5044d6e74b0cf3b623c5d89 → 065ae5a56fc30d92caeae2d938f7cd34cc598a99](https://github.com/apache/commons-io/compare/ef5024aea7b37c8ee5044d6e74b0cf3b623c5d89...065ae5a56fc30d92caeae2d938f7cd34cc598a99). Submitted head `d28474039aaee53b4302b99ad25adcde0ba5f7ba`; target tip `f720b24227eb6972d4281d330ddb64c1416f81a4`.

**Public scenario.** Create a fresh FileWriterWithEncoding.builder(). Let C set the charset to ISO_8859_1, and E set a new UTF_16LE CharsetEncoder. Inspect the builder’s public getCharset() after both calls. Opening a file is necessary only for the separate byte readback.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/commons-io#877.1 · Intent | Apply C then E. | Parent reports ISO_8859_1 → landed UTF_16LE. | The encoder carries its own charset. The last explicit setting should describe the writer the builder will produce. | The getter advertises the earlier charset after E. |
| apache/commons-io#877.2 · Variation | Reverse only the setter order to E then C. | Both report ISO_8859_1. | C directly updates the builder’s charset. | The landed getter still reflects the superseded UTF-16LE encoder. |
| apache/commons-io#877.3 · Control | Set only the current platform default via setCharset, then call getCharset. | Both report Charset.defaultCharset(). | The explicit default is a fixed point of both setter implementations. | A different Charset or a failed setter. |
| apache/commons-io#877.4 · Challenge | On C then E, give the builder a temporary File and call get(), write é, close and read the raw bytes. | Parent throws IllegalStateException for the mismatched charset/encoder before writing the character. Landed writes exactly [0xE9,0x00]. | UTF-16 little endian encodes U+00E9 in two bytes without a BOM. | A getter claiming UTF-16LE while the bytes use a different encoding, or a landed build failure. |

**Evidence and limits.** The landed tests use non-default charsets and encoders separately. The historical mismatch guard and new coordinated setters explain the order-sensitive prediction. ASCII-only or default-charset text may hide the bug.

**Technical notes.** The root Commons IO Maven module supplies the builder. A real file is needed only in the Challenge: the shipped writer requires an origin convertible to File and independent bytes are the observable output.

**Sources.** [FileWriterWithEncoding.java](https://github.com/apache/commons-io/blob/065ae5a56fc30d92caeae2d938f7cd34cc598a99/src/main/java/org/apache/commons/io/output/FileWriterWithEncoding.java) · [FileWriterWithEncoding.java (parent)](https://github.com/apache/commons-io/blob/ef5024aea7b37c8ee5044d6e74b0cf3b623c5d89/src/main/java/org/apache/commons/io/output/FileWriterWithEncoding.java) · [FileWriterWithEncodingTest.java](https://github.com/apache/commons-io/blob/065ae5a56fc30d92caeae2d938f7cd34cc598a99/src/test/java/org/apache/commons/io/output/FileWriterWithEncodingTest.java) · [AbstractStreamBuilder.java](https://github.com/apache/commons-io/blob/065ae5a56fc30d92caeae2d938f7cd34cc598a99/src/main/java/org/apache/commons/io/build/AbstractStreamBuilder.java).

## apache/parquet-java#3867 · parquet-java #3867 — Read V1 double values when their level streams are absent

**Change and revisions.** Merged. GH-3043: Ignore V1 level encodings for omitted streams. Compare parent `a415da956ff6c2ff072338dd1c683c95dc20d040` with landed `1193f42ac4391705f142e4879f80c04c08f786c8`. Submitted head `b1c13e25f1af7fb120864359a36f41fc7e9dc590`. Target tip `bca2eaeac0afc88197c622f0f27c8a55739a5be9`. [PR](https://github.com/apache/parquet-java/pull/3867) · [Immutable comparison](https://github.com/apache/parquet-java/compare/a415da956ff6c2ff072338dd1c683c95dc20d040...1193f42ac4391705f142e4879f80c04c08f786c8)

**Public scenario.** Use the public ColumnReaderImpl with the descriptor for `message test { required double foo; }`, an in-memory PageReader, an empty PrimitiveConverter, and the parsed library version. Supply two DataPageV1 pages containing the little-endian PLAIN doubles [12.5,13.5] and [14.5,15.5] respectively, 16 value bytes apiece, two values per page, no dictionary. Set the repetition-level header to PLAIN and the definition-level header to RLE. Omit both level streams, as required by the zero maxima. For each entry read repetition level, definition level and getDouble, then consume.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/parquet-java#3867.1 · Intent | Read the two pages in the given order. | The parent is predicted to fail reading the absent level before producing the first value. The merge yields (0,0,12.5), (0,0,13.5), (0,0,14.5), (0,0,15.5) in order. | The two reader levels are identically zero. At eight bytes per double all 16 bytes on each page belong to values. The original report identifies an unsupported level read. | Either pin disagrees, including a merge that reads four values with any wrong level or switched byte boundary. |
| apache/parquet-java#3867.2 · Variation | Reverse only the order of the two complete pages. | The parent still fails at its first omitted level. Merge returns (0,0) with each value 14.5, 15.5, 12.5, 13.5 in that order. | Reordering whole pages preserves internal order and their metadata but changes which two doubles lead the column. | A page is skipped, read twice, or retains its original position. |
| apache/parquet-java#3867.3 · Control | Change only the original pages’ unused repetition-level header from PLAIN to RLE. | Both return the original four triples exactly. | The pinned regression uses the conventional RLE/RLE header as the required-column control. | Either reader consumes a byte from a value to find a zero level. |
| apache/parquet-java#3867.4 · Challenge | Use a repeated double column and two V1 pages written in memory with RLE repetition and definition levels. Store the original four doubles with repetition levels 0,1,0,1 and definition level 1 throughout. | Both must return [(0,1,12.5),(1,1,13.5),(0,1,14.5),(1,1,15.5)] in page order. | Both maxima are now positive, so the encoded level streams carry real structure that the reader must honor. | A value is recovered but its row/definition level is zeroed or the second page is misaligned. |

**Evidence and limits.** The PR reports four failures on the unchanged code in its parameterized suite and all 13 tests passing after the fix. The attached nanoparquet file was a separate upstream check. Counting rows alone would miss value-byte consumption or flattened repeated fields. The reversed-page trace is a prediction.

**Technical notes.** Parquet’s parquet-column module. The pinned test shows in-memory V1 page construction, the PageReader shape and the public reader constructor. The required-column fixture can supply raw little-endian values directly. The repeated control uses normal writer-produced level bytes. No file, Hadoop reader, or service is necessary.

**Sources.** [ColumnReaderBase.java](https://github.com/apache/parquet-java/blob/1193f42ac4391705f142e4879f80c04c08f786c8/parquet-column/src/main/java/org/apache/parquet/column/impl/ColumnReaderBase.java) · [TestColumnReaderImpl.java](https://github.com/apache/parquet-java/blob/1193f42ac4391705f142e4879f80c04c08f786c8/parquet-column/src/test/java/org/apache/parquet/column/impl/TestColumnReaderImpl.java) · [Issue #3043](https://github.com/apache/parquet-java/issues/3043) · [Parquet format, definition and repetition levels](https://github.com/apache/parquet-format/blob/53b8bd8576827080d4382fa457003f45b41cda6e/README.md#L193-L200)

## spring-projects/spring-framework#37319 · spring-framework #37319 — Exclude hidden static methods from merged annotation lookup

**Change and revisions.** Merged. Exclude static methods from override check in `AnnotationsScanner`. Compare parent `cc8f1d348de70df2acd0c5a3c769742d81f30ee4` with landed `46da05492d831a8b8353e0f311de85d8987ce34b`. Submitted head `1ef1118e051c75a3e66334f4e644b7527a00af74`. Target tip `804e491eda6e07a1232857aed87d561d2683576e`. [PR](https://github.com/spring-projects/spring-framework/pull/37319) · [Immutable comparison](https://github.com/spring-projects/spring-framework/compare/cc8f1d348de70df2acd0c5a3c769742d81f30ee4...46da05492d831a8b8353e0f311de85d8987ce34b)

**Public scenario.** Define a runtime method annotation Mark with a String value. Base declares a public static m marked "base". Interfaces I and J each declare a public static m, marked "i" and "j". Child extends Base, implements I,J and declares an unannotated static m. Take Child.class.getDeclaredMethod("m"). For MergedAnnotations.from(method,TYPE_HIERARCHY), read stream(Mark.class) in encounter order and map getString("value").

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| spring-projects/spring-framework#37319.1 · Intent | Hierarchy with directly implemented interfaces [I,J]. | Parent is predicted to return ["i","j","base"]. Landed returns []. | The scanner visits direct interfaces in declaration order before the superclass. A static method cannot override any of these declarations. | The parent takes a different route or the landed scanner returns an inherited mark. |
| spring-projects/spring-framework#37319.2 · Variation | Reverse only the implements clause to [J,I] on an otherwise identical child. | Parent ["j","i","base"] → landed []. | Declaration order changes the old candidates' visitation but cannot turn a hidden static method into an override. | The landed result acquires an annotation, or parent order fails to reverse the interface pair. |
| spring-projects/spring-framework#37319.3 · Control | Use an ordinary instance override in another child and an annotated instance m in its base, no marked interfaces. | Both pins return ["base"] for the overridden method. | Java instance dispatch supplies a real override. | Fix also filters out the genuine override. |
| spring-projects/spring-framework#37319.4 · Challenge | Use the original static child method but select SUPERCLASS. Independently query Base.class.getDeclaredMethod("m") with DIRECT. | Parent child lookup gives ["base"] → landed []. Both direct base lookups give ["base"]. | Removing the parent relationship should leave the declaring method's own annotation available. | The merge removes the declaration's own annotation or follows an interface in SUPERCLASS mode. |

**Evidence and limits.** The landed tests call the package-level scanner on SUPERCLASS and TYPE_HIERARCHY. The public MergedAnnotations stream, registration-order reversal and direct declaration lookup remain predictions. Checking only the static method's own declared annotations misses the hierarchy scanner.

**Technical notes.** spring-core annotation support. Use distinct runtime values, one annotation per declaration, and Java reflection on the child-declared method. No Spring application context is needed.

**Sources.** [AnnotationsScanner.java](https://github.com/spring-projects/spring-framework/blob/46da05492d831a8b8353e0f311de85d8987ce34b/spring-core/src/main/java/org/springframework/core/annotation/AnnotationsScanner.java) · [AnnotationsScannerTests.java](https://github.com/spring-projects/spring-framework/blob/46da05492d831a8b8353e0f311de85d8987ce34b/spring-core/src/test/java/org/springframework/core/annotation/AnnotationsScannerTests.java) · [MergedAnnotations.java](https://github.com/spring-projects/spring-framework/blob/46da05492d831a8b8353e0f311de85d8987ce34b/spring-core/src/main/java/org/springframework/core/annotation/MergedAnnotations.java)

## apache/lucene#16139 · lucene #16139 — Distinguish signed zero from a nonnegative SPL score

**Change and revisions.** [Merged PR](https://github.com/apache/lucene/pull/16139). The SPL distribution clamps the computed logarithmic score at positive zero. Landed comparison [372b1db88a5614ba3f0a927ab05e858e5087782e → 81b810d73f33367e466c8d2810ee19d6fb736d53](https://github.com/apache/lucene/compare/372b1db88a5614ba3f0a927ab05e858e5087782e...81b810d73f33367e466c8d2810ee19d6fb736d53). Submitted head `c717b59244d024b427ab0f7a9865c39ad84eb6c0`; target tip `372b1db88a5614ba3f0a927ab05e858e5087782e`.

**Public scenario.** Call new DistributionSPL().score(new BasicStats("f",1.0),tfn,lambda) directly. Read Double.doubleToRawLongBits for zero and a numeric tolerance for positive values. All fixtures use positive tfn and lambda different from one.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/lucene#16139.1 · Intent | tfn = 1e−30, lambda = 0.25. | Parent negative zero (raw sign bit set) → landed positive zero (all bits clear). | In binary64, 1+tfn rounds to 1 and q becomes exactly zero. The power is 1, the logarithm of the resulting unit fraction is +0 and unary minus changes its sign. | Different zero bits or any nonzero result. |
| apache/lucene#16139.2 · Variation | Change only tfn from 1e−30 to 1. | Both scores are ln(3) to within 1e−14. | q becomes 1/2, sqrt(0.25)=0.5, and the fraction is 1/3. | Either revision clamps the ordinary positive score or changes it outside the tolerance. |
| apache/lucene#16139.3 · Control | Use tfn=1 and lambda=4. | Both score ln(1.5) to within 1e−14. | The fraction is (2−4)/(1−4)=2/3. | A negative score or an inaccurate positive score. |
| apache/lucene#16139.4 · Challenge | Change only the supplied BasicStats field, boost and corpus counts as a group, keeping the intent tfn and lambda. | Both reproduce their own intent result bit for bit. | This public distribution’s formula consumes the already normalized frequency and lambda, independently of the supplied corpus totals. | Changing stats changes the zero sign or yields a nonzero score. |
| apache/lucene#16139.5 · Remaining defect | tfn=1 and lambda=Math.nextUp(1.0). | Parent is predicted to yield −0 and landed +0, although the real-valued SPL formula gives approximately ln(2). | At q=1/2, algebra reduces the fraction to sqrt(lambda)/(1+sqrt(lambda)), near one half. Binary64 subtraction around one loses that distinction. | Landed returns a positive value close to ln(2) for this adjacent-to-one input. |

**Evidence and limits.** Issue #16137 reports a negative score from a seeded index test. The new scalar test uses score >= 0, which also accepts negative zero. The signed-zero fixture here is an independently calculated distinction on the actual code. A strictly negative finite parent score at the reported index configuration remains unmeasured.

**Technical notes.** DistributionSPL and BasicStats are public lucene-core types. Calling the actual scoring function avoids an index and randomized synonym query while testing the returned double directly.

**Sources.** [DistributionSPL.java](https://github.com/apache/lucene/blob/81b810d73f33367e466c8d2810ee19d6fb736d53/lucene/core/src/java/org/apache/lucene/search/similarities/DistributionSPL.java) · [DistributionSPL.java (parent)](https://github.com/apache/lucene/blob/372b1db88a5614ba3f0a927ab05e858e5087782e/lucene/core/src/java/org/apache/lucene/search/similarities/DistributionSPL.java) · [TestDistributionSPL.java](https://github.com/apache/lucene/blob/81b810d73f33367e466c8d2810ee19d6fb736d53/lucene/core/src/test/org/apache/lucene/search/similarities/TestDistributionSPL.java) · [BasicStats.java](https://github.com/apache/lucene/blob/81b810d73f33367e466c8d2810ee19d6fb736d53/lucene/core/src/java/org/apache/lucene/search/similarities/BasicStats.java) · [Issue 16137](https://github.com/apache/lucene/issues/16137).

## FasterXML/jackson-databind#6241 · jackson-databind #6241 — Use a getter annotated for both map keys and scalar values in either context

**Change and revisions.** Merged. Fix combined `@JsonKey` and `@JsonValue` on getters. Compare parent `b4bd3ef340c123aef0d77eb2973a1b7fb23e6e44` with landed `a95ad4fc2e30708bfae411e4b313129852d47c51`. Submitted head `356c120bf54e2206a5ea7b311987ffef41d9c15a`. Target tip `b4bd3ef340c123aef0d77eb2973a1b7fb23e6e44`. [PR](https://github.com/FasterXML/jackson-databind/pull/6241) · [Immutable comparison](https://github.com/FasterXML/jackson-databind/compare/b4bd3ef340c123aef0d77eb2973a1b7fb23e6e44...a95ad4fc2e30708bfae411e4b313129852d47c51)

**Public scenario.** Mirror MapKeyAnnotationsTest's OuterWithGetter: one public getter carrying @JsonKey and @JsonValue returns an Inner with annotated key and value strings. There are no other visible outer properties. Create objects A=(ka,va) and B=(kb,vb). Serialize a List of the two with a default ObjectMapper (FAIL_ON_EMPTY_BEANS enabled).

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| FasterXML/jackson-databind#6241.1 · Intent | List [A,B] as ordinary values | Parent fails with InvalidDefinitionException on the first outer value. Landed emits the JSON array of strings ["va","vb"] in order. | @JsonValue selects the nested value accessor and List order is contractual. The PR identifies the getter being registered only for keys. | Empty objects, key strings, a reversed list or rejection on landed. |
| FasterXML/jackson-databind#6241.2 · Variation | Reverse only the list order to [B,A] | Parent fails on B. Landed yields ["vb","va"]. | The selected scalar belongs to the current instance, including after a serializer has been cached. | Landed repeats the first scalar or retains the original order. |
| FasterXML/jackson-databind#6241.3 · Control | Serialize a singleton map mapping A to the literal string ok | Both yield the one property ka with string value ok. | @JsonKey already governed the key path before the change. | A field called va or an empty key. |
| FasterXML/jackson-databind#6241.4 · Challenge | Serialize a LinkedHashMap mapping A→B then B→A. Read its output with an independent streaming parser and record field names and text values in sequence | Parent fails on the first map value. Landed gives (ka,vb) then (kb,va) and the object ends. | One graph uses both key and value accessors on both objects. Field order follows LinkedHashMap with key sorting disabled by default. | Correct root-list result but wrong field/value pairing or an extra property. |

**Evidence and limits.** The PR reports an empty-bean InvalidDefinitionException and gives results for its Java 21 verification. The regression distinguishes root, key, map-value and disabled-annotation cases. Key-only serialization by itself cannot expose the defect.

**Technical notes.** jackson-databind Maven module, Jackson 2.x annotations. Use the same ObjectMapper visibility and empty-bean settings on both revisions. The streaming reader consumes locally generated JSON.

**Sources.** [POJOPropertiesCollector.java](https://github.com/FasterXML/jackson-databind/blob/a95ad4fc2e30708bfae411e4b313129852d47c51/src/main/java/com/fasterxml/jackson/databind/introspect/POJOPropertiesCollector.java) · [MapKeyAnnotationsTest.java](https://github.com/FasterXML/jackson-databind/blob/a95ad4fc2e30708bfae411e4b313129852d47c51/src/test/java/com/fasterxml/jackson/databind/ser/jdk/MapKeyAnnotationsTest.java)

## apache/avro#3765 · avro #3765 — Register a record before resolving its fields while keeping dependency order

**Change and revisions.** Merged. AVRO-4209: [java] Reflect correctly on recursive schemas. Compare parent `e1894b397b1d86c398165a8d31e1a58114498e28` with landed `4502c1ba1c453702fd26966a5e5c10441e0d1384`. Submitted head `51c642b1161796b0d7a482c386598fd96bb36337`. Target tip `892d6997dcb65627560b04bd76c5a3dd97666cdf`. [PR](https://github.com/apache/avro/pull/3765) · [Immutable comparison](https://github.com/apache/avro/compare/e1894b397b1d86c398165a8d31e1a58114498e28...4502c1ba1c453702fd26966a5e5c10441e0d1384)

**Public scenario.** Use a public single-method protocol interface void put(A a,B b). A and B are top-level POJOs with one field child of top-level Leaf, whose one field is int value. Subclass ReflectData and override its protected createFieldSchema(Field,Map<String,Schema>) extension point. For the child fields only, append the declaring class name plus names.containsKey(field.getDeclaringClass().getName()) before delegating unchanged to super. Call getProtocol and also read the names from Protocol.getTypes() in iteration order.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/avro#3765.1 · Intent | Parameters [A,B] sharing Leaf. | Parent hook trace [A:false,B:false] → landed [A:true,B:true]. Both return named types [Leaf,A,B] with request types [A,B]. | A schema must be available by name while its fields are being resolved. Its completed definition belongs after the definitions it depends on. | No registration is visible on the merge, or the type list moves Leaf after either container. |
| apache/avro#3765.2 · Variation | Reverse only the parameter order in the same one-method protocol. | Parent [B:false,A:false] → landed [B:true,A:true]. Both return types [Leaf,B,A] and request [B,A]. | The resolver visits parameters in declaration order while emitting each shared type once. | Registration occurs for only the first argument, the type list is sorted by class name, or Leaf appears twice. |
| apache/avro#3765.3 · Control | Obtain getSchema(int.class) through the same extension instance with an empty recording list. | Both return INT and the hook trace stays empty. | A primitive declares no record fields. | An unexpected callback or record type. |
| apache/avro#3765.4 · Challenge | Through the ordinary uninstrumented ReflectData read the original protocol. Fetch the field schema for each containing type by public field lookup and inspect both child types. | Both give the same named Leaf definition with value of type INT and the protocol still enumerates [Leaf,A,B]. | The extension only observed the registry. Independent consumers must still receive complete field definitions and a usable order. | A child points at an empty, incomplete or differently named schema. |

**Evidence and limits.** AVRO-4209 reports the historical failure on recursive POJOs. The pinned TestReflect checks nullable child branches point to the root. The trace above observes the changed registration timing directly on a bounded acyclic schema, with no recursion needed. A successful getProtocol alone would miss that timing.

**Technical notes.** lang/java/avro ReflectData. createSchema calls the protected field hook after creating the record. The landed implementation removes and reinserts the completed record to restore LinkedHashMap order. A single method avoids dependence on JVM method enumeration.

**Sources.** [ReflectData.java](https://github.com/apache/avro/blob/4502c1ba1c453702fd26966a5e5c10441e0d1384/lang/java/avro/src/main/java/org/apache/avro/reflect/ReflectData.java) · [TestReflect.java](https://github.com/apache/avro/blob/4502c1ba1c453702fd26966a5e5c10441e0d1384/lang/java/avro/src/test/java/org/apache/avro/reflect/TestReflect.java) · [AVRO-4209](https://issues.apache.org/jira/browse/AVRO-4209)

## apache/commons-io#875 · commons-io #875 — Return each mapped byte as an unsigned int distinct from EOF

**Change and revisions.** [Merged PR](https://github.com/apache/commons-io/pull/875). The single-byte read masks eight bits instead of sign-extending to a short and masking sixteen. Landed comparison [f9d4c7567f91ac43d50b86116f74ded39efe1165 → b86c46b9df7f86032f8e01344e4a4e4038c2f366](https://github.com/apache/commons-io/compare/f9d4c7567f91ac43d50b86116f74ded39efe1165...b86c46b9df7f86032f8e01344e4a4e4038c2f366). Submitted head `369426d18a95b7aeae27da5a32471acd2c6a035c`; target tip `f720b24227eb6972d4281d330ddb64c1416f81a4`.

**Public scenario.** Write a known byte sequence to a temporary file. Open MemoryMappedFileInputStream.builder().setPath(path).setBufferSize(2).get(), repeatedly call read() through −1 and preserve every int in sequence. Use a fresh stream each time.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/commons-io#875.1 · Intent | File bytes [0x00,0x7F,0x80,0xFF]. | Parent [0,127,65408,65535,−1] → landed [0,127,128,255,−1]. | InputStream.read reserves −1 for EOF and returns 0…255 for data. Sign-extending −128 and −1 to short explains the parent values. | An oversized int, premature EOF, or wrong order. |
| apache/commons-io#875.2 · Variation | Reverse only the bytes to [0xFF,0x80,0x7F,0x00]. | Parent [65535,65408,127,0,−1] → landed [255,128,127,0,−1]. | The first window now contains the high-bit bytes. The public result still follows file order. | The old order or a sign error tied to the mapped-window boundary. |
| apache/commons-io#875.3 · Control | Use just [0x00,0x7F]. | Both return [0,127,−1]. | These nonnegative byte values are unchanged by widening. | Either pin changes an ASCII-range value or the final EOF. |
| apache/commons-io#875.4 · Challenge | Read the original file through fresh streams with readAllBytes() and with individual read() calls. Compare unsigned bulk bytes against the full ints. | Both bulk outputs are [0,127,128,255]. Parent singles disagree at positions 2 and 3; landed singles agree everywhere. | Bulk byte transfer and the known on-disk fixture are independent of widening in the single-byte method. | A landed disagreement or corruption in the bulk path. |

**Evidence and limits.** The seven-byte upstream regression observes high-bit bytes on both sides of a mapping boundary. Converting the single-byte result back to a Java byte before comparison discards exactly the offending high bits.

**Technical notes.** Each of the four observations needs a mappable file. The public builder obtains a FileChannel from its Path and the changed read consumes a mapped buffer; a ByteArrayInputStream would bypass the implementation.

**Sources.** [MemoryMappedFileInputStream.java](https://github.com/apache/commons-io/blob/b86c46b9df7f86032f8e01344e4a4e4038c2f366/src/main/java/org/apache/commons/io/input/MemoryMappedFileInputStream.java) · [MemoryMappedFileInputStream.java (parent)](https://github.com/apache/commons-io/blob/f9d4c7567f91ac43d50b86116f74ded39efe1165/src/main/java/org/apache/commons/io/input/MemoryMappedFileInputStream.java) · [MemoryMappedFileInputStreamTest.java](https://github.com/apache/commons-io/blob/b86c46b9df7f86032f8e01344e4a4e4038c2f366/src/test/java/org/apache/commons/io/input/MemoryMappedFileInputStreamTest.java).

## apache/lucene#16271 · lucene #16271 — Explain filtered and missing-vector documents without changing top-K hits

**Change and revisions.** Merged. Add detail to KNN no-match explanations. Compare parent `8f47440d629058ae1ed85a033eeee702f2e83475` with landed `4b982fffe24f06aed4228645e705afdb1a7b2c80`. Submitted head `39c24d1c431451fe7b17c17a570e28e7f5a6ff50`. Target tip `4856c11d1c00f05c195076f1391587e961c4dd1d`. [PR](https://github.com/apache/lucene/pull/16271) · [Immutable comparison](https://github.com/apache/lucene/compare/8f47440d629058ae1ed85a033eeee702f2e83475...4b982fffe24f06aed4228645e705afdb1a7b2c80)

**Public scenario.** Create one small in-memory Lucene segment in a ByteBuffersDirectory with float vectors [j,j] in field f and an IntPoint tag j for docs 0..4. Doc 5 has tag 1 and no vector. Use Euclidean similarity, query vector [2,3], k=3 and a tag filter from 0 to 2 inclusive. Call IndexSearcher.explain(query,doc) for docs 3 and 5 on one unchanged reader.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/lucene#16271.1 · Intent | Explain doc 3 then 5. Record each isMatch, value and description | Both return two nonmatches of score zero. Parent descriptions both read “not in top 3 docs”. Landed reports “Not in top 3 doc(s): excluded by filter”, then “Not in top 3 doc(s): no vector value in field "f"”. | Doc 3 has a vector but fails the filter; doc 5 passes the filter but has no vector. | A generic description on landed, a swapped explanation, or a nonzero value. |
| apache/lucene#16271.2 · Variation | Reverse only the order of the two explain calls | Parent repeats the generic reason twice. Landed returns the missing-vector reason for doc 5 first, then the filter reason for doc 3. Both scores remain zero. | Explanations belong to document IDs independently of prior lookups. | Reversing the calls changes a reason for the same document. |
| apache/lucene#16271.3 · Control | Explain matching doc 2 on the same query | Both report a match with a positive score. Parent says “within top 3 docs”, landed “Within top 3 doc(s)”. | Its squared distance is 1 and it passes the filter. | Matching status, label or score sign is wrong. |
| apache/lucene#16271.4 · Challenge | Search the same reader, then explain every returned doc from the ordered ScoreDocs | Both return [2,1,0] with descending scores and matching explanations for those IDs. Docs 3 and 5 remain absent. | The eligible squared distances in ranked order are 1,5,13. That ranking is independent of explanation formatting. | An explanation improvement changes membership, ordering or the identity of the best match. |
| apache/lucene#16271.5 · Remaining defect | Put only doc 5 into a second segment with no f field (prevent merging), with other documents, fields, filter and query unchanged. Explain doc 5 | Parent generic reason as before. Landed is predicted to fall back to “Not in top 3 doc(s)” and lose the missing-vector reason that the single-segment case supplies. | explainNotCollected returns null when FieldInfo is absent from this leaf. The global result and the document's missing vector are unchanged. | The explicit no-vector reason survives the segment split. |

**Evidence and limits.** BaseKnnVectorQueryTestCase exercises filter, missing-value and tie explanations. The branch that returns null for a leaf without FieldInfo is separate from the per-document missing-value branch. The PR's sample wording differs from the landed strings; the predictions use the pinned implementation.

**Technical notes.** lucene/core Gradle module. All five claims require an in-memory vector index and an IndexSearcher because ranking and explanation depend on per-leaf field metadata and the collected top K. No disk or server is needed. Use the ordinary float-vector implementation and keep IDs stable.

**Sources.** [AbstractKnnVectorQuery.java](https://github.com/apache/lucene/blob/4b982fffe24f06aed4228645e705afdb1a7b2c80/lucene/core/src/java/org/apache/lucene/search/AbstractKnnVectorQuery.java) · [DocAndScoreQuery.java](https://github.com/apache/lucene/blob/4b982fffe24f06aed4228645e705afdb1a7b2c80/lucene/core/src/java/org/apache/lucene/search/DocAndScoreQuery.java) · [BaseKnnVectorQueryTestCase.java](https://github.com/apache/lucene/blob/4b982fffe24f06aed4228645e705afdb1a7b2c80/lucene/core/src/test/org/apache/lucene/search/BaseKnnVectorQueryTestCase.java)

## spring-projects/spring-framework#37445 · spring-framework #37445 — Destroy filters in reverse registration order and preserve the first failure

**Change and revisions.** Merged. Destroy all filters in `CompositeFilter` despite failures. Compare parent `b29f36d1da6b6d52874396547593b35aa34526f0` with landed `ab937eebd11aca7d9561b643e81900d233bd49ca`. Submitted head `2b2e0af23c970f8583ff96a854b99336585a18f8`. Target tip `bcb4fbf31ca15f88697da1281894281ba4d6324d`. [PR](https://github.com/spring-projects/spring-framework/pull/37445) · [Immutable comparison](https://github.com/spring-projects/spring-framework/compare/b29f36d1da6b6d52874396547593b35aa34526f0...ab937eebd11aca7d9561b643e81900d233bd49ca)

**Public scenario.** Make three in-process servlet Filter instances A, B, C whose destroy appends its label to a fresh list. A throws a designated RuntimeException a, B succeeds, C throws a designated Error c. Use CompositeFilter.setFilters and call destroy once. Inspect the identity of the thrown object, getSuppressed() in order and the callback list. Start each observation with new throwables.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| spring-projects/spring-framework#37445.1 · Intent | Register [A,B,C]. | Parent calls [C], throws c with no suppressed exceptions. Landed calls [C,B,A], throws the same c with suppressed [a]. | Destruction is reverse registration order. First failure remains primary and subsequent failures retain encounter order. | Missing B, a new wrapper, a different primary or missing suppressed a. |
| spring-projects/spring-framework#37445.2 · Variation | Reverse only registration to [C,B,A]. | Parent [A], throws a alone. Landed [A,B,C], throws a with suppressed [c]. | The first failing callback is now A. | The landed primary stays c or B is skipped. |
| spring-projects/spring-framework#37445.3 · Control | All three destroy callbacks succeed, registered [A,B,C]. | Both call [C,B,A] exactly once and return normally. | Previous lifecycle order is preserved on the success path. | Changed order, duplicate callback or thrown exception. |
| spring-projects/spring-framework#37445.4 · Challenge | For [A,B,C] let all three throw distinct exceptions a,b,c. Also check the actual suppression array's object identities. | Parent calls only C, rethrows c alone. Landed calls [C,B,A], rethrows c and exposes suppressed [b,a]. | The secondary failure order is observable independently of mere callback completion. | Suppressed order is swapped, contains c, or contains wrapper objects. |

**Evidence and limits.** The pinned tests assert reverse destruction, propagation across RuntimeException and Error, suppression ordering, and skipping self-suppression for the same throwable. Merely catching the first error cannot establish that B released its resources.

**Technical notes.** spring-web plus its servlet API. Java implementations of Filter with a recording destroy method suffice. No request, container or server is involved.

**Sources.** [CompositeFilter.java](https://github.com/spring-projects/spring-framework/blob/ab937eebd11aca7d9561b643e81900d233bd49ca/spring-web/src/main/java/org/springframework/web/filter/CompositeFilter.java) · [CompositeFilterTests.java](https://github.com/spring-projects/spring-framework/blob/ab937eebd11aca7d9561b643e81900d233bd49ca/spring-web/src/test/java/org/springframework/web/filter/CompositeFilterTests.java) · [Issue #37430](https://github.com/spring-projects/spring-framework/issues/37430)

## FasterXML/jackson-core#1821 · jackson-core #1821 — Keep non-finite classification attached to its own numeric token

**Change and revisions.** [Merged PR](https://github.com/FasterXML/jackson-core/pull/1821). The nonblocking parser now marks NaN and infinities like the blocking parser and clears per-number flags when finishing ordinary numbers. Landed comparison [9b1561f7d1eae3c85cce0f39d1b2903e0d510323 → 895a149e0da49568e367ac221ed3f078ddc0acbf](https://github.com/FasterXML/jackson-core/compare/9b1561f7d1eae3c85cce0f39d1b2903e0d510323...895a149e0da49568e367ac221ed3f078ddc0acbf). Submitted head `6bc5b39a689c2447798e09b9f6b890b21a191bfa`; target tip `9b1561f7d1eae3c85cce0f39d1b2903e0d510323`.

**Public scenario.** Build tools.jackson.core.json.JsonFactory enabling JsonReadFeature.ALLOW_NON_NUMERIC_NUMBERS. Call createNonBlockingByteArrayParser(ObjectReadContext.empty()). Obtain the ByteArrayFeeder from parser.nonBlockingInputFeeder(), feed the complete UTF-8 document, signal endOfInput(), and drain nextToken() through END_ARRAY and stream end. On each numeric token record its kind, isNaN() and getDoubleValue() in order.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| FasterXML/jackson-core#1821.1 · Intent | Feed [NaN,1.5,Infinity]. | Both emit three VALUE_NUMBER_FLOAT tokens with doubles [NaN,1.5,+∞]. Parent flags [false,false,false] → landed [true,false,true]. | Jackson’s classification includes advertised non-standard infinities as well as NaN. Ordinary decimal values must start clean. | A correct double coupled with the wrong flag, or any dropped/reordered token. |
| FasterXML/jackson-core#1821.2 · Variation | Reverse only the numeric token sequence to [Infinity,1.5,NaN]. | Both return [+∞,1.5,NaN] in that order. Parent flags [false,false,false] → landed [true,false,true]. | Value reads distinguish endpoint identities even though the endpoints share the same non-finite classification. | A stale double, wrong flags or inherited text after the decimal. |
| FasterXML/jackson-core#1821.3 · Control | With the original parser, feed [0,1.5]. | Both emit VALUE_NUMBER_INT followed by VALUE_NUMBER_FLOAT, with flags [false,false] and numeric values [0,1.5]. | Neither number uses the non-standard conversion path. | A spurious flag or wrong token kind. |
| FasterXML/jackson-core#1821.4 · Challenge | Repeat the intent via the nonblocking ByteBuffer parser, supplying one byte when more input is requested, then compare with a blocking byte-array parser on the same document. | Parent byte-buffer flags [false,false,false] while blocking gives [true,false,true]. Landed agrees on [true,false,true], token kinds and ordered doubles for both. | Chunk boundaries and feeder types change delivery without changing the JSON values. | Correct full-feed results but stale flags across a one-byte boundary, or parity only when getDoubleValue runs first. |

**Evidence and limits.** Issue #1817 reports false for async NaN while the blocking reader returns true. AsyncNaNHandlingTest and NumberStateReset1817Test cover both feeder types and mixed number histories. Intentionally distinguish Double.isNaN(NaN) from Jackson’s broader token flag.

**Technical notes.** Use jackson-core’s in-memory async feeders and skip NOT_AVAILABLE only while waiting for more bytes. No socket or separate producer thread is needed.

**Sources.** [NonBlockingJsonParserBase.java](https://github.com/FasterXML/jackson-core/blob/895a149e0da49568e367ac221ed3f078ddc0acbf/src/main/java/tools/jackson/core/json/async/NonBlockingJsonParserBase.java) · [NonBlockingJsonParserBase.java (parent)](https://github.com/FasterXML/jackson-core/blob/9b1561f7d1eae3c85cce0f39d1b2903e0d510323/src/main/java/tools/jackson/core/json/async/NonBlockingJsonParserBase.java) · [NonBlockingUtf8JsonParserBase.java](https://github.com/FasterXML/jackson-core/blob/895a149e0da49568e367ac221ed3f078ddc0acbf/src/main/java/tools/jackson/core/json/async/NonBlockingUtf8JsonParserBase.java) · [AsyncNaNHandlingTest.java](https://github.com/FasterXML/jackson-core/blob/895a149e0da49568e367ac221ed3f078ddc0acbf/src/test/java/tools/jackson/core/unittest/json/async/AsyncNaNHandlingTest.java) · [NumberStateReset1817Test.java](https://github.com/FasterXML/jackson-core/blob/895a149e0da49568e367ac221ed3f078ddc0acbf/src/test/java/tools/jackson/core/unittest/read/NumberStateReset1817Test.java) · [JsonFactory.java](https://github.com/FasterXML/jackson-core/blob/895a149e0da49568e367ac221ed3f078ddc0acbf/src/main/java/tools/jackson/core/json/JsonFactory.java) · [JsonParser.java](https://github.com/FasterXML/jackson-core/blob/895a149e0da49568e367ac221ed3f078ddc0acbf/src/main/java/tools/jackson/core/JsonParser.java) · [Issue 1817](https://github.com/FasterXML/jackson-core/issues/1817).

## apache/logging-log4j2#4419 · logging-log4j2 #4419 — Mutate the registered logger configuration and respect dotted name boundaries

**Change and revisions.** Merged. Respect the logger-name hierarchy boundary in Configurator.setAllLevels and putIfAbsent results in AbstractConfiguration. Compare parent `3b80d405578ac732cbc28aca3cc21491acc07fe7` with landed `37374d9facd9460a7c3eb0954fa9dbee3942572b`. Submitted head `3245e87948bd02b635d05a1e6a7f4a8ecbafa35f`. Target tip `fa95dbb53261dde1f1f13a5c56d6cde8b2f9596d`. [PR](https://github.com/apache/logging-log4j2/pull/4419) · [Immutable comparison](https://github.com/apache/logging-log4j2/compare/3b80d405578ac732cbc28aca3cc21491acc07fe7...37374d9facd9460a7c3eb0954fa9dbee3942572b)

**Public scenario.** Start an in-memory core LoggerContext. Register a LoggerConfig named `p.other` at the key `p.alias`, Level.INFO, additive initially true. Obtain the core logger `context.getLogger("p.alias")`. Call `config.setLoggerAdditive(logger, false)`, then the same method with true. After each call snapshot the original registered object's isAdditive(), and confirm that its identity under the key and the number of registered configurations survive. Repeat on a fresh fixture with the setter order reversed.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/logging-log4j2#4419.1 · Intent | Set additivity false, then true through the mismatched registration key. | Parent keeps the registered object's state [true,true]. Merge gives [false,true]. Both retain the same mapped object and config count. | A successful change must reach the logger's registered configuration. The original code mutates a candidate which loses putIfAbsent. | Either state trace differs, or a replacement object hides the mutation. |
| apache/logging-log4j2#4419.2 · Variation | Reverse only the setter order to true, then false. | Parent remains [true,true]. Merge yields [true,false] on the same registered object. | The last supplied setting determines the final flag, and the first read exposes each transition. | A stale final flag or a second config appears. |
| apache/logging-log4j2#4419.3 · Control | Change the registered object's name to match its key, leaving the original false-then-true calls fixed. | Both give [false,true], unchanged identity and count. | Exact-name registration goes through the direct update on both pins. | The ordinary logger fails to track either setter. |
| apache/logging-log4j2#4419.4 · Challenge | In the caller-classloader LoggerContext configure four exact names at INFO: com.foo, com.foo.child, com.foobar and com.foobar.child. Call Configurator.setAllLevels("com.foo", TRACE), then read Logger.getLevel() in that stated order. | Parent returns four TRACE values. Merge returns [TRACE,TRACE,INFO,INFO]. | Logger ancestry requires a dot boundary. The reported second bug and pinned LoggerTest distinguish a sibling whose characters share a prefix. | Either true descendant stays INFO, or a sibling changes on the merge. |

**Evidence and limits.** The new AbstractConfigurationTest exercises mismatched registration for addAppender, addFilter and setAdditive, null guards, and duplicate appender names. In the latter fixture the logger must receive the supplied appender even when its name is already registered to another object. The distinct LoggerTest exercises name boundaries, including root and a trailing dot. Looking only at map size or checking only the parent logger misses both failures.

**Technical notes.** Use log4j-core and the log4j-core-test fixtures. The first three observations can use an isolated in-process context. The hierarchy challenge changes four logger levels in the caller-classloader configuration because the public static method resolves exactly that context. Give it dedicated logger names in a fresh configuration and restore the baseline afterwards. No appender output or file is needed.

**Sources.** [LoggerTest.java](https://github.com/apache/logging-log4j2/blob/37374d9facd9460a7c3eb0954fa9dbee3942572b/log4j-core-test/src/test/java/org/apache/logging/log4j/core/LoggerTest.java) · [AbstractConfigurationTest.java](https://github.com/apache/logging-log4j2/blob/37374d9facd9460a7c3eb0954fa9dbee3942572b/log4j-core-test/src/test/java/org/apache/logging/log4j/core/config/AbstractConfigurationTest.java) · [AbstractConfiguration.java](https://github.com/apache/logging-log4j2/blob/37374d9facd9460a7c3eb0954fa9dbee3942572b/log4j-core/src/main/java/org/apache/logging/log4j/core/config/AbstractConfiguration.java) · [Configurator.java](https://github.com/apache/logging-log4j2/blob/37374d9facd9460a7c3eb0954fa9dbee3942572b/log4j-core/src/main/java/org/apache/logging/log4j/core/config/Configurator.java) · [Issue #3155](https://github.com/apache/logging-log4j2/issues/3155) · [Issue #4418](https://github.com/apache/logging-log4j2/issues/4418)

## apache/lucene#17067 · lucene #17067 — Preserve vector score order and delegate bulk scoring as a single operation

**Change and revisions.** Merged. Fix PrefetchableUpdatableRandomVectorScorer to delegate bulkScore. Compare parent `b1099362566b3c68bc7acb0d71f70ca75811566a` with landed `85db434b000b1a938f475e8eda353d532796688f`. Submitted head `1d3f93a17a2d89bbf916ef5afb039939a225c7ed`. Target tip `b1099362566b3c68bc7acb0d71f70ca75811566a`. [PR](https://github.com/apache/lucene/pull/17067) · [Immutable comparison](https://github.com/apache/lucene/compare/b1099362566b3c68bc7acb0d71f70ca75811566a...85db434b000b1a938f475e8eda353d532796688f)

**Public scenario.** Build FloatVectorValues.fromFloats for two one-dimensional vectors, then wrap a recording implementation of FlatVectorsScorer in public PrefetchableFlatVectorScorer. Obtain the updatable scorer through getRandomVectorScorerSupplier(DOT_PRODUCT,values).scorer(). Have its delegate's scalar method return node+1; its bulk method writes those values to matching output positions, returns their maximum and logs the input prefix. Call setScoringOrdinal(0), clear the log, then invoke the public bulk method with a two-cell probe and a trailing untouched sentinel cell.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/lucene#17067.1 · Intent | Nodes [0,1], numNodes=2, scores initially [-1,-1,77]. | Both give [1,2,77] and return 2. Parent delegate trace [score(0),score(1)]; landed [bulk(0,1)]. | A wrapper can preserve values while discarding a specialized bulk implementation. The counters identify the method actually called. | A reordered score, changed sentinel or return, or a scalar callback on the landed route. |
| apache/lucene#17067.2 · Variation | Reverse only the nodes to [1,0]. | Both give [2,1,77], return 2. Parent [score(1),score(0)] → landed [bulk(1,0)]. | Array position follows requested ordinal order. | Sorting nodes or scores, changing the maximum or delegating in the wrong order. |
| apache/lucene#17067.3 · Control | Call score(1) directly. | Both return 2 and delegate exactly one scalar call. | Single-node scoring remains a separate public entry. | A bulk call, wrong value or duplicated callback. |
| apache/lucene#17067.4 · Challenge | Keep [0,1] but pass numNodes=1. Read back the full destination and the maximum. | Both give [1,-1,77] and return 1. Parent trace [score(0)] → landed [bulk(0)]. | The count bounds both consumed nodes and written slots, independently of array lengths. | A suffix is prefetched as a score, written, included in the maximum, or sent as a second requested node. |
| apache/lucene#17067.5 · Remaining defect | Through the public fixed-target float-array overload of the same wrapper supply a FlatVectorsScorer whose return implements RandomVectorScorer directly, outside the nested AbstractRandomVectorScorer base class. | Both pins are predicted to throw ClassCastException before the caller can score. | The public delegate interface permits RandomVectorScorer, while this neighboring wrapper route casts to the narrower implementation class. | The wrapper accepts the interface implementation and produces its correct scalar score. |

**Evidence and limits.** The PR and package-level regression count bulk and scalar callbacks. The proposed recording supplier reaches the same change through the exported wrapper, and makes the maximum and output array independently observable. Timing cannot distinguish dispatch reliably.

**Technical notes.** lucene-core codec APIs. Use in-memory vector values and supply implementations of the public scorer interfaces. No ANN index, file or benchmark is required.

**Sources.** [PrefetchableFlatVectorScorer.java](https://github.com/apache/lucene/blob/85db434b000b1a938f475e8eda353d532796688f/lucene/core/src/java/org/apache/lucene/codecs/hnsw/PrefetchableFlatVectorScorer.java) · [TestPrefetchableFlatVectorScorer.java](https://github.com/apache/lucene/blob/85db434b000b1a938f475e8eda353d532796688f/lucene/core/src/test/org/apache/lucene/codecs/hnsw/TestPrefetchableFlatVectorScorer.java)

## spring-projects/spring-framework#37192 · spring-framework #37192 — Make charset and quality parameter names case-insensitive

**Change and revisions.** [Merged PR](https://github.com/spring-projects/spring-framework/pull/37192). MimeType now normalizes parameter names while comparing and hashing and treats Charset as the special charset parameter. MediaType recognizes mixed-case quality names during validation and removal. Landed comparison [ee19b96ee9a6ba9264194268e28ebaf9705ff59d → 2028eb3694babca20cbcb95a966b50b3e6fe71ca](https://github.com/spring-projects/spring-framework/compare/ee19b96ee9a6ba9264194268e28ebaf9705ff59d...2028eb3694babca20cbcb95a966b50b3e6fe71ca). Submitted head `2028eb3694babca20cbcb95a966b50b3e6fe71ca`; target tip `ee19b96ee9a6ba9264194268e28ebaf9705ff59d`.

**Public scenario.** Set A = MimeType.valueOf("text/plain;Charset=UTF-8") and B = MimeType.valueOf("text/plain;charset=utf-8"). Record equals, the sign of compareTo and whether the hash codes match. All calls operate on local values.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| spring-projects/spring-framework#37192.1 · Intent | Compare A to B. | Parent [false,negative,unequal hashes] → landed [true,zero,equal hashes]. | Parameter names and charset identifiers are case-insensitive. Equal keys must have equal hash codes. The parent compares these particular unquoted spellings lexically when A is the receiver. | Asymmetric classification, nonzero comparison or unequal hashes on the landed values. |
| spring-projects/spring-framework#37192.2 · Variation | Reverse only the direction and compare B to A. | Parent [true,zero,unequal hashes] → landed [true,zero,equal hashes]. | The parent chooses the charset branch from its lowercase receiver key. Equality must be symmetric and sorting consistent in both directions. | Changing the receiver changes the landed result. |
| spring-projects/spring-framework#37192.3 · Control | Use ordinary parameter pairs text/plain;profile=A and text/plain;PROFILE=B. | Both report unequal; the first compares less than the second. | These ordinary parameter values keep their case-sensitive lexical meaning. | The implementation folds ordinary values along with parameter names. |
| spring-projects/spring-framework#37192.4 · Challenge | Parse MediaType text/plain;Q=0.5, call removeQualityValue, then inspect getParameter("q"), getQualityValue() and the original. Separately parse text/plain;Q=1.1. | Parent copy still has "0.5" and quality 0.5 and accepts 1.1. Landed copy has no q and quality 1.0, and rejects 1.1 with InvalidMediaTypeException. The original remains 0.5 on both. | Quality lookup already ignores key case. Removal should restore the absent default; the accepted interval ends at 1. | A stale uppercase parameter, unexpected mutation, or rejection during a valid parse. |
| spring-projects/spring-framework#37192.5 · Remaining defect | Construct new MediaType("text","plain",Map.of("q","0.1234")) and use toString as an outgoing Accept field value. | Both are predicted to emit text/plain;q=0.1234 unchanged. RFC 9110 permits a sender at most three digits after the decimal point. | The constructor checks the parsed double’s range only; exact serialization tests the sender-side requirement independently of parser tolerance. | Construction prevents an over-precision value or the emitted weight uses at most three fractional digits. |

**Evidence and limits.** The PR reports the mixed-case inconsistency and the Q validation gap. MimeTypeTests covers equality, hashes and ordering; MediaTypeTests covers removal and rejection. Testing only the canonical lowercase spelling misses the discrepancy. The four-digit sender prediction is independent of any obligation to reject received fields.

**Technical notes.** Use spring-core for MimeType and spring-web for MediaType. Java’s UTF-8 charset and a literal HTTP field value suffice; no message body or HTTP server is involved.

**Sources.** [MimeType.java](https://github.com/spring-projects/spring-framework/blob/2028eb3694babca20cbcb95a966b50b3e6fe71ca/spring-core/src/main/java/org/springframework/util/MimeType.java) · [MimeType.java (parent)](https://github.com/spring-projects/spring-framework/blob/ee19b96ee9a6ba9264194268e28ebaf9705ff59d/spring-core/src/main/java/org/springframework/util/MimeType.java) · [MimeTypeTests.java](https://github.com/spring-projects/spring-framework/blob/2028eb3694babca20cbcb95a966b50b3e6fe71ca/spring-core/src/test/java/org/springframework/util/MimeTypeTests.java) · [MediaType.java](https://github.com/spring-projects/spring-framework/blob/2028eb3694babca20cbcb95a966b50b3e6fe71ca/spring-web/src/main/java/org/springframework/http/MediaType.java) · [MediaTypeTests.java](https://github.com/spring-projects/spring-framework/blob/2028eb3694babca20cbcb95a966b50b3e6fe71ca/spring-web/src/test/java/org/springframework/http/MediaTypeTests.java) · [spring-core.gradle](https://github.com/spring-projects/spring-framework/blob/2028eb3694babca20cbcb95a966b50b3e6fe71ca/spring-core/spring-core.gradle) · [spring-web.gradle](https://github.com/spring-projects/spring-framework/blob/2028eb3694babca20cbcb95a966b50b3e6fe71ca/spring-web/spring-web.gradle) · [RFC 9110 §12.4.2](https://www.rfc-editor.org/rfc/rfc9110.html#section-12.4.2).

## apache/parquet-java#3805 · parquet-java #3805 — Read the finalized Parquet size after its output stream closes

**Change and revisions.** Merged. GH-2037: Keep writer size available after close. Compare parent `f045e39bcf7c5f36ee63b20c367b4b101f8734d4` with landed `b8cd05b7a83200b9412ca87bf94463a47e57b6bb`. Submitted head `5b97c3c6e04fec68b38f3364bf2242471ed03401`. Target tip `bca2eaeac0afc88197c622f0f27c8a55739a5be9`. [PR](https://github.com/apache/parquet-java/pull/3805) · [Immutable comparison](https://github.com/apache/parquet-java/compare/f045e39bcf7c5f36ee63b20c367b4b101f8734d4...b8cd05b7a83200b9412ca87bf94463a47e57b6bb)

**Public scenario.** Obtain a ParquetWriter<Group> from ExampleParquetWriter.builder(output).withType(schema).build() on a memory-backed OutputFile with a PositionOutputStream. Record bytes in a ByteArrayOutputStream and have getPos throw IOException once closed. Use a message containing one required int32 value. Write rows 3 then 8, close, take the snapshot length N including the footer, and call getDataSize(). Independently read the row values from that snapshot on both revisions, catching the parent size exception before readback.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/parquet-java#3805.1 · Intent | After a successful close, call getDataSize() | Parent is predicted to throw NullPointerException on the released column store. Landed returns N exactly, including the footer. Both snapshots yield [3,8]. | The completed output's byte length is an independent size oracle. Parquet preserves row order within the file. The linked issue reports the parent symptom. | Landed consults the closed stream, omits the footer or returns a different count. |
| apache/parquet-java#3805.2 · Variation | Reverse only the two input rows to 8 then 3 | Parent throws again. Landed equals the independently measured byte length for this reversed file. Both snapshots yield [8,3]. | Metadata and encodings can affect the file length. Each writer must account for its own physical output. | The returned length describes the other file or only its pages, or the readback retains the original order. |
| apache/parquet-java#3805.3 · Control | Inspect getDataSize immediately after constructing an otherwise identical writer, before writing any row | Both return 0. | The open writer's buffered-data estimate is initially zero, even though the container may already have a header. | A positive initial estimate or an exception. |
| apache/parquet-java#3805.4 · Challenge | Close the original writer a second time and repeat getDataSize; expose the frozen bytes through a seekable in-memory InputFile to ParquetFileReader.open, and read its public getRecordCount() | Second close succeeds on both. Parent size remains unavailable, landed size stays N. Both footers account for exactly two rows, and the frozen bytes are unchanged. | The reader independently interprets the footer while the stream can no longer report a position. | A different size after second close, a changed snapshot or an unreadable/inconsistent footer. |

**Evidence and limits.** The PR and issue report the exception after close. The landed test uses local and channel-backed files, checks the physical length and reads the original records. A successful close or positive size alone cannot establish byte-accurate footer accounting.

**Technical notes.** parquet-hadoop and its example Group writer. The public OutputFile and InputFile interfaces can wrap in-memory byte arrays, implementing seek/getPos and the stream operations. For ordered readback, go through ParquetFileReader.open(input), readNextRowGroup(), and a MessageColumnIO record reader from ColumnIOFactory.getColumnIO(schema) with GroupRecordConverter(schema). Drain each group’s declared row count and read its value field. No Hadoop filesystem or external service is needed. Compare sizes only for successfully closed files.

**Sources.** [InternalParquetRecordWriter.java](https://github.com/apache/parquet-java/blob/b8cd05b7a83200b9412ca87bf94463a47e57b6bb/parquet-hadoop/src/main/java/org/apache/parquet/hadoop/InternalParquetRecordWriter.java) · [ParquetFileWriter.java](https://github.com/apache/parquet-java/blob/b8cd05b7a83200b9412ca87bf94463a47e57b6bb/parquet-hadoop/src/main/java/org/apache/parquet/hadoop/ParquetFileWriter.java) · [ParquetWriter.java](https://github.com/apache/parquet-java/blob/b8cd05b7a83200b9412ca87bf94463a47e57b6bb/parquet-hadoop/src/main/java/org/apache/parquet/hadoop/ParquetWriter.java) · [TestParquetWriter.java](https://github.com/apache/parquet-java/blob/b8cd05b7a83200b9412ca87bf94463a47e57b6bb/parquet-hadoop/src/test/java/org/apache/parquet/hadoop/TestParquetWriter.java) · [Issue #2037](https://github.com/apache/parquet-java/issues/2037) · [ParquetFileReader.java](https://github.com/apache/parquet-java/blob/b8cd05b7a83200b9412ca87bf94463a47e57b6bb/parquet-hadoop/src/main/java/org/apache/parquet/hadoop/ParquetFileReader.java) · [ColumnIOFactory.java](https://github.com/apache/parquet-java/blob/b8cd05b7a83200b9412ca87bf94463a47e57b6bb/parquet-column/src/main/java/org/apache/parquet/io/ColumnIOFactory.java) · [MessageColumnIO.java](https://github.com/apache/parquet-java/blob/b8cd05b7a83200b9412ca87bf94463a47e57b6bb/parquet-column/src/main/java/org/apache/parquet/io/MessageColumnIO.java) · [GroupRecordConverter.java](https://github.com/apache/parquet-java/blob/b8cd05b7a83200b9412ca87bf94463a47e57b6bb/parquet-column/src/main/java/org/apache/parquet/example/data/simple/convert/GroupRecordConverter.java)

## apache/lucene#16989 · lucene #16989 — Publish a segment's field metadata only when the update is eligible

**Change and revisions.** Merged. Skip registering a doc-values-update field with no applicable update. Compare parent `fb76d84770a876284d8b722764e18620a1f01d6d` with landed `fa859ba65f605856c39991bbb37016cf37110448`. Submitted head `1f24c3bfe49a250fa1c0348a90d33e15457ad5f0`. Target tip `fb76d84770a876284d8b722764e18620a1f01d6d`. [PR](https://github.com/apache/lucene/pull/16989) · [Immutable comparison](https://github.com/apache/lucene/compare/fb76d84770a876284d8b722764e18620a1f01d6d...fa859ba65f605856c39991bbb37016cf37110448)

**Public scenario.** Observe the FieldInfosFormat.write callbacks for the target segment in the pinned Lucene regression through a recording codec that delegates unchanged. Copy the segment name, suffix and FieldInfo names/types from each callback. The fixture has an existing numeric field num and a binary field tag which initially exists elsewhere. Select the metadata generation in which num=7 is eligible. Compare the two possible orders of that generation's publication and the new tag becoming eligible. This observation ends at the metadata callback. A separate ordinary completed-update case reads the actual values through DirectoryReader.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/lucene#16989.1 · Intent | Order [publish metadata generation, tag becomes eligible]. Inspect only that publication for presence and advertised type of tag. | Parent is predicted to advertise tag as BINARY while writing the eligible numeric change. Landed must omit tag in that generation and retain num as NUMERIC. | The only queued tag change belongs to a later generation. The codec's metadata callback exposes what the writer advertises before a subsequent reader consumes it. | The landed metadata lists tag already, or drops num. |
| apache/lucene#16989.2 · Variation | Reverse only that relative order to [tag becomes eligible, publish metadata generation]. Keep the target segment, field names and values fixed. | Both must now include tag as BINARY alongside num as NUMERIC. | Reversing the cutoff relationship makes the first tag update eligible for this publication. | Landed permanently suppresses the field, or a pin records the wrong type. |
| apache/lucene#16989.3 · Control | Publish only the numeric change in a segment where tag has never been requested. Use a separate seed segment with tag="c". | Both advertise num as NUMERIC and omit tag from the target's field metadata. | A field in a different segment cannot establish a local column. | Target metadata registers tag merely because it exists elsewhere in the index. |
| apache/lucene#16989.4 · Challenge | On a completed update history, capture a DirectoryReader before changing target A.tag, then update it to a, commit and open an independent reader. Read A and seed C by unique term and map the hit to its leaf before each advanceExact. | Both pins should expose A.tag absent in the old snapshot, a in the new, and C.tag=c in both. The new A.num must still be 7. | An advertised field must have usable stored values while the old reader retains its original generation. | The old reader changes, or the new reader advertises tag but cannot retrieve its bytes. |

**Evidence and limits.** The PR reports the older writer could close at a subsequent merge. The landed regression checks a usable writer and exact numeric/binary values after overlap. Capturing metadata at its first public codec boundary tests the preceding inconsistency directly. Only the finished case needs to consume the resulting values.

**Technical notes.** lucene-core. ReadersAndUpdates and the generation cutoff are internal. The observations require a segmented in-memory index, a codec forwarding its ordinary FieldInfosFormat, and the existing regression's generation boundary for the first case. The delegate must preserve the normal format name and writes. Neither timeout incidence nor an eventual exception identifies which metadata was advertised.

**Sources.** [ReadersAndUpdates.java](https://github.com/apache/lucene/blob/fa859ba65f605856c39991bbb37016cf37110448/lucene/core/src/java/org/apache/lucene/index/ReadersAndUpdates.java) · [TestMergeDuringUnfinishedDocValuesUpdate.java](https://github.com/apache/lucene/blob/fa859ba65f605856c39991bbb37016cf37110448/lucene/core/src/test/org/apache/lucene/index/TestMergeDuringUnfinishedDocValuesUpdate.java)
