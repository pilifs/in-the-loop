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
